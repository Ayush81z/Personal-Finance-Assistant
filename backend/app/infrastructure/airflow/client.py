"""HTTP client for triggering and inspecting Apache Airflow 3.x DAG runs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class AirflowClientError(RuntimeError):
    """Raised when Airflow REST API communication fails."""


class AirflowClient:
    """Thin Airflow 3.x REST API client with JWT token acquisition and idempotent DAG runs."""

    def __init__(self, settings: Settings, timeout_seconds: float = 10.0) -> None:
        self._base_url = settings.airflow_api_base_url.rstrip("/").removesuffix("/api/v2")
        self._username = settings.airflow_api_username
        self._password = settings.airflow_api_password
        self._ingestion_dag_id = settings.airflow_ingestion_dag_id
        self._timeout = timeout_seconds

    @staticmethod
    def deterministic_run_id(batch_id: UUID) -> str:
        return f"fiscally_batch_{batch_id}"

    def _obtain_access_token(self, client: httpx.Client) -> str | None:
        payload = {"username": self._username, "password": self._password}
        for token_path in ("/auth/token", "/api/v2/auth/token"):
            try:
                resp = client.post(f"{self._base_url}{token_path}", json=payload)
            except httpx.HTTPError as exc:
                raise AirflowClientError(f"Unable to reach Airflow API at {self._base_url}: {exc}") from exc
            if resp.status_code in (200, 201):
                data = resp.json()
                token = data.get("access_token")
                if token:
                    return str(token)
        return None

    def trigger_ingestion_dag(
        self,
        batch_id: UUID,
        *,
        dag_run_id: str | None = None,
    ) -> str:
        """Trigger `financial_document_ingestion` for an import batch idempotently."""
        run_id = dag_run_id or self.deterministic_run_id(batch_id)
        url = f"{self._base_url}/api/v2/dags/{self._ingestion_dag_id}/dagRuns"
        body: dict[str, Any] = {
            "dag_run_id": run_id,
            "logical_date": datetime.now(UTC).isoformat(),
            "conf": {"import_batch_id": str(batch_id)},
        }

        with httpx.Client(timeout=self._timeout) as client:
            token = self._obtain_access_token(client)
            headers: dict[str, str] = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"

            try:
                resp = client.post(url, json=body, headers=headers)
            except httpx.HTTPError as exc:
                raise AirflowClientError(f"Airflow trigger request failed: {exc}") from exc

            if resp.status_code in (200, 201):
                data = resp.json()
                return str(data.get("dag_run_id") or run_id)

            if resp.status_code == 409:
                logger.info("Airflow DAG run %s already exists (idempotent).", run_id)
                return run_id

            raise AirflowClientError(
                f"Airflow trigger returned HTTP {resp.status_code}: {resp.text[:400]}"
            )

    def get_dag_run_tasks(self, dag_run_id: str) -> dict[str, Any]:
        """Fetch DAG run state and task instance summaries without exposing credentials."""
        run_url = f"{self._base_url}/api/v2/dags/{self._ingestion_dag_id}/dagRuns/{dag_run_id}"
        tasks_url = f"{run_url}/taskInstances"
        with httpx.Client(timeout=self._timeout) as client:
            token = self._obtain_access_token(client)
            headers: dict[str, str] = {}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            try:
                run_resp = client.get(run_url, headers=headers)
                tasks_resp = client.get(tasks_url, headers=headers)
            except httpx.HTTPError as exc:
                raise AirflowClientError(f"Airflow status lookup failed: {exc}") from exc

            if run_resp.status_code != 200:
                return {"available": False, "state": None, "tasks": []}

            run_data = run_resp.json()
            tasks_data = tasks_resp.json().get("task_instances", []) if tasks_resp.status_code == 200 else []
            return {
                "available": True,
                "dag_run_id": dag_run_id,
                "state": run_data.get("state"),
                "start_date": run_data.get("start_date"),
                "end_date": run_data.get("end_date"),
                "tasks": [
                    {
                        "task_id": t.get("task_id"),
                        "state": t.get("state"),
                        "try_number": t.get("try_number"),
                        "duration": t.get("duration"),
                        "start_date": t.get("start_date"),
                        "end_date": t.get("end_date"),
                    }
                    for t in tasks_data
                ],
            }
