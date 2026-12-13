"""A printable marker page as a PDF, written without third-party libraries."""

from __future__ import annotations

import cv2
import numpy as np

from .errors import MeasurementError, require_positive
from .markers import DEFAULT_DICTIONARY, DEFAULT_MARKER_ID, DICTIONARIES

POINTS_PER_CM = 72 / 2.54
# The width of A4 and the height of US Letter, so the page fits both without scaling.
PAGE_WIDTH, PAGE_HEIGHT = 595, 792
MIN_CM, MAX_CM = 3.0, 16.0


def marker_pdf(
    size_cm: float, marker_id: int = DEFAULT_MARKER_ID, dictionary: str = DEFAULT_DICTIONARY
) -> bytes:
    require_positive(size_cm, "Marker size")
    if not MIN_CM <= size_cm <= MAX_CM:
        raise MeasurementError(f"A printed marker must be {MIN_CM:g} to {MAX_CM:g} cm wide.")
    aruco = cv2.aruco.getPredefinedDictionary(DICTIONARIES[dictionary.upper()])
    if not 0 <= marker_id < len(aruco.bytesList):
        raise MeasurementError(f"Marker ID must be between 0 and {len(aruco.bytesList) - 1}.")

    cells = aruco.markerSize + 2
    bitmap = cv2.aruco.generateImageMarker(aruco, marker_id, cells)
    side = size_cm * POINTS_PER_CM
    cell, margin = side / cells, side / cells
    left, top = (PAGE_WIDTH - side) / 2, PAGE_HEIGHT - 110 - margin

    drawing = [
        _text(50, 748, 18, "Retail Measure: your measuring marker", bold=True),
        _text(50, 724, 11, 'Print at "Actual size" or 100%. Do not use "Fit to page".'),
        # A dashed cut line outside the white margin, which the detector needs.
        f"0.7 G 0.8 w [4 4] 0 d {left - margin:.3f} {top - side - margin:.3f} "
        f"{side + 2 * margin:.3f} {side + 2 * margin:.3f} re S [] 0 d 0 g",
    ]
    # One path for all cells, so viewers show no hairlines between neighbors.
    squares = [
        f"{left + x * cell:.3f} {top - (y + 1) * cell:.3f} {cell:.3f} {cell:.3f} re"
        for y, x in np.argwhere(bitmap == 0)
    ]
    drawing += [*squares, "f"]

    ruler = 10 * POINTS_PER_CM
    start, end = (PAGE_WIDTH - ruler) / 2, (PAGE_WIDTH + ruler) / 2
    drawing += [
        f"0 G 1 w {start:.3f} 92 m {end:.3f} 92 l S",
        f"{start:.3f} 86 m {start:.3f} 98 l S {end:.3f} 86 m {end:.3f} 98 l S",
        _text(start, 70, 11, "Check: this line must be exactly 10 cm (3.94 in) long."),
        _text(start, 54, 11, f"The black square must be {size_cm:g} cm wide."),
        _text(start, 38, 11, "Cut on the dashed line. Keep the white border."),
    ]
    return _document("\n".join(drawing).encode("ascii"))


def _text(x: float, y: float, size: int, text: str, bold: bool = False) -> str:
    escaped = text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    return f"BT /F{2 if bold else 1} {size} Tf {x:.2f} {y:.2f} Td ({escaped}) Tj ET"


def _document(content: bytes) -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>" % (PAGE_WIDTH, PAGE_HEIGHT),
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
    ]
    output, offsets = bytearray(b"%PDF-1.6\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(output))
        output += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    table = len(output)
    output += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        output += b"%010d 00000 n \n" % offset
    output += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, table)
    return bytes(output)
