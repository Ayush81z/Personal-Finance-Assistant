"""Stages 12-13 — extended action plans, history, verification and effectiveness

Revision ID: 20261228_0012
Revises: 20261227_0011
Create Date: 2026-12-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261228_0012"
down_revision = "20261227_0011"
branch_labels = None
depends_on = None

SCHEMA = "fiscally"


def _inspector():
    return sa.inspect(op.get_bind())


def _column_names(table: str) -> set[str]:
    return {col["name"] for col in _inspector().get_columns(table, schema=SCHEMA)}


def _index_names(table: str) -> set[str]:
    return {idx["name"] for idx in _inspector().get_indexes(table, schema=SCHEMA)}


def _table_exists(table: str) -> bool:
    return table in _inspector().get_table_names(schema=SCHEMA)


def _add_column(table: str, column: sa.Column) -> None:
    if column.name not in _column_names(table):
        op.add_column(table, column, schema=SCHEMA)


def _create_index(table: str, name: str, columns: list[str]) -> None:
    if name not in _index_names(table):
        op.create_index(name, table, columns, schema=SCHEMA)


def upgrade() -> None:
    # Existing action_plans table extensions.
    _add_column("action_plans", sa.Column("recommendation_id", sa.String(160), nullable=True))
    _add_column(
        "action_plans", sa.Column("recommendation_category", sa.String(32), nullable=True)
    )
    _add_column("action_plans", sa.Column("title", sa.String(255), nullable=True))
    _add_column("action_plans", sa.Column("target_amount", sa.Numeric(19, 2), nullable=True))
    _add_column(
        "action_plans", sa.Column("monthly_contribution", sa.Numeric(19, 2), nullable=True)
    )
    _add_column("action_plans", sa.Column("duration_months", sa.Integer(), nullable=True))
    _add_column("action_plans", sa.Column("decision_notes", sa.Text(), nullable=True))
    _add_column(
        "action_plans",
        sa.Column(
            "baseline_position",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    _add_column(
        "action_plans",
        sa.Column("baseline_captured_at", sa.DateTime(timezone=True), nullable=True),
    )
    _add_column(
        "action_plans", sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True)
    )
    _add_column(
        "action_plans", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True)
    )
    _add_column(
        "action_plans",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    _create_index("action_plans", "ix_action_plans_recommendation_id", ["recommendation_id"])

    # Append-only action history.
    if not _table_exists("action_history"):
        op.create_table(
            "action_history",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "action_plan_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(f"{SCHEMA}.action_plans.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("event_type", sa.String(48), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("changes", postgresql.JSONB(), nullable=False, server_default="{}"),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            schema=SCHEMA,
        )
    _create_index("action_history", "ix_action_history_user_id", ["user_id"])
    _create_index("action_history", "ix_action_history_action_plan_id", ["action_plan_id"])
    _create_index(
        "action_history", "ix_action_history_plan_created", ["action_plan_id", "created_at"]
    )
    _create_index(
        "action_history", "ix_action_history_user_created", ["user_id", "created_at"]
    )

    # Persisted deterministic outcome verifications.
    if not _table_exists("outcome_verifications"):
        op.create_table(
            "outcome_verifications",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "action_plan_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(f"{SCHEMA}.action_plans.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("recommendation_id", sa.String(160), nullable=True),
            sa.Column("category", sa.String(32), nullable=True),
            sa.Column("verification_period_start", sa.Date(), nullable=False),
            sa.Column("verification_period_end", sa.Date(), nullable=False),
            sa.Column("overall_status", sa.String(32), nullable=False),
            sa.Column(
                "achievement_score",
                sa.Numeric(7, 2),
                nullable=False,
                server_default="0.00",
            ),
            sa.Column("metrics", postgresql.JSONB(), nullable=False, server_default="[]"),
            sa.Column("failure_reasons", postgresql.JSONB(), nullable=False, server_default="[]"),
            sa.Column(
                "baseline_position", postgresql.JSONB(), nullable=False, server_default="{}"
            ),
            sa.Column("actual_position", postgresql.JSONB(), nullable=False, server_default="{}"),
            sa.Column(
                "expected_outcome_snapshot",
                postgresql.JSONB(),
                nullable=False,
                server_default="{}",
            ),
            sa.Column("financial_improvement", sa.Numeric(19, 2), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("attribution_note", sa.Text(), nullable=False),
            sa.Column(
                "verified_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.CheckConstraint(
                "overall_status IN ('achieved', 'partially_achieved', 'not_achieved', 'insufficient_data')",
                name="ck_outcome_verifications_status",
            ),
            schema=SCHEMA,
        )
    _create_index("outcome_verifications", "ix_outcome_verifications_user_id", ["user_id"])
    _create_index(
        "outcome_verifications", "ix_outcome_verifications_action_plan_id", ["action_plan_id"]
    )
    _create_index(
        "outcome_verifications",
        "ix_outcome_verifications_plan_verified",
        ["action_plan_id", "verified_at"],
    )

    # Rolling recommendation effectiveness statistics.
    if not _table_exists("recommendation_effectiveness"):
        op.create_table(
            "recommendation_effectiveness",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(f"{SCHEMA}.users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("recommendation_key", sa.String(160), nullable=False),
            sa.Column("category", sa.String(32), nullable=True),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("achieved_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column(
                "partially_achieved_count", sa.Integer(), nullable=False, server_default="0"
            ),
            sa.Column("not_achieved_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("insufficient_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column(
                "average_achievement_pct",
                sa.Numeric(7, 2),
                nullable=False,
                server_default="0.00",
            ),
            sa.Column("last_status", sa.String(32), nullable=True),
            sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.UniqueConstraint(
                "user_id",
                "recommendation_key",
                name="uq_recommendation_effectiveness_user_key",
            ),
            sa.CheckConstraint(
                "attempts >= 0 AND achieved_count >= 0 AND partially_achieved_count >= 0 "
                "AND not_achieved_count >= 0 AND insufficient_count >= 0",
                name="ck_recommendation_effectiveness_counts_non_neg",
            ),
            schema=SCHEMA,
        )
    _create_index(
        "recommendation_effectiveness", "ix_recommendation_effectiveness_user_id", ["user_id"]
    )
    _create_index(
        "recommendation_effectiveness",
        "ix_recommendation_effectiveness_recommendation_key",
        ["recommendation_key"],
    )


def downgrade() -> None:
    for table in (
        "recommendation_effectiveness",
        "outcome_verifications",
        "action_history",
    ):
        if _table_exists(table):
            op.drop_table(table, schema=SCHEMA)

    if "ix_action_plans_recommendation_id" in _index_names("action_plans"):
        op.drop_index(
            "ix_action_plans_recommendation_id", table_name="action_plans", schema=SCHEMA
        )
    existing = _column_names("action_plans")
    for col_name in (
        "updated_at",
        "completed_at",
        "rejected_at",
        "baseline_captured_at",
        "baseline_position",
        "decision_notes",
        "duration_months",
        "monthly_contribution",
        "target_amount",
        "title",
        "recommendation_category",
        "recommendation_id",
    ):
        if col_name in existing:
            op.drop_column("action_plans", col_name, schema=SCHEMA)
