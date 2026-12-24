from decimal import Decimal
from uuid import UUID

from app.modules.intelligence.models import TaxReserveAllocation
from app.modules.twin.models import (
    Asset,
    AssetValuation,
    FinancialGoal,
    GoalAllocation,
    Liability,
    LiabilityBalanceSnapshot,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session


class TwinRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    # --- Assets ---
    def list_assets(self, user_id: UUID, *, offset: int, limit: int) -> tuple[list[Asset], int]:
        base = select(Asset).where(Asset.user_id == user_id, Asset.archived_at.is_(None))
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(Asset.created_at.desc(), Asset.id.desc()).offset(offset).limit(limit)
            )
        )
        return rows, total

    def get_asset(self, user_id: UUID, asset_id: UUID) -> Asset | None:
        return self._session.scalar(
            select(Asset).where(
                Asset.id == asset_id, Asset.user_id == user_id, Asset.archived_at.is_(None)
            )
        )

    def get_latest_asset_valuation(self, user_id: UUID, asset_id: UUID) -> AssetValuation | None:
        return self._session.scalar(
            select(AssetValuation)
            .where(AssetValuation.user_id == user_id, AssetValuation.asset_id == asset_id)
            .order_by(
                AssetValuation.valuation_date.desc(),
                AssetValuation.created_at.desc(),
                AssetValuation.id.desc(),
            )
            .limit(1)
        )

    def list_asset_valuations(
        self, user_id: UUID, asset_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[AssetValuation], int]:
        base = select(AssetValuation).where(
            AssetValuation.user_id == user_id, AssetValuation.asset_id == asset_id
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(AssetValuation.valuation_date.desc(), AssetValuation.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    # --- Liabilities ---
    def list_liabilities(
        self, user_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[Liability], int]:
        base = select(Liability).where(
            Liability.user_id == user_id, Liability.archived_at.is_(None)
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(Liability.created_at.desc(), Liability.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_liability(self, user_id: UUID, liability_id: UUID) -> Liability | None:
        return self._session.scalar(
            select(Liability).where(
                Liability.id == liability_id,
                Liability.user_id == user_id,
                Liability.archived_at.is_(None),
            )
        )

    def get_latest_liability_balance(
        self, user_id: UUID, liability_id: UUID
    ) -> LiabilityBalanceSnapshot | None:
        return self._session.scalar(
            select(LiabilityBalanceSnapshot)
            .where(
                LiabilityBalanceSnapshot.user_id == user_id,
                LiabilityBalanceSnapshot.liability_id == liability_id,
            )
            .order_by(
                LiabilityBalanceSnapshot.balance_date.desc(),
                LiabilityBalanceSnapshot.created_at.desc(),
                LiabilityBalanceSnapshot.id.desc(),
            )
            .limit(1)
        )

    def list_liability_balances(
        self, user_id: UUID, liability_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[LiabilityBalanceSnapshot], int]:
        base = select(LiabilityBalanceSnapshot).where(
            LiabilityBalanceSnapshot.user_id == user_id,
            LiabilityBalanceSnapshot.liability_id == liability_id,
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(
                    LiabilityBalanceSnapshot.balance_date.desc(),
                    LiabilityBalanceSnapshot.id.desc(),
                )
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    # --- Goals ---
    def list_goals(
        self, user_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[FinancialGoal], int]:
        base = select(FinancialGoal).where(
            FinancialGoal.user_id == user_id, FinancialGoal.archived_at.is_(None)
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(FinancialGoal.target_date.asc(), FinancialGoal.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_goal(self, user_id: UUID, goal_id: UUID) -> FinancialGoal | None:
        return self._session.scalar(
            select(FinancialGoal).where(
                FinancialGoal.id == goal_id,
                FinancialGoal.user_id == user_id,
                FinancialGoal.archived_at.is_(None),
            )
        )

    def get_goal_funded_amount(self, user_id: UUID, goal_id: UUID) -> Decimal:
        val = self._session.scalar(
            select(func.coalesce(func.sum(GoalAllocation.allocated_amount), 0)).where(
                GoalAllocation.user_id == user_id,
                GoalAllocation.goal_id == goal_id,
            )
        )
        return Decimal(val or 0)

    def list_goal_allocations(
        self, user_id: UUID, goal_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[GoalAllocation], int]:
        base = select(GoalAllocation).where(
            GoalAllocation.user_id == user_id, GoalAllocation.goal_id == goal_id
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(GoalAllocation.allocation_date.desc(), GoalAllocation.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_goal_allocation(
        self, user_id: UUID, goal_id: UUID, allocation_id: UUID
    ) -> GoalAllocation | None:
        return self._session.scalar(
            select(GoalAllocation).where(
                GoalAllocation.id == allocation_id,
                GoalAllocation.goal_id == goal_id,
                GoalAllocation.user_id == user_id,
            )
        )

    def get_allocation_by_transaction(
        self, user_id: UUID, transaction_id: UUID
    ) -> GoalAllocation | None:
        return self._session.scalar(
            select(GoalAllocation).where(
                GoalAllocation.user_id == user_id,
                GoalAllocation.transaction_id == transaction_id,
            )
        )

    def get_total_reserved_on_account(self, user_id: UUID, account_id: UUID) -> Decimal:
        goal_sum = self._session.scalar(
            select(func.coalesce(func.sum(GoalAllocation.allocated_amount), 0)).where(
                GoalAllocation.user_id == user_id,
                GoalAllocation.account_id == account_id,
            )
        ) or Decimal("0")
        tax_sum = self._session.scalar(
            select(func.coalesce(func.sum(TaxReserveAllocation.allocated_amount), 0)).where(
                TaxReserveAllocation.user_id == user_id,
                TaxReserveAllocation.account_id == account_id,
            )
        ) or Decimal("0")
        return Decimal(goal_sum) + Decimal(tax_sum)
