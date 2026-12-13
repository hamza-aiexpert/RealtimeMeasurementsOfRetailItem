"""Kivy desktop app."""

from __future__ import annotations

import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import cv2
from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics.texture import Texture
from kivy.lang import Builder
from kivy.logger import Logger
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, ObjectProperty
from kivy.properties import OptionProperty, StringProperty

from .. import streams, units
from ..distance import Calibration, calibrate
from ..errors import MeasurementError
from ..markers import AUTO, DEFAULT_DICTIONARY, DEFAULT_MARKER_ID, MarkerDetector
from ..media import NO_VIDEO, UNREACHABLE, FrameSource, write_image
from ..printable import marker_pdf
from . import coach, example, system, widgets
from .processor import DISTANCE, SIZE, Settings, View, process
from .settings import Preferences
from .stabilizer import Stabilizer

HERE = Path(__file__).parent
REFRESH_HZ = 30
PREVIEW_SIDE = 1600  # bigger photos are shown scaled down but measured and saved in full
NOTICE_SECONDS = 4
SLOW_CONNECTION_SECONDS = 6
CAMERAS_TO_TRY = 4

CAMERA, FILE, PHONE, EXAMPLE = "camera", "file", "phone", "example"
FAILURES = {
    CAMERA: (
        "The camera isn't available",
        "Close other apps that use it, such as Zoom or Teams, and check that it is plugged in "
        "and allowed in your privacy settings.",
    ),
    PHONE: ("The phone camera isn't available", "Press Phone to check the address."),
    UNREACHABLE: (
        "Can't reach your phone",
        "Check that the camera app's server is running, both devices are on the same Wi-Fi, "
        "and the numbers match the ones on the phone.",
    ),
    NO_VIDEO: (
        "Connected, but found no video",
        "If the app has a login, type name:password@ before the numbers. "
        "Otherwise type the app's full video address.",
    ),
    FILE: (
        "Can't open that file",
        "Use a JPG or PNG photo, or an MP4 video. iPhone HEIC photos must be saved as JPG first.",
    ),
}


