"""Display units. Everything is stored and calculated in centimeters."""

from __future__ import annotations

import math

CM_PER_UNIT = {"cm": 1.0, "mm": 0.1, "in": 2.54}
_DECIMALS = {"cm": 1, "mm": 0, "in": 1}


def to_cm(text: str, unit: str) -> float | None:
    """Parse what a person typed. Return None unless it is a positive number."""
    try:
        value = float(text.strip().replace(",", ".")) * CM_PER_UNIT[unit]
    except ValueError:
        return None
    return value if math.isfinite(value) and value > 0 else None


def editable(cm: float, unit: str) -> str:
    """A value for a text field: precise, without trailing zeros."""
    return f"{cm / CM_PER_UNIT[unit]:.3f}".rstrip("0").rstrip(".")


def length(cm: float, unit: str) -> str:
    return f"{cm / CM_PER_UNIT[unit]:.{_DECIMALS[unit]}f} {unit}"


def size(length_cm: float, width_cm: float, unit: str) -> str:
    digits, factor = _DECIMALS[unit], CM_PER_UNIT[unit]
    return f"{length_cm / factor:.{digits}f} x {width_cm / factor:.{digits}f} {unit}"
