from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppException
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import (
    AuthUserResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.modules.auth.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    normalise_email,
    verify_password,
)
from app.modules.users.models import User


class AuthService:
    """Business logic for registration, login, refresh rotation, logout, and password changes."""

    def __init__(self, repo: AuthRepository, settings: Settings) -> None:
        self._repo = repo
        self._settings = settings

    def register(self, payload: RegisterRequest) -> AuthUserResponse:
        email = normalise_email(payload.email)
        if self._repo.get_user_by_email(email) is not None:
            raise AppException(
                "An account with this email address already exists.",
                code="email_already_registered",
                status_code=status.HTTP_409_CONFLICT,
            )

        now = datetime.now(UTC)
        pw_hash = hash_password(payload.password)
        user = self._repo.create_user_with_preferences(
            full_name=payload.full_name.strip(),
            email=email,
            password_hash=pw_hash,
            password_changed_at=now,
        )
        return AuthUserResponse.model_validate(user)

    def login(self, payload: LoginRequest) -> tuple[TokenResponse, str]:
        email = normalise_email(payload.email)
        user = self._repo.get_user_by_email(email)
        if (
            user is None
            or not user.is_active
            or not user.password_hash
            or not verify_password(payload.password, user.password_hash)
        ):
            raise AppException(
                "Invalid email or password.",
                code="invalid_credentials",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        now = datetime.now(UTC)
        user.last_login_at = now
        raw_refresh = generate_refresh_token()
        self._repo.create_session(
            user_id=user.id,
            refresh_token_hash=hash_refresh_token(raw_refresh),
            token_family_id=uuid4(),
            expires_at=now + timedelta(days=self._settings.refresh_token_expire_days),
        )

        access_token = create_access_token(user.id, self._settings)
        token_response = TokenResponse(
            access_token=access_token,
            expires_in=self._settings.access_token_expire_minutes * 60,
            user=AuthUserResponse.model_validate(user),
        )
        return token_response, raw_refresh

    def refresh(self, raw_refresh_token: str | None) -> tuple[TokenResponse, str]:
        if not raw_refresh_token:
            raise AppException(
                "Refresh token is required.",
                code="missing_refresh_token",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        now = datetime.now(UTC)
        token_hash = hash_refresh_token(raw_refresh_token)
        existing = self._repo.get_session_by_hash(token_hash)
        if existing is None:
            raise AppException(
                "Invalid refresh token.",
                code="invalid_refresh_token",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        # Reuse detection: if a rotated/revoked token is replayed, revoke the entire family
        if existing.revoked_at is not None or existing.replaced_by_session_id is not None:
            self._repo.revoke_token_family(existing.token_family_id, now)
            raise AppException(
                "Refresh token reuse detected. Session family revoked.",
                code="refresh_token_reused",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if existing.expires_at <= now:
            self._repo.revoke_session(existing.id, now)
            raise AppException(
                "Refresh token has expired.",
                code="refresh_token_expired",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user = self._repo.get_user_by_id(existing.user_id)
        if user is None or not user.is_active:
            self._repo.revoke_session(existing.id, now)
            raise AppException(
                "Account is inactive or unavailable.",
                code="inactive_user",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        new_raw_refresh = generate_refresh_token()
        new_session = self._repo.create_session(
            user_id=user.id,
            refresh_token_hash=hash_refresh_token(new_raw_refresh),
            token_family_id=existing.token_family_id,
            expires_at=now + timedelta(days=self._settings.refresh_token_expire_days),
        )
        existing.revoked_at = now
        existing.last_used_at = now
        existing.replaced_by_session_id = new_session.id

        access_token = create_access_token(user.id, self._settings)
        token_response = TokenResponse(
            access_token=access_token,
            expires_in=self._settings.access_token_expire_minutes * 60,
            user=AuthUserResponse.model_validate(user),
        )
        return token_response, new_raw_refresh

    def logout(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        existing = self._repo.get_session_by_hash(hash_refresh_token(raw_refresh_token))
        if existing is not None and existing.revoked_at is None:
            self._repo.revoke_session(existing.id, datetime.now(UTC))

    def logout_all(self, user: User) -> None:
        self._repo.revoke_all_user_sessions(user.id, datetime.now(UTC))

    def change_password(self, user: User, payload: ChangePasswordRequest) -> None:
        if not user.password_hash or not verify_password(
            payload.current_password, user.password_hash
        ):
            raise AppException(
                "Current password is incorrect.",
                code="invalid_credentials",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        now = datetime.now(UTC)
        user.password_hash = hash_password(payload.new_password)
        user.password_changed_at = now
        self._repo.revoke_all_user_sessions(user.id, now)
