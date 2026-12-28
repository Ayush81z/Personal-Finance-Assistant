"""Add etl_runs persistence table.

Revision ID: 20261225_0007
Revises: 20261225_0006
Create Date: 20261225
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261225_0007"
down_revision = "20261225_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.create_table(
        "etl_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("pipeline_version", sa.String(length=32), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("input_record_count", sa.Integer(), nullable=False),
        sa.Column("accepted_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("review_required_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column("reconciliation_status", sa.String(length=32), nullable=False),
        sa.Column(
            "reconciliation_results", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("validation_failures", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["fiscally.users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["fiscally.import_batches.id", "fiscally.import_batches.user_id"],
            ondelete="CASCADE",
            name="fk_etl_runs_batch_user",
        ),
        sa.CheckConstraint(
            "processing_status IN ('running', 'completed', 'partially_completed', 'review_required', 'failed')",
            name="ck_etl_runs_status",
        ),
        sa.CheckConstraint(
            "reconciliation_status IN ('matched', 'mismatched', 'not_assessable')",
            name="ck_etl_runs_reconciliation_status",
        ),
        sa.CheckConstraint(
            "input_record_count >= 0 AND accepted_count >= 0 AND duplicate_count >= 0 AND review_required_count >= 0 AND rejected_count >= 0",
            name="ck_etl_runs_counts_non_neg",
        ),
        sa.CheckConstraint(
            "input_record_count = accepted_count + duplicate_count + review_required_count + rejected_count",
            name="ck_etl_runs_counts_partition",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="fiscally",
    )
    op.create_index(
        "ix_etl_runs_batch_started",
        "etl_runs",
        ["import_batch_id", "started_at"],
        schema="fiscally",
    )


def downgrade() -> None:
    op.drop_index("ix_etl_runs_batch_started", table_name="etl_runs", schema="fiscally")
    op.drop_table("etl_runs", schema="fiscally")
