"""Convert extracted_records.quality_score from Float to Numeric(5, 4).

Revision ID: 20261225_0006
Revises: 20261225_0005
Create Date: 2026-12-25
"""

import sqlalchemy as sa
from alembic import op

revision = "20261225_0006"
down_revision = "20261225_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "extracted_records",
        "quality_score",
        existing_type=sa.Float(),
        type_=sa.Numeric(precision=5, scale=4),
        schema="fiscally",
    )


def downgrade() -> None:
    op.alter_column(
        "extracted_records",
        "quality_score",
        existing_type=sa.Numeric(precision=5, scale=4),
        type_=sa.Float(),
        schema="fiscally",
    )
