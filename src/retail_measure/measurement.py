"""Convert item outlines in pixels to dimensions in centimeters."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .errors import require_positive
from .markers import DEFAULT_MARKER_CM, Marker, MarkerDetector
from .segmentation import find_items


@dataclass(frozen=True)
class ItemMeasurement:
    length_cm: float  # the longer side
    width_cm: float  # the shorter side
    box: np.ndarray  # 4x2 rectangle in image coordinates


class SizeMeasurer:
    """Measure flat items that lie in the same plane as the reference marker.

    The marker's four corners define a homography from the image to that plane, so,
    unlike a pixels-per-cm ratio, the result stays valid when the camera is tilted.
    """

    def __init__(self, marker_cm: float = DEFAULT_MARKER_CM, detector: MarkerDetector | None = None):
        self.marker_cm = require_positive(marker_cm, "Marker size")
        self.detector = detector or MarkerDetector()

    def measure(
        self, image: np.ndarray, marker: Marker | None = None
    ) -> tuple[Marker, list[ItemMeasurement]]:
        if marker is None:
            marker = self.detector.find_reference(image)
        side = self.marker_cm
        plane = np.array([(0, 0), (side, 0), (side, side), (0, side)], dtype=np.float32)
        to_plane = cv2.getPerspectiveTransform(marker.corners, plane)
        to_image = np.linalg.inv(to_plane)

        items = []
        for outline in find_items(image, exclude=[marker.corners]):
            # Points beyond the plane's horizon change sign and have no physical size.
            depth = np.c_[outline, np.ones(len(outline))] @ to_plane[2]
            if np.any(depth * to_plane[2, 2] <= 0):
                continue
            on_plane = cv2.perspectiveTransform(outline[None], to_plane)
            rectangle = cv2.minAreaRect(on_plane.astype(np.float32))
            short, long = sorted(rectangle[1])
            box = cv2.perspectiveTransform(cv2.boxPoints(rectangle)[None], to_image)[0]
            items.append(ItemMeasurement(float(long), float(short), box))

        items.sort(key=lambda item: item.length_cm * item.width_cm, reverse=True)
        return marker, items
