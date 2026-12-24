from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.exceptions import DatabaseUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


class DatabaseManager:
    """Manages synchronous SQLAlchemy engine and session factory lifecycle."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.engine: Engine | None = None
        self.session_factory: sessionmaker[Session] | None = None
        self._configure_engine()

    def _configure_engine(self) -> None:
        if not self._settings.database_url:
            logger.warning("DATABASE_URL is not configured; starting without database engine.")
            return

        connect_args: dict[str, object] = {}
        if self._settings.database_url.startswith("postgresql"):
            connect_args["connect_timeout"] = self._settings.db_connect_timeout_seconds
            if "sslmode=" not in self._settings.database_url:
                connect_args["sslmode"] = self._settings.db_ssl_mode

        self.engine = create_engine(
            self._settings.database_url,
            pool_pre_ping=True,
            pool_size=self._settings.db_pool_size,
            max_overflow=self._settings.db_max_overflow,
            connect_args=connect_args,
        )
        self.session_factory = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        logger.info("SQLAlchemy engine initialised (pool_pre_ping=True).")

    def check_connectivity(self) -> tuple[bool, str]:
        """Run a lightweight SELECT 1 check without exposing connection secrets."""
        if self.engine is None:
            return False, "Database is not configured (DATABASE_URL is missing)."
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True, "connected"
        except SQLAlchemyError as exc:
            logger.warning("Database readiness check failed type=%s", type(exc).__name__)
            return False, "Database is unreachable."

    def create_session(self) -> Generator[Session, None, None]:
        """Provide a request-scoped database session with rollback on error."""
        if self.session_factory is None:
            raise DatabaseUnavailableError("Database is not configured.")

        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        """Dispose engine connection pool during application shutdown."""
        if self.engine is not None:
            self.engine.dispose()
            logger.info("SQLAlchemy engine disposed.")


_db_manager: DatabaseManager | None = None


def get_database_manager() -> DatabaseManager:
    """Return process-wide DatabaseManager instance."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager(get_settings())
    return _db_manager


def reset_database_manager() -> None:
    """Dispose and clear cached DatabaseManager (used in tests and shutdown)."""
    global _db_manager
    if _db_manager is not None:
        _db_manager.dispose()
        _db_manager = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a request-scoped SQLAlchemy Session."""
    yield from get_database_manager().create_session()
