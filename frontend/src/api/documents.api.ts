import { apiRequest, buildUrl, getAccessToken } from '@/api/client';
import { parseApiErrorResponse } from '@/api/errors';
import type {
  BackendRecordLinkType,
  DocumentLinkResponse,
  DocumentResponse,
  DocumentStatusResponse,
  DocumentUpdateRequest,
  DocumentUploadResponse,
  MonthlyAnalyticsResponse,
  PaginatedResponse,
  SimpleImportConfirmResponse,
  SimpleImportPreviewResponse,
} from '@/api/types';

export const documentsApi = {
  list(
    params?: {
      page?: number;
      page_size?: number;
      document_type?: string;
      verification_status?: string;
      include_archived?: boolean;
    },
    signal?: AbortSignal,
  ) {
    return apiRequest<PaginatedResponse<DocumentResponse>>('/documents', { params, signal });
  },

  get(documentId: string, signal?: AbortSignal) {
    return apiRequest<DocumentResponse>(`/documents/${documentId}`, { signal });
  },

  getStatus(documentId: string, signal?: AbortSignal) {
    return apiRequest<DocumentStatusResponse>(`/documents/${documentId}/status`, { signal });
  },

  uploadWithProgress(
    payload: {
      file: File;
      documentCategory: string;
      financialPeriod?: string;
      dataSourceId?: string;
      accountId?: string;
    },
    onProgress?: (percent: number) => void,
  ): Promise<DocumentUploadResponse> {
    const formData = new FormData();
    formData.append('file', payload.file);
    formData.append('document_category', payload.documentCategory);
    if (payload.financialPeriod) formData.append('financial_period', payload.financialPeriod);
    if (payload.dataSourceId) formData.append('data_source_id', payload.dataSourceId);
    if (payload.accountId) formData.append('account_id', payload.accountId);

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', buildUrl('/documents/upload'));
      xhr.withCredentials = true;
      const token = getAccessToken();
      if (token) {
        xhr.setRequestHeader('Authorization', `Bearer ${token}`);
      }
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && onProgress) {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        let parsed: unknown;
        try {
          parsed = xhr.responseText ? JSON.parse(xhr.responseText) : undefined;
        } catch {
          parsed = xhr.responseText;
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(parsed as DocumentUploadResponse);
        } else {
          reject(parseApiErrorResponse(xhr.status, parsed));
        }
      };
      xhr.onerror = () => {
        reject(parseApiErrorResponse(0, { message: 'Network error during file upload.' }));
      };
      xhr.send(formData);
    });
  },

  async downloadBlob(documentId: string): Promise<Blob> {
    const token = getAccessToken();
    const res = await fetch(buildUrl(`/documents/${documentId}/download`), {
      credentials: 'include',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw parseApiErrorResponse(res.status, await res.json().catch(() => undefined));
    }
    return res.blob();
  },

  update(documentId: string, payload: DocumentUpdateRequest) {
    return apiRequest<DocumentResponse>(`/documents/${documentId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(documentId: string) {
    return apiRequest<DocumentResponse>(`/documents/${documentId}`, {
      method: 'DELETE',
    });
  },

  listLinks(documentId: string, signal?: AbortSignal) {
    return apiRequest<DocumentLinkResponse[]>(`/documents/${documentId}/links`, { signal });
  },

  createLink(documentId: string, payload: { record_type: BackendRecordLinkType; record_id: string }) {
    return apiRequest<DocumentLinkResponse>(`/documents/${documentId}/links`, {
      method: 'POST',
      body: payload,
    });
  },

  removeLink(documentId: string, recordType: BackendRecordLinkType, recordId: string) {
    return apiRequest<void>(`/documents/${documentId}/links/${recordType}/${recordId}`, {
      method: 'DELETE',
    });
  },

  previewImport(documentId: string, accountId?: string) {
    return apiRequest<SimpleImportPreviewResponse>(`/documents/${documentId}/preview-import`, {
      method: 'POST',
      params: accountId ? { account_id: accountId } : undefined,
      timeoutMs: 60000,
    });
  },

  confirmImport(documentId: string, accountId?: string) {
    return apiRequest<SimpleImportConfirmResponse>(`/documents/${documentId}/confirm-import`, {
      method: 'POST',
      params: accountId ? { account_id: accountId } : undefined,
      timeoutMs: 60000,
    });
  },

  listMonthlyAnalytics(signal?: AbortSignal) {
    return apiRequest<MonthlyAnalyticsResponse[]>('/analytics/monthly', { signal });
  },

  refreshMonthlyAnalytics() {
    return apiRequest<MonthlyAnalyticsResponse[]>('/analytics/refresh', {
      method: 'POST',
      timeoutMs: 60000,
    });
  },
};
