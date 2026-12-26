from pathlib import Path

import openpyxl
from app.core.config import Settings
from app.modules.extraction.exceptions import ExtractionError, ExtractionLimitError
from app.modules.extraction.extractors.base import (
    BaseExtractor,
    ExtractedRow,
    ExtractedTable,
    RawExtractionOutput,
)
from app.modules.extraction.utils.text import clean_text


class ExcelExtractor(BaseExtractor):
    extractor_version = "1.0.0"

    def extract(self, file_path: Path, settings: Settings) -> RawExtractionOutput:
        try:
            wb_values = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            wb_formulas = openpyxl.load_workbook(file_path, read_only=True, data_only=False)
        except Exception as exc:
            raise ExtractionError(f"Malformed XLSX workbook: {type(exc).__name__}") from exc

        tables: list[ExtractedTable] = []
        pages_text: list[tuple[int, str]] = []
        warnings: list[str] = []
        total_rows = 0

        try:
            for sheet_idx, sheet_name in enumerate(wb_values.sheetnames, start=1):
                ws_val = wb_values[sheet_name]
                ws_form = wb_formulas[sheet_name]

                headers: list[str] | None = None
                extracted_rows: list[ExtractedRow] = []
                text_lines: list[str] = []

                for row_num, (val_row, form_row) in enumerate(
                    zip(
                        ws_val.iter_rows(values_only=True),
                        ws_form.iter_rows(values_only=True),
                        strict=False,
                    ),
                    start=1,
                ):
                    cells: list[str] = []
                    missing_cached = False
                    for v_cell, f_cell in zip(val_row, form_row, strict=False):
                        if v_cell is None and isinstance(f_cell, str) and f_cell.startswith("="):
                            missing_cached = True
                            cells.append("")
                        else:
                            cells.append(clean_text(v_cell))

                    if not any(cells):
                        continue
                    text_lines.append(" | ".join(cells))

                    if headers is None:
                        headers = cells
                        continue

                    total_rows += 1
                    if total_rows > settings.max_extracted_rows:
                        raise ExtractionLimitError(
                            f"XLSX row count exceeds MAX_EXTRACTED_ROWS ({settings.max_extracted_rows})."
                        )
                    if missing_cached:
                        warnings.append(
                            f"Sheet '{sheet_name}' row {row_num} contains formula(s) without cached values."
                        )
                    extracted_rows.append(
                        ExtractedRow(
                            cells=cells,
                            source_row=row_num,
                            source_sheet=sheet_name,
                            has_missing_cached_formula=missing_cached,
                        )
                    )

                if headers is not None:
                    tables.append(
                        ExtractedTable(
                            headers=headers,
                            rows=extracted_rows,
                            source_sheet=sheet_name,
                        )
                    )
                if text_lines:
                    pages_text.append((sheet_idx, "\n".join(text_lines[:200])))
        finally:
            wb_values.close()
            wb_formulas.close()

        return RawExtractionOutput(
            file_format="xlsx",
            extraction_method="openpyxl_readonly",
            extractor_version=self.extractor_version,
            pages_text=pages_text,
            tables=tables,
            warnings=warnings,
        )
