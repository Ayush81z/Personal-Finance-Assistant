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

_PAN_RE = re.compile(r"\b([A-Z]{5}\d{4}[A-Z])\b")


class TaxDocumentParser(BaseFinancialParser):
    parser_profile = "tax_document_limited_v1"
    parser_version = "1.0.0"

    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        full_text = "\n".join(text for _, text in raw.pages_text)
        metadata: dict[str, Any] = {"currency": "INR"}
        candidate: dict[str, Any] = {}
        warnings = list(raw.warnings)

        for line in full_text.splitlines():
            clean_line = clean_text(line)
            if not clean_line:
                continue
            pan_match = _PAN_RE.search(clean_line)
            if pan_match and "masked_pan" not in metadata:
                metadata["masked_pan"] = mask_sensitive_identifier(pan_match.group(1))
            low = clean_line.lower()
            if "financial year" in low and ":" in clean_line:
                metadata["financial_year"] = clean_line.split(":", 1)[1].strip()
            elif "assessment year" in low and ":" in clean_line:
                metadata["assessment_year"] = clean_line.split(":", 1)[1].strip()
            elif "deductor" in low and ":" in clean_line:
                metadata["deductor"] = clean_line.split(":", 1)[1].strip()
            elif "gross income" in low and ":" in clean_line:
                amt = parse_financial_amount(clean_line.split(":", 1)[1])
                if amt.amount_str:
                    candidate["gross_income"] = amt.amount_str
            elif "taxable income" in low and ":" in clean_line:
                amt = parse_financial_amount(clean_line.split(":", 1)[1])
                if amt.amount_str:
                    candidate["reported_taxable_income"] = amt.amount_str
            elif ("tds" in low or "tax deducted" in low) and ":" in clean_line:
                amt = parse_financial_amount(clean_line.split(":", 1)[1])
                if amt.amount_str:
                    candidate["reported_tds"] = amt.amount_str
            elif "deductions" in low and ":" in clean_line:
                amt = parse_financial_amount(clean_line.split(":", 1)[1])
                if amt.amount_str:
                    candidate["reported_deductions"] = amt.amount_str

        records: list[ParsedRecordItem] = []
        if candidate:
            missing: list[str] = []
            if "reported_tds" not in candidate and "gross_income" not in candidate:
                missing.append("reported_tds_or_gross_income")
            score, q_status = compute_quality_score(
                missing_required_count=len(missing),
                warning_count=len(warnings),
            )
            records.append(
                ParsedRecordItem(
                    record_type="tax_document_summary_candidate",
                    raw_values={"masked_preview": _PAN_RE.sub("••••", full_text[:800])},
                    candidate_values=candidate,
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
            warnings.append("Unsupported or empty tax document layout.")
            status = "unsupported_layout"

        return ParsedDocumentOutput(
            parser_profile=self.parser_profile,
            parser_version=self.parser_version,
            extraction_status=status,
            document_metadata=metadata,
            records=records,
            warnings=warnings,
        )
