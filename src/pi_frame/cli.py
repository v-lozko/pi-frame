"""Command-line entry point: ``pi-frame display | import | check-config``."""

from __future__ import annotations

import argparse
import contextlib
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from pi_frame.config import Config, ConfigError, dump_config, load_config, resolve_config_path
from pi_frame.display.app import run_display
from pi_frame.importer import ImportWorker
from pi_frame.sources.local_folder import LocalFolderSource

log = logging.getLogger("pi_frame")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pi-frame", description="Raspberry Pi photo frame")
    parser.add_argument(
        "--config",
        type=Path,
        help="config file (default: $PI_FRAME_CONFIG or ~/.config/pi-frame/config.toml)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    display = sub.add_parser("display", help="run the full-screen slideshow")
    display.add_argument("--windowed", action="store_true", help="window instead of fullscreen")

    imp = sub.add_parser("import", help="process photos from the inbox into the library")
    imp.add_argument(
        "--once",
        action="store_true",
        help="import what is there now and exit (default: keep polling)",
    )

    sub.add_parser("check-config", help="validate the config and print the effective values")
    return parser


def _import(config: Config, once: bool) -> int:
    lib = config.library
    source = LocalFolderSource(
        lib.inbox_dir, lib.photo_dir, config.screen.size, require_stable=not once
    )
    worker = ImportWorker(
        [source], lib.photo_dir, lib.storage_cap_bytes, lib.import_interval_seconds
    )
    if once:
        cycle = worker.run_once()
        print(
            f"imported {len(cycle.result.imported)}, failed {len(cycle.result.failed)}, "
            f"deleted {len(cycle.deleted)} (storage cap)"
        )
        return 1 if cycle.result.failed else 0
    with contextlib.suppress(KeyboardInterrupt):
        worker.run_forever()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    path = resolve_config_path(args.config)
    try:
        config = load_config(path)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    if args.command == "check-config":
        note = "" if path.exists() else " (not found, using defaults)"
        print(f"# config: {path}{note}")
        print(dump_config(config))
        return 0
    if args.command == "import":
        return _import(config, args.once)
    run_display(config, windowed=args.windowed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
