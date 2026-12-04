from __future__ import annotations

from datetime import time
from pathlib import Path

from pi_frame.config import Config, QuietHours, SlideshowConfig, dump_config, load_config


def test_dump_roundtrips(tmp_path: Path) -> None:
    cfg = Config(
        slideshow=SlideshowConfig(slide_seconds=12.5, transition="none"),
        quiet_hours=QuietHours(enabled=True, start=time(22, 15), end=time(6, 0)),
    )
    path = tmp_path / "c.toml"
    path.write_text(dump_config(cfg))
    assert load_config(path) == cfg


def test_dump_defaults_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text(dump_config(Config()))
    assert load_config(path) == Config()


ROOT = Path(__file__).resolve().parent.parent


def test_example_config_documents_the_defaults() -> None:
    assert load_config(ROOT / "config.example.toml") == Config()


def test_dev_config_is_valid() -> None:
    load_config(ROOT / "dev.toml")
