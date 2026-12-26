"""Reusable Stage 3 synthetic demonstration dataset generator, resetter, and Spark inspector."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openpyxl
from app.core.config import get_settings
from app.db import models as _models  # noqa: F401
from app.db.session import get_database_manager
from app.modules.auth.security import hash_password
from app.modules.documents.models import (
    DataSource,
    Document,
    DocumentTransactionLink,
    ImportBatch,
    ImportRecord,
)
from app.modules.etl.models import EtlRun
from app.modules.etl.spark_session import build_spark_session
from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    Transaction,
)
from app.modules.imports.models import ImportAppliedRecord, ImportApprovalAudit
from app.modules.twin.models import (
    Asset,
    AssetValuation,
    Liability,
    LiabilityBalanceSnapshot,
)
from app.modules.users.models import User, UserPreference
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import select

DEMO_EMAIL = "demo-stage3@example.com"
DEMO_PASSWORD = "stage3-demo-passphrase-2026"
DEMO_DIR = Path(__file__).resolve().parents[1] / "storage" / "demo-dataset"


def _write_minimal_digital_pdf(path: Path, lines: list[str]) -> None:
    """Create a valid PDF-1.4 document with embedded selectable text lines."""
    escaped = [
        line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for line in lines
    ]
    stream_cmds = ["BT", "/F1 11 Tf", "40 760 Td", "16 TL"]
    for idx, text in enumerate(escaped):
        if idx == 0:
            stream_cmds.append(f"({text}) Tj")
        else:
            stream_cmds.append(f"T* ({text}) Tj")
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1", errors="replace")

    objs: list[bytes] = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    path.write_bytes(bytes(pdf))


def generate_dataset(out_dir: Path = DEMO_DIR) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, Path] = {}

    # 1. Digital bank statement PDF
    p_pdf = out_dir / "01_bank_statement_digital.pdf"
    _write_minimal_digital_pdf(
        p_pdf,
        [
            "HDFC BANK - DIGITAL STATEMENT (APR 2026)",
            "Account: XXXX1111  Opening Balance: 100000.00",
            "Date        Description               Debit      Credit     Balance",
            "2026-04-05  Salary Credit                        50000.00   150000.00",
            "2026-04-06  Apartment Rent            20000.00              130000.00",
            "2026-04-10  Coffee Shop                 250.00              129750.00",
            "2026-04-10  Coffee Shop                 250.00              129500.00",
            "Closing Balance: 129500.00",
        ],
    )
    files["digital_pdf"] = p_pdf

    # 2 & 3. Scanned bank statement PNG + scanned PDF
    img = Image.new("RGB", (1200, 440), color="white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=22)
    scan_lines = [
        "ICICI BANK SCANNED STATEMENT",
        "Opening Balance: 50000.00",
        "01-04-2026   Opening Balance                 50000.00",
        "05-04-2026   Salary Bonus         10000.00 Cr   60000.00",
        "08-04-2026   Utility Bill          2500.00 Dr   57500.00",
        "Closing Balance: 57500.00",
    ]
    y = 30
    for line in scan_lines:
        draw.text((40, y), line, fill="black", font=font)
        y += 58
    p_png = out_dir / "02_bank_statement_scanned.png"
    img.save(p_png, format="PNG")
    files["scanned_png"] = p_png

    p_scan_pdf = out_dir / "03_bank_statement_scanned.pdf"
    img.save(p_scan_pdf, format="PDF", resolution=150.0)
    files["scanned_pdf"] = p_scan_pdf

    # 4. CSV with messy dates, Indian commas, invalid row, duplicate, and reconciliation mismatch
    p_csv = out_dir / "04_bank_statement_messy.csv"
    p_csv.write_text(
        "\n".join(
            [
                "Date,Description,Debit,Credit,Balance,Reference",
                "2026-04-01,Opening Balance,,,\"1,00,000.00\",OPEN01",
                "05/04/2026,Salary Credit,,\"50,000.00\",\"1,50,000.00\",SALAPR26",
                "2026-04-06,Self Transfer to ICICI,\"10,000.00\",,\"1,40,000.00\",TRF001",
                "2026-04-06,Self Transfer to ICICI,\"10,000.00\",,\"1,40,000.00\",TRF001",
                "2026-04-08,Coffee Cafe,250.00,,\"1,39,750.00\",POS101",
                "2026-04-08,Coffee Cafe,250.00,,\"1,39,500.00\",POS102",
                "invalid-date,Corrupted Row,bad_amt,,,BAD01",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    files["messy_csv"] = p_csv

    # 5. Investment statement XLSX
    wb_inv = openpyxl.Workbook()
    ws_inv = wb_inv.active
    ws_inv.title = "Transactions"
    ws_inv.append(["Date", "Fund Name", "Type", "Units", "NAV", "Amount"])
    ws_inv.append(["2026-04-12", "Nifty 50 Index Fund", "Purchase", 25.0, 200.0, 5000.0])
    ws_hold = wb_inv.create_sheet("Holdings")
    ws_hold.append(["Fund Name", "Units", "Valuation Date", "Market Value"])
    ws_hold.append(["Nifty 50 Index Fund", 1025.0, "2026-04-30", 205000.0])
    p_inv = out_dir / "05_investment_statement.xlsx"
    wb_inv.save(p_inv)
    files["investment_xlsx"] = p_inv

    # 6. Overlapping bank statement CSV
    p_overlap = out_dir / "06_overlapping_bank_statement.csv"
    p_overlap.write_text(
        "\n".join(
            [
                "Date,Description,Debit,Credit,Balance,Reference",
                "2026-04-05,Salary Credit,,50000.00,150000.00,SALAPR26",
                "2026-04-12,Nifty 50 SIP,5000.00,,145000.00,SIP001",
                "2026-04-15,Credit Card Bill Payment,5000.00,,140000.00,CCPAY01",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    files["overlapping_csv"] = p_overlap

    # 7. Payslip PDF matching 50,000 salary credit
    p_pay = out_dir / "07_apr_payslip.pdf"
    _write_minimal_digital_pdf(
        p_pay,
        [
            "PAYSLIP - APRIL 2026",
            "Employee: Demo User   Pay Date: 2026-04-05",
            "Basic Salary: 40000.00",
            "HRA: 15000.00",
            "Gross Earnings: 55000.00",
            "TDS Deducted: 5000.00",
            "Net Pay: 50000.00",
        ],
    )
    files["payslip_pdf"] = p_pay

    # 8. Loan statement XLSX (principal + interest)
    wb_loan = openpyxl.Workbook()
    ws_loan = wb_loan.active
    ws_loan.title = "LoanRepayments"
    ws_loan.append(["Date", "Description", "Principal", "Interest", "Total EMI", "Outstanding"])
    ws_loan.append(["2026-04-10", "Home Loan EMI Apr 2026", 6000.0, 2000.0, 8000.0, 74000.0])
    p_loan = out_dir / "08_loan_statement.xlsx"
    wb_loan.save(p_loan)
    files["loan_xlsx"] = p_loan

    return files


def reset_demo_user() -> None:
    """Delete ONLY synthetic demo user data without touching any other users."""
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    with manager.session_factory() as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is None:
            print(f"No demo user ({DEMO_EMAIL}) found; nothing to reset.")
            return
        uid = user.id
        batch_ids = [b for b in db.scalars(select(ImportBatch.id).where(ImportBatch.user_id == uid))]
        doc_ids = [d for d in db.scalars(select(Document.id).where(Document.user_id == uid))]

        db.query(ImportApprovalAudit).filter(ImportApprovalAudit.user_id == uid).delete()
        db.query(ImportAppliedRecord).filter(ImportAppliedRecord.user_id == uid).delete()
        db.query(DocumentTransactionLink).filter(DocumentTransactionLink.user_id == uid).delete()
        if batch_ids:
            db.query(ImportRecord).filter(ImportRecord.import_id.in_(batch_ids)).delete(
                synchronize_session=False
            )
            db.query(EtlRun).filter(EtlRun.import_batch_id.in_(batch_ids)).delete(
                synchronize_session=False
            )
        if doc_ids:
            run_ids = [
                r
                for r in db.scalars(
                    select(ExtractionRun.id).where(ExtractionRun.document_id.in_(doc_ids))
                )
            ]
            if run_ids:
                db.query(ExtractedRecord).filter(
                    ExtractedRecord.extraction_run_id.in_(run_ids)
                ).delete(synchronize_session=False)
            db.query(ExtractionRun).filter(ExtractionRun.document_id.in_(doc_ids)).delete(
                synchronize_session=False
            )
        db.query(ImportBatch).filter(ImportBatch.user_id == uid).delete()
        db.query(DataSource).filter(DataSource.user_id == uid).delete()
        db.query(Document).filter(Document.user_id == uid).delete()
        db.query(Transaction).filter(Transaction.user_id == uid).delete()
        db.query(AccountBalanceSnapshot).filter(AccountBalanceSnapshot.user_id == uid).delete()
        db.query(FinancialAccount).filter(FinancialAccount.user_id == uid).delete()
        db.query(AssetValuation).filter(AssetValuation.user_id == uid).delete()
        db.query(Asset).filter(Asset.user_id == uid).delete()
        db.query(LiabilityBalanceSnapshot).filter(LiabilityBalanceSnapshot.user_id == uid).delete()
        db.query(Liability).filter(Liability.user_id == uid).delete()
        db.query(UserPreference).filter(UserPreference.user_id == uid).delete()
        db.query(User).filter(User.id == uid).delete()
        db.commit()

        settings = get_settings()
        raw_dir = Path(settings.local_storage_root) / "raw" / str(uid)
        if raw_dir.exists():
            shutil.rmtree(raw_dir, ignore_errors=True)
        for bid in batch_ids:
            art_dir = Path(settings.etl_artifacts_root) / str(bid)
            if art_dir.exists():
                shutil.rmtree(art_dir, ignore_errors=True)

        print(f"Reset synthetic demo user {DEMO_EMAIL} (id={uid}) cleanly.")


def seed_demo_user() -> dict[str, str]:
    """Create demo user with known opening balances (Assets=350k, Liab=80k, NetWorth=270k)."""
    reset_demo_user()
    manager = get_database_manager()
    assert manager.session_factory is not None

    with manager.session_factory() as db:
        user = User(
            full_name="Stage 3 Demo User",
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            is_active=True,
            tax_residence="India",
        )
        db.add(user)
        db.flush()
        db.add(
            UserPreference(
                user_id=user.id, currency="INR", preferred_financial_year="2026-27"
            )
        )
        acc_a = FinancialAccount(
            user_id=user.id,
            account_name="HDFC Savings A",
            institution_name="HDFC Bank",
            account_type="savings",
            masked_account_number="XXXX1111",
            currency="INR",
            status="active",
        )
        acc_b = FinancialAccount(
            user_id=user.id,
            account_name="ICICI Savings B",
            institution_name="ICICI Bank",
            account_type="savings",
            masked_account_number="XXXX2222",
            currency="INR",
            status="active",
        )
        db.add_all([acc_a, acc_b])
        db.flush()
        db.add_all(
            [
                AccountBalanceSnapshot(
                    user_id=user.id,
                    account_id=acc_a.id,
                    balance=Decimal("100000.00"),
                    balance_date=date(2026, 3, 31),
                    provenance="user_declared",
                ),
                AccountBalanceSnapshot(
                    user_id=user.id,
                    account_id=acc_b.id,
                    balance=Decimal("50000.00"),
                    balance_date=date(2026, 3, 31),
                    provenance="user_declared",
                ),
            ]
        )
        asset = Asset(
            user_id=user.id,
            asset_name="Nifty 50 Index Portfolio",
            asset_type="mutual_fund",
            acquisition_value=Decimal("200000.00"),
            acquisition_date=date(2026, 1, 15),
            ownership_percentage=Decimal("100.00"),
            valuation_method="market",
            status="active",
        )
        db.add(asset)
        db.flush()
        db.add(
            AssetValuation(
                user_id=user.id,
                asset_id=asset.id,
                estimated_value=Decimal("200000.00"),
                valuation_date=date(2026, 3, 31),
                provenance="user_declared",
            )
        )
        liab = Liability(
            user_id=user.id,
            liability_name="Home Loan",
            liability_type="home_loan",
            lender="HDFC Ltd",
            original_principal=Decimal("100000.00"),
            interest_rate=Decimal("8.5000"),
            emi_amount=Decimal("8000.00"),
            status="active",
        )
        db.add(liab)
        db.flush()
        db.add(
            LiabilityBalanceSnapshot(
                user_id=user.id,
                liability_id=liab.id,
                outstanding_principal=Decimal("80000.00"),
                balance_date=date(2026, 3, 31),
                provenance="user_declared",
            )
        )
        db.commit()
        info = {
            "email": DEMO_EMAIL,
            "password": DEMO_PASSWORD,
            "user_id": str(user.id),
            "account_a_id": str(acc_a.id),
            "account_b_id": str(acc_b.id),
            "asset_id": str(asset.id),
            "liability_id": str(liab.id),
        }
        print(json.dumps(info, indent=2))
        return info


def inspect_batch_artifacts(batch_id: UUID) -> None:
    settings = get_settings()
    art_dir = Path(settings.etl_artifacts_root) / str(batch_id)
    print(f"=== Artifacts in {art_dir} ===")
    for name in ("bronze_extracted.json", "quarantined_records.json", "reconciliation_report.json"):
        p = art_dir / name
        if p.exists():
            print(f"\n--- {name} ---")
            print(p.read_text(encoding="utf-8")[:2000])

    parquet_path = art_dir / "silver_transformed.parquet"
    if parquet_path.exists():
        spark = build_spark_session(settings)
        try:
            df = spark.read.parquet(str(parquet_path))
            print("\n--- Silver Parquet printSchema() ---")
            df.printSchema()
            print("\n--- Silver Parquet show() ---")
            df.show(20, truncate=False)
            print("\n--- Silver Parquet explain() ---")
            df.explain()
        finally:
            spark.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 3 synthetic demo dataset & inspection tool.")
    parser.add_argument("--prepare", action="store_true", help="Generate synthetic demo files.")
    parser.add_argument("--seed-user", action="store_true", help="Reset & seed demo user.")
    parser.add_argument("--reset", action="store_true", help="Delete demo user & artifacts.")
    parser.add_argument("--inspect-batch", type=str, help="Inspect Bronze/Silver/Quarantine for batch UUID.")
    args = parser.parse_args()

    if args.prepare:
        created = generate_dataset()
        print("Generated synthetic dataset:")
        for k, v in created.items():
            print(f"  {k}: {v}")
    if args.reset:
        reset_demo_user()
    if args.seed_user:
        seed_demo_user()
    if args.inspect_batch:
        inspect_batch_artifacts(UUID(args.inspect_batch))


if __name__ == "__main__":
    main()
