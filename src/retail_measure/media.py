"""Image files and live video sources."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import cv2
import numpy as np

from . import streams
from .errors import MeasurementError

# Why a stream failed, for callers that explain it to the user.
UNREACHABLE, NO_VIDEO = "unreachable", "no video"
STREAM_TIMEOUT_MS = 10_000

IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}


def read_image(path: Path) -> np.ndarray:
    # cv2.imread cannot open non-ASCII paths on Windows, so decode the bytes instead.
    try:
        data = np.fromfile(path, dtype=np.uint8)
    except OSError as error:
        raise MeasurementError(f"Cannot read {path}: {error.strerror}") from error
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        raise MeasurementError(f"{path} is not a supported image.")
    return image


def write_image(path: Path, image: np.ndarray) -> None:
    if path.suffix.lower() not in IMAGE_SUFFIXES:
        raise MeasurementError("Use an image extension such as .png or .jpg.")
    encoded, data = cv2.imencode(path.suffix, image)
    if not encoded:
        raise MeasurementError(f"Cannot encode {path}.")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data.tofile(path)
    except OSError as error:
        raise MeasurementError(f"Cannot write {path}: {error.strerror}") from error


class FrameSource:
    """Keep only the newest frame of a webcam, stream, video or still image.

    Reading happens on a thread so that a slow network camera cannot freeze the UI or
    build up a backlog of old frames. The source is never logged: URLs may hold passwords.
    """

    def __init__(self, source: str):
        source = source.strip()
        self.is_stream = streams.is_address(source) and not Path(source).is_file()
        self.source = streams.normalize_address(source) if self.is_stream else source
        self.problem: str | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._frame: np.ndarray | None = None
        self._sequence = 0
        self._error: str | None = None
        self._previous: FrameSource | None = None
        self._thread = threading.Thread(target=self._run, daemon=True)

    @property
    def is_still(self) -> bool:
        return not self.is_stream and Path(self.source).suffix.lower() in IMAGE_SUFFIXES

    def start(self, after: FrameSource | None = None) -> FrameSource:
        # A webcam cannot be reopened until the previous reader has released it.
        self._previous = after
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def join(self, timeout: float) -> None:
        if self._thread.is_alive():
            self._thread.join(timeout)

    def latest(self) -> tuple[int, np.ndarray | None, str | None]:
        with self._lock:
            return self._sequence, self._frame, self._error

    def _publish(self, frame: np.ndarray) -> None:
        with self._lock:
            self._frame = frame
            self._sequence += 1

    def _fail(self, message: str) -> None:
        with self._lock:
            self._error = message

    def _run(self) -> None:
        if self._previous:
            self._previous.join(5)
            self._previous = None
        if self._stop.is_set():
            return
        if not self.source:
            self._fail("Enter a camera number, stream URL or file path.")
        elif self.is_still:
            try:
                self._publish(read_image(Path(self.source)))
            except MeasurementError as error:
                self._fail(str(error))
        else:
            self._capture()

    def _capture(self) -> None:
        if self.is_stream and not streams.can_connect(self.source):
            self.problem = UNREACHABLE
            self._fail("Cannot reach that address. Check the Wi-Fi and the address.")
            return
        capture = self._open()
        try:
            if not capture.isOpened():
                if self.is_stream:
                    self.problem = NO_VIDEO
                self._fail("Cannot open the camera or stream. Check the source and connect again.")
                return
            # Files would otherwise play as fast as they decode.
            delay = 0.0
            if Path(self.source).is_file():
                delay = 1 / (capture.get(cv2.CAP_PROP_FPS) or 30)
            while not self._stop.is_set():
                read, frame = capture.read()
                if not read:
                    self._fail("The video source ended or disconnected.")
                    return
                self._publish(frame)
                self._stop.wait(delay)
        finally:
            capture.release()

    def _open(self) -> cv2.VideoCapture:
        if self.is_stream:
            return self._open_stream()
        if not self.source.isdecimal():
            return cv2.VideoCapture(self.source)
        index = int(self.source)
        # DirectShow opens webcams in about a second; the Windows default can take twenty.
        capture = cv2.VideoCapture(index, cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY)
        if not capture.isOpened():
            capture.release()
            capture = cv2.VideoCapture(index)
        # Webcams default to 640x480. MJPG lets most of them deliver 720p at full frame rate.
        capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return capture

    def _open_stream(self) -> cv2.VideoCapture:
        # Without timeouts, a phone that locks or leaves the Wi-Fi blocks reading for 30 seconds.
        timeouts = [
            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
            STREAM_TIMEOUT_MS,
            cv2.CAP_PROP_READ_TIMEOUT_MSEC,
            STREAM_TIMEOUT_MS,
        ]
        capture = cv2.VideoCapture()
        for url in streams.candidates(self.source):
            if self._stop.is_set() or capture.open(url, cv2.CAP_FFMPEG, timeouts):
                break
        return capture
