"""Add import review, applied records, and approval audit tables.

Revision ID: 20261226_0009
Revises: 20261225_0008
Create Date: 20261226
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261226_0009"
down_revision = "20261225_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.add_column(
        "import_batches",
        sa.Column("review_version", sa.Integer(), nullable=False, server_default="1"),
        schema="fiscally",
    )
    op.add_column(
        "import_batches",
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "import_batches",
        sa.Column(
            "approved_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("fiscally.users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="fiscally",
    )
    op.add_column(
        "import_batches",
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "import_batches",
        sa.Column(
            "reversed_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("fiscally.users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="fiscally",
    )
    op.add_column(
        "import_batches",
        sa.Column("approval_idempotency_key", sa.String(length=128), nullable=True),
        schema="fiscally",
    )
    op.drop_constraint(
        "ck_import_batches_status", "import_batches", schema="fiscally", type_="check"
    )
    op.create_check_constraint(
        "ck_import_batches_status",
        "import_batches",
        "processing_status IN ('uploaded', 'queued', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'awaiting_review', 'review_required', 'ready_for_import', 'importing', 'completed', 'partially_completed', 'failed', 'archived', 'reversed')",
        schema="fiscally",
    )

    op.add_column(
        "import_records",
        sa.Column("user_corrections", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "import_records",
        sa.Column(
            "assigned_account_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("fiscally.financial_accounts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="fiscally",
    )
    op.add_column(
        "import_records",
        sa.Column(
            "assigned_category_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("fiscally.transaction_categories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="fiscally",
    )
    op.add_column(
        "import_records",
        sa.Column(
            "review_decision",
            sa.String(length=24),
            nullable=False,
            server_default="pending",
        ),
        schema="fiscally",
    )
    op.add_column(
        "import_records",
        sa.Column("duplicate_resolution", sa.String(length=24), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "import_records",
        sa.Column("loaded_record_type", sa.String(length=40), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "import_records",
        sa.Column("loaded_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema="fiscally",
    )
    op.add_column(
        "import_records",
        sa.Column("review_notes", sa.Text(), nullable=True),
        schema="fiscally",
    )
    op.create_check_constraint(
        "ck_import_records_review_decision",
        "import_records",
        "review_decision IN ('pending', 'approved', 'excluded', 'matched_existing', 'loaded', 'reversed')",
        schema="fiscally",
    )
    op.create_check_constraint(
        "ck_import_records_dup_resolution",
        "import_records",
        "duplicate_resolution IS NULL OR duplicate_resolution IN ('keep_separate', 'link_existing', 'skip_duplicate', 'merge_transfer')",
        schema="fiscally",
    )

    op.create_table(
        "import_applied_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action_type", sa.String(length=24), nullable=False),
        sa.Column("target_table", sa.String(length=64), nullable=False),
        sa.Column("target_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("transfer_group_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "snapshot_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_import_applied_records"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["fiscally.users.id"], ondelete="RESTRICT", name="fk_import_applied_user"
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["fiscally.import_batches.id", "fiscally.import_batches.user_id"],
            ondelete="CASCADE",
            name="fk_import_applied_batch_user",
        ),
        sa.ForeignKeyConstraint(
            ["import_record_id"],
            ["fiscally.import_records.id"],
            ondelete="CASCADE",
            name="fk_import_applied_record",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["fiscally.documents.id"],
            ondelete="SET NULL",
            name="fk_import_applied_document",
        ),
        sa.CheckConstraint(
            "action_type IN ('created', 'linked_evidence')",
            name="ck_import_applied_action_type",
        ),
        schema="fiscally",
    )
    op.create_index(
        "ix_import_applied_records_import_record_id",
        "import_applied_records",
        ["import_record_id"],
        schema="fiscally",
    )
    op.create_index(
        "ix_import_applied_batch_active",
        "import_applied_records",
        ["import_batch_id", "reversed_at"],
        schema="fiscally",
    )
    op.create_index(
        "ix_import_applied_target",
        "import_applied_records",
        ["target_table", "target_record_id"],
        schema="fiscally",
    )

    op.create_table(
        "import_approval_audits",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_batch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_version", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column(
            "preview_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "expected_impact",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "actual_impact",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "verification_report",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_import_approval_audits"),
        sa.UniqueConstraint(
            "user_id", "idempotency_key", name="uq_import_approval_user_idem"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["fiscally.users.id"], ondelete="RESTRICT", name="fk_import_approval_user"
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["fiscally.import_batches.id", "fiscally.import_batches.user_id"],
            ondelete="CASCADE",
            name="fk_import_approval_batch_user",
        ),
        sa.CheckConstraint("action IN ('approved', 'reversed')", name="ck_import_approval_action"),
        sa.CheckConstraint(
            "verification_status IN ('verified', 'discrepancy_detected', 'not_applicable')",
            name="ck_import_approval_verification_status",
        ),
        schema="fiscally",
    )
    op.create_index(
        "ix_import_approval_batch_created",
        "import_approval_audits",
        ["import_batch_id", "created_at"],
        schema="fiscally",
    )


def downgrade() -> None:
    op.drop_index("ix_import_approval_batch_created", table_name="import_approval_audits", schema="fiscally")
    op.drop_table("import_approval_audits", schema="fiscally")
    op.drop_index("ix_import_applied_target", table_name="import_applied_records", schema="fiscally")
    op.drop_index("ix_import_applied_batch_active", table_name="import_applied_records", schema="fiscally")
    op.drop_index("ix_import_applied_records_import_record_id", table_name="import_applied_records", schema="fiscally")
    op.drop_table("import_applied_records", schema="fiscally")

    op.drop_constraint("ck_import_records_dup_resolution", "import_records", schema="fiscally", type_="check")
    op.drop_constraint("ck_import_records_review_decision", "import_records", schema="fiscally", type_="check")
    for col in (
        "review_notes",
        "loaded_record_id",
        "loaded_record_type",
        "duplicate_resolution",
        "review_decision",
        "assigned_category_id",
        "assigned_account_id",
        "user_corrections",
    ):
        op.drop_column("import_records", col, schema="fiscally")

    op.drop_constraint("ck_import_batches_status", "import_batches", schema="fiscally", type_="check")
    op.create_check_constraint(
        "ck_import_batches_status",
        "import_batches",
        "processing_status IN ('uploaded', 'queued', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'awaiting_review', 'review_required', 'ready_for_import', 'importing', 'completed', 'partially_completed', 'failed', 'archived')",
        schema="fiscally",
    )
    for col in (
        "approval_idempotency_key",
        "reversed_by_user_id",
        "reversed_at",
        "approved_by_user_id",
        "approved_at",
        "review_version",
    ):
        op.drop_column("import_batches", col, schema="fiscally")
