import cv2
import numpy as np
import pytest

from retail_measure import Calibration, Marker, MarkerDetector, MeasurementError
from retail_measure import calibrate, estimate_distance
from retail_measure.media import read_image

FOCAL = 1000.0
SHAPE = (720, 1280, 3)


def projected_marker(distance, tilt_degrees=0.0, shift=(0.0, 0.0)):
    square = np.float32([(-5, 5, 0), (5, 5, 0), (5, -5, 0), (-5, -5, 0)])
    camera = np.array([[FOCAL, 0, 639.5], [0, FOCAL, 359.5], [0, 0, 1]])
    rotation = np.array([np.pi + 0.0, 0, 0])
    tilt, _ = cv2.Rodrigues(np.array([0, np.radians(tilt_degrees), 0]))
    flip, _ = cv2.Rodrigues(rotation)
    vector, _ = cv2.Rodrigues(tilt @ flip)
    translation = np.array([*shift, distance], dtype=float)
    points, _ = cv2.projectPoints(square, vector, translation, camera, None)
    return Marker(14, points.reshape(4, 2).astype(np.float32))


@pytest.mark.parametrize("tilt", [0, 10, 20])
def test_calibration_recovers_focal_length(tilt):
    focal = calibrate(projected_marker(50, tilt), SHAPE, 50, 10).focal_px
    assert focal == pytest.approx(FOCAL, rel=0.003)


@pytest.mark.parametrize("tilt", [0, 15, 30, 45])
@pytest.mark.parametrize("distance", [30, 80, 200])
@pytest.mark.parametrize("shift", [(0, 0), (6, -4)])
def test_distance_is_independent_of_tilt_and_position(distance, tilt, shift):
    marker = projected_marker(distance, tilt, shift)
    calibration = Calibration(FOCAL, 1280, 720, 10)
    assert estimate_distance(marker, SHAPE, calibration) == pytest.approx(distance, rel=0.002)


def test_calibration_scales_and_rotates_with_resolution():
    calibration = Calibration(FOCAL, 1280, 720, 10)
    assert calibration.focal_for(640, 360) == FOCAL / 2
    assert calibration.focal_for(720, 1280) == FOCAL


def test_different_aspect_ratio_is_rejected():
    with pytest.raises(MeasurementError, match="aspect ratio"):
        Calibration(FOCAL, 1280, 720, 10).focal_for(640, 480)


def test_calibration_round_trip(tmp_path):
    path = tmp_path / "nested" / "calibration.json"
    calibration = Calibration(FOCAL, 1280, 720, 10)
    calibration.save(path)
    assert Calibration.load(path) == calibration


@pytest.mark.parametrize("content", ["", "{}", "[]", "not json", '{"focal_px": -1}'])
def test_corrupt_calibration(tmp_path, content):
    path = tmp_path / "calibration.json"
    path.write_text(content)
    with pytest.raises(MeasurementError, match="Invalid calibration"):
        Calibration.load(path)


def test_missing_calibration(tmp_path):
    with pytest.raises(MeasurementError, match="not calibrated"):
        Calibration.load(tmp_path / "missing.json")


# Limits are just above the measured error, so they catch regressions (see docs/accuracy.md).
@pytest.mark.parametrize(
    ("name", "recorded_cm", "limit"),
    [
        ("9in", 22.86, 0.07),
        ("1ft", 30.48, 0.05),
        ("1.5ft", 45.72, 0.05),
        ("3ft", 91.44, 0.07),
        ("113in", 287.02, 0.07),
    ],
)
def test_real_photos(photos, name, recorded_cm, limit):
    detector = MarkerDetector()
    reference = read_image(photos / "76in.jpg")
    calibration = calibrate(detector.find_reference(reference), reference.shape, 193.04, 17)
    image = read_image(photos / f"{name}.jpg")
    distance = estimate_distance(detector.find_reference(image), image.shape, calibration)
    assert distance == pytest.approx(recorded_cm, rel=limit)
