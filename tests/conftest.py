from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

PX_PER_CM = 18


@pytest.fixture
def photos() -> Path:
    return Path(__file__).parent / "data" / "distance"


def make_scene(
    items=((25.0, 16.0, 0.0, (40, 60, 90)),),
    tilt: float = 0.0,
    marker_cm: float = 10.0,
    background: int = 225,
    gradient: float = 0.0,
    noise: float = 0.0,
    blur: int = 0,
) -> np.ndarray:
    """Render a top-down scene with known sizes, optionally seen from a tilted camera."""
    width, height = 1280, 720
    image = np.full((height, width, 3), background, np.float32)
    side = round(marker_cm * PX_PER_CM)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_7X7_250)
    # The marker sits on white paper, as it does in real use.
    image[80:120 + side, 80:120 + side] = 250
    image[100:100 + side, 100:100 + side] = cv2.aruco.generateImageMarker(dictionary, 14, side)[
        ..., None
    ]

    centers = [(850, 360)] if len(items) == 1 else [(590, 240), (1010, 470), (390, 520)]
    for (length, breadth, angle, color), (x, y) in zip(items, centers, strict=False):
        # Exact pixel coverage: OpenCV's fill functions paint shapes about a pixel too large.
        rows, columns = np.mgrid[0:height, 0:width].astype(np.float32)
        dx, dy = columns - x + 0.5, rows - y + 0.5
        cos, sin = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        outside = np.maximum(
            np.abs(dx * cos + dy * sin) - length * PX_PER_CM / 2,
            np.abs(dy * cos - dx * sin) - breadth * PX_PER_CM / 2,
        )
        coverage = np.clip(0.5 - outside, 0, 1)[..., None]
        image = image * (1 - coverage) + np.array(color, np.float32) * coverage

    if tilt:
        source = np.float32([(0, 0), (width, 0), (width, height), (0, height)])
        target = np.float32(
            [(width * tilt, height * tilt / 2), (width * (1 - tilt), height * tilt / 2),
             (width, height), (0, height)]
        )
        matrix = cv2.getPerspectiveTransform(source, target)
        image = cv2.warpPerspective(
            image, matrix, (width, height), borderMode=cv2.BORDER_CONSTANT,
            borderValue=(background,) * 3,
        )
    if gradient:
        image *= np.linspace(1 - gradient, 1, width, dtype=np.float32)[None, :, None]
    if blur:
        image = cv2.GaussianBlur(image, (blur, blur), 0)
    if noise:
        image += np.random.default_rng(0).normal(0, noise, image.shape).astype(np.float32)
    return np.clip(image, 0, 255).astype(np.uint8)


@pytest.fixture
def scene():
    return make_scene
