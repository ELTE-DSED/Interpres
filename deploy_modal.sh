#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Use uv run to execute modal within the project's virtual environment
uv run modal deploy "$SCRIPT_DIR/src/modal.com/app.py"
