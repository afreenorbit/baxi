#!/usr/bin/env bash
# Starts Baxi on the Pi with your settings, and its microphone if there is one. Ctrl+C stops both.
#     bash ~/baxi2/start_pi.sh
# Baxi waits for 5 quiet seconds, so it never cuts you off. For quicker answers:  BAXI_SILENCE=3 bash ~/baxi2/start_pi.sh
cd "$(dirname "$0")" || exit 1
env=~/.config/baxi/baxi2.env
[ -f "$env" ] || { echo "Run this first:  bash ~/baxi2/setup_pi.sh"; exit 1; }
set -a; source "$env"; set +a
~/baxi-venv/bin/python pi_audio.py --laptop --silence "${BAXI_SILENCE:-5}" &
trap "kill $! 2>/dev/null" EXIT
~/baxi-venv/bin/python baxi_server.py
