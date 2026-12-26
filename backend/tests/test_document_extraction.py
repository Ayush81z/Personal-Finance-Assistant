import shutil
from pathlib import Path

import pytest
from app.core.config import Settings
from app.db.session import get_database_manager, get_db
from app.infrastructure.storage import LocalStorageProvider
from app.main import create_app
from app.modules.documents.router import _get_storage
from app.modules.extraction.exceptions import ExtractionLimitError, OCRUnavailableError
from app.modules.extraction.extractors.csv import CSVExtractor
from app.modules.extraction.extractors.excel import ExcelExtractor
from app.modules.extraction.extractors.image import ImageExtractor
from app.modules.extraction.extractors.pdf import PDFExtractor
from app.modules.extraction.parsers.bank_statement import BankStatementParser
from app.modules.extraction.parsers.credit_card_statement import CreditCardStatementParser
from app.modules.extraction.parsers.investment_statement import InvestmentStatementParser
from app.modules.extraction.parsers.loan_statement import LoanStatementParser
from app.modules.extraction.parsers.payslip import PayslipParser
from app.modules.extraction.parsers.tax_document import TaxDocumentParser
from app.modules.finance.models import Transaction
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.fixtures.synthetic_documents import (
    build_bank_csv_bytes,
    build_credit_card_xlsx_bytes,
    build_loan_xlsx_bytes,
    build_minimal_png_bytes,
    build_multi_sheet_xlsx_bytes,
    build_payslip_pdf_bytes,
    build_tax_pdf_bytes,
    build_text_pdf_bytes,
)

_db_ready, _db_reason = get_database_manager().check_connectivity()
_has_tesseract = (
    shutil.which("tesseract") is not None
    or Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe").is_file()
)


def test_csv_bank_extraction_indian_grouping_and_ambiguous_date(tmp_path: Path) -> None:
    csv_path = tmp_path / "bank.csv"
    csv_path.write_bytes(build_bank_csv_bytes())
    raw = CSVExtractor().extract(csv_path, Settings())
    parsed = BankStatementParser().parse(raw, "bank_statement")

    assert len(parsed.records) == 3
    r1 = parsed.records[0]
    assert r1.candidate_values["transaction_date"] == "2026-12-01"
    assert r1.candidate_values["credit_amount"] == "165000.00"
    assert r1.review_required is False

    # Row 3 has month 25 -> unrecognised/ambiguous date flagged for review
    r3 = parsed.records[2]
    assert r3.candidate_values["transaction_date"] is None
    assert r3.review_required is True
    assert "transaction_date" in r3.missing_fields


def test_xlsx_investment_credit_card_and_loan_parsers(tmp_path: Path) -> None:
    settings = Settings()

    inv_path = tmp_path / "inv.xlsx"
    inv_path.write_bytes(build_multi_sheet_xlsx_bytes())
    inv_raw = ExcelExtractor().extract(inv_path, settings)
    inv_parsed = InvestmentStatementParser().parse(inv_raw, "investment_statement")
    assert len(inv_parsed.records) == 1
    assert inv_parsed.records[0].candidate_values["isin"] == "INF123K01012"
    assert inv_parsed.records[0].source_sheet == "Investments"

    cc_path = tmp_path / "cc.xlsx"
    cc_path.write_bytes(build_credit_card_xlsx_bytes())
    cc_parsed = CreditCardStatementParser().parse(
        ExcelExtractor().extract(cc_path, settings), "credit_card_statement"
    )
    assert len(cc_parsed.records) == 2
    assert cc_parsed.records[0].candidate_values["entry_subtype"] == "purchase"
    assert cc_parsed.records[1].candidate_values["entry_subtype"] == "repayment_or_refund"

    loan_path = tmp_path / "loan.xlsx"
    loan_path.write_bytes(build_loan_xlsx_bytes())
    loan_parsed = LoanStatementParser().parse(
        ExcelExtractor().extract(loan_path, settings), "loan_statement"
    )
    assert len(loan_parsed.records) == 1
    assert loan_parsed.records[0].candidate_values["principal_component"] == "15000.00"
    assert loan_parsed.records[0].candidate_values["interest_component"] == "5000.00"