class RetailMeasureApp(App):
    title = "Retail Measure"
    icon_path = str(HERE / "assets" / "icon.png")

    page = StringProperty("home")
    mode = OptionProperty(SIZE, options=[SIZE, DISTANCE])
    source_kind = StringProperty(CAMERA)
    camera_number = NumericProperty(1)

    unit = StringProperty("cm")
    marker_text = StringProperty()
    marker_label = StringProperty()
    marker_valid = BooleanProperty(True)
    print_cm = NumericProperty(10)

    preview = ObjectProperty(None, allownone=True)
    paused = BooleanProperty(False)
    can_pause = BooleanProperty(False)
    failed = BooleanProperty(False)
    empty_title = StringProperty()
    empty_detail = StringProperty()

    tip_level = StringProperty(coach.INFO)
    tip_title = StringProperty()
    tip_detail = StringProperty()
    results = ListProperty()
    results_hint = StringProperty()
    show_setup = BooleanProperty(False)
    can_redo_setup = BooleanProperty(False)
    notice = StringProperty()

    def __init__(
        self,
        source: str | None,
        marker_cm: float | None,
        detector: MarkerDetector,
        calibration_path: Path,
        settings_path: Path,
        output_folder: Path,
        dictionary: str = AUTO,
    ):
        super().__init__()
        self.preferences = Preferences.load(settings_path)
        if marker_cm:
            self.preferences.marker_cm = marker_cm
        self.settings_path = settings_path
        self.calibration_path = calibration_path
        self.output_folder = output_folder
        self.detector = detector
        self.dictionary = DEFAULT_DICTIONARY if dictionary == AUTO else dictionary  # for printing
        self.initial_source = source

        self.calibration: Calibration | None = None
        self.source: FrameSource | None = None
        self._last_source: FrameSource | None = None
        self.view: View | None = None
        self._redoing_setup = False
        self._address = ""  # the current file or phone address
        self._phone_address = ""  # kept for this session only, as it can contain a password
        self._example = None
        self._stabilizer = Stabilizer()
        self._connected_at = 0.0
        self._worker = ThreadPoolExecutor(max_workers=1)
        self._job: Future[View] | None = None
        self._job_key: tuple | None = None
        self._shown_key: tuple | None = None
        self._notice_event = None

        self.unit = self.preferences.unit
        self.camera_number = self.preferences.camera + 1
        if self.preferences.marker_cm in (5, 15):
            self.print_cm = self.preferences.marker_cm
        self._refresh_marker()

    # Lifecycle

    def build(self):
        self.icon = self.icon_path
        for name in ("components", "home", "marker", "measure", "tips"):
            Builder.load_file(str(HERE / "kv" / f"{name}.kv"))
        return Builder.load_file(str(HERE / "kv" / "main.kv"))

    def on_start(self) -> None:
        Window.bind(on_drop_file=self._on_drop)
        if self.calibration_path.exists():
            try:
                self.calibration = Calibration.load(self.calibration_path)
            except MeasurementError:
                self.notify("The saved distance setup was damaged. Please set it up again.")
        Clock.schedule_interval(self._tick, 1 / REFRESH_HZ)
        self._refresh_panel()
        if self.initial_source is not None:
            self.open_source(self.initial_source)

    def on_stop(self) -> None:
        self._save_preferences()
        if last := self._disconnect():
            last.join(2)
        self._worker.shutdown(wait=False, cancel_futures=True)

    # Navigation

    def go(self, page: str) -> None:
        previous, self.page = self.page, page
        self.notice = ""
        measuring = page in (SIZE, DISTANCE)
        self.root.ids.pages.current = "measure" if measuring else page
        if not measuring:
            # Switch the webcam off as soon as it isn't needed.
            if previous in (SIZE, DISTANCE):
                self._disconnect()
            return
        self.mode = page
        self._redoing_setup = self.paused = False
        self._reset_reading()
        if previous not in (SIZE, DISTANCE):
            self.retry()
        self._refresh_panel()

    def open_source(self, source: str) -> None:
        source = source.strip()
        if source.isdecimal():
            self.source_kind = CAMERA
            self.camera_number = int(source) + 1
        else:
            is_phone = streams.is_address(source)
            self.source_kind = PHONE if is_phone else FILE
            self._address = source
            if is_phone:
                self._phone_address = source
        if self.page in (SIZE, DISTANCE):
            self.retry()
        else:
            self.go(SIZE)

    def try_example(self) -> None:
        self.source_kind = EXAMPLE
        self.go(SIZE)

    # Sources

    def use_camera(self) -> None:
        if self.source_kind == CAMERA and self.preview:
            self.next_camera()  # pressing the active button again cycles through cameras
            return
        self.source_kind = CAMERA
        self.retry()

    def next_camera(self) -> None:
        self.source_kind = CAMERA
        self.camera_number = self.camera_number % CAMERAS_TO_TRY + 1
        self.retry()

    def open_photo(self) -> None:
        if path := system.choose_media():
            self.open_source(path)

    def show_phone_dialog(self) -> None:
        widgets.PhoneDialog(address=self._phone_address).open()

    def use_phone(self, address: str) -> None:
        self.open_source(streams.normalize_address(address))

    def use_example(self) -> None:
        self.source_kind = EXAMPLE
        self.retry()

    def retry(self) -> None:
        previous = self._disconnect()
        self.empty_title, self.empty_detail = "Starting...", "This takes a few seconds."
        self._set_tip(coach.Tip(coach.INFO, "Getting ready", "Your picture will appear shortly."))
        if self.source_kind == EXAMPLE:
            if self._example is None:
                self._example = example.example_image()
        else:
            address = str(self.camera_number - 1) if self.source_kind == CAMERA else self._address
            self.source = FrameSource(address).start(after=previous)
            self._connected_at = time.monotonic()
        self.can_pause = self.source is not None and not self.source.is_still
        self._refresh_marker()
        self._refresh_panel()

    def _disconnect(self) -> FrameSource | None:
        if self.source:
            self.source.stop()
            # Remembered across pages: reopening a webcam must wait until it has been released.
            self._last_source, self.source = self.source, None
        self.view = self.preview = None
        self.paused = self.failed = self.can_pause = False
        self._reset_reading()
        self._refresh_panel()
        return self._last_source

    def _reset_reading(self) -> None:
        self._job = self._shown_key = None
        self._stabilizer = Stabilizer()

    def _on_drop(self, _window, filename: bytes, *_position) -> None:
        self.open_source(filename.decode("utf-8"))

    # Frame loop

    @property
    def _active_calibration(self) -> Calibration | None:
        return example.CALIBRATION if self.source_kind == EXAMPLE else self.calibration

    @property
    def _active_marker_cm(self) -> float | None:
        if self.source_kind == EXAMPLE:
            return example.MARKER_CM
        return self.preferences.marker_cm if self.marker_valid else None

    def _tick(self, _elapsed: float) -> None:
        if self.page not in (SIZE, DISTANCE):
            return
        if self._job is not None:
            if not self._job.done():
                return
            try:
                view = self._job.result()
            except Exception:
                Logger.exception("RetailMeasure: could not process a frame")
                self._set_tip(coach.Tip(coach.WARNING, "Couldn't read this picture", "Try another one."))
            else:
                if not self.paused:
                    self._show(view)
            self._shown_key, self._job = self._job_key, None
        if self.paused:
            return

        if self.source_kind == EXAMPLE:
            sequence, frame, still = 0, self._example, True
        elif self.source:
            sequence, frame, error = self.source.latest()
            still = self.source.is_still
            if error:
                self._show_failure(has_picture=frame is not None)
                # A video that has ended keeps its last measured picture.
                if frame is None or self._shown_key is not None:
                    return
            elif frame is None:
                if time.monotonic() - self._connected_at > SLOW_CONNECTION_SECONDS:
                    self.empty_title = "Still trying to connect..."
                    self.empty_detail = "Some cameras and Wi-Fi connections need up to 30 seconds."
                return
        else:
            return
        if frame is None:
            return

        settings = Settings(self.mode, self._active_marker_cm, self._active_calibration, self.unit)
        key = (self.source, self.source_kind, sequence, settings)
        if key != self._shown_key:
            self._job_key = key
            stabilizer = None if still else self._stabilizer
            self._job = self._worker.submit(process, frame, settings, self.detector, stabilizer)

    def _show_failure(self, has_picture: bool) -> None:
        if has_picture:
            detail = "Choose a source above to continue."
            if self.source_kind == PHONE:
                detail = "The phone may have locked or left the Wi-Fi. Press Phone, then Connect."
            self._set_tip(coach.Tip(coach.INFO, "The video stopped", detail))
            self.can_pause = False
            return
        title, detail = FAILURES[self.source.problem or self.source_kind]
        self.failed = True
        self.can_pause = False
        self.empty_title, self.empty_detail = title, detail
        self._set_tip(coach.Tip(coach.WARNING, title, "You can also open a photo or try the example."))

    def _show(self, view: View) -> None:
        self.view = view
        if self.source_kind == CAMERA:
            self.preferences.camera = self.camera_number - 1  # only remember cameras that work
        image = view.annotated
        scale = PREVIEW_SIDE / max(image.shape[:2])
        if scale < 1:
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        height, width = image.shape[:2]
        texture = self.preview
        if texture is None or texture.size != (width, height):
            texture = Texture.create(size=(width, height), colorfmt="bgr")
        texture.blit_buffer(image[::-1].tobytes(), colorfmt="bgr", bufferfmt="ubyte")
        self.preview = texture
        self.property("preview").dispatch(self)  # same texture object, new pixels
        self.root.canvas.ask_update()
        self._set_tip(view.tip)
        self._refresh_panel()

    def _set_tip(self, tip: coach.Tip) -> None:
        self.tip_level, self.tip_title, self.tip_detail = tip.level, tip.title, tip.detail

    def _refresh_panel(self) -> None:
        distance_mode = self.mode == DISTANCE
        calibrated = self._active_calibration is not None
        self.show_setup = distance_mode and (not calibrated or self._redoing_setup)
        self.can_redo_setup = distance_mode and not self.show_setup and self.source_kind != EXAMPLE

        rows: list[tuple[str, str]] = []
        if self.view and distance_mode and self.view.distance_cm is not None:
            rows = [("Camera to marker", units.length(self.view.distance_cm, self.unit))]
        elif self.view and not distance_mode:
            rows = [
                (f"Item {number}", units.size(item.length_cm, item.width_cm, self.unit))
                for number, item in enumerate(self.view.items, 1)
            ]
        self.results = rows
        if rows:
            self.results_hint = ""
        elif self.show_setup:
            self.results_hint = "A one-time setup teaches the app about your camera."
        elif distance_mode:
            self.results_hint = "The distance appears here when the marker is in view."
        else:
            self.results_hint = "Sizes appear here when the marker and an item are in view."

    # Marker and units

    def _refresh_marker(self) -> None:
        self.marker_text = units.editable(self.preferences.marker_cm, self.unit)
        self.marker_valid = True
        size = example.MARKER_CM if self.source_kind == EXAMPLE else self.preferences.marker_cm
        self.marker_label = f"{units.editable(size, self.unit)} {self.unit}"

    def set_marker_text(self, text: str) -> None:
        if text == self.marker_text:
            return  # our own update, not typing
        value = units.to_cm(text, self.unit)
        self.marker_valid = value is not None
        if value is not None:
            self.preferences.marker_cm = value
            self.marker_text = text
            self.marker_label = f"{units.editable(value, self.unit)} {self.unit}"
            self._save_preferences()

    def set_unit(self, unit: str) -> None:
        self.unit = self.preferences.unit = unit
        self._refresh_marker()
        self._refresh_panel()
        self._save_preferences()

    def print_marker(self) -> None:
        size = self.print_cm
        marker_id = self.detector.marker_id
        if marker_id is None:
            marker_id = DEFAULT_MARKER_ID
        path = self.output_folder / f"Marker {size:g} cm.pdf"
        try:
            data = marker_pdf(size, marker_id, self.dictionary)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        except PermissionError:
            # Windows PDF viewers lock an open file, which is then already the right page.
            if not path.exists():
                self.notify(f"Couldn't save to {path.parent}.")
                return
        except (MeasurementError, OSError) as error:
            self.notify(f"Couldn't create the page: {error}")
            return
        self.preferences.marker_cm = float(size)
        self._refresh_marker()
        self._save_preferences()
        if system.open_path(path):
            self.notify('Print it at "Actual size", then check it with a ruler.')
        else:
            self.notify(f"Saved to {path}. Open that file to print it.")

    def _save_preferences(self) -> None:
        try:
            self.preferences.save(self.settings_path)
        except OSError:
            Logger.exception("RetailMeasure: could not save settings")

    # Actions

    def set_up_distance(self, text: str) -> None:
        known = units.to_cm(text, self.unit)
        if known is None:
            self.notify("Type the distance you measured with the tape.")
        elif self.view is None:
            self.notify("Wait for the picture to appear first.")
        elif self._active_marker_cm is None:
            self.notify("Enter your marker's width on the My marker page first.")
        else:
            frame = self.view.raw
            try:
                marker = self.detector.find_reference(frame)
                self.calibration = calibrate(marker, frame.shape, known, self._active_marker_cm)
                self.calibration.save(self.calibration_path)
            except MeasurementError as error:
                self.notify(str(error))
                return
            except OSError:
                self.notify("Setup works for now but couldn't be saved for next time.")
            else:
                self.notify("All set. Move the camera or marker to measure a distance.")
            self._redoing_setup = self.paused = False
            self._reset_reading()
            self._refresh_panel()

    def redo_setup(self) -> None:
        self._redoing_setup = True
        self._refresh_panel()

    def copy_results(self) -> None:
        Clipboard.copy("\n".join(f"{name}: {value}" for name, value in self.results))
        self.notify("Copied. You can paste it anywhere.")

    def save_picture(self) -> None:
        if self.view is None:
            return
        path = self.output_folder / f"Measurement {time.strftime('%Y-%m-%d %H.%M.%S')}.png"
        try:
            write_image(path, self.view.annotated)
        except MeasurementError as error:
            self.notify(str(error))
        else:
            self.notify(f"Saved to {path}")

    def notify(self, text: str) -> None:
        self.notice = text
        if self._notice_event:
            self._notice_event.cancel()
        self._notice_event = Clock.schedule_once(lambda _: setattr(self, "notice", ""), NOTICE_SECONDS)
