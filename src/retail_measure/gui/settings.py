"""Preferences that persist between launches."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from ..markers import DEFAULT_MARKER_CM
from ..units import CM_PER_UNIT

DEFAULT_SETTINGS_PATH = Path.home() / ".retail-measure" / "settings.json"


@dataclass
class Preferences:
    unit: str = "cm"
    marker_cm: float = DEFAULT_MARKER_CM
    camera: int = 0

    @classmethod
    def load(cls, path: Path) -> Preferences:
        """Damaged or outdated settings fall back to defaults, so the app always opens."""
        preferences = cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return preferences
        if not isinstance(data, dict):
            return preferences
        unit, size, camera = data.get("unit"), data.get("marker_cm"), data.get("camera")
        if isinstance(unit, str) and unit in CM_PER_UNIT:
            preferences.unit = unit
        if type(size) in (int, float) and math.isfinite(size) and size > 0:
            preferences.marker_cm = float(size)
        if type(camera) is int and 0 <= camera < 10:
            preferences.camera = camera
        return preferences

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
