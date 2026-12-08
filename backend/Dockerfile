# Production Dockerfile for CADVISION AI FastAPI Backend + CV Inspection Pipeline
FROM python:3.11-slim AS production

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    PORT=8000

# System runtime libraries required by OpenCV and Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies before copying application code for layer caching
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

# Create non-root runtime user and pre-create writable output/upload directories
RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser \
    && mkdir -p /app/outputs/annotated /app/outputs/reports /app/outputs/dashboard/uploads /app/outputs/dashboard/runs \
    && chown -R appuser:appgroup /app

# Copy application code and baseline pipeline outputs
COPY --chown=appuser:appgroup backend ./backend
COPY --chown=appuser:appgroup src ./src
COPY --chown=appuser:appgroup outputs/annotated ./outputs/annotated
COPY --chown=appuser:appgroup outputs/reports ./outputs/reports

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=5)" || exit 1

CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
