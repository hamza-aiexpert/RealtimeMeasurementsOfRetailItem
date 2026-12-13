"""Reproduce the numbers in docs/accuracy.md: python scripts/evaluate.py"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from conftest import make_scene  # noqa: E402

from retail_measure import MarkerDetector, SizeMeasurer, calibrate, estimate_distance  # noqa: E402
from retail_measure.media import read_image  # noqa: E402

RECORDED_CM = {"9in": 22.86, "1ft": 30.48, "1.5ft": 45.72, "3ft": 91.44, "76in": 193.04, "113in": 287.02}


def evaluate_size(trials: int = 400) -> None:
    random = np.random.default_rng(1)
    measurer, errors, missed = SizeMeasurer(), [], 0
    for _ in range(trials):
        length = random.uniform(8, 30)
        width = random.uniform(5, min(length, 18))
        color = tuple(int(value) for value in random.integers(10, 170, 3))
        image = make_scene(
            items=((length, width, random.uniform(0, 90), color),),
            tilt=random.uniform(0, 0.14),
            gradient=random.uniform(0, 0.2),
            noise=random.uniform(0, 3),
            blur=int(random.choice([0, 3, 5])),
        )
        _, items = measurer.measure(image)
        if len(items) != 1:
            missed += 1
            continue
        errors += [abs(items[0].length_cm - length) / length, abs(items[0].width_cm - width) / width]
    percent = np.array(errors) * 100
    print(f"Size, {trials} synthetic scenes: {missed} missed")
    print(
        f"  median {np.median(percent):.2f}%  95th percentile {np.percentile(percent, 95):.2f}%"
        f"  max {percent.max():.2f}%"
    )


def evaluate_distance() -> None:
    folder, detector = ROOT / "tests" / "data" / "distance", MarkerDetector()
    images = {name: read_image(folder / f"{name}.jpg") for name in RECORDED_CM}
    for reference in ("9in", "76in"):
        image = images[reference]
        marker = detector.find_reference(image)
        calibration = calibrate(marker, image.shape, RECORDED_CM[reference], 17)
        print(f"Distance, calibrated on {reference}:")
        for name, recorded in RECORDED_CM.items():
            marker = detector.find_reference(images[name])
            value = estimate_distance(marker, images[name].shape, calibration)
            print(f"  {name:6} {recorded:7.2f} cm -> {value:7.2f} cm ({value / recorded - 1:+.1%})")


def evaluate_speed(frames: int = 100) -> None:
    image, measurer = make_scene(noise=2), SizeMeasurer()
    measurer.measure(image)
    start = time.perf_counter()
    for _ in range(frames):
        measurer.measure(image)
    print(f"Speed: {(time.perf_counter() - start) / frames * 1000:.1f} ms per 1280x720 frame")


if __name__ == "__main__":
    evaluate_size()
    evaluate_distance()
    evaluate_speed()
