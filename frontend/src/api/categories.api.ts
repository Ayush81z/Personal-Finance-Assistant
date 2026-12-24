import { apiRequest } from '@/api/client';
import type { CategoryCreateRequest, CategoryResponse } from '@/api/types';

export const categoriesApi = {
  list(signal?: AbortSignal) {
    return apiRequest<CategoryResponse[]>('/categories', { signal });
  },

  create(payload: CategoryCreateRequest) {
    return apiRequest<CategoryResponse>('/categories', {
      method: 'POST',
      body: payload,
    });
  },

  update(categoryId: string, payload: Partial<CategoryCreateRequest>) {
    return apiRequest<CategoryResponse>(`/categories/${categoryId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(categoryId: string) {
    return apiRequest<CategoryResponse>(`/categories/${categoryId}`, {
      method: 'DELETE',
    });
  },
};
