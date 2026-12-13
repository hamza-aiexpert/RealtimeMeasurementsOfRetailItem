# Retail Measure

**Real-time 2D measurement of retail items with one ordinary camera and a printed ArUco marker.**

Put a marker next to a product, point a webcam or phone at it, and read off its length and
width. The app can also report how far the camera is from the marker.

[![CI](https://github.com/hamza-aiexpert/RealtimeMeasurementsOfRetailItem/actions/workflows/ci.yml/badge.svg)](https://github.com/hamza-aiexpert/RealtimeMeasurementsOfRetailItem/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-5C3EE8?logo=opencv&logoColor=white)](https://opencv.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)](#use-the-app)

![Retail Measure measuring three items in a synthetic test scene](docs/images/app.png)

<sub>The screenshot shows a synthetic test scene with true sizes of 18 x 11, 12 x 9 and 14 x 6 cm.</sub>

## Overview

Retail Measure turns a single camera into a practical measuring tool. An ArUco marker of
known size defines the table plane, so measurements stay correct even when the camera is
tilted. A background model separates products from the surface, and each item is reduced to
its length and width in centimetres, millimetres or inches. The same marker also provides a
distance reading after a one-time calibration.

Everything runs locally. No account, no cloud service and no trained model are required.

## What I built

I designed and implemented Retail Measure end to end, from the computer-vision pipeline to
the desktop experience, packaging, automated tests and CI:

- **Measurement pipeline.** ArUco detection with sub-pixel corner refinement, a homography
  from image pixels to centimetres, and rectangle fitting for length and width.
- **Tilt-tolerant geometry.** Measurements remain valid when the camera is not perpendicular
  to the surface, instead of relying on a single pixels-per-cm ratio.
- **Robust segmentation.** Background modelling in Lab colour space, outlier rejection,
  sub-pixel edge interpolation and support for several light or dark items in one frame.
- **Distance estimation.** One-time focal-length calibration followed by a 3D marker-pose
  solve, with automatic rescaling for resized or rotated frames.
- **Desktop application.** A three-step guided Kivy app with live coaching tips, stabilised
  readings, drag-and-drop media, webcam and phone-camera support.
- **Developer interface.** A tested Python API, a command-line tool and printable marker
  generation.
- **Portable distribution.** A self-contained Windows build that needs no Python installation.
- **Validation and quality.** A synthetic benchmark of 400 scenes, a real-photo distance
  benchmark, a test suite and a GitHub Actions matrix across Windows and Linux.

## Tools and technologies

| Area | Tools | Used for |
| --- | --- | --- |
| Language | Python 3.10+ | Application, library, CLI and tooling |
| Computer vision | OpenCV, NumPy | ArUco detection, homography, segmentation, pose solving |
| Desktop UI | Kivy | Guided live measurement experience |
| Packaging | setuptools, Python embeddable build, C# / .NET Framework launcher | Installable package and portable Windows app |
| Testing and CI | pytest, GitHub Actions | Unit tests, synthetic evaluation and cross-platform CI |
| Documentation | Markdown, Mermaid | User guide, architecture and accuracy notes |
| Concepts | Homography, Lab colour space, pinhole camera model, least-squares fitting | Measurement, segmentation and calibration algorithms |

## Features

- **Guided desktop app.** Three steps, plain language and a built-in example to try first.
- **Live tips** that tell you what to fix: too dark, too far, too steep, busy background.
- **Steady readings** in cm, mm or inches, with copy and save.
- **Tilt-tolerant sizing.** A homography maps the image onto the table, so the camera does
  not have to point straight down.
- **Several items at once**, light or dark, on any plain background, with uneven lighting.
- **Webcam, phone camera, photo or video.** Photos can be dragged onto the window.
- **Distance estimation** after a one-time setup.
- **Private.** Everything is processed on your computer, with no account and no upload.
- **For developers:** a command line and a Python API. No model, GPU or training data.

| Home | Set up your marker | Tips |
| --- | --- | --- |
| ![Home page](docs/images/home.png) | ![Marker page](docs/images/marker.png) | ![Tips page](docs/images/tips.png) |

## Use the app

### Windows

1. Get `RetailMeasure-<version>-windows-x64.zip`, either from this repository's Releases
   or by [building it](#build-the-windows-app).
2. Choose **Extract All**, then double-click **Retail Measure**. Python is not needed.
3. Press **Try an example first**, or **Print my marker** to measure your own things.

The app is not code-signed, so Windows may warn about an unknown publisher the first time.

### From source (Python 3.10 or newer)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[gui]"          # omit [gui] for the command line and library only
retail-measure-app
```

### Measure something

1. **Print the marker** at "Actual size", then check the black square with a ruler.
   If it differs, type the width you measured on the **My marker** page.
2. **Place it beside the item** on a plain surface, without touching.
3. **Point the camera at both** and wait for **Ready**.

To use a phone as the camera, start an app such as IP Webcam, press **Phone** and type the
address it shows, for example `192.168.1.5:8080`. The video path is found automatically.

No printer? Show a marker full screen on a tablet, then measure the black square with a
ruler and enter that width: screens rarely show it at the stated size. The item can lie on
the same screen or sheet, even if the surroundings are patterned.

For a thick item, raise the marker to the height of the item's top. For distance, open
**Measure distance**, tape-measure the distance once and press **Set up**.

## Command line

```bash
retail-measure marker --marker-cm 10 -o marker.pdf
retail-measure size photo.jpg --marker-cm 10 -o result.png
retail-measure size photo.jpg --json
retail-measure calibrate reference.jpg --distance-cm 100 --marker-cm 10
retail-measure distance photo.jpg
retail-measure gui --source 0
```

Markers are generated as `7X7_250`. Detection also accepts 4X4, 5X5, 6X6 and other 7X7
markers. Use `--dictionary` to restrict it and `--marker-id` to accept only one ID.
`retail-measure COMMAND --help` lists every option.

## Python API

```python
from pathlib import Path

from retail_measure import SizeMeasurer
from retail_measure.media import read_image

marker, items = SizeMeasurer(marker_cm=10).measure(read_image(Path("photo.jpg")))
for item in items:
    print(f"{item.length_cm:.1f} x {item.width_cm:.1f} cm")
```

## How it works

```mermaid
flowchart LR
    A[Frame] --> B[Detect marker]
    B --> C[Homography to table plane]
    A --> D[Model background and segment items]
    C --> E[Fit rectangles in cm]
    D --> E
    E --> F[Length and width]
    B --> G[Solve marker pose]
    H[Calibrated focal length] --> G
    G --> I[Distance]
```

The complete method is explained in [docs/how-it-works.md](docs/how-it-works.md).

## Accuracy

| Test | Result |
| --- | --- |
| Size, 400 synthetic scenes (tilt, blur, noise, uneven light) | 0.23% median error, 0.64% at the 95th percentile |
| Distance, 5 real photos from 23 to 287 cm, calibrated at 193 cm | within 5% of the recorded distance |
| Distance, the same photo set, calibrated at 23 cm | within 10% of the recorded distance |

Size accuracy has not been benchmarked on real products yet. See
[docs/accuracy.md](docs/accuracy.md) for the method, or run `python scripts/evaluate.py`.

## Limitations

- Measurements are valid only in the marker's plane. The top of a tall box is closer to
  the camera and reads larger, so raise the marker to that height.
- Items need visible contrast and either a plain background or a plain sheet or screen
  under both them and the marker. Strong shadows become part of the item, and clutter or
  touching items are not separated.
- The result is the bounding rectangle, so curved or irregular items report their extents.
- Lens distortion is not modeled. Avoid ultra-wide lenses and the edges of the frame.
- Distance calibration belongs to one camera, zoom level and aspect ratio.
- This is not a certified measuring instrument.

## Documentation

- [Project documentation](docs/PROJECT.md) - objectives, architecture, contributions and tools.
- [How it works](docs/how-it-works.md) - the measurement and distance algorithms.
- [Accuracy](docs/accuracy.md) - benchmarks, method and sources of error.
- [Changelog](CHANGELOG.md) - release history.
- [Contributing](CONTRIBUTING.md) - development setup and pull-request guidance.

## Project structure

```text
src/retail_measure/
    markers.py          marker detection and generation
    segmentation.py     separates items from the background
    measurement.py      pixels to centimetres
    distance.py         calibration and distance
    annotate.py         result overlays
    media.py            images, cameras and streams
    printable.py        printable PDF marker
    streams.py          phone camera addresses
    units.py            cm, mm and inches
    cli.py              command-line interface
    gui/
        app.py          app state and actions
        processor.py    analysis of one frame
        coach.py        live tips
        stabilizer.py   steady live readings
        kv/             page layouts
packaging/windows/      builds the portable Windows app
tests/                  test suite and reference photos
scripts/evaluate.py     reproduces the accuracy figures
docs/                   project documentation, method and accuracy notes
.github/                CI workflow and issue/PR templates
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

### Build the Windows app

On 64-bit Windows, with no extra tools:

```bash
pip install -e ".[gui]"
python packaging/windows/build.py
```

The app and a shareable zip appear in `dist/`. Attach the zip to a GitHub Release
instead of committing it.

## Author

**Syed Muhammad Hamza**

- Email: [m.hamza.aiexpert@gmail.com](mailto:m.hamza.aiexpert@gmail.com)
- GitHub: [@hamza-aiexpert](https://github.com/hamza-aiexpert)

Retail Measure is designed, implemented and maintained by Syed Muhammad Hamza.
See [CONTRIBUTORS.md](CONTRIBUTORS.md) for the contributor list.

## Background and acknowledgements

The project began in 2021-22 as a BS Computer Science final year project at COMSATS
University Islamabad, Lahore Campus, supervised by **Dr. Wajahat Mahmood Qazi** and
co-supervised by **Dr. Aksam Iftikhar**. The code was rewritten in 2026 by
**Syed Muhammad Hamza**, with AI assistance, to make it robust, tested and installable.

The original prototype learned from these tutorials:

- [Measure the size of an object with OpenCV and ArUco](https://pysource.com/2021/05/28/measure-size-of-an-object-with-opencv-aruco-marker-and-python/) by Pysource
- [Find distance from camera to object](https://www.pyimagesearch.com/2015/01/19/find-distance-camera-objectmarker-using-python-opencv/) by PyImageSearch

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Syed Muhammad Hamza.
