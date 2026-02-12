# Use an official Python runtime as a parent image
FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src/backend

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast package management
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy workspace definition and lock file
# Expecting build context to be project root (.)
COPY pyproject.toml uv.lock .
COPY src/backend/pyproject.toml src/backend/
COPY src/backend/uv.lock src/backend/

# Install dependencies using uv
# Sync the environment to the lock file
# Install dependencies using uv
# Install into system python to avoid venv being overwritten by volume mount
ENV UV_PROJECT_ENVIRONMENT="/usr/local"
WORKDIR /app/src/backend
RUN uv sync --frozen

# Copy the rest of the backend application
COPY src/backend/ /app/src/backend/

# Expose port
EXPOSE 8000

# Default command (overridden by docker-compose)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
