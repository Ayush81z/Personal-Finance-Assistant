"""PostgreSQL integration tests (skipped automatically if no live PostgreSQL is reachable)."""

import pytest
from app.core.config import get_settings
from app.db.seed import seed_development_data
from app.db.session import get_database_manager
from sqlalchemy import text

_db_ready, _db_reason = get_database_manager().check_connectivity()


@pytest.mark.skipif(not _db_ready, reason=f"Live PostgreSQL unavailable: {_db_reason}")
def test_live_postgres_seed_idempotency_and_rollback() -> None:
    settings = get_settings()
    assert settings.database_url is not None
    manager = get_database_manager()
    for session in manager.create_session():
        first = seed_development_data(session)
        second = seed_development_data(session)
        assert second["users"] == 0
        assert second["accounts"] == 0
        assert second["transactions"] == 0
        assert isinstance(first, dict)
        result = session.execute(text("SELECT 1")).scalar_one()
        assert result == 1

        # Verify auth_sessions table exists in fiscally schema after 0002 migration
        auth_table = session.execute(
            text("SELECT to_regclass('fiscally.auth_sessions')")
        ).scalar_one()
        assert auth_table is not None
