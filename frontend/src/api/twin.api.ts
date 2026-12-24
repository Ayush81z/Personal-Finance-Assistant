import { apiRequest } from '@/api/client';
import type { FinancialTwinStateResponse, NetWorthHistoryResponse } from '@/api/types';

export const twinApi = {
  getState(signal?: AbortSignal) {
    return apiRequest<FinancialTwinStateResponse>('/financial-twin/state', { signal });
  },

  getNetWorthHistory(signal?: AbortSignal) {
    return apiRequest<NetWorthHistoryResponse>('/financial-twin/net-worth-history', { signal });
  },
};
