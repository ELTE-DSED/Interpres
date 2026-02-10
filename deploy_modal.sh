#!/bin/bash
set -e

source src/backend/.venv/bin/activate
modal deploy src/backend/modal_app.py
