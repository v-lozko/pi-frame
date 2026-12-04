from __future__ import annotations

from pathlib import Path

import pytest

from pi_frame import cli
from pi_frame.config import Config
from tests.conftest import MakeImage


def write_config(tmp_path: Path) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(
        '[library]\nphoto_dir = "library"\ninbox_dir = "inbox"\nstate_dir = "state"\n'
        "[screen]\nwidth = 320\nheight = 240\n"
    )
    return path


def test_check_config_prints_effective_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["--config", str(write_config(tmp_path)), "check-config"]) == 0
    out = capsys.readouterr().out
    assert "width = 320" in out
    assert str(tmp_path / "library") in out


def test_check_config_missing_file_uses_defaults(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["--config", str(tmp_path / "nope.toml"), "check-config"]) == 0
    assert "not found, using defaults" in capsys.readouterr().out


def test_invalid_config_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "bad.toml"
    path.write_text("[slideshow]\nslide_seconds = -1\n")
    assert cli.main(["--config", str(path), "check-config"]) == 2
    assert "slide_seconds must be > 0" in capsys.readouterr().err


def test_import_once_processes_inbox(tmp_path: Path, make_image: MakeImage) -> None:
    config = write_config(tmp_path)
    make_image(directory=tmp_path / "inbox", size=(640, 480))
    assert cli.main(["--config", str(config), "import", "--once"]) == 0
    assert len(list((tmp_path / "library").iterdir())) == 1
    assert list((tmp_path / "inbox").iterdir()) == []


def test_display_wires_config_to_runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[Config, bool]] = []
    monkeypatch.setattr(cli, "run_display", lambda cfg, windowed: seen.append((cfg, windowed)))
    assert cli.main(["--config", str(write_config(tmp_path)), "display", "--windowed"]) == 0
    assert seen[0][0].screen.size == (320, 240)
    assert seen[0][1] is True
