# Accuracy

Reproduce these numbers with `python scripts/evaluate.py`.

## Size

400 rendered 1280x720 scenes, each with a rectangle of 8-30 x 5-18 cm, random color and
rotation, perspective tilt, up to 20% lighting falloff, sensor noise and blur.

| Missed | Median error | 95th percentile | Worst |
| ---: | ---: | ---: | ---: |
| 0 | 0.23% | 0.64% | 1.12% |

These scenes are synthetic. They test the geometry and segmentation, but not lens
distortion, real shadows, reflections, item thickness or printing error.

## Distance

Six phone photos from 2021 of a 17 cm marker, in `tests/data/distance`.

| Recorded | Calibrated at 22.86 cm | Error | Calibrated at 193.04 cm | Error |
| ---: | ---: | ---: | ---: | ---: |
| 22.86 | reference | | 21.76 | -4.8% |
| 30.48 | 31.38 | +3.0% | 29.88 | -2.0% |
| 45.72 | 47.60 | +4.1% | 45.35 | -0.8% |
| 91.44 | 98.58 | +7.8% | 93.89 | +2.7% |
| 193.04 | 202.77 | +5.0% | reference | |
| 287.02 | 314.78 | +9.7% | 299.64 | +4.4% |

The error grows away from the calibration distance, so calibrate near the working range.
Possible causes are autofocus changing the effective focal length, lens distortion, and
the precision of the distances recorded in 2021.
