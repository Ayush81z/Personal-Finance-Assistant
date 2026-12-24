from app.core.pagination import round_money
from app.modules.users.models import User
from app.modules.users.repository import UsersRepository
from app.modules.users.schemas import (
    UserPreferenceResponse,
    UserPreferenceUpdate,
    UserProfileResponse,
    UserProfileUpdate,
)


class UsersService:
    def __init__(self, repo: UsersRepository) -> None:
        self._repo = repo

    def get_profile(self, user: User) -> UserProfileResponse:
        return UserProfileResponse.model_validate(user)

    def update_profile(self, user: User, payload: UserProfileUpdate) -> UserProfileResponse:
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            if field == "full_name" and isinstance(value, str):
                value = value.strip()
            setattr(user, field, value)
        return UserProfileResponse.model_validate(user)

    def get_preferences(self, user: User) -> UserPreferenceResponse:
        prefs = self._repo.get_preferences(user.id)
        if prefs is None:
            prefs = self._repo.create_default_preferences(user.id)
        return UserPreferenceResponse.model_validate(prefs)

    def update_preferences(
        self, user: User, payload: UserPreferenceUpdate
    ) -> UserPreferenceResponse:
        prefs = self._repo.get_preferences(user.id)
        if prefs is None:
            prefs = self._repo.create_default_preferences(user.id)
        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            if field == "minimum_cash_reserve" and value is not None:
                value = round_money(value)
            setattr(prefs, field, value)
        return UserPreferenceResponse.model_validate(prefs)
