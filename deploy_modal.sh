#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

source "$SCRIPT_DIR/src/backend/.venv/bin/activate"
modal deploy "$SCRIPT_DIR/src/modal.com/app.py"
