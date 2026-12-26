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

INVESTMENT_ALIASES: dict[str, set[str]] = {
    "scheme_name": {"scheme", "scheme name", "instrument", "security", "fund name"},
    "isin": {"isin", "isin code"},
    "transaction_date": {"date", "txn date", "transaction date", "valuation date"},
    "transaction_type": {"type", "transaction type", "txn type"},
    "units": {"units", "qty", "quantity"},
    "nav": {"nav", "price", "unit price"},
    "amount": {"amount", "value", "market value", "current value", "reported market value"},
    "acquisition_cost": {"cost", "acquisition cost", "invested amount"},
}


class InvestmentStatementParser(BaseFinancialParser):
    parser_profile = "investment_statement_generic_v1"
    parser_version = "1.0.0"

    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        records: list[ParsedRecordItem] = []
        warnings = list(raw.warnings)
        unmapped_set: set[str] = set()

        for table in raw.tables:
            col_map, unmapped = map_headers(table.headers, INVESTMENT_ALIASES)
            unmapped_set.update(unmapped)
            if "scheme_name" not in col_map and "isin" not in col_map:
                continue
            for row in table.rows:
                raw_dict = {
                    (table.headers[i] if i < len(table.headers) else f"col_{i}"): val
                    for i, val in enumerate(row.cells)
                }
                scheme = (
                    clean_text(row.cells[col_map["scheme_name"]])
                    if "scheme_name" in col_map and col_map["scheme_name"] < len(row.cells)
                    else None
                )
                isin = (
                    clean_text(row.cells[col_map["isin"]])
                    if "isin" in col_map and col_map["isin"] < len(row.cells)
                    else None
                )
                txn_type = (
                    clean_text(row.cells[col_map["transaction_type"]]).lower()
                    if "transaction_type" in col_map
                    and col_map["transaction_type"] < len(row.cells)
                    else "holding"
                )
                d_res = (
                    parse_financial_date(row.cells[col_map["transaction_date"]])
                    if "transaction_date" in col_map
                    and col_map["transaction_date"] < len(row.cells)
                    else None
                )
                amt_res = (
                    parse_financial_amount(row.cells[col_map["amount"]])
                    if "amount" in col_map and col_map["amount"] < len(row.cells)
                    else None
                )
                cost_res = (
                    parse_financial_amount(row.cells[col_map["acquisition_cost"]])
                    if "acquisition_cost" in col_map
                    and col_map["acquisition_cost"] < len(row.cells)
                    else None
                )
                units = (
                    clean_text(row.cells[col_map["units"]])
                    if "units" in col_map and col_map["units"] < len(row.cells)
                    else None
                )
                nav_res = (
                    parse_financial_amount(row.cells[col_map["nav"]])
                    if "nav" in col_map and col_map["nav"] < len(row.cells)
                    else None
                )

                missing: list[str] = []
                row_warnings: list[str] = []
                if not scheme and not isin:
                    missing.append("scheme_name_or_isin")
                if d_res and d_res.warning:
                    row_warnings.append(d_res.warning)

                score, q_status = compute_quality_score(
                    missing_required_count=len(missing),
                    warning_count=len(row_warnings),
                )
                records.append(
                    ParsedRecordItem(
                        record_type="investment_record_candidate",
                        raw_values=raw_dict,
                        candidate_values={
                            "scheme_name": scheme,
                            "isin": isin,
                            "record_subtype": txn_type,
                            "date": d_res.iso_date if d_res else None,
                            "units": units,
                            "nav": nav_res.amount_str if nav_res else None,
                            "amount": amt_res.amount_str if amt_res else None,
                            "acquisition_cost": cost_res.amount_str if cost_res else None,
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
            document_metadata={"currency": "INR"},
            records=records,
            warnings=warnings,
            unmapped_fields=sorted(unmapped_set),
        )
