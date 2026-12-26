from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from app.core.config import get_settings
from app.db.session import get_database_manager
from app.main import app
from app.modules.finance.models import FinancialAccount
from app.modules.users.models import User
from fastapi.testclient import TestClient
from sqlalchemy import delete


def _cleanup_user(email: str) -> None:
    mgr = get_database_manager()
    if mgr.session_factory is None:
        return
    session = mgr.session_factory()
    try:
        user = session.query(User).filter(User.email == email).first()
        if user is not None:
            from app.modules.auth.models import AuthSession
            from app.modules.finance.models import (
                AccountBalanceSnapshot,
                IncomeSource,
                RecurringCommitment,
                Transaction,
                TransactionCategory,
            )
            from app.modules.twin.models import (
                Asset,
                AssetValuation,
                FinancialGoal,
                GoalAllocation,
                Liability,
                LiabilityBalanceSnapshot,
            )

            session.execute(delete(GoalAllocation).where(GoalAllocation.user_id == user.id))
            session.execute(delete(FinancialGoal).where(FinancialGoal.user_id == user.id))
            session.execute(delete(AssetValuation).where(AssetValuation.user_id == user.id))
            session.execute(delete(Asset).where(Asset.user_id == user.id))
            session.execute(
                delete(LiabilityBalanceSnapshot).where(LiabilityBalanceSnapshot.user_id == user.id)
            )
            session.execute(delete(Liability).where(Liability.user_id == user.id))
            session.execute(delete(Transaction).where(Transaction.user_id == user.id))
            session.execute(delete(RecurringCommitment).where(RecurringCommitment.user_id == user.id))
            session.execute(delete(IncomeSource).where(IncomeSource.user_id == user.id))
            session.execute(
                delete(AccountBalanceSnapshot).where(AccountBalanceSnapshot.user_id == user.id)
            )
            session.execute(delete(FinancialAccount).where(FinancialAccount.user_id == user.id))
            session.execute(
                delete(TransactionCategory).where(TransactionCategory.user_id == user.id)
            )
            session.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
            session.delete(user)
            session.commit()
    finally:
        session.close()


