import { apiRequest } from '@/api/client';
import type { OverviewSummaryResponse } from '@/api/types';

export const overviewApi = {
  getSummary(params?: { start_date?: string; end_date?: string }, signal?: AbortSignal) {
    return apiRequest<OverviewSummaryResponse>('/overview/summary', { params, signal });
  },
};
