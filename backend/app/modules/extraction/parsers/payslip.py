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
from app.modules.extraction.utils.text import clean_text, mask_sensitive_identifier

_EARNING_KEYS = {
    "basic": "basic_salary",
    "basic salary": "basic_salary",
    "hra": "house_rent_allowance",
    "house rent allowance": "house_rent_allowance",
    "special allowance": "special_allowance",
    "bonus": "bonus",
    "incentive": "incentives",
    "incentives": "incentives",
    "gross earnings": "gross_earnings",
    "gross salary": "gross_earnings",
}

_DEDUCTION_KEYS = {
    "pf": "provident_fund",
    "provident fund": "provident_fund",
    "epf": "provident_fund",
    "professional tax": "professional_tax",
    "tds": "tax_deducted_at_source",
    "income tax": "tax_deducted_at_source",
    "tax deducted at source": "tax_deducted_at_source",
    "insurance": "insurance",
    "total deductions": "total_deductions",
    "net pay": "net_pay",
    "net salary": "net_pay",
}


class PayslipParser(BaseFinancialParser):
    parser_profile = "payslip_generic_v1"
    parser_version = "1.0.0"

    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        full_text = "\n".join(text for _, text in raw.pages_text)
        metadata: dict[str, Any] = {"currency": "INR"}
        earnings: dict[str, str] = {}
        deductions: dict[str, str] = {}
        summary: dict[str, str] = {}
        warnings = list(raw.warnings)

        for line in full_text.splitlines():
            clean_line = clean_text(line)
            if not clean_line:
                continue
            low = clean_line.lower()
            if "employer" in low and ":" in clean_line:
                metadata["employer_name"] = clean_line.split(":", 1)[1].strip()
            elif "employee name" in low and ":" in clean_line:
                metadata["employee_name"] = clean_line.split(":", 1)[1].strip()
            elif "employee id" in low and ":" in clean_line:
                metadata["masked_employee_id"] = mask_sensitive_identifier(
                    clean_line.split(":", 1)[1].strip()
                )
            elif "pay period" in low and ":" in clean_line:
                metadata["pay_period"] = clean_line.split(":", 1)[1].strip()

            m = re.match(
                r"^([A-Za-z ()/]+?)\s*[:\-]?\s+([₹RsINR\d,.]+)$", clean_line, re.IGNORECASE
            )
            if not m:
                continue
            label = m.group(1).strip().lower()
            amt = parse_financial_amount(m.group(2))
            if not amt.amount_str:
                continue
            if label in {"gross earnings", "gross salary"}:
                summary["gross_earnings"] = amt.amount_str
            elif label == "total deductions":
                summary["total_deductions"] = amt.amount_str
            elif label in {"net pay", "net salary"}:
                summary["net_pay"] = amt.amount_str
            elif label in _EARNING_KEYS:
                earnings[_EARNING_KEYS[label]] = amt.amount_str
            elif label in _DEDUCTION_KEYS:
                deductions[_DEDUCTION_KEYS[label]] = amt.amount_str

        for table in raw.tables:
            for row in table.rows:
                if len(row.cells) >= 2:
                    label = row.cells[0].strip().lower()
                    amt = parse_financial_amount(row.cells[1])
                    if not amt.amount_str:
                        continue
                    if label in {"gross earnings", "gross salary"}:
                        summary["gross_earnings"] = amt.amount_str
                    elif label == "total deductions":
                        summary["total_deductions"] = amt.amount_str
                    elif label in {"net pay", "net salary"}:
                        summary["net_pay"] = amt.amount_str
                    elif label in _EARNING_KEYS:
                        earnings[_EARNING_KEYS[label]] = amt.amount_str
                    elif label in _DEDUCTION_KEYS:
                        deductions[_DEDUCTION_KEYS[label]] = amt.amount_str

        missing: list[str] = []
        if "net_pay" not in summary and "gross_earnings" not in summary:
            missing.append("net_pay_or_gross_earnings")

        records: list[ParsedRecordItem] = []
        if earnings or deductions or summary:
            score, q_status = compute_quality_score(
                missing_required_count=len(missing),
                warning_count=len(warnings),
            )
            records.append(
                ParsedRecordItem(
                    record_type="payslip_summary_candidate",
                    raw_values={"text_preview": full_text[:1000]},
                    candidate_values={
                        "earnings": earnings,
                        "deductions": deductions,
                        "summary": summary,
                        "currency": metadata["currency"],
                    },
                    source_page=1,
                    missing_fields=missing,
                    warnings=warnings,
                    review_required=(q_status == "review_required"),
                    quality_score=score,
                    quality_status=q_status,
                )
            )
            status = "review_required" if missing else "extracted"
        else:
            warnings.append("No payslip earnings or deduction components matched.")
            status = "unsupported_layout"

        return ParsedDocumentOutput(
            parser_profile=self.parser_profile,
            parser_version=self.parser_version,
            extraction_status=status,
            document_metadata=metadata,
            records=records,
            warnings=warnings,
        )
