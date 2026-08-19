#!/usr/bin/env bash
# Subway Surfer Body Control — one-command setup + run (macOS / Linux)
# Usage:  bash run.sh
set -e
cd "$(dirname "$0")"

echo
echo "  ==========================================="
echo "    SUBWAY SURFER BODY CONTROL"
echo "  ==========================================="
echo

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "  [X] Python is not installed."
  echo "      Get it here: https://www.python.org/downloads/"
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "  [setup] Creating a private Python folder for this project..."
  "$PY" -m venv .venv
fi

if [ ! -f ".venv/.installed" ]; then
  echo
  echo "  [setup] Downloading packages. First time only, takes 2-3 minutes."
  echo
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
  touch .venv/.installed
fi

echo
echo "  Open Subway Surfers and CLICK ON THE GAME so it has keyboard focus."
echo "  Then stand back so your whole body is in the webcam."
echo
echo "  Press Q in the camera window to quit, C to recalibrate."
echo
exec .venv/bin/python main.py "$@"
