#!/bin/bash
# Hermes TUI launcher
# Usage: ./run.sh              (dark theme)
#        ./run.sh --light      (light theme)
DIR="$(cd "$(dirname "$0")" && pwd)"
exec ~/.hermes/hermes-agent/venv/bin/python3 "$DIR/main.py" "$@"
