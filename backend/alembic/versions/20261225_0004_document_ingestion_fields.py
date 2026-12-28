"""Add document ingestion metadata, partial checksum uniqueness, and nullable import source.

Revision ID: 20261225_0004
Revises: 20261224_0003
Create Date: 2026-12-25
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261225_0004"
down_revision = "20261224_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.add_column(
        "documents",
        sa.Column("file_extension", sa.String(length=16), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "documents",
        sa.Column(
            "storage_provider",
            sa.String(length=32),
            nullable=False,
            server_default="local",
        ),
        schema="fiscally",
    )
    op.add_column(
        "documents",
        sa.Column("financial_period", sa.String(length=64), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "documents",
        sa.Column("data_source_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "documents",
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "documents",
        sa.Column(
            "processing_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending_extraction",
        ),
        schema="fiscally",
    )
    op.create_foreign_key(
        "fk_documents_source_user",
        "documents",
        "data_sources",
        ["data_source_id", "user_id"],
        ["id", "user_id"],
        source_schema="fiscally",
        referent_schema="fiscally",
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_documents_account_user",
        "documents",
        "financial_accounts",
        ["account_id", "user_id"],
        ["id", "user_id"],
        source_schema="fiscally",
        referent_schema="fiscally",
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_documents_processing_status",
        "documents",
        "processing_status IN ('uploaded', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'review_required', 'ready_for_import', 'importing', 'completed', 'failed', 'archived')",
        schema="fiscally",
    )
    op.create_index(
        "uq_documents_user_active_checksum",
        "documents",
        ["user_id", "file_checksum"],
        unique=True,
        schema="fiscally",
        postgresql_where=sa.text("archived_at IS NULL AND file_checksum IS NOT NULL"),
    )

    op.alter_column(
        "import_batches",
        "source_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
        schema="fiscally",
    )
    op.add_column(
        "import_batches",
        sa.Column(
            "import_type",
            sa.String(length=40),
            nullable=False,
            server_default="document_upload",
        ),
        schema="fiscally",
    )
    op.alter_column(
        "import_batches",
        "processing_status",
        existing_type=sa.String(length=24),
        type_=sa.String(length=32),
        schema="fiscally",
    )
    op.drop_constraint(
        "ck_import_batches_status", "import_batches", schema="fiscally", type_="check"
    )
    op.create_check_constraint(
        "ck_import_batches_status",
        "import_batches",
        "processing_status IN ('uploaded', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'awaiting_review', 'review_required', 'ready_for_import', 'importing', 'completed', 'partially_completed', 'failed', 'archived')",
        schema="fiscally",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_import_batches_status", "import_batches", schema="fiscally", type_="check"
    )
    op.create_check_constraint(
        "ck_import_batches_status",
        "import_batches",
        "processing_status IN ('uploaded', 'awaiting_review', 'completed', 'partially_completed', 'failed')",
        schema="fiscally",
    )
    op.alter_column(
        "import_batches",
        "processing_status",
        existing_type=sa.String(length=32),
        type_=sa.String(length=24),
        schema="fiscally",
    )
    op.drop_column("import_batches", "import_type", schema="fiscally")
    op.alter_column(
        "import_batches",
        "source_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
        schema="fiscally",
    )

    op.drop_index("uq_documents_user_active_checksum", table_name="documents", schema="fiscally")
    op.drop_constraint(
        "ck_documents_processing_status", "documents", schema="fiscally", type_="check"
    )
    op.drop_constraint(
        "fk_documents_account_user", "documents", schema="fiscally", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_documents_source_user", "documents", schema="fiscally", type_="foreignkey"
    )
    op.drop_column("documents", "processing_status", schema="fiscally")
    op.drop_column("documents", "account_id", schema="fiscally")
    op.drop_column("documents", "data_source_id", schema="fiscally")
    op.drop_column("documents", "financial_period", schema="fiscally")
    op.drop_column("documents", "storage_provider", schema="fiscally")
    op.drop_column("documents", "file_extension", schema="fiscally")
