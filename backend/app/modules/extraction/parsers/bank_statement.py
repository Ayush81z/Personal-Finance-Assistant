import re
from typing import Any

from app.modules.extraction.extractors.base import RawExtractionOutput
from app.modules.extraction.parsers.base import (
    BaseFinancialParser,
    ParsedDocumentOutput,
    ParsedRecordItem,
    compute_quality_score,
)
from app.modules.extraction.utils.amounts import parse_financial_amount
from app.modules.extraction.utils.dates import parse_financial_date
from app.modules.extraction.utils.headers import BANK_HEADER_ALIASES, map_headers, normalise_header
from app.modules.extraction.utils.text import clean_text, mask_sensitive_identifier

_LINE_TXN_RE = re.compile(
    r"^(\d{2}[/-]\d{2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\s+(.+?)\s+([₹RsINR\d,.\-()]+(?:\s*(?:CR|DR))?)(?:\s+([₹RsINR\d,.\-()]+))?$",
    re.IGNORECASE,
)


class BankStatementParser(BaseFinancialParser):
    parser_profile = "bank_statement_generic_v1"
    parser_version = "1.0.0"

    def _extract_metadata(self, full_text: str) -> dict[str, Any]:
        meta: dict[str, Any] = {"currency": "INR"}
        for line in full_text.splitlines():
            low = line.lower()
            if "bank" in low and "bank_name" not in meta and len(line.strip()) < 80:
                meta["bank_name"] = clean_text(line)
            if (
                "account" in low
                and ("no" in low or "number" in low)
                and "masked_account_number" not in meta
            ):
                m = re.search(r"([A-Za-z0-9*•X-]{4,24})$", line.strip())
                if m:
                    meta["masked_account_number"] = mask_sensitive_identifier(m.group(1))
            if "opening balance" in low and "opening_balance" not in meta:
                m = re.search(r"([₹RsINR\d,.\-()]+(?:\s*(?:CR|DR))?)$", line.strip(), re.IGNORECASE)
                if m:
                    parsed = parse_financial_amount(m.group(1))
                    if parsed.amount_str:
                        meta["opening_balance"] = parsed.amount_str
            if "closing balance" in low and "closing_balance" not in meta:
                m = re.search(r"([₹RsINR\d,.\-()]+(?:\s*(?:CR|DR))?)$", line.strip(), re.IGNORECASE)
                if m:
                    parsed = parse_financial_amount(m.group(1))
                    if parsed.amount_str:
                        meta["closing_balance"] = parsed.amount_str
        return meta

    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        full_text = "\n".join(text for _, text in raw.pages_text)
        metadata = self._extract_metadata(full_text)
        records: list[ParsedRecordItem] = []
        warnings = list(raw.warnings)
        unmapped_set: set[str] = set()

        for table in raw.tables:
            col_map, unmapped = map_headers(table.headers, BANK_HEADER_ALIASES)
            unmapped_set.update(unmapped)
            if "transaction_date" not in col_map and "description" not in col_map:
                continue

            for row in table.rows:
                # Skip repeated header rows inside multi-page tables
                first_cell = normalise_header(row.cells[0] if row.cells else "")
                if first_cell in BANK_HEADER_ALIASES["transaction_date"]:
                    continue

                raw_dict = {
                    (
                        table.headers[i]
                        if i < len(table.headers) and table.headers[i]
                        else f"col_{i}"
                    ): val
                    for i, val in enumerate(row.cells)
                }

                date_raw = (
                    row.cells[col_map["transaction_date"]]
                    if "transaction_date" in col_map
                    and col_map["transaction_date"] < len(row.cells)
                    else None
                )
                desc_raw = (
                    row.cells[col_map["description"]]
                    if "description" in col_map and col_map["description"] < len(row.cells)
                    else None
                )

                # Multi-line continuation row (empty date, non-empty description, no amounts)
                if (not date_raw or not date_raw.strip()) and desc_raw and records:
                    prev = records[-1]
                    prev.candidate_values["description"] = clean_text(
                        f"{prev.candidate_values.get('description', '')} {desc_raw}"
                    )
                    prev.raw_values["_continuation_rows"] = [
                        *prev.raw_values.get("_continuation_rows", []),
                        raw_dict,
                    ]
                    continue

                row_warnings: list[str] = []
                missing: list[str] = []

                parsed_date = parse_financial_date(date_raw)
                if parsed_date.warning:
                    row_warnings.append(parsed_date.warning)
                if not parsed_date.iso_date:
                    missing.append("transaction_date")

                desc_clean = clean_text(desc_raw)
                if not desc_clean:
                    missing.append("description")

                debit_val: str | None = None
                credit_val: str | None = None
                if "debit" in col_map and col_map["debit"] < len(row.cells):
                    p_deb = parse_financial_amount(row.cells[col_map["debit"]])
                    if p_deb.warning:
                        row_warnings.append(p_deb.warning)
                    debit_val = p_deb.amount_str
                if "credit" in col_map and col_map["credit"] < len(row.cells):
                    p_cred = parse_financial_amount(row.cells[col_map["credit"]])
                    if p_cred.warning:
                        row_warnings.append(p_cred.warning)
                    credit_val = p_cred.amount_str
                if (
                    debit_val is None
                    and credit_val is None
                    and "amount" in col_map
                    and col_map["amount"] < len(row.cells)
                ):
                    p_amt = parse_financial_amount(row.cells[col_map["amount"]])
                    if p_amt.warning:
                        row_warnings.append(p_amt.warning)
                    hint = p_amt.cr_dr
                    if not hint and "dr_cr" in col_map and col_map["dr_cr"] < len(row.cells):
                        dc = clean_text(row.cells[col_map["dr_cr"]]).upper()
                        if "CR" in dc:
                            hint = "CR"
                        elif "DR" in dc:
                            hint = "DR"
                    if p_amt.amount_str:
                        if hint == "CR":
                            credit_val = p_amt.amount_str
                        elif hint == "DR":
                            debit_val = p_amt.amount_str
                        else:
                            row_warnings.append("Amount direction (CR/DR) is ambiguous.")

                if debit_val is None and credit_val is None:
                    missing.append("amount")

                balance_val: str | None = None
                if "balance" in col_map and col_map["balance"] < len(row.cells):
                    p_bal = parse_financial_amount(row.cells[col_map["balance"]])
                    if p_bal.warning:
                        row_warnings.append(p_bal.warning)
                    balance_val = p_bal.amount_str

                ref_val = (
                    clean_text(row.cells[col_map["reference"]])
                    if "reference" in col_map and col_map["reference"] < len(row.cells)
                    else None
                ) or None

                if row.has_missing_cached_formula:
                    row_warnings.append("Contains spreadsheet formula without cached value.")

                score, q_status = compute_quality_score(
                    missing_required_count=len(missing),
                    warning_count=len(row_warnings),
                    ocr_confidence=row.ocr_confidence,
                )

                records.append(
                    ParsedRecordItem(
                        record_type="bank_transaction_candidate",
                        raw_values=raw_dict,
                        candidate_values={
                            "transaction_date": parsed_date.iso_date,
                            "description": desc_clean or None,
                            "reference": ref_val,
                            "debit_amount": debit_val,
                            "credit_amount": credit_val,
                            "running_balance": balance_val,
                            "currency": metadata.get("currency", "INR"),
                        },
                        source_page=row.source_page,
                        source_row=row.source_row,
                        source_sheet=row.source_sheet,
                        missing_fields=missing,
                        warnings=row_warnings,
                        review_required=(q_status == "review_required"),
                        quality_score=score,
                        quality_status=q_status,
                    )
                )

        # Fallback to text-line parsing for OCR or table-less PDFs
        if not records and full_text.strip():
            ocr_conf = raw.ocr_confidences[0] if raw.ocr_confidences else None
            for page_num, page_text in raw.pages_text:
                for line_idx, line in enumerate(page_text.splitlines(), start=1):
                    m = _LINE_TXN_RE.match(line.strip())
                    if not m:
                        continue
                    d_res = parse_financial_date(m.group(1))
                    a_res = parse_financial_amount(m.group(3))
                    b_res = parse_financial_amount(m.group(4)) if m.group(4) else None
                    row_warnings: list[str] = []
                    missing: list[str] = []
                    if d_res.warning:
                        row_warnings.append(d_res.warning)
                    if not d_res.iso_date:
                        missing.append("transaction_date")
                    if not a_res.amount_str:
                        missing.append("amount")
                    elif not a_res.cr_dr:
                        row_warnings.append("Amount direction (CR/DR) is ambiguous.")
                    score, q_status = compute_quality_score(
                        missing_required_count=len(missing),
                        warning_count=len(row_warnings),
                        ocr_confidence=ocr_conf,
                    )
                    records.append(
                        ParsedRecordItem(
                            record_type="bank_transaction_candidate",
                            raw_values={"raw_line": line.strip()},
                            candidate_values={
                                "transaction_date": d_res.iso_date,
                                "description": clean_text(m.group(2)),
                                "debit_amount": a_res.amount_str if a_res.cr_dr == "DR" else None,
                                "credit_amount": a_res.amount_str if a_res.cr_dr == "CR" else None,
                                "running_balance": b_res.amount_str if b_res else None,
                                "currency": metadata.get("currency", "INR"),
                            },
                            source_page=page_num,
                            source_row=line_idx,
                            missing_fields=missing,
                            warnings=row_warnings,
                            review_required=(q_status == "review_required"),
                            quality_score=score,
                            quality_status=q_status,
                        )
                    )

        if not records:
            warnings.append("No structured bank transactions matched supported statement layouts.")
            status = "unsupported_layout"
        elif any(r.review_required for r in records):
            status = "review_required"
        elif warnings:
            status = "partially_extracted"
        else:
            status = "extracted"

        return ParsedDocumentOutput(
            parser_profile=self.parser_profile,
            parser_version=self.parser_version,
            extraction_status=status,
            document_metadata=metadata,
            records=records,
            warnings=warnings,
            unmapped_fields=sorted(unmapped_set),
        )
