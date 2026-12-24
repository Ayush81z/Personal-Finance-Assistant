from unittest.mock import MagicMock

import pytest
from app.core.config import Settings
from app.core.exceptions import DatabaseUnavailableError
from app.db.session import DatabaseManager


def test_session_raises_when_unconfigured() -> None:
    manager = DatabaseManager(Settings(DATABASE_URL=""))
    gen = manager.create_session()
    with pytest.raises(DatabaseUnavailableError):
        next(gen)


def test_session_commits_and_closes_on_success() -> None:
    manager = DatabaseManager(Settings(DATABASE_URL=""))
    mock_session = MagicMock()
    manager.session_factory = MagicMock(return_value=mock_session)

    gen = manager.create_session()
    session = next(gen)
    assert session is mock_session
    with pytest.raises(StopIteration):
        next(gen)

    mock_session.commit.assert_called_once()
    mock_session.rollback.assert_not_called()
    mock_session.close.assert_called_once()


def test_session_rolls_back_and_closes_on_error() -> None:
    manager = DatabaseManager(Settings(DATABASE_URL=""))
    mock_session = MagicMock()
    manager.session_factory = MagicMock(return_value=mock_session)

    gen = manager.create_session()
    next(gen)
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("boom"))

    mock_session.rollback.assert_called_once()
    mock_session.commit.assert_not_called()
    mock_session.close.assert_called_once()
