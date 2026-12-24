from datetime import date
from decimal import Decimal

import pytest
from app.core.pagination import PaginatedResponse, round_money, serialize_decimal
from app.db.session import get_database_manager, get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_monetary_rounding_and_serialization() -> None:
    assert round_money(Decimal("123.455")) == Decimal("123.46")
    assert serialize_decimal(Decimal("165000")) == "165000.00"
    page = PaginatedResponse.create(items=[1, 2], total=21, page=1, page_size=20)
    assert page.total_pages == 2


def test_financial_endpoints_require_authentication() -> None:
    app = create_app()
    with TestClient(app) as client:
        for path in [
            "/api/v1/users/me",
            "/api/v1/accounts",
            "/api/v1/transactions",
            "/api/v1/overview/summary",
            "/api/v1/financial-twin/state",
            "/api/v1/forecasts",
        ]:
            resp = client.get(path)
            assert resp.status_code == 401, f"{path} returned {resp.status_code}"


_db_ready, _db_reason = get_database_manager().check_connectivity()


@pytest.mark.skipif(not _db_ready, reason=f"Live PostgreSQL unavailable: {_db_reason}")
def test_isolated_postgres_financial_crud_transfers_isolation_and_summaries() -> None:
    """Runs against live PostgreSQL inside a rolled-back transaction (zero dev data mutation)."""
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
            # 1. Register two distinct users
            r1 = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "User One",
                    "email": "u1.test@example.com",
                    "password": "secure-passphrase-one",
                },
            )
            assert r1.status_code == 201
            r2 = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "User Two",
                    "email": "u2.test@example.com",
                    "password": "secure-passphrase-two",
                },
            )
            assert r2.status_code == 201

            t1 = client.post(
                "/api/v1/auth/login",
                json={"email": "u1.test@example.com", "password": "secure-passphrase-one"},
            ).json()["access_token"]
            t2 = client.post(
                "/api/v1/auth/login",
                json={"email": "u2.test@example.com", "password": "secure-passphrase-two"},
            ).json()["access_token"]

            h1 = {"Authorization": f"Bearer {t1}"}
            h2 = {"Authorization": f"Bearer {t2}"}

            # 2. Create two accounts for User 1
            a1 = client.post(
                "/api/v1/accounts",
                headers=h1,
                json={
                    "account_name": "HDFC Savings",
                    "institution_name": "HDFC",
                    "account_type": "savings",
                    "masked_account_number": "•••• 1111",
                    "opening_balance": "100000.00",
                    "opening_balance_date": "2026-12-01",
                },
            )
            assert a1.status_code == 201
            acc1_id = a1.json()["id"]

            a2 = client.post(
                "/api/v1/accounts",
                headers=h1,
                json={
                    "account_name": "SBI Reserve",
                    "institution_name": "SBI",
                    "account_type": "tax_reserve",
                    "masked_account_number": "•••• 2222",
                    "opening_balance": "20000.00",
                    "opening_balance_date": "2026-12-01",
                },
            )
            assert a2.status_code == 201
            acc2_id = a2.json()["id"]

            # 3. Cross-user access rejected with 404
            cross = client.get(f"/api/v1/accounts/{acc1_id}", headers=h2)
            assert cross.status_code == 404

            # 4. Transaction creation idempotency + legitimate identical transactions
            tx_payload = {
                "account_id": acc1_id,
                "transaction_date": "2026-12-10",
                "description": "Salary Credit",
                "amount": "50000.00",
                "direction": "credit",
                "transaction_type": "income",
            }
            tx_idem_1 = client.post(
                "/api/v1/transactions",
                headers={**h1, "Idempotency-Key": "sal-dec-01"},
                json=tx_payload,
            )
            tx_idem_2 = client.post(
                "/api/v1/transactions",
                headers={**h1, "Idempotency-Key": "sal-dec-01"},
                json=tx_payload,
            )
            assert tx_idem_1.status_code == 201
            assert tx_idem_1.json()["id"] == tx_idem_2.json()["id"]
            assert tx_idem_1.json()["provenance"] == "user_declared"

            # Legitimate identical transaction without same idempotency key succeeds
            tx_legit = client.post("/api/v1/transactions", headers=h1, json=tx_payload)
            assert tx_legit.status_code == 201
            assert tx_legit.json()["id"] != tx_idem_1.json()["id"]

            # 5. Debt repayment principal + interest split & credit card repayment
            debt_tx = client.post(
                "/api/v1/transactions",
                headers=h1,
                json={
                    "account_id": acc1_id,
                    "transaction_date": "2026-12-12",
                    "description": "Home Loan EMI",
                    "amount": "20000.00",
                    "direction": "debit",
                    "transaction_type": "debt_repayment",
                    "principal_amount": "15000.00",
                    "interest_amount": "5000.00",
                },
            )
            assert debt_tx.status_code == 201

            # 6. Atomic internal transfer (excluded from income & consumption expenditure)
            xfer = client.post(
                "/api/v1/transactions/transfers",
                headers=h1,
                json={
                    "source_account_id": acc1_id,
                    "destination_account_id": acc2_id,
                    "transfer_date": "2026-12-15",
                    "amount": "10000.00",
                },
            )
            assert xfer.status_code == 201
            assert (
                xfer.json()["debit_transaction"]["transfer_group_id"]
                == xfer.json()["credit_transaction"]["transfer_group_id"]
            )

            # 7. Cashflow summary reconciles income, interest, debt principal, transfers, savings
            cf = client.get(
                "/api/v1/cashflow/summary?start_date=2026-12-01&end_date=2026-12-31",
                headers=h1,
            )
            assert cf.status_code == 200
            cf_data = cf.json()
            assert cf_data["received_income"] == "100000.00"
            assert cf_data["consumption_expenditure"] == "0.00"
            assert cf_data["interest_expenditure"] == "5000.00"
            assert cf_data["debt_principal_repayments"] == "15000.00"
            assert cf_data["internal_transfers"] == "10000.00"
            assert cf_data["savings_amount"] == "95000.00"

            # 8. Goal allocation over-allocation guard
            goal = client.post(
                "/api/v1/goals",
                headers=h1,
                json={
                    "goal_name": "Emergency Buffer",
                    "target_amount": "500000.00",
                    "target_date": str(date(2027, 6, 30)),
                },
            )
            assert goal.status_code == 201
            goal_id = goal.json()["id"]

            over_alloc = client.post(
                f"/api/v1/goals/{goal_id}/allocations",
                headers=h1,
                json={
                    "account_id": acc1_id,
                    "allocated_amount": "999999.00",
                    "allocation_date": "2026-12-20",
                },
            )
            assert over_alloc.status_code == 409

            # 9. Financial Twin state & Read-only intelligence endpoints
            twin = client.get("/api/v1/financial-twin/state", headers=h1)
            assert twin.status_code == 200
            assert twin.json()["recorded_net_worth"] == "200000.00"

            for ro_path in [
                "/api/v1/forecasts",
                "/api/v1/tax/assessments",
                "/api/v1/tax/reserves",
                "/api/v1/scenarios",
                "/api/v1/actions",
                "/api/v1/reports",
                "/api/v1/content",
            ]:
                ro = client.get(ro_path, headers=h1)
                assert ro.status_code == 200
                assert ro.json()["items"] == []
    finally:
        session.close()
        outer_tx.rollback()
        connection.close()
