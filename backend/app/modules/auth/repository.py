from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import AuthSession
from app.modules.users.models import User, UserPreference


class AuthRepository:
    """Data-access layer for users and authentication sessions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_user_by_email(self, normalised_email: str) -> User | None:
        stmt = select(User).where(User.email == normalised_email)
        return self._session.scalar(stmt)

    def get_user_by_id(self, user_id: UUID) -> User | None:
        return self._session.get(User, user_id)

    def create_user_with_preferences(
        self,
        *,
        full_name: str,
        email: str,
        password_hash: str,
        password_changed_at: datetime,
    ) -> User:
        user = User(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
            is_active=True,
            password_changed_at=password_changed_at,
            employment_type="salaried",
            tax_residence="India",
        )
        self._session.add(user)
        self._session.flush()

        prefs = UserPreference(
            user_id=user.id,
            preferred_financial_year="FY2026-27",
            currency="INR",
            minimum_cash_reserve=Decimal("0.00"),
            emergency_fund_months=6,
            notification_preferences={"obligation_alerts": True},
            ai_context_enabled=True,
        )
        self._session.add(prefs)
        self._session.flush()
        return user

    def create_session(
        self,
        *,
        user_id: UUID,
        refresh_token_hash: str,
        token_family_id: UUID,
        expires_at: datetime,
    ) -> AuthSession:
        auth_session = AuthSession(
            user_id=user_id,
            refresh_token_hash=refresh_token_hash,
            token_family_id=token_family_id,
            expires_at=expires_at,
        )
        self._session.add(auth_session)
        self._session.flush()
        return auth_session

    def get_session_by_hash(self, token_hash: str) -> AuthSession | None:
        stmt = select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
        return self._session.scalar(stmt)

    def revoke_session(self, session_id: UUID, revoked_at: datetime) -> None:
        stmt = (
            update(AuthSession)
            .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        self._session.execute(stmt)

    def revoke_token_family(self, token_family_id: UUID, revoked_at: datetime) -> None:
        stmt = (
            update(AuthSession)
            .where(AuthSession.token_family_id == token_family_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        self._session.execute(stmt)

    def revoke_all_user_sessions(self, user_id: UUID, revoked_at: datetime) -> None:
        stmt = (
            update(AuthSession)
            .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        self._session.execute(stmt)
