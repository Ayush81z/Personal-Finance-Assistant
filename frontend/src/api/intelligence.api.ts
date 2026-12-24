import { apiRequest } from '@/api/client';
import type {
  ActionPlanResponse,
  FinancialReportResponse,
  FinancialScenarioResponse,
  ForecastRunResponse,
  GeneratedContentResponse,
  PaginatedResponse,
  TaxAssessmentResponse,
  TaxReserveResponse,
} from '@/api/types';

export const intelligenceApi = {
  listForecasts(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<ForecastRunResponse>>('/forecasts', { params, signal });
  },

  getForecast(forecastId: string, signal?: AbortSignal) {
    return apiRequest<ForecastRunResponse>(`/forecasts/${forecastId}`, { signal });
  },

  listTaxAssessments(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<TaxAssessmentResponse>>('/tax/assessments', { params, signal });
  },

  listTaxReserves(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<TaxReserveResponse>>('/tax/reserves', { params, signal });
  },

  listScenarios(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<FinancialScenarioResponse>>('/scenarios', { params, signal });
  },

  getScenario(scenarioId: string, signal?: AbortSignal) {
    return apiRequest<FinancialScenarioResponse>(`/scenarios/${scenarioId}`, { signal });
  },

  listActions(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<ActionPlanResponse>>('/actions', { params, signal });
  },

  getAction(actionId: string, signal?: AbortSignal) {
    return apiRequest<ActionPlanResponse>(`/actions/${actionId}`, { signal });
  },

  listReports(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<FinancialReportResponse>>('/reports', { params, signal });
  },

  listContent(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<GeneratedContentResponse>>('/content', { params, signal });
  },
};
