import math


class MeasurementError(Exception):
    """An expected failure whose message can be shown directly to the user."""


def require_positive(value: float, name: str) -> float:
    if not math.isfinite(value) or value <= 0:
        raise MeasurementError(f"{name} must be a positive number.")
    return value
