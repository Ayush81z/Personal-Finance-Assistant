import { apiRequest, setAccessToken } from '@/api/client';
import type { AuthUserResponse, MessageResponse, TokenResponse } from '@/api/types';

export const authApi = {
  register(payload: { full_name: string; email: string; password: string }) {
    return apiRequest<AuthUserResponse>('/auth/register', {
      method: 'POST',
      body: payload,
      skipAuth: true,
    });
  },

  async login(payload: { email: string; password: string }) {
    const res = await apiRequest<TokenResponse>('/auth/login', {
      method: 'POST',
      body: payload,
      skipAuth: true,
    });
    setAccessToken(res.access_token);
    return res;
  },

  async refresh() {
    const res = await apiRequest<TokenResponse>('/auth/refresh', {
      method: 'POST',
      skipAuth: true,
    });
    setAccessToken(res.access_token);
    return res;
  },

  async logout() {
    try {
      return await apiRequest<MessageResponse>('/auth/logout', {
        method: 'POST',
      });
    } finally {
      setAccessToken(null);
    }
  },

  async logoutAll() {
    try {
      return await apiRequest<MessageResponse>('/auth/logout-all', {
        method: 'POST',
      });
    } finally {
      setAccessToken(null);
    }
  },

  me(signal?: AbortSignal) {
    return apiRequest<AuthUserResponse>('/auth/me', { signal });
  },

  changePassword(payload: { current_password: string; new_password: string }) {
    return apiRequest<MessageResponse>('/auth/change-password', {
      method: 'POST',
      body: payload,
    });
  },
};
