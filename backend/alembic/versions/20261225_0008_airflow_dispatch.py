"""Add airflow_dag_run_id and dispatch_status to import_batches.

Revision ID: 20261225_0008
Revises: 20261225_0007
Create Date: 20261225
"""

import sqlalchemy as sa
from alembic import op

revision = "20261225_0008"
down_revision = "20261225_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.add_column(
        "import_batches",
        sa.Column("airflow_dag_run_id", sa.String(length=160), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "import_batches",
        sa.Column(
            "dispatch_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending_dispatch",
        ),
        schema="fiscally",
    )
    op.create_index(
        "ix_fiscally_import_batches_airflow_dag_run_id",
        "import_batches",
        ["airflow_dag_run_id"],
        schema="fiscally",
    )
    op.drop_constraint("ck_import_batches_status", "import_batches", schema="fiscally", type_="check")
    op.create_check_constraint(
        "ck_import_batches_status",
        "import_batches",
        "processing_status IN ('uploaded', 'queued', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'awaiting_review', 'review_required', 'ready_for_import', 'importing', 'completed', 'partially_completed', 'failed', 'archived')",
        schema="fiscally",
    )
    op.create_check_constraint(
        "ck_import_batches_dispatch_status",
        "import_batches",
        "dispatch_status IN ('pending_dispatch', 'dispatched', 'dispatch_failed', 'completed')",
        schema="fiscally",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_import_batches_dispatch_status", "import_batches", schema="fiscally", type_="check"
    )
    op.drop_constraint("ck_import_batches_status", "import_batches", schema="fiscally", type_="check")
    op.create_check_constraint(
        "ck_import_batches_status",
        "import_batches",
        "processing_status IN ('uploaded', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'awaiting_review', 'review_required', 'ready_for_import', 'importing', 'completed', 'partially_completed', 'failed', 'archived')",
        schema="fiscally",
    )
    op.drop_index(
        "ix_fiscally_import_batches_airflow_dag_run_id",
        table_name="import_batches",
        schema="fiscally",
    )
    op.drop_column("import_batches", "dispatch_status", schema="fiscally")
    op.drop_column("import_batches", "airflow_dag_run_id", schema="fiscally")
