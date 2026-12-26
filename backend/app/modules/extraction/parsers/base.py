from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.modules.extraction.extractors.base import RawExtractionOutput


@dataclass
class ParsedRecordItem:
    record_type: str
    raw_values: dict[str, Any]
    candidate_values: dict[str, Any]
    source_page: int | None = None
    source_row: int | None = None
    source_sheet: str | None = None
    missing_fields: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    review_required: bool = False
    quality_score: float = 1.0
    quality_status: str = "extracted"


@dataclass
class ParsedDocumentOutput:
    parser_profile: str
    parser_version: str
    extraction_status: str  # extracted | partially_extracted | review_required | unsupported_layout
    document_metadata: dict[str, Any] = field(default_factory=dict)
    records: list[ParsedRecordItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unmapped_fields: list[str] = field(default_factory=list)


def compute_quality_score(
    *,
    missing_required_count: int,
    warning_count: int,
    ocr_confidence: float | None = None,
) -> tuple[float, str]:
    """Documented deterministic quality formula (0.0..1.0); never proves financial truth."""
    score = 1.0 - (0.25 * missing_required_count) - (0.10 * warning_count)
    if ocr_confidence is not None:
        score = min(score, max(0.0, min(1.0, ocr_confidence / 100.0)))
    score = round(max(0.0, min(1.0, score)), 3)
    if missing_required_count > 0 or score < 0.7:
        return score, "review_required"
    if warning_count > 0:
        return score, "partially_extracted"
    return score, "extracted"


class BaseFinancialParser(ABC):
    parser_profile: str = "generic"
    parser_version: str = "1.0.0"

    @abstractmethod
    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        """Interpret extracted tables/text according to document_category."""
