import { apiRequest } from '@/api/client';
import type { CashflowSummaryResponse } from '@/api/types';

export const cashflowApi = {
  getSummary(params?: { start_date?: string; end_date?: string }, signal?: AbortSignal) {
    return apiRequest<CashflowSummaryResponse>('/cashflow/summary', { params, signal });
  },
};
