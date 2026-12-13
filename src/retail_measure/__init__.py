"""Real-time 2D measurement of retail items with a single camera and an ArUco marker."""

from .distance import Calibration, calibrate, estimate_distance
from .errors import MeasurementError
from .markers import Marker, MarkerDetector
from .measurement import ItemMeasurement, SizeMeasurer

__version__ = "1.1.2"

__all__ = [
    "Calibration",
    "ItemMeasurement",
    "Marker",
    "MarkerDetector",
    "MeasurementError",
    "SizeMeasurer",
    "calibrate",
    "estimate_distance",
]
