"""Airflow DAG for orchestrating Fiscally document extraction and PySpark ETL."""

from __future__ import annotations

import json
import logging
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from airflow.exceptions import AirflowFailException
from airflow.sdk import DAG, task

logger = logging.getLogger(__name__)

FISCALLY_PYTHON = os.environ.get("FISCALLY_PYTHON", "/opt/fiscally/venv/bin/python")
BACKEND_DIR = Path(os.environ.get("PYTHONPATH", "/opt/fiscally/backend"))


def _run_fiscally_cli(args: list[str]) -> str:
    proc = subprocess.run(
        [FISCALLY_PYTHON, "-m", *args],
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.stdout:
        logger.info("CLI stdout (%s):\n%s", args[0], proc.stdout[-4000:])
    if proc.stderr:
        logger.warning("CLI stderr (%s):\n%s", args[0], proc.stderr[-4000:])
    if proc.returncode == 2:
        raise AirflowFailException(proc.stderr.strip() or f"Non-retryable failure in {args[0]}")
    if proc.returncode != 0:
        raise RuntimeError(f"Command {args} failed with exit code {proc.returncode}")
    return proc.stdout.strip()


def _mark_batch_failed(context: dict[str, Any]) -> None:
    """Persist failed state on ImportBatch and Document when a DAG task fails permanently."""
    dag_run = context.get("dag_run")
    conf = (dag_run.conf or {}) if dag_run else {}
    raw_batch_id = conf.get("import_batch_id")
    if not raw_batch_id:
        return

    ti = context.get("task_instance")
    task_id = ti.task_id if ti else "unknown"
    exc = context.get("exception")
    error_text = f"Airflow task '{task_id}' failed: {exc}" if exc else f"Airflow task '{task_id}' failed."

    subprocess.run(
        [
            FISCALLY_PYTHON,
            "-m",
            "app.modules.etl.airflow_cli",
            "mark-failed",
            "--import-batch-id",
            str(raw_batch_id),
            "--error-message",
            error_text[:1500],
        ],
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        check=False,
    )


default_args: dict[str, Any] = {
    "owner": "fiscally",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(seconds=30),
    "execution_timeout": timedelta(minutes=15),
    "on_failure_callback": _mark_batch_failed,
}


with DAG(
    dag_id="financial_document_ingestion",
    description="Extract uploaded financial documents and run PySpark ETL staging pipeline.",
    default_args=default_args,
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=2,
    tags=["fiscally", "ingestion", "pyspark"],
) as dag:

    @task
    def validate_import_batch(**context: Any) -> dict[str, str]:
        dag_run = context["dag_run"]
        conf = dag_run.conf or {}
        raw_batch_id = conf.get("import_batch_id")
        if not raw_batch_id:
            raise AirflowFailException("Missing required dag_run.conf['import_batch_id'].")

        stdout = _run_fiscally_cli(
            [
                "app.modules.etl.airflow_cli",
                "validate",
                "--import-batch-id",
                str(raw_batch_id),
                "--dag-run-id",
                dag_run.run_id,
            ]
        )
        return json.loads(stdout.splitlines()[-1])

    @task
    def extract_document(batch_meta: dict[str, str]) -> dict[str, str]:
        stdout = _run_fiscally_cli(
            [
                "app.modules.etl.airflow_cli",
                "extract",
                "--import-batch-id",
                batch_meta["import_batch_id"],
                "--document-id",
                batch_meta["document_id"],
                "--user-id",
                batch_meta["user_id"],
            ]
        )
        return json.loads(stdout.splitlines()[-1])

    @task(pool="spark_etl_pool", execution_timeout=timedelta(minutes=15))
    def run_pyspark_etl(extraction_meta: dict[str, str]) -> dict[str, str]:
        _run_fiscally_cli(
            [
                "app.modules.etl.cli",
                "--import-batch-id",
                extraction_meta["import_batch_id"],
            ]
        )
        return extraction_meta

    @task
    def verify_staging_results(etl_meta: dict[str, str]) -> dict[str, Any]:
        stdout = _run_fiscally_cli(
            [
                "app.modules.etl.airflow_cli",
                "verify",
                "--import-batch-id",
                etl_meta["import_batch_id"],
            ]
        )
        return json.loads(stdout.splitlines()[-1])

    @task
    def finalize_import_status(summary: dict[str, Any]) -> dict[str, Any]:
        stdout = _run_fiscally_cli(
            [
                "app.modules.etl.airflow_cli",
                "finalize",
                "--import-batch-id",
                summary["import_batch_id"],
            ]
        )
        return json.loads(stdout.splitlines()[-1])

    batch_info = validate_import_batch()
    extraction_info = extract_document(batch_info)
    etl_info = run_pyspark_etl(extraction_info)
    staging_summary = verify_staging_results(etl_info)
    finalize_import_status(staging_summary)
