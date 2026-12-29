"""Simplified Upload -> Extract -> Validate -> Preview -> Confirm Import service."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import UUID

from app.core.config import Settings
from app.core.exceptions import InvalidRequestError, ResourceNotFoundError
from app.modules.documents.models import Document, DocumentTransactionLink
from app.modules.documents.repository import DocumentsRepository
from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from app.modules.extraction.repository import ExtractionRepository
from app.modules.extraction.service import ExtractionService
from app.modules.finance.models import FinancialAccount, Transaction
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session


class SimplePreviewRecord(BaseModel):
    sequence_number: int
    transaction_date: str | None
    description: str
    amount: str | None
    direction: str | None
    transaction_type: str
    status: Literal["valid", "duplicate", "invalid"]
    skip_reason: str | None = None


class SimpleImportPreviewResponse(BaseModel):
    document_id: UUID
    import_batch_id: UUID | None
    original_filename: str
    document_category: str
    account_id: UUID | None
    extraction_method: str
    total_extracted: int
    valid_count: int
    duplicate_count: int
    invalid_count: int
    can_import: bool
    records: list[SimplePreviewRecord]


class SimpleImportConfirmResponse(BaseModel):
    document_id: UUID
    import_batch_id: UUID | None
    imported_count: int
    skipped_duplicates: int
    skipped_invalid: int
    processing_status: str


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
    try:
        return Decimal(str(val).replace(",", "").strip()).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _infer_txn_type(doc_type: str, direction: str | None, desc: str) -> str:
    lower = desc.lower()
    if "transfer" in lower or "self" in lower:
        return "internal_transfer"
    if doc_type == "credit_card_statement":
        return "credit_card_repayment" if direction == "credit" else "discretionary_expense"
    if doc_type == "investment_statement":
        return "investment_allocation" if direction == "debit" else "investment_withdrawal"
    if doc_type == "loan_statement":
        return "debt_repayment" if direction == "debit" else "income"
    return "income" if direction == "credit" else "essential_expense"


class SimpleImportService:
    def __init__(self, session: Session, storage: Any, settings: Settings) -> None:
        self._session = session
        self._storage = storage
        self._settings = settings
        self._doc_repo = DocumentsRepository(session)
        self._ext_repo = ExtractionRepository(session)

    def _resolve_account(
        self, user_id: UUID, doc: Document, account_id: UUID | None
    ) -> UUID | None:
        effective_acc_id = account_id or doc.account_id
        if doc.document_type in ("bank_statement", "credit_card_statement") and effective_acc_id is None:
            raise InvalidRequestError(
                "Account selection is required before previewing or importing bank/credit card statements."
            )
        if effective_acc_id is not None:
            acc = self._session.scalar(
                select(FinancialAccount).where(
                    FinancialAccount.id == effective_acc_id,
                    FinancialAccount.user_id == user_id,
                    FinancialAccount.archived_at.is_(None),
                )
            )
            if acc is None:
                raise ResourceNotFoundError("Selected financial account not found.")
            if doc.account_id is None:
                doc.account_id = acc.id
        return effective_acc_id

    def _ensure_extracted(self, user_id: UUID, doc: Document) -> ExtractionRun:
        latest_run = self._session.scalar(
            select(ExtractionRun)
            .where(
                ExtractionRun.user_id == user_id,
                ExtractionRun.document_id == doc.id,
                ExtractionRun.extraction_status != "failed",
            )
            .order_by(ExtractionRun.started_at.desc())
            .limit(1)
        )
        if latest_run is not None:
            return latest_run

        ext_svc = ExtractionService(
            session=self._session,
            doc_repo=self._doc_repo,
            extraction_repo=self._ext_repo,
            storage=self._storage,
            settings=self._settings,
        )
        trigger_res = ext_svc.extract_document(user_id, doc.id)
        run = self._session.get(ExtractionRun, trigger_res.run.id)
        assert run is not None
        return run

    def preview_import(
        self, user_id: UUID, document_id: UUID, *, account_id: UUID | None = None
    ) -> SimpleImportPreviewResponse:
        doc = self._doc_repo.get_document(user_id, document_id)
        if doc is None:
            raise ResourceNotFoundError("Document not found.")

        effective_acc_id = self._resolve_account(user_id, doc, account_id)
        run = self._ensure_extracted(user_id, doc)
        batch = self._doc_repo.get_latest_import_batch_for_document(user_id, doc.id)

        extracted = list(
            self._session.scalars(
                select(ExtractedRecord)
                .where(ExtractedRecord.extraction_run_id == run.id)
                .order_by(ExtractedRecord.sequence_number.asc())
            )
        )

        existing_txns = list(
            self._session.scalars(
                select(Transaction).where(
                    Transaction.user_id == user_id,
                    Transaction.archived_at.is_(None),
                )
            )
        )
        existing_keys = {
            (
                t.account_id,
                t.transaction_date,
                t.direction,
                Decimal(str(t.amount)).quantize(Decimal("0.01")),
                (t.external_reference or t.description).strip().upper(),
            )
            for t in existing_txns
        }
        seen_in_doc: set[tuple[Any, ...]] = set()

        preview_rows: list[SimplePreviewRecord] = []
        valid_count = 0
        dup_count = 0
        invalid_count = 0

        for rec in extracted:
            cand = rec.candidate_values or {}
            txn_date = _parse_date(cand.get("transaction_date"))
            debit = _parse_decimal(cand.get("debit_amount"))
            credit = _parse_decimal(cand.get("credit_amount"))
            amount = _parse_decimal(cand.get("amount"))
            direction: str | None = cand.get("direction")

            if amount is None:
                if credit is not None and credit > 0 and (debit is None or debit == 0):
                    direction = "credit"
                    amount = credit
                elif debit is not None and debit > 0 and (credit is None or credit == 0):
                    direction = "debit"
                    amount = debit

            desc = str(cand.get("description") or f"Row {rec.sequence_number}").strip()[:255]
            ref = str(cand.get("reference") or "").strip()
            txn_type = _infer_txn_type(doc.document_type, direction, desc)

            if txn_date is None or amount is None or amount <= 0 or direction not in ("credit", "debit"):
                reason = "Missing or invalid date, amount, or direction."
                if "balance" in desc.lower() and amount is None:
                    reason = "Balance summary row (not a transaction)."
                invalid_count += 1
                preview_rows.append(
                    SimplePreviewRecord(
                        sequence_number=rec.sequence_number,
                        transaction_date=txn_date.isoformat() if txn_date else None,
                        description=desc,
                        amount=str(amount) if amount is not None else None,
                        direction=direction,
                        transaction_type=txn_type,
                        status="invalid",
                        skip_reason=reason,
                    )
                )
                continue

            if effective_acc_id is None:
                invalid_count += 1
                preview_rows.append(
                    SimplePreviewRecord(
                        sequence_number=rec.sequence_number,
                        transaction_date=txn_date.isoformat(),
                        description=desc,
                        amount=str(amount),
                        direction=direction,
                        transaction_type=txn_type,
                        status="invalid",
                        skip_reason="No target financial account selected.",
                    )
                )
                continue

            dedup_key = (
                effective_acc_id,
                txn_date,
                direction,
                amount,
                (ref or desc).upper(),
            )
            if dedup_key in existing_keys:
                dup_count += 1
                preview_rows.append(
                    SimplePreviewRecord(
                        sequence_number=rec.sequence_number,
                        transaction_date=txn_date.isoformat(),
                        description=desc,
                        amount=str(amount),
                        direction=direction,
                        transaction_type=txn_type,
                        status="duplicate",
                        skip_reason="Matches an existing transaction in your ledger.",
                    )
                )
                continue

            if ref and dedup_key in seen_in_doc:
                dup_count += 1
                preview_rows.append(
                    SimplePreviewRecord(
                        sequence_number=rec.sequence_number,
                        transaction_date=txn_date.isoformat(),
                        description=desc,
                        amount=str(amount),
                        direction=direction,
                        transaction_type=txn_type,
                        status="duplicate",
                        skip_reason="Repeated reference within the same document.",
                    )
                )
                continue

            seen_in_doc.add(dedup_key)
            valid_count += 1
            preview_rows.append(
                SimplePreviewRecord(
                    sequence_number=rec.sequence_number,
                    transaction_date=txn_date.isoformat(),
                    description=desc,
                    amount=str(amount),
                    direction=direction,
                    transaction_type=txn_type,
                    status="valid",
                )
            )

        return SimpleImportPreviewResponse(
            document_id=doc.id,
            import_batch_id=batch.id if batch else None,
            original_filename=doc.original_filename,
            document_category=doc.document_type,
            account_id=effective_acc_id,
            extraction_method=run.extraction_method,
            total_extracted=len(extracted),
            valid_count=valid_count,
            duplicate_count=dup_count,
            invalid_count=invalid_count,
            can_import=valid_count > 0,
            records=preview_rows,
        )

    def confirm_import(
        self, user_id: UUID, document_id: UUID, *, account_id: UUID | None = None
    ) -> SimpleImportConfirmResponse:
        preview = self.preview_import(user_id, document_id, account_id=account_id)
        if not preview.can_import or preview.account_id is None:
            raise InvalidRequestError("No valid non-duplicate records available to import.")

        doc = self._doc_repo.get_document(user_id, document_id)
        assert doc is not None
        batch = self._doc_repo.get_latest_import_batch_for_document(user_id, doc.id)

        imported_count = 0
        skipped_existing = 0
        for row in preview.records:
            if row.status != "valid" or row.transaction_date is None or row.amount is None or row.direction is None:
                continue
            idem_key = f"doc:{doc.id}:seq:{row.sequence_number}"
            already = self._session.scalar(
                select(Transaction).where(
                    Transaction.user_id == user_id,
                    Transaction.idempotency_key == idem_key,
                )
            )
            if already is not None:
                skipped_existing += 1
                continue

            txn = Transaction(
                user_id=user_id,
                account_id=preview.account_id,
                transaction_date=date.fromisoformat(row.transaction_date),
                description=row.description,
                amount=Decimal(row.amount),
                direction=row.direction,
                transaction_type=row.transaction_type,
                import_id=batch.id if batch else None,
                document_id=doc.id,
                idempotency_key=idem_key,
                provenance="imported",
                verification_status="verified",
            )
            self._session.add(txn)
            self._session.flush()
            self._session.add(
                DocumentTransactionLink(
                    user_id=user_id,
                    document_id=doc.id,
                    transaction_id=txn.id,
                )
            )
            imported_count += 1

        now_utc = datetime.now(UTC)
        total_duplicates = preview.duplicate_count + skipped_existing
        doc.processing_status = "extracted"
        doc.verification_status = "verified"
        if batch is not None:
            batch.accepted_records = imported_count
            batch.duplicate_records = total_duplicates
            batch.rejected_records = preview.invalid_count
            batch.review_required_records = 0
            # Keep total_records consistent with ck_import_batches_counts_partition.
            batch.total_records = imported_count + total_duplicates + preview.invalid_count
            batch.processing_status = "completed"
            batch.completed_at = now_utc

        self._session.flush()
        return SimpleImportConfirmResponse(
            document_id=doc.id,
            import_batch_id=batch.id if batch else None,
            imported_count=imported_count,
            skipped_duplicates=total_duplicates,
            skipped_invalid=preview.invalid_count,
            processing_status=batch.processing_status if batch else "completed",
        )
