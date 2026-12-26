"""Scheduled Airflow recovery DAG to redispatch pending or failed-dispatch import batches."""

from __future__ import annotations

import json
import logging
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from airflow.sdk import DAG, task

logger = logging.getLogger(__name__)

FISCALLY_PYTHON = os.environ.get("FISCALLY_PYTHON", "/opt/fiscally/venv/bin/python")
BACKEND_DIR = Path(os.environ.get("PYTHONPATH", "/opt/fiscally/backend"))

default_args: dict[str, Any] = {
    "owner": "fiscally",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(seconds=30),
    "execution_timeout": timedelta(minutes=5),
}


with DAG(
    dag_id="financial_ingestion_recovery",
    description="Periodically recover and dispatch eligible pending/dispatch_failed import batches.",
    default_args=default_args,
    schedule=os.environ.get("AIRFLOW_RECOVERY_SCHEDULE", "*/5 * * * *"),
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["fiscally", "recovery", "ingestion"],
) as dag:

    @task
    def dispatch_pending_batches() -> dict[str, int]:
        proc = subprocess.run(
            [FISCALLY_PYTHON, "-m", "app.modules.etl.airflow_cli", "recover"],
            cwd=str(BACKEND_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.stdout:
            logger.info("Recovery stdout:\n%s", proc.stdout[-2000:])
        if proc.stderr:
            logger.warning("Recovery stderr:\n%s", proc.stderr[-2000:])
        if proc.returncode != 0:
            raise RuntimeError(f"Recovery CLI failed with exit code {proc.returncode}")
        return json.loads(proc.stdout.strip().splitlines()[-1])

    dispatch_pending_batches()
