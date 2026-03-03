#!/bin/sh

# Clean up test coverage files, ruff cache, pytest cache, and build artifacts.
set -e

echo "Cleaning up..."

# Test coverage
rm -rf htmlcov .coverage coverage.xml

# Pytest cache
find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null

# Test data
find . -type d -name "tests_data" -exec rm -rf {} + 2>/dev/null

# Ruff cache
rm -rf .ruff_cache

# mypy cache
rm -rf .mypy_cache

# Build artifacts
rm -rf dist build *.egg-info

echo "Done."