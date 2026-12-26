import json
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

from app.core.config import Settings, get_settings
from app.core.exceptions import InvalidRequestError, ResourceNotFoundError
from app.core.pagination import PaginatedResponse, PaginationParams
from app.db.session import get_db
from app.infrastructure.airflow import AirflowClient, AirflowClientError
from app.modules.auth.dependencies import get_current_user
from app.modules.documents.models import ImportBatch, ImportRecord
from app.modules.etl.models import EtlRun
from app.modules.etl.pipeline import run_etl_for_import_batch
from app.modules.etl.schemas import EtlRunResponse, EtlTriggerResponse
from app.modules.users.models import User
from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

router = APIRouter(tags=["etl"])


@router.post(
    "/imports/{import_id}/run-etl",
    response_model=EtlTriggerResponse,
    status_code=status.HTTP_200_OK,
)
def trigger_etl(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> EtlTriggerResponse:
    return run_etl_for_import_batch(db, import_id, settings, user_id=current_user.id)


@router.get(
    "/imports/{import_id}/etl-runs",
    response_model=PaginatedResponse[EtlRunResponse],
)
def list_etl_runs(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[EtlRunResponse]:
    batch = db.scalar(
        select(ImportBatch).where(
            ImportBatch.id == import_id, ImportBatch.user_id == current_user.id
        )
    )
    if batch is None:
        raise ResourceNotFoundError("Import batch not found.")

    base = select(EtlRun).where(
        EtlRun.import_batch_id == import_id, EtlRun.user_id == current_user.id
    )
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = list(
        db.scalars(
            base.order_by(EtlRun.started_at.desc(), EtlRun.id.desc())
            .offset(params.offset)
            .limit(params.page_size)
        )
    )
    return PaginatedResponse.create(
        items=[EtlRunResponse.model_validate(r) for r in rows],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/imports/{import_id}/pipeline-status")
def get_pipeline_status(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, Any]:
    batch = db.scalar(
        select(ImportBatch).where(
            ImportBatch.id == import_id, ImportBatch.user_id == current_user.id
        )
    )
    if batch is None:
        raise ResourceNotFoundError("Import batch not found.")

    latest_etl = db.scalar(
        select(EtlRun)
        .where(EtlRun.import_batch_id == import_id, EtlRun.user_id == current_user.id)
        .order_by(EtlRun.started_at.desc())
        .limit(1)
    )

    airflow_status: dict[str, Any] = {"available": False, "state": None, "tasks": []}
    if settings.airflow_enabled and batch.airflow_dag_run_id:
        try:
            airflow_status = AirflowClient(settings).get_dag_run_tasks(batch.airflow_dag_run_id)
        except AirflowClientError:
            airflow_status = {"available": False, "state": None, "tasks": []}

    artifact_dir = Path(settings.etl_artifacts_root) / str(batch.id)
    artifacts = {
        "bronze": (artifact_dir / "bronze_extracted.json").exists(),
        "silver": (artifact_dir / "silver_transformed.parquet").exists()
        or batch.total_records > 0,
        "quarantine": (artifact_dir / "quarantined_records.json").exists(),
        "reconciliation": (artifact_dir / "reconciliation_report.json").exists(),
    }

    airflow_ui = settings.airflow_api_base_url.rstrip("/").removesuffix("/api/v2")
    return {
        "import_batch_id": str(batch.id),
        "document_id": str(batch.document_id) if batch.document_id else None,
        "processing_status": batch.processing_status,
        "dispatch_status": batch.dispatch_status,
        "airflow_dag_run_id": batch.airflow_dag_run_id,
        "airflow": airflow_status,
        "latest_etl_run": EtlRunResponse.model_validate(latest_etl).model_dump(mode="json")
        if latest_etl
        else None,
        "artifacts": artifacts,
        "dashboards": {
            "airflow_url": f"{airflow_ui}/dags/{settings.airflow_ingestion_dag_id}",
            "spark_history_url": "http://localhost:18080",
        },
    }


@router.get("/imports/{import_id}/artifacts/{artifact_name}")
def get_pipeline_artifact_preview(
    import_id: UUID,
    artifact_name: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, Any]:
    if artifact_name not in {"bronze", "silver", "quarantine", "reconciliation"}:
        raise InvalidRequestError("Unsupported artifact name.")

    batch = db.scalar(
        select(ImportBatch).where(
            ImportBatch.id == import_id, ImportBatch.user_id == current_user.id
        )
    )
    if batch is None:
        raise ResourceNotFoundError("Import batch not found.")

    artifact_dir = Path(settings.etl_artifacts_root) / str(batch.id)
    file_map = {
        "bronze": "bronze_extracted.json",
        "quarantine": "quarantined_records.json",
        "reconciliation": "reconciliation_report.json",
    }

    if artifact_name in file_map:
        path = artifact_dir / file_map[artifact_name]
        if not path.exists():
            raise ResourceNotFoundError(f"Artifact '{artifact_name}' is not available.")
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("records"), list):
            data["records"] = data["records"][:50]
        return {"artifact": artifact_name, "data": data}

    # Silver preview: return transformed staging rows safely from PostgreSQL (bounded to 50)
    rows = list(
        db.scalars(
            select(ImportRecord)
            .where(ImportRecord.import_id == batch.id)
            .order_by(ImportRecord.source_row_number.asc())
            .limit(50)
        )
    )
    return {
        "artifact": "silver",
        "data": {
            "import_batch_id": str(batch.id),
            "parquet_exists": (artifact_dir / "silver_transformed.parquet").exists(),
            "total_records": batch.total_records,
            "records": [
                {
                    "source_row_number": r.source_row_number,
                    "validation_status": r.validation_status,
                    "transformed_payload": r.transformed_payload,
                }
                for r in rows
            ],
        },
    }
