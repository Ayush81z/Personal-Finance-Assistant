import { apiRequest } from '@/api/client';
import type {
  GoalAllocationCreateRequest,
  GoalAllocationResponse,
  GoalCreateRequest,
  GoalResponse,
  GoalUpdateRequest,
  PaginatedResponse,
} from '@/api/types';

export const goalsApi = {
  list(params?: { page?: number; page_size?: number; include_archived?: boolean }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<GoalResponse>>('/goals', { params, signal });
  },

  create(payload: GoalCreateRequest) {
    return apiRequest<GoalResponse>('/goals', {
      method: 'POST',
      body: payload,
    });
  },

  update(goalId: string, payload: GoalUpdateRequest) {
    return apiRequest<GoalResponse>(`/goals/${goalId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(goalId: string) {
    return apiRequest<GoalResponse>(`/goals/${goalId}`, {
      method: 'DELETE',
    });
  },

  allocate(goalId: string, payload: GoalAllocationCreateRequest) {
    return apiRequest<GoalAllocationResponse>(`/goals/${goalId}/allocations`, {
      method: 'POST',
      body: payload,
    });
  },

  removeAllocation(goalId: string, allocationId: string) {
    return apiRequest<void>(`/goals/${goalId}/allocations/${allocationId}`, {
      method: 'DELETE',
    });
  },
};
