import csv
from pathlib import Path

from app.core.config import Settings
from app.modules.extraction.exceptions import ExtractionError, ExtractionLimitError
from app.modules.extraction.extractors.base import (
    BaseExtractor,
    ExtractedRow,
    ExtractedTable,
    RawExtractionOutput,
)
from app.modules.extraction.utils.text import clean_text


class CSVExtractor(BaseExtractor):
    extractor_version = "1.0.0"

    def extract(self, file_path: Path, settings: Settings) -> RawExtractionOutput:
        raw_bytes = file_path.read_bytes()
        text: str | None = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                text = raw_bytes.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ExtractionError("Unsupported CSV text encoding.")

        lines = text.splitlines()
        sample = "\n".join(lines[:20])
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel

        reader = csv.reader(lines, dialect)
        headers: list[str] | None = None
        rows: list[ExtractedRow] = []
        warnings: list[str] = []

        for row_num, raw_row in enumerate(reader, start=1):
            cleaned = [clean_text(c) for c in raw_row]
            if not any(cleaned):
                continue
            if headers is None:
                headers = cleaned
                continue
            if len(rows) >= settings.max_extracted_rows:
                raise ExtractionLimitError(
                    f"CSV row count exceeds MAX_EXTRACTED_ROWS ({settings.max_extracted_rows})."
                )
            if len(cleaned) != len(headers):
                warnings.append(
                    f"Row {row_num} has {len(cleaned)} columns (expected {len(headers)})."
                )
            rows.append(ExtractedRow(cells=cleaned, source_row=row_num))

        if headers is None:
            raise ExtractionError("CSV file contains no header or data rows.")

        return RawExtractionOutput(
            file_format="csv",
            extraction_method="python_csv",
            extractor_version=self.extractor_version,
            pages_text=[(1, text[:8000])],
            tables=[ExtractedTable(headers=headers, rows=rows)],
            warnings=warnings,
        )
