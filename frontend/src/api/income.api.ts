import { apiRequest } from '@/api/client';
import type {
  IncomeSourceCreateRequest,
  IncomeSourceResponse,
  IncomeSourceUpdateRequest,
  PaginatedResponse,
} from '@/api/types';

export const incomeApi = {
  list(params?: { page?: number; page_size?: number; include_archived?: boolean }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<IncomeSourceResponse>>('/income-sources', { params, signal });
  },

  create(payload: IncomeSourceCreateRequest) {
    return apiRequest<IncomeSourceResponse>('/income-sources', {
      method: 'POST',
      body: payload,
    });
  },

  update(id: string, payload: IncomeSourceUpdateRequest) {
    return apiRequest<IncomeSourceResponse>(`/income-sources/${id}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(id: string) {
    return apiRequest<IncomeSourceResponse>(`/income-sources/${id}`, {
      method: 'DELETE',
    });
  },
};
