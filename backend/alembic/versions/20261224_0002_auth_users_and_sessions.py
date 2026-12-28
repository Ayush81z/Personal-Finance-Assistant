"""auth users and sessions

Revision ID: 20261224_0002
Revises: 20261224_0001
Create Date: 20261224 12:52:00+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from app.db.base import APP_SCHEMA
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20261224_0002"
down_revision: str | Sequence[str] | None = "20261224_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.add_column(
        "users",
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        schema=APP_SCHEMA,
    )
    op.add_column(
        "users",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        schema=APP_SCHEMA,
    )
    op.add_column(
        "users",
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True),
        schema=APP_SCHEMA,
    )
    op.add_column(
        "users",
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        schema=APP_SCHEMA,
    )

    op.create_table(
        "auth_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=128), nullable=False),
        sa.Column("token_family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["replaced_by_session_id"],
            [f"{APP_SCHEMA}.auth_sessions.id"],
            name=op.f("fk_auth_sessions_replaced_by_session_id_auth_sessions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            [f"{APP_SCHEMA}.users.id"],
            name=op.f("fk_auth_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_sessions")),
        sa.UniqueConstraint("refresh_token_hash", name=op.f("uq_auth_sessions_refresh_token_hash")),
        schema=APP_SCHEMA,
    )
    op.create_index(
        "ix_auth_sessions_family",
        "auth_sessions",
        ["token_family_id"],
        unique=False,
        schema=APP_SCHEMA,
    )
    op.create_index(
        "ix_auth_sessions_user_active",
        "auth_sessions",
        ["user_id", "revoked_at"],
        unique=False,
        schema=APP_SCHEMA,
    )


def downgrade() -> None:
    op.drop_index("ix_auth_sessions_user_active", table_name="auth_sessions", schema=APP_SCHEMA)
    op.drop_index("ix_auth_sessions_family", table_name="auth_sessions", schema=APP_SCHEMA)
    op.drop_table("auth_sessions", schema=APP_SCHEMA)
    op.drop_column("users", "last_login_at", schema=APP_SCHEMA)
    op.drop_column("users", "password_changed_at", schema=APP_SCHEMA)
    op.drop_column("users", "is_active", schema=APP_SCHEMA)
    op.drop_column("users", "password_hash", schema=APP_SCHEMA)
