"""Single-camera distance estimation from a marker of known size."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import cv2
import numpy as np

from .errors import MeasurementError, require_positive
from .markers import Marker

DEFAULT_CALIBRATION_PATH = Path.home() / ".retail-measure" / "calibration.json"


@dataclass(frozen=True)
class Calibration:
    focal_px: float
    image_width: int
    image_height: int
    marker_cm: float

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            require_positive(value, name)

    def focal_for(self, width: int, height: int) -> float:
        """Focal length for a frame that is a resized or rotated copy of the calibrated one."""
        long, short = max(width, height), min(width, height)
        calibrated_long = max(self.image_width, self.image_height)
        calibrated_short = min(self.image_width, self.image_height)
        if abs(long / short - calibrated_long / calibrated_short) > 0.01:
            raise MeasurementError(
                "The aspect ratio differs from the calibration. Calibrate again in this camera mode."
            )
        return self.focal_px * long / calibrated_long

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Calibration:
        try:
            return cls(**json.loads(path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            raise MeasurementError("The camera is not calibrated yet. Calibrate first.") from None
        except (OSError, ValueError, TypeError, MeasurementError) as error:
            raise MeasurementError(f"Invalid calibration file {path}. Calibrate again.") from error


def calibrate(
    marker: Marker, image_shape: tuple[int, ...], distance_cm: float, marker_cm: float
) -> Calibration:
    """Find the focal length from a marker at a known distance."""
    require_positive(distance_cm, "Known distance")
    require_positive(marker_cm, "Marker size")
    height, width = image_shape[:2]
    calibration = Calibration(marker.side_px * distance_cm / marker_cm, width, height, marker_cm)
    # That first guess assumes a frontal marker. Refining it with the same pose solver that
    # measures distance corrects for a slightly tilted one.
    for _ in range(4):
        correction = distance_cm / estimate_distance(marker, image_shape, calibration)
        calibration = replace(calibration, focal_px=calibration.focal_px * correction)
    return calibration


def estimate_distance(
    marker: Marker,
    image_shape: tuple[int, ...],
    calibration: Calibration,
    marker_cm: float | None = None,
) -> float:
    """Distance along the optical axis from the camera to the marker's center, in cm."""
    side = calibration.marker_cm if marker_cm is None else require_positive(marker_cm, "Marker size")
    height, width = image_shape[:2]
    focal = calibration.focal_for(width, height)
    camera = np.array([[focal, 0, (width - 1) / 2], [0, focal, (height - 1) / 2], [0, 0, 1]])
    half = side / 2
    # With y pointing down, a frontal marker has zero rotation. That keeps the iterative
    # solver away from the axis-angle singularity at 180 degrees.
    square = np.array(
        [(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0)], dtype=np.float64
    )
    found, _, translation = cv2.solvePnP(
        square, marker.corners.astype(np.float64), camera, None, flags=cv2.SOLVEPNP_ITERATIVE
    )
    if not found or not np.isfinite(translation).all():
        raise MeasurementError("The marker's position could not be estimated.")
    return float(translation[2, 0])
