from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.db.session import get_db
from app.modules.auth.repository import AuthRepository
from app.modules.auth.security import decode_access_token
from app.modules.auth.service import AuthService
from app.modules.users.models import User

_bearer_scheme = HTTPBearer(auto_error=False)


def get_auth_repository(db: Annotated[Session, Depends(get_db)]) -> AuthRepository:
    return AuthRepository(db)


def get_auth_service(
    repo: Annotated[AuthRepository, Depends(get_auth_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    return AuthService(repo, settings)


def get_validated_access_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, Any]:
    """Validate credentials before any database dependency is resolved."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(
            "Authentication credentials were not provided.",
            code="not_authenticated",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    payload = decode_access_token(credentials.credentials, settings)
    try:
        UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise AppException(
            "Invalid access token subject.",
            code="invalid_token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    return payload


def get_current_user(
    payload: Annotated[dict[str, Any], Depends(get_validated_access_token)],
    repo: Annotated[AuthRepository, Depends(get_auth_repository)],
) -> User:
    user_id = UUID(str(payload["sub"]))

    user = repo.get_user_by_id(user_id)
    if user is None or not user.is_active:
        raise AppException(
            "User account is inactive or unavailable.",
            code="inactive_user",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if user.password_changed_at is not None:
        token_iat = int(payload.get("iat", 0))
        if token_iat < int(user.password_changed_at.timestamp()):
            raise AppException(
                "Session invalidated after password change. Please log in again.",
                code="token_revoked",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

    return user
