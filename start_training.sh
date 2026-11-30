#!/usr/bin/env bash
# One-click training on this machine (Linux/macOS).
# Sync between laptops is via git (claims/results/metrics only).
set -e
cd "$(dirname "$0")"
[ -f .venv/bin/activate ] && source .venv/bin/activate
SYNC="${SYNC:-git}"
WORKER="${WORKER:-$(hostname)}"
echo "Starting training worker $WORKER (sync: $SYNC)"
python -m training.launcher --worker "$WORKER" --shared-dir runs --sync "$SYNC"
