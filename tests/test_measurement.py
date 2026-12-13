import cv2
import numpy as np
import pytest

from retail_measure import MeasurementError, SizeMeasurer

TOLERANCE = 0.02
DARK = (40, 60, 90)


def assert_sizes(image, *expected, marker_cm=10.0):
    _, items = SizeMeasurer(marker_cm).measure(image)
    assert len(items) == len(expected)
    for item, (length, width) in zip(items, expected, strict=True):
        assert item.length_cm == pytest.approx(length, rel=TOLERANCE)
        assert item.width_cm == pytest.approx(width, rel=TOLERANCE)


@pytest.mark.parametrize("tilt", [0, 0.03, 0.06, 0.1, 0.15])
def test_size_is_independent_of_camera_tilt(scene, tilt):
    assert_sizes(scene(tilt=tilt), (25, 16))


@pytest.mark.parametrize("angle", [10, 30, 45, 75, 90])
def test_rotated_item(scene, angle):
    assert_sizes(scene(items=((22, 12, angle, DARK),)), (22, 12))


@pytest.mark.parametrize("marker_cm", [5, 7.5, 12])
def test_marker_size_is_configurable(scene, marker_cm):
    assert_sizes(scene(marker_cm=marker_cm), (25, 16), marker_cm=marker_cm)


@pytest.mark.parametrize("color", [(20, 20, 20), (30, 30, 200), (150, 150, 150), (200, 120, 20)])
def test_item_colors(scene, color):
    assert_sizes(scene(items=((25, 16, 0, color),)), (25, 16))


def test_light_item_on_dark_background(scene):
    assert_sizes(scene(items=((25, 16, 0, (230, 230, 230)),), background=60), (25, 16))


def test_several_items_are_sorted_by_area(scene):
    image = scene(items=((8, 6, 0, DARK), (18, 11, 20, (30, 30, 200)), (12, 9, 0, (20, 20, 20))))
    assert_sizes(image, (18, 11), (12, 9), (8, 6))


@pytest.mark.parametrize(
    "conditions", [{"gradient": 0.25}, {"noise": 4}, {"blur": 5}, {"gradient": 0.15, "noise": 3}]
)
def test_imperfect_capture(scene, conditions):
    assert_sizes(scene(**conditions), (25, 16))


@pytest.mark.parametrize("background", [60, 225, 250])
def test_marker_is_not_reported_as_an_item(scene, background):
    assert_sizes(scene(items=(), background=background))


def test_item_cut_off_by_the_frame_is_ignored(scene):
    assert_sizes(scene(items=((60, 16, 0, DARK),)))


def test_high_resolution_image(scene):
    assert_sizes(scene().repeat(3, axis=0).repeat(3, axis=1), (25, 16))


def test_missing_marker():
    with pytest.raises(MeasurementError, match="No reference marker"):
        SizeMeasurer().measure(np.full((480, 640, 3), 200, np.uint8))


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_invalid_marker_size(value):
    with pytest.raises(MeasurementError):
        SizeMeasurer(value)


def screen_scene(item=True, dictionary=cv2.aruco.DICT_4X4_1000, text=False):
    """A tablet showing a marker, lying on patterned fabric, optionally with an item on it."""
    random = np.random.default_rng(3)
    image = np.full((480, 640, 3), (120, 125, 130), np.uint8)
    for _ in range(170):
        center = (int(random.integers(0, 640)), int(random.integers(0, 480)))
        axes = (int(random.integers(8, 38)), int(random.integers(5, 22)))
        color = tuple(int(value) for value in random.integers(20, 210, 3))
        cv2.ellipse(image, center, axes, float(random.integers(0, 180)), 0, 360, color, -1)
    image[135:325, 110:430] = 20  # bezel
    image[150:310, 135:405] = (215, 235, 235)  # screen
    marker = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(dictionary), 0, 96)
    image[182:278, 175:271] = marker[..., None]
    if text:
        for x in range(160, 398, 7):
            image[160:164, x : x + 4] = 60
            image[296:299, x : x + 4] = 90
    if item:
        image[190:270, 315:347] = (25, 25, 25)
    return image


@pytest.mark.parametrize("text", [False, True])
def test_item_on_a_screen_over_patterned_fabric(text):
    # The marker is 96 px and 6 cm, so the 80 x 32 px item is 5 x 2 cm.
    assert_sizes(screen_scene(text=text), (5, 2), marker_cm=6)


def test_pattern_is_not_measured_when_the_screen_is_empty():
    assert_sizes(screen_scene(item=False), marker_cm=6)


@pytest.mark.parametrize(
    "name", ["4X4_50", "4X4_1000", "5X5_100", "6X6_250", "7X7_1000"]
)
def test_markers_from_other_generators(name):
    dictionary = getattr(cv2.aruco, f"DICT_{name}")
    assert_sizes(screen_scene(dictionary=dictionary), (5, 2), marker_cm=6)


def test_blurred_two_tone_item_has_no_halo():
    image = screen_scene(item=False)
    image[190:270, 315:347] = (25, 25, 25)
    image[178:190, 323:339] = (190, 190, 90)  # a pale loop on one end
    image = cv2.GaussianBlur(image, (5, 5), 0)
    _, [item] = SizeMeasurer(6).measure(image)
    assert item.length_cm == pytest.approx(92 / 16, abs=0.09)
    assert item.width_cm == pytest.approx(32 / 16, abs=0.09)
