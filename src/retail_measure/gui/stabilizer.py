"""Stop live readings from flickering."""

from __future__ import annotations

from collections import deque
from dataclasses import replace

import numpy as np

from ..measurement import ItemMeasurement

WINDOW = 9
MIN_FRAMES = 5
MAX_MOVE = 0.04  # of the frame's long side, between two frames
MAX_SPREAD = 0.03


class Stabilizer:
    """Report the median of recent frames while the same items stay in place."""

    def __init__(self) -> None:
        self._history: list[deque[tuple[float, float]]] = []
        self._centers: list[np.ndarray] = []

    def update(self, items: list[ItemMeasurement], frame_side: int) -> tuple[list[ItemMeasurement], bool]:
        centers = [item.box.mean(axis=0) for item in items]
        previous = self._match(centers, MAX_MOVE * frame_side)

        history = []
        for item, match in zip(items, previous, strict=True):
            readings = deque(maxlen=WINDOW) if match is None else self._history[match]
            readings.append((item.length_cm, item.width_cm))
            history.append(readings)
        self._history, self._centers = history, centers

        smoothed, steady = [], bool(items)
        for item, readings in zip(items, history, strict=True):
            values = np.array(readings)
            length, width = np.median(values, axis=0)
            spread = (np.percentile(values, 90, axis=0) - np.percentile(values, 10, axis=0)).max()
            steady &= len(readings) >= MIN_FRAMES and spread <= MAX_SPREAD * max(length, 1.0)
            smoothed.append(replace(item, length_cm=float(length), width_cm=float(width)))
        return smoothed, bool(steady)

    def _match(self, centers: list[np.ndarray], limit: float) -> list[int | None]:
        free = set(range(len(self._centers)))
        result: list[int | None] = []
        for center in centers:
            nearest = min(free, key=lambda i: np.linalg.norm(self._centers[i] - center), default=None)
            if nearest is not None and np.linalg.norm(self._centers[nearest] - center) <= limit:
                free.remove(nearest)
                result.append(nearest)
            else:
                result.append(None)
        return result
