from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import Settings


@dataclass
class ExtractedRow:
    cells: list[str]
    source_page: int | None = None
    source_row: int | None = None
    source_sheet: str | None = None
    ocr_confidence: float | None = None
    has_missing_cached_formula: bool = False


@dataclass
class ExtractedTable:
    headers: list[str]
    rows: list[ExtractedRow]
    source_page: int | None = None
    source_sheet: str | None = None


@dataclass
class RawExtractionOutput:
    file_format: str
    extraction_method: str
    extractor_version: str
    pages_text: list[tuple[int, str]] = field(default_factory=list)
    tables: list[ExtractedTable] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ocr_confidences: list[float] = field(default_factory=list)


class BaseExtractor(ABC):
    extractor_version: str = "1.0.0"

    @abstractmethod
    def extract(self, file_path: Path, settings: Settings) -> RawExtractionOutput:
        """Extract raw text and tables from a validated document file."""
