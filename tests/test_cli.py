import json

import pytest

from retail_measure.cli import main
from retail_measure.media import read_image, write_image


def test_size(tmp_path, scene, capsys):
    image, output = tmp_path / "item.png", tmp_path / "out" / "result.png"
    write_image(image, scene())
    assert main(["size", str(image), "--json", "-o", str(output)]) == 0
    [item] = json.loads(capsys.readouterr().out)["items"]
    assert item["length_cm"] == pytest.approx(25, rel=0.02)
    assert read_image(output).shape == (720, 1280, 3)


def test_calibrate_then_distance(tmp_path, photos, capsys):
    stored = ["--calibration", str(tmp_path / "calibration.json")]
    photo, output = str(photos / "76in.jpg"), tmp_path / "distance.jpg"
    args = ["calibrate", photo, "--distance-cm", "193.04", "--marker-cm", "17", *stored]
    assert main(args) == 0
    capsys.readouterr()
    assert main(["distance", photo, "--json", "-o", str(output), *stored]) == 0
    assert json.loads(capsys.readouterr().out)["distance_cm"] == pytest.approx(193.04, rel=0.01)
    assert output.exists()


def test_distance_before_calibration(tmp_path, capsys):
    assert main(["distance", "x.jpg", "--calibration", str(tmp_path / "none.json")]) == 1
    assert "not calibrated" in capsys.readouterr().err


def test_missing_image(tmp_path, capsys):
    assert main(["size", str(tmp_path / "missing.jpg")]) == 1
    assert "Cannot read" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0", "-2", "nan", "abc"])
def test_invalid_number(value):
    with pytest.raises(SystemExit):
        main(["size", "x.jpg", "--marker-cm", value])


def test_marker(tmp_path):
    output = tmp_path / "marker.svg"
    assert main(["marker", "-o", str(output)]) == 0
    assert "<svg" in output.read_text()
