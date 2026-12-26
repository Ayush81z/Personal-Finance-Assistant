from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from app.core.config import Settings
from app.modules.extraction.exceptions import ExtractionError, ExtractionLimitError
from app.modules.extraction.extractors.base import (
    BaseExtractor,
    ExtractedRow,
    ExtractedTable,
    RawExtractionOutput,
)
from app.modules.extraction.extractors.ocr import OCRExtractor
from app.modules.extraction.utils.text import clean_text

MIN_DIGITAL_TEXT_CHARS = 25


class PDFExtractor(BaseExtractor):
    extractor_version = "1.0.0"

    def extract(self, file_path: Path, settings: Settings) -> RawExtractionOutput:
        pages_text: list[tuple[int, str]] = []
        tables: list[ExtractedTable] = []
        warnings: list[str] = []
        ocr_confidences: list[float] = []
        scanned_pages: list[int] = []
        used_digital = False
        used_ocr = False
        total_rows = 0

        try:
            with pdfplumber.open(file_path) as pdf:
                if len(pdf.pages) == 0:
                    raise ExtractionError("PDF contains zero pages.")
                if len(pdf.pages) > settings.max_document_pages:
                    raise ExtractionLimitError(
                        f"PDF page count ({len(pdf.pages)}) exceeds MAX_DOCUMENT_PAGES ({settings.max_document_pages})."
                    )

                for page_idx, page in enumerate(pdf.pages, start=1):
                    raw_text = (page.extract_text() or "").strip()
                    page_tables = page.extract_tables() or []

                    if len(raw_text) >= MIN_DIGITAL_TEXT_CHARS or page_tables:
                        used_digital = True
                        pages_text.append((page_idx, raw_text))
                        for tbl in page_tables:
                            cleaned_rows = [
                                [clean_text(cell) for cell in row]
                                for row in tbl
                                if row and any(clean_text(c) for c in row)
                            ]
                            if not cleaned_rows:
                                continue
                            headers = cleaned_rows[0]
                            body = cleaned_rows[1:]
                            extracted_rows: list[ExtractedRow] = []
                            for r_idx, row_cells in enumerate(body, start=2):
                                total_rows += 1
                                if total_rows > settings.max_extracted_rows:
                                    raise ExtractionLimitError(
                                        f"Extracted row count exceeds MAX_EXTRACTED_ROWS ({settings.max_extracted_rows})."
                                    )
                                extracted_rows.append(
                                    ExtractedRow(
                                        cells=row_cells,
                                        source_page=page_idx,
                                        source_row=r_idx,
                                    )
                                )
                            tables.append(
                                ExtractedTable(
                                    headers=headers,
                                    rows=extracted_rows,
                                    source_page=page_idx,
                                )
                            )
                    else:
                        scanned_pages.append(page_idx)
        except ExtractionError:
            raise
        except Exception as exc:
            raise ExtractionError(f"Malformed or unreadable PDF: {type(exc).__name__}") from exc

        if scanned_pages:
            ocr = OCRExtractor(settings)
            ocr.ensure_available()
            pdf_doc = pdfium.PdfDocument(str(file_path))
            try:
                scale = settings.ocr_render_dpi / 72.0
                for page_num in scanned_pages:
                    page_obj = pdf_doc[page_num - 1]
                    pil_image = page_obj.render(scale=scale).to_pil()
                    ocr_res = ocr.extract_text_from_image(pil_image)
                    used_ocr = True
                    pages_text.append((page_num, ocr_res.text))
                    warnings.extend([f"Page {page_num}: {w}" for w in ocr_res.warnings])
                    if ocr_res.mean_confidence is not None:
                        ocr_confidences.append(ocr_res.mean_confidence)
            finally:
                pdf_doc.close()

        method = (
            "pdf_hybrid_ocr"
            if (used_digital and used_ocr)
            else "pdf_ocr"
            if used_ocr
            else "pdfplumber_digital"
        )
        pages_text.sort(key=lambda item: item[0])
        return RawExtractionOutput(
            file_format="pdf",
            extraction_method=method,
            extractor_version=self.extractor_version,
            pages_text=pages_text,
            tables=tables,
            warnings=warnings,
            ocr_confidences=ocr_confidences,
        )
