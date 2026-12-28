import { apiRequest } from '@/api/client';
import type { ClusteringResultResponse, FullForecastResponse, TaxCalculationRequest, TaxCalculationResponse, TaxRegimeComparisonResponse } from '@/api/types';

export async function getForecast(horizonMonths = 3): Promise<FullForecastResponse> {
  return apiRequest<FullForecastResponse>('/ml/forecast', {
    params: { horizon_months: horizonMonths },
  });
}

export async function getCluster(): Promise<ClusteringResultResponse> {
  return apiRequest<ClusteringResultResponse>('/ml/cluster');
}

export async function calculateTax(body: TaxCalculationRequest): Promise<TaxCalculationResponse> {
  return apiRequest<TaxCalculationResponse>('/tax/calculate', { method: 'POST', body });
}

export async function compareTaxRegimes(body: TaxCalculationRequest): Promise<TaxRegimeComparisonResponse> {
  return apiRequest<TaxRegimeComparisonResponse>('/tax/compare', { method: 'POST', body });
}
