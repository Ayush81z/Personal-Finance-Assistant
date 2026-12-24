from uuid import UUID

from app.modules.users.models import UserPreference
from sqlalchemy import select
from sqlalchemy.orm import Session


class UsersRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_preferences(self, user_id: UUID) -> UserPreference | None:
        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        return self._session.scalar(stmt)

    def create_default_preferences(self, user_id: UUID) -> UserPreference:
        prefs = UserPreference(user_id=user_id)
        self._session.add(prefs)
        self._session.flush()
        return prefs
