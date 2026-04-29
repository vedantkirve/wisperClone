#!/bin/bash
# wisperclone — macOS startup script
set -e

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "[setup] creating virtual environment..."
  uv venv
fi

echo "[setup] installing dependencies..."
uv pip install -r requirements.txt -q

echo "[setup] starting wisperclone..."
echo "[setup] make sure Docker backend is running: docker compose up (from repo root)"
echo ""
.venv/bin/python main.py
