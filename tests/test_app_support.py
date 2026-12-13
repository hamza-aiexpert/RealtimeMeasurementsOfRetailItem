import re

import cv2
import numpy as np
import pytest

from retail_measure import MarkerDetector, MeasurementError, units
from retail_measure.cli import main
from retail_measure.gui.settings import Preferences
from retail_measure.printable import POINTS_PER_CM, marker_pdf


@pytest.mark.parametrize(
    ("text", "unit", "cm"),
    [("10", "cm", 10), (" 9,8 ", "cm", 9.8), ("100", "mm", 10), ("2", "in", 5.08)],
)
def test_typed_lengths(text, unit, cm):
    assert units.to_cm(text, unit) == pytest.approx(cm)


@pytest.mark.parametrize("text", ["", "abc", "0", "-3", "nan", "inf", "1.2.3"])
def test_invalid_typed_lengths(text):
    assert units.to_cm(text, "cm") is None


def test_formatting():
    assert units.size(21, 14.8, "cm") == "21.0 x 14.8 cm"
    assert units.size(21, 14.8, "mm") == "210 x 148 mm"
    assert units.length(25.4, "in") == "10.0 in"
    assert units.editable(10, "cm") == "10"


@pytest.mark.parametrize("size", [5, 10, 15])
def test_pdf_prints_at_exact_size_and_is_detectable(size):
    pdf = marker_pdf(size)
    rectangles = re.findall(rb"^([\d.]+) ([\d.]+) ([\d.]+) [\d.]+ re$", pdf, re.M)
    x, y, w = np.array(rectangles, dtype=float).T
    assert x.max() + w[0] - x.min() == pytest.approx(size * POINTS_PER_CM, abs=0.02)

    page = np.full((792, 595), 255, np.uint8)
    for left, bottom, cell in zip(x, y, w, strict=True):
        first = (round(left), round(792 - bottom - cell))
        cv2.rectangle(page, first, (round(left + cell) - 1, round(792 - bottom) - 1), 0, -1)
    [marker] = MarkerDetector().detect(page)
    assert marker.id == 14


def test_pdf_cross_references_are_valid():
    pdf = marker_pdf(10)
    offsets = re.findall(rb"(\d{10}) 00000 n", pdf)
    for number, offset in enumerate(offsets, 1):
        assert pdf[int(offset) :].startswith(b"%d 0 obj" % number)


@pytest.mark.parametrize("size", [0, 2, 17, float("nan")])
def test_unprintable_size(size):
    with pytest.raises(MeasurementError):
        marker_pdf(size)


def test_cli_writes_pdf(tmp_path):
    output = tmp_path / "marker.pdf"
    assert main(["marker", "-o", str(output)]) == 0
    assert output.read_bytes().startswith(b"%PDF")


def test_preferences_round_trip(tmp_path):
    path = tmp_path / "nested" / "settings.json"
    saved = Preferences("in", 9.8, 2)
    saved.save(path)
    assert Preferences.load(path) == saved


@pytest.mark.parametrize(
    "content",
    ["", "[]", "{bad", '{"unit": "furlong"}', '{"unit": []}', '{"marker_cm": -2}', '{"camera": true}'],
)
def test_damaged_preferences_fall_back_to_defaults(tmp_path, content):
    path = tmp_path / "settings.json"
    path.write_text(content)
    assert Preferences.load(path) == Preferences()
