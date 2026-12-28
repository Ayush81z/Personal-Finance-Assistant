import { apiRequest } from '@/api/client';
import type {
  FullMlInsightsResponse,
  RetrainResponse,
  RiskClassificationResponse,
  TransactionCategoryResponse,
} from '@/api/types';

export interface RiskOverrideRequest {
  income_monthly?: number;
  expenses_monthly?: number;
  savings_rate_pct?: number;
  dti_ratio_pct?: number;
  emergency_fund_months?: number;
  total_liabilities?: number;
  net_worth?: number;
  num_active_liabilities?: number;
}

export interface TransactionCategoryRequest {
  description: string;
  amount: number;
}

/** Full ML insights — risk classification + recent transaction predictions. */
export async function getMlInsights(): Promise<FullMlInsightsResponse> {
  return apiRequest<FullMlInsightsResponse>('/ml/insights');
}

/** Classify financial risk, optionally with feature overrides for what-if analysis. */
export async function classifyRisk(
  overrides?: RiskOverrideRequest,
): Promise<RiskClassificationResponse> {
  return apiRequest<RiskClassificationResponse>('/ml/classify/risk', {
    method: 'POST',
    body: overrides ?? {},
  });
}

/** Predict the spending category for a single transaction. */
export async function classifyTransaction(
  req: TransactionCategoryRequest,
): Promise<TransactionCategoryResponse> {
  return apiRequest<TransactionCategoryResponse>('/ml/classify/transaction', {
    method: 'POST',
    body: req,
  });
}

/** Force retrain both classifiers and return evaluation metrics. */
export async function retrainModels(): Promise<RetrainResponse> {
  return apiRequest<RetrainResponse>('/ml/retrain', { method: 'POST' });
}
