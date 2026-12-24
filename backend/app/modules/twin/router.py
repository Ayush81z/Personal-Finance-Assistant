from typing import Annotated
from uuid import UUID

from app.core.pagination import PaginatedResponse, PaginationParams
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.finance.repository import FinanceRepository
from app.modules.twin.repository import TwinRepository
from app.modules.twin.schemas import (
    AssetCreate,
    AssetResponse,
    AssetUpdate,
    AssetValuationCreate,
    AssetValuationResponse,
    GoalAllocationCreate,
    GoalAllocationResponse,
    GoalCreate,
    GoalResponse,
    GoalUpdate,
    LiabilityBalanceCreate,
    LiabilityBalanceResponse,
    LiabilityCreate,
    LiabilityResponse,
    LiabilityUpdate,
)
from app.modules.twin.service import TwinService
from app.modules.users.models import User
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

router = APIRouter(tags=["digital-twin"])


def _get_service(db: Annotated[Session, Depends(get_db)]) -> TwinService:
    return TwinService(db, TwinRepository(db), FinanceRepository(db))


# --- Assets ---


@router.get("/assets", response_model=PaginatedResponse[AssetResponse])
def list_assets(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[AssetResponse]:
    return service.list_assets(current_user.id, params)


@router.post("/assets", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> AssetResponse:
    return service.create_asset(current_user.id, payload)


@router.get("/assets/{asset_id}", response_model=AssetResponse)
def get_asset(
    asset_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> AssetResponse:
    return service.get_asset(current_user.id, asset_id)


@router.patch("/assets/{asset_id}", response_model=AssetResponse)
def update_asset(
    asset_id: UUID,
    payload: AssetUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> AssetResponse:
    return service.update_asset(current_user.id, asset_id, payload)


@router.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_asset(
    asset_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> None:
    service.archive_asset(current_user.id, asset_id)


@router.get(
    "/assets/{asset_id}/valuations", response_model=PaginatedResponse[AssetValuationResponse]
)
def list_asset_valuations(
    asset_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[AssetValuationResponse]:
    return service.list_asset_valuations(current_user.id, asset_id, params)


@router.post(
    "/assets/{asset_id}/valuations",
    response_model=AssetValuationResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_asset_valuation(
    asset_id: UUID,
    payload: AssetValuationCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> AssetValuationResponse:
    return service.add_asset_valuation(current_user.id, asset_id, payload)


# --- Liabilities ---


@router.get("/liabilities", response_model=PaginatedResponse[LiabilityResponse])
def list_liabilities(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[LiabilityResponse]:
    return service.list_liabilities(current_user.id, params)


@router.post("/liabilities", response_model=LiabilityResponse, status_code=status.HTTP_201_CREATED)
def create_liability(
    payload: LiabilityCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> LiabilityResponse:
    return service.create_liability(current_user.id, payload)


@router.get("/liabilities/{liability_id}", response_model=LiabilityResponse)
def get_liability(
    liability_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> LiabilityResponse:
    return service.get_liability(current_user.id, liability_id)


@router.patch("/liabilities/{liability_id}", response_model=LiabilityResponse)
def update_liability(
    liability_id: UUID,
    payload: LiabilityUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> LiabilityResponse:
    return service.update_liability(current_user.id, liability_id, payload)


@router.delete("/liabilities/{liability_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_liability(
    liability_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> None:
    service.archive_liability(current_user.id, liability_id)


@router.get(
    "/liabilities/{liability_id}/balances",
    response_model=PaginatedResponse[LiabilityBalanceResponse],
)
def list_liability_balances(
    liability_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[LiabilityBalanceResponse]:
    return service.list_liability_balances(current_user.id, liability_id, params)


@router.post(
    "/liabilities/{liability_id}/balances",
    response_model=LiabilityBalanceResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_liability_balance(
    liability_id: UUID,
    payload: LiabilityBalanceCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> LiabilityBalanceResponse:
    return service.add_liability_balance(current_user.id, liability_id, payload)


# --- Financial Goals ---


@router.get("/goals", response_model=PaginatedResponse[GoalResponse])
def list_goals(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[GoalResponse]:
    return service.list_goals(current_user.id, params)


@router.post("/goals", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: GoalCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> GoalResponse:
    return service.create_goal(current_user.id, payload)


@router.get("/goals/{goal_id}", response_model=GoalResponse)
def get_goal(
    goal_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> GoalResponse:
    return service.get_goal(current_user.id, goal_id)


@router.patch("/goals/{goal_id}", response_model=GoalResponse)
def update_goal(
    goal_id: UUID,
    payload: GoalUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> GoalResponse:
    return service.update_goal(current_user.id, goal_id, payload)


@router.delete("/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_goal(
    goal_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> None:
    service.archive_goal(current_user.id, goal_id)


@router.get(
    "/goals/{goal_id}/allocations",
    response_model=PaginatedResponse[GoalAllocationResponse],
)
def list_goal_allocations(
    goal_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[GoalAllocationResponse]:
    return service.list_goal_allocations(current_user.id, goal_id, params)


@router.post(
    "/goals/{goal_id}/allocations",
    response_model=GoalAllocationResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_goal_allocation(
    goal_id: UUID,
    payload: GoalAllocationCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> GoalAllocationResponse:
    return service.add_goal_allocation(current_user.id, goal_id, payload)


@router.delete(
    "/goals/{goal_id}/allocations/{allocation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_goal_allocation(
    goal_id: UUID,
    allocation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TwinService, Depends(_get_service)],
) -> None:
    service.delete_goal_allocation(current_user.id, goal_id, allocation_id)
