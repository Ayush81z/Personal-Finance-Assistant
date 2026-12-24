import { apiRequest } from '@/api/client';
import type {
  LiabilityBalanceResponse,
  LiabilityCreateRequest,
  LiabilityResponse,
  LiabilityUpdateRequest,
  PaginatedResponse,
} from '@/api/types';

export const liabilitiesApi = {
  list(params?: { page?: number; page_size?: number; include_archived?: boolean }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<LiabilityResponse>>('/liabilities', { params, signal });
  },

  create(payload: LiabilityCreateRequest) {
    return apiRequest<LiabilityResponse>('/liabilities', {
      method: 'POST',
      body: payload,
    });
  },

  update(liabilityId: string, payload: LiabilityUpdateRequest) {
    return apiRequest<LiabilityResponse>(`/liabilities/${liabilityId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(liabilityId: string) {
    return apiRequest<LiabilityResponse>(`/liabilities/${liabilityId}`, {
      method: 'DELETE',
    });
  },

  listBalances(liabilityId: string, params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<LiabilityBalanceResponse>>(
      `/liabilities/${liabilityId}/balances`,
      { params, signal },
    );
  },

  addBalance(
    liabilityId: string,
    payload: { outstanding_principal: string; balance_date: string; document_id?: string | null },
  ) {
    return apiRequest<LiabilityBalanceResponse>(`/liabilities/${liabilityId}/balances`, {
      method: 'POST',
      body: payload,
    });
  },
};
