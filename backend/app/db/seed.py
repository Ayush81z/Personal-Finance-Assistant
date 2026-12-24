"""Repeatable, idempotent development seed script matching the frontend synthetic profile."""

from datetime import date
from decimal import Decimal
from uuid import NAMESPACE_DNS, UUID, uuid5

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db import models as _models  # noqa: F401
from app.db.session import get_database_manager
from app.modules.documents.models import DataSource, Document, DocumentIncomeSourceLink, ImportBatch
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    IncomeSource,
    RecurringCommitment,
    Transaction,
    TransactionCategory,
)
from app.modules.intelligence.models import TaxAssessment, TaxReserve, TaxReserveAllocation
from app.modules.twin.models import FinancialGoal
from app.modules.users.models import User, UserPreference

logger = get_logger(__name__)


def _seed_id(key: str) -> UUID:
    return uuid5(NAMESPACE_DNS, f"fiscally.seed.{key}")


def seed_development_data(session: Session) -> dict[str, int]:
    """Idempotently seed the synthetic Indian FY 2026-27 profile."""
    counts: dict[str, int] = {"users": 0, "accounts": 0, "transactions": 0, "documents": 0}

    user_id = _seed_id("user.aarav")
    if session.get(User, user_id) is None:
        session.add(
            User(
                id=user_id,
                full_name="Aarav Mehta",
                email="aarav.mehta@example.in",
                employment_type="salaried_and_freelance",
                tax_residence="India",
            )
        )
        session.add(
            UserPreference(
                id=_seed_id("pref.aarav"),
                user_id=user_id,
                preferred_financial_year="FY2026-27",
                currency="INR",
                minimum_cash_reserve=Decimal("600000.00"),
                emergency_fund_months=6,
                notification_preferences={"obligation_alerts": True},
                ai_context_enabled=True,
            )
        )
        counts["users"] = 1
    session.flush()

    account_specs = [
        (
            "acc_hdfc_sal",
            "HDFC Salary Account",
            "HDFC Bank",
            "checking",
            "•••• 4821",
            Decimal("485000.00"),
        ),
        (
            "acc_icici_free",
            "ICICI Freelance & Savings",
            "ICICI Bank",
            "savings",
            "•••• 9104",
            Decimal("312500.00"),
        ),
        (
            "acc_sbi_tax",
            "SBI Tax Reserve Vault",
            "State Bank of India",
            "tax_reserve",
            "•••• 3319",
            Decimal("195000.00"),
        ),
        (
            "acc_ppf_debt",
            "PPF & Sovereign Debt",
            "India Post / Zerodha Coin",
            "investment",
            "•••• 7740",
            Decimal("840000.00"),
        ),
        (
            "acc_hdfc_cc",
            "HDFC Regalia Credit Card",
            "HDFC Bank",
            "credit_card",
            "•••• 6012",
            Decimal("-42800.00"),
        ),
    ]
    for key, name, inst, acc_type, masked, bal in account_specs:
        acc_id = _seed_id(f"account.{key}")
        if session.get(FinancialAccount, acc_id) is None:
            session.add(
                FinancialAccount(
                    id=acc_id,
                    user_id=user_id,
                    account_name=name,
                    institution_name=inst,
                    account_type=acc_type,
                    masked_account_number=masked,
                    currency="INR",
                    status="active",
                )
            )
            session.add(
                AccountBalanceSnapshot(
                    id=_seed_id(f"acct_snap.{key}"),
                    user_id=user_id,
                    account_id=acc_id,
                    balance=bal,
                    balance_date=date(2026, 12, 23),
                    provenance="imported",
                )
            )
            counts["accounts"] += 1
    session.flush()

    cat_specs = [
        ("emp_inc", "Employment Income", "income"),
        ("free_inc", "Freelance Income", "income"),
        ("inv_inc", "Investment Income", "income"),
        ("housing", "Housing & Rent", "essential_expense"),
        ("utilities", "Utilities", "essential_expense"),
        ("groceries", "Groceries & Household", "essential_expense"),
        ("software", "Software & Cloud", "discretionary_expense"),
        ("education", "Education & Upskilling", "discretionary_expense"),
        ("travel", "Travel & Dining", "discretionary_expense"),
        ("insurance", "Insurance & Health", "recurring_commitment"),
        ("sip", "Savings & Investments", "investment_allocation"),
        ("transfer", "Internal Transfer", "internal_transfer"),
    ]
    for c_key, c_name, c_type in cat_specs:
        cat_id = _seed_id(f"cat.{c_key}")
        if session.get(TransactionCategory, cat_id) is None:
            session.add(
                TransactionCategory(
                    id=cat_id,
                    user_id=None,
                    name=c_name,
                    category_type=c_type,
                )
            )

    doc_specs = [
        ("doc_01", "HDFC Salary Statement — Dec 2026", "bank_statement", "verified"),
        ("doc_02", "Payslip — Dec 2026 (FinTech Systems)", "payslip", "verified"),
        ("doc_03", "Form 16A — Q3 Northstar Advisory", "form_16", "missing"),
    ]
    for d_key, d_name, d_type, d_status in doc_specs:
        doc_id = _seed_id(f"doc.{d_key}")
        if session.get(Document, doc_id) is None:
            session.add(
                Document(
                    id=doc_id,
                    user_id=user_id,
                    original_filename=d_name,
                    document_type=d_type,
                    file_size=0,
                    verification_status=d_status,
                )
            )
            counts["documents"] += 1
    session.flush()

    ds_id = _seed_id("ds.hdfc")
    if session.get(DataSource, ds_id) is None:
        session.add(
            DataSource(
                id=ds_id,
                user_id=user_id,
                source_name="HDFC Salary Account CSV",
                source_type="bank_csv",
                linked_account_id=_seed_id("account.acc_hdfc_sal"),
                status="active",
            )
        )
        session.add(
            ImportBatch(
                id=_seed_id("import.job_01"),
                user_id=user_id,
                source_id=ds_id,
                document_id=_seed_id("doc.doc_01"),
                processing_status="completed",
                total_records=10,
                accepted_records=8,
                duplicate_records=0,
                rejected_records=0,
                review_required_records=2,
            )
        )
    session.flush()

    txn_specs = [
        (
            "txn_001",
            "acc_hdfc_sal",
            "emp_inc",
            date(2026, 12, 22),
            "Salary Credit — FinTech Systems Pvt Ltd",
            Decimal("165000.00"),
            "credit",
            "income",
            "verified",
        ),
        (
            "txn_002",
            "acc_icici_free",
            "free_inc",
            date(2026, 12, 20),
            "Client Retainer — Northstar Advisory",
            Decimal("68000.00"),
            "credit",
            "income",
            "verified",
        ),
        (
            "txn_003",
            "acc_hdfc_cc",
            "software",
            date(2026, 12, 19),
            "AWS / Cloud Sandbox Hosting",
            Decimal("8450.00"),
            "debit",
            "discretionary_expense",
            "needs_review",
        ),
        (
            "txn_004",
            "acc_hdfc_sal",
            "transfer",
            date(2026, 12, 18),
            "Transfer to SBI Tax Reserve Vault",
            Decimal("25000.00"),
            "debit",
            "internal_transfer",
            "verified",
        ),
        (
            "txn_005",
            "acc_hdfc_sal",
            "housing",
            date(2026, 12, 15),
            "Apartment Rent — Indiranagar",
            Decimal("38000.00"),
            "debit",
            "essential_expense",
            "verified",
        ),
        (
            "txn_006",
            "acc_hdfc_sal",
            "insurance",
            date(2026, 12, 14),
            "Health Insurance Premium — Family Floater",
            Decimal("18500.00"),
            "debit",
            "recurring_commitment",
            "needs_review",
        ),
        (
            "txn_007",
            "acc_hdfc_sal",
            "utilities",
            date(2026, 12, 12),
            "BESCOM Electricity & Fiber Broadband",
            Decimal("4650.00"),
            "debit",
            "essential_expense",
            "verified",
        ),
        (
            "txn_009",
            "acc_hdfc_sal",
            "sip",
            date(2026, 12, 6),
            "PPF & Index SIP Auto-Debit",
            Decimal("25000.00"),
            "debit",
            "investment_allocation",
            "verified",
        ),
    ]
    for t_key, acc_k, cat_k, t_date, t_desc, t_amt, t_dir, t_type, t_stat in txn_specs:
        txn_id = _seed_id(f"txn.{t_key}")
        if session.get(Transaction, txn_id) is None:
            session.add(
                Transaction(
                    id=txn_id,
                    user_id=user_id,
                    account_id=_seed_id(f"account.{acc_k}"),
                    category_id=_seed_id(f"cat.{cat_k}"),
                    transaction_date=t_date,
                    description=t_desc,
                    amount=t_amt,
                    direction=t_dir,
                    transaction_type=t_type,
                    source_id=ds_id,
                    import_id=_seed_id("import.job_01"),
                    provenance="imported",
                    verification_status=t_stat,
                )
            )
            counts["transactions"] += 1

    inc_emp_id = _seed_id("inc.emp")
    if session.get(IncomeSource, inc_emp_id) is None:
        session.add(
            IncomeSource(
                id=inc_emp_id,
                user_id=user_id,
                account_id=_seed_id("account.acc_hdfc_sal"),
                source_name="Employment Salary (FinTech Systems)",
                income_type="employment",
                expected_gross_amount=Decimal("205000.00"),
                expected_net_amount=Decimal("165000.00"),
                expected_tds=Decimal("40000.00"),
                payment_frequency="monthly",
                status="active",
            )
        )
        session.flush()
        session.add(
            DocumentIncomeSourceLink(
                id=_seed_id("link.doc02_inc_emp"),
                user_id=user_id,
                document_id=_seed_id("doc.doc_02"),
                income_source_id=inc_emp_id,
            )
        )

    rec_id = _seed_id("rec.rent")
    if session.get(RecurringCommitment, rec_id) is None:
        session.add(
            RecurringCommitment(
                id=rec_id,
                user_id=user_id,
                account_id=_seed_id("account.acc_hdfc_sal"),
                commitment_name="Apartment Rent — Indiranagar",
                commitment_type="rent",
                amount=Decimal("38000.00"),
                frequency="monthly",
                next_due_date=date(2027, 1, 1),
                is_mandatory=True,
                status="active",
            )
        )

    goal_id = _seed_id("goal.emergency")
    if session.get(FinancialGoal, goal_id) is None:
        session.add(
            FinancialGoal(
                id=goal_id,
                user_id=user_id,
                goal_name="6-Month Emergency Liquidity Buffer",
                target_amount=Decimal("750000.00"),
                target_date=date(2027, 6, 30),
                priority="high",
                status="active",
            )
        )

    tax_id = _seed_id("tax.fy2627")
    if session.get(TaxAssessment, tax_id) is None:
        session.add(
            TaxAssessment(
                id=tax_id,
                user_id=user_id,
                financial_year="FY2026-27",
                tax_regime="new",
                gross_income=Decimal("2827500.00"),
                eligible_deductions=Decimal("187500.00"),
                taxable_income=Decimal("2640000.00"),
                estimated_tax=Decimal("568000.00"),
                recorded_tds=Decimal("359500.00"),
                advance_tax_paid=Decimal("0.00"),
                rule_version="IN-FY26-27-SIMULATED",
                calculation_status="simulated",
            )
        )
        res_id = _seed_id("tax_reserve.fy2627")
        session.add(
            TaxReserve(
                id=res_id,
                user_id=user_id,
                financial_year="FY2026-27",
                target_amount=Decimal("240000.00"),
                target_date=date(2027, 3, 15),
                status="active",
            )
        )
        session.flush()
        session.add(
            TaxReserveAllocation(
                id=_seed_id("tax_alloc.fy2627"),
                user_id=user_id,
                tax_reserve_id=res_id,
                account_id=_seed_id("account.acc_sbi_tax"),
                allocated_amount=Decimal("195000.00"),
                allocation_date=date(2026, 12, 18),
            )
        )

    return counts


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.app_env != "development":
        raise RuntimeError("Seed script may only run when APP_ENV=development.")

    manager = get_database_manager()
    for session in manager.create_session():
        counts = seed_development_data(session)
        logger.info("Seed completed: %s", counts)


if __name__ == "__main__":
    main()
