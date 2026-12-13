"""Desktop app. Kivy is imported only when the app is started."""

from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

from ..distance import DEFAULT_CALIBRATION_PATH
from ..markers import AUTO, MarkerDetector


def run(
    source: str | None,
    marker_cm: float | None,
    detector: MarkerDetector,
    calibration_path: Path,
    dictionary: str = AUTO,
) -> None:
    configure_kivy()
    from . import system
    from .app import RetailMeasureApp
    from .settings import DEFAULT_SETTINGS_PATH

    RetailMeasureApp(
        source,
        marker_cm,
        detector,
        calibration_path,
        DEFAULT_SETTINGS_PATH,
        system.output_folder(),
        dictionary,
    ).run()


def configure_kivy() -> None:
    """Must run before anything imports the Kivy window."""
    os.environ.setdefault("KIVY_NO_ARGS", "1")  # Kivy parses sys.argv on import otherwise
    os.environ.setdefault("KIVY_NO_FILELOG", "1")
    if sys.stderr is None:  # started without a console
        os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")

    from kivy.config import Config

    options = {
        ("graphics", "width"): "1120",
        ("graphics", "height"): "656",
        ("graphics", "minimum_width"): "980",
        ("graphics", "minimum_height"): "600",
        ("kivy", "exit_on_escape"): "0",
        ("kivy", "window_icon"): str(Path(__file__).parent / "assets" / "icon.png"),
        ("input", "mouse"): "mouse,multitouch_on_demand",  # no red dots on right-click
    }
    for (section, option), value in options.items():
        Config.set(section, option, value)


def main() -> int:
    """Entry point for a double-click, where there is no console to show errors in."""
    try:
        # A photo dropped on the program's icon arrives as the first argument.
        source = sys.argv[1] if len(sys.argv) > 1 else None
        run(source, None, MarkerDetector(), DEFAULT_CALIBRATION_PATH)
    except Exception:
        _report_crash(traceback.format_exc())
        return 1
    return 0


def _report_crash(details: str) -> None:
    log = Path.home() / ".retail-measure" / "error.log"
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(details, encoding="utf-8")
    except OSError:
        pass
    message = f"Retail Measure had to close.\n\nDetails were saved to:\n{log}"
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "Retail Measure: error", 0x10)
    elif sys.stderr:
        print(f"{message}\n{details}", file=sys.stderr)
