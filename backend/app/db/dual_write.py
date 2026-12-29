"""Write capture and replay helpers for Azure-primary/Supabase-fallback dual DB.

SQLAlchemy's unit-of-work is replayed onto the secondary PostgreSQL database
after the primary commit. ORM inserts/updates are captured as complete column
snapshots and replayed with ``Session.merge`` for idempotency; ORM deletes and
bulk UPDATE/DELETE statements are replayed directly.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session, sessionmaker

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class WriteOperation:
    kind: Literal["upsert", "delete", "statement"]
    model: type | None = None
    values: dict[str, Any] | None = None
    identity: tuple[Any, ...] | None = None
    statement: Any | None = None
    params: Any | None = None


def _snapshot_values(obj: Any) -> dict[str, Any]:
    mapper = inspect(obj).mapper
    values: dict[str, Any] = {}
    for attr in mapper.column_attrs:
        value = getattr(obj, attr.key, None)
        if isinstance(value, dict | list | set):
            value = copy.deepcopy(value)
        values[attr.key] = value
    return values


class WriteCapture:
    """Collects committed ORM/Core writes for replay on the mirror database."""

    def __init__(self) -> None:
        self.operations: list[WriteOperation] = []

    def attach(self, session: Session) -> None:
        event.listen(session, "after_flush", self._after_flush)
        event.listen(session, "do_orm_execute", self._do_orm_execute)

    def _after_flush(self, session: Session, _flush_context: Any) -> None:
        for obj in session.new:
            values = _snapshot_values(obj)
            mapper = inspect(obj).mapper
            if any(getattr(obj, mapper.get_property_by_column(col).key, None) is None for col in mapper.primary_key):
                logger.warning("Skipping dual-write capture for object without primary key.")
                continue
            self.operations.append(
                WriteOperation(kind="upsert", model=type(obj), values=values)
            )
        for obj in session.dirty:
            if not session.is_modified(obj, include_collections=False):
                continue
            self.operations.append(
                WriteOperation(
                    kind="upsert",
                    model=type(obj),
                    values=_snapshot_values(obj),
                )
            )
        for obj in session.deleted:
            mapper = inspect(obj).mapper
            identity = mapper.primary_key_from_instance(obj)
            self.operations.append(
                WriteOperation(kind="delete", model=type(obj), identity=tuple(identity))
            )

    def _do_orm_execute(self, state: Any) -> None:
        if not (state.is_insert or state.is_update or state.is_delete):
            return
        # Flush-driven DML is already captured as object snapshots above.
        if getattr(state, "session", None) is None:
            return
        raw_params = getattr(state, "parameters", None)
        params = copy.deepcopy(raw_params) if raw_params is not None else None
        self.operations.append(
            WriteOperation(kind="statement", statement=state.statement, params=params)
        )


def replay_operations(
    session_factory: sessionmaker[Session],
    operations: list[WriteOperation],
) -> None:
    """Replay captured writes in one transaction on the secondary database."""
    if not operations:
        return
    session = session_factory()
    try:
        for op in operations:
            if op.kind == "upsert":
                assert op.model is not None and op.values is not None
                instance = op.model()
                for key, value in op.values.items():
                    setattr(instance, key, copy.deepcopy(value))
                session.merge(instance, load=True)
            elif op.kind == "delete":
                assert op.model is not None and op.identity is not None
                mapper = inspect(op.model).mapper
                key: Any
                if len(op.identity) == 1:
                    key = op.identity[0]
                else:
                    key = {
                        mapper.get_property_by_column(col).key: value
                        for col, value in zip(mapper.primary_key, op.identity, strict=True)
                    }
                row = session.get(op.model, key)
                if row is not None:
                    session.delete(row)
            elif op.kind == "statement" and op.statement is not None:
                if op.params is not None:
                    session.execute(op.statement, op.params)
                else:
                    session.execute(op.statement)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


__all__ = ["WriteCapture", "WriteOperation", "replay_operations"]
