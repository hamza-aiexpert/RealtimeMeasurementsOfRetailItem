"""What the app does with each frame, independent of Kivy."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import annotate, units
from ..distance import Calibration, estimate_distance
from ..errors import MeasurementError
from ..markers import DEFAULT_DICTIONARY, Marker, MarkerDetector
from ..measurement import ItemMeasurement, SizeMeasurer
from . import coach
from .stabilizer import Stabilizer

SIZE = "size"
DISTANCE = "distance"


@dataclass(frozen=True)
class Settings:
    mode: str
    marker_cm: float | None
    calibration: Calibration | None
    unit: str = "cm"


@dataclass(frozen=True)
class View:
    raw: np.ndarray
    annotated: np.ndarray
    tip: coach.Tip
    items: tuple[ItemMeasurement, ...] = ()
    distance_cm: float | None = None


def process(
    frame: np.ndarray,
    settings: Settings,
    detector: MarkerDetector,
    stabilizer: Stabilizer | None = None,
) -> View:
    """Analyze one frame. Pass a stabilizer for live video and none for a still image."""
    if settings.marker_cm is None:
        tip = coach.Tip(coach.WARNING, "Enter your marker's width", "Measure the black square with a ruler.")
        return View(frame, frame, tip)
    markers = detector.detect(frame)
    if not markers:
        if stabilizer:
            stabilizer.update([], 1)
        return View(frame, frame, coach.no_marker(frame))

    marker = max(markers, key=lambda found: found.side_px)
    try:
        if settings.mode == SIZE:
            return _size(frame, marker, settings, detector, stabilizer)
        return _distance(frame, marker, settings)
    except MeasurementError as error:
        return View(frame, frame, coach.Tip(coach.WARNING, "Can't measure yet", str(error)))


def _size(
    frame: np.ndarray,
    marker: Marker,
    settings: Settings,
    detector: MarkerDetector,
    stabilizer: Stabilizer | None,
) -> View:
    marker, items = SizeMeasurer(settings.marker_cm, detector).measure(frame, marker)
    steady = True
    if stabilizer:
        items, steady = stabilizer.update(items, max(frame.shape[:2]))
    labels = [
        f"{number}:  {units.size(item.length_cm, item.width_cm, settings.unit)}"
        for number, item in enumerate(items, 1)
    ]
    # This app did not make the marker, so it may well not be the size that was typed in.
    unverified = None
    if marker.dictionary != DEFAULT_DICTIONARY:
        unverified = f"{units.editable(settings.marker_cm, settings.unit)} {settings.unit}"
    tip = coach.for_size(frame, marker, len(items), steady, unverified)
    return View(frame, annotate.draw_sizes(frame, marker, items, labels), tip, tuple(items))


def _distance(frame: np.ndarray, marker: Marker, settings: Settings) -> View:
    tip = coach.for_distance(frame, marker, settings.calibration is not None)
    if settings.calibration is None:
        return View(frame, annotate.draw_marker(frame, marker), tip)
    value = estimate_distance(marker, frame.shape, settings.calibration, settings.marker_cm)
    label = units.length(value, settings.unit)
    return View(frame, annotate.draw_distance(frame, marker, value, label), tip, distance_cm=value)
