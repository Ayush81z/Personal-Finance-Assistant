import { apiRequest } from '@/api/client';
import type {
  DataSourceCreateRequest,
  DataSourceResponse,
  DataSourceUpdateRequest,
  ImportBatchResponse,
  ImportRecordResponse,
  PaginatedResponse,
} from '@/api/types';

export const sourcesApi = {
  list(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<DataSourceResponse>>('/data-sources', { params, signal });
  },

  create(payload: DataSourceCreateRequest) {
    return apiRequest<DataSourceResponse>('/data-sources', {
      method: 'POST',
      body: payload,
    });
  },

  get(sourceId: string, signal?: AbortSignal) {
    return apiRequest<DataSourceResponse>(`/data-sources/${sourceId}`, { signal });
  },

  update(sourceId: string, payload: DataSourceUpdateRequest) {
    return apiRequest<DataSourceResponse>(`/data-sources/${sourceId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(sourceId: string) {
    return apiRequest<DataSourceResponse>(`/data-sources/${sourceId}`, {
      method: 'DELETE',
    });
  },

  listImports(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<ImportBatchResponse>>('/imports', { params, signal });
  },

  getImport(importId: string, signal?: AbortSignal) {
    return apiRequest<ImportBatchResponse>(`/imports/${importId}`, { signal });
  },

  listImportRecords(
    importId: string,
    params?: { page?: number; page_size?: number },
    signal?: AbortSignal,
  ) {
    return apiRequest<PaginatedResponse<ImportRecordResponse>>(`/imports/${importId}/records`, {
      params,
      signal,
    });
  },
};
