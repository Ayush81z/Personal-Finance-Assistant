import { apiRequest } from '@/api/client';
import type {
  AssetCreateRequest,
  AssetResponse,
  AssetUpdateRequest,
  AssetValuationResponse,
  PaginatedResponse,
} from '@/api/types';

export const assetsApi = {
  list(params?: { page?: number; page_size?: number; include_archived?: boolean }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<AssetResponse>>('/assets', { params, signal });
  },

  create(payload: AssetCreateRequest) {
    return apiRequest<AssetResponse>('/assets', {
      method: 'POST',
      body: payload,
    });
  },

  update(assetId: string, payload: AssetUpdateRequest) {
    return apiRequest<AssetResponse>(`/assets/${assetId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(assetId: string) {
    return apiRequest<AssetResponse>(`/assets/${assetId}`, {
      method: 'DELETE',
    });
  },

  listValuations(assetId: string, params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<AssetValuationResponse>>(`/assets/${assetId}/valuations`, {
      params,
      signal,
    });
  },

  addValuation(
    assetId: string,
    payload: { estimated_value: string; valuation_date: string; document_id?: string | null },
  ) {
    return apiRequest<AssetValuationResponse>(`/assets/${assetId}/valuations`, {
      method: 'POST',
      body: payload,
    });
  },
};
