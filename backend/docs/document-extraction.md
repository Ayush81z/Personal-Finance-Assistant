# Fiscally — Financial Document Extraction & Parser Architecture (Stage 3, Checkpoint B)

## 1. Architecture Overview
- **Format Extractors** (`app/modules/extraction/extractors/`):
  - `pdf.py`: `PDFExtractor` (`pdfplumber` digital text & tables, `pypdfium2` + `OCRExtractor` fallback only for scanned pages).
  - `csv.py`: `CSVExtractor` (Python `csv` module, UTF-8 / UTF-8-SIG / Latin-1, comma/semicolon/tab/pipe sniffing).
  - `excel.py`: `ExcelExtractor` (`openpyxl` `read_only=True`, `data_only=True`, flags missing cached formula values).
  - `image.py` & `ocr.py`: `ImageExtractor` + `OCRExtractor` (Pillow preprocessing + `pytesseract`).
- **Financial Parsers** (`app/modules/extraction/parsers/`):
  - `BankStatementParser`, `PayslipParser`, `InvestmentStatementParser`, `CreditCardStatementParser`, `LoanStatementParser`, `TaxDocumentParser`, and `GenericDocumentParser`.
  - Selected deterministically by `registry.py` using the user-selected document category.

## 2. Tesseract OCR Setup on Windows
1. Install Tesseract OCR for Windows (e.g., UB Mannheim installer) so `tesseract.exe` is available.
2. Either add its install folder to `PATH` or set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `backend/.env`.
3. If Tesseract is unavailable, digital PDF, CSV, and XLSX extraction continue to operate normally; OCR-dependent documents return HTTP `422` (`ocr_unavailable`).

## 3. Extraction Contracts, Quality & Lifecycle
- **Persistence**: `fiscally.extraction_runs` and `fiscally.extracted_records` (migration `20261225_0005`). Re-extracting a document creates a new `ExtractionRun` without overwriting previous runs.
- **Quality formula**: `1.0 - 0.25 * missing_required_count - 0.10 * warning_count` (bounded by OCR confidence when applicable). Never implies financial verification.
- **Lifecycle**: `pending_extraction` → `extracting` → `extracted` / `review_required` / `failed`. Extraction **never** creates authoritative `transactions`, balances, or summaries.

## 4. API Endpoints
- `POST /api/v1/documents/{document_id}/extract` (synchronous bounded trigger in Checkpoint B; service is HTTP-independent for Airflow in Checkpoint C)
- `GET /api/v1/documents/{document_id}/extractions` (paginated extraction runs)
- `GET /api/v1/extractions/{run_id}/records` (paginated extracted records)
