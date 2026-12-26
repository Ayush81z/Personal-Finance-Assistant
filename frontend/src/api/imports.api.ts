import { apiRequest } from '@/api/client';
import type {
  ImportApprovalResponse,
  ImportAuditEntryResponse,
  ImportBatchResponse,
  ImportBatchReviewDetail,
  ImportPreviewResponse,
  ImportRecordReviewItem,
  ImportReversalResponse,
  PipelineStatusResponse,
} from '@/api/types';

export const importsApi = {
  dispatch(importId: string) {
    return apiRequest<ImportBatchResponse>(`/imports/${importId}/dispatch`, {
      method: 'POST',
    });
  },

  runEtl(importId: string) {
    return apiRequest<unknown>(`/imports/${importId}/run-etl`, {
      method: 'POST',
    });
  },

  getPipelineStatus(importId: string, signal?: AbortSignal) {
    return apiRequest<PipelineStatusResponse>(`/imports/${importId}/pipeline-status`, { signal });
  },

  getArtifactPreview(
    importId: string,
    artifact: 'bronze' | 'silver' | 'quarantine' | 'reconciliation',
    signal?: AbortSignal,
  ) {
    return apiRequest<{ artifact: string; data: Record<string, unknown> }>(
      `/imports/${importId}/artifacts/${artifact}`,
      { signal },
    );
  },

  getReview(importId: string, signal?: AbortSignal) {
    return apiRequest<ImportBatchReviewDetail>(`/imports/${importId}/review`, { signal });
  },

  correctRecord(
    importId: string,
    recordId: string,
    payload: {
      transaction_date?: string | null;
      description?: string | null;
      amount?: string | null;
      direction?: 'credit' | 'debit' | null;
      transaction_type?: string | null;
      account_id?: string | null;
      category_id?: string | null;
      principal_amount?: string | null;
      interest_amount?: string | null;
      external_reference?: string | null;
      review_notes?: string | null;
    },
  ) {
    return apiRequest<ImportRecordReviewItem>(
      `/imports/${importId}/records/${recordId}/correct`,
      { method: 'PATCH', body: payload },
    );
  },

  resolveDuplicate(
    importId: string,
    recordId: string,
    payload: {
      resolution: 'keep_separate' | 'link_existing' | 'skip_duplicate' | 'merge_transfer';
      matched_transaction_id?: string | null;
      target_account_id?: string | null;
      notes?: string | null;
    },
  ) {
    return apiRequest<ImportRecordReviewItem>(
      `/imports/${importId}/records/${recordId}/resolve-duplicate`,
      { method: 'POST', body: payload },
    );
  },

  decideRecord(
    importId: string,
    recordId: string,
    payload: { decision: 'approved' | 'excluded' | 'pending'; notes?: string | null },
  ) {
    return apiRequest<ImportRecordReviewItem>(
      `/imports/${importId}/records/${recordId}/decide`,
      { method: 'POST', body: payload },
    );
  },

  bulkDecide(
    importId: string,
    payload: {
      decision: 'approved' | 'excluded';
      record_ids?: string[];
      only_eligible?: boolean;
      notes?: string | null;
    },
  ) {
    return apiRequest<ImportBatchReviewDetail>(`/imports/${importId}/records/bulk-decide`, {
      method: 'POST',
      body: payload,
    });
  },

  preview(importId: string, signal?: AbortSignal) {
    return apiRequest<ImportPreviewResponse>(`/imports/${importId}/preview`, { signal });
  },

  approve(importId: string, payload: { expected_review_version: number; idempotency_key?: string }) {
    return apiRequest<ImportApprovalResponse>(`/imports/${importId}/approve`, {
      method: 'POST',
      body: payload,
    });
  },

  reverse(importId: string, payload: { reason?: string }) {
    return apiRequest<ImportReversalResponse>(`/imports/${importId}/reverse`, {
      method: 'POST',
      body: payload,
    });
  },

  listAudits(importId: string, signal?: AbortSignal) {
    return apiRequest<ImportAuditEntryResponse[]>(`/imports/${importId}/audits`, { signal });
  },
};
