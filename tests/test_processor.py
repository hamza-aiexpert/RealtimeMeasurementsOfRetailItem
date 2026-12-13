import cv2
import numpy as np
import pytest

from retail_measure import Calibration, MarkerDetector
from retail_measure.gui import coach, example
from retail_measure.gui.processor import DISTANCE, SIZE, Settings, process
from retail_measure.gui.stabilizer import MIN_FRAMES, Stabilizer

RED = (30, 30, 200)


@pytest.fixture
def detector():
    return MarkerDetector()


def test_size_mode(scene, detector):
    frame = scene()
    view = process(frame, Settings(SIZE, 10, None), detector)
    assert view.tip.level == coach.GOOD
    assert len(view.items) == 1
    assert (view.annotated != frame).any()
    assert view.raw is frame


def test_distance_mode(scene, detector):
    view = process(scene(), Settings(DISTANCE, 10, Calibration(1000, 1280, 720, 10)), detector)
    assert view.distance_cm > 0
    assert view.tip.level == coach.GOOD


@pytest.mark.parametrize(
    ("brightness", "title"), [(15, "too dark"), (160, "Show your printed"), (253, "too bright")]
)
def test_tips_without_a_marker(detector, brightness, title):
    frame = np.full((720, 1280, 3), brightness, np.uint8)
    assert title in process(frame, Settings(SIZE, 10, None), detector).tip.title


def test_tip_to_place_an_item(scene, detector):
    assert "place your item" in process(scene(items=()), Settings(SIZE, 10, None), detector).tip.title


def test_tip_for_a_tiny_marker(scene, detector):
    frame = scene(items=(), marker_cm=2.2)
    assert "closer" in process(frame, Settings(SIZE, 2.2, None), detector).tip.title


def test_tip_for_a_missing_marker_size(scene, detector):
    assert "width" in process(scene(), Settings(SIZE, None, None), detector).tip.title


def test_tip_for_distance_setup(scene, detector):
    view = process(scene(), Settings(DISTANCE, 10, None), detector)
    assert "setup" in view.tip.title
    assert view.distance_cm is None


def test_calibration_from_another_camera_mode_becomes_a_tip(scene, detector):
    view = process(scene(), Settings(DISTANCE, 10, Calibration(1000, 640, 480, 10)), detector)
    assert "aspect ratio" in view.tip.detail


def test_live_reading_settles(scene, detector):
    stabilizer, frame, settings = Stabilizer(), scene(), Settings(SIZE, 10, None)
    tips = [process(frame, settings, detector, stabilizer).tip for _ in range(MIN_FRAMES)]
    assert [tip.level for tip in tips] == [coach.INFO] * (MIN_FRAMES - 1) + [coach.GOOD]


def test_live_reading_restarts_when_the_item_moves(scene, detector):
    stabilizer, settings = Stabilizer(), Settings(SIZE, 10, None)
    for _ in range(MIN_FRAMES):
        process(scene(items=((20, 12, 0, RED),)), settings, detector, stabilizer)
    moved = scene(items=((8, 6, 0, RED), (12, 9, 0, RED)))
    assert process(moved, settings, detector, stabilizer).tip.level == coach.INFO


def test_example_matches_its_stated_sizes(detector):
    settings = Settings(SIZE, example.MARKER_CM, None)
    items = process(example.example_image(), settings, detector).items
    expected = [(21, 14.8), (15, 11), (8.6, 5.4)]
    assert len(items) == len(expected)
    for item, (length, width) in zip(items, expected, strict=True):
        assert item.length_cm == pytest.approx(length, abs=0.1)
        assert item.width_cm == pytest.approx(width, abs=0.1)


def test_marker_from_elsewhere_asks_for_its_real_width(scene, detector):
    frame = scene()
    other = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    frame[100:280, 100:280] = cv2.aruco.generateImageMarker(other, 0, 180)[..., None]
    view = process(frame, Settings(SIZE, 10, None), detector)
    assert "really 10 cm" in view.tip.title
    assert len(view.items) == 1
