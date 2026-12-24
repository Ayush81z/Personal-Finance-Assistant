from typing import Annotated

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.users.models import User
from app.modules.users.repository import UsersRepository
from app.modules.users.schemas import (
    UserPreferenceResponse,
    UserPreferenceUpdate,
    UserProfileResponse,
    UserProfileUpdate,
)
from app.modules.users.service import UsersService
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

router = APIRouter(prefix="/users", tags=["users"])


def _get_service(db: Annotated[Session, Depends(get_db)]) -> UsersService:
    return UsersService(UsersRepository(db))


@router.get("/me", response_model=UserProfileResponse)
def get_my_profile(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UsersService, Depends(_get_service)],
) -> UserProfileResponse:
    return service.get_profile(current_user)


@router.patch("/me", response_model=UserProfileResponse)
def update_my_profile(
    payload: UserProfileUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UsersService, Depends(_get_service)],
) -> UserProfileResponse:
    return service.update_profile(current_user, payload)


@router.get("/me/preferences", response_model=UserPreferenceResponse)
def get_my_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UsersService, Depends(_get_service)],
) -> UserPreferenceResponse:
    return service.get_preferences(current_user)


@router.patch("/me/preferences", response_model=UserPreferenceResponse)
def update_my_preferences(
    payload: UserPreferenceUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UsersService, Depends(_get_service)],
) -> UserPreferenceResponse:
    return service.update_preferences(current_user, payload)
