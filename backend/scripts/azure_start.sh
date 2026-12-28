#!/usr/bin/env bash
# Azure App Service (Linux) startup command for the Fiscally FastAPI backend.
# Runs forward-only Alembic migrations before starting Uvicorn.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "[startup] Applying database migrations (alembic upgrade head)..."
python -m alembic upgrade head

PORT="${PORT:-8000}"
WORKERS="${WEB_CONCURRENCY:-2}"
FORWARDED_ALLOW_IPS="${FORWARDED_ALLOW_IPS:-*}"

echo "[startup] Starting Fiscally API on port ${PORT} with ${WORKERS} worker(s)..."
exec python -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT}" \
  --workers "${WORKERS}" \
  --proxy-headers \
  --forwarded-allow-ips="${FORWARDED_ALLOW_IPS}"