def test_digital_pdf_payslip_tax_and_page_limit(tmp_path: Path) -> None:
    settings = Settings()

    payslip_path = tmp_path / "payslip.pdf"
    payslip_path.write_bytes(build_payslip_pdf_bytes())
    pay_raw = PDFExtractor().extract(payslip_path, settings)
    pay_parsed = PayslipParser().parse(pay_raw, "payslip")
    assert pay_parsed.extraction_status == "extracted"
    cand = pay_parsed.records[0].candidate_values
    assert cand["summary"]["net_pay"] == "133400.00"
    assert cand["deductions"]["tax_deducted_at_source"] == "22000.00"

    tax_path = tmp_path / "tax.pdf"
    tax_path.write_bytes(build_tax_pdf_bytes())
    tax_raw = PDFExtractor().extract(tax_path, settings)
    tax_parsed = TaxDocumentParser().parse(tax_raw, "tax_document")
    assert tax_parsed.extraction_status == "extracted"
    assert tax_parsed.document_metadata["masked_pan"] == "••••234F"
    assert tax_parsed.records[0].candidate_values["reported_tds"] == "320000.00"

    # Enforce MAX_DOCUMENT_PAGES limit
    multi_pdf = tmp_path / "multi.pdf"
    multi_pdf.write_bytes(build_text_pdf_bytes([["Page 1"], ["Page 2"], ["Page 3"]]))
    with pytest.raises(ExtractionLimitError):
        PDFExtractor().extract(multi_pdf, Settings(MAX_DOCUMENT_PAGES=2))


def test_ocr_unavailable_raises_cleanly_or_runs_if_installed(tmp_path: Path) -> None:
    img_path = tmp_path / "scan.png"
    img_path.write_bytes(build_minimal_png_bytes())
    if not _has_tesseract:
        with pytest.raises(OCRUnavailableError):
            ImageExtractor().extract(img_path, Settings())
    else:
        res = ImageExtractor().extract(img_path, Settings())
        assert res.extraction_method == "tesseract_ocr"


@pytest.mark.skipif(not _db_ready, reason=f"Live PostgreSQL unavailable: {_db_reason}")
def test_extraction_api_persistence_reprocessing_and_isolation(tmp_path: Path) -> None:
    manager = get_database_manager()
    assert manager.engine is not None

    connection = manager.engine.connect()
    outer_tx = connection.begin()
    session = Session(bind=connection)

    app = create_app()
    storage = LocalStorageProvider(tmp_path)

    def _override_db():
        nested = session.begin_nested()
        try:
            yield session
            nested.commit()
        except Exception:
            nested.rollback()
            raise

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[_get_storage] = lambda: storage

    try:
        with TestClient(app) as client:
            r_a = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Extract User A",
                    "email": "ext.a@example.com",
                    "password": "extract-passphrase-alpha",
                },
            )
            assert r_a.status_code == 201
            user_a_id = r_a.json()["id"]

            r_b = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Extract User B",
                    "email": "ext.b@example.com",
                    "password": "extract-passphrase-bravo",
                },
            )
            assert r_b.status_code == 201

            tok_a = client.post(
                "/api/v1/auth/login",
                json={"email": "ext.a@example.com", "password": "extract-passphrase-alpha"},
            ).json()["access_token"]
            tok_b = client.post(
                "/api/v1/auth/login",
                json={"email": "ext.b@example.com", "password": "extract-passphrase-bravo"},
            ).json()["access_token"]
            h_a = {"Authorization": f"Bearer {tok_a}"}
            h_b = {"Authorization": f"Bearer {tok_b}"}

            # Upload bank CSV
            up = client.post(
                "/api/v1/documents/upload",
                headers=h_a,
                files={"file": ("statement.csv", build_bank_csv_bytes(), "text/csv")},
                data={"document_category": "bank_statement"},
            )
            assert up.status_code == 201
            doc_id = up.json()["document_id"]

            # Trigger extraction (Run 1)
            ext1 = client.post(f"/api/v1/documents/{doc_id}/extract", headers=h_a)
            assert ext1.status_code == 200
            run1_id = ext1.json()["run"]["id"]
            assert ext1.json()["run"]["extraction_status"] == "review_required"
            assert ext1.json()["run"]["total_records"] == 3
            assert len(ext1.json()["records_preview"]) == 3

            # Trigger re-extraction (Run 2) — previous Run 1 preserved
            ext2 = client.post(f"/api/v1/documents/{doc_id}/extract", headers=h_a)
            assert ext2.status_code == 200
            run2_id = ext2.json()["run"]["id"]
            assert run2_id != run1_id

            runs_res = client.get(f"/api/v1/documents/{doc_id}/extractions", headers=h_a)
            assert runs_res.status_code == 200
            assert runs_res.json()["total"] == 2

            recs_res = client.get(f"/api/v1/extractions/{run1_id}/records", headers=h_a)
            assert recs_res.status_code == 200
            assert recs_res.json()["total"] == 3

            # Cross-user isolation
            assert (
                client.post(f"/api/v1/documents/{doc_id}/extract", headers=h_b).status_code == 404
            )
            assert (
                client.get(f"/api/v1/documents/{doc_id}/extractions", headers=h_b).status_code
                == 404
            )
            assert (
                client.get(f"/api/v1/extractions/{run1_id}/records", headers=h_b).status_code == 404
            )

            # Verify 0 authoritative transactions created
            assert session.query(Transaction).filter(Transaction.user_id == user_a_id).count() == 0
    finally:
        app.dependency_overrides.clear()
        session.close()
        outer_tx.rollback()
        connection.close()
