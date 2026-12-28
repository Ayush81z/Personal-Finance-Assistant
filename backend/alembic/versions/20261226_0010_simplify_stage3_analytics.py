"""Simplify Stage 3: drop complex import audit tables and add monthly_analytics.

Revision ID: 20261226_0010
Revises: 20261226_0009
Create Date: 20261226
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261226_0010"
down_revision = "20261226_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.drop_index(
        "ix_import_approval_batch_created", table_name="import_approval_audits", schema="fiscally"
    )
    op.drop_table("import_approval_audits", schema="fiscally")
    op.drop_index(
        "ix_import_applied_target", table_name="import_applied_records", schema="fiscally"
    )
    op.drop_index(
        "ix_import_applied_batch_active", table_name="import_applied_records", schema="fiscally"
    )
    op.drop_index(
        "ix_import_applied_records_import_record_id",
        table_name="import_applied_records",
        schema="fiscally",
    )
    op.drop_table("import_applied_records", schema="fiscally")

    op.create_table(
        "monthly_analytics",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("month_key", sa.String(length=7), nullable=False),
        sa.Column("total_income", sa.Numeric(19, 2), nullable=False, server_default="0"),
        sa.Column("total_expenditure", sa.Numeric(19, 2), nullable=False, server_default="0"),
        sa.Column("net_savings", sa.Numeric(19, 2), nullable=False, server_default="0"),
        sa.Column("savings_rate", sa.Numeric(7, 2), nullable=False, server_default="0"),
        sa.Column("transaction_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("top_category", sa.String(length=100), nullable=True),
        sa.Column(
            "category_breakdown",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "ml_features",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_monthly_analytics"),
        sa.UniqueConstraint("user_id", "month_key", name="uq_monthly_analytics_user_month"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["fiscally.users.id"], ondelete="CASCADE", name="fk_monthly_analytics_user"
        ),
        schema="fiscally",
    )
    op.create_index(
        "ix_monthly_analytics_user_month",
        "monthly_analytics",
        ["user_id", "month_key"],
        schema="fiscally",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_monthly_analytics_user_month", table_name="monthly_analytics", schema="fiscally"
    )
    op.drop_table("monthly_analytics", schema="fiscally")
