from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from app.core.exceptions import AppException, InvalidRequestError, ResourceNotFoundError
from app.core.pagination import PaginatedResponse, PaginationParams, round_money
from app.modules.finance.repository import FinanceRepository
from app.modules.twin.models import (
    Asset,
    AssetValuation,
    FinancialGoal,
    GoalAllocation,
    Liability,
    LiabilityBalanceSnapshot,
)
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
from fastapi import status
from sqlalchemy.orm import Session


class TwinService:
    def __init__(
        self,
        session: Session,
        repo: TwinRepository,
        finance_repo: FinanceRepository,
    ) -> None:
        self._session = session
        self._repo = repo
        self._finance_repo = finance_repo

    def _to_asset_responses_batch(
        self, user_id: UUID, assets: list[Asset]
    ) -> list[AssetResponse]:
        if not assets:
            return []
        latest_map = self._repo.get_latest_asset_valuations_map(user_id, [a.id for a in assets])
        results: list[AssetResponse] = []
        for asset in assets:
            latest = latest_map.get(asset.id)
            gross = latest.estimated_value if latest else None
            effective = (
                round_money(gross * (asset.ownership_percentage / Decimal("100")))
                if gross is not None
                else None
            )
            results.append(
                AssetResponse(
                    id=asset.id,
                    user_id=asset.user_id,
                    linked_account_id=asset.linked_account_id,
                    asset_name=asset.asset_name,
                    asset_type=asset.asset_type,
                    acquisition_value=asset.acquisition_value,
                    acquisition_date=asset.acquisition_date,
                    ownership_percentage=asset.ownership_percentage,
                    valuation_method=asset.valuation_method,
                    status=asset.status,
                    current_gross_valuation=gross,
                    current_effective_value=effective,
                    latest_valuation_date=latest.valuation_date if latest else None,
                    latest_valuation_provenance=latest.provenance if latest else None,
                    archived_at=asset.archived_at,
                    created_at=asset.created_at,
                    updated_at=asset.updated_at,
                )
            )
        return results

    def _to_asset_response(self, user_id: UUID, asset: Asset) -> AssetResponse:
        latest = self._repo.get_latest_asset_valuation(user_id, asset.id)
        gross = latest.estimated_value if latest else None
        effective = (
            round_money(gross * (asset.ownership_percentage / Decimal("100")))
            if gross is not None
            else None
        )
        return AssetResponse(
            id=asset.id,
            user_id=asset.user_id,
            linked_account_id=asset.linked_account_id,
            asset_name=asset.asset_name,
            asset_type=asset.asset_type,
            acquisition_value=asset.acquisition_value,
            acquisition_date=asset.acquisition_date,
            ownership_percentage=asset.ownership_percentage,
            valuation_method=asset.valuation_method,
            status=asset.status,
            current_gross_valuation=gross,
            current_effective_value=effective,
            latest_valuation_date=latest.valuation_date if latest else None,
            latest_valuation_provenance=latest.provenance if latest else None,
            archived_at=asset.archived_at,
            created_at=asset.created_at,
            updated_at=asset.updated_at,
        )

    def _to_liability_responses_batch(
        self, user_id: UUID, liabs: list[Liability]
    ) -> list[LiabilityResponse]:
        if not liabs:
            return []
        latest_map = self._repo.get_latest_liability_balances_map(
            user_id, [liab.id for liab in liabs]
        )
        results: list[LiabilityResponse] = []
        for liab in liabs:
            latest = latest_map.get(liab.id)
            results.append(
                LiabilityResponse(
                    id=liab.id,
                    user_id=liab.user_id,
                    linked_account_id=liab.linked_account_id,
                    liability_name=liab.liability_name,
                    liability_type=liab.liability_type,
                    lender=liab.lender,
                    original_principal=liab.original_principal,
                    interest_rate=liab.interest_rate,
                    emi_amount=liab.emi_amount,
                    start_date=liab.start_date,
                    maturity_date=liab.maturity_date,
                    next_payment_date=liab.next_payment_date,
                    status=liab.status,
                    current_outstanding_principal=latest.outstanding_principal if latest else None,
                    latest_balance_date=latest.balance_date if latest else None,
                    latest_balance_provenance=latest.provenance if latest else None,
                    archived_at=liab.archived_at,
                    created_at=liab.created_at,
                    updated_at=liab.updated_at,
                )
            )
        return results

    def _to_liability_response(self, user_id: UUID, liab: Liability) -> LiabilityResponse:
        latest = self._repo.get_latest_liability_balance(user_id, liab.id)
        return LiabilityResponse(
            id=liab.id,
            user_id=liab.user_id,
            linked_account_id=liab.linked_account_id,
            liability_name=liab.liability_name,
            liability_type=liab.liability_type,
            lender=liab.lender,
            original_principal=liab.original_principal,
            interest_rate=liab.interest_rate,
            emi_amount=liab.emi_amount,
            start_date=liab.start_date,
            maturity_date=liab.maturity_date,
            next_payment_date=liab.next_payment_date,
            status=liab.status,
            current_outstanding_principal=latest.outstanding_principal if latest else None,
            latest_balance_date=latest.balance_date if latest else None,
            latest_balance_provenance=latest.provenance if latest else None,
            archived_at=liab.archived_at,
            created_at=liab.created_at,
            updated_at=liab.updated_at,
        )

    def _to_goal_responses_batch(
        self, user_id: UUID, goals: list[FinancialGoal]
    ) -> list[GoalResponse]:
        if not goals:
            return []
        funded_map = self._repo.get_goal_funded_amounts_map(user_id, [g.id for g in goals])
        results: list[GoalResponse] = []
        for goal in goals:
            funded = round_money(funded_map.get(goal.id, Decimal("0.00")))
            remaining = round_money(max(Decimal("0.00"), goal.target_amount - funded))
            pct = round_money(min(Decimal("100.00"), (funded / goal.target_amount) * Decimal("100")))
            results.append(
                GoalResponse(
                    id=goal.id,
                    user_id=goal.user_id,
                    goal_name=goal.goal_name,
                    target_amount=goal.target_amount,
                    target_date=goal.target_date,
                    priority=goal.priority,
                    status=goal.status,
                    funded_amount=funded,
                    remaining_amount=remaining,
                    completion_percentage=pct,
                    archived_at=goal.archived_at,
                    created_at=goal.created_at,
                    updated_at=goal.updated_at,
                )
            )
        return results

    def _to_goal_response(self, user_id: UUID, goal: FinancialGoal) -> GoalResponse:
        funded = round_money(self._repo.get_goal_funded_amount(user_id, goal.id))
        remaining = round_money(max(Decimal("0.00"), goal.target_amount - funded))
        pct = round_money(min(Decimal("100.00"), (funded / goal.target_amount) * Decimal("100")))
        return GoalResponse(
            id=goal.id,
            user_id=goal.user_id,
            goal_name=goal.goal_name,
            target_amount=goal.target_amount,
            target_date=goal.target_date,
            priority=goal.priority,
            status=goal.status,
            funded_amount=funded,
            remaining_amount=remaining,
            completion_percentage=pct,
            archived_at=goal.archived_at,
            created_at=goal.created_at,
            updated_at=goal.updated_at,
        )

    # --- Assets ---
    def list_assets(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[AssetResponse]:
        rows, total = self._repo.list_assets(user_id, offset=params.offset, limit=params.page_size)
        return PaginatedResponse.create(
            items=[self._to_asset_response(user_id, a) for a in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_asset(self, user_id: UUID, payload: AssetCreate) -> AssetResponse:
        if payload.linked_account_id:
            acc = self._finance_repo.get_account(user_id, payload.linked_account_id)
            if acc is None or acc.archived_at is not None:
                raise ResourceNotFoundError("Linked financial account not found.")

        asset = Asset(
            user_id=user_id,
            linked_account_id=payload.linked_account_id,
            asset_name=payload.asset_name.strip(),
            asset_type=payload.asset_type.strip(),
            acquisition_value=round_money(payload.acquisition_value),
            acquisition_date=payload.acquisition_date,
            ownership_percentage=round_money(payload.ownership_percentage),
            valuation_method=payload.valuation_method.strip(),
            status="active",
        )
        self._session.add(asset)
        self._session.flush()

        if payload.initial_estimated_value is not None:
            val = AssetValuation(
                user_id=user_id,
                asset_id=asset.id,
                estimated_value=round_money(payload.initial_estimated_value),
                valuation_date=payload.initial_valuation_date or date.today(),
                provenance="user_declared",
            )
            self._session.add(val)
            self._session.flush()

        return self._to_asset_response(user_id, asset)

    def get_asset(self, user_id: UUID, asset_id: UUID) -> AssetResponse:
        asset = self._repo.get_asset(user_id, asset_id)
        if asset is None:
            raise ResourceNotFoundError("Asset not found.")
        return self._to_asset_response(user_id, asset)

    def update_asset(self, user_id: UUID, asset_id: UUID, payload: AssetUpdate) -> AssetResponse:
        asset = self._repo.get_asset(user_id, asset_id)
        if asset is None:
            raise ResourceNotFoundError("Asset not found.")
        data = payload.model_dump(exclude_unset=True)
        if data.get("linked_account_id"):
            acc = self._finance_repo.get_account(user_id, data["linked_account_id"])
            if acc is None or acc.archived_at is not None:
                raise ResourceNotFoundError("Linked financial account not found.")
        for field, value in data.items():
            if field in {"acquisition_value", "ownership_percentage"} and value is not None:
                value = round_money(value)
            elif isinstance(value, str):
                value = value.strip()
            setattr(asset, field, value)
        self._session.flush()
        return self._to_asset_response(user_id, asset)

    def archive_asset(self, user_id: UUID, asset_id: UUID) -> None:
        asset = self._repo.get_asset(user_id, asset_id)
        if asset is None:
            raise ResourceNotFoundError("Asset not found.")
        asset.archived_at = datetime.now(UTC)
        asset.status = "archived"
        self._session.flush()

    def list_asset_valuations(
        self, user_id: UUID, asset_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[AssetValuationResponse]:
        if self._repo.get_asset(user_id, asset_id) is None:
            raise ResourceNotFoundError("Asset not found.")
        rows, total = self._repo.list_asset_valuations(
            user_id, asset_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[AssetValuationResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def add_asset_valuation(
        self, user_id: UUID, asset_id: UUID, payload: AssetValuationCreate
    ) -> AssetValuationResponse:
        if self._repo.get_asset(user_id, asset_id) is None:
            raise ResourceNotFoundError("Asset not found.")
        val = AssetValuation(
            user_id=user_id,
            asset_id=asset_id,
            estimated_value=round_money(payload.estimated_value),
            valuation_date=payload.valuation_date,
            document_id=payload.document_id,
            provenance="user_declared",
        )
        self._session.add(val)
        self._session.flush()
        return AssetValuationResponse.model_validate(val)

    # --- Liabilities ---
    def list_liabilities(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[LiabilityResponse]:
        rows, total = self._repo.list_liabilities(
            user_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[self._to_liability_response(user_id, l_row) for l_row in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_liability(self, user_id: UUID, payload: LiabilityCreate) -> LiabilityResponse:
        if payload.linked_account_id:
            acc = self._finance_repo.get_account(user_id, payload.linked_account_id)
            if acc is None or acc.archived_at is not None:
                raise ResourceNotFoundError("Linked financial account not found.")
        liab = Liability(
            user_id=user_id,
            linked_account_id=payload.linked_account_id,
            liability_name=payload.liability_name.strip(),
            liability_type=payload.liability_type.strip(),
            lender=payload.lender.strip(),
            original_principal=round_money(payload.original_principal),
            interest_rate=payload.interest_rate,
            emi_amount=round_money(payload.emi_amount) if payload.emi_amount is not None else None,
            start_date=payload.start_date,
            maturity_date=payload.maturity_date,
            next_payment_date=payload.next_payment_date,
            status="active",
        )
        self._session.add(liab)
        self._session.flush()

        if payload.initial_outstanding_principal is not None:
            snap = LiabilityBalanceSnapshot(
                user_id=user_id,
                liability_id=liab.id,
                outstanding_principal=round_money(payload.initial_outstanding_principal),
                balance_date=payload.initial_balance_date or date.today(),
                provenance="user_declared",
            )
            self._session.add(snap)
            self._session.flush()

        return self._to_liability_response(user_id, liab)

    def get_liability(self, user_id: UUID, liability_id: UUID) -> LiabilityResponse:
        liab = self._repo.get_liability(user_id, liability_id)
        if liab is None:
            raise ResourceNotFoundError("Liability not found.")
        return self._to_liability_response(user_id, liab)

    def update_liability(
        self, user_id: UUID, liability_id: UUID, payload: LiabilityUpdate
    ) -> LiabilityResponse:
        liab = self._repo.get_liability(user_id, liability_id)
        if liab is None:
            raise ResourceNotFoundError("Liability not found.")
        data = payload.model_dump(exclude_unset=True)
        if data.get("linked_account_id"):
            acc = self._finance_repo.get_account(user_id, data["linked_account_id"])
            if acc is None or acc.archived_at is not None:
                raise ResourceNotFoundError("Linked financial account not found.")
        start_d = data.get("start_date", liab.start_date)
        mat_d = data.get("maturity_date", liab.maturity_date)
        if start_d and mat_d and mat_d < start_d:
            raise InvalidRequestError("maturity_date cannot precede start_date.")

        for field, value in data.items():
            if field in {"original_principal", "emi_amount"} and value is not None:
                value = round_money(value)
            elif isinstance(value, str):
                value = value.strip()
            setattr(liab, field, value)
        self._session.flush()
        return self._to_liability_response(user_id, liab)

    def archive_liability(self, user_id: UUID, liability_id: UUID) -> None:
        liab = self._repo.get_liability(user_id, liability_id)
        if liab is None:
            raise ResourceNotFoundError("Liability not found.")
        liab.archived_at = datetime.now(UTC)
        liab.status = "archived"
        self._session.flush()

    def list_liability_balances(
        self, user_id: UUID, liability_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[LiabilityBalanceResponse]:
        if self._repo.get_liability(user_id, liability_id) is None:
            raise ResourceNotFoundError("Liability not found.")
        rows, total = self._repo.list_liability_balances(
            user_id, liability_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[LiabilityBalanceResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def add_liability_balance(
        self, user_id: UUID, liability_id: UUID, payload: LiabilityBalanceCreate
    ) -> LiabilityBalanceResponse:
        if self._repo.get_liability(user_id, liability_id) is None:
            raise ResourceNotFoundError("Liability not found.")
        snap = LiabilityBalanceSnapshot(
            user_id=user_id,
            liability_id=liability_id,
            outstanding_principal=round_money(payload.outstanding_principal),
            balance_date=payload.balance_date,
            document_id=payload.document_id,
            provenance="user_declared",
        )
        self._session.add(snap)
        self._session.flush()
        return LiabilityBalanceResponse.model_validate(snap)

    # --- Financial Goals ---
    def list_goals(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[GoalResponse]:
        rows, total = self._repo.list_goals(user_id, offset=params.offset, limit=params.page_size)
        return PaginatedResponse.create(
            items=[self._to_goal_response(user_id, g) for g in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_goal(self, user_id: UUID, payload: GoalCreate) -> GoalResponse:
        goal = FinancialGoal(
            user_id=user_id,
            goal_name=payload.goal_name.strip(),
            target_amount=round_money(payload.target_amount),
            target_date=payload.target_date,
            priority=payload.priority,
            status="active",
        )
        self._session.add(goal)
        self._session.flush()
        return self._to_goal_response(user_id, goal)

    def get_goal(self, user_id: UUID, goal_id: UUID) -> GoalResponse:
        goal = self._repo.get_goal(user_id, goal_id)
        if goal is None:
            raise ResourceNotFoundError("Financial goal not found.")
        return self._to_goal_response(user_id, goal)

    def update_goal(self, user_id: UUID, goal_id: UUID, payload: GoalUpdate) -> GoalResponse:
        goal = self._repo.get_goal(user_id, goal_id)
        if goal is None:
            raise ResourceNotFoundError("Financial goal not found.")
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field == "target_amount" and value is not None:
                value = round_money(value)
            elif field == "goal_name" and isinstance(value, str):
                value = value.strip()
            setattr(goal, field, value)
        self._session.flush()
        return self._to_goal_response(user_id, goal)

    def archive_goal(self, user_id: UUID, goal_id: UUID) -> None:
        goal = self._repo.get_goal(user_id, goal_id)
        if goal is None:
            raise ResourceNotFoundError("Financial goal not found.")
        goal.archived_at = datetime.now(UTC)
        goal.status = "archived"
        self._session.flush()

    def list_goal_allocations(
        self, user_id: UUID, goal_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[GoalAllocationResponse]:
        if self._repo.get_goal(user_id, goal_id) is None:
            raise ResourceNotFoundError("Financial goal not found.")
        rows, total = self._repo.list_goal_allocations(
            user_id, goal_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[GoalAllocationResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def add_goal_allocation(
        self, user_id: UUID, goal_id: UUID, payload: GoalAllocationCreate
    ) -> GoalAllocationResponse:
        if self._repo.get_goal(user_id, goal_id) is None:
            raise ResourceNotFoundError("Financial goal not found.")

        # Lock account row to protect against concurrent over-allocation
        acc = self._finance_repo.get_account(user_id, payload.account_id, for_update=True)
        if acc is None or acc.archived_at is not None:
            raise ResourceNotFoundError("Financial account not found.")

        if payload.transaction_id is not None:
            txn = self._finance_repo.get_transaction(user_id, payload.transaction_id)
            if txn is None:
                raise ResourceNotFoundError("Referenced transaction not found.")
            if (
                self._repo.get_allocation_by_transaction(user_id, payload.transaction_id)
                is not None
            ):
                raise AppException(
                    "This transaction is already allocated to a financial goal.",
                    code="duplicate_goal_allocation",
                    status_code=status.HTTP_409_CONFLICT,
                )

        latest_snap = self._finance_repo.get_latest_balance_snapshot(user_id, acc.id)
        if latest_snap is None:
            raise InvalidRequestError(
                "Account has no recorded balance snapshot; cannot verify available funds for allocation."
            )

        delta = self._finance_repo.get_net_flow_after_date(
            user_id, acc.id, latest_snap.balance_date
        )
        available_balance = round_money(latest_snap.balance + delta)
        already_reserved = self._repo.get_total_reserved_on_account(user_id, acc.id)
        alloc_amt = round_money(payload.allocated_amount)

        if available_balance - already_reserved < alloc_amt:
            raise AppException(
                "Insufficient unreserved account balance for this goal allocation.",
                code="insufficient_unreserved_funds",
                status_code=status.HTTP_409_CONFLICT,
            )

        alloc = GoalAllocation(
            user_id=user_id,
            goal_id=goal_id,
            account_id=acc.id,
            allocated_amount=alloc_amt,
            allocation_date=payload.allocation_date,
            transaction_id=payload.transaction_id,
        )
        self._session.add(alloc)
        self._session.flush()
        return GoalAllocationResponse.model_validate(alloc)

    def delete_goal_allocation(self, user_id: UUID, goal_id: UUID, allocation_id: UUID) -> None:
        alloc = self._repo.get_goal_allocation(user_id, goal_id, allocation_id)
        if alloc is None:
            raise ResourceNotFoundError("Goal allocation not found.")
        self._session.delete(alloc)
        self._session.flush()
