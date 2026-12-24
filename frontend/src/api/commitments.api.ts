import { apiRequest } from '@/api/client';
import type {
  CommitmentCreateRequest,
  CommitmentResponse,
  CommitmentUpdateRequest,
  PaginatedResponse,
} from '@/api/types';

export const commitmentsApi = {
  list(params?: { page?: number; page_size?: number; include_archived?: boolean }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<CommitmentResponse>>('/commitments', { params, signal });
  },

  create(payload: CommitmentCreateRequest) {
    return apiRequest<CommitmentResponse>('/commitments', {
      method: 'POST',
      body: payload,
    });
  },

  update(id: string, payload: CommitmentUpdateRequest) {
    return apiRequest<CommitmentResponse>(`/commitments/${id}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(id: string) {
    return apiRequest<CommitmentResponse>(`/commitments/${id}`, {
      method: 'DELETE',
    });
  },
};
