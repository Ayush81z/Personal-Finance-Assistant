"""Stage 3 Checkpoint E: Import review, preview, transactional loading, verification, and reversal."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, InvalidRequestError, ResourceNotFoundError
from app.core.logging import get_logger
from app.core.pagination import round_money
from app.modules.documents.models import (
    DocumentAssetLink,
    DocumentIncomeSourceLink,
    DocumentLiabilityLink,
    DocumentTransactionLink,
    ImportBatch,
    ImportRecord,
)
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    IncomeSource,
    Transaction,
    TransactionCategory,
)
from app.modules.imports.models import ImportAppliedRecord, ImportApprovalAudit
from app.modules.imports.reconciliation import (
    _parse_date,
    _parse_decimal,
    build_effective_payload,
    find_reconciliation_matches,
    infer_record_kind,
    infer_transaction_type,
    revalidate_record,
)
from app.modules.imports.repository import ImportsRepository
from app.modules.imports.schemas import (
    BulkImportDecisionRequest,
    ImportAppliedRecordResponse,
    ImportApprovalRequest,
    ImportApprovalResponse,
    ImportAuditEntryResponse,
    ImportBatchReviewDetail,
    ImportDuplicateResolutionRequest,
    ImportPreviewItem,
    ImportPreviewResponse,
    ImportRecordCorrectionRequest,
    ImportRecordDecisionRequest,
    ImportRecordReviewItem,
    ImportReversalRequest,
    ImportReversalResponse,
)
from app.modules.intelligence.service import IntelligenceService
from app.modules.twin.models import Asset, AssetValuation, Liability, LiabilityBalanceSnapshot

logger = get_logger(__name__)


class ImportsService:
    def __init__(self, session: Session, repo: ImportsRepository) -> None:
        self._session = session
        self._repo = repo

    def _get_batch_and_doc_type(
        self, user_id: UUID, batch_id: UUID, *, for_update: bool = False
    ) -> tuple[ImportBatch, str | None, str | None]:
        batch = self._repo.get_batch(user_id, batch_id, for_update=for_update)
        if batch is None:
            raise ResourceNotFoundError("Import batch not found.")
        doc_type = None
        filename = None
        if batch.document_id is not None:
            doc = self._repo.get_document(user_id, batch.document_id)
            if doc is not None:
                doc_type = doc.document_type
                filename = doc.original_filename
        return batch, doc_type, filename

    def _to_record_item(
        self, user_id: UUID, record: ImportRecord, doc_type: str | None
    ) -> ImportRecordReviewItem:
        effective = build_effective_payload(record)
        matches = find_reconciliation_matches(self._session, user_id, record, doc_type)
        return ImportRecordReviewItem(
            id=record.id,
            import_id=record.import_id,
            source_row_number=record.source_row_number,
            raw_payload=record.raw_payload,
            transformed_payload=record.transformed_payload,
            user_corrections=record.user_corrections,
            effective_payload=effective,
            record_fingerprint=record.record_fingerprint,
            validation_status=record.validation_status,
            validation_errors=record.validation_errors,
            matched_transaction_id=record.matched_transaction_id,
            assigned_account_id=record.assigned_account_id,
            assigned_category_id=record.assigned_category_id,
            review_decision=record.review_decision,
            duplicate_resolution=record.duplicate_resolution,
            loaded_record_type=record.loaded_record_type,
            loaded_record_id=record.loaded_record_id,
            review_notes=record.review_notes,
            reconciliation_matches=matches,
        )

    def _refresh_batch_counts(self, batch: ImportBatch, records: list[ImportRecord]) -> None:
        batch.total_records = len(records)
        batch.accepted_records = sum(1 for r in records if r.validation_status == "accepted")
        batch.duplicate_records = sum(1 for r in records if r.validation_status == "duplicate")
        batch.rejected_records = sum(1 for r in records if r.validation_status == "rejected")
        batch.review_required_records = sum(
            1 for r in records if r.validation_status == "review_required"
        )

    def get_review_detail(self, user_id: UUID, batch_id: UUID) -> ImportBatchReviewDetail:
        batch, doc_type, filename = self._get_batch_and_doc_type(user_id, batch_id)
        records = self._repo.list_records(batch.id)
        etl_run = self._repo.get_latest_etl_run(user_id, batch.id)
        return ImportBatchReviewDetail(
            id=batch.id,
            user_id=batch.user_id,
            document_id=batch.document_id,
            document_type=doc_type,
            original_filename=filename,
            processing_status=batch.processing_status,
            review_version=batch.review_version,
            total_records=batch.total_records,
            accepted_records=batch.accepted_records,
            duplicate_records=batch.duplicate_records,
            rejected_records=batch.rejected_records,
            review_required_records=batch.review_required_records,
            reconciliation_status=etl_run.reconciliation_status if etl_run else "not_assessable",
            reconciliation_results=etl_run.reconciliation_results if etl_run else {},
            approved_at=batch.approved_at,
            reversed_at=batch.reversed_at,
            records=[self._to_record_item(user_id, r, doc_type) for r in records],
        )

    def _ensure_mutable_batch(self, batch: ImportBatch) -> None:
        if batch.processing_status in ("completed", "importing", "reversed"):
            raise AppException(
                code="BATCH_IMMUTABLE",
                message=f"Import batch cannot be modified in status '{batch.processing_status}'.",
                status_code=status.HTTP_409_CONFLICT,
            )

    def correct_record(
        self,
        user_id: UUID,
        batch_id: UUID,
        record_id: UUID,
        payload: ImportRecordCorrectionRequest,
    ) -> ImportRecordReviewItem:
        batch, doc_type, _ = self._get_batch_and_doc_type(user_id, batch_id, for_update=True)
        self._ensure_mutable_batch(batch)
        record = self._repo.get_record(user_id, batch_id, record_id)
        if record is None:
            raise ResourceNotFoundError("Import record not found.")

        if payload.account_id is not None:
            acc = self._session.scalar(
                select(FinancialAccount).where(
                    FinancialAccount.id == payload.account_id,
                    FinancialAccount.user_id == user_id,
                    FinancialAccount.archived_at.is_(None),
                )
            )
            if acc is None:
                raise InvalidRequestError("Assigned financial account not found.")
            record.assigned_account_id = payload.account_id

        if payload.category_id is not None:
            cat = self._session.scalar(
                select(TransactionCategory).where(
                    TransactionCategory.id == payload.category_id,
                    TransactionCategory.archived_at.is_(None),
                )
            )
            if cat is None or (cat.user_id is not None and cat.user_id != user_id):
                raise InvalidRequestError("Assigned category not found.")
            record.assigned_category_id = payload.category_id

        corrections = dict(record.user_corrections or {})
        raw_updates = payload.model_dump(exclude_unset=True, exclude={"review_notes"})
        for key, val in raw_updates.items():
            if val is not None:
                corrections[key] = str(val) if isinstance(val, UUID | Decimal) else (
                    val.isoformat() if hasattr(val, "isoformat") else val
                )
        record.user_corrections = corrections
        if payload.review_notes is not None:
            record.review_notes = payload.review_notes

        new_status, new_errors = revalidate_record(self._session, user_id, record, doc_type)
        record.validation_status = new_status
        record.validation_errors = new_errors
        if new_status == "rejected" and record.review_decision == "approved":
            record.review_decision = "pending"

        records = self._repo.list_records(batch.id)
        self._refresh_batch_counts(batch, records)
        batch.review_version += 1
        self._session.flush()
        return self._to_record_item(user_id, record, doc_type)

    def resolve_duplicate(
        self,
        user_id: UUID,
        batch_id: UUID,
        record_id: UUID,
        payload: ImportDuplicateResolutionRequest,
    ) -> ImportRecordReviewItem:
        batch, doc_type, _ = self._get_batch_and_doc_type(user_id, batch_id, for_update=True)
        self._ensure_mutable_batch(batch)
        record = self._repo.get_record(user_id, batch_id, record_id)
        if record is None:
            raise ResourceNotFoundError("Import record not found.")

        if payload.resolution == "link_existing":
            if payload.matched_transaction_id is None:
                raise InvalidRequestError("matched_transaction_id is required for link_existing.")
            txn = self._session.scalar(
                select(Transaction).where(
                    Transaction.id == payload.matched_transaction_id,
                    Transaction.user_id == user_id,
                    Transaction.archived_at.is_(None),
                )
            )
            if txn is None:
                raise ResourceNotFoundError("Matched transaction not found.")
            record.matched_transaction_id = txn.id
            record.review_decision = "matched_existing"
        elif payload.resolution == "skip_duplicate":
            record.review_decision = "excluded"
        elif payload.resolution == "keep_separate":
            record.validation_status = "accepted"
            record.review_decision = "approved"
        elif payload.resolution == "merge_transfer":
            corrections = dict(record.user_corrections or {})
            corrections["transaction_type"] = "internal_transfer"
            if payload.target_account_id is not None:
                corrections["transfer_counterparty_account_id"] = str(payload.target_account_id)
            record.user_corrections = corrections
            if payload.matched_transaction_id is not None:
                record.matched_transaction_id = payload.matched_transaction_id
                record.review_decision = "matched_existing"
            else:
                record.review_decision = "approved"

        record.duplicate_resolution = payload.resolution
        if payload.notes is not None:
            record.review_notes = payload.notes

        records = self._repo.list_records(batch.id)
        self._refresh_batch_counts(batch, records)
        batch.review_version += 1
        self._session.flush()
        return self._to_record_item(user_id, record, doc_type)

    def decide_record(
        self,
        user_id: UUID,
        batch_id: UUID,
        record_id: UUID,
        payload: ImportRecordDecisionRequest,
    ) -> ImportRecordReviewItem:
        batch, doc_type, _ = self._get_batch_and_doc_type(user_id, batch_id, for_update=True)
        self._ensure_mutable_batch(batch)
        record = self._repo.get_record(user_id, batch_id, record_id)
        if record is None:
            raise ResourceNotFoundError("Import record not found.")

        if payload.decision == "approved":
            self._validate_approvable(user_id, record, doc_type)

        record.review_decision = payload.decision
        if payload.notes is not None:
            record.review_notes = payload.notes

        batch.review_version += 1
        self._session.flush()
        return self._to_record_item(user_id, record, doc_type)

    def _validate_approvable(
        self, user_id: UUID, record: ImportRecord, doc_type: str | None
    ) -> None:
        status_val, errs = revalidate_record(self._session, user_id, record, doc_type)
        if status_val == "rejected":
            raise InvalidRequestError(
                f"Row {record.source_row_number} has unresolved validation errors: {errs}"
            )
        effective = build_effective_payload(record)
        kind = infer_record_kind(record, effective, doc_type)
        if kind == "transaction" and not effective.get("account_id"):
            raise InvalidRequestError(
                f"Row {record.source_row_number} requires an assigned financial account before approval."
            )

    def bulk_decide(
        self, user_id: UUID, batch_id: UUID, payload: BulkImportDecisionRequest
    ) -> ImportBatchReviewDetail:
        batch, doc_type, _ = self._get_batch_and_doc_type(user_id, batch_id, for_update=True)
        self._ensure_mutable_batch(batch)
        records = self._repo.list_records(batch.id)
        target_ids = set(payload.record_ids) if payload.record_ids else None

        for rec in records:
            if target_ids is not None and rec.id not in target_ids:
                continue
            if payload.only_eligible and target_ids is None and rec.review_decision != "pending":
                continue
            if payload.decision == "excluded":
                rec.review_decision = "excluded"
                if payload.notes is not None:
                    rec.review_notes = payload.notes
            else:
                try:
                    self._validate_approvable(user_id, rec, doc_type)
                    if rec.validation_status == "duplicate" and not rec.duplicate_resolution:
                        continue
                    rec.review_decision = "approved"
                    if payload.notes is not None:
                        rec.review_notes = payload.notes
                except InvalidRequestError:
                    if not payload.only_eligible:
                        raise

        batch.review_version += 1
        self._session.flush()
        return self.get_review_detail(user_id, batch_id)

    def preview_import(self, user_id: UUID, batch_id: UUID) -> ImportPreviewResponse:
        batch, doc_type, _ = self._get_batch_and_doc_type(user_id, batch_id)
        records = self._repo.list_records(batch.id)
        etl_run = self._repo.get_latest_etl_run(user_id, batch.id)

        selected: list[ImportPreviewItem] = []
        excluded: list[ImportPreviewItem] = []
        matched: list[ImportPreviewItem] = []
        unresolved: list[ImportPreviewItem] = []
        blocking_reasons: list[str] = []

        cash_delta = Decimal("0.00")
        income_delta = Decimal("0.00")
        expense_delta = Decimal("0.00")
        investment_delta = Decimal("0.00")
        liability_delta = Decimal("0.00")
        new_txns = 0
        new_snapshots = 0

        for rec in records:
            eff = build_effective_payload(rec)
            kind = infer_record_kind(rec, eff, doc_type)
            amt = _parse_decimal(eff.get("amount"))
            direction = eff.get("direction")
            acc_id = UUID(str(eff["account_id"])) if eff.get("account_id") else None
            desc = str(eff.get("description") or eff.get("description_clean") or f"Row {rec.source_row_number}")

            if rec.review_decision == "excluded":
                excluded.append(
                    ImportPreviewItem(
                        import_record_id=rec.id,
                        source_row_number=rec.source_row_number,
                        action="exclude",
                        target_type=kind,
                        description=desc,
                        amount=str(amt) if amt is not None else None,
                        direction=direction,
                        account_id=acc_id,
                    )
                )
            elif rec.review_decision == "matched_existing":
                matched.append(
                    ImportPreviewItem(
                        import_record_id=rec.id,
                        source_row_number=rec.source_row_number,
                        action="link_existing_evidence",
                        target_type="document_transaction_link",
                        description=desc,
                        amount=str(amt) if amt is not None else None,
                        direction=direction,
                        account_id=acc_id,
                        matched_transaction_id=rec.matched_transaction_id,
                    )
                )
            elif rec.review_decision == "approved":
                try:
                    self._validate_approvable(user_id, rec, doc_type)
                except InvalidRequestError as exc:
                    blocking_reasons.append(str(exc))
                    unresolved.append(
                        ImportPreviewItem(
                            import_record_id=rec.id,
                            source_row_number=rec.source_row_number,
                            action="blocked",
                            target_type=kind,
                            description=desc,
                            amount=str(amt) if amt is not None else None,
                            direction=direction,
                            account_id=acc_id,
                            notes=str(exc),
                        )
                    )
                    continue

                if kind == "transaction" and amt is not None:
                    new_txns += 1
                    txn_type = infer_transaction_type(eff, doc_type)
                    if direction == "credit":
                        cash_delta += amt
                        if txn_type == "income":
                            income_delta += amt
                    else:
                        cash_delta -= amt
                        if txn_type in ("essential_expense", "discretionary_expense", "recurring_commitment"):
                            expense_delta += amt
                        elif txn_type == "debt_repayment":
                            interest = _parse_decimal(eff.get("interest_amount")) or Decimal("0.00")
                            principal = _parse_decimal(eff.get("principal_amount")) or Decimal("0.00")
                            expense_delta += interest
                            liability_delta -= principal
                        elif txn_type == "investment_allocation":
                            investment_delta += amt
                else:
                    new_snapshots += 1

                selected.append(
                    ImportPreviewItem(
                        import_record_id=rec.id,
                        source_row_number=rec.source_row_number,
                        action="create",
                        target_type=kind,
                        description=desc,
                        amount=str(amt) if amt is not None else None,
                        direction=direction,
                        account_id=acc_id,
                    )
                )
            else:
                unresolved.append(
                    ImportPreviewItem(
                        import_record_id=rec.id,
                        source_row_number=rec.source_row_number,
                        action="pending_review",
                        target_type=kind,
                        description=desc,
                        amount=str(amt) if amt is not None else None,
                        direction=direction,
                        account_id=acc_id,
                    )
                )

        if not selected and not matched:
            blocking_reasons.append("No approved or matched records selected for import.")

        return ImportPreviewResponse(
            import_batch_id=batch.id,
            review_version=batch.review_version,
            document_type=doc_type,
            can_approve=len(blocking_reasons) == 0,
            blocking_reasons=blocking_reasons,
            selected_for_import=selected,
            excluded_or_skipped=excluded,
            matched_existing=matched,
            unresolved_records=unresolved,
            expected_financial_impact={
                "created_transactions_count": new_txns,
                "created_snapshots_or_evidence_count": new_snapshots,
                "linked_evidence_count": len(matched),
                "cash_delta": str(round_money(cash_delta)),
                "income_delta": str(round_money(income_delta)),
                "expense_delta": str(round_money(expense_delta)),
                "investment_delta": str(round_money(investment_delta)),
                "liability_delta": str(round_money(liability_delta)),
                "net_worth_delta": str(round_money(cash_delta + investment_delta - liability_delta)),
            },
            remaining_reconciliation_differences=etl_run.reconciliation_results if etl_run else {},
        )

    def approve_import(
        self, user_id: UUID, batch_id: UUID, payload: ImportApprovalRequest
    ) -> ImportApprovalResponse:
        if payload.idempotency_key:
            existing_audit = self._repo.get_audit_by_idempotency(user_id, payload.idempotency_key)
            if existing_audit is not None:
                batch_now = self._repo.get_batch(user_id, batch_id)
                return ImportApprovalResponse(
                    import_batch_id=existing_audit.import_batch_id,
                    audit_id=existing_audit.id,
                    processing_status=batch_now.processing_status if batch_now else "completed",
                    review_version=existing_audit.review_version,
                    created_records_count=int(
                        existing_audit.actual_impact.get("created_records_count", 0)
                    ),
                    linked_evidence_count=int(
                        existing_audit.actual_impact.get("linked_evidence_count", 0)
                    ),
                    expected_impact=existing_audit.expected_impact,
                    actual_impact=existing_audit.actual_impact,
                    verification_status=existing_audit.verification_status,
                    verification_report=existing_audit.verification_report,
                    approved_at=existing_audit.created_at,
                )

        batch, doc_type, _ = self._get_batch_and_doc_type(user_id, batch_id, for_update=True)
        if batch.processing_status in ("completed", "importing", "reversed"):
            raise AppException(
                code="BATCH_ALREADY_PROCESSED",
                message=f"Import batch is already in status '{batch.processing_status}'.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if batch.review_version != payload.expected_review_version:
            raise AppException(
                code="STALE_REVIEW_VERSION",
                message=(
                    f"Batch review_version is {batch.review_version}, expected "
                    f"{payload.expected_review_version}. Generate a fresh preview before approving."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )

        preview = self.preview_import(user_id, batch.id)
        if not preview.can_approve:
            raise InvalidRequestError("; ".join(preview.blocking_reasons))

        intel = IntelligenceService(self._session)
        pre_pos = intel._compute_position_totals(user_id)
        batch.processing_status = "importing"
        self._session.flush()

        records = self._repo.list_records(batch.id)
        created_count = 0
        linked_count = 0

        for rec in records:
            if rec.review_decision == "matched_existing":
                if rec.matched_transaction_id is not None and batch.document_id is not None:
                    existing_link = self._session.scalar(
                        select(DocumentTransactionLink).where(
                            DocumentTransactionLink.document_id == batch.document_id,
                            DocumentTransactionLink.transaction_id == rec.matched_transaction_id,
                        )
                    )
                    if existing_link is None:
                        link = DocumentTransactionLink(
                            user_id=user_id,
                            document_id=batch.document_id,
                            transaction_id=rec.matched_transaction_id,
                        )
                        self._session.add(link)
                        self._session.flush()
                        self._session.add(
                            ImportAppliedRecord(
                                user_id=user_id,
                                import_batch_id=batch.id,
                                import_record_id=rec.id,
                                document_id=batch.document_id,
                                action_type="linked_evidence",
                                target_table="document_transaction_links",
                                target_record_id=link.id,
                                snapshot_payload={"transaction_id": str(rec.matched_transaction_id)},
                            )
                        )
                    rec.loaded_record_type = "document_evidence"
                    rec.loaded_record_id = rec.matched_transaction_id
                    linked_count += 1
                continue

            if rec.review_decision != "approved":
                continue

            eff = build_effective_payload(rec)
            kind = infer_record_kind(rec, eff, doc_type)

            if kind == "transaction":
                txn = self._create_transaction_from_record(user_id, batch, rec, eff, doc_type)
                rec.review_decision = "loaded"
                rec.loaded_record_type = "transaction"
                rec.loaded_record_id = txn.id
                created_count += 1
            elif kind == "balance_snapshot" and eff.get("account_id"):
                snap = self._create_account_snapshot(user_id, batch, rec, eff)
                rec.review_decision = "loaded"
                rec.loaded_record_type = "account_balance_snapshot"
                rec.loaded_record_id = snap.id
                created_count += 1
            elif kind == "investment_holding" and eff.get("target_asset_id"):
                val = self._create_asset_valuation(user_id, batch, rec, eff)
                rec.review_decision = "loaded"
                rec.loaded_record_type = "asset_valuation"
                rec.loaded_record_id = val.id
                created_count += 1
            elif kind == "loan_balance" and eff.get("target_liability_id"):
                liab_snap = self._create_liability_snapshot(user_id, batch, rec, eff)
                rec.review_decision = "loaded"
                rec.loaded_record_type = "liability_balance_snapshot"
                rec.loaded_record_id = liab_snap.id
                created_count += 1
            elif kind in ("tax_evidence", "payslip_evidence"):
                if eff.get("target_income_source_id") and batch.document_id is not None:
                    inc_id = UUID(str(eff["target_income_source_id"]))
                    inc = self._session.scalar(
                        select(IncomeSource).where(
                            IncomeSource.id == inc_id, IncomeSource.user_id == user_id
                        )
                    )
                    if inc is not None:
                        link = DocumentIncomeSourceLink(
                            user_id=user_id,
                            document_id=batch.document_id,
                            income_source_id=inc.id,
                        )
                        self._session.add(link)
                        self._session.flush()
                        self._session.add(
                            ImportAppliedRecord(
                                user_id=user_id,
                                import_batch_id=batch.id,
                                import_record_id=rec.id,
                                document_id=batch.document_id,
                                action_type="linked_evidence",
                                target_table="document_income_source_links",
                                target_record_id=link.id,
                                snapshot_payload={"income_source_id": str(inc.id)},
                            )
                        )
                rec.review_decision = "loaded"
                rec.loaded_record_type = kind
                linked_count += 1

        now_utc = datetime.now(UTC)
        has_pending = any(r.review_decision == "pending" for r in records)
        batch.processing_status = "partially_completed" if has_pending else "completed"
        batch.approved_at = now_utc
        batch.approved_by_user_id = user_id
        batch.completed_at = now_utc
        batch.approval_idempotency_key = payload.idempotency_key
        self._session.flush()

        post_pos = intel._compute_position_totals(user_id)
        actual_cash_delta = round_money(
            Decimal(str(post_pos["available_cash"])) - Decimal(str(pre_pos["available_cash"]))
        )
        actual_nw_delta = round_money(
            Decimal(str(post_pos["net_worth"])) - Decimal(str(pre_pos["net_worth"]))
        )
        actual_impact = {
            "created_records_count": created_count,
            "linked_evidence_count": linked_count,
            "cash_delta": str(actual_cash_delta),
            "net_worth_delta": str(actual_nw_delta),
            "post_total_assets": str(post_pos["total_assets"]),
            "post_total_liabilities": str(post_pos["total_liabilities"]),
            "post_net_worth": str(post_pos["net_worth"]),
        }

        expected_cash = Decimal(str(preview.expected_financial_impact["cash_delta"]))
        cash_diff = abs(actual_cash_delta - expected_cash)
        ver_status = "verified" if cash_diff <= Decimal("0.01") else "discrepancy_detected"
        ver_report = {
            "expected_cash_delta": str(expected_cash),
            "actual_cash_delta": str(actual_cash_delta),
            "cash_discrepancy": str(round_money(actual_cash_delta - expected_cash)),
            "pre_net_worth": str(pre_pos["net_worth"]),
            "post_net_worth": str(post_pos["net_worth"]),
        }

        audit = ImportApprovalAudit(
            user_id=user_id,
            import_batch_id=batch.id,
            review_version=batch.review_version,
            idempotency_key=payload.idempotency_key,
            action="approved",
            preview_payload=preview.model_dump(mode="json"),
            expected_impact=preview.expected_financial_impact,
            actual_impact=actual_impact,
            verification_status=ver_status,
            verification_report=ver_report,
        )
        self._session.add(audit)
        self._session.flush()

        return ImportApprovalResponse(
            import_batch_id=batch.id,
            audit_id=audit.id,
            processing_status=batch.processing_status,
            review_version=batch.review_version,
            created_records_count=created_count,
            linked_evidence_count=linked_count,
            expected_impact=preview.expected_financial_impact,
            actual_impact=actual_impact,
            verification_status=ver_status,
            verification_report=ver_report,
            approved_at=now_utc,
        )

    def _create_transaction_from_record(
        self,
        user_id: UUID,
        batch: ImportBatch,
        rec: ImportRecord,
        eff: dict[str, Any],
        doc_type: str | None,
    ) -> Transaction:
        account_id = UUID(str(eff["account_id"]))
        txn_date = _parse_date(eff.get("transaction_date"))
        amount = _parse_decimal(eff.get("amount"))
        direction = str(eff.get("direction"))
        txn_type = infer_transaction_type(eff, doc_type)
        if txn_date is None or amount is None:
            raise InvalidRequestError(f"Row {rec.source_row_number} missing date or amount.")

        principal = _parse_decimal(eff.get("principal_amount"))
        interest = _parse_decimal(eff.get("interest_amount"))
        cat_id = UUID(str(eff["category_id"])) if eff.get("category_id") else None
        desc = str(eff.get("description") or eff.get("description_clean") or "Imported transaction")[:255]
        ext_ref = str(eff["external_reference"])[:160] if eff.get("external_reference") else None

        txn = Transaction(
            user_id=user_id,
            account_id=account_id,
            category_id=cat_id,
            transaction_date=txn_date,
            description=desc,
            amount=amount,
            direction=direction,
            transaction_type=txn_type,
            principal_amount=principal,
            interest_amount=interest,
            external_reference=ext_ref,
            source_id=batch.source_id,
            import_id=batch.id,
            document_id=batch.document_id,
            transaction_fingerprint=rec.record_fingerprint,
            idempotency_key=f"import:{batch.id}:rec:{rec.id}",
            provenance="imported",
            verification_status="verified",
            notes=rec.review_notes,
        )
        self._session.add(txn)
        self._session.flush()

        self._session.add(
            ImportAppliedRecord(
                user_id=user_id,
                import_batch_id=batch.id,
                import_record_id=rec.id,
                document_id=batch.document_id,
                action_type="created",
                target_table="transactions",
                target_record_id=txn.id,
                snapshot_payload={
                    "account_id": str(account_id),
                    "amount": str(amount),
                    "direction": direction,
                    "transaction_date": txn_date.isoformat(),
                },
            )
        )

        if batch.document_id is not None:
            link = DocumentTransactionLink(
                user_id=user_id,
                document_id=batch.document_id,
                transaction_id=txn.id,
            )
            self._session.add(link)
            self._session.flush()
            self._session.add(
                ImportAppliedRecord(
                    user_id=user_id,
                    import_batch_id=batch.id,
                    import_record_id=rec.id,
                    document_id=batch.document_id,
                    action_type="created",
                    target_table="document_transaction_links",
                    target_record_id=link.id,
                    snapshot_payload={"transaction_id": str(txn.id)},
                )
            )
        return txn

    def _create_account_snapshot(
        self,
        user_id: UUID,
        batch: ImportBatch,
        rec: ImportRecord,
        eff: dict[str, Any],
    ) -> AccountBalanceSnapshot:
        account_id = UUID(str(eff["account_id"]))
        bal_date = _parse_date(eff.get("transaction_date") or eff.get("balance_date"))
        bal_val = _parse_decimal(eff.get("running_balance") or eff.get("balance") or eff.get("amount"))
        if bal_date is None or bal_val is None:
            raise InvalidRequestError(f"Row {rec.source_row_number} missing balance snapshot date or amount.")
        snap = AccountBalanceSnapshot(
            user_id=user_id,
            account_id=account_id,
            balance=bal_val,
            balance_date=bal_date,
            document_id=batch.document_id,
            provenance="imported",
        )
        self._session.add(snap)
        self._session.flush()
        self._session.add(
            ImportAppliedRecord(
                user_id=user_id,
                import_batch_id=batch.id,
                import_record_id=rec.id,
                document_id=batch.document_id,
                action_type="created",
                target_table="account_balance_snapshots",
                target_record_id=snap.id,
                snapshot_payload={"account_id": str(account_id), "balance": str(bal_val)},
            )
        )
        return snap

    def _create_asset_valuation(
        self,
        user_id: UUID,
        batch: ImportBatch,
        rec: ImportRecord,
        eff: dict[str, Any],
    ) -> AssetValuation:
        asset_id = UUID(str(eff["target_asset_id"]))
        asset = self._session.scalar(
            select(Asset).where(Asset.id == asset_id, Asset.user_id == user_id)
        )
        if asset is None:
            raise ResourceNotFoundError("Target asset not found.")
        val_date = _parse_date(eff.get("transaction_date") or eff.get("valuation_date"))
        val_amt = _parse_decimal(eff.get("amount") or eff.get("estimated_value"))
        if val_date is None or val_amt is None:
            raise InvalidRequestError(f"Row {rec.source_row_number} missing valuation date or value.")
        val = AssetValuation(
            user_id=user_id,
            asset_id=asset.id,
            estimated_value=val_amt,
            valuation_date=val_date,
            document_id=batch.document_id,
            provenance="imported",
        )
        self._session.add(val)
        self._session.flush()
        self._session.add(
            ImportAppliedRecord(
                user_id=user_id,
                import_batch_id=batch.id,
                import_record_id=rec.id,
                document_id=batch.document_id,
                action_type="created",
                target_table="asset_valuations",
                target_record_id=val.id,
                snapshot_payload={"asset_id": str(asset.id), "estimated_value": str(val_amt)},
            )
        )
        if batch.document_id is not None:
            self._session.add(
                DocumentAssetLink(user_id=user_id, document_id=batch.document_id, asset_id=asset.id)
            )
        return val

    def _create_liability_snapshot(
        self,
        user_id: UUID,
        batch: ImportBatch,
        rec: ImportRecord,
        eff: dict[str, Any],
    ) -> LiabilityBalanceSnapshot:
        liab_id = UUID(str(eff["target_liability_id"]))
        liab = self._session.scalar(
            select(Liability).where(Liability.id == liab_id, Liability.user_id == user_id)
        )
        if liab is None:
            raise ResourceNotFoundError("Target liability not found.")
        bal_date = _parse_date(eff.get("transaction_date") or eff.get("balance_date"))
        bal_amt = _parse_decimal(eff.get("amount") or eff.get("outstanding_principal"))
        if bal_date is None or bal_amt is None:
            raise InvalidRequestError(f"Row {rec.source_row_number} missing liability balance date or value.")
        snap = LiabilityBalanceSnapshot(
            user_id=user_id,
            liability_id=liab.id,
            outstanding_principal=bal_amt,
            balance_date=bal_date,
            document_id=batch.document_id,
            provenance="imported",
        )
        self._session.add(snap)
        self._session.flush()
        self._session.add(
            ImportAppliedRecord(
                user_id=user_id,
                import_batch_id=batch.id,
                import_record_id=rec.id,
                document_id=batch.document_id,
                action_type="created",
                target_table="liability_balance_snapshots",
                target_record_id=snap.id,
                snapshot_payload={"liability_id": str(liab.id), "outstanding_principal": str(bal_amt)},
            )
        )
        if batch.document_id is not None:
            self._session.add(
                DocumentLiabilityLink(user_id=user_id, document_id=batch.document_id, liability_id=liab.id)
            )
        return snap

    def reverse_import(
        self, user_id: UUID, batch_id: UUID, payload: ImportReversalRequest
    ) -> ImportReversalResponse:
        batch, _, _ = self._get_batch_and_doc_type(user_id, batch_id, for_update=True)
        if batch.processing_status not in ("completed", "partially_completed"):
            raise AppException(
                code="BATCH_NOT_REVERSIBLE",
                message=f"Import batch in status '{batch.processing_status}' cannot be reversed.",
                status_code=status.HTTP_409_CONFLICT,
            )

        applied = self._repo.list_active_applied_records(user_id, batch.id)
        if not applied:
            raise InvalidRequestError("No active applied records found for this import batch.")

        # Conflict check: block reversal if any created transaction was subsequently modified or archived
        for item in applied:
            if item.action_type == "created" and item.target_table == "transactions":
                txn = self._session.get(Transaction, item.target_record_id)
                if txn is None or txn.archived_at is not None:
                    raise AppException(
                        code="REVERSAL_CONFLICT",
                        message=f"Transaction {item.target_record_id} was archived or deleted after import.",
                        status_code=status.HTTP_409_CONFLICT,
                    )
                if txn.verification_status == "corrected" or (
                    txn.updated_at - txn.created_at > timedelta(seconds=1)
                ):
                    raise AppException(
                        code="REVERSAL_CONFLICT",
                        message=f"Transaction {item.target_record_id} was edited after import; manual resolution required.",
                        status_code=status.HTTP_409_CONFLICT,
                    )

        now_utc = datetime.now(UTC)
        reversed_count = 0
        unlinked_count = 0

        # Delete links first, then created financial records
        ordered = sorted(
            applied,
            key=lambda x: 0 if "links" in x.target_table else 1,
        )
        for item in ordered:
            if item.target_table == "document_transaction_links":
                obj = self._session.get(DocumentTransactionLink, item.target_record_id)
                if obj is not None:
                    self._session.delete(obj)
                if item.action_type == "linked_evidence":
                    unlinked_count += 1
            elif item.target_table == "document_income_source_links":
                obj = self._session.get(DocumentIncomeSourceLink, item.target_record_id)
                if obj is not None:
                    self._session.delete(obj)
                unlinked_count += 1
            elif item.action_type == "created" and item.target_table == "transactions":
                txn = self._session.get(Transaction, item.target_record_id)
                if txn is not None:
                    self._session.delete(txn)
                    reversed_count += 1
            elif item.action_type == "created" and item.target_table == "account_balance_snapshots":
                snap = self._session.get(AccountBalanceSnapshot, item.target_record_id)
                if snap is not None:
                    self._session.delete(snap)
                    reversed_count += 1
            elif item.action_type == "created" and item.target_table == "asset_valuations":
                val = self._session.get(AssetValuation, item.target_record_id)
                if val is not None:
                    self._session.delete(val)
                    reversed_count += 1
            elif item.action_type == "created" and item.target_table == "liability_balance_snapshots":
                lsnap = self._session.get(LiabilityBalanceSnapshot, item.target_record_id)
                if lsnap is not None:
                    self._session.delete(lsnap)
                    reversed_count += 1
            item.reversed_at = now_utc

        records = self._repo.list_records(batch.id)
        for rec in records:
            if rec.review_decision in ("loaded", "matched_existing"):
                rec.review_decision = "reversed"

        batch.processing_status = "reversed"
        batch.reversed_at = now_utc
        batch.reversed_by_user_id = user_id
        batch.review_version += 1
        self._session.flush()

        post_pos = IntelligenceService(self._session)._compute_position_totals(user_id)
        audit = ImportApprovalAudit(
            user_id=user_id,
            import_batch_id=batch.id,
            review_version=batch.review_version,
            idempotency_key=f"reverse:{batch.id}:{uuid4()}",
            action="reversed",
            preview_payload={"reason": payload.reason},
            expected_impact={},
            actual_impact={
                "reversed_records_count": reversed_count,
                "unlinked_evidence_count": unlinked_count,
                "post_net_worth": str(post_pos["net_worth"]),
            },
            verification_status="not_applicable",
            verification_report={"reason": payload.reason},
        )
        self._session.add(audit)
        self._session.flush()

        return ImportReversalResponse(
            import_batch_id=batch.id,
            audit_id=audit.id,
            processing_status=batch.processing_status,
            reversed_records_count=reversed_count,
            unlinked_evidence_count=unlinked_count,
            reversed_at=now_utc,
        )

    def list_audits(self, user_id: UUID, batch_id: UUID) -> list[ImportAuditEntryResponse]:
        self._get_batch_and_doc_type(user_id, batch_id)
        return [
            ImportAuditEntryResponse.model_validate(a)
            for a in self._repo.list_audits(user_id, batch_id)
        ]

    def list_applied(self, user_id: UUID, batch_id: UUID) -> list[ImportAppliedRecordResponse]:
        self._get_batch_and_doc_type(user_id, batch_id)
        rows = list(
            self._session.scalars(
                select(ImportAppliedRecord)
                .where(
                    ImportAppliedRecord.user_id == user_id,
                    ImportAppliedRecord.import_batch_id == batch_id,
                )
                .order_by(ImportAppliedRecord.created_at.asc())
            )
        )
        return [ImportAppliedRecordResponse.model_validate(r) for r in rows]
