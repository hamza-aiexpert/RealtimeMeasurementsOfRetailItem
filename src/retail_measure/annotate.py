"""Draw measurement results on copies of frames."""

from __future__ import annotations

import cv2
import numpy as np

from .markers import Marker
from .measurement import ItemMeasurement

MARKER_COLOR = (80, 200, 60)
ITEM_COLOR = (255, 140, 20)


def _label(image: np.ndarray, text: str, center: tuple[float, float]) -> None:
    height, width = image.shape[:2]
    scale = max(0.4, max(height, width) / 1600)
    thickness = max(1, round(scale * 2))
    font = cv2.FONT_HERSHEY_SIMPLEX
    (w, h), baseline = cv2.getTextSize(text, font, scale, thickness)
    pad = h // 2
    x = int(np.clip(center[0] - w / 2, pad, max(pad, width - w - pad)))
    y = int(np.clip(center[1] + h / 2, h + pad, max(h + pad, height - baseline - pad)))
    cv2.rectangle(image, (x - pad, y - h - pad), (x + w + pad, y + baseline), (25, 25, 25), -1)
    cv2.putText(image, text, (x, y), font, scale, (255, 255, 255), thickness, cv2.LINE_AA)


def _outline(image: np.ndarray, points: np.ndarray, color: tuple[int, int, int]) -> None:
    thickness = max(2, round(max(image.shape[:2]) / 400))
    cv2.polylines(image, [np.rint(points).astype(np.int32)], True, color, thickness, cv2.LINE_AA)


def draw_marker(image: np.ndarray, marker: Marker) -> np.ndarray:
    output = image.copy()
    _outline(output, marker.corners, MARKER_COLOR)
    return output


def draw_sizes(
    image: np.ndarray,
    marker: Marker,
    items: list[ItemMeasurement],
    labels: list[str] | None = None,
) -> np.ndarray:
    output = image.copy()
    _outline(output, marker.corners, MARKER_COLOR)
    for index, item in enumerate(items):
        _outline(output, item.box, ITEM_COLOR)
        x, y = item.box.mean(axis=0)
        text = labels[index] if labels else f"{item.length_cm:.1f} x {item.width_cm:.1f} cm"
        _label(output, text, (x, y))
    return output


def draw_distance(
    image: np.ndarray, marker: Marker, distance_cm: float, label: str | None = None
) -> np.ndarray:
    output = draw_marker(image, marker)
    _label(output, label or f"{distance_cm:.1f} cm", marker.center)
    return output
