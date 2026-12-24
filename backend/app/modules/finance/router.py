from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from app.core.pagination import PaginatedResponse, PaginationParams
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.finance.repository import FinanceRepository
from app.modules.finance.schemas import (
    AccountCreate,
    AccountResponse,
    AccountUpdate,
    BalanceSnapshotCreate,
    BalanceSnapshotResponse,
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    CommitmentCreate,
    CommitmentResponse,
    CommitmentUpdate,
    IncomeSourceCreate,
    IncomeSourceResponse,
    IncomeSourceUpdate,
    TransactionCreate,
    TransactionResponse,
    TransactionSummaryResponse,
    TransactionUpdate,
    TransferCreate,
    TransferResponse,
)
from app.modules.finance.service import FinanceService
from app.modules.users.models import User
from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

router = APIRouter(tags=["finance"])


def _get_service(db: Annotated[Session, Depends(get_db)]) -> FinanceService:
    return FinanceService(db, FinanceRepository(db))


# --- Accounts ---


@router.get("/accounts", response_model=PaginatedResponse[AccountResponse])
def list_accounts(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
    include_archived: bool = False,
) -> PaginatedResponse[AccountResponse]:
    return service.list_accounts(current_user.id, params, include_archived=include_archived)


@router.post("/accounts", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
def create_account(
    payload: AccountCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> AccountResponse:
    return service.create_account(current_user.id, payload)


@router.get("/accounts/{account_id}", response_model=AccountResponse)
def get_account(
    account_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> AccountResponse:
    return service.get_account(current_user.id, account_id)


@router.patch("/accounts/{account_id}", response_model=AccountResponse)
def update_account(
    account_id: UUID,
    payload: AccountUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> AccountResponse:
    return service.update_account(current_user.id, account_id, payload)


@router.delete("/accounts/{account_id}", response_model=AccountResponse)
def archive_account(
    account_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> AccountResponse:
    return service.archive_account(current_user.id, account_id)


@router.get(
    "/accounts/{account_id}/balances", response_model=PaginatedResponse[BalanceSnapshotResponse]
)
def list_account_balances(
    account_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[BalanceSnapshotResponse]:
    return service.list_account_balances(current_user.id, account_id, params)


@router.post(
    "/accounts/{account_id}/balances",
    response_model=BalanceSnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_account_balance(
    account_id: UUID,
    payload: BalanceSnapshotCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> BalanceSnapshotResponse:
    return service.add_account_balance(current_user.id, account_id, payload)


# --- Categories ---


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> list[CategoryResponse]:
    return service.list_categories(current_user.id)


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> CategoryResponse:
    return service.create_category(current_user.id, payload)


@router.patch("/categories/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: UUID,
    payload: CategoryUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> CategoryResponse:
    return service.update_category(current_user.id, category_id, payload)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> None:
    service.delete_category(current_user.id, category_id)


# --- Transactions & Transfers ---


@router.get("/transactions", response_model=PaginatedResponse[TransactionResponse])
def list_transactions(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
    account_id: UUID | None = None,
    category_id: UUID | None = None,
    transaction_type: str | None = None,
    direction: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    verification_status: str | None = None,
    provenance: str | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    search: str | None = None,
    sort_by: Annotated[
        str, Query(pattern="^(transaction_date|amount|created_at)$")
    ] = "transaction_date",
    sort_dir: Annotated[str, Query(pattern="^(asc|desc)$")] = "desc",
) -> PaginatedResponse[TransactionResponse]:
    return service.list_transactions(
        current_user.id,
        params,
        account_id=account_id,
        category_id=category_id,
        transaction_type=transaction_type,
        direction=direction,
        date_from=date_from,
        date_to=date_to,
        verification_status=verification_status,
        provenance=provenance,
        min_amount=min_amount,
        max_amount=max_amount,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.get("/transactions/summary", response_model=TransactionSummaryResponse)
def get_transactions_summary(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    date_from: date | None = None,
    date_to: date | None = None,
    account_id: UUID | None = None,
) -> TransactionSummaryResponse:
    return service.get_transactions_summary(
        current_user.id, date_from=date_from, date_to=date_to, account_id=account_id
    )


@router.post(
    "/transactions", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED
)
def create_transaction(
    payload: TransactionCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TransactionResponse:
    return service.create_transaction(
        current_user.id, payload, header_idempotency_key=idempotency_key
    )


@router.post(
    "/transactions/transfers", response_model=TransferResponse, status_code=status.HTTP_201_CREATED
)
def create_transfer(
    payload: TransferCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TransferResponse:
    return service.create_transfer(current_user.id, payload, header_idempotency_key=idempotency_key)


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
def get_transaction(
    transaction_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> TransactionResponse:
    return service.get_transaction(current_user.id, transaction_id)


@router.patch("/transactions/{transaction_id}", response_model=TransactionResponse)
def update_transaction(
    transaction_id: UUID,
    payload: TransactionUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> TransactionResponse:
    return service.update_transaction(current_user.id, transaction_id, payload)


@router.delete("/transactions/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_transaction(
    transaction_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> None:
    service.archive_transaction(current_user.id, transaction_id)


# --- Income Sources ---


@router.get("/income-sources", response_model=PaginatedResponse[IncomeSourceResponse])
def list_income_sources(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[IncomeSourceResponse]:
    return service.list_income_sources(current_user.id, params)


@router.post(
    "/income-sources", response_model=IncomeSourceResponse, status_code=status.HTTP_201_CREATED
)
def create_income_source(
    payload: IncomeSourceCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> IncomeSourceResponse:
    return service.create_income_source(current_user.id, payload)


@router.get("/income-sources/{income_source_id}", response_model=IncomeSourceResponse)
def get_income_source(
    income_source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> IncomeSourceResponse:
    return service.get_income_source(current_user.id, income_source_id)


@router.patch("/income-sources/{income_source_id}", response_model=IncomeSourceResponse)
def update_income_source(
    income_source_id: UUID,
    payload: IncomeSourceUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> IncomeSourceResponse:
    return service.update_income_source(current_user.id, income_source_id, payload)


@router.delete("/income-sources/{income_source_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_income_source(
    income_source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> None:
    service.archive_income_source(current_user.id, income_source_id)


# --- Recurring Commitments ---


@router.get("/commitments", response_model=PaginatedResponse[CommitmentResponse])
def list_commitments(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[CommitmentResponse]:
    return service.list_commitments(current_user.id, params)


@router.post("/commitments", response_model=CommitmentResponse, status_code=status.HTTP_201_CREATED)
def create_commitment(
    payload: CommitmentCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> CommitmentResponse:
    return service.create_commitment(current_user.id, payload)


@router.get("/commitments/{commitment_id}", response_model=CommitmentResponse)
def get_commitment(
    commitment_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> CommitmentResponse:
    return service.get_commitment(current_user.id, commitment_id)


@router.patch("/commitments/{commitment_id}", response_model=CommitmentResponse)
def update_commitment(
    commitment_id: UUID,
    payload: CommitmentUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> CommitmentResponse:
    return service.update_commitment(current_user.id, commitment_id, payload)


@router.delete("/commitments/{commitment_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_commitment(
    commitment_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FinanceService, Depends(_get_service)],
) -> None:
    service.archive_commitment(current_user.id, commitment_id)
