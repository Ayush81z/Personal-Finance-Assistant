import { apiRequest } from '@/api/client';
import type {
  PaginatedResponse,
  TransactionCreateRequest,
  TransactionResponse,
  TransactionSummaryResponse,
  TransactionUpdateRequest,
  TransferCreateRequest,
  TransferResponse,
} from '@/api/types';

export interface TransactionListParams {
  page?: number;
  page_size?: number;
  account_id?: string;
  category_id?: string;
  transaction_type?: string;
  direction?: 'credit' | 'debit';
  start_date?: string;
  end_date?: string;
  verification_status?: string;
  provenance?: string;
  min_amount?: string;
  max_amount?: string;
  search?: string;
  sort_by?: 'transaction_date' | 'amount' | 'created_at';
  sort_order?: 'asc' | 'desc';
  [key: string]: string | number | boolean | null | undefined;
}

export const transactionsApi = {
  list(params?: TransactionListParams, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<TransactionResponse>>('/transactions', { params, signal });
  },

  create(payload: TransactionCreateRequest, idempotencyKey?: string) {
    return apiRequest<TransactionResponse>('/transactions', {
      method: 'POST',
      body: payload,
      idempotencyKey,
    });
  },

  get(transactionId: string, signal?: AbortSignal) {
    return apiRequest<TransactionResponse>(`/transactions/${transactionId}`, { signal });
  },

  update(transactionId: string, payload: TransactionUpdateRequest) {
    return apiRequest<TransactionResponse>(`/transactions/${transactionId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  archive(transactionId: string) {
    return apiRequest<TransactionResponse>(`/transactions/${transactionId}`, {
      method: 'DELETE',
    });
  },

  createTransfer(payload: TransferCreateRequest, idempotencyKey?: string) {
    return apiRequest<TransferResponse>('/transactions/transfers', {
      method: 'POST',
      body: payload,
      idempotencyKey,
    });
  },

  summary(params?: { start_date?: string; end_date?: string; account_id?: string }, signal?: AbortSignal) {
    return apiRequest<TransactionSummaryResponse>('/transactions/summary', { params, signal });
  },
};
