from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from app.core.exceptions import InvalidRequestError, ResourceNotFoundError
from app.core.pagination import PaginatedResponse, PaginationParams, round_money
from app.modules.finance.models import (
    FinancialAccount,
    IncomeSource,
    RecurringCommitment,
    Transaction,
    TransactionCategory,
)
from app.modules.finance.repository import FinanceRepository
from app.modules.finance.schemas import CommitmentResponse, IncomeSourceResponse
from app.modules.finance.service import CONSUMPTION_TYPES, FinanceService
from app.modules.genai.models import FinancialReport, GeneratedContent
from app.modules.intelligence.models import (
    ActionPlan,
    ActionTask,
    FinancialScenario,
    FinancialSnapshot,
    ForecastRun,
    ForecastValue,
    ScenarioStrategy,
    TaxAssessment,
    TaxReserve,
    TaxReserveAllocation,
)
from app.modules.intelligence.schemas import (
    ActionPlanResponse,
    ActionTaskItem,
    CashflowPeriodPoint,
    CashflowSummaryResponse,
    CategoryBreakdownItem,
    FinancialReportResponse,
    FinancialScenarioResponse,
    FinancialTwinStateResponse,
    ForecastRunResponse,
    ForecastValueItem,
    GeneratedContentResponse,
    NetWorthHistoryResponse,
    NetWorthSnapshotItem,
    OverviewSummaryResponse,
    ScenarioStrategyItem,
    TaxAssessmentResponse,
    TaxReserveResponse,
    TwinAssetAllocationItem,
    TwinHealthIndicator,
    TwinMonthlyCashflowSummary,
    TwinMonthlyTrendPoint,
)
from app.modules.twin.models import GoalAllocation
from app.modules.twin.repository import TwinRepository
from app.modules.twin.service import TwinService
from app.modules.users.models import UserPreference
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

SAVINGS_DEFINITION = (
    "received_income - consumption_expenditure - interest_expenditure "
    "(excludes internal_transfer, investment_allocation, credit_card_repayment, and debt principal)"
)

LIQUID_ASSET_TYPES = {
    "equity",
    "equity / mutual funds",
    "mutual_fund",
    "etf",
    "stock",
    "stocks",
    "gold",
    "fd",
    "fixed_deposit",
    "cash",
    "liquid",
}

FREQUENCY_TO_MONTHLY = {
    "monthly": Decimal("1"),
    "quarterly": Decimal("1") / Decimal("3"),
    "annual": Decimal("1") / Decimal("12"),
}