def test_stage6_digital_twin_controlled_portfolio_and_mutations() -> None:
    settings = get_settings()
    if not settings.database_url or get_database_manager().engine is None:
        return

    email = f"stage6-twin-{uuid4().hex[:8]}@example.com"
    password = "Stage6TwinStrongPassword!123"
    client = TestClient(app)

    try:
        reg = client.post(
            "/api/v1/auth/register",
            json={"full_name": "Stage 6 Twin User", "email": email, "password": password},
        )
        assert reg.status_code == 201, reg.text
        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200, login.text
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Empty portfolio should report unavailable indicators rather than inventing zeros
        empty_state = client.get("/api/v1/financial-twin/state", headers=headers)
        assert empty_state.status_code == 200, empty_state.text
        empty_body = empty_state.json()
        indicators_by_key = {i["key"]: i for i in empty_body["health_indicators"]}
        assert indicators_by_key["savings_rate"]["status"] == "unavailable"
        assert indicators_by_key["savings_rate"]["value"] is None
        assert indicators_by_key["emergency_fund_coverage"]["status"] == "unavailable"
        assert indicators_by_key["debt_to_asset_ratio"]["status"] == "unavailable"

        today = date.today()
        yesterday = today - timedelta(days=1)

        # 2. Create controlled accounts (balances dated yesterday so today's txns update ledger)
        sav = client.post(
            "/api/v1/accounts",
            headers=headers,
            json={
                "account_name": "Primary Savings",
                "institution_name": "HDFC Bank",
                "account_type": "savings",
                "masked_account_number": "XXXX1001",
                "currency": "INR",
            },
        )
        assert sav.status_code == 201, sav.text
        sav_id = sav.json()["id"]
        sav_bal = client.post(
            f"/api/v1/accounts/{sav_id}/balances",
            headers=headers,
            json={"balance": "100000.00", "balance_date": yesterday.isoformat()},
        )
        assert sav_bal.status_code == 201, sav_bal.text

        inv = client.post(
            "/api/v1/accounts",
            headers=headers,
            json={
                "account_name": "Brokerage",
                "institution_name": "Zerodha",
                "account_type": "investment",
                "masked_account_number": "XXXX2002",
                "currency": "INR",
            },
        )
        assert inv.status_code == 201, inv.text
        inv_id = inv.json()["id"]
        inv_bal = client.post(
            f"/api/v1/accounts/{inv_id}/balances",
            headers=headers,
            json={"balance": "200000.00", "balance_date": yesterday.isoformat()},
        )
        assert inv_bal.status_code == 201, inv_bal.text

        # 3. Declare illiquid property asset (10,00,000) & home loan liability (5,00,000, EMI 15,000)
        prop = client.post(
            "/api/v1/assets",
            headers=headers,
            json={
                "asset_name": "Apartment",
                "asset_type": "Property",
                "acquisition_value": "900000.00",
                "ownership_percentage": "100.00",
                "initial_estimated_value": "1000000.00",
                "initial_valuation_date": yesterday.isoformat(),
            },
        )
        assert prop.status_code == 201, prop.text
        prop_id = prop.json()["id"]

        loan = client.post(
            "/api/v1/liabilities",
            headers=headers,
            json={
                "liability_name": "Home Loan",
                "liability_type": "Home Loan",
                "lender": "SBI",
                "original_principal": "600000.00",
                "interest_rate": "8.50",
                "emi_amount": "15000.00",
                "initial_outstanding_principal": "500000.00",
                "initial_balance_date": yesterday.isoformat(),
            },
        )
        assert loan.status_code == 201, loan.text
        loan_id = loan.json()["id"]

        # 4. Record transactions today:
        # +100,000 income, -30,000 essential, -10,000 discretionary, 20,000 internal transfer
        for payload in [
            {
                "account_id": sav_id,
                "transaction_date": today.isoformat(),
                "description": "Monthly Salary",
                "amount": "100000.00",
                "direction": "credit",
                "transaction_type": "income",
            },
            {
                "account_id": sav_id,
                "transaction_date": today.isoformat(),
                "description": "Rent",
                "amount": "30000.00",
                "direction": "debit",
                "transaction_type": "essential_expense",
            },
            {
                "account_id": sav_id,
                "transaction_date": today.isoformat(),
                "description": "Dining",
                "amount": "10000.00",
                "direction": "debit",
                "transaction_type": "discretionary_expense",
            },
        ]:
            resp = client.post("/api/v1/transactions", headers=headers, json=payload)
            assert resp.status_code == 201, resp.text

        xfer = client.post(
            "/api/v1/transactions/transfers",
            headers=headers,
            json={
                "source_account_id": sav_id,
                "destination_account_id": inv_id,
                "amount": "20000.00",
                "transfer_date": today.isoformat(),
                "description": "SIP Transfer",
            },
        )
        assert xfer.status_code == 201, xfer.text

        # 5. Goal with 25,000 allocation
        goal = client.post(
            "/api/v1/goals",
            headers=headers,
            json={
                "goal_name": "Emergency Fund",
                "target_amount": "100000.00",
                "target_date": (today + timedelta(days=365)).isoformat(),
                "priority": "high",
            },
        )
        assert goal.status_code == 201, goal.text
        goal_id = goal.json()["id"]

        alloc = client.post(
            f"/api/v1/goals/{goal_id}/allocations",
            headers=headers,
            json={
                "account_id": sav_id,
                "allocated_amount": "25000.00",
                "allocation_date": today.isoformat(),
            },
        )
        assert alloc.status_code == 201, alloc.text

        # 6. Verify controlled Digital Twin state
        # Savings balance: 100,000 + 100,000 - 30,000 - 10,000 - 20,000 = 140,000
        # Brokerage balance: 200,000 + 20,000 = 220,000
        # Total liquid assets = 360,000; Illiquid = 1,000,000; Total Assets = 1,360,000
        # Total Liabilities = 500,000; Net Worth = 860,000
        # Available Unreserved Cash = 140,000 - 25,000 = 115,000
        # Monthly income = 100,000; expenditure = 40,000 (transfer excluded!); surplus = 60,000 (60%)
        state1 = client.get("/api/v1/financial-twin/state", headers=headers)
        assert state1.status_code == 200, state1.text
        b1 = state1.json()
        assert Decimal(b1["recorded_total_assets"]) == Decimal("1360000.00")
        assert Decimal(b1["liquid_assets"]) == Decimal("360000.00")
        assert Decimal(b1["illiquid_assets"]) == Decimal("1000000.00")
        assert Decimal(b1["recorded_total_liabilities"]) == Decimal("500000.00")
        assert Decimal(b1["recorded_net_worth"]) == Decimal("860000.00")
        assert Decimal(b1["available_unreserved_cash"]) == Decimal("115000.00")
        assert Decimal(b1["monthly_cashflow"]["actual_income"]) == Decimal("100000.00")
        assert Decimal(b1["monthly_cashflow"]["actual_expenditure"]) == Decimal("40000.00")
        assert Decimal(b1["monthly_cashflow"]["essential_expenses"]) == Decimal("30000.00")
        assert Decimal(b1["monthly_cashflow"]["discretionary_expenses"]) == Decimal("10000.00")
        assert Decimal(b1["monthly_cashflow"]["monthly_surplus"]) == Decimal("60000.00")
        assert Decimal(b1["monthly_cashflow"]["excluded_transfers"]) == Decimal("20000.00")
        assert len(b1["monthly_trends"]) == 1

        ind1 = {i["key"]: i for i in b1["health_indicators"]}
        assert Decimal(ind1["savings_rate"]["value"]) == Decimal("60.00")
        assert Decimal(ind1["debt_to_income_ratio"]["value"]) == Decimal("15.00")
        assert Decimal(ind1["goal_progress"]["value"]) == Decimal("25.00")

        # 7. Mutate state: update asset valuation (+100,000) and repay debt principal (-50,000)
        val_up = client.post(
            f"/api/v1/assets/{prop_id}/valuations",
            headers=headers,
            json={"estimated_value": "1100000.00", "valuation_date": today.isoformat()},
        )
        assert val_up.status_code == 201, val_up.text

        liab_down = client.post(
            f"/api/v1/liabilities/{loan_id}/balances",
            headers=headers,
            json={"outstanding_principal": "450000.00", "balance_date": today.isoformat()},
        )
        assert liab_down.status_code == 201, liab_down.text

        state2 = client.get("/api/v1/financial-twin/state", headers=headers)
        assert state2.status_code == 200, state2.text
        b2 = state2.json()
        assert Decimal(b2["recorded_total_assets"]) == Decimal("1460000.00")
        assert Decimal(b2["recorded_total_liabilities"]) == Decimal("450000.00")
        assert Decimal(b2["recorded_net_worth"]) == Decimal("1010000.00")
    finally:
        _cleanup_user(email)
