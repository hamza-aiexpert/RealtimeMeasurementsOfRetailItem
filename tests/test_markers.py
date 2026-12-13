import re

import cv2
import numpy as np
import pytest

from retail_measure import MarkerDetector, MeasurementError
from retail_measure.markers import DICTIONARIES, marker_svg


@pytest.mark.parametrize("dictionary", DICTIONARIES)
def test_printed_marker_is_detectable(dictionary):
    svg = marker_svg(10, 14, dictionary)
    total = int(re.search(r'viewBox="0 0 (\d+)', svg).group(1))
    cells = np.full((total, total), 255, np.uint8)
    for x, y in re.findall(r"M(\d+) (\d+)h1v1", svg):
        cells[int(y), int(x)] = 0
    [marker] = MarkerDetector(dictionary).detect(cells.repeat(40, axis=0).repeat(40, axis=1))
    assert marker.id == 14


def test_printed_size_is_exact():
    svg = marker_svg(10)
    # 9 cells make up the 100 mm square and one more cell of margin is added on each side.
    assert float(re.search(r'width="([\d.]+)mm"', svg).group(1)) == pytest.approx(100 * 11 / 9)


def test_marker_id_filter(scene):
    assert MarkerDetector(marker_id=14).detect(scene())
    assert not MarkerDetector(marker_id=3).detect(scene())


@pytest.mark.parametrize("marker_id", [-1, 250])
def test_invalid_id(marker_id):
    with pytest.raises(MeasurementError):
        marker_svg(10, marker_id)


def test_unknown_dictionary():
    with pytest.raises(MeasurementError):
        MarkerDetector("9X9_1")


def test_random_patterns_are_not_markers():
    random, detector = np.random.default_rng(0), MarkerDetector()
    modes = (cv2.INTER_NEAREST, cv2.INTER_LINEAR, cv2.INTER_CUBIC)
    for _ in range(400):
        cells = random.integers(0, 255, (*random.integers(8, 90, 2), 3), np.uint8)
        image = cv2.resize(cells, (640, 480), interpolation=modes[random.integers(3)])
        assert not detector.detect(image)
