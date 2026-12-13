"""ArUco marker detection and printable marker generation."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .errors import MeasurementError, require_positive

DEFAULT_DICTIONARY = "7X7_250"
DEFAULT_MARKER_ID = 14
DEFAULT_MARKER_CM = 10.0

AUTO = "auto"
# What AUTO looks for, most reliable first. Each 1000 set contains the smaller sets of its
# grid, and 4X4 is the default of popular online generators.
_AUTO_ORDER = (DEFAULT_DICTIONARY, "7X7_1000", "6X6_1000", "5X5_1000", "4X4_1000")

# APRILTAG_16H5, ARUCO_ORIGINAL and ARUCO_MIP_36H12 are left out on purpose: their
# weak error checking or false positives on ordinary photos make them unsafe here.
DICTIONARIES = {
    f"{bits}X{bits}_{count}": getattr(cv2.aruco, f"DICT_{bits}X{bits}_{count}")
    for bits in (4, 5, 6, 7)
    for count in (50, 100, 250, 1000)
}


@dataclass(frozen=True)
class Marker:
    id: int
    corners: np.ndarray  # 4x2: top-left, top-right, bottom-right, bottom-left
    dictionary: str = DEFAULT_DICTIONARY

    @property
    def side_px(self) -> float:
        """Side of the square that has the same area as the detected marker."""
        return float(np.sqrt(cv2.contourArea(self.corners)))

    @property
    def center(self) -> tuple[float, float]:
        x, y = self.corners.mean(axis=0)
        return float(x), float(y)


def _dictionary(name: str) -> cv2.aruco.Dictionary:
    try:
        return cv2.aruco.getPredefinedDictionary(DICTIONARIES[name.upper()])
    except KeyError:
        raise MeasurementError(f"Unsupported marker dictionary: {name}") from None


class MarkerDetector:
    def __init__(self, dictionary: str = AUTO, marker_id: int | None = None):
        parameters = cv2.aruco.DetectorParameters()
        parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        names = _AUTO_ORDER if dictionary.lower() == AUTO else (dictionary.upper(),)
        self._detectors = {
            name: cv2.aruco.ArucoDetector(_dictionary(name), parameters) for name in names
        }
        self._preferred = names[0]
        self._last = names[0]
        self.marker_id = marker_id

    def detect(self, image: np.ndarray) -> list[Marker]:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        # The app's own marker wins. After it, try whatever worked on the previous frame.
        for name in dict.fromkeys((self._preferred, self._last, *self._detectors)):
            if markers := self._detect_in(gray, name):
                self._last = name
                return markers
        return []

    def _detect_in(self, gray: np.ndarray, name: str) -> list[Marker]:
        corners, ids, _ = self._detectors[name].detectMarkers(gray)
        if ids is None:
            return []
        markers = []
        for quad, id_ in zip(corners, ids.ravel(), strict=True):
            marker = Marker(int(id_), quad.reshape(4, 2), name)
            if self.marker_id is not None and marker.id != self.marker_id:
                continue
            # 4X4 codes are short enough to turn up by chance in fabric and other patterns.
            if name.startswith("4X4") and not _has_clean_border(gray, marker.corners):
                continue
            markers.append(marker)
        return markers

    def find_reference(self, image: np.ndarray) -> Marker:
        markers = self.detect(image)
        if not markers:
            raise MeasurementError(
                "No reference marker found. Keep the whole marker and its white margin in view."
            )
        return max(markers, key=lambda marker: marker.side_px)


def marker_svg(
    size_cm: float = DEFAULT_MARKER_CM,
    marker_id: int = DEFAULT_MARKER_ID,
    dictionary: str = DEFAULT_DICTIONARY,
) -> str:
    """Return an SVG that prints at exactly ``size_cm``, with a one-cell white margin."""
    require_positive(size_cm, "Marker size")
    aruco = _dictionary(dictionary)
    if not 0 <= marker_id < len(aruco.bytesList):
        raise MeasurementError(f"Marker ID must be between 0 and {len(aruco.bytesList) - 1}.")

    cells = aruco.markerSize + 2
    bitmap = cv2.aruco.generateImageMarker(aruco, marker_id, cells)
    black = "".join(f"M{x + 1} {y + 1}h1v1h-1z" for y, x in np.argwhere(bitmap == 0))
    total = cells + 2
    side_mm = size_cm * 10 * total / cells
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{side_mm:.4f}mm" '
        f'height="{side_mm:.4f}mm" viewBox="0 0 {total} {total}" shape-rendering="crispEdges">'
        f'<path fill="#fff" d="M0 0h{total}v{total}h-{total}z"/>'
        f'<path fill="#000" d="{black}"/></svg>\n'
    )


def _has_clean_border(gray: np.ndarray, corners: np.ndarray) -> bool:
    """Whether a solid dark frame with a lighter margin surrounds the code, as on a real marker."""
    center = corners.mean(axis=0)
    steps = np.linspace(0.05, 0.95, 12, dtype=np.float32)[:, None, None]
    edge = (corners * (1 - steps) + np.roll(corners, -1, axis=0) * steps).reshape(-1, 2)
    height, width = gray.shape

    def sample(scale: float) -> np.ndarray:
        x, y = np.rint(center + (edge - center) * scale).astype(int).T
        return gray[np.clip(y, 0, height - 1), np.clip(x, 0, width - 1)].astype(int)

    inside, outside = sample(0.86), sample(1.12)
    return bool(np.mean(outside - inside > 30) >= 0.85 and inside.std() < 30)
