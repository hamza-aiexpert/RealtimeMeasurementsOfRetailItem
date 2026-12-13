"""Turn what the camera sees into one plain-language tip."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from ..markers import Marker

GOOD, INFO, WARNING = "good", "info", "warning"

SMALL_MARKER = 0.035  # of the frame's long side
STEEP_TILT = 0.75  # shortest marker side over the longest
DARK, GLARE = 55, 240  # mean brightness
TOO_MANY_ITEMS = 6


@dataclass(frozen=True)
class Tip:
    level: str
    title: str
    detail: str


def no_marker(frame: np.ndarray) -> Tip:
    # A sparse sample is enough to judge the lighting.
    brightness = cv2.cvtColor(frame[::8, ::8].copy(), cv2.COLOR_BGR2GRAY).mean()
    if brightness < DARK:
        return Tip(WARNING, "It's too dark", "Turn on a light or move closer to a window.")
    if brightness > GLARE:
        return Tip(WARNING, "It's too bright", "Avoid direct light and glare on the paper.")
    return Tip(
        INFO,
        "Show your printed marker",
        "The whole black square and its white border must be visible.",
    )


def _marker_problem(frame: np.ndarray, marker: Marker) -> Tip | None:
    if marker.side_px < SMALL_MARKER * max(frame.shape[:2]):
        return Tip(WARNING, "Move a little closer", "The marker looks too small to measure accurately.")
    sides = np.linalg.norm(marker.corners - np.roll(marker.corners, -1, axis=0), axis=1)
    if sides.min() < STEEP_TILT * sides.max():
        return Tip(WARNING, "Point the camera straighter", "A steep angle makes the result less accurate.")
    return None


def for_size(
    frame: np.ndarray, marker: Marker, count: int, steady: bool, unverified_width: str | None = None
) -> Tip:
    if problem := _marker_problem(frame, marker):
        return problem
    if not count:
        return Tip(
            INFO,
            "Now place your item beside the marker",
            "Keep all of it in view, not touching the marker, on a plain surface of a different color.",
        )
    if count > TOO_MANY_ITEMS:
        return Tip(WARNING, "The background looks busy", "Clear the table or use a plain sheet underneath.")
    if not steady:
        return Tip(INFO, "Hold still...", "Waiting for a steady reading.")
    if unverified_width:
        return Tip(
            WARNING,
            f"Correct only if the black square is really {unverified_width} wide",
            "Hold a ruler to it. Screens rarely show the stated size. Press Change to enter the real width.",
        )
    return Tip(GOOD, "Ready", "For a thick item, raise the marker to the height of the item's top.")


def for_distance(frame: np.ndarray, marker: Marker, calibrated: bool) -> Tip:
    if problem := _marker_problem(frame, marker):
        return problem
    if not calibrated:
        return Tip(
            INFO,
            "Marker found. One setup step is left",
            "Measure from the camera to the marker with a tape, type it in, then press Set up.",
        )
    return Tip(GOOD, "Ready", "This is the distance from the camera to the center of the marker.")
