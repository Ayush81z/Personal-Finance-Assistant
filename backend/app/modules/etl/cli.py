import argparse
import json
from uuid import UUID

from app.core.config import get_settings
from app.db import models as _models  # noqa: F401
from app.db.session import get_database_manager
from app.modules.etl.pipeline import run_etl_for_import_batch


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Fiscally PySpark ETL for an import batch.")
    parser.add_argument("--import-batch-id", required=True, help="Import batch UUID")
    args = parser.parse_args()

    batch_id = UUID(args.import_batch_id)
    settings = get_settings()
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    with manager.session_factory() as session:
        result = run_etl_for_import_batch(session, batch_id, settings)
        session.commit()
        print(json.dumps(result.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
