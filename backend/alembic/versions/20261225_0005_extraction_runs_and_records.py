"""Add extraction_runs and extracted_records persistence tables.

Revision ID: 20261225_0005
Revises: 20261225_0004
Create Date: 20261225
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261225_0005"
down_revision = "20261225_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.create_table(
        "extraction_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_batch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("document_category", sa.String(length=48), nullable=False),
        sa.Column("file_format", sa.String(length=16), nullable=False),
        sa.Column("extraction_method", sa.String(length=48), nullable=False),
        sa.Column("extractor_version", sa.String(length=32), nullable=False),
        sa.Column("parser_profile", sa.String(length=64), nullable=False),
        sa.Column("parser_version", sa.String(length=32), nullable=False),
        sa.Column("extraction_status", sa.String(length=32), nullable=False),
        sa.Column("document_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("unmapped_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("total_records", sa.Integer(), nullable=False),
        sa.Column("review_required_count", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["fiscally.users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["fiscally.documents.id", "fiscally.documents.user_id"],
            ondelete="CASCADE",
            name="fk_extraction_runs_doc_user",
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["fiscally.import_batches.id", "fiscally.import_batches.user_id"],
            ondelete="SET NULL",
            name="fk_extraction_runs_batch_user",
        ),
        sa.CheckConstraint(
            "extraction_status IN ('running', 'extracted', 'partially_extracted', 'review_required', 'unsupported_layout', 'failed')",
            name="ck_extraction_runs_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="uq_extraction_runs_id_user"),
        schema="fiscally",
    )
    op.create_index(
        "ix_extraction_runs_doc_started",
        "extraction_runs",
        ["document_id", "started_at"],
        schema="fiscally",
    )

    op.create_table(
        "extracted_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("record_type", sa.String(length=48), nullable=False),
        sa.Column("raw_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("candidate_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("source_row", sa.Integer(), nullable=True),
        sa.Column("source_sheet", sa.String(length=128), nullable=True),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column("quality_status", sa.String(length=32), nullable=False),
        sa.Column("missing_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("review_required", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["fiscally.users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["extraction_run_id", "user_id"],
            ["fiscally.extraction_runs.id", "fiscally.extraction_runs.user_id"],
            ondelete="CASCADE",
            name="fk_extracted_records_run_user",
        ),
        sa.CheckConstraint("sequence_number >= 1", name="ck_extracted_records_seq_pos"),
        sa.PrimaryKeyConstraint("id"),
        schema="fiscally",
    )
    op.create_index(
        "ix_extracted_records_run_seq",
        "extracted_records",
        ["extraction_run_id", "sequence_number"],
        schema="fiscally",
    )


def downgrade() -> None:
    op.drop_index("ix_extracted_records_run_seq", table_name="extracted_records", schema="fiscally")
    op.drop_table("extracted_records", schema="fiscally")
    op.drop_index("ix_extraction_runs_doc_started", table_name="extraction_runs", schema="fiscally")
    op.drop_table("extraction_runs", schema="fiscally")
