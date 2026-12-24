import { apiRequest } from '@/api/client';
import type {
  BackendRecordLinkType,
  DocumentLinkResponse,
  DocumentResponse,
  DocumentUpdateRequest,
  PaginatedResponse,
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
};
