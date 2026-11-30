#!/usr/bin/env bash
# One-click training on this machine (Linux/macOS).
set -e
cd "$(dirname "$0")"
[ -f .venv/bin/activate ] && source .venv/bin/activate
SHARED="${SHARED:-runs}"
WORKER="${WORKER:-$(hostname)}"
echo "Starting training worker $WORKER (shared dir: $SHARED)"
python -m training.launcher --worker "$WORKER" --shared-dir "$SHARED"
