import { apiRequest } from '@/api/client';
import type {
  AccountCreateRequest,
  AccountResponse,
  AccountUpdateRequest,
  BalanceSnapshotCreateRequest,
  BalanceSnapshotResponse,
  PaginatedResponse,
} from '@/api/types';

export const accountsApi = {
  list(params?: { page?: number; page_size?: number; include_archived?: boolean }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<AccountResponse>>('/accounts', { params, signal });
  },

  create(payload: AccountCreateRequest) {
    return apiRequest<AccountResponse>('/accounts', {
      method: 'POST',
      body: payload,
    });
  },

  get(accountId: string, signal?: AbortSignal) {
    return apiRequest<AccountResponse>(`/accounts/${accountId}`, { signal });
  },

  update(accountId: string, payload: AccountUpdateRequest) {
    return apiRequest<AccountResponse>(`/accounts/${accountId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(accountId: string) {
    return apiRequest<AccountResponse>(`/accounts/${accountId}`, {
      method: 'DELETE',
    });
  },

  listBalances(accountId: string, params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<BalanceSnapshotResponse>>(`/accounts/${accountId}/balances`, {
      params,
      signal,
    });
  },

  recordBalance(accountId: string, payload: BalanceSnapshotCreateRequest) {
    return apiRequest<BalanceSnapshotResponse>(`/accounts/${accountId}/balances`, {
      method: 'POST',
      body: payload,
    });
  },
};
