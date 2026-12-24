import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import Settings
from app.core.exceptions import AppException

_password_hasher = PasswordHash((Argon2Hasher(),))


def normalise_email(email: str) -> str:
    """Normalise email addresses consistently for storage and lookup."""
    return email.strip().lower()


def hash_password(plain_password: str) -> str:
    """Hash a password or passphrase using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    return _password_hasher.verify(plain_password, password_hash)


def generate_refresh_token() -> str:
    """Generate a cryptographically random URL-safe refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Hash a raw refresh token with SHA-256 before database persistence."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _require_jwt_secret(settings: Settings) -> str:
    if not settings.jwt_secret_key:
        raise AppException(
            "Authentication is not configured (JWT_SECRET_KEY is missing).",
            code="auth_not_configured",
            status_code=503,
        )
    return settings.jwt_secret_key


def create_access_token(user_id: UUID, settings: Settings) -> str:
    """Issue a short-lived signed JWT access token."""
    secret = _require_jwt_secret(settings)
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid4()),
        "type": "access",
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Validate signature, issuer, audience, expiry, and token type of a JWT access token."""
    secret = _require_jwt_secret(settings)
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "exp", "iat", "iss", "aud", "type"]},
        )
    except jwt.PyJWTError as exc:
        raise AppException(
            "Invalid or expired access token.",
            code="invalid_token",
            status_code=401,
        ) from exc

    if payload.get("type") != "access":
        raise AppException("Invalid token type.", code="invalid_token", status_code=401)
    return payload
