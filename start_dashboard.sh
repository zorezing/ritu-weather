#!/usr/bin/env bash
# One-click training dashboard (Linux/macOS): http://localhost:8765
# Auto-pulls git every 30s so the other laptop's finished jobs appear.
set -e
cd "$(dirname "$0")"
[ -f .venv/bin/activate ] && source .venv/bin/activate
python -m training.dashboard --shared-dir runs --port 8765 --sync git
