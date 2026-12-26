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
from app.modules.extraction.utils.headers import map_headers
from app.modules.extraction.utils.text import clean_text

CC_ALIASES: dict[str, set[str]] = {
    "transaction_date": {"date", "txn date", "transaction date"},
    "description": {"description", "merchant", "merchant description", "particulars"},
    "amount": {"amount", "txn amount", "transaction amount"},
    "dr_cr": {"dr/cr", "cr/dr", "type", "indicator"},
}


class CreditCardStatementParser(BaseFinancialParser):
    parser_profile = "credit_card_statement_generic_v1"
    parser_version = "1.0.0"

    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        full_text = "\n".join(text for _, text in raw.pages_text)
        metadata: dict[str, Any] = {"currency": "INR"}
        for line in full_text.splitlines():
            low = line.lower()
            if "total amount due" in low and ":" in line:
                amt = parse_financial_amount(line.split(":", 1)[1])
                if amt.amount_str:
                    metadata["total_amount_due"] = amt.amount_str
            elif "minimum amount due" in low and ":" in line:
                amt = parse_financial_amount(line.split(":", 1)[1])
                if amt.amount_str:
                    metadata["minimum_amount_due"] = amt.amount_str
            elif "due date" in low and ":" in line:
                dt = parse_financial_date(line.split(":", 1)[1])
                if dt.iso_date:
                    metadata["payment_due_date"] = dt.iso_date

        records: list[ParsedRecordItem] = []
        warnings = list(raw.warnings)
        unmapped_set: set[str] = set()

        for table in raw.tables:
            col_map, unmapped = map_headers(table.headers, CC_ALIASES)
            unmapped_set.update(unmapped)
            if "transaction_date" not in col_map or "description" not in col_map:
                continue
            for row in table.rows:
                raw_dict = {
                    (table.headers[i] if i < len(table.headers) else f"col_{i}"): val
                    for i, val in enumerate(row.cells)
                }
                d_res = parse_financial_date(
                    row.cells[col_map["transaction_date"]]
                    if col_map["transaction_date"] < len(row.cells)
                    else None
                )
                desc = clean_text(
                    row.cells[col_map["description"]]
                    if col_map["description"] < len(row.cells)
                    else ""
                )
                a_res = (
                    parse_financial_amount(row.cells[col_map["amount"]])
                    if "amount" in col_map and col_map["amount"] < len(row.cells)
                    else None
                )
                ind_raw = (
                    clean_text(row.cells[col_map["dr_cr"]]).lower()
                    if "dr_cr" in col_map and col_map["dr_cr"] < len(row.cells)
                    else ""
                )
                subtype = "purchase"
                low_desc = desc.lower()
                if (
                    "payment" in low_desc
                    or "repayment" in low_desc
                    or (a_res and a_res.cr_dr == "CR")
                    or "cr" in ind_raw
                ):
                    subtype = "repayment_or_refund"
                elif "interest" in low_desc or "finance charge" in low_desc:
                    subtype = "interest_charge"
                elif "fee" in low_desc or "gst" in low_desc:
                    subtype = "fee"

                missing: list[str] = []
                row_warnings: list[str] = []
                if not d_res.iso_date:
                    missing.append("transaction_date")
                if d_res.warning:
                    row_warnings.append(d_res.warning)
                if not a_res or not a_res.amount_str:
                    missing.append("amount")
                score, q_status = compute_quality_score(
                    missing_required_count=len(missing),
                    warning_count=len(row_warnings),
                )
                records.append(
                    ParsedRecordItem(
                        record_type="credit_card_transaction_candidate",
                        raw_values=raw_dict,
                        candidate_values={
                            "transaction_date": d_res.iso_date,
                            "merchant_description": desc or None,
                            "amount": a_res.amount_str if a_res else None,
                            "entry_subtype": subtype,
                            "currency": "INR",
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

        status = (
            "unsupported_layout"
            if not records
            else "review_required"
            if any(r.review_required for r in records)
            else "extracted"
        )
        return ParsedDocumentOutput(
            parser_profile=self.parser_profile,
            parser_version=self.parser_version,
            extraction_status=status,
            document_metadata=metadata,
            records=records,
            warnings=warnings,
            unmapped_fields=sorted(unmapped_set),
        )
