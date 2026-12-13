# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [1.1.2] - 2026-12-13

First public release of the rewritten and packaged codebase.

### Added

- Guided three-step Kivy desktop application with live coaching tips and stabilised readings.
- Tilt-tolerant measurement pipeline based on ArUco detection and a homography to the table plane.
- Background segmentation with support for multiple light or dark items and uneven lighting.
- Distance estimation from marker pose after a one-time focal-length calibration.
- Webcam, phone-camera, photo and video inputs, including drag and drop.
- Command-line interface and documented Python API.
- Printable ArUco marker generation and result overlays.
- Portable Windows build that requires no Python installation.
- Test suite, synthetic accuracy benchmark and GitHub Actions CI.

### Changed

- Reworked repository structure, metadata, documentation and packaging for public release.

[1.1.2]: https://github.com/hamza-aiexpert/RealtimeMeasurementsOfRetailItem/releases/tag/v1.1.2
