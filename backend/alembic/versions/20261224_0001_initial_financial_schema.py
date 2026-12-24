"""initial financial schema

Revision ID: 20261224_0001
Revises:
Create Date: 2026-12-24 10:35:00+00:00

"""

from collections.abc import Sequence

from alembic import op
from app.db import models as _models  # noqa: F401
from app.db.base import APP_SCHEMA, Base

# revision identifiers, used by Alembic.
revision: str = "20261224_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {APP_SCHEMA}")
    op.execute(f"REVOKE ALL ON SCHEMA {APP_SCHEMA} FROM PUBLIC")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON SCHEMA {APP_SCHEMA} FROM anon;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON SCHEMA {APP_SCHEMA} FROM authenticated;
            END IF;
        END $$;
        """
    )

    for table in Base.metadata.sorted_tables:
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(Base.metadata.sorted_tables):
        table.drop(bind=bind, checkfirst=True)
    op.execute(f"DROP SCHEMA IF EXISTS {APP_SCHEMA}")
