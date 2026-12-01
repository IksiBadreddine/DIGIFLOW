FROM python:3.13-slim

WORKDIR /app

# Use HTTPS for Debian repositories to avoid HTTP 403 errors
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' \
    /etc/apt/sources.list.d/debian.sources

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    tesseract-ocr \
    tesseract-ocr-fra \
    tesseract-ocr-eng \
    poppler-utils \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml uv.lock ./

RUN pip install --no-cache-dir uv \
    && uv sync --locked --no-install-project

# Copy backend source code
COPY backend/ ./backend/

WORKDIR /app/backend

# Create non-root user
RUN useradd --create-home --uid 10001 digiflow \
    && chown -R digiflow:digiflow /app

USER digiflow

EXPOSE 8000

# Start FastAPI application
CMD ["/app/.venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]