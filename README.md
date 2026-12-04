# pi-frame

A lightweight digital photo frame for a Raspberry Pi 3. It runs a full-screen pygame slideshow
drawn straight to the screen with KMS/DRM, so there is no desktop or browser. Features:

- crossfades between photos
- scale-to-fit with a blurred background fill
- a shuffle that shows every photo once before repeating, and remembers its place across reboots
- quiet hours that switch the screen off overnight
- a storage cap that deletes the oldest photos when the library gets too big

## How it works

```
~/frame/inbox/  ──(import: EXIF-rotate, resize to screen)──▶  ~/frame/library/  ──▶  slideshow
```

The `pi-frame-display` systemd service runs the slideshow. It also checks the inbox every few
seconds. When a photo arrives, the service processes it into the library and deletes the original.
Files it can't import are moved to `inbox/failed/`.

## Develop on your laptop

You need [uv](https://docs.astral.sh/uv/). On a Mac: `brew install uv`.

```sh
make install   # uv sync + pre-commit hooks
make check     # ruff, ruff format --check, mypy --strict, pytest
make run       # windowed slideshow; drop photos in .dev/inbox
```

Other commands:

```sh
uv run pi-frame check-config            # validate and print the effective config
uv run pi-frame import --once           # process the inbox right now and exit
uv run pi-frame display --windowed
```

## Set up the Pi

### 1. Flash the SD card with Raspberry Pi Imager

1. Choose **Raspberry Pi 3** → **Raspberry Pi OS Lite (64-bit)** → your SD card.
2. Click **Edit settings** (or press Ctrl/Cmd+Shift+X) when asked about OS customisation, and set:
   - **Hostname:** `frame`
   - **Username:** `pi`, with a password of your choice. The deploy scripts assume `pi`.
   - **Wireless LAN:** your network, and set the country.
   - **Locale / time zone:** your local time zone. Quiet hours use it.
   - **Services** tab: **Enable SSH** → **Allow public-key authentication only**, then paste your
     public key, e.g. the contents of `~/.ssh/id_ed25519.pub`. If you don't have a key yet, run
     `ssh-keygen -t ed25519`.
3. Write the card, put it in the Pi, connect the screen over HDMI, and power on. The first boot
   takes a few minutes.
4. Check you can log in: `ssh pi@frame.local`

### 2. Bootstrap and deploy

```sh
make pi-setup   # once: apt libs, uv, folders, default config, systemd unit
make deploy     # every time: rsync code, uv sync --frozen --no-dev, restart the service
make logs       # follow the service log
```

`make pi-setup` creates `~/.config/pi-frame/config.toml` on the Pi from `config.example.toml`.
Edit it there, then run `sudo systemctl restart pi-frame-display`.

If your Pi isn't `pi@frame.local`, set `PI_HOST`, e.g. `make deploy PI_HOST=pi@192.168.1.50`.

### 3. Add photos

Copy photos into the inbox:

```sh
scp ~/Pictures/holiday/*.jpg pi@frame.local:frame/inbox/
```

They show up within about 10 seconds. Only the processed, screen-sized copies stay on the Pi.

## Configuration

See [`config.example.toml`](config.example.toml). Every key is optional and the file lists the
defaults. Unknown keys and invalid values are rejected with a clear message.

| Section        | Key                       | Default            |
|----------------|---------------------------|--------------------|
| `library`      | `photo_dir`, `inbox_dir`, `state_dir` | `~/frame/library`, `~/frame/inbox`, `~/frame/state` |
|                | `storage_cap_mb`          | `4096`             |
|                | `import_interval_seconds` | `10`               |
| `slideshow`    | `slide_seconds`           | `30`               |
|                | `transition`              | `"crossfade"` / `"none"` |
|                | `transition_seconds`      | `1.5`              |
|                | `fps`                     | `30`               |
| `screen`       | `width`, `height`         | `1920`, `1080`     |
|                | `power`                   | `"vcgencmd"` / `"blank"` |
| `quiet_hours`  | `enabled`, `start`, `end` | `false`, `"23:00"`, `"07:00"` |

## Troubleshooting on the Pi

- **Check that pygame can use KMS/DRM.** Stop the service and run:
  ```sh
  sudo systemctl stop pi-frame-display
  SDL_VIDEODRIVER=kmsdrm ~/pi-frame/.venv/bin/pi-frame display
  ```
  The log line `display: driver=KMSDRM size=(…)` means it works. If SDL reports that `kmsdrm`
  is not available, the SDL bundled in the pygame wheel lacks that backend. In that case, build
  pygame against the system SDL instead:
  1. Run `sudo apt install libsdl2-dev libsdl2-image-dev libsdl2-ttf-dev libsdl2-mixer-dev libfreetype-dev pkg-config`.
  2. Add `no-binary-package = ["pygame"]` under `[tool.uv]` in `pyproject.toml`.
  3. Run `make deploy`.
- **The screen doesn't switch off in quiet hours.** `vcgencmd display_power` may not work with
  the full KMS driver. Set `screen.power = "blank"` to show a black screen instead.
- **Crossfades stutter.** Lower `slideshow.fps`, e.g. to `20`, or set `transition = "none"`.
- **Permission denied on `/dev/dri`.** The service runs with the `video` and `render` groups,
  and `make pi-setup` also adds `pi` to them.