class IntelligenceService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._finance_repo = FinanceRepository(session)
        self._twin_repo = TwinRepository(session)
        self._finance_svc = FinanceService(session, self._finance_repo)
        self._twin_svc = TwinService(session, self._twin_repo, self._finance_repo)

    def _compute_position_totals(self, user_id: UUID) -> dict:
        accounts = list(
            self._session.scalars(
                select(FinancialAccount).where(
                    FinancialAccount.user_id == user_id,
                    FinancialAccount.archived_at.is_(None),
                )
            )
        )
        account_responses = [self._finance_svc._to_account_response(user_id, a) for a in accounts]

        total_assets = Decimal("0.00")
        total_liabilities = Decimal("0.00")
        liquid_assets = Decimal("0.00")
        illiquid_assets = Decimal("0.00")
        cash_gross = Decimal("0.00")
        has_cash_account_snapshot = False
        allocation_buckets: dict[tuple[str, str], Decimal] = {}
        missing_info: list[str] = []

        def _add_bucket(category: str, liquidity: str, amount: Decimal) -> None:
            if amount <= 0:
                return
            key = (category, liquidity)
            allocation_buckets[key] = allocation_buckets.get(key, Decimal("0.00")) + amount

        for acc in account_responses:
            bal = (
                acc.calculated_balance
                if acc.calculated_balance is not None
                else acc.recorded_balance
            )
            if bal is None:
                missing_info.append(
                    f"Account '{acc.account_name}' has no recorded balance snapshot."
                )
                continue
            if acc.account_type == "credit_card" or bal < 0:
                total_liabilities += abs(bal)
            else:
                total_assets += bal
                liquid_assets += bal
                if acc.account_type in {"checking", "current", "savings", "cash"}:
                    cash_gross += bal
                    has_cash_account_snapshot = True
                    _add_bucket("Cash & Bank", "liquid", bal)
                elif acc.account_type == "tax_reserve":
                    _add_bucket("Tax Reserve", "liquid", bal)
                elif acc.account_type == "investment":
                    _add_bucket("Investment Accounts", "liquid", bal)
                else:
                    _add_bucket("Other Accounts", "liquid", bal)

        # Non-account assets & liabilities (prevents double counting account-backed items)
        assets_rows, _ = self._twin_repo.list_assets(user_id, offset=0, limit=500)
        asset_responses = [self._twin_svc._to_asset_response(user_id, a) for a in assets_rows]
        for ast in asset_responses:
            if ast.linked_account_id is not None:
                continue
            if ast.current_effective_value is None:
                missing_info.append(f"Asset '{ast.asset_name}' has no recorded valuation.")
                continue
            val = ast.current_effective_value
            total_assets += val
            is_liquid = ast.asset_type.strip().lower() in LIQUID_ASSET_TYPES
            liquidity = "liquid" if is_liquid else "illiquid"
            if is_liquid:
                liquid_assets += val
            else:
                illiquid_assets += val
            _add_bucket(ast.asset_type, liquidity, val)

        liab_rows, _ = self._twin_repo.list_liabilities(user_id, offset=0, limit=500)
        liab_responses = [
            self._twin_svc._to_liability_response(user_id, l_row) for l_row in liab_rows
        ]
        for liab in liab_responses:
            if liab.linked_account_id is not None:
                continue
            if liab.current_outstanding_principal is None:
                missing_info.append(f"Liability '{liab.liability_name}' has no balance snapshot.")
                continue
            total_liabilities += liab.current_outstanding_principal

        goal_reserved = Decimal(
            self._session.scalar(
                select(func.coalesce(func.sum(GoalAllocation.allocated_amount), 0)).where(
                    GoalAllocation.user_id == user_id
                )
            )
            or 0
        )
        tax_reserved = Decimal(
            self._session.scalar(
                select(func.coalesce(func.sum(TaxReserveAllocation.allocated_amount), 0)).where(
                    TaxReserveAllocation.user_id == user_id
                )
            )
            or 0
        )
        reserved_cash = round_money(goal_reserved + tax_reserved)
        available_cash = round_money(max(Decimal("0.00"), cash_gross - reserved_cash))

        total_assets_r = round_money(total_assets)
        total_liab_r = round_money(total_liabilities)
        net_worth_r = round_money(total_assets_r - total_liab_r)
        liquid_assets_r = round_money(liquid_assets)
        illiquid_assets_r = round_money(illiquid_assets)

        asset_allocation = [
            TwinAssetAllocationItem(
                category=cat,
                amount=round_money(amt),
                percentage=(
                    round_money((amt / total_assets_r) * Decimal("100"))
                    if total_assets_r > 0
                    else Decimal("0.00")
                ),
                liquidity=liq,  # type: ignore[arg-type]
            )
            for (cat, liq), amt in sorted(
                allocation_buckets.items(), key=lambda kv: kv[1], reverse=True
            )
        ]

        return {
            "account_responses": account_responses,
            "asset_responses": asset_responses,
            "liab_responses": liab_responses,
            "total_assets": total_assets_r,
            "total_liabilities": total_liab_r,
            "net_worth": net_worth_r,
            "available_cash": available_cash,
            "reserved_cash": reserved_cash,
            "liquid_assets": liquid_assets_r,
            "illiquid_assets": illiquid_assets_r,
            "asset_allocation": asset_allocation,
            "has_cash_account_snapshot": has_cash_account_snapshot,
            "missing_info": missing_info,
        }

    def get_cashflow_summary(
        self, user_id: UUID, *, start_date: date, end_date: date
    ) -> CashflowSummaryResponse:
        if end_date < start_date:
            raise InvalidRequestError("end_date cannot precede start_date.")

        summary = self._finance_svc.get_transactions_summary(
            user_id, date_from=start_date, date_to=end_date
        )
        savings_amount = round_money(
            summary.received_income - summary.consumption_expenditure - summary.interest_expenditure
        )
        savings_rate: Decimal | None = None
        if summary.received_income > 0:
            savings_rate = round_money((savings_amount / summary.received_income) * Decimal("100"))

        cat_rows = self._session.execute(
            select(
                Transaction.category_id,
                func.coalesce(TransactionCategory.name, "Uncategorised"),
                Transaction.transaction_type,
                func.coalesce(func.sum(Transaction.amount), 0),
            )
            .outerjoin(TransactionCategory, Transaction.category_id == TransactionCategory.id)
            .where(
                Transaction.user_id == user_id,
                Transaction.archived_at.is_(None),
                Transaction.provenance != "simulated",
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date,
            )
            .group_by(
                Transaction.category_id, TransactionCategory.name, Transaction.transaction_type
            )
            .order_by(func.sum(Transaction.amount).desc())
        ).all()

        breakdown = [
            CategoryBreakdownItem(
                category_id=cid,
                category_name=cname,
                transaction_type=ttype,
                total_amount=round_money(Decimal(total)),
            )
            for cid, cname, ttype, total in cat_rows
        ]

        month_expr = func.to_char(Transaction.transaction_date, "YYYY-MM")
        from sqlalchemy import case as sa_case

        series_rows = self._session.execute(
            select(
                month_expr.label("period"),
                func.coalesce(
                    func.sum(
                        sa_case(
                            (Transaction.transaction_type == "income", Transaction.amount), else_=0
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        sa_case(
                            (
                                Transaction.transaction_type.in_(CONSUMPTION_TYPES),
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.archived_at.is_(None),
                Transaction.provenance != "simulated",
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date,
            )
            .group_by(month_expr)
            .order_by(month_expr.asc())
        ).all()

        series = [
            CashflowPeriodPoint(
                period=p,
                received_income=round_money(Decimal(inc)),
                consumption_expenditure=round_money(Decimal(exp)),
                net_cash_movement=round_money(Decimal(inc) - Decimal(exp)),
            )
            for p, inc, exp in series_rows
        ]

        return CashflowSummaryResponse(
            start_date=start_date,
            end_date=end_date,
            received_income=summary.received_income,
            consumption_expenditure=summary.consumption_expenditure,
            interest_expenditure=summary.interest_expenditure,
            investment_contributions=summary.investment_contributions,
            debt_principal_repayments=summary.debt_principal_repayments,
            internal_transfers=summary.internal_transfers,
            net_cash_movement=summary.net_cash_movement,
            savings_amount=savings_amount,
            savings_rate=savings_rate,
            savings_definition=SAVINGS_DEFINITION,
            category_breakdown=breakdown,
            series=series,
        )

    def get_overview_summary(self, user_id: UUID) -> OverviewSummaryResponse:
        pos = self._compute_position_totals(user_id)
        today = date.today()
        period_start = today.replace(day=1)
        cashflow = self.get_cashflow_summary(user_id, start_date=period_start, end_date=today)

        upcoming_rows = list(
            self._session.scalars(
                select(RecurringCommitment).where(
                    RecurringCommitment.user_id == user_id,
                    RecurringCommitment.archived_at.is_(None),
                    RecurringCommitment.status == "active",
                    RecurringCommitment.next_due_date >= today,
                    RecurringCommitment.next_due_date <= today + timedelta(days=30),
                )
            )
        )
        upcoming_total = round_money(sum((c.amount for c in upcoming_rows), Decimal("0.00")))

        goal_rows, _ = self._twin_repo.list_goals(user_id, offset=0, limit=100)
        goal_resps = [self._twin_svc._to_goal_response(user_id, g) for g in goal_rows]
        avg_pct = (
            round_money(
                sum((g.completion_percentage for g in goal_resps), Decimal("0.00"))
                / Decimal(len(goal_resps))
            )
            if goal_resps
            else Decimal("0.00")
        )

        return OverviewSummaryResponse(
            recorded_net_worth=pos["net_worth"],
            recorded_total_assets=pos["total_assets"],
            recorded_total_liabilities=pos["total_liabilities"],
            available_cash=pos["available_cash"],
            reserved_cash=pos["reserved_cash"],
            period_start=period_start,
            period_end=today,
            period_received_income=cashflow.received_income,
            period_consumption_expenditure=cashflow.consumption_expenditure,
            period_savings=cashflow.savings_amount,
            upcoming_commitments_count=len(upcoming_rows),
            upcoming_commitments_total=upcoming_total,
            active_goals_count=len(goal_resps),
            average_goal_completion_percentage=avg_pct,
            data_coverage_notes=pos["missing_info"]
            or ["All active accounts and assets have recorded balances."],
            as_of=datetime.now(UTC),
        )

    def _compute_monthly_trends(self, user_id: UUID) -> list[TwinMonthlyTrendPoint]:
        month_expr = func.to_char(Transaction.transaction_date, "YYYY-MM")
        rows = self._session.execute(
            select(
                month_expr.label("period"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.transaction_type == "income", Transaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type.in_(CONSUMPTION_TYPES),
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type == "debt_repayment",
                                func.coalesce(Transaction.interest_amount, 0),
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.archived_at.is_(None),
                Transaction.provenance != "simulated",
            )
            .group_by(month_expr)
            .order_by(month_expr.asc())
        ).all()

        return [
            TwinMonthlyTrendPoint(
                period=p,
                received_income=round_money(Decimal(inc)),
                consumption_expenditure=round_money(Decimal(exp)),
                interest_expenditure=round_money(Decimal(interest)),
                savings_amount=round_money(Decimal(inc) - Decimal(exp) - Decimal(interest)),
            )
            for p, inc, exp, interest in rows[-12:]
        ]

    def _compute_monthly_cashflow(
        self,
        user_id: UUID,
        inc_rows: list[IncomeSource],
        com_rows: list[RecurringCommitment],
        liab_responses: list,
    ) -> TwinMonthlyCashflowSummary:
        today = date.today()
        period_start = today.replace(day=1)
        summary = self._finance_svc.get_transactions_summary(
            user_id, date_from=period_start, date_to=today
        )

        # Essential vs discretionary split for observed current-month transactions
        split_row = self._session.execute(
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type.in_(
                                    ("essential_expense", "recurring_commitment")
                                ),
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Transaction.transaction_type == "discretionary_expense",
                                Transaction.amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
            ).where(
                Transaction.user_id == user_id,
                Transaction.archived_at.is_(None),
                Transaction.provenance != "simulated",
                Transaction.transaction_date >= period_start,
                Transaction.transaction_date <= today,
            )
        ).one()

        has_observed = summary.transaction_count > 0
        actual_income = summary.received_income if has_observed else None
        actual_expenditure = (
            round_money(summary.consumption_expenditure + summary.interest_expenditure)
            if has_observed
            else None
        )
        essential_expenses = round_money(Decimal(split_row[0])) if has_observed else None
        discretionary_expenses = round_money(Decimal(split_row[1])) if has_observed else None
        interest_expenditure = summary.interest_expenditure if has_observed else None
        monthly_surplus = (
            round_money(actual_income - actual_expenditure)
            if actual_income is not None and actual_expenditure is not None
            else None
        )

        expected_income = round_money(
            sum(
                (
                    i.expected_net_amount * FREQUENCY_TO_MONTHLY[i.payment_frequency]
                    for i in inc_rows
                    if i.status == "active" and i.payment_frequency in FREQUENCY_TO_MONTHLY
                ),
                Decimal("0.00"),
            )
        )
        expected_commitments = round_money(
            sum(
                (
                    c.amount * FREQUENCY_TO_MONTHLY[c.frequency]
                    for c in com_rows
                    if c.status == "active" and c.frequency in FREQUENCY_TO_MONTHLY
                ),
                Decimal("0.00"),
            )
        )
        monthly_debt_emi = round_money(
            sum(
                (
                    liab.emi_amount
                    for liab in liab_responses
                    if liab.status == "active" and liab.emi_amount is not None
                ),
                Decimal("0.00"),
            )
        )

        return TwinMonthlyCashflowSummary(
            period_start=period_start,
            period_end=today,
            actual_income=actual_income,
            expected_income=expected_income,
            actual_expenditure=actual_expenditure,
            essential_expenses=essential_expenses,
            discretionary_expenses=discretionary_expenses,
            interest_expenditure=interest_expenditure,
            expected_commitments=expected_commitments,
            monthly_debt_emi=monthly_debt_emi,
            monthly_surplus=monthly_surplus,
            excluded_transfers=summary.internal_transfers,
            excluded_investments=summary.investment_contributions,
            excluded_debt_principal=summary.debt_principal_repayments,
        )

    def _compute_health_indicators(
        self,
        user_id: UUID,
        pos: dict,
        cashflow: TwinMonthlyCashflowSummary,
        goal_resps: list,
    ) -> list[TwinHealthIndicator]:
        prefs = self._session.scalar(
            select(UserPreference).where(UserPreference.user_id == user_id)
        )
        target_emergency_months = Decimal(prefs.emergency_fund_months if prefs else 6)

        indicators: list[TwinHealthIndicator] = []

        # 1. Savings Rate
        if (
            cashflow.actual_income is not None
            and cashflow.actual_income > 0
            and cashflow.monthly_surplus is not None
        ):
            sr = round_money((cashflow.monthly_surplus / cashflow.actual_income) * Decimal("100"))
            sr_status = "good" if sr >= 20 else ("moderate" if sr >= 10 else "attention")
            indicators.append(
                TwinHealthIndicator(
                    key="savings_rate",
                    label="Savings Rate",
                    value=sr,
                    unit="percent",
                    status=sr_status,
                    explanation="Observed current-month surplus divided by received income.",
                )
            )
        else:
            indicators.append(
                TwinHealthIndicator(
                    key="savings_rate",
                    label="Savings Rate",
                    value=None,
                    unit="percent",
                    status="unavailable",
                    unavailable_reason="No observed income recorded in the current month.",
                    explanation="Observed current-month surplus divided by received income.",
                )
            )

        # 2. Emergency Fund Coverage
        expense_baseline: Decimal | None = None
        if cashflow.actual_expenditure is not None and cashflow.actual_expenditure > 0:
            expense_baseline = cashflow.actual_expenditure
        elif cashflow.expected_commitments > 0:
            expense_baseline = cashflow.expected_commitments

        if pos["has_cash_account_snapshot"] and expense_baseline is not None and expense_baseline > 0:
            efc = round_money(pos["available_cash"] / expense_baseline)
            efc_status = (
                "good"
                if efc >= target_emergency_months
                else ("moderate" if efc >= target_emergency_months / Decimal("2") else "attention")
            )
            indicators.append(
                TwinHealthIndicator(
                    key="emergency_fund_coverage",
                    label="Emergency Fund Coverage",
                    value=efc,
                    unit="months",
                    status=efc_status,
                    explanation=(
                        f"Unreserved cash divided by monthly expense baseline (target: {target_emergency_months} months)."
                    ),
                )
            )
        else:
            reason = (
                "No cash or bank account balance snapshots recorded."
                if not pos["has_cash_account_snapshot"]
                else "No observed monthly expenses or active commitments to establish a baseline."
            )
            indicators.append(
                TwinHealthIndicator(
                    key="emergency_fund_coverage",
                    label="Emergency Fund Coverage",
                    value=None,
                    unit="months",
                    status="unavailable",
                    unavailable_reason=reason,
                    explanation="Unreserved cash divided by monthly expense baseline.",
                )
            )

        # 3. Debt-to-Income Ratio
        income_baseline: Decimal | None = None
        if cashflow.actual_income is not None and cashflow.actual_income > 0:
            income_baseline = cashflow.actual_income
        elif cashflow.expected_income > 0:
            income_baseline = cashflow.expected_income

        active_liabs = [liab for liab in pos["liab_responses"] if liab.status == "active"]
        missing_emi = any(liab.emi_amount is None for liab in active_liabs)
        if income_baseline is None:
            indicators.append(
                TwinHealthIndicator(
                    key="debt_to_income_ratio",
                    label="Debt-to-Income Ratio",
                    value=None,
                    unit="percent",
                    status="unavailable",
                    unavailable_reason="No observed or expected monthly income available.",
                    explanation="Monthly debt EMI obligations divided by monthly income.",
                )
            )
        elif active_liabs and missing_emi and cashflow.monthly_debt_emi == 0:
            indicators.append(
                TwinHealthIndicator(
                    key="debt_to_income_ratio",
                    label="Debt-to-Income Ratio",
                    value=None,
                    unit="percent",
                    status="unavailable",
                    unavailable_reason="Active liabilities are missing monthly EMI amounts.",
                    explanation="Monthly debt EMI obligations divided by monthly income.",
                )
            )
        else:
            dti = round_money((cashflow.monthly_debt_emi / income_baseline) * Decimal("100"))
            dti_status = "good" if dti <= 20 else ("moderate" if dti <= 36 else "attention")
            indicators.append(
                TwinHealthIndicator(
                    key="debt_to_income_ratio",
                    label="Debt-to-Income Ratio",
                    value=dti,
                    unit="percent",
                    status=dti_status,
                    explanation="Monthly debt EMI obligations divided by monthly income.",
                )
            )

        # 4. Debt-to-Asset Ratio
        if pos["total_assets"] > 0:
            dta = round_money((pos["total_liabilities"] / pos["total_assets"]) * Decimal("100"))
            dta_status = "good" if dta <= 30 else ("moderate" if dta <= 60 else "attention")
            indicators.append(
                TwinHealthIndicator(
                    key="debt_to_asset_ratio",
                    label="Debt-to-Asset Ratio",
                    value=dta,
                    unit="percent",
                    status=dta_status,
                    explanation="Total recorded liabilities divided by total recorded assets.",
                )
            )
        else:
            indicators.append(
                TwinHealthIndicator(
                    key="debt_to_asset_ratio",
                    label="Debt-to-Asset Ratio",
                    value=None,
                    unit="percent",
                    status="unavailable",
                    unavailable_reason="Total recorded assets must be greater than zero.",
                    explanation="Total recorded liabilities divided by total recorded assets.",
                )
            )

        # 5. Goal Progress
        active_goals = [g for g in goal_resps if g.status == "active"]
        if active_goals:
            gp = round_money(
                sum((g.completion_percentage for g in active_goals), Decimal("0.00"))
                / Decimal(len(active_goals))
            )
            gp_status = "good" if gp >= 50 else ("moderate" if gp >= 20 else "attention")
            indicators.append(
                TwinHealthIndicator(
                    key="goal_progress",
                    label="Goal Progress",
                    value=gp,
                    unit="percent",
                    status=gp_status,
                    explanation="Average funding completion across active financial goals.",
                )
            )
        else:
            indicators.append(
                TwinHealthIndicator(
                    key="goal_progress",
                    label="Goal Progress",
                    value=None,
                    unit="percent",
                    status="unavailable",
                    unavailable_reason="No active financial goals created.",
                    explanation="Average funding completion across active financial goals.",
                )
            )

        # 6. Available Unreserved Cash
        if pos["has_cash_account_snapshot"]:
            cash_status = "good" if pos["available_cash"] > 0 else "attention"
            indicators.append(
                TwinHealthIndicator(
                    key="available_unreserved_cash",
                    label="Available Unreserved Cash",
                    value=pos["available_cash"],
                    unit="currency",
                    status=cash_status,
                    explanation="Liquid cash across bank/cash accounts minus goal and tax reserves.",
                )
            )
        else:
            indicators.append(
                TwinHealthIndicator(
                    key="available_unreserved_cash",
                    label="Available Unreserved Cash",
                    value=None,
                    unit="currency",
                    status="unavailable",
                    unavailable_reason="No cash or bank account balance snapshots recorded.",
                    explanation="Liquid cash across bank/cash accounts minus goal and tax reserves.",
                )
            )

        return indicators

    def get_financial_twin_state(self, user_id: UUID) -> FinancialTwinStateResponse:
        pos = self._compute_position_totals(user_id)
        inc_rows = list(
            self._session.scalars(
                select(IncomeSource).where(
                    IncomeSource.user_id == user_id, IncomeSource.archived_at.is_(None)
                )
            )
        )
        com_rows = list(
            self._session.scalars(
                select(RecurringCommitment).where(
                    RecurringCommitment.user_id == user_id,
                    RecurringCommitment.archived_at.is_(None),
                )
            )
        )
        goal_rows, _ = self._twin_repo.list_goals(user_id, offset=0, limit=100)
        goal_resps = [self._twin_svc._to_goal_response(user_id, g) for g in goal_rows]

        monthly_cashflow = self._compute_monthly_cashflow(
            user_id, inc_rows, com_rows, pos["liab_responses"]
        )
        health_indicators = self._compute_health_indicators(
            user_id, pos, monthly_cashflow, goal_resps
        )
        monthly_trends = self._compute_monthly_trends(user_id)

        return FinancialTwinStateResponse(
            accounts=pos["account_responses"],
            assets=pos["asset_responses"],
            liabilities=pos["liab_responses"],
            income_sources=[IncomeSourceResponse.model_validate(i) for i in inc_rows],
            recurring_commitments=[CommitmentResponse.model_validate(c) for c in com_rows],
            goals=goal_resps,
            recorded_total_assets=pos["total_assets"],
            recorded_total_liabilities=pos["total_liabilities"],
            recorded_net_worth=pos["net_worth"],
            available_cash=pos["available_cash"],
            available_unreserved_cash=pos["available_cash"],
            reserved_cash=pos["reserved_cash"],
            liquid_assets=pos["liquid_assets"],
            illiquid_assets=pos["illiquid_assets"],
            asset_allocation=pos["asset_allocation"],
            monthly_cashflow=monthly_cashflow,
            health_indicators=health_indicators,
            monthly_trends=monthly_trends,
            data_coverage_notes=[
                "Authoritative totals exclude simulated records, account-backed duplicates, internal transfers, investment allocations, credit card repayments, and debt principal."
            ],
            missing_or_stale_info=pos["missing_info"],
            as_of=datetime.now(UTC),
        )

    def get_net_worth_history(self, user_id: UUID) -> NetWorthHistoryResponse:
        snaps = list(
            self._session.scalars(
                select(FinancialSnapshot)
                .where(FinancialSnapshot.user_id == user_id)
                .order_by(FinancialSnapshot.snapshot_date.asc(), FinancialSnapshot.id.asc())
            )
        )
        monthly_trends = self._compute_monthly_trends(user_id)
        return NetWorthHistoryResponse(
            snapshots=[NetWorthSnapshotItem.model_validate(s) for s in snaps],
            monthly_trends=monthly_trends,
            missing_periods_note=(
                "Only persisted snapshots and observed transaction months are returned; missing periods are not interpolated or fabricated."
            ),
        )

    # --- Read-Only Intelligence & GenAI Persistence ---
    def list_forecasts(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[ForecastRunResponse]:
        base = select(ForecastRun).where(ForecastRun.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ForecastRun.generated_at.desc(), ForecastRun.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[ForecastRunResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get_forecast(self, user_id: UUID, forecast_id: UUID) -> ForecastRunResponse:
        run = self._session.scalar(
            select(ForecastRun).where(ForecastRun.id == forecast_id, ForecastRun.user_id == user_id)
        )
        if run is None:
            raise ResourceNotFoundError("Forecast run not found.")
        vals = list(
            self._session.scalars(
                select(ForecastValue)
                .where(ForecastValue.forecast_run_id == run.id)
                .order_by(ForecastValue.forecast_date.asc())
            )
        )
        resp = ForecastRunResponse.model_validate(run)
        resp.values = [ForecastValueItem.model_validate(v) for v in vals]
        return resp

    def list_tax_assessments(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[TaxAssessmentResponse]:
        base = select(TaxAssessment).where(TaxAssessment.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(TaxAssessment.calculated_at.desc(), TaxAssessment.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[TaxAssessmentResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def list_tax_reserves(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[TaxReserveResponse]:
        base = select(TaxReserve).where(TaxReserve.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(TaxReserve.target_date.asc(), TaxReserve.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        items: list[TaxReserveResponse] = []
        for res in rows:
            funded = round_money(
                Decimal(
                    self._session.scalar(
                        select(
                            func.coalesce(func.sum(TaxReserveAllocation.allocated_amount), 0)
                        ).where(
                            TaxReserveAllocation.user_id == user_id,
                            TaxReserveAllocation.tax_reserve_id == res.id,
                        )
                    )
                    or 0
                )
            )
            shortfall = round_money(max(Decimal("0.00"), res.target_amount - funded))
            items.append(
                TaxReserveResponse(
                    id=res.id,
                    user_id=res.user_id,
                    financial_year=res.financial_year,
                    target_amount=res.target_amount,
                    funded_amount=funded,
                    remaining_shortfall=shortfall,
                    target_date=res.target_date,
                    status=res.status,
                )
            )
        return PaginatedResponse.create(
            items=items, total=total, page=params.page, page_size=params.page_size
        )

    def list_scenarios(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[FinancialScenarioResponse]:
        base = select(FinancialScenario).where(FinancialScenario.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(FinancialScenario.created_at.desc(), FinancialScenario.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[FinancialScenarioResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get_scenario(self, user_id: UUID, scenario_id: UUID) -> FinancialScenarioResponse:
        scen = self._session.scalar(
            select(FinancialScenario).where(
                FinancialScenario.id == scenario_id, FinancialScenario.user_id == user_id
            )
        )
        if scen is None:
            raise ResourceNotFoundError("Financial scenario not found.")
        strats = list(
            self._session.scalars(
                select(ScenarioStrategy).where(ScenarioStrategy.scenario_id == scen.id)
            )
        )
        resp = FinancialScenarioResponse.model_validate(scen)
        resp.strategies = [ScenarioStrategyItem.model_validate(s) for s in strats]
        return resp

    def list_actions(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[ActionPlanResponse]:
        base = select(ActionPlan).where(ActionPlan.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ActionPlan.created_at.desc(), ActionPlan.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[ActionPlanResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get_action(self, user_id: UUID, action_id: UUID) -> ActionPlanResponse:
        plan = self._session.scalar(
            select(ActionPlan).where(ActionPlan.id == action_id, ActionPlan.user_id == user_id)
        )
        if plan is None:
            raise ResourceNotFoundError("Action plan not found.")
        tasks = list(
            self._session.scalars(select(ActionTask).where(ActionTask.action_plan_id == plan.id))
        )
        resp = ActionPlanResponse.model_validate(plan)
        resp.tasks = [ActionTaskItem.model_validate(t) for t in tasks]
        return resp

    def list_reports(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[FinancialReportResponse]:
        base = select(FinancialReport).where(FinancialReport.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(FinancialReport.created_at.desc(), FinancialReport.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[FinancialReportResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def list_content(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[GeneratedContentResponse]:
        base = select(GeneratedContent).where(GeneratedContent.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(GeneratedContent.created_at.desc(), GeneratedContent.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[GeneratedContentResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
