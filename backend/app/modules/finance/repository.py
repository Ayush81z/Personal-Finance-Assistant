from datetime import date
from decimal import Decimal
from uuid import UUID

from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    IncomeSource,
    RecurringCommitment,
    Transaction,
    TransactionCategory,
)
from sqlalchemy import asc, case, desc, func, or_, select
from sqlalchemy.orm import Session


class FinanceRepository:
    """Ownership-scoped queries for accounts, categories, transactions, income, and commitments."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # --- Accounts ---
    def list_accounts(
        self, user_id: UUID, *, include_archived: bool, offset: int, limit: int
    ) -> tuple[list[FinancialAccount], int]:
        base = select(FinancialAccount).where(FinancialAccount.user_id == user_id)
        if not include_archived:
            base = base.where(FinancialAccount.archived_at.is_(None))
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(FinancialAccount.created_at.desc(), FinancialAccount.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_account(
        self, user_id: UUID, account_id: UUID, *, for_update: bool = False
    ) -> FinancialAccount | None:
        stmt = select(FinancialAccount).where(
            FinancialAccount.id == account_id,
            FinancialAccount.user_id == user_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self._session.scalar(stmt)

    def get_latest_balance_snapshot(
        self, user_id: UUID, account_id: UUID
    ) -> AccountBalanceSnapshot | None:
        stmt = (
            select(AccountBalanceSnapshot)
            .where(
                AccountBalanceSnapshot.user_id == user_id,
                AccountBalanceSnapshot.account_id == account_id,
            )
            .order_by(
                AccountBalanceSnapshot.balance_date.desc(),
                AccountBalanceSnapshot.created_at.desc(),
                AccountBalanceSnapshot.id.desc(),
            )
            .limit(1)
        )
        return self._session.scalar(stmt)

    def list_balance_snapshots(
        self, user_id: UUID, account_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[AccountBalanceSnapshot], int]:
        base = select(AccountBalanceSnapshot).where(
            AccountBalanceSnapshot.user_id == user_id,
            AccountBalanceSnapshot.account_id == account_id,
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(
                    AccountBalanceSnapshot.balance_date.desc(),
                    AccountBalanceSnapshot.id.desc(),
                )
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_latest_balance_snapshots_map(
        self, user_id: UUID, account_ids: list[UUID]
    ) -> dict[UUID, AccountBalanceSnapshot]:
        if not account_ids:
            return {}
        rows = self._session.scalars(
            select(AccountBalanceSnapshot)
            .where(
                AccountBalanceSnapshot.user_id == user_id,
                AccountBalanceSnapshot.account_id.in_(account_ids),
            )
            .order_by(
                AccountBalanceSnapshot.account_id.asc(),
                AccountBalanceSnapshot.balance_date.desc(),
                AccountBalanceSnapshot.created_at.desc(),
                AccountBalanceSnapshot.id.desc(),
            )
        ).all()
        latest: dict[UUID, AccountBalanceSnapshot] = {}
        for row in rows:
            latest.setdefault(row.account_id, row)
        return latest

    def get_net_flow_after_date(self, user_id: UUID, account_id: UUID, after_date: date) -> Decimal:
        signed_amount = case(
            (Transaction.direction == "credit", Transaction.amount),
            (Transaction.direction == "debit", -Transaction.amount),
            else_=Decimal("0"),
        )
        net = self._session.scalar(
            select(func.coalesce(func.sum(signed_amount), 0)).where(
                Transaction.user_id == user_id,
                Transaction.account_id == account_id,
                Transaction.archived_at.is_(None),
                Transaction.transaction_date > after_date,
                Transaction.direction.in_(("credit", "debit")),
            )
        )
        return Decimal(net or 0)

    def get_net_flows_after_dates_map(
        self, user_id: UUID, account_dates: dict[UUID, date]
    ) -> dict[UUID, Decimal]:
        if not account_dates:
            return {}
        min_date = min(account_dates.values())
        rows = self._session.execute(
            select(
                Transaction.account_id,
                Transaction.transaction_date,
                Transaction.direction,
                Transaction.amount,
            ).where(
                Transaction.user_id == user_id,
                Transaction.account_id.in_(list(account_dates.keys())),
                Transaction.archived_at.is_(None),
                Transaction.transaction_date > min_date,
                Transaction.direction.in_(("credit", "debit")),
            )
        ).all()
        totals: dict[UUID, Decimal] = {aid: Decimal("0") for aid in account_dates}
        for aid, t_date, direction, amount in rows:
            if t_date > account_dates[aid]:
                totals[aid] += Decimal(amount) if direction == "credit" else -Decimal(amount)
        return totals

    # --- Categories ---
    def list_categories(self, user_id: UUID) -> list[TransactionCategory]:
        stmt = (
            select(TransactionCategory)
            .where(
                TransactionCategory.archived_at.is_(None),
                or_(TransactionCategory.user_id.is_(None), TransactionCategory.user_id == user_id),
            )
            .order_by(TransactionCategory.name.asc(), TransactionCategory.id.asc())
        )
        return list(self._session.scalars(stmt))

    def get_category(self, category_id: UUID) -> TransactionCategory | None:
        return self._session.get(TransactionCategory, category_id)

    def category_has_transactions(self, user_id: UUID, category_id: UUID) -> bool:
        count = self._session.scalar(
            select(func.count()).where(
                Transaction.user_id == user_id,
                Transaction.category_id == category_id,
            )
        )
        return bool(count and count > 0)

    # --- Transactions ---
    def list_transactions(
        self,
        user_id: UUID,
        *,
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
        sort_by: str = "transaction_date",
        sort_dir: str = "desc",
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Transaction], int]:
        base = select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.archived_at.is_(None),
        )
        if account_id:
            base = base.where(Transaction.account_id == account_id)
        if category_id:
            base = base.where(Transaction.category_id == category_id)
        if transaction_type:
            base = base.where(Transaction.transaction_type == transaction_type)
        if direction:
            base = base.where(Transaction.direction == direction)
        if date_from:
            base = base.where(Transaction.transaction_date >= date_from)
        if date_to:
            base = base.where(Transaction.transaction_date <= date_to)
        if verification_status:
            base = base.where(Transaction.verification_status == verification_status)
        if provenance:
            base = base.where(Transaction.provenance == provenance)
        if min_amount is not None:
            base = base.where(Transaction.amount >= min_amount)
        if max_amount is not None:
            base = base.where(Transaction.amount <= max_amount)
        if search:
            base = base.where(Transaction.description.ilike(f"%{search.strip()}%"))

        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0

        sort_col = {
            "transaction_date": Transaction.transaction_date,
            "amount": Transaction.amount,
            "created_at": Transaction.created_at,
        }.get(sort_by, Transaction.transaction_date)
        order_fn = asc if sort_dir == "asc" else desc

        rows = list(
            self._session.scalars(
                base.order_by(order_fn(sort_col), desc(Transaction.id)).offset(offset).limit(limit)
            )
        )
        return rows, total

    def get_transaction(self, user_id: UUID, transaction_id: UUID) -> Transaction | None:
        stmt = select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.user_id == user_id,
            Transaction.archived_at.is_(None),
        )
        return self._session.scalar(stmt)

    def get_transaction_by_idempotency(
        self, user_id: UUID, idempotency_key: str
    ) -> Transaction | None:
        stmt = select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.idempotency_key == idempotency_key,
        )
        return self._session.scalar(stmt)

    def list_transfer_legs(self, user_id: UUID, transfer_group_id: UUID) -> list[Transaction]:
        stmt = select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.transfer_group_id == transfer_group_id,
            Transaction.archived_at.is_(None),
        )
        return list(self._session.scalars(stmt))

    # --- Income Sources ---
    def list_income_sources(
        self, user_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[IncomeSource], int]:
        base = select(IncomeSource).where(
            IncomeSource.user_id == user_id,
            IncomeSource.archived_at.is_(None),
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(IncomeSource.created_at.desc(), IncomeSource.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_income_source(self, user_id: UUID, source_id: UUID) -> IncomeSource | None:
        stmt = select(IncomeSource).where(
            IncomeSource.id == source_id,
            IncomeSource.user_id == user_id,
            IncomeSource.archived_at.is_(None),
        )
        return self._session.scalar(stmt)

    # --- Recurring Commitments ---
    def list_commitments(
        self, user_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[RecurringCommitment], int]:
        base = select(RecurringCommitment).where(
            RecurringCommitment.user_id == user_id,
            RecurringCommitment.archived_at.is_(None),
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(
                    RecurringCommitment.next_due_date.asc(), RecurringCommitment.id.desc()
                )
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_commitment(self, user_id: UUID, commitment_id: UUID) -> RecurringCommitment | None:
        stmt = select(RecurringCommitment).where(
            RecurringCommitment.id == commitment_id,
            RecurringCommitment.user_id == user_id,
            RecurringCommitment.archived_at.is_(None),
        )
        return self._session.scalar(stmt)
