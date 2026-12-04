#!/usr/bin/env bash
# One-time bootstrap, run on the Pi by `make pi-setup` (files are copied to /tmp first).
# Safe to re-run.
set -euo pipefail

SERVICE=pi-frame-display

echo "==> apt packages (rsync for deploys; SDL2 + DRM/GBM/EGL runtime libs for KMS output)"
sudo apt-get update
sudo apt-get install -y rsync libsdl2-2.0-0 libdrm2 libgbm1 libegl1 libgles2

if [ ! -x "$HOME/.local/bin/uv" ]; then
    echo "==> installing uv"
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi

echo "==> folders"
mkdir -p "$HOME/frame/library" "$HOME/frame/inbox" "$HOME/frame/state" \
         "$HOME/.config/pi-frame" "$HOME/pi-frame"

if [ ! -f "$HOME/.config/pi-frame/config.toml" ]; then
    cp /tmp/config.example.toml "$HOME/.config/pi-frame/config.toml"
    echo "    wrote ~/.config/pi-frame/config.toml"
fi

echo "==> groups (video/render for DRM, input for keyboard)"
sudo usermod -aG video,render,input "$USER"

echo "==> systemd unit"
sudo cp "/tmp/$SERVICE.service" "/etc/systemd/system/$SERVICE.service"
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE"

echo "Done. Now run 'make deploy' from your laptop."
