from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from app.core.config import Settings, get_settings
from app.main import create_app
from app.modules.auth.dependencies import get_auth_repository
from app.modules.auth.models import AuthSession
from app.modules.auth.security import hash_password, verify_password
from app.modules.users.models import User
from fastapi.testclient import TestClient
from pydantic import ValidationError


class _InMemoryAuthRepo:
    def __init__(self) -> None:
        self.users_by_id: dict[UUID, User] = {}
        self.sessions_by_id: dict[UUID, AuthSession] = {}

    def get_user_by_email(self, normalised_email: str) -> User | None:
        return next((u for u in self.users_by_id.values() if u.email == normalised_email), None)

    def get_user_by_id(self, user_id: UUID) -> User | None:
        return self.users_by_id.get(user_id)

    def create_user_with_preferences(
        self,
        *,
        full_name: str,
        email: str,
        password_hash: str,
        password_changed_at: datetime,
    ) -> User:
        now = datetime.now(UTC)
        user = User(
            id=uuid4(),
            full_name=full_name,
            email=email,
            password_hash=password_hash,
            is_active=True,
            password_changed_at=password_changed_at,
            employment_type="salaried",
            tax_residence="India",
            created_at=now,
            updated_at=now,
        )
        self.users_by_id[user.id] = user
        return user

    def create_session(
        self,
        *,
        user_id: UUID,
        refresh_token_hash: str,
        token_family_id: UUID,
        expires_at: datetime,
    ) -> AuthSession:
        sess = AuthSession(
            id=uuid4(),
            user_id=user_id,
            refresh_token_hash=refresh_token_hash,
            token_family_id=token_family_id,
            created_at=datetime.now(UTC),
            expires_at=expires_at,
        )
        self.sessions_by_id[sess.id] = sess
        return sess

    def get_session_by_hash(self, token_hash: str) -> AuthSession | None:
        return next(
            (s for s in self.sessions_by_id.values() if s.refresh_token_hash == token_hash),
            None,
        )

    def revoke_session(self, session_id: UUID, revoked_at: datetime) -> None:
        sess = self.sessions_by_id.get(session_id)
        if sess and sess.revoked_at is None:
            sess.revoked_at = revoked_at

    def revoke_token_family(self, token_family_id: UUID, revoked_at: datetime) -> None:
        for sess in self.sessions_by_id.values():
            if sess.token_family_id == token_family_id and sess.revoked_at is None:
                sess.revoked_at = revoked_at

    def revoke_all_user_sessions(self, user_id: UUID, revoked_at: datetime) -> None:
        for sess in self.sessions_by_id.values():
            if sess.user_id == user_id and sess.revoked_at is None:
                sess.revoked_at = revoked_at


def _build_test_client() -> tuple[TestClient, _InMemoryAuthRepo]:
    settings = Settings(
        DATABASE_URL="",
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-bytes-long",
        AUTH_COOKIE_SECURE=False,
    )
    repo = _InMemoryAuthRepo()
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_auth_repository] = lambda: repo
    return TestClient(app), repo


def test_argon2id_hashing_supports_long_passphrases() -> None:
    passphrase = "correct horse battery staple " * 4
    hashed = hash_password(passphrase)
    assert hashed.startswith("$argon2id$")
    assert verify_password(passphrase, hashed)
    assert not verify_password("wrong-passphrase", hashed)


def test_production_rejects_insecure_auth_config() -> None:
    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", JWT_SECRET_KEY="short", AUTH_COOKIE_SECURE=True)
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="a" * 48,
            AUTH_COOKIE_SECURE=False,
        )


def test_register_login_me_refresh_rotation_and_reuse_detection() -> None:
    client, _repo = _build_test_client()

    # Short password rejected (422)
    short_pw = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test", "email": "User@Example.COM", "password": "short"},
    )
    assert short_pw.status_code == 422

    # Register normalises email & returns 201
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": "  Priya.Nair@Example.COM ",
            "password": "my-secure-passphrase-123",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["email"] == "priya.nair@example.com"

    # Duplicate email rejected (409)
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": "priya.nair@example.com",
            "password": "another-secure-passphrase",
        },
    )
    assert dup.status_code == 409

    # Login succeeds & sets HttpOnly refresh cookie
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "priya.nair@example.com", "password": "my-secure-passphrase-123"},
    )
    assert login.status_code == 200
    access_token = login.json()["access_token"]
    old_cookie = login.cookies.get("fiscally_refresh_token")
    assert old_cookie

    # /me succeeds with Bearer token
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "priya.nair@example.com"

    # Refresh rotates cookie
    refreshed = client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200
    new_cookie = refreshed.cookies.get("fiscally_refresh_token")
    assert new_cookie and new_cookie != old_cookie

    # Replaying the old rotated refresh token triggers family revocation (401)
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_cookie})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "refresh_token_reused"

    # The newly issued token is now also revoked because the whole family was revoked
    after_reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": new_cookie})
    assert after_reuse.status_code == 401


def test_seeded_user_without_password_cannot_login() -> None:
    client, repo = _build_test_client()
    now = datetime.now(UTC)
    repo.users_by_id[uuid4()] = User(
        id=uuid4(),
        full_name="Aarav Mehta",
        email="aarav.mehta@example.in",
        password_hash=None,
        is_active=True,
        employment_type="salaried_and_freelance",
        tax_residence="India",
        created_at=now,
        updated_at=now,
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "aarav.mehta@example.in", "password": "any-password-here"},
    )
    assert res.status_code == 401
