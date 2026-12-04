PI_HOST ?= pi@frame.local
PI_DIR  ?= pi-frame
SERVICE := pi-frame-display

.PHONY: install fmt lint typecheck test check run deploy pi-setup logs

install:
	uv sync
	uv run pre-commit install

fmt:
	uv run ruff format .
	uv run ruff check --fix .

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run mypy

test:
	uv run pytest

check: lint typecheck test

# Windowed slideshow on the laptop. Drop photos in .dev/inbox; they are imported automatically.
run:
	mkdir -p .dev/inbox
	PI_FRAME_CONFIG=dev.toml uv run pi-frame display --windowed

deploy:
	rsync -az --delete \
		--exclude .venv --exclude .git --exclude __pycache__ --exclude tests \
		--exclude .dev --exclude '.*_cache' \
		./ $(PI_HOST):$(PI_DIR)/
	ssh $(PI_HOST) 'cd $(PI_DIR) && ~/.local/bin/uv sync --frozen --no-dev && sudo systemctl restart $(SERVICE)'

pi-setup:
	scp deploy/pi-setup.sh deploy/$(SERVICE).service config.example.toml $(PI_HOST):/tmp/
	ssh -t $(PI_HOST) 'bash /tmp/pi-setup.sh'

logs:
	ssh -t $(PI_HOST) 'journalctl -fu $(SERVICE)'
