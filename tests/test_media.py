import time

import cv2
import numpy as np
import pytest

from retail_measure import MeasurementError
from retail_measure.media import FrameSource, read_image, write_image


def wait_for(source, ready):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        state = source.latest()
        if ready(state):
            return state
        time.sleep(0.02)
    pytest.fail("The source did not respond in time.")


def test_unicode_path(tmp_path, scene):
    path = tmp_path / "ناپ café.png"
    image = scene()
    write_image(path, image)
    assert np.array_equal(read_image(path), image)


@pytest.mark.parametrize("content", [b"", b"not an image"])
def test_invalid_image(tmp_path, content):
    path = tmp_path / "bad.jpg"
    path.write_bytes(content)
    with pytest.raises(MeasurementError):
        read_image(path)


def test_unsupported_output(tmp_path, scene):
    with pytest.raises(MeasurementError):
        write_image(tmp_path / "result.txt", scene())


def test_still_image_source(tmp_path, scene):
    path = tmp_path / "still.png"
    write_image(path, scene())
    _, frame, error = wait_for(FrameSource(str(path)).start(), lambda state: state[0])
    assert frame is not None and error is None


def test_video_source_plays_to_the_end(tmp_path, scene):
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 30, (1280, 720))
    frame = scene()
    for _ in range(8):
        writer.write(frame)
    writer.release()
    count, last, error = wait_for(FrameSource(str(path)).start(), lambda state: state[2])
    assert count == 8 and last is not None and "ended" in error


@pytest.mark.parametrize("name", ["", "missing.avi", "missing.png"])
def test_unavailable_source(name):
    assert wait_for(FrameSource(name).start(), lambda state: state[2])[2]


def test_reopening_a_camera_waits_for_its_release(monkeypatch):
    events = []

    class SlowCamera:
        def __init__(self):
            events.append("open")

        def isOpened(self):
            return True

        def read(self):
            time.sleep(0.01)
            return True, np.zeros((4, 4, 3), np.uint8)

        def release(self):
            time.sleep(0.3)
            events.append("release")

    monkeypatch.setattr(FrameSource, "_open", lambda self: SlowCamera())
    first = FrameSource("0").start()
    wait_for(first, lambda state: state[0])
    first.stop()
    second = FrameSource("0").start(after=first)
    wait_for(second, lambda state: state[0])
    second.stop()
    second.join(5)
    assert events == ["open", "release", "open", "release"]
