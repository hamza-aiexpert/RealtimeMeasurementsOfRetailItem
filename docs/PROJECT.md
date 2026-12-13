# Project documentation

**Retail Measure — real-time 2D measurement of retail items with a single camera and an ArUco marker.**

| | |
| --- | --- |
| Author | Syed Muhammad Hamza |
| Email | m.hamza.aiexpert@gmail.com |
| Version | 1.1.2 |
| License | MIT |
| Repository | [RealtimeMeasurementsOfRetailItem](https://github.com/hamza-aiexpert/RealtimeMeasurementsOfRetailItem) |

## 1. Overview

Retail Measure is a desktop application and Python library that measures the length and
width of physical items from a single ordinary camera. The user prints a square ArUco
marker of known size, places it beside the item and points a webcam or phone at both. The
application detects the marker, maps the image onto the table plane and reports each item
in centimetres, millimetres or inches. After a one-time calibration it can also report the
distance from the camera to the marker.

The system needs no trained model, GPU, internet connection or user account. All processing
happens on the local computer.

## 2. Problem statement

Manual measurement of retail products is slow and inconsistent. A ruler or tape measure
requires physical access, repeated handling and a flat surface, and the recorded values
depend on the person doing the measurement. Existing computer-vision solutions often
require a fixed overhead camera, a training dataset, or a scale reference that fails as
soon as the camera is tilted.

Retail Measure addresses these constraints with a cheap printed reference and projective
geometry. One marker defines both scale and plane, so the same setup works with a handheld
phone, a laptop webcam or a fixed camera.

## 3. Objectives

- Measure item length and width from a single frame with sub-centimetre typical error.
- Remain accurate when the camera is tilted relative to the surface.
- Support several items, light or dark, under uneven lighting.
- Provide a guided desktop experience for non-technical users.
- Expose the same pipeline as a command-line tool and a Python API.
- Package the application so it runs on Windows without installing Python.
- Validate the result with repeatable tests and documented accuracy figures.

## 4. What the project provides

- Guided three-step desktop application with a built-in example.
- Live coaching messages for poor lighting, distance, angle or background.
- Stabilised live readings with copy and save.
- Tilt-tolerant homography-based sizing.
- Multi-item segmentation on plain or patterned surfaces.
- Distance estimation from marker pose.
- Webcam, phone camera, photo and video inputs, including drag and drop.
- Printable marker generation and annotated result images.
- Command-line interface and Python API.
- Portable Windows build that requires no Python installation.

## 5. My contribution

I designed, implemented, tested and packaged the project end to end:

1. **Measurement pipeline.** Implemented ArUco detection with corner refinement, a
   homography from pixels to centimetres, contour extraction and minimum-area rectangle
   fitting. Added validation for marker size, dictionary selection and marker ID.
2. **Segmentation.** Built a quadratic background model in Lab colour space fitted to the
   image border with outlier rejection. Added region filtering, sub-pixel edge
   interpolation and support for items placed on an outlined sheet or screen.
3. **Distance estimation.** Implemented focal-length calibration from a known distance and
   a 3D marker-pose solver, with automatic rescaling for resized or rotated frames and
   rejection of incompatible aspect ratios.
4. **Desktop application.** Built the Kivy interface, application state and frame
   processor. Added live coaching, reading stabilisation, drag and drop, camera and phone
   stream support, examples and printable markers.
5. **Developer interface.** Added the command-line tool, the public Python API, unit
   conversion, overlays and printable PDF output.
6. **Quality engineering.** Wrote the test suite and the evaluation script, fixed
   geometry and edge-measurement errors found by the benchmarks, and set up CI on Windows
   and Linux across supported Python versions.
7. **Packaging and documentation.** Built the portable Windows distribution with a custom
   launcher, and wrote the user guide, architecture notes, accuracy report and this
   document.

The original concept started as a university final-year project in 2021-22. The current
codebase is a 2026 rewrite focused on correctness, testing, usability and distribution.

## 6. Architecture

```mermaid
flowchart TB
    subgraph Input
        Cam[Webcam or phone stream]
        Media[Image or video file]
    end

    subgraph Pipeline
        Detect[ArUco marker detection]
        Homography[Homography to table plane]
        Segment[Background model and segmentation]
        Fit[Rectangle fitting]
        Pose[Marker pose and distance]
        Stabilise[Reading stabiliser]
    end

    subgraph Output
        GUI[Kivy desktop app]
        CLI[Command-line tool]
        API[Python API]
        Overlay[Annotated image and PDF]
    end

    Cam --> Detect
    Media --> Detect
    Detect --> Homography
    Cam --> Segment
    Media --> Segment
    Homography --> Fit
    Segment --> Fit
    Detect --> Pose
    Fit --> Stabilise
    Pose --> Stabilise
    Stabilise --> GUI
    Fit --> CLI
    Fit --> API
    Fit --> Overlay
```

| Module | Responsibility |
| --- | --- |
| `markers.py` | Detects and generates ArUco markers. |
| `segmentation.py` | Separates items from the background. |
| `measurement.py` | Converts item outlines to dimensions in centimetres. |
| `distance.py` | Calibrates the camera and estimates marker distance. |
| `annotate.py` | Draws measurement overlays. |
| `media.py` | Reads images and opens cameras and streams. |
| `printable.py` | Produces a printable marker PDF. |
| `streams.py` | Resolves phone-camera addresses. |
| `units.py` | Converts between centimetres, millimetres and inches. |
| `cli.py` | Provides the `retail-measure` command. |
| `gui/` | Desktop application, processor, coach and stabiliser. |

## 7. Measurement pipeline

1. **Detect the reference.** OpenCV finds the ArUco marker, refines its corners to sub-pixel
   precision and selects the largest marker when several are visible.
2. **Map the plane.** The four corners of a square of known size define a homography from
   image pixels to centimetres. This remains valid under perspective tilt.
3. **Model the background.** A quadratic surface is fitted to the image border in Lab
   colour space, rejecting outliers to follow lighting gradients and vignetting.
4. **Segment items.** Pixels that differ from the background model become candidates.
   Tiny regions, frame-cut regions and the marker itself are removed. Edges are
   interpolated at half of the local contrast to reduce blur and staircase bias.
5. **Measure.** Each outline is projected onto the table plane and its minimum-area
   enclosing rectangle gives the length and width.
6. **Estimate distance.** A one-time calibration estimates focal length from a known
   distance. Measurement then solves the marker pose and reports the depth of its centre.

## 8. Tools and technologies

- **Python 3.10+** for the application, library, CLI and tooling.
- **OpenCV** for ArUco detection, homography, contour processing and pose estimation.
- **NumPy** for numerical operations and image arrays.
- **Kivy** for the cross-platform desktop interface.
- **setuptools** for packaging and entry points.
- **pytest** for unit and integration tests.
- **GitHub Actions** for CI on Windows and Linux with Python 3.10, 3.12 and 3.13.
- **C# / .NET Framework compiler** for the portable Windows launcher.
- **Markdown and Mermaid** for documentation and diagrams.

## 9. Validation and results

The synthetic benchmark renders 400 scenes with random sizes, colours, rotation, tilt,
lighting falloff, noise and blur. The measured size error is 0.23% at the median, 0.64% at
the 95th percentile and 1.12% at worst, with no missed items.

The distance benchmark uses six real photos of a 17 cm marker taken between 22.86 cm and
287.02 cm from the camera. Calibrated at 193.04 cm, all readings are within 5% of the
recorded distance; calibrated at 22.86 cm, they are within 10%. The error grows away from
the calibration distance.

The test suite also covers marker generation and detection, units, media loading, the
frame processor, the CLI and the measurement API.

## 10. Engineering challenges

| Challenge | Approach |
| --- | --- |
| Tilted camera invalidates a single scale factor | Use a homography from the marker plane instead of pixels-per-cm. |
| Uneven lighting and vignetting break thresholding | Fit a quadratic background surface in Lab colour with outlier rejection. |
| Blur and rotated edges inflate measurements | Interpolate edge position at half of the item's contrast. |
| A slow frame must not freeze the interface | Read only the newest frame; process in a worker; draw on the UI thread. |
| Handheld readings fluctuate | Report the median of recent stable frames and show **Ready** after agreement. |
| Users need a build without Python | Bundle an embeddable interpreter and compile a small C# launcher. |
| Regressions in geometry are hard to see | Add synthetic scenes with known ground truth and a repeatable evaluation script. |

## 11. Running the project

```bash
git clone https://github.com/hamza-aiexpert/RealtimeMeasurementsOfRetailItem.git
cd RealtimeMeasurementsOfRetailItem
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[gui,dev]"
retail-measure-app
pytest
```

The portable Windows build is produced with `python packaging/windows/build.py`. Full usage
instructions are in the [README](../README.md).

## 12. Repository layout

```text
src/retail_measure/   measurement library, CLI and desktop application
tests/                automated tests and reference photos
packaging/windows/    portable Windows build
scripts/              accuracy evaluation
docs/                 project, method and accuracy documentation
.github/              CI, issue templates and pull-request template
```

## 13. Future work

- Benchmark size accuracy on real products and varied printed markers.
- Model lens distortion for wide-angle phone cameras.
- Separate touching items and handle strong shadows more robustly.
- Add automatic marker-height compensation for thick items.
- Provide signed installers for Windows and macOS.

## 14. Contact

Syed Muhammad Hamza — [m.hamza.aiexpert@gmail.com](mailto:m.hamza.aiexpert@gmail.com)
