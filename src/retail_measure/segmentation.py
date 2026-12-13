"""Separate items from a plain background, or from the sheet or screen under the marker."""

from __future__ import annotations

from functools import lru_cache

import cv2
import numpy as np

WORKING_SIZE = 960
MIN_CONTRAST = 18.0
MIN_AREA_FRACTION = 0.002
BORDER_FRACTION = 0.06
GRID_SIZE = 64
CONTRAST_WINDOW = np.ones((9, 9), np.uint8)
PLAIN_BORDER_FRACTION = 0.6

# For items that lie on the same sheet or screen as the marker. Areas are relative to the marker's.
SURFACE_COLOR_RANGE = 28.0
SURFACE_MIN_CONTRAST = 30.0
MIN_SURFACE_AREA = 2.0
MIN_ITEM_AREA = 0.03
MIN_ITEM_THICKNESS = 0.12
MIN_ITEM_SOLIDITY = 0.6



def _terms(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=-1)


@lru_cache(maxsize=4)
def _sampling(width: int, height: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Border pixels to sample, their polynomial terms, and the terms on a coarse grid."""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    x, y = (x + 0.5) / width - 0.5, (y + 0.5) / height - 0.5
    limit = 0.5 - BORDER_FRACTION
    border = np.flatnonzero((np.abs(x) > limit) | (np.abs(y) > limit))[::31]

    rows, columns = np.mgrid[0:GRID_SIZE, 0:GRID_SIZE].astype(np.float32)
    grid = _terms((columns + 0.5) / GRID_SIZE - 0.5, (rows + 0.5) / GRID_SIZE - 0.5)
    return border, _terms(x.flat[border], y.flat[border]), grid


def _fit(samples: np.ndarray, colors: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Fit a smooth color surface while rejecting outliers: coefficients, errors and noise limit."""
    keep = np.ones(len(colors), dtype=bool)
    for _ in range(5):
        used = samples[keep]
        coefficients = np.linalg.lstsq(used, colors[keep], rcond=None)[0]
        error = np.linalg.norm(colors - samples @ coefficients, axis=1)
        median = float(np.median(error))
        spread = 1.4826 * float(np.median(np.abs(error - median)))
        next_keep = error <= median + 3 * max(spread, 1.0)
        if next_keep.sum() < samples.shape[1]:
            break
        keep = next_keep
    return coefficients, error, max(MIN_CONTRAST, median + 6 * spread)


def _difference(lab: np.ndarray, coefficients: np.ndarray) -> np.ndarray:
    height, width = lab.shape[:2]
    grid = _sampling(width, height)[2]
    # The surface is smooth, so evaluate it coarsely and interpolate.
    coarse = (grid @ coefficients).astype(np.float32)
    delta = cv2.subtract(lab, cv2.resize(coarse, (width, height), interpolation=cv2.INTER_LINEAR))
    squared = cv2.transform(cv2.multiply(delta, delta), np.ones((1, 3), np.float32))
    return cv2.sqrt(squared)


def find_items(image: np.ndarray, exclude: list[np.ndarray] | None = None) -> list[np.ndarray]:
    """Return item outlines as Nx2 arrays in the coordinates of ``image``.

    ``exclude`` holds marker quads. Items are looked for in two places:

    * on the sheet or screen that the first marker lies on, if it has a visible outline;
    * otherwise against the background of the whole picture, which must then be plain.
    """
    height, width = image.shape[:2]
    scale = min(1.0, WORKING_SIZE / max(height, width))
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    small_height, small_width = small.shape[:2]
    to_full = np.array([width / small_width, height / small_height], dtype=np.float32)
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (3, 3), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    quads = [((quad + 0.5) / to_full - 0.5).astype(np.float32) for quad in exclude or []]

    border, samples, _ = _sampling(small_width, small_height)
    coefficients, error, threshold = _fit(samples, lab.reshape(-1, 3)[border])
    plain = np.mean(error < MIN_CONTRAST) >= PLAIN_BORDER_FRACTION

    found = None
    if quads:
        surface = _marker_surface(lab, quads[0], may_touch_frame=not plain)
        if surface is not None:
            found = _items_on_surface(lab, surface, quads)
    # An empty sheet on a plain table means the items are on the table. An empty one on a
    # patterned background means there are none, and the pattern must not be measured.
    if found is None or (plain and not found):
        found = _items_on_background(_difference(lab, coefficients), threshold, quads)

    return [((edge + 0.5) * to_full - 0.5).astype(np.float32) for edge in found]


def _holds_marker(contour: np.ndarray, quads: list[np.ndarray]) -> bool:
    return any(
        cv2.pointPolygonTest(contour, tuple(map(float, quad.mean(axis=0))), False) >= 0
        for quad in quads
    )


def _items_on_background(
    difference: np.ndarray, threshold: float, quads: list[np.ndarray]
) -> list[np.ndarray]:
    height, width = difference.shape
    mask = (difference > threshold).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    items = []
    for contour in contours:
        if cv2.contourArea(contour) < MIN_AREA_FRACTION * width * height:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if x <= 1 or y <= 1 or x + w >= width - 1 or y + h >= height - 1:
            continue
        if not _holds_marker(contour, quads):
            items.append(_refine_edge(difference, contour, threshold))
    return items


def _marker_surface(
    lab: np.ndarray, quad: np.ndarray, may_touch_frame: bool
) -> tuple[np.ndarray, np.ndarray] | None:
    """The sheet or screen around the marker: a filled mask, and the pixels of its own color."""
    height, width = lab.shape[:2]
    center = quad.mean(axis=0)
    steps = np.linspace(0, 1, 16, endpoint=False, dtype=np.float32)[:, None, None]
    ring = (quad * (1 - steps) + np.roll(quad, -1, axis=0) * steps).reshape(-1, 2)
    ring = np.rint(center + (ring - center) * 1.15).astype(int)
    x, y = ring[np.all((ring >= 0) & (ring < (width, height)), axis=1)].T
    if len(x) < 8:
        return None

    color = np.median(lab[y, x], axis=0)
    low = tuple(float(value) for value in color - SURFACE_COLOR_RANGE)
    high = tuple(float(value) for value in color + SURFACE_COLOR_RANGE)
    similar = cv2.inRange(lab, low, high)
    _, labels = cv2.connectedComponents(similar)
    around = labels[y, x][labels[y, x] > 0]
    if not len(around):
        return None
    own = (labels == np.bincount(around).argmax()).astype(np.uint8)

    contours, _ = cv2.findContours(own, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(np.vstack(contours))
    left, top, w, h = cv2.boundingRect(hull)
    edges_touched = sum((left <= 1, top <= 1, left + w >= width - 1, top + h >= height - 1))
    if edges_touched > (2 if may_touch_frame else 0):
        return None
    # A cut-out marker has only its white margin, with no room for an item.
    if cv2.contourArea(hull) < MIN_SURFACE_AREA * cv2.contourArea(quad):
        return None
    filled = np.zeros((height, width), np.uint8)
    cv2.drawContours(filled, [hull], -1, 1, cv2.FILLED)
    return filled, own


def _items_on_surface(
    lab: np.ndarray, surface: tuple[np.ndarray, np.ndarray], quads: list[np.ndarray]
) -> list[np.ndarray]:
    filled, own = surface
    height, width = filled.shape
    chosen = np.flatnonzero(own)
    chosen = chosen[:: max(1, len(chosen) // 1500)]
    y, x = np.divmod(chosen, width)
    terms = _terms(
        ((x + 0.5) / width - 0.5).astype(np.float32), ((y + 0.5) / height - 0.5).astype(np.float32)
    )
    coefficients, _, threshold = _fit(terms, lab.reshape(-1, 3)[chosen])
    threshold = max(threshold, SURFACE_MIN_CONTRAST)
    difference = _difference(lab, coefficients)

    kernel = np.ones((3, 3), np.uint8)
    interior = cv2.erode(filled, kernel, iterations=2, borderType=cv2.BORDER_CONSTANT, borderValue=0)
    rim = cv2.subtract(interior, cv2.erode(interior, kernel, borderValue=0))
    marks = ((difference > threshold) & (interior > 0)).astype(np.uint8)
    contours, _ = cv2.findContours(
        cv2.morphologyEx(marks, cv2.MORPH_CLOSE, kernel), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    marker_area = cv2.contourArea(quads[0])
    items = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < max(MIN_ITEM_AREA * marker_area, MIN_AREA_FRACTION / 2 * width * height):
            continue
        # Text lines and rules are thin, and text blocks and input boxes are mostly empty.
        if min(cv2.minAreaRect(contour)[1]) < MIN_ITEM_THICKNESS * np.sqrt(marker_area):
            continue
        left, top, w, h = cv2.boundingRect(contour)
        shape = np.zeros((h, w), np.uint8)
        cv2.drawContours(shape, [contour], -1, 1, cv2.FILLED, offset=(-left, -top))
        window = (slice(top, top + h), slice(left, left + w))
        if np.count_nonzero(marks[window] & shape) < MIN_ITEM_SOLIDITY * shape.sum():
            continue
        # Reaching the rim means hanging over the edge, or being the edge itself.
        if np.any(rim[window] & shape) or _holds_marker(contour, quads):
            continue
        items.append(_refine_edge(difference, contour, threshold))
    return items


def _refine_edge(difference: np.ndarray, contour: np.ndarray, threshold: float) -> np.ndarray:
    """Find an outline to a fraction of a pixel, at half of the item's contrast.

    Half contrast is where a blurred edge really lies. Contrast is judged locally, so that
    each part of a two-tone item gets its own level instead of including its blurry halo.
    """
    x, y, w, h = cv2.boundingRect(contour)
    # One spare pixel all round, so every edge pixel has a neighbor to interpolate with.
    x, y, w, h = x - 1, y - 1, w + 2, h + 2
    local = np.zeros((h, w), np.uint8)
    cv2.drawContours(local, [contour], -1, 255, cv2.FILLED, offset=(-x, -y))
    region = difference[y : y + h, x : x + w]
    inside = local > 0

    whole = cv2.contourArea(cv2.convexHull(contour))
    nearby = cv2.dilate(np.where(inside, region, 0).astype(np.float32), CONTRAST_WINDOW)
    edge = _crossings(region, inside, np.maximum(threshold, nearby / 2))
    # A faint item can fall apart at the higher level; use the base level then.
    if len(edge) < 3 or cv2.contourArea(edge) < 0.85 * whole:
        edge = _crossings(region, inside, np.full_like(region, threshold))
    if len(edge) < 3:
        return contour.reshape(-1, 2).astype(np.float32)
    return edge + np.array((x, y), dtype=np.float32)


def _crossings(region: np.ndarray, inside: np.ndarray, level: np.ndarray) -> np.ndarray:
    """Convex hull of the points where ``region`` falls through ``level``."""
    above = region - level
    mask = ((above > 0) & inside).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return np.empty((0, 2), np.float32)
    pixels = np.vstack(contours).reshape(-1, 2)
    height, width = region.shape
    values = above[pixels[:, 1], pixels[:, 0]]

    found = [pixels.astype(np.float32)]
    for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        x, y = np.clip(pixels + step, 0, (width - 1, height - 1)).T
        neighbors = above[y, x]
        falls = neighbors <= 0
        fraction = values[falls] / (values[falls] - neighbors[falls])
        found.append((pixels[falls] + fraction[:, None] * np.array(step)).astype(np.float32))
    return cv2.convexHull(np.vstack(found)).reshape(-1, 2)
