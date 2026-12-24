export interface ApiErrorDetail {
  loc?: Array<string | number>;
  msg?: string;
  type?: string;
  [key: string]: unknown;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly details?: ApiErrorDetail[];
  readonly isNetworkError: boolean;
  readonly isTimeout: boolean;

  constructor(params: {
    message: string;
    status: number;
    code: string;
    requestId?: string;
    details?: ApiErrorDetail[];
    isNetworkError?: boolean;
    isTimeout?: boolean;
  }) {
    super(params.message);
    this.name = 'ApiError';
    this.status = params.status;
    this.code = params.code;
    this.requestId = params.requestId;
    this.details = params.details;
    this.isNetworkError = Boolean(params.isNetworkError);
    this.isTimeout = Boolean(params.isTimeout);
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function isUnauthorizedError(error: unknown): boolean {
  return isApiError(error) && error.status === 401;
}

export function parseApiErrorResponse(status: number, body: unknown): ApiError {
  if (body && typeof body === 'object') {
    const record = body as Record<string, unknown>;
    if (record.error && typeof record.error === 'object') {
      const errObj = record.error as Record<string, unknown>;
      return new ApiError({
        status,
        code: typeof errObj.code === 'string' ? errObj.code : `http_${status}`,
        message:
          typeof errObj.message === 'string'
            ? errObj.message
            : `Request failed with status ${status}.`,
        requestId: typeof errObj.request_id === 'string' ? errObj.request_id : undefined,
        details: Array.isArray(errObj.details) ? (errObj.details as ApiErrorDetail[]) : undefined,
      });
    }
    if (typeof record.detail === 'string') {
      return new ApiError({
        status,
        code: `http_${status}`,
        message: record.detail,
      });
    }
  }

  return new ApiError({
    status,
    code: `http_${status}`,
    message:
      status === 401
        ? 'Your session has expired. Please sign in again.'
        : status === 429
          ? 'Too many requests. Please wait a moment and try again.'
          : `Request failed with status ${status}.`,
  });
}

export function formatApiErrorMessage(error: unknown, fallback = 'Something went wrong.'): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'The request timed out. Please check your connection and try again.';
    }
    if (error.isNetworkError) {
      return 'Unable to reach the Fiscally API server. Ensure the backend is running and try again.';
    }
    return error.message || fallback;
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}
