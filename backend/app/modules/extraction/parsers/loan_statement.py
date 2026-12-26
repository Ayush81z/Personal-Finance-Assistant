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

LOAN_ALIASES: dict[str, set[str]] = {
    "repayment_date": {"date", "repayment date", "emi date", "due date"},
    "emi_amount": {"emi", "emi amount", "installment", "total payment"},
    "principal_component": {"principal", "principal component", "principal paid"},
    "interest_component": {"interest", "interest component", "interest paid"},
    "outstanding_principal": {
        "outstanding",
        "outstanding principal",
        "closing principal",
        "balance",
    },
}


class LoanStatementParser(BaseFinancialParser):
    parser_profile = "loan_statement_generic_v1"
    parser_version = "1.0.0"

    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        full_text = "\n".join(text for _, text in raw.pages_text)
        metadata: dict[str, Any] = {"currency": "INR"}
        for line in full_text.splitlines():
            low = line.lower()
            if "lender" in low and ":" in line:
                metadata["lender"] = line.split(":", 1)[1].strip()
            elif "interest rate" in low and ":" in line:
                metadata["interest_rate"] = line.split(":", 1)[1].strip()
            elif "outstanding principal" in low and ":" in line:
                amt = parse_financial_amount(line.split(":", 1)[1])
                if amt.amount_str:
                    metadata["outstanding_principal"] = amt.amount_str

        records: list[ParsedRecordItem] = []
        warnings = list(raw.warnings)
        unmapped_set: set[str] = set()

        for table in raw.tables:
            col_map, unmapped = map_headers(table.headers, LOAN_ALIASES)
            unmapped_set.update(unmapped)
            if "repayment_date" not in col_map:
                continue
            for row in table.rows:
                raw_dict = {
                    (table.headers[i] if i < len(table.headers) else f"col_{i}"): val
                    for i, val in enumerate(row.cells)
                }
                d_res = parse_financial_date(
                    row.cells[col_map["repayment_date"]]
                    if col_map["repayment_date"] < len(row.cells)
                    else None
                )
                emi = (
                    parse_financial_amount(row.cells[col_map["emi_amount"]])
                    if "emi_amount" in col_map and col_map["emi_amount"] < len(row.cells)
                    else None
                )
                prin = (
                    parse_financial_amount(row.cells[col_map["principal_component"]])
                    if "principal_component" in col_map
                    and col_map["principal_component"] < len(row.cells)
                    else None
                )
                intr = (
                    parse_financial_amount(row.cells[col_map["interest_component"]])
                    if "interest_component" in col_map
                    and col_map["interest_component"] < len(row.cells)
                    else None
                )
                out = (
                    parse_financial_amount(row.cells[col_map["outstanding_principal"]])
                    if "outstanding_principal" in col_map
                    and col_map["outstanding_principal"] < len(row.cells)
                    else None
                )

                missing: list[str] = []
                row_warnings: list[str] = []
                if not d_res.iso_date:
                    missing.append("repayment_date")
                if not prin or not prin.amount_str:
                    row_warnings.append(
                        "Principal component missing; EMI not assumed to be 100% principal."
                    )
                score, q_status = compute_quality_score(
                    missing_required_count=len(missing),
                    warning_count=len(row_warnings),
                )
                records.append(
                    ParsedRecordItem(
                        record_type="loan_repayment_candidate",
                        raw_values=raw_dict,
                        candidate_values={
                            "repayment_date": d_res.iso_date,
                            "emi_amount": emi.amount_str if emi else None,
                            "principal_component": prin.amount_str if prin else None,
                            "interest_component": intr.amount_str if intr else None,
                            "outstanding_principal": out.amount_str if out else None,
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
