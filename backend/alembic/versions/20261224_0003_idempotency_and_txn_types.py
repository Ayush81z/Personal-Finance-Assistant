"""idempotency key, category archival, and expanded transaction/account types

Revision ID: 20261224_0003
Revises: 20261224_0002
Create Date: 2026-12-24 13:10:00+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from app.db.base import APP_SCHEMA

# revision identifiers, used by Alembic.
revision: str = "20261224_0003"
down_revision: str | Sequence[str] | None = "20261224_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _drop_type_check_constraint(table_name: str) -> None:
    op.execute(
        f"""
        DO $$
        DECLARE
            c_name text;
        BEGIN
            SELECT con.conname INTO c_name
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
            WHERE nsp.nspname = '{APP_SCHEMA}'
              AND rel.relname = '{table_name}'
              AND con.contype = 'c'
              AND con.conname LIKE '%type%';
            IF c_name IS NOT NULL THEN
                EXECUTE format('ALTER TABLE %I.%I DROP CONSTRAINT %I', '{APP_SCHEMA}', '{table_name}', c_name);
            END IF;
        END $$;
        """
    )


def upgrade() -> None:
    if "recommendation_effectiveness" in sa.inspect(op.get_bind()).get_table_names(schema="fiscally"):
        # Revision 0001 builds the schema from the current ORM metadata, so on a
        # fresh database this historical change is already present.
        return
    op.add_column(
        "transaction_categories",
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        schema=APP_SCHEMA,
    )
    op.add_column(
        "transactions",
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        schema=APP_SCHEMA,
    )
    op.create_unique_constraint(
        "uq_transactions_user_idempotency",
        "transactions",
        ["user_id", "idempotency_key"],
        schema=APP_SCHEMA,
    )

    _drop_type_check_constraint("financial_accounts")
    op.create_check_constraint(
        "ck_financial_accounts_type",
        "financial_accounts",
        "account_type IN ('checking', 'current', 'savings', 'cash', 'tax_reserve', 'investment', 'credit_card', 'loan')",
        schema=APP_SCHEMA,
    )

    _drop_type_check_constraint("transaction_categories")
    op.create_check_constraint(
        "ck_transaction_categories_type",
        "transaction_categories",
        "category_type IN ('income', 'essential_expense', 'discretionary_expense', 'recurring_commitment', 'internal_transfer', 'investment_allocation', 'investment_withdrawal', 'credit_card_repayment', 'debt_repayment', 'refund')",
        schema=APP_SCHEMA,
    )

    _drop_type_check_constraint("transactions")
    op.create_check_constraint(
        "ck_transactions_type",
        "transactions",
        "transaction_type IN ('income', 'essential_expense', 'discretionary_expense', 'recurring_commitment', 'internal_transfer', 'investment_allocation', 'investment_withdrawal', 'credit_card_repayment', 'debt_repayment', 'refund')",
        schema=APP_SCHEMA,
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_transactions_user_idempotency",
        "transactions",
        schema=APP_SCHEMA,
        type_="unique",
    )
    op.drop_column("transactions", "idempotency_key", schema=APP_SCHEMA)
    op.drop_column("transaction_categories", "archived_at", schema=APP_SCHEMA)
