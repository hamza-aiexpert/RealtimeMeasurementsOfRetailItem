"""Command-line interface."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

from . import __version__, annotate
from .distance import DEFAULT_CALIBRATION_PATH, Calibration, calibrate, estimate_distance
from .errors import MeasurementError, require_positive
from .markers import (
    AUTO,
    DEFAULT_DICTIONARY,
    DEFAULT_MARKER_CM,
    DEFAULT_MARKER_ID,
    DICTIONARIES,
    MarkerDetector,
    marker_svg,
)
from .measurement import SizeMeasurer
from .media import read_image, write_image
from .printable import marker_pdf


def _positive(text: str) -> float:
    try:
        return require_positive(float(text), "value")
    except (ValueError, MeasurementError):
        raise argparse.ArgumentTypeError(f"expected a positive number, got {text!r}") from None


def _detector(args: argparse.Namespace) -> MarkerDetector:
    return MarkerDetector(args.dictionary, args.marker_id)


def _size(args: argparse.Namespace) -> None:
    image = read_image(args.image)
    marker, items = SizeMeasurer(args.marker_cm, _detector(args)).measure(image)
    if args.output:
        write_image(args.output, annotate.draw_sizes(image, marker, items))
    if args.json:
        rows = [
            {"length_cm": round(i.length_cm, 2), "width_cm": round(i.width_cm, 2)} for i in items
        ]
        print(json.dumps({"marker_id": marker.id, "items": rows}))
    elif items:
        for number, item in enumerate(items, 1):
            print(f"Item {number}: {item.length_cm:.1f} x {item.width_cm:.1f} cm")
    else:
        print("No items found. Use a plain background and keep each item fully in view.")


def _calibrate(args: argparse.Namespace) -> None:
    image = read_image(args.image)
    marker = _detector(args).find_reference(image)
    result = calibrate(marker, image.shape, args.distance_cm, args.marker_cm)
    result.save(args.calibration)
    print(f"Calibrated (focal length {result.focal_px:.1f} px). Saved to {args.calibration}")


def _distance(args: argparse.Namespace) -> None:
    calibration = Calibration.load(args.calibration)
    image = read_image(args.image)
    marker = _detector(args).find_reference(image)
    distance = estimate_distance(marker, image.shape, calibration, args.marker_cm)
    if args.output:
        write_image(args.output, annotate.draw_distance(image, marker, distance))
    if args.json:
        print(json.dumps({"marker_id": marker.id, "distance_cm": round(distance, 2)}))
    else:
        print(f"Distance: {distance:.1f} cm")


def _marker(args: argparse.Namespace) -> None:
    options = (args.marker_cm, args.marker_id, args.dictionary)
    if args.output.suffix.lower() == ".pdf":
        args.output.write_bytes(marker_pdf(*options))
    else:
        args.output.write_text(marker_svg(*options), encoding="utf-8")
    print(f"Saved {args.output}. Print at 100% scale, then check the black square with a ruler.")


def _gui(args: argparse.Namespace) -> None:
    if importlib.util.find_spec("kivy") is None:
        raise MeasurementError('The desktop app needs Kivy: pip install "retail-measure[gui]"')
    from .gui import run

    run(args.source, args.marker_cm, _detector(args), args.calibration, args.dictionary)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="retail-measure",
        description="Measure retail items with a camera and an ArUco marker.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    marker = argparse.ArgumentParser(add_help=False)
    marker.add_argument("--dictionary", choices=DICTIONARIES, default=DEFAULT_DICTIONARY)
    detect = argparse.ArgumentParser(add_help=False)
    detect.add_argument("--dictionary", choices=[AUTO, *DICTIONARIES], default=AUTO)
    detect.add_argument("--marker-id", type=int, help="only accept this ID (default: any)")
    stored = argparse.ArgumentParser(add_help=False)
    stored.add_argument("--calibration", type=Path, default=DEFAULT_CALIBRATION_PATH)
    report = argparse.ArgumentParser(add_help=False)
    report.add_argument("-o", "--output", type=Path, help="save an annotated image")
    report.add_argument("--json", action="store_true", help="print machine-readable output")

    gui = commands.add_parser("gui", parents=[detect, stored], help="open the live desktop app")
    gui.add_argument("--source", help="skip the home screen and open this camera number, URL or file")
    gui.add_argument("--marker-cm", type=_positive, help="default: the size saved in the app")
    gui.set_defaults(run=_gui)

    size = commands.add_parser("size", parents=[detect, report], help="measure items in an image")
    size.add_argument("image", type=Path)
    size.add_argument("--marker-cm", type=_positive, default=DEFAULT_MARKER_CM)
    size.set_defaults(run=_size)

    calibration = commands.add_parser(
        "calibrate", parents=[detect, stored], help="calibrate the camera for distance"
    )
    calibration.add_argument("image", type=Path)
    calibration.add_argument("--distance-cm", type=_positive, required=True)
    calibration.add_argument("--marker-cm", type=_positive, default=DEFAULT_MARKER_CM)
    calibration.set_defaults(run=_calibrate)

    distance = commands.add_parser(
        "distance", parents=[detect, stored, report], help="measure the distance to the marker"
    )
    distance.add_argument("image", type=Path)
    distance.add_argument("--marker-cm", type=_positive, help="default: size used to calibrate")
    distance.set_defaults(run=_distance)

    generate = commands.add_parser("marker", parents=[marker], help="create a printable marker")
    generate.add_argument("--marker-id", type=int, default=DEFAULT_MARKER_ID)
    generate.add_argument("--marker-cm", type=_positive, default=DEFAULT_MARKER_CM)
    generate.add_argument("-o", "--output", type=Path, default=Path("marker.pdf"), help=".pdf or .svg")
    generate.set_defaults(run=_marker)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.run(args)
    except (MeasurementError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
