import importlib.util
from pathlib import Path

from app.db import models as _models  # noqa: F401
from app.db.base import APP_SCHEMA, Base
from sqlalchemy import CheckConstraint, Float, Numeric


def test_all_tables_live_in_dedicated_fiscally_schema() -> None:
    assert len(Base.metadata.tables) == 48
    for table in Base.metadata.tables.values():
        assert table.schema == APP_SCHEMA


def test_monetary_columns_use_numeric_never_float() -> None:
    for table in Base.metadata.tables.values():
        for col in table.columns:
            assert not isinstance(col.type, Float), f"Float forbidden on {table.name}.{col.name}"
            if col.name in {"amount", "balance", "estimated_value", "target_amount", "net_worth"}:
                assert isinstance(col.type, Numeric)
                assert col.type.precision == 19
                assert col.type.scale == 2


def test_required_composite_indexes_exist() -> None:
    expected_indexes = {
        f"{APP_SCHEMA}.transactions": {
            "ix_transactions_user_date",
            "ix_transactions_account_date",
            "ix_transactions_user_cat_date",
        },
        f"{APP_SCHEMA}.documents": {"ix_documents_user_type"},
        f"{APP_SCHEMA}.import_batches": {"ix_import_batches_user_status"},
        f"{APP_SCHEMA}.account_balance_snapshots": {"ix_acct_bal_snap_account_date"},
        f"{APP_SCHEMA}.asset_valuations": {"ix_asset_valuations_asset_date"},
        f"{APP_SCHEMA}.action_tasks": {"ix_action_tasks_plan_status"},
        f"{APP_SCHEMA}.action_history": {
            "ix_action_history_plan_created",
            "ix_action_history_user_created",
        },
        f"{APP_SCHEMA}.outcome_verifications": {
            "ix_outcome_verifications_plan_verified",
        },
    }
    for table_key, idx_names in expected_indexes.items():
        table = Base.metadata.tables[table_key]
        actual = {idx.name for idx in table.indexes}
        assert idx_names.issubset(actual)


def test_financial_integrity_check_constraints_present() -> None:
    import_batches = Base.metadata.tables[f"{APP_SCHEMA}.import_batches"]
    ib_checks = {c.name or "" for c in import_batches.constraints if isinstance(c, CheckConstraint)}
    assert any("counts_partition" in name for name in ib_checks)

    action_evidence = Base.metadata.tables[f"{APP_SCHEMA}.action_evidence"]
    ae_checks = {
        c.name or "" for c in action_evidence.constraints if isinstance(c, CheckConstraint)
    }
    assert any("requires_reference" in name for name in ae_checks)


def test_initial_alembic_migration_has_upgrade_and_downgrade() -> None:
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261224_0001_initial_financial_schema.py"
    )
    assert migration_path.exists()
    spec = importlib.util.spec_from_file_location("migration_0001", migration_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.upgrade)
    assert callable(module.downgrade)
