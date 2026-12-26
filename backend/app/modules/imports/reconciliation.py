"""Deterministic record revalidation and cross-ledger financial reconciliation."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.documents.models import ImportRecord
from app.modules.finance.models import FinancialAccount, Transaction

SUPPORTED_TXN_TYPES = {
    "income",
    "essential_expense",
    "discretionary_expense",
    "recurring_commitment",
    "internal_transfer",
    "investment_allocation",
    "investment_withdrawal",
    "credit_card_repayment",
    "debt_repayment",
    "refund",
}

SNAPSHOT_KINDS = {
    "balance_snapshot",
    "closing_balance",
    "investment_holding",
    "loan_balance",
    "tax_evidence",
    "payslip_evidence",
}


def build_effective_payload(record: ImportRecord) -> dict[str, Any]:
    """Merge transformed_payload with user_corrections without mutating raw_payload."""
    base: dict[str, Any] = dict(record.transformed_payload or {})
    if not base and isinstance(record.raw_payload, dict):
        base = {
            k: v
            for k, v in record.raw_payload.items()
            if not str(k).startswith("_")
        }
    corrections = record.user_corrections or {}
    merged = {**base, **corrections}
    if record.assigned_account_id is not None and "account_id" not in corrections:
        merged["account_id"] = str(record.assigned_account_id)
    if record.assigned_category_id is not None and "category_id" not in corrections:
        merged["category_id"] = str(record.assigned_category_id)
    return merged


def _parse_date(val: Any) -> date | None:
    if isinstance(val, date):
        return val
    if not val:
        return None
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def _parse_decimal(val: Any) -> Decimal | None:
    if val is None or val == "":
        return None
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val).replace(",", "").strip()).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def infer_record_kind(record: ImportRecord, effective: dict[str, Any], document_type: str | None) -> str:
    if effective.get("record_kind"):
        return str(effective["record_kind"])
    desc = str(effective.get("description") or "").lower()
    if (
        ("closing balance" in desc or "opening balance" in desc)
        and effective.get("amount") is None
        and effective.get("debit_amount") is None
        and effective.get("credit_amount") is None
    ):
        return "balance_snapshot"
    if document_type == "tax_document":
        return "tax_evidence"
    if document_type == "payslip" and effective.get("direction") is None and effective.get("amount") is None:
        return "payslip_evidence"
    if effective.get("target_asset_id") and effective.get("valuation_only"):
        return "investment_holding"
    if effective.get("target_liability_id") and effective.get("balance_only"):
        return "loan_balance"
    return "transaction"


def infer_transaction_type(effective: dict[str, Any], document_type: str | None) -> str:
    explicit = effective.get("transaction_type")
    if explicit and str(explicit) in SUPPORTED_TXN_TYPES:
        return str(explicit)
    direction = effective.get("direction")
    desc = str(effective.get("description") or "").lower()
    if "transfer" in desc or "self" in desc:
        return "internal_transfer"
    if document_type == "credit_card_statement":
        return "credit_card_repayment" if direction == "credit" else "discretionary_expense"
    if document_type == "investment_statement":
        return "investment_allocation" if direction == "debit" else "investment_withdrawal"
    if document_type == "loan_statement":
        return "debt_repayment" if direction == "debit" else "income"
    if direction == "credit":
        return "income"
    return "essential_expense"


def revalidate_record(
    session: Session,
    user_id: UUID,
    record: ImportRecord,
    document_type: str | None,
) -> tuple[str, dict[str, Any] | None]:
    """Re-evaluate validation status and errors using raw + transformed + user corrections."""
    effective = build_effective_payload(record)
    kind = infer_record_kind(record, effective, document_type)
    codes: list[str] = []

    if kind in SNAPSHOT_KINDS:
        return "accepted", None

    txn_date = _parse_date(effective.get("transaction_date"))
    if txn_date is None:
        codes.append("MISSING_OR_INVALID_DATE")

    direction = effective.get("direction")
    amount = _parse_decimal(effective.get("amount"))
    if amount is None:
        debit = _parse_decimal(effective.get("debit_amount"))
        credit = _parse_decimal(effective.get("credit_amount"))
        if credit and credit > 0 and (not debit or debit == 0):
            direction = "credit"
            amount = credit
        elif debit and debit > 0 and (not credit or credit == 0):
            direction = "debit"
            amount = debit

    if direction not in ("credit", "debit"):
        codes.append("INVALID_OR_AMBIGUOUS_DIRECTION")
    if amount is None or amount <= 0:
        codes.append("INVALID_OR_NON_POSITIVE_AMOUNT")

    txn_type = infer_transaction_type(effective, document_type)
    if txn_type == "debt_repayment":
        principal = _parse_decimal(effective.get("principal_amount"))
        interest = _parse_decimal(effective.get("interest_amount"))
        if (principal is not None or interest is not None) and amount is not None:
            p_val = principal or Decimal("0.00")
            i_val = interest or Decimal("0.00")
            if abs((p_val + i_val) - amount) > Decimal("0.01"):
                codes.append("LOAN_PRINCIPAL_INTEREST_MISMATCH")

    acc_raw = effective.get("account_id")
    if acc_raw:
        try:
            acc_uuid = UUID(str(acc_raw))
            acc = session.scalar(
                select(FinancialAccount).where(
                    FinancialAccount.id == acc_uuid,
                    FinancialAccount.user_id == user_id,
                    FinancialAccount.archived_at.is_(None),
                )
            )
            if acc is None:
                codes.append("INVALID_ACCOUNT_OWNERSHIP")
        except ValueError:
            codes.append("INVALID_ACCOUNT_ID")

    if codes:
        return "rejected", {"codes": codes}

    if record.validation_status == "duplicate" and record.duplicate_resolution not in (
        "keep_separate",
        "link_existing",
        "skip_duplicate",
        "merge_transfer",
    ):
        return "duplicate", record.validation_errors

    return "accepted", None


def find_reconciliation_matches(
    session: Session,
    user_id: UUID,
    record: ImportRecord,
    document_type: str | None,
) -> list[dict[str, Any]]:
    """Find potential matches in the existing PostgreSQL ledger for reconciliation."""
    effective = build_effective_payload(record)
    txn_date = _parse_date(effective.get("transaction_date"))
    amount = _parse_decimal(effective.get("amount"))
    direction = effective.get("direction")
    ext_ref = effective.get("external_reference") or effective.get("reference")
    acc_id_str = effective.get("account_id")

    if amount is None or txn_date is None:
        return []

    window_start = txn_date - timedelta(days=5)
    window_end = txn_date + timedelta(days=5)

    candidates = list(
        session.scalars(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.archived_at.is_(None),
                Transaction.amount == amount,
                Transaction.transaction_date >= window_start,
                Transaction.transaction_date <= window_end,
            )
        )
    )

    matches: list[dict[str, Any]] = []
    for txn in candidates:
        same_acc = acc_id_str is not None and str(txn.account_id) == str(acc_id_str)
        day_diff = abs((txn.transaction_date - txn_date).days)

        if ext_ref and txn.external_reference and str(ext_ref).upper() == txn.external_reference.upper():
            matches.append(
                {
                    "transaction_id": str(txn.id),
                    "match_type": "exact_reference",
                    "confidence": "high",
                    "description": txn.description,
                    "transaction_date": txn.transaction_date.isoformat(),
                    "amount": str(txn.amount),
                    "direction": txn.direction,
                    "account_id": str(txn.account_id),
                }
            )
        elif same_acc and txn.direction == direction and day_diff <= 2:
            matches.append(
                {
                    "transaction_id": str(txn.id),
                    "match_type": "overlapping_or_manual_entry",
                    "confidence": "high" if day_diff == 0 else "medium",
                    "description": txn.description,
                    "transaction_date": txn.transaction_date.isoformat(),
                    "amount": str(txn.amount),
                    "direction": txn.direction,
                    "account_id": str(txn.account_id),
                }
            )
        elif document_type == "payslip" and txn.direction == "credit" and txn.transaction_type == "income":
            matches.append(
                {
                    "transaction_id": str(txn.id),
                    "match_type": "payslip_bank_salary_match",
                    "confidence": "high" if day_diff <= 3 else "medium",
                    "description": txn.description,
                    "transaction_date": txn.transaction_date.isoformat(),
                    "amount": str(txn.amount),
                    "direction": txn.direction,
                    "account_id": str(txn.account_id),
                }
            )
        elif not same_acc and direction and txn.direction != direction and day_diff <= 3:
            match_type = (
                "credit_card_repayment_pair"
                if document_type == "credit_card_statement" or txn.transaction_type == "credit_card_repayment"
                else "inter_account_transfer_pair"
            )
            matches.append(
                {
                    "transaction_id": str(txn.id),
                    "match_type": match_type,
                    "confidence": "medium",
                    "description": txn.description,
                    "transaction_date": txn.transaction_date.isoformat(),
                    "amount": str(txn.amount),
                    "direction": txn.direction,
                    "account_id": str(txn.account_id),
                }
            )
        elif document_type == "investment_statement" and txn.transaction_type == "investment_allocation" and day_diff <= 3:
            matches.append(
                {
                    "transaction_id": str(txn.id),
                    "match_type": "investment_bank_match",
                    "confidence": "medium",
                    "description": txn.description,
                    "transaction_date": txn.transaction_date.isoformat(),
                    "amount": str(txn.amount),
                    "direction": txn.direction,
                    "account_id": str(txn.account_id),
                }
            )

    return matches
