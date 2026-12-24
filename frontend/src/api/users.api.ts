import { apiRequest } from '@/api/client';
import type {
  UserPreferenceResponse,
  UserPreferenceUpdateRequest,
  UserProfileResponse,
  UserProfileUpdateRequest,
} from '@/api/types';

export const usersApi = {
  getProfile(signal?: AbortSignal) {
    return apiRequest<UserProfileResponse>('/users/me', { signal });
  },

  updateProfile(payload: UserProfileUpdateRequest) {
    return apiRequest<UserProfileResponse>('/users/me', {
      method: 'PATCH',
      body: payload,
    });
  },

  getPreferences(signal?: AbortSignal) {
    return apiRequest<UserPreferenceResponse>('/users/me/preferences', { signal });
  },

  updatePreferences(payload: UserPreferenceUpdateRequest) {
    return apiRequest<UserPreferenceResponse>('/users/me/preferences', {
      method: 'PATCH',
      body: payload,
    });
  },
};
