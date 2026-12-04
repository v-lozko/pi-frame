from __future__ import annotations

from datetime import time
from pathlib import Path

import pytest

from pi_frame.config import Config, ConfigError, load_config, resolve_config_path


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(text)
    return path


def test_missing_file_gives_defaults(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "nope.toml")
    assert cfg == Config()
    assert cfg.slideshow.slide_seconds == 30
    assert cfg.slideshow.transition == "crossfade"
    assert (cfg.screen.width, cfg.screen.height) == (1920, 1080)
    assert cfg.quiet_hours.enabled is False


def test_none_path_gives_defaults() -> None:
    assert load_config(None) == Config()


def test_full_config_is_parsed(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        """
        [library]
        photo_dir = "/srv/photos"
        inbox_dir = "inbox"
        state_dir = "/srv/state"
        storage_cap_mb = 512
        import_interval_seconds = 5

        [slideshow]
        slide_seconds = 12.5
        transition = "none"
        transition_seconds = 0.5
        fps = 20

        [screen]
        width = 1280
        height = 800
        power = "blank"

        [quiet_hours]
        enabled = true
        start = "22:30"
        end = "06:15"
        """,
    )
    cfg = load_config(path)
    assert cfg.library.photo_dir == Path("/srv/photos")
    assert cfg.library.inbox_dir == tmp_path / "inbox"  # relative to config file
    assert cfg.library.storage_cap_mb == 512
    assert cfg.library.import_interval_seconds == 5
    assert cfg.slideshow.slide_seconds == 12.5
    assert cfg.slideshow.transition == "none"
    assert cfg.slideshow.fps == 20
    assert cfg.screen.size == (1280, 800)
    assert cfg.screen.power == "blank"
    assert cfg.quiet_hours.enabled is True
    assert cfg.quiet_hours.start == time(22, 30)
    assert cfg.quiet_hours.end == time(6, 15)


def test_partial_config_keeps_other_defaults(tmp_path: Path) -> None:
    cfg = load_config(write(tmp_path, "[slideshow]\nslide_seconds = 10\n"))
    assert cfg.slideshow.slide_seconds == 10
    assert cfg.slideshow.transition == Config().slideshow.transition
    assert cfg.screen == Config().screen


def test_tilde_paths_are_expanded(tmp_path: Path) -> None:
    cfg = load_config(write(tmp_path, '[library]\nphoto_dir = "~/pics"\n'))
    assert cfg.library.photo_dir == Path.home() / "pics"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[slideshow]\nslide_seconds = 0\n", "slideshow.slide_seconds must be > 0"),
        ("[slideshow]\nslide_seconds = 'x'\n", "slideshow.slide_seconds must be a number"),
        ("[slideshow]\ntransition = 'wipe'\n", "slideshow.transition must be one of"),
        ("[slideshow]\nfps = 0\n", "slideshow.fps must be > 0"),
        ("[screen]\nwidth = -1\n", "screen.width must be > 0"),
        ("[screen]\nwidth = 1.5\n", "screen.width must be an integer"),
        ("[screen]\npower = 'magic'\n", "screen.power must be one of"),
        ("[library]\nstorage_cap_mb = 0\n", "library.storage_cap_mb must be > 0"),
        ("[library]\nphoto_dir = 3\n", "library.photo_dir must be a string"),
        ("[quiet_hours]\nstart = '25:00'\n", "quiet_hours.start must be HH:MM"),
        ("[quiet_hours]\nenabled = 'yes'\n", "quiet_hours.enabled must be a boolean"),
        ("[slideshow]\nbogus = 1\n", "unknown key slideshow.bogus"),
        ("[bogus]\nx = 1\n", "unknown key bogus"),
        ("slideshow = 3\n", "slideshow must be a table"),
    ],
)
def test_invalid_values_raise(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_config(write(tmp_path, text))


def test_bool_is_not_accepted_as_number(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"slideshow\.fps must be an integer"):
        load_config(write(tmp_path, "[slideshow]\nfps = true\n"))


def test_invalid_toml_raises_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(write(tmp_path, "[slideshow\n"))


def test_transition_longer_than_slide_is_rejected(tmp_path: Path) -> None:
    text = "[slideshow]\nslide_seconds = 2\ntransition_seconds = 3\n"
    with pytest.raises(ConfigError, match="transition_seconds must be shorter"):
        load_config(write(tmp_path, text))


def test_resolve_config_path_prefers_explicit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PI_FRAME_CONFIG", str(tmp_path / "env.toml"))
    assert resolve_config_path(tmp_path / "cli.toml") == tmp_path / "cli.toml"


def test_resolve_config_path_uses_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PI_FRAME_CONFIG", str(tmp_path / "env.toml"))
    assert resolve_config_path(None) == tmp_path / "env.toml"


def test_resolve_config_path_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PI_FRAME_CONFIG", raising=False)
    assert resolve_config_path(None) == Path.home() / ".config" / "pi-frame" / "config.toml"
