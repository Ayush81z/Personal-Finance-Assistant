"""CLI entry point for running Fiscally's independent PySpark Analytics ETL."""

from __future__ import annotations

import argparse
from uuid import UUID

from app.core.config import get_settings
from app.db import models as _models  # noqa: F401
from app.db.session import get_database_manager
from app.modules.etl.analytics_job import run_monthly_analytics_etl


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Fiscally PySpark Monthly Analytics ETL.")
    parser.add_argument("--user-id", default=None, help="Optional User UUID filter")
    parser.add_argument(
        "--keep-ui-seconds",
        type=int,
        default=0,
        help="Keep Spark Web UI alive for N seconds after job completion for demonstration.",
    )
    args = parser.parse_args()

    settings = get_settings()
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    uid = UUID(args.user_id) if args.user_id else None
    with manager.session_factory() as session:
        rows = run_monthly_analytics_etl(
            session,
            settings,
            user_id=uid,
            verbose=True,
            keep_ui_seconds=args.keep_ui_seconds,
        )
        session.commit()
        print(f"\nPersisted {len(rows)} monthly analytics row(s) into fiscally.monthly_analytics.")


if __name__ == "__main__":
    main()
