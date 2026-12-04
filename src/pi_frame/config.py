"""Load and validate the TOML configuration file."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields
from datetime import time
from pathlib import Path
from typing import Any, Literal, cast, get_args

Transition = Literal["crossfade", "none"]
PowerMode = Literal["vcgencmd", "blank"]

CONFIG_ENV_VAR = "PI_FRAME_CONFIG"


class ConfigError(ValueError):
    """Raised when the config file is unreadable or contains invalid values."""


def _frame_dir(name: str) -> Path:
    return Path.home() / "frame" / name


@dataclass(frozen=True)
class LibraryConfig:
    photo_dir: Path = field(default_factory=lambda: _frame_dir("library"))
    inbox_dir: Path = field(default_factory=lambda: _frame_dir("inbox"))
    state_dir: Path = field(default_factory=lambda: _frame_dir("state"))
    storage_cap_mb: int = 4096
    import_interval_seconds: float = 10.0

    @property
    def storage_cap_bytes(self) -> int:
        return self.storage_cap_mb * 1024 * 1024


@dataclass(frozen=True)
class SlideshowConfig:
    slide_seconds: float = 30.0
    transition: Transition = "crossfade"
    transition_seconds: float = 1.5
    fps: int = 30


@dataclass(frozen=True)
class ScreenConfig:
    width: int = 1920
    height: int = 1080
    power: PowerMode = "vcgencmd"

    @property
    def size(self) -> tuple[int, int]:
        return (self.width, self.height)


@dataclass(frozen=True)
class QuietHours:
    enabled: bool = False
    start: time = time(23, 0)
    end: time = time(7, 0)


@dataclass(frozen=True)
class Config:
    library: LibraryConfig = field(default_factory=LibraryConfig)
    slideshow: SlideshowConfig = field(default_factory=SlideshowConfig)
    screen: ScreenConfig = field(default_factory=ScreenConfig)
    quiet_hours: QuietHours = field(default_factory=QuietHours)


def resolve_config_path(explicit: Path | None) -> Path:
    """Pick the config path: explicit argument, then $PI_FRAME_CONFIG, then the user default."""
    if explicit is not None:
        return explicit
    env = os.environ.get(CONFIG_ENV_VAR)
    if env:
        return Path(env)
    return Path.home() / ".config" / "pi-frame" / "config.toml"


def load_config(path: Path | None) -> Config:
    """Load config from ``path``. A missing file (or ``None``) yields all defaults."""
    if path is None or not path.exists():
        return Config()
    try:
        raw = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: invalid TOML: {exc}") from exc
    return _parse(raw, base_dir=path.parent)


def _toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, time):
        return f'"{value.strftime("%H:%M")}"'
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def dump_config(config: Config) -> str:
    """Render ``config`` as TOML that ``load_config`` reads back to an equal ``Config``."""
    lines: list[str] = []
    for section in fields(config):
        lines.append(f"[{section.name}]")
        table = getattr(config, section.name)
        lines.extend(f"{f.name} = {_toml_value(getattr(table, f.name))}" for f in fields(table))
        lines.append("")
    return "\n".join(lines)


# --- parsing -----------------------------------------------------------------------------------


class _Section:
    """Typed accessors over one TOML table that track which keys were consumed."""

    def __init__(self, name: str, data: dict[str, Any], base_dir: Path) -> None:
        self._name = name
        self._data = data
        self._base_dir = base_dir
        self._seen: set[str] = set()

    def _get(self, key: str) -> object:
        self._seen.add(key)
        return self._data.get(key)

    def _key(self, key: str) -> str:
        return f"{self._name}.{key}"

    def number(self, key: str, default: float) -> float:
        value = self._get(key)
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ConfigError(f"{self._key(key)} must be a number")
        if value <= 0:
            raise ConfigError(f"{self._key(key)} must be > 0")
        return float(value)

    def integer(self, key: str, default: int) -> int:
        value = self._get(key)
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(f"{self._key(key)} must be an integer")
        if value <= 0:
            raise ConfigError(f"{self._key(key)} must be > 0")
        return value

    def boolean(self, key: str, default: bool) -> bool:
        value = self._get(key)
        if value is None:
            return default
        if not isinstance(value, bool):
            raise ConfigError(f"{self._key(key)} must be a boolean")
        return value

    def path(self, key: str, default: Path) -> Path:
        value = self._get(key)
        if value is None:
            return default
        if not isinstance(value, str):
            raise ConfigError(f"{self._key(key)} must be a string")
        p = Path(value).expanduser()
        return p if p.is_absolute() else self._base_dir / p

    def choice(self, key: str, default: str, allowed: tuple[str, ...]) -> str:
        value = self._get(key)
        if value is None:
            return default
        if value not in allowed:
            raise ConfigError(f"{self._key(key)} must be one of {', '.join(allowed)}")
        return value

    def clock(self, key: str, default: time) -> time:
        value = self._get(key)
        if value is None:
            return default
        if isinstance(value, time):  # TOML local-time literal, e.g. start = 23:00:00
            return value
        try:
            if not isinstance(value, str):
                raise ValueError
            return time.fromisoformat(value)
        except ValueError:
            raise ConfigError(f"{self._key(key)} must be HH:MM") from None

    def check_unknown(self) -> None:
        for key in self._data:
            if key not in self._seen:
                raise ConfigError(f"unknown key {self._key(key)}")


def _section(raw: dict[str, Any], name: str, base_dir: Path) -> _Section:
    data = raw.get(name, {})
    if not isinstance(data, dict):
        raise ConfigError(f"{name} must be a table")
    return _Section(name, data, base_dir)


def _parse(raw: dict[str, Any], base_dir: Path) -> Config:
    known = {"library", "slideshow", "screen", "quiet_hours"}
    for key in raw:
        if key not in known:
            raise ConfigError(f"unknown key {key}")
    d = Config()

    s = _section(raw, "library", base_dir)
    library = LibraryConfig(
        photo_dir=s.path("photo_dir", d.library.photo_dir),
        inbox_dir=s.path("inbox_dir", d.library.inbox_dir),
        state_dir=s.path("state_dir", d.library.state_dir),
        storage_cap_mb=s.integer("storage_cap_mb", d.library.storage_cap_mb),
        import_interval_seconds=s.number(
            "import_interval_seconds", d.library.import_interval_seconds
        ),
    )
    s.check_unknown()

    s = _section(raw, "slideshow", base_dir)
    slideshow = SlideshowConfig(
        slide_seconds=s.number("slide_seconds", d.slideshow.slide_seconds),
        transition=cast(
            Transition, s.choice("transition", d.slideshow.transition, get_args(Transition))
        ),
        transition_seconds=s.number("transition_seconds", d.slideshow.transition_seconds),
        fps=s.integer("fps", d.slideshow.fps),
    )
    s.check_unknown()
    if slideshow.transition_seconds >= slideshow.slide_seconds:
        raise ConfigError("slideshow.transition_seconds must be shorter than slide_seconds")

    s = _section(raw, "screen", base_dir)
    screen = ScreenConfig(
        width=s.integer("width", d.screen.width),
        height=s.integer("height", d.screen.height),
        power=cast(PowerMode, s.choice("power", d.screen.power, get_args(PowerMode))),
    )
    s.check_unknown()

    s = _section(raw, "quiet_hours", base_dir)
    quiet = QuietHours(
        enabled=s.boolean("enabled", d.quiet_hours.enabled),
        start=s.clock("start", d.quiet_hours.start),
        end=s.clock("end", d.quiet_hours.end),
    )
    s.check_unknown()

    return Config(library=library, slideshow=slideshow, screen=screen, quiet_hours=quiet)
