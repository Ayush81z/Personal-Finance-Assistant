from __future__ import annotations

import threading
import time
from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.exceptions import DatabaseUnavailableError
from app.core.logging import get_logger
from app.db.dual_write import WriteCapture, WriteOperation, replay_operations

logger = get_logger(__name__)


class DatabaseManager:
    """Manages SQLAlchemy engines and sessions.

    With only ``DATABASE_URL`` configured this behaves as a single-database
    manager. When ``AZURE_DATABASE_URL`` is configured, Azure PostgreSQL is the
    primary and ``SUPABASE_DATABASE_URL`` (or legacy ``DATABASE_URL``) is the
    fallback/mirror:

    * reads use Azure first and fall back to Supabase when Azure is unreachable;
    * successful primary commits are replayed onto Supabase;
    * writes committed while Azure is unavailable are queued in-process and
      replayed onto Azure when it becomes reachable again.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.engine: Engine | None = None
        self.session_factory: sessionmaker[Session] | None = None
        self.fallback_engine: Engine | None = None
        self.fallback_session_factory: sessionmaker[Session] | None = None
        self._primary_url = settings.primary_database_url
        self._fallback_url = settings.fallback_database_url
        self._primary_failed_until = 0.0
        self._primary_verified_until = 0.0
        self._mirror_lock = threading.Lock()
        self._mirror_executor_lock = threading.Lock()
        self._pending_mirror_batches: dict[str, list[list[WriteOperation]]] = {
            "primary": [],
            "fallback": [],
        }
        self._configure_engines()

    @property
    def is_dual_database(self) -> bool:
        return (
            self.engine is not None
            and self.fallback_engine is not None
            and self.session_factory is not None
            and self.fallback_session_factory is not None
        )

    def _build_engine(self, url: str) -> Engine:
        connect_args: dict[str, object] = {}
        if url.startswith("postgresql"):
            connect_args["connect_timeout"] = self._settings.db_connect_timeout_seconds
            if "sslmode=" not in url:
                connect_args["sslmode"] = self._settings.db_ssl_mode
        return create_engine(
            url,
            pool_pre_ping=True,
            pool_recycle=300,
            pool_size=self._settings.db_pool_size,
            max_overflow=self._settings.db_max_overflow,
            connect_args=connect_args,
        )

    def _build_session_factory(self, engine: Engine) -> sessionmaker[Session]:
        return sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    def _configure_engines(self) -> None:
        if not self._primary_url:
            logger.warning("DATABASE_URL is not configured; starting without database engine.")
            return

        self.engine = self._build_engine(self._primary_url)
        self.session_factory = self._build_session_factory(self.engine)
        if self._fallback_url and self._fallback_url != self._primary_url:
            self.fallback_engine = self._build_engine(self._fallback_url)
            self.fallback_session_factory = self._build_session_factory(self.fallback_engine)
            logger.info(
                "SQLAlchemy dual-database mode initialised (primary=%s, fallback=%s).",
                "azure_postgres",
                "supabase_postgres",
            )
        else:
            logger.info("SQLAlchemy engine initialised (pool_pre_ping=True).")

    def _ping_engine(self, engine: Engine) -> bool:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError as exc:
            logger.warning("Database connectivity check failed type=%s", type(exc).__name__)
            return False

    def _mark_primary_failure(self) -> None:
        cooldown = self._settings.db_primary_failure_cooldown_seconds
        self._primary_failed_until = time.monotonic() + cooldown
        self._primary_verified_until = 0.0

    def _primary_is_available(self) -> bool:
        if self.engine is None:
            return False
        now = time.monotonic()
        if now < self._primary_failed_until:
            return False
        # Avoid an extra SELECT 1 round-trip on every request while healthy.
        if now < self._primary_verified_until:
            return True
        if self._ping_engine(self.engine):
            self._primary_failed_until = 0.0
            self._primary_verified_until = now + self._settings.db_primary_failure_cooldown_seconds
            return True
        self._mark_primary_failure()
        if self.fallback_engine is not None:
            logger.warning(
                "Primary Azure PostgreSQL is unavailable; using Supabase fallback for %ss.",
                self._settings.db_primary_failure_cooldown_seconds,
            )
        return False

    def check_connectivity(self) -> tuple[bool, str]:
        """Check primary first, then Supabase fallback without leaking secrets."""
        if self.engine is None and self.fallback_engine is None:
            return False, "Database is not configured (DATABASE_URL is missing)."
        if self.engine is not None and self._ping_engine(self.engine):
            return True, "connected"
        if self.engine is not None:
            self._mark_primary_failure()
        if self.fallback_engine is not None and self._ping_engine(self.fallback_engine):
            return True, "connected via fallback"
        return False, "Database is unreachable."

    def pending_mirror_count(self, target: str | None = None) -> int:
        """Return queued mirror batches (for diagnostics/tests)."""
        with self._mirror_lock:
            if target in {"primary", "fallback"}:
                return len(self._pending_mirror_batches[target])
            return sum(len(b) for b in self._pending_mirror_batches.values())

    def _factory_for(self, target: str) -> sessionmaker[Session] | None:
        return self.session_factory if target == "primary" else self.fallback_session_factory

    def _flush_pending_mirrors(self, target: str) -> None:
        factory = self._factory_for(target)
        if factory is None:
            return
        with self._mirror_lock:
            batches = self._pending_mirror_batches[target]
            if not batches:
                return
            self._pending_mirror_batches[target] = []
        remaining: list[list[WriteOperation]] = []
        for index, batch in enumerate(batches):
            try:
                replay_operations(factory, batch)
            except Exception:
                remaining = batches[index:]
                logger.exception("Dual-database pending mirror replay failed target=%s", target)
                break
        if remaining:
            with self._mirror_lock:
                self._pending_mirror_batches[target] = (
                    remaining + self._pending_mirror_batches[target]
                )
        else:
            logger.info("Dual-database pending mirror replay completed target=%s", target)

    def _mirror_or_queue(self, target: str, operations: list[WriteOperation]) -> None:
        if not operations:
            return
        factory = self._factory_for(target)
        if factory is None:
            return
        self._flush_pending_mirrors(target)
        if self.pending_mirror_count(target) > 0:
            # Keep ordering with already queued failed batches.
            with self._mirror_lock:
                self._pending_mirror_batches[target].append(operations)
            return
        try:
            replay_operations(factory, operations)
        except Exception:
            logger.exception("Dual-database mirror write failed target=%s; queued", target)
            with self._mirror_lock:
                self._pending_mirror_batches[target].append(operations)

    def _mirror_or_queue_async(self, target: str, operations: list[WriteOperation]) -> None:
        if not operations:
            return
        if self._settings.app_env == "testing":
            # Keep deterministic synchronous replay during unit tests.
            self._mirror_or_queue(target, operations)
            return

        def _worker() -> None:
            with self._mirror_executor_lock:
                self._mirror_or_queue(target, operations)

        threading.Thread(
            target=_worker,
            name=f"db-mirror-{target}",
            daemon=True,
        ).start()

    def _queue_mirror(self, target: str, operations: list[WriteOperation]) -> None:
        if not operations:
            return
        with self._mirror_lock:
            self._pending_mirror_batches[target].append(operations)

    def create_session(self) -> Generator[Session, None, None]:
        """Provide a request-scoped database session with rollback on error."""
        if not self.is_dual_database:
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
            return

        if self._primary_is_available():
            self._flush_pending_mirrors("primary")
            assert self.session_factory is not None
            session = self.session_factory()
            capture = WriteCapture()
            capture.attach(session)
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()
            self._mirror_or_queue_async("fallback", capture.operations)
            return

        if self.fallback_session_factory is None:
            raise DatabaseUnavailableError("Primary and fallback databases are not configured.")
        assert self.fallback_session_factory is not None
        session = self.fallback_session_factory()
        capture = WriteCapture()
        capture.attach(session)
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        logger.info(
            "Request writes committed to Supabase fallback; queued for Azure primary sync count=%s",
            len(capture.operations),
        )
        self._queue_mirror("primary", capture.operations)

    def dispose(self) -> None:
        """Dispose engine connection pools during application shutdown."""
        if self.engine is not None:
            self.engine.dispose()
            logger.info("SQLAlchemy primary engine disposed.")
        if self.fallback_engine is not None:
            self.fallback_engine.dispose()
            logger.info("SQLAlchemy fallback engine disposed.")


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
