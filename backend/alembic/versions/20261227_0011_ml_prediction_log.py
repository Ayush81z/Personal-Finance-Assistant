"""Stage 7 — ml_prediction_log table

Revision ID: 20261227_0011
Revises: 20261226_0010
Create Date: 2026-12-27
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261227_0011"
down_revision = "20261226_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.create_table(
        "ml_prediction_log",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("fiscally.users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("prediction_type", sa.String(64), nullable=False),
        sa.Column("input_data", postgresql.JSONB(), nullable=False),
        sa.Column("predicted_label", sa.String(128), nullable=False),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        schema="fiscally",
    )
    op.create_index(
        "ix_ml_prediction_log_user_id",
        "ml_prediction_log",
        ["user_id"],
        schema="fiscally",
    )
    op.create_index(
        "ix_ml_prediction_log_prediction_type",
        "ml_prediction_log",
        ["prediction_type"],
        schema="fiscally",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ml_prediction_log_prediction_type",
        table_name="ml_prediction_log",
        schema="fiscally",
    )
    op.drop_index(
        "ix_ml_prediction_log_user_id",
        table_name="ml_prediction_log",
        schema="fiscally",
    )
    op.drop_table("ml_prediction_log", schema="fiscally")
