#!/usr/bin/env bash
# One-click training dashboard (Linux/macOS): http://localhost:8765
set -e
cd "$(dirname "$0")"
[ -f .venv/bin/activate ] && source .venv/bin/activate
SHARED="${SHARED:-runs}"
python -m training.dashboard --shared-dir "$SHARED" --port 8765
