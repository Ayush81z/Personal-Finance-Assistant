from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status

from app.core.config import Settings, get_settings
from app.modules.auth.dependencies import get_auth_service, get_current_user
from app.modules.auth.schemas import (
    AuthUserResponse,
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.modules.auth.service import AuthService
from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "fiscally_refresh_token"


def _set_refresh_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="none" if settings.auth_cookie_secure else "lax",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path=f"{settings.api_prefix}/auth",
    )


def _clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="none" if settings.auth_cookie_secure else "lax",
        path=f"{settings.api_prefix}/auth",
    )


@router.post("/register", response_model=AuthUserResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: RegisterRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthUserResponse:
    return auth_service.register(payload)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def login_user(
    payload: LoginRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    token_response, raw_refresh = auth_service.login(payload)
    _set_refresh_cookie(response, raw_refresh, settings)
    return token_response


@router.post("/refresh", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def refresh_session(
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    payload: RefreshRequest | None = None,
    cookie_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
) -> TokenResponse:
    raw_token = (
        payload.refresh_token if payload and payload.refresh_token else None
    ) or cookie_token
    token_response, new_refresh = auth_service.refresh(raw_token)
    _set_refresh_cookie(response, new_refresh, settings)
    return token_response


@router.post("/logout", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def logout_user(
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    payload: RefreshRequest | None = None,
    cookie_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
) -> MessageResponse:
    raw_token = (
        payload.refresh_token if payload and payload.refresh_token else None
    ) or cookie_token
    auth_service.logout(raw_token)
    _clear_refresh_cookie(response, settings)
    return MessageResponse(message="Logged out successfully.")


@router.post("/logout-all", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def logout_all_sessions(
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MessageResponse:
    auth_service.logout_all(current_user)
    _clear_refresh_cookie(response, settings)
    return MessageResponse(message="All active sessions revoked.")


@router.get("/me", response_model=AuthUserResponse, status_code=status.HTTP_200_OK)
def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> AuthUserResponse:
    return AuthUserResponse.model_validate(current_user)


@router.post("/change-password", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MessageResponse:
    auth_service.change_password(current_user, payload)
    _clear_refresh_cookie(response, settings)
    return MessageResponse(message="Password updated and active sessions revoked.")
