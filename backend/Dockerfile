# Fiscally FastAPI backend container image (Python 3.11).
# Build: docker build -t fiscally-backend ./backend
# Run:   docker run --env-file ./backend/.env -p 8000:8000 fiscally-backend
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app \
    PORT=8000 \
    WEB_CONCURRENCY=2

WORKDIR /app

# Java is required by PySpark analytics; Tesseract provides optional OCR.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        curl \
        default-jre-headless \
        libgomp1 \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN python -m pip install --upgrade pip && python -m pip install -r requirements.txt

COPY . .
RUN mkdir -p /app/storage \
    && useradd --create-home --uid 10001 --shell /bin/bash fiscally \
    && chown -R fiscally:fiscally /app

USER fiscally

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/api/v1/health" || exit 1

CMD ["bash", "scripts/azure_start.sh"]
