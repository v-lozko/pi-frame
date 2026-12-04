# pi-frame — conventions

Digital photo frame for a Raspberry Pi 3 (1 GB RAM, Pi OS Lite, no desktop).
Python 3.11+, managed with uv. Code in `src/pi_frame/`, tests in `tests/`.

## Workflow
- **Test first.** Write the failing test, watch it fail, then implement.
- **Run `make check` before finishing** any change (ruff lint + format check, mypy strict, pytest).
- Ask before adding any dependency. Current runtime deps: `pillow`, `pygame`.
  Dev deps: `ruff`, `mypy`, `pytest`, `pre-commit`. Prefer the stdlib.

## Architecture rules
- **Hardware stays in `display/`.** pygame and screen-power subprocess calls only live
  in `src/pi_frame/display/`. Everything else is pure Python plus Pillow.
- Small modules with one job each. Wire dependencies together in `display/app.py` and `cli.py`.
- Inject clocks, RNGs, subprocess runners and processors so logic is testable.
  Tests never sleep and never need a Pi or a screen.
- Photo sources implement `sources.base.PhotoSource` and write processed images into
  the library folder via `processing.process_image`.
- Write files atomically (`fsutil.atomic_write_bytes`): the display may read the
  library at any moment.
- Keep the display path light: no browsers, no heavy frameworks.

## Testing
- Use `tmp_path` and generate images with the `make_image` fixture in `tests/conftest.py`.
- pygame tests run with `SDL_VIDEODRIVER=dummy` (set in `tests/conftest.py`).
- Full type hints everywhere; `mypy --strict` covers `src` and `tests`.

## Deploy
- `make deploy` rsyncs to `pi@frame.local`, runs `uv sync --frozen --no-dev`, and restarts
  `pi-frame-display`. `make pi-setup` is the one-time bootstrap. Logs: `make logs`.
