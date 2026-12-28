import { apiRequest } from '@/api/client';
import type {
  ActionHistoryResponse,
  ActionPlanResponse,
  OutcomeVerificationResponse,
  PaginatedResponse,
  RecommendationEffectivenessResponse,
  RecommendationsResponse,
} from '@/api/types';

export interface ActionTaskPayload {
  task_description: string;
  target_amount?: number | null;
  due_date?: string | null;
}

export interface ActionPlanPayload {
  title?: string | null;
  objective?: string | null;
  expected_outcome?: Record<string, unknown>;
  target_amount?: number | null;
  monthly_contribution?: number | null;
  duration_months?: number | null;
  target_date?: string | null;
  decision_notes?: string | null;
  tasks?: ActionTaskPayload[];
  recommendation_id?: string | null;
  recommendation_category?: string | null;
}

export interface ActionPlanFromRecommendationPayload {
  recommendation_id: string;
  title?: string | null;
  objective?: string | null;
  expected_outcome?: Record<string, unknown> | null;
  target_amount?: number | null;
  monthly_contribution?: number | null;
  duration_months?: number | null;
  target_date?: string | null;
  decision_notes?: string | null;
  tasks?: ActionTaskPayload[] | null;
}

export interface ActionPlanUpdatePayload {
  title?: string | null;
  objective?: string | null;
  expected_outcome?: Record<string, unknown> | null;
  target_amount?: number | null;
  monthly_contribution?: number | null;
  duration_months?: number | null;
  target_date?: string | null;
  decision_notes?: string | null;
  approval_status?: 'pending_approval' | 'approved' | 'rejected' | 'cancelled';
  execution_status?: 'proposed' | 'in_progress' | 'completed' | 'failed' | 'cancelled';
}

export interface ActionTaskUpdatePayload {
  task_description?: string;
  target_amount?: number | null;
  due_date?: string | null;
  completion_status?: 'pending' | 'in_progress' | 'completed' | 'skipped';
}

export const optimisationApi = {
  getRecommendations(signal?: AbortSignal) {
    return apiRequest<RecommendationsResponse>('/recommendations', { signal });
  },

  listActionPlans(
    params?: {
      page?: number;
      page_size?: number;
      approval_status?: string;
      execution_status?: string;
      category?: string;
    },
    signal?: AbortSignal,
  ) {
    return apiRequest<PaginatedResponse<ActionPlanResponse>>('/action-plans', { params, signal });
  },

  getActionPlan(planId: string, signal?: AbortSignal) {
    return apiRequest<ActionPlanResponse>(`/action-plans/${planId}`, { signal });
  },

  createActionPlan(payload: ActionPlanPayload) {
    return apiRequest<ActionPlanResponse>('/action-plans', { method: 'POST', body: payload });
  },

  createFromRecommendation(payload: ActionPlanFromRecommendationPayload) {
    return apiRequest<ActionPlanResponse>('/action-plans/from-recommendation', {
      method: 'POST',
      body: payload,
    });
  },

  updateActionPlan(planId: string, payload: ActionPlanUpdatePayload) {
    return apiRequest<ActionPlanResponse>(`/action-plans/${planId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  deleteActionPlan(planId: string) {
    return apiRequest<void>(`/action-plans/${planId}`, { method: 'DELETE' });
  },

  addTask(planId: string, payload: ActionTaskPayload) {
    return apiRequest<ActionPlanResponse>(`/action-plans/${planId}/tasks`, {
      method: 'POST',
      body: payload,
    });
  },

  updateTask(planId: string, taskId: string, payload: ActionTaskUpdatePayload) {
    return apiRequest<ActionPlanResponse>(`/action-plans/${planId}/tasks/${taskId}`, {
      method: 'PATCH',
      body: payload,
    });
  },

  deleteTask(planId: string, taskId: string) {
    return apiRequest<ActionPlanResponse>(`/action-plans/${planId}/tasks/${taskId}`, {
      method: 'DELETE',
    });
  },

  listActionHistory(planId: string, params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<ActionHistoryResponse>>(
      `/action-plans/${planId}/history`,
      { params, signal },
    );
  },

  verifyOutcome(
    planId: string,
    payload: { verification_period_start: string; verification_period_end: string; notes?: string | null },
  ) {
    return apiRequest<OutcomeVerificationResponse>(`/action-plans/${planId}/verify`, {
      method: 'POST',
      body: payload,
    });
  },

  listPlanVerifications(planId: string, params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<OutcomeVerificationResponse>>(
      `/action-plans/${planId}/verifications`,
      { params, signal },
    );
  },

  listOutcomeVerifications(
    params?: { page?: number; page_size?: number; plan_id?: string; overall_status?: string },
    signal?: AbortSignal,
  ) {
    return apiRequest<PaginatedResponse<OutcomeVerificationResponse>>('/outcome-verifications', {
      params,
      signal,
    });
  },

  listEffectiveness(params?: { page?: number; page_size?: number }, signal?: AbortSignal) {
    return apiRequest<PaginatedResponse<RecommendationEffectivenessResponse>>(
      '/recommendation-effectiveness',
      { params, signal },
    );
  },
};
