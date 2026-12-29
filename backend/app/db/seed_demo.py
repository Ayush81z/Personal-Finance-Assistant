"""Idempotent demo user seed script covering all Fiscally features.

Creates (or updates password for) ``demo@fiscally.in`` with password
``123456789012`` and populates 6 full months of financial history so every
page — Overview, Transactions, Documents, PySpark Monthly Analytics, Forecasts,
Risk Classification, Clustering, Tax Engine, Assets/Liabilities/Goals, Action
Plans, and Reports — displays rich, realistic data immediately.

Usage (from ``backend/``):
    python -m app.db.seed_demo
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import NAMESPACE_DNS, UUID, uuid5

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db import models as _models  # noqa: F401
from app.db.session import get_database_manager
from app.modules.auth.security import hash_password
from app.modules.documents.models import DataSource, Document, DocumentIncomeSourceLink, ImportBatch
from app.modules.etl.models import MonthlyAnalytics
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    IncomeSource,
    RecurringCommitment,
    Transaction,
    TransactionCategory,
)
from app.modules.intelligence.models import (
    ActionPlan,
    ActionTask,
    TaxAssessment,
    TaxReserve,
    TaxReserveAllocation,
)
from app.modules.twin.models import (
    Asset,
    AssetValuation,
    FinancialGoal,
    GoalAllocation,
    Liability,
    LiabilityBalanceSnapshot,
)
from app.modules.users.models import User, UserPreference

logger = get_logger(__name__)

DEMO_EMAIL = "demo@fiscally.in"
DEMO_PASSWORD = "123456789012"
DEMO_NAME = "Priya Sharma"


def _sid(key: str) -> UUID:
    return uuid5(NAMESPACE_DNS, f"fiscally.demo.{key}")


def seed_demo_user(session: Session) -> dict[str, object]:
    """Idempotently seed the complete demo user profile."""
    existing_user = session.scalar(select(User).where(User.email == DEMO_EMAIL))
    if existing_user is None:
        user_id = _sid("user.priya")
        user = User(
            id=user_id,
            full_name=DEMO_NAME,
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            is_active=True,
            employment_type="salaried_and_freelance",
            tax_residence="India",
        )
        session.add(user)
    else:
        user_id = existing_user.id
        existing_user.password_hash = hash_password(DEMO_PASSWORD)
        existing_user.is_active = True
    session.flush()

    if session.scalar(select(UserPreference).where(UserPreference.user_id == user_id)) is None:
        session.add(
            UserPreference(
                id=_sid("pref.priya"),
                user_id=user_id,
                preferred_financial_year="FY2026-27",
                currency="INR",
                minimum_cash_reserve=Decimal("300000.00"),
                emergency_fund_months=6,
                notification_preferences={"obligation_alerts": True},
                ai_context_enabled=True,
            )
        )
    session.flush()

    # Categories (reuse existing system categories by name when present)
    cat_specs = [
        ("emp_inc", "Employment Income", "income"),
        ("free_inc", "Freelance Income", "income"),
        ("housing", "Housing & Rent", "essential_expense"),
        ("utilities", "Utilities", "essential_expense"),
        ("groceries", "Groceries & Household", "essential_expense"),
        ("software", "Software & Cloud", "discretionary_expense"),
        ("travel", "Travel & Dining", "discretionary_expense"),
        ("insurance", "Insurance & Health", "recurring_commitment"),
        ("sip", "Savings & Investments", "investment_allocation"),
        ("debt", "Loan EMI", "debt_repayment"),
        ("transfer", "Internal Transfer", "internal_transfer"),
    ]
    cat_ids: dict[str, UUID] = {}
    for c_key, c_name, c_type in cat_specs:
        found = session.scalar(
            select(TransactionCategory).where(
                TransactionCategory.name == c_name,
                TransactionCategory.user_id.is_(None),
            )
        )
        if found is None:
            cid = _sid(f"cat.{c_key}")
            found = session.get(TransactionCategory, cid)
            if found is None:
                found = TransactionCategory(
                    id=cid,
                    user_id=None,
                    name=c_name,
                    category_type=c_type,
                )
                session.add(found)
                session.flush()
        cat_ids[c_key] = found.id

    # Accounts
    account_specs = [
        ("hdfc_sal", "HDFC Salary Account", "HDFC Bank", "checking", "•••• 5210", Decimal("340000.00")),
        ("icici_sav", "ICICI Savings Account", "ICICI Bank", "savings", "•••• 8842", Decimal("225000.00")),
        ("sbi_tax", "SBI Tax Reserve Vault", "State Bank of India", "tax_reserve", "•••• 1190", Decimal("145000.00")),
        ("zerodha", "Zerodha Equity & MF", "Zerodha Coin", "investment", "•••• 7731", Decimal("920000.00")),
        ("hdfc_cc", "HDFC Millennia Card", "HDFC Bank", "credit_card", "•••• 4401", Decimal("-28500.00")),
    ]
    acc_ids: dict[str, UUID] = {}
    for key, name, inst, acc_type, masked, bal in account_specs:
        aid = _sid(f"acc.{key}")
        acc_ids[key] = aid
        if session.get(FinancialAccount, aid) is None:
            session.add(
                FinancialAccount(
                    id=aid,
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
                    id=_sid(f"acct_snap.{key}"),
                    user_id=user_id,
                    account_id=aid,
                    balance=bal,
                    balance_date=date(2026, 12, 28),
                    provenance="imported",
                )
            )
    session.flush()

    # Documents & Data Source
    ds_id = _sid("ds.hdfc")
    doc_specs = [
        ("doc_bank", "HDFC_Statement_Dec_2026.pdf", "bank_statement", "verified"),
        ("doc_pay", "Payslip_Dec_2026.pdf", "payslip", "verified"),
        ("doc_inv", "Zerodha_Holdings_Q4_2026.csv", "investment_statement", "needs_review"),
    ]
    for d_key, d_name, d_type, d_status in doc_specs:
        did = _sid(f"doc.{d_key}")
        if session.get(Document, did) is None:
            session.add(
                Document(
                    id=did,
                    user_id=user_id,
                    original_filename=d_name,
                    document_type=d_type,
                    file_size=18432,
                    processing_status="extracted",
                    verification_status=d_status,
                )
            )
    session.flush()

    if session.get(DataSource, ds_id) is None:
        session.add(
            DataSource(
                id=ds_id,
                user_id=user_id,
                source_name="HDFC Bank Monthly Statement",
                source_type="bank_account",
                linked_account_id=acc_ids["hdfc_sal"],
                status="active",
            )
        )
        session.add(
            ImportBatch(
                id=_sid("import.dec26"),
                user_id=user_id,
                source_id=ds_id,
                document_id=_sid("doc.doc_bank"),
                import_type="document_upload",
                processing_status="completed",
                total_records=10,
                accepted_records=9,
                duplicate_records=1,
                rejected_records=0,
                review_required_records=0,
            )
        )
    session.flush()

    # 6 full months (Jul 2026 - Dec 2026) of realistic transactions
    months = [
        (2026, 7, 135000, 22000, 32000, 4200, 11800, 6500, 4500, 18000, 20000),
        (2026, 8, 135000, 28000, 32000, 4400, 12400, 8900, 4800, 18000, 22000),
        (2026, 9, 138000, 18000, 32000, 4100, 13100, 5200, 6100, 18000, 22000),
        (2026, 10, 140000, 32000, 32000, 4600, 14800, 11200, 5400, 18000, 25000),
        (2026, 11, 140000, 26000, 32000, 4300, 12900, 9400, 4900, 18000, 25000),
        (2026, 12, 145000, 35000, 32000, 4700, 15200, 12800, 5600, 18000, 25000),
    ]

    txn_count = 0
    now_utc = datetime.now(UTC)
    monthly_analytics_rows: list[MonthlyAnalytics] = []
    prev_exp: Decimal | None = None
    exp_history: list[Decimal] = []

    for year, month, salary, freelance, rent, util, groc, travel, sw, emi, sip in months:
        mkey = f"{year:04d}-{month:02d}"
        month_txns = [
            ("salary", "hdfc_sal", "emp_inc", date(year, month, 1), f"Salary Credit — {mkey}", salary, "credit", "income", "verified"),
            ("freelance", "icici_sav", "free_inc", date(year, month, 12), f"Freelance Consulting — {mkey}", freelance, "credit", "income", "verified"),
            ("rent", "hdfc_sal", "housing", date(year, month, 3), "Apartment Rent", rent, "debit", "essential_expense", "verified"),
            ("util", "hdfc_sal", "utilities", date(year, month, 8), "Electricity & Broadband Bill", util, "debit", "essential_expense", "verified"),
            ("groc", "hdfc_sal", "groceries", date(year, month, 14), "BigBasket & DMart Groceries", groc, "debit", "essential_expense", "verified"),
            ("travel", "hdfc_cc", "travel", date(year, month, 19), "Swiggy / Zomato & Weekend Travel", travel, "debit", "discretionary_expense", "needs_review" if month == 12 else "verified"),
            ("sw", "hdfc_cc", "software", date(year, month, 22), "Cloud & Productivity Subscriptions", sw, "debit", "discretionary_expense", "needs_review" if month == 12 else "verified"),
            ("emi", "hdfc_sal", "debt", date(year, month, 5), "Car Loan EMI", emi, "debit", "debt_repayment", "verified"),
            ("sip", "hdfc_sal", "sip", date(year, month, 10), "Mutual Fund SIP Auto-Debit", sip, "debit", "investment_allocation", "verified"),
            ("ins", "hdfc_sal", "insurance", date(year, month, 16), "Health Insurance Monthly Reserve", 6500, "debit", "recurring_commitment", "verified"),
        ]

        for t_tag, acc_k, cat_k, t_date, desc, amt, direction, t_type, status in month_txns:
            tid = _sid(f"txn.{mkey}.{t_tag}")
            if session.get(Transaction, tid) is None:
                session.add(
                    Transaction(
                        id=tid,
                        user_id=user_id,
                        account_id=acc_ids[acc_k],
                        category_id=cat_ids[cat_k],
                        transaction_date=t_date,
                        description=desc,
                        amount=Decimal(str(amt)).quantize(Decimal("0.01")),
                        direction=direction,
                        transaction_type=t_type,
                        source_id=ds_id,
                        provenance="user_declared",
                        verification_status=status,
                    )
                )
                txn_count += 1

        total_inc = Decimal(salary + freelance).quantize(Decimal("0.01"))
        total_exp = Decimal(rent + util + groc + travel + sw + 6500).quantize(Decimal("0.01"))
        net_sav = total_inc - total_exp
        sav_rate = ((net_sav / total_inc) * 100).quantize(Decimal("0.01"))
        exp_history.append(total_exp)
        rolling_3m = (sum(exp_history[-3:]) / len(exp_history[-3:])).quantize(Decimal("0.01"))
        mom_pct = (
            float(((total_exp - prev_exp) / prev_exp * 100).quantize(Decimal("0.01")))
            if prev_exp is not None and prev_exp > 0
            else None
        )
        monthly_analytics_rows.append(
            MonthlyAnalytics(
                user_id=user_id,
                month_key=mkey,
                total_income=total_inc,
                total_expenditure=total_exp,
                net_savings=net_sav,
                savings_rate=sav_rate,
                transaction_count=len(month_txns),
                top_category="Housing & Rent",
                category_breakdown={
                    "Housing & Rent": str(Decimal(rent).quantize(Decimal("0.01"))),
                    "Groceries & Household": str(Decimal(groc).quantize(Decimal("0.01"))),
                    "Travel & Dining": str(Decimal(travel).quantize(Decimal("0.01"))),
                    "Insurance & Health": "6500.00",
                    "Software & Cloud": str(Decimal(sw).quantize(Decimal("0.01"))),
                    "Utilities": str(Decimal(util).quantize(Decimal("0.01"))),
                },
                ml_features={
                    "prev_month_expenditure": str(prev_exp) if prev_exp is not None else None,
                    "rolling_3m_avg_expenditure": str(rolling_3m),
                    "mom_expenditure_change_pct": mom_pct,
                },
                computed_at=now_utc,
            )
        )
        prev_exp = total_exp

    session.flush()

    # Refresh monthly_analytics for instant Forecasting right after login
    session.execute(delete(MonthlyAnalytics).where(MonthlyAnalytics.user_id == user_id))
    for ma in monthly_analytics_rows:
        session.add(ma)

    # Income sources
    inc_emp = _sid("inc.emp")
    if session.get(IncomeSource, inc_emp) is None:
        session.add(
            IncomeSource(
                id=inc_emp,
                user_id=user_id,
                account_id=acc_ids["hdfc_sal"],
                source_name="Primary Salary (Product Engineering)",
                income_type="employment",
                expected_gross_amount=Decimal("175000.00"),
                expected_net_amount=Decimal("145000.00"),
                expected_tds=Decimal("30000.00"),
                payment_frequency="monthly",
                status="active",
            )
        )
        session.flush()
        session.add(
            DocumentIncomeSourceLink(
                id=_sid("link.doc_pay_inc"),
                user_id=user_id,
                document_id=_sid("doc.doc_pay"),
                income_source_id=inc_emp,
            )
        )

    inc_free = _sid("inc.free")
    if session.get(IncomeSource, inc_free) is None:
        session.add(
            IncomeSource(
                id=inc_free,
                user_id=user_id,
                account_id=acc_ids["icici_sav"],
                source_name="Freelance Design Consulting",
                income_type="freelance",
                expected_gross_amount=Decimal("35000.00"),
                expected_net_amount=Decimal("31500.00"),
                expected_tds=Decimal("3500.00"),
                payment_frequency="monthly",
                status="active",
            )
        )

    # Recurring commitments
    commitments = [
        ("rent", "Apartment Rent", "rent", Decimal("32000.00"), date(2027, 1, 3), True),
        ("ins", "Health Insurance Family Floater", "insurance", Decimal("6500.00"), date(2027, 1, 16), True),
        ("car_emi", "Car Loan EMI", "loan_emi", Decimal("18000.00"), date(2027, 1, 5), True),
    ]
    for k, name, ctype, amt, due, mand in commitments:
        cid = _sid(f"comm.{k}")
        if session.get(RecurringCommitment, cid) is None:
            session.add(
                RecurringCommitment(
                    id=cid,
                    user_id=user_id,
                    account_id=acc_ids["hdfc_sal"],
                    commitment_name=name,
                    commitment_type=ctype,
                    amount=amt,
                    frequency="monthly",
                    next_due_date=due,
                    is_mandatory=mand,
                    status="active",
                )
            )

    # Assets & Liabilities
    assets = [
        ("mf", "Nifty 50 Index Mutual Funds", "mutual_fund", Decimal("650000.00"), Decimal("785000.00")),
        ("ppf", "Public Provident Fund (PPF)", "ppf", Decimal("280000.00"), Decimal("335000.00")),
    ]
    for k, name, atype, acq, curr in assets:
        aid = _sid(f"asset.{k}")
        if session.get(Asset, aid) is None:
            session.add(
                Asset(
                    id=aid,
                    user_id=user_id,
                    linked_account_id=acc_ids["zerodha"],
                    asset_name=name,
                    asset_type=atype,
                    acquisition_value=acq,
                    acquisition_date=date(2024, 4, 1),
                    ownership_percentage=Decimal("100.00"),
                    valuation_method="user_estimate",
                    status="active",
                )
            )
            session.flush()
            session.add(
                AssetValuation(
                    id=_sid(f"asset_val.{k}"),
                    user_id=user_id,
                    asset_id=aid,
                    estimated_value=curr,
                    valuation_date=date(2026, 12, 28),
                    provenance="user_declared",
                )
            )

    liabs = [
        ("car", "Car Loan — HDFC", "auto_loan", "HDFC Bank", Decimal("750000.00"), Decimal("460000.00"), Decimal("9.2500"), Decimal("18000.00")),
    ]
    for k, name, ltype, lender, orig, out, rate, emi in liabs:
        lid = _sid(f"liab.{k}")
        if session.get(Liability, lid) is None:
            session.add(
                Liability(
                    id=lid,
                    user_id=user_id,
                    linked_account_id=acc_ids["hdfc_sal"],
                    liability_name=name,
                    liability_type=ltype,
                    lender=lender,
                    original_principal=orig,
                    interest_rate=rate,
                    emi_amount=emi,
                    start_date=date(2024, 6, 1),
                    maturity_date=date(2029, 6, 1),
                    next_payment_date=date(2027, 1, 5),
                    status="active",
                )
            )
            session.flush()
            session.add(
                LiabilityBalanceSnapshot(
                    id=_sid(f"liab_snap.{k}"),
                    user_id=user_id,
                    liability_id=lid,
                    outstanding_principal=out,
                    balance_date=date(2026, 12, 28),
                    provenance="user_declared",
                )
            )

    # Financial Goals
    goals = [
        ("emerg", "6-Month Emergency Fund", Decimal("450000.00"), Decimal("225000.00"), date(2027, 9, 30), "high"),
        ("home", "Home Down Payment", Decimal("1500000.00"), Decimal("340000.00"), date(2029, 3, 31), "medium"),
    ]
    for k, name, target, alloc, tdate, prio in goals:
        gid = _sid(f"goal.{k}")
        if session.get(FinancialGoal, gid) is None:
            session.add(
                FinancialGoal(
                    id=gid,
                    user_id=user_id,
                    goal_name=name,
                    target_amount=target,
                    target_date=tdate,
                    priority=prio,
                    status="active",
                )
            )
            session.flush()
            session.add(
                GoalAllocation(
                    id=_sid(f"goal_alloc.{k}"),
                    user_id=user_id,
                    goal_id=gid,
                    account_id=acc_ids["icici_sav"],
                    allocated_amount=alloc,
                    allocation_date=date(2026, 12, 15),
                )
            )

    # Tax Assessment & Reserve
    tax_id = _sid("tax.fy2627")
    if session.get(TaxAssessment, tax_id) is None:
        session.add(
            TaxAssessment(
                id=tax_id,
                user_id=user_id,
                financial_year="FY2026-27",
                tax_regime="new",
                gross_income=Decimal("2520000.00"),
                eligible_deductions=Decimal("75000.00"),
                taxable_income=Decimal("2445000.00"),
                estimated_tax=Decimal("445640.00"),
                recorded_tds=Decimal("360000.00"),
                advance_tax_paid=Decimal("0.00"),
                rule_version="FY2026-27-new-v1",
                calculation_status="calculated",
            )
        )
        res_id = _sid("tax_res.fy2627")
        session.add(
            TaxReserve(
                id=res_id,
                user_id=user_id,
                financial_year="FY2026-27",
                target_amount=Decimal("200000.00"),
                target_date=date(2027, 3, 15),
                status="active",
            )
        )
        session.flush()
        session.add(
            TaxReserveAllocation(
                id=_sid("tax_alloc.fy2627"),
                user_id=user_id,
                tax_reserve_id=res_id,
                account_id=acc_ids["sbi_tax"],
                allocated_amount=Decimal("145000.00"),
                allocation_date=date(2026, 12, 18),
            )
        )

    # Action Plan
    plan_id = _sid("plan.ef")
    if session.get(ActionPlan, plan_id) is None:
        session.add(
            ActionPlan(
                id=plan_id,
                user_id=user_id,
                recommendation_id="emergency_fund_gap",
                recommendation_category="savings",
                title="Build 6-Month Emergency Fund",
                objective="Increase liquid savings buffer to ₹4,50,000 over 9 months.",
                expected_outcome={"target_emergency_months": 6, "monthly_savings_needed": 25000},
                target_amount=Decimal("450000.00"),
                monthly_contribution=Decimal("25000.00"),
                duration_months=9,
                approval_status="approved",
                execution_status="in_progress",
                approved_at=now_utc,
                target_date=date(2027, 9, 30),
            )
        )
        session.flush()
        session.add(
            ActionTask(
                id=_sid("task.ef1"),
                action_plan_id=plan_id,
                task_description="Automate ₹25,000 monthly transfer to ICICI Savings Account",
                target_amount=Decimal("25000.00"),
                due_date=date(2027, 1, 5),
                completion_status="pending",
                verification_status="unverified",
            )
        )

    session.flush()
    return {
        "email": DEMO_EMAIL,
        "password": DEMO_PASSWORD,
        "user_id": str(user_id),
        "new_transactions_added": txn_count,
        "monthly_analytics_months": len(monthly_analytics_rows),
    }


def main() -> None:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    settings = get_settings()
    configure_logging(settings.log_level)
    urls = settings.migration_database_urls
    if not urls:
        raise RuntimeError("No database URL configured.")

    for label, url in (
        ("primary", settings.primary_database_url),
        ("fallback", settings.fallback_database_url),
    ):
        if not url:
            continue
        engine = create_engine(url, pool_pre_ping=True)
        factory = sessionmaker(bind=engine, expire_on_commit=False)
        try:
            with factory() as session:
                result = seed_demo_user(session)
                session.commit()
                logger.info("Demo seed completed target=%s: %s", label, result)
                print(f"[{label}] {result}")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
