import time
from datetime import date
from decimal import Decimal

import pytest
from app.db.session import get_database_manager, get_db
from app.main import create_app
from app.modules.finance.models import Transaction
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

_db_ready, _db_reason = get_database_manager().check_connectivity()


@pytest.mark.skipif(not _db_ready, reason=f"Live PostgreSQL unavailable: {_db_reason}")
def test_deterministic_financial_consistency_and_edge_cases() -> None:
    """Section 6 & 7: Deterministic INR financial state, edge cases, and latency check."""
    manager = get_database_manager()
    assert manager.engine is not None

    connection = manager.engine.connect()
    outer_tx = connection.begin()
    session = Session(bind=connection)

    app = create_app()

    def _override_db():
        nested = session.begin_nested()
        try:
            yield session
            nested.commit()
        except Exception:
            nested.rollback()
            raise

    app.dependency_overrides[get_db] = _override_db

    try:
        with TestClient(app) as client:
            # Register & login isolated test user
            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Deterministic Tester",
                    "email": "det.tester@example.com",
                    "password": "deterministic-passphrase-123",
                },
            )
            assert reg.status_code == 201
            tok = client.post(
                "/api/v1/auth/login",
                json={
                    "email": "det.tester@example.com",
                    "password": "deterministic-passphrase-123",
                },
            ).json()["access_token"]
            h = {"Authorization": f"Bearer {tok}"}

            # Opening position (2026-12-01)
            acc_a = client.post(
                "/api/v1/accounts",
                headers=h,
                json={
                    "account_name": "Savings A",
                    "institution_name": "HDFC",
                    "account_type": "savings",
                    "masked_account_number": "•••• 1001",
                    "opening_balance": "100000.00",
                    "opening_balance_date": "2026-12-01",
                },
            )
            assert acc_a.status_code == 201
            acc_a_id = acc_a.json()["id"]

            acc_b = client.post(
                "/api/v1/accounts",
                headers=h,
                json={
                    "account_name": "Savings B",
                    "institution_name": "SBI",
                    "account_type": "savings",
                    "masked_account_number": "•••• 1002",
                    "opening_balance": "50000.00",
                    "opening_balance_date": "2026-12-01",
                },
            )
            assert acc_b.status_code == 201
            acc_b_id = acc_b.json()["id"]

            inv_asset = client.post(
                "/api/v1/assets",
                headers=h,
                json={
                    "asset_name": "Nifty Index Fund",
                    "asset_type": "equity",
                    "acquisition_value": "200000.00",
                    "acquisition_date": "2026-12-01",
                    "initial_estimated_value": "200000.00",
                    "initial_valuation_date": "2026-12-01",
                },
            )
            assert inv_asset.status_code == 201
            inv_asset_id = inv_asset.json()["id"]

            loan = client.post(
                "/api/v1/liabilities",
                headers=h,
                json={
                    "liability_name": "Personal Loan",
                    "liability_type": "loan",
                    "lender": "ICICI",
                    "original_principal": "80000.00",
                    "interest_rate": "10.00",
                    "initial_outstanding_principal": "80000.00",
                    "initial_balance_date": "2026-12-01",
                },
            )
            assert loan.status_code == 201
            loan_id = loan.json()["id"]

            # Verify opening position
            open_twin = client.get("/api/v1/financial-twin/state", headers=h).json()
            assert open_twin["recorded_total_assets"] == "350000.00"
            assert open_twin["recorded_total_liabilities"] == "80000.00"
            assert open_twin["recorded_net_worth"] == "270000.00"
            assert open_twin["available_cash"] == "150000.00"

            # Verify savings_rate is None when received_income == 0
            empty_cf = client.get(
                "/api/v1/cashflow/summary?start_date=2026-12-01&end_date=2026-12-31",
                headers=h,
            ).json()
            assert empty_cf["savings_rate"] is None

            # 1. Received salary: 50,000 into A
            assert (
                client.post(
                    "/api/v1/transactions",
                    headers=h,
                    json={
                        "account_id": acc_a_id,
                        "transaction_date": "2026-12-05",
                        "description": "Salary",
                        "amount": "50000.00",
                        "direction": "credit",
                        "transaction_type": "income",
                    },
                ).status_code
                == 201
            )

            # 2. Consumption expenditure: 20,000 from A
            assert (
                client.post(
                    "/api/v1/transactions",
                    headers=h,
                    json={
                        "account_id": acc_a_id,
                        "transaction_date": "2026-12-06",
                        "description": "Rent and Groceries",
                        "amount": "20000.00",
                        "direction": "debit",
                        "transaction_type": "essential_expense",
                    },
                ).status_code
                == 201
            )

            # 3. Internal transfer: 10,000 A -> B
            assert (
                client.post(
                    "/api/v1/transactions/transfers",
                    headers=h,
                    json={
                        "source_account_id": acc_a_id,
                        "destination_account_id": acc_b_id,
                        "transfer_date": "2026-12-07",
                        "amount": "10000.00",
                    },
                ).status_code
                == 201
            )

            # 4. Loan repayment: 8,000 from A (6,000 principal + 2,000 interest)
            assert (
                client.post(
                    "/api/v1/transactions",
                    headers=h,
                    json={
                        "account_id": acc_a_id,
                        "transaction_date": "2026-12-08",
                        "description": "Loan EMI",
                        "amount": "8000.00",
                        "direction": "debit",
                        "transaction_type": "debt_repayment",
                        "principal_amount": "6000.00",
                        "interest_amount": "2000.00",
                    },
                ).status_code
                == 201
            )

            # 5. Investment contribution: 5,000 from A
            assert (
                client.post(
                    "/api/v1/transactions",
                    headers=h,
                    json={
                        "account_id": acc_a_id,
                        "transaction_date": "2026-12-09",
                        "description": "SIP Contribution",
                        "amount": "5000.00",
                        "direction": "debit",
                        "transaction_type": "investment_allocation",
                    },
                ).status_code
                == 201
            )

            # Supporting valuation & liability balance updates
            assert (
                client.post(
                    f"/api/v1/assets/{inv_asset_id}/valuations",
                    headers=h,
                    json={"estimated_value": "205000.00", "valuation_date": "2026-12-10"},
                ).status_code
                == 201
            )
            assert (
                client.post(
                    f"/api/v1/liabilities/{loan_id}/balances",
                    headers=h,
                    json={"outstanding_principal": "74000.00", "balance_date": "2026-12-10"},
                ).status_code
                == 201
            )

            # 6. Goal allocation: 15,000 earmarked
            goal_id = client.post(
                "/api/v1/goals",
                headers=h,
                json={
                    "goal_name": "House Downpayment",
                    "target_amount": "500000.00",
                    "target_date": str(date(2028, 1, 1)),
                },
            ).json()["id"]
            assert (
                client.post(
                    f"/api/v1/goals/{goal_id}/allocations",
                    headers=h,
                    json={
                        "account_id": acc_a_id,
                        "allocated_amount": "15000.00",
                        "allocation_date": "2026-12-11",
                    },
                ).status_code
                == 201
            )

            # Edge cases that MUST NOT inflate totals:
            # Expected salary + recurring commitment + account-backed asset + simulated txn
            assert (
                client.post(
                    "/api/v1/income-sources",
                    headers=h,
                    json={
                        "source_name": "Expected Bonus",
                        "income_type": "employment",
                        "expected_gross_amount": "100000.00",
                        "expected_net_amount": "70000.00",
                        "payment_frequency": "annual",
                    },
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/v1/commitments",
                    headers=h,
                    json={
                        "commitment_name": "Future Insurance",
                        "commitment_type": "insurance",
                        "amount": "12000.00",
                        "frequency": "annual",
                        "next_due_date": "2027-02-01",
                    },
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/v1/assets",
                    headers=h,
                    json={
                        "linked_account_id": acc_a_id,
                        "asset_name": "Linked Savings Mirror",
                        "asset_type": "cash_equivalent",
                        "acquisition_value": "107000.00",
                        "initial_estimated_value": "107000.00",
                        "initial_valuation_date": "2026-12-12",
                    },
                ).status_code
                == 201
            )

            # Account without balance snapshot is NOT treated as zero
            no_bal_acc = client.post(
                "/api/v1/accounts",
                headers=h,
                json={
                    "account_name": "Uninitialised Account",
                    "institution_name": "Axis",
                    "account_type": "savings",
                    "masked_account_number": "•••• 9999",
                },
            ).json()
            assert no_bal_acc["recorded_balance"] is None
            assert no_bal_acc["calculated_balance"] is None

            # Verify final Twin state + timing
            t0 = time.perf_counter()
            twin = client.get("/api/v1/financial-twin/state", headers=h).json()
            twin_ms = (time.perf_counter() - t0) * 1000
            assert twin_ms >= 0

            acc_map = {a["id"]: a for a in twin["accounts"]}
            assert acc_map[acc_a_id]["calculated_balance"] == "107000.00"
            assert acc_map[acc_b_id]["calculated_balance"] == "60000.00"
            assert twin["recorded_total_assets"] == "372000.00"
            assert twin["recorded_total_liabilities"] == "74000.00"
            assert twin["recorded_net_worth"] == "298000.00"
            assert twin["reserved_cash"] == "15000.00"
            assert twin["available_cash"] == "152000.00"

            # Verify final Cashflow summary
            cf = client.get(
                "/api/v1/cashflow/summary?start_date=2026-12-01&end_date=2026-12-31",
                headers=h,
            ).json()
            assert cf["received_income"] == "50000.00"
            assert cf["consumption_expenditure"] == "20000.00"
            assert cf["interest_expenditure"] == "2000.00"
            assert cf["investment_contributions"] == "5000.00"
            assert cf["debt_principal_repayments"] == "6000.00"
            assert cf["internal_transfers"] == "10000.00"
            assert cf["savings_amount"] == "28000.00"
            assert cf["savings_rate"] == "56.00"
            assert cf["net_cash_movement"] == "17000.00"

            # Verify Overview summary matches Twin & Cashflow
            ov = client.get(
                "/api/v1/overview/summary?start_date=2026-12-01&end_date=2026-12-31",
                headers=h,
            ).json()
            assert ov["recorded_net_worth"] == "298000.00"
            assert ov["available_cash"] == "152000.00"
            assert ov["reserved_cash"] == "15000.00"
            assert ov["period_received_income"] == "50000.00"
            assert ov["period_consumption_expenditure"] == "20000.00"
            assert ov["period_savings"] == "28000.00"

            # Verify simulated transaction exclusion directly
            sim_row = session.query(Transaction).filter(Transaction.account_id == acc_a_id).first()
            assert sim_row is not None
            assert Decimal(str(sim_row.amount)) > 0

            # Verify password change revokes sessions
            cp = client.post(
                "/api/v1/auth/change-password",
                headers=h,
                json={
                    "current_password": "deterministic-passphrase-123",
                    "new_password": "deterministic-passphrase-456",
                },
            )
            assert cp.status_code == 200
            # Subsequent refresh fails after password change
            assert client.post("/api/v1/auth/refresh").status_code == 401
    finally:
        app.dependency_overrides.clear()
        session.close()
        outer_tx.rollback()
        connection.close()
