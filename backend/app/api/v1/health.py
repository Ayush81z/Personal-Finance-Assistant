from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.db.session import DatabaseManager, get_database_manager

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    application: str
    version: str


class ReadinessResponse(BaseModel):
    status: str
    database: str
    detail: str | None = None


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
def get_health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Liveness probe: confirms FastAPI is running independently of PostgreSQL."""
    return HealthResponse(
        status="healthy",
        application=settings.app_name,
        version=settings.app_version,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
def get_readiness(
    response: Response,
    db_manager: Annotated[DatabaseManager, Depends(get_database_manager)],
) -> ReadinessResponse:
    """Readiness probe: executes SELECT 1 against configured PostgreSQL."""
    is_ready, reason = db_manager.check_connectivity()
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(
            status="not_ready",
            database="unavailable",
            detail=reason,
        )
    return ReadinessResponse(
        status="ready",
        database="connected",
    )
