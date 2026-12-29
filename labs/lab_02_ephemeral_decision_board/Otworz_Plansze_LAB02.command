#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${SOLARIS_LAB02_PORT:-8796}"
python3 "$SCRIPT_DIR/narzedzia/uruchom_plansze_lab02.py" --host 127.0.0.1 --port "$PORT"
