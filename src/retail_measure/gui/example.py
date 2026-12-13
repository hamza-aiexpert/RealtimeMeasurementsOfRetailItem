"""A built-in example, so people can try the app before printing anything."""

from __future__ import annotations

import cv2
import numpy as np

from ..distance import Calibration
from ..markers import DEFAULT_DICTIONARY, DEFAULT_MARKER_ID, DICTIONARIES

MARKER_CM = 10.0
CALIBRATION = Calibration(1100.0, 1280, 720, MARKER_CM)

_PX_PER_CM = 17
_TABLE = (206, 214, 218)


def _rotated_box(image: np.ndarray, center, size_cm, angle: float, color) -> None:
    # Exact pixel coverage. OpenCV's fill functions would make every item about 2 mm too big.
    height, width = image.shape[:2]
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    dx, dy = x - center[0] + 0.5, y - center[1] + 0.5
    cos, sin = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    outside = np.maximum(
        np.abs(dx * cos + dy * sin) - size_cm[0] * _PX_PER_CM / 2,
        np.abs(dy * cos - dx * sin) - size_cm[1] * _PX_PER_CM / 2,
    )
    coverage = np.clip(0.5 - outside, 0, 1)[..., None]
    image[:] = np.rint(image * (1 - coverage) + np.array(color) * coverage).astype(np.uint8)


def example_image() -> np.ndarray:
    """A notebook (21 x 14.8 cm), a card (8.6 x 5.4 cm) and a box (15 x 11 cm)."""
    image = np.full((720, 1280, 3), _TABLE, np.uint8)

    side = round(MARKER_CM * _PX_PER_CM)
    dictionary = cv2.aruco.getPredefinedDictionary(DICTIONARIES[DEFAULT_DICTIONARY])
    image[95:135 + side, 125:165 + side] = 248
    image[115:115 + side, 145:145 + side] = cv2.aruco.generateImageMarker(
        dictionary, DEFAULT_MARKER_ID, side
    )[..., None]

    _rotated_box(image, (680, 255), (21, 14.8), 8, (120, 72, 38))
    _rotated_box(image, (680, 255), (15, 3), 8, (150, 100, 60))
    _rotated_box(image, (330, 510), (8.6, 5.4), -12, (60, 60, 190))
    _rotated_box(image, (990, 500), (15, 11), -5, (70, 125, 175))
    _rotated_box(image, (990, 500), (15, 1.6), -5, (90, 150, 200))

    corners = np.float32([(0, 0), (1280, 0), (1280, 720), (0, 720)])
    tilted = np.float32([(45, 20), (1235, 20), (1280, 720), (0, 720)])
    return cv2.warpPerspective(
        image,
        cv2.getPerspectiveTransform(corners, tilted),
        (1280, 720),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=_TABLE,
    )
