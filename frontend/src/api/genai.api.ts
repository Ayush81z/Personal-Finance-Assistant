import { apiRequest } from '@/api/client';
import type {
  ActionApprovalResponse,
  AiConversationResponse,
  AiConversationSummaryResponse,
  AiStatusResponse,
  ChatResponse,
  FinancialReportResponse,
  GenerateReportRequest,
} from '@/api/types';

export const genaiApi = {
  getStatus(signal?: AbortSignal) {
    return apiRequest<AiStatusResponse>('/ai/status', { signal, timeoutMs: 30000 });
  },

  listConversations(signal?: AbortSignal) {
    return apiRequest<AiConversationSummaryResponse[]>('/ai/conversations', { signal });
  },

  createConversation(title?: string) {
    return apiRequest<AiConversationResponse>('/ai/conversations', {
      method: 'POST',
      body: title ? { title } : {},
    });
  },

  getConversation(conversationId: string, signal?: AbortSignal) {
    return apiRequest<AiConversationResponse>(`/ai/conversations/${conversationId}`, { signal });
  },

  renameConversation(conversationId: string, title: string) {
    return apiRequest<AiConversationResponse>(`/ai/conversations/${conversationId}`, {
      method: 'PATCH',
      body: { title },
    });
  },

  deleteConversation(conversationId: string) {
    return apiRequest<void>(`/ai/conversations/${conversationId}`, { method: 'DELETE' });
  },

  sendMessage(conversationId: string, content: string, signal?: AbortSignal) {
    return apiRequest<ChatResponse>(`/ai/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: { content },
      signal,
      // Provider calls can try a fallback model, so allow more than the
      // default request timeout while still bounding the operation.
      timeoutMs: 120000,
    });
  },

  resolveAction(
    conversationId: string,
    payload: { proposal_id: string; approved: boolean; decision_notes?: string | null },
  ) {
    return apiRequest<ActionApprovalResponse>(
      `/ai/conversations/${conversationId}/actions/approve`,
      {
        method: 'POST',
        body: payload,
        timeoutMs: 30000,
      },
    );
  },

  generateReport(payload: GenerateReportRequest, signal?: AbortSignal) {
    return apiRequest<FinancialReportResponse>('/reports/generate', {
      method: 'POST',
      body: payload,
      signal,
      timeoutMs: 120000,
    });
  },
};
