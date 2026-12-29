from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from app.core.exceptions import AppException, InvalidRequestError, ResourceNotFoundError
from app.core.pagination import PaginatedResponse, PaginationParams, round_money
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    IncomeSource,
    RecurringCommitment,
    Transaction,
    TransactionCategory,
)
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
from fastapi import status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

CONSUMPTION_TYPES = ("essential_expense", "discretionary_expense", "recurring_commitment")


class FinanceService:
    def __init__(self, session: Session, repo: FinanceRepository) -> None:
        self._session = session
        self._repo = repo

    def _to_account_response(
        self,
        user_id: UUID,
        acc: FinancialAccount,
        *,
        latest_snapshot: AccountBalanceSnapshot | None | object = ...,
        net_flow: Decimal | None = None,
    ) -> AccountResponse:
        latest = (
            self._repo.get_latest_balance_snapshot(user_id, acc.id)
            if latest_snapshot is ...
            else latest_snapshot
        )
        calculated: Decimal | None = None
        if latest is not None:
            delta = (
                self._repo.get_net_flow_after_date(user_id, acc.id, latest.balance_date)
                if net_flow is None
                else net_flow
            )
            calculated = round_money(latest.balance + delta)
        return AccountResponse(
            id=acc.id,
            user_id=acc.user_id,
            account_name=acc.account_name,
            institution_name=acc.institution_name,
            account_type=acc.account_type,
            masked_account_number=acc.masked_account_number,
            currency=acc.currency,
            status=acc.status,
            recorded_balance=latest.balance if latest else None,
            recorded_balance_date=latest.balance_date if latest else None,
            recorded_balance_provenance=latest.provenance if latest else None,
            calculated_balance=calculated,
            archived_at=acc.archived_at,
            created_at=acc.created_at,
            updated_at=acc.updated_at,
        )

    def _to_account_responses_batch(
        self, user_id: UUID, accounts: list[FinancialAccount]
    ) -> list[AccountResponse]:
        if not accounts:
            return []
        account_ids = [a.id for a in accounts]
        latest_map = self._repo.get_latest_balance_snapshots_map(user_id, account_ids)
        dates_map = {aid: snap.balance_date for aid, snap in latest_map.items()}
        flows_map = self._repo.get_net_flows_after_dates_map(user_id, dates_map)
        return [
            self._to_account_response(
                user_id,
                acc,
                latest_snapshot=latest_map.get(acc.id),
                net_flow=flows_map.get(acc.id, Decimal("0")),
            )
            for acc in accounts
        ]

    # --- Accounts ---
    def list_accounts(
        self, user_id: UUID, params: PaginationParams, *, include_archived: bool = False
    ) -> PaginatedResponse[AccountResponse]:
        rows, total = self._repo.list_accounts(
            user_id, include_archived=include_archived, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=self._to_account_responses_batch(user_id, rows),
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_account(self, user_id: UUID, payload: AccountCreate) -> AccountResponse:
        acc = FinancialAccount(
            user_id=user_id,
            account_name=payload.account_name.strip(),
            institution_name=payload.institution_name.strip(),
            account_type=payload.account_type,
            masked_account_number=payload.masked_account_number.strip(),
            currency=payload.currency,
            status="active",
        )
        self._session.add(acc)
        self._session.flush()

        if payload.opening_balance is not None:
            snap = AccountBalanceSnapshot(
                user_id=user_id,
                account_id=acc.id,
                balance=round_money(payload.opening_balance),
                balance_date=payload.opening_balance_date or date.today(),
                provenance="user_declared",
            )
            self._session.add(snap)
            self._session.flush()

        return self._to_account_response(user_id, acc)

    def get_account(self, user_id: UUID, account_id: UUID) -> AccountResponse:
        acc = self._repo.get_account(user_id, account_id)
        if acc is None:
            raise ResourceNotFoundError("Financial account not found.")
        return self._to_account_response(user_id, acc)

    def update_account(
        self, user_id: UUID, account_id: UUID, payload: AccountUpdate
    ) -> AccountResponse:
        acc = self._repo.get_account(user_id, account_id)
        if acc is None:
            raise ResourceNotFoundError("Financial account not found.")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(acc, field, value.strip() if isinstance(value, str) else value)
        self._session.flush()
        return self._to_account_response(user_id, acc)

    def archive_account(self, user_id: UUID, account_id: UUID) -> AccountResponse:
        acc = self._repo.get_account(user_id, account_id)
        if acc is None:
            raise ResourceNotFoundError("Financial account not found.")
        if acc.archived_at is None:
            acc.archived_at = datetime.now(UTC)
            acc.status = "archived"
        self._session.flush()
        return self._to_account_response(user_id, acc)

    def list_account_balances(
        self, user_id: UUID, account_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[BalanceSnapshotResponse]:
        if self._repo.get_account(user_id, account_id) is None:
            raise ResourceNotFoundError("Financial account not found.")
        rows, total = self._repo.list_balance_snapshots(
            user_id, account_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[BalanceSnapshotResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def add_account_balance(
        self, user_id: UUID, account_id: UUID, payload: BalanceSnapshotCreate
    ) -> BalanceSnapshotResponse:
        if self._repo.get_account(user_id, account_id) is None:
            raise ResourceNotFoundError("Financial account not found.")
        snap = AccountBalanceSnapshot(
            user_id=user_id,
            account_id=account_id,
            balance=round_money(payload.balance),
            balance_date=payload.balance_date,
            document_id=payload.document_id,
            provenance="user_declared",
        )
        self._session.add(snap)
        self._session.flush()
        return BalanceSnapshotResponse.model_validate(snap)

    # --- Categories ---
    def _validate_category_ownership(
        self, user_id: UUID, category_id: UUID | None
    ) -> TransactionCategory | None:
        if category_id is None:
            return None
        cat = self._repo.get_category(category_id)
        if cat is None or cat.archived_at is not None:
            raise ResourceNotFoundError("Transaction category not found.")
        if cat.user_id is not None and cat.user_id != user_id:
            raise ResourceNotFoundError("Transaction category not found.")
        return cat

    def list_categories(self, user_id: UUID) -> list[CategoryResponse]:
        rows = self._repo.list_categories(user_id)
        return [
            CategoryResponse(
                id=c.id,
                user_id=c.user_id,
                name=c.name,
                category_type=c.category_type,
                parent_category_id=c.parent_category_id,
                is_system=c.user_id is None,
                archived_at=c.archived_at,
            )
            for c in rows
        ]

    def create_category(self, user_id: UUID, payload: CategoryCreate) -> CategoryResponse:
        self._validate_category_ownership(user_id, payload.parent_category_id)
        cat = TransactionCategory(
            user_id=user_id,
            name=payload.name.strip(),
            category_type=payload.category_type,
            parent_category_id=payload.parent_category_id,
        )
        self._session.add(cat)
        self._session.flush()
        return CategoryResponse(
            id=cat.id,
            user_id=cat.user_id,
            name=cat.name,
            category_type=cat.category_type,
            parent_category_id=cat.parent_category_id,
            is_system=False,
            archived_at=cat.archived_at,
        )

    def update_category(
        self, user_id: UUID, category_id: UUID, payload: CategoryUpdate
    ) -> CategoryResponse:
        cat = self._repo.get_category(category_id)
        if cat is None or cat.archived_at is not None:
            raise ResourceNotFoundError("Transaction category not found.")
        if cat.user_id is None:
            raise AppException(
                "System categories cannot be modified.",
                code="system_category_immutable",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if cat.user_id != user_id:
            raise ResourceNotFoundError("Transaction category not found.")

        data = payload.model_dump(exclude_unset=True)
        if "parent_category_id" in data and data["parent_category_id"] is not None:
            parent_id = data["parent_category_id"]
            if parent_id == category_id:
                raise InvalidRequestError("A category cannot be its own parent.")
            # Walk up ancestor chain to prevent cycles
            cursor = self._validate_category_ownership(user_id, parent_id)
            while cursor is not None and cursor.parent_category_id is not None:
                if cursor.parent_category_id == category_id:
                    raise InvalidRequestError("Circular parent category relationship detected.")
                cursor = self._repo.get_category(cursor.parent_category_id)

        for field, value in data.items():
            setattr(cat, field, value.strip() if isinstance(value, str) else value)
        self._session.flush()
        return CategoryResponse(
            id=cat.id,
            user_id=cat.user_id,
            name=cat.name,
            category_type=cat.category_type,
            parent_category_id=cat.parent_category_id,
            is_system=False,
            archived_at=cat.archived_at,
        )

    def delete_category(self, user_id: UUID, category_id: UUID) -> None:
        cat = self._repo.get_category(category_id)
        if cat is None or cat.archived_at is not None:
            raise ResourceNotFoundError("Transaction category not found.")
        if cat.user_id is None:
            raise AppException(
                "System categories cannot be deleted.",
                code="system_category_immutable",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if cat.user_id != user_id:
            raise ResourceNotFoundError("Transaction category not found.")

        if self._repo.category_has_transactions(user_id, category_id):
            cat.archived_at = datetime.now(UTC)
            self._session.flush()
        else:
            self._session.delete(cat)
            self._session.flush()

    # --- Transactions & Transfers ---
    def list_transactions(
        self,
        user_id: UUID,
        params: PaginationParams,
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
    ) -> PaginatedResponse[TransactionResponse]:
        rows, total = self._repo.list_transactions(
            user_id,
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
            offset=params.offset,
            limit=params.page_size,
        )
        return PaginatedResponse.create(
            items=[TransactionResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_transaction(
        self,
        user_id: UUID,
        payload: TransactionCreate,
        *,
        header_idempotency_key: str | None = None,
    ) -> TransactionResponse:
        idem_key = payload.idempotency_key or header_idempotency_key
        if idem_key:
            existing = self._repo.get_transaction_by_idempotency(user_id, idem_key)
            if existing is not None:
                return TransactionResponse.model_validate(existing)

        acc = self._repo.get_account(user_id, payload.account_id)
        if acc is None or acc.archived_at is not None:
            raise ResourceNotFoundError("Financial account not found.")
        self._validate_category_ownership(user_id, payload.category_id)

        txn = Transaction(
            user_id=user_id,
            account_id=acc.id,
            category_id=payload.category_id,
            transaction_date=payload.transaction_date,
            description=payload.description.strip(),
            amount=round_money(payload.amount),
            direction=payload.direction,
            transaction_type=payload.transaction_type,
            principal_amount=(
                round_money(payload.principal_amount)
                if payload.principal_amount is not None
                else None
            ),
            interest_amount=(
                round_money(payload.interest_amount)
                if payload.interest_amount is not None
                else None
            ),
            external_reference=payload.external_reference,
            idempotency_key=idem_key,
            provenance="user_declared",
            verification_status="needs_review",
            notes=payload.notes,
        )
        self._session.add(txn)
        self._session.flush()
        return TransactionResponse.model_validate(txn)

    def get_transaction(self, user_id: UUID, transaction_id: UUID) -> TransactionResponse:
        txn = self._repo.get_transaction(user_id, transaction_id)
        if txn is None:
            raise ResourceNotFoundError("Transaction not found.")
        return TransactionResponse.model_validate(txn)

    def update_transaction(
        self, user_id: UUID, transaction_id: UUID, payload: TransactionUpdate
    ) -> TransactionResponse:
        txn = self._repo.get_transaction(user_id, transaction_id)
        if txn is None:
            raise ResourceNotFoundError("Transaction not found.")

        data = payload.model_dump(exclude_unset=True)
        if "category_id" in data:
            self._validate_category_ownership(user_id, data["category_id"])

        new_amount = round_money(data["amount"]) if "amount" in data else txn.amount
        new_prin = data.get("principal_amount", txn.principal_amount)
        new_int = data.get("interest_amount", txn.interest_amount)
        if (new_prin or Decimal("0")) + (new_int or Decimal("0")) > new_amount:
            raise InvalidRequestError(
                "principal_amount + interest_amount cannot exceed transaction amount."
            )

        # Keep transfer legs consistent on shared fields
        explicit_status = data.get("verification_status")
        if txn.transfer_group_id is not None:
            legs = self._repo.list_transfer_legs(user_id, txn.transfer_group_id)
            for leg in legs:
                if "transaction_date" in data:
                    leg.transaction_date = data["transaction_date"]
                if "amount" in data:
                    leg.amount = new_amount
                if "description" in data:
                    leg.description = data["description"].strip()
                if "notes" in data:
                    leg.notes = data["notes"]
                if explicit_status is not None:
                    leg.verification_status = explicit_status
                elif leg.provenance == "imported":
                    leg.verification_status = "corrected"
        else:
            for field, value in data.items():
                if field in {"amount", "principal_amount", "interest_amount"} and value is not None:
                    value = round_money(value)
                elif field == "description" and isinstance(value, str):
                    value = value.strip()
                setattr(txn, field, value)
            if explicit_status is None and txn.provenance == "imported":
                txn.verification_status = "corrected"

        self._session.flush()
        return TransactionResponse.model_validate(txn)

    def archive_transaction(self, user_id: UUID, transaction_id: UUID) -> None:
        txn = self._repo.get_transaction(user_id, transaction_id)
        if txn is None:
            raise ResourceNotFoundError("Transaction not found.")
        now = datetime.now(UTC)
        if txn.transfer_group_id is not None:
            for leg in self._repo.list_transfer_legs(user_id, txn.transfer_group_id):
                leg.archived_at = now
        else:
            txn.archived_at = now
        self._session.flush()

    def create_transfer(
        self, user_id: UUID, payload: TransferCreate, *, header_idempotency_key: str | None = None
    ) -> TransferResponse:
        idem_key = payload.idempotency_key or header_idempotency_key
        if idem_key:
            existing_debit = self._repo.get_transaction_by_idempotency(user_id, f"{idem_key}:debit")
            existing_credit = self._repo.get_transaction_by_idempotency(
                user_id, f"{idem_key}:credit"
            )
            if existing_debit is not None and existing_credit is not None:
                return TransferResponse(
                    transfer_group_id=existing_debit.transfer_group_id or uuid4(),
                    debit_transaction=TransactionResponse.model_validate(existing_debit),
                    credit_transaction=TransactionResponse.model_validate(existing_credit),
                )

        # Lock accounts in deterministic UUID order to avoid deadlocks
        first_id, second_id = sorted([payload.source_account_id, payload.destination_account_id])
        first_acc = self._repo.get_account(user_id, first_id, for_update=True)
        second_acc = self._repo.get_account(user_id, second_id, for_update=True)
        src = first_acc if first_id == payload.source_account_id else second_acc
        dst = second_acc if first_id == payload.source_account_id else first_acc

        if src is None or src.archived_at is not None:
            raise ResourceNotFoundError("Source financial account not found.")
        if dst is None or dst.archived_at is not None:
            raise ResourceNotFoundError("Destination financial account not found.")
        if src.currency != dst.currency:
            raise InvalidRequestError(
                "Cross-currency transfers are not supported without currency conversion."
            )

        group_id = uuid4()
        amt = round_money(payload.amount)
        debit_txn = Transaction(
            user_id=user_id,
            account_id=src.id,
            transaction_date=payload.transfer_date,
            description=payload.description.strip(),
            amount=amt,
            direction="debit",
            transaction_type="internal_transfer",
            transfer_group_id=group_id,
            idempotency_key=f"{idem_key}:debit" if idem_key else None,
            provenance="user_declared",
            verification_status="needs_review",
            notes=payload.notes,
        )
        credit_txn = Transaction(
            user_id=user_id,
            account_id=dst.id,
            transaction_date=payload.transfer_date,
            description=payload.description.strip(),
            amount=amt,
            direction="credit",
            transaction_type="internal_transfer",
            transfer_group_id=group_id,
            idempotency_key=f"{idem_key}:credit" if idem_key else None,
            provenance="user_declared",
            verification_status="needs_review",
            notes=payload.notes,
        )
        self._session.add(debit_txn)
        self._session.add(credit_txn)
        self._session.flush()
        return TransferResponse(
            transfer_group_id=group_id,
            debit_transaction=TransactionResponse.model_validate(debit_txn),
            credit_transaction=TransactionResponse.model_validate(credit_txn),
        )

    def get_transactions_summary(
        self,
        user_id: UUID,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
        account_id: UUID | None = None,
    ) -> TransactionSummaryResponse:
        conds = [Transaction.user_id == user_id, Transaction.archived_at.is_(None)]
        if date_from:
            conds.append(Transaction.transaction_date >= date_from)
        if date_to:
            conds.append(Transaction.transaction_date <= date_to)
        if account_id:
            conds.append(Transaction.account_id == account_id)

        row = self._session.execute(
            select(
                func.count(Transaction.id),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.transaction_type == "income", Transaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type.in_(CONSUMPTION_TYPES),
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type == "debt_repayment",
                                func.coalesce(Transaction.interest_amount, 0),
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type == "investment_allocation",
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type == "investment_withdrawal",
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type == "credit_card_repayment",
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type == "debt_repayment",
                                func.coalesce(Transaction.principal_amount, Transaction.amount),
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                (Transaction.transaction_type == "internal_transfer")
                                & (Transaction.direction == "debit"),
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.transaction_type == "refund", Transaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
            ).where(*conds)
        ).one()

        count, inc, cons, interest, inv_in, inv_out, cc_repay, debt_prin, xfer, refund = row
        inc_d = round_money(Decimal(inc))
        cons_d = round_money(Decimal(cons))
        int_d = round_money(Decimal(interest))
        inv_in_d = round_money(Decimal(inv_in))
        inv_out_d = round_money(Decimal(inv_out))
        cc_d = round_money(Decimal(cc_repay))
        debt_d = round_money(Decimal(debt_prin))
        xfer_d = round_money(Decimal(xfer))
        ref_d = round_money(Decimal(refund))
        net_cash = round_money(
            inc_d + inv_out_d + ref_d - cons_d - int_d - inv_in_d - cc_d - debt_d
        )

        return TransactionSummaryResponse(
            received_income=inc_d,
            consumption_expenditure=cons_d,
            interest_expenditure=int_d,
            investment_contributions=inv_in_d,
            investment_withdrawals=inv_out_d,
            credit_card_repayments=cc_d,
            debt_principal_repayments=debt_d,
            internal_transfers=xfer_d,
            refunds=ref_d,
            net_cash_movement=net_cash,
            transaction_count=int(count),
        )

    # --- Income Sources ---
    def list_income_sources(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[IncomeSourceResponse]:
        rows, total = self._repo.list_income_sources(
            user_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[IncomeSourceResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_income_source(
        self, user_id: UUID, payload: IncomeSourceCreate
    ) -> IncomeSourceResponse:
        if payload.account_id and self._repo.get_account(user_id, payload.account_id) is None:
            raise ResourceNotFoundError("Receiving financial account not found.")
        src = IncomeSource(
            user_id=user_id,
            account_id=payload.account_id,
            source_name=payload.source_name.strip(),
            income_type=payload.income_type,
            expected_gross_amount=round_money(payload.expected_gross_amount),
            expected_net_amount=round_money(payload.expected_net_amount),
            expected_tds=round_money(payload.expected_tds),
            payment_frequency=payload.payment_frequency,
            next_payment_date=payload.next_payment_date,
            status="active",
        )
        self._session.add(src)
        self._session.flush()
        return IncomeSourceResponse.model_validate(src)

    def get_income_source(self, user_id: UUID, source_id: UUID) -> IncomeSourceResponse:
        src = self._repo.get_income_source(user_id, source_id)
        if src is None:
            raise ResourceNotFoundError("Income source not found.")
        return IncomeSourceResponse.model_validate(src)

    def update_income_source(
        self, user_id: UUID, source_id: UUID, payload: IncomeSourceUpdate
    ) -> IncomeSourceResponse:
        src = self._repo.get_income_source(user_id, source_id)
        if src is None:
            raise ResourceNotFoundError("Income source not found.")
        data = payload.model_dump(exclude_unset=True)
        if data.get("account_id") and self._repo.get_account(user_id, data["account_id"]) is None:
            raise ResourceNotFoundError("Receiving financial account not found.")
        for field, value in data.items():
            if (
                field in {"expected_gross_amount", "expected_net_amount", "expected_tds"}
                and value is not None
            ):
                value = round_money(value)
            elif field == "source_name" and isinstance(value, str):
                value = value.strip()
            setattr(src, field, value)
        self._session.flush()
        return IncomeSourceResponse.model_validate(src)

    def archive_income_source(self, user_id: UUID, source_id: UUID) -> None:
        src = self._repo.get_income_source(user_id, source_id)
        if src is None:
            raise ResourceNotFoundError("Income source not found.")
        src.archived_at = datetime.now(UTC)
        src.status = "archived"
        self._session.flush()

    # --- Recurring Commitments ---
    def list_commitments(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[CommitmentResponse]:
        rows, total = self._repo.list_commitments(
            user_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[CommitmentResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_commitment(self, user_id: UUID, payload: CommitmentCreate) -> CommitmentResponse:
        if payload.account_id and self._repo.get_account(user_id, payload.account_id) is None:
            raise ResourceNotFoundError("Payment financial account not found.")
        com = RecurringCommitment(
            user_id=user_id,
            account_id=payload.account_id,
            commitment_name=payload.commitment_name.strip(),
            commitment_type=payload.commitment_type.strip(),
            amount=round_money(payload.amount),
            frequency=payload.frequency,
            next_due_date=payload.next_due_date,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_mandatory=payload.is_mandatory,
            status="active",
        )
        self._session.add(com)
        self._session.flush()
        return CommitmentResponse.model_validate(com)

    def get_commitment(self, user_id: UUID, commitment_id: UUID) -> CommitmentResponse:
        com = self._repo.get_commitment(user_id, commitment_id)
        if com is None:
            raise ResourceNotFoundError("Recurring commitment not found.")
        return CommitmentResponse.model_validate(com)

    def update_commitment(
        self, user_id: UUID, commitment_id: UUID, payload: CommitmentUpdate
    ) -> CommitmentResponse:
        com = self._repo.get_commitment(user_id, commitment_id)
        if com is None:
            raise ResourceNotFoundError("Recurring commitment not found.")
        data = payload.model_dump(exclude_unset=True)
        if data.get("account_id") and self._repo.get_account(user_id, data["account_id"]) is None:
            raise ResourceNotFoundError("Payment financial account not found.")
        start_d = data.get("start_date", com.start_date)
        end_d = data.get("end_date", com.end_date)
        if start_d and end_d and end_d < start_d:
            raise InvalidRequestError("end_date cannot precede start_date.")
        for field, value in data.items():
            if field == "amount" and value is not None:
                value = round_money(value)
            elif isinstance(value, str) and field in {"commitment_name", "commitment_type"}:
                value = value.strip()
            setattr(com, field, value)
        self._session.flush()
        return CommitmentResponse.model_validate(com)

    def archive_commitment(self, user_id: UUID, commitment_id: UUID) -> None:
        com = self._repo.get_commitment(user_id, commitment_id)
        if com is None:
            raise ResourceNotFoundError("Recurring commitment not found.")
        com.archived_at = datetime.now(UTC)
        com.status = "archived"
        self._session.flush()
