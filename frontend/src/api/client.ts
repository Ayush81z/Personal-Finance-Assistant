import { ApiError, parseApiErrorResponse } from '@/api/errors';
import type { TokenResponse } from '@/api/types';

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
).replace(/\/+$/, '');

let inMemoryAccessToken: string | null = null;
let singleFlightRefreshPromise: Promise<string | null> | null = null;
let sessionExpiredHandler: (() => void) | null = null;

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

export function registerSessionExpiredHandler(handler: (() => void) | null): void {
  sessionExpiredHandler = handler;
}

export type QueryParamValue = string | number | boolean | null | undefined;

export interface ApiRequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  params?: Record<string, QueryParamValue>;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  timeoutMs?: number;
  skipAuth?: boolean;
  idempotencyKey?: string;
  retryOnNetworkError?: boolean;
  _hasRetriedAuth?: boolean;
}

export function buildUrl(path: string, params?: Record<string, QueryParamValue>): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const url = new URL(`${API_BASE_URL}${normalizedPath}`);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null && value !== '') {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url.toString();
}

export async function refreshAccessTokenSingleFlight(): Promise<string | null> {
  if (singleFlightRefreshPromise) {
    return singleFlightRefreshPromise;
  }

  singleFlightRefreshPromise = (async () => {
    try {
      const response = await fetch(buildUrl('/auth/refresh'), {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      if (!response.ok) {
        inMemoryAccessToken = null;
        return null;
      }
      const data = (await response.json()) as TokenResponse;
      inMemoryAccessToken = data.access_token;
      return data.access_token;
    } catch {
      return null;
    } finally {
      singleFlightRefreshPromise = null;
    }
  })();

  return singleFlightRefreshPromise;
}

async function parseResponseBody(response: Response): Promise<unknown> {
  if (response.status === 204) {
    return undefined;
  }
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return response.json();
  }
  const text = await response.text();
  return text || undefined;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    params,
    headers = {},
    signal,
    timeoutMs = 15000,
    skipAuth = false,
    idempotencyKey,
    retryOnNetworkError = method === 'GET',
    _hasRetriedAuth = false,
  } = options;

  const url = buildUrl(path, params);
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const timeoutHandle = globalThis.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const requestHeaders: Record<string, string> = {
    ...headers,
  };
  if (body !== undefined && !isFormData && !requestHeaders['Content-Type']) {
    requestHeaders['Content-Type'] = 'application/json';
  }
  if (!skipAuth && inMemoryAccessToken) {
    requestHeaders.Authorization = `Bearer ${inMemoryAccessToken}`;
  }
  if (idempotencyKey) {
    requestHeaders['Idempotency-Key'] = idempotencyKey;
  }

  try {
    const response = await fetch(url, {
      method,
      credentials: 'include',
      headers: requestHeaders,
      body: body !== undefined ? (isFormData ? (body as FormData) : JSON.stringify(body)) : undefined,
      signal: controller.signal,
    });

    if (response.status === 401 && !skipAuth && !_hasRetriedAuth && !path.startsWith('/auth/')) {
      const nextToken = await refreshAccessTokenSingleFlight();
      if (nextToken) {
        return apiRequest<T>(path, {
          ...options,
          _hasRetriedAuth: true,
        });
      }
      inMemoryAccessToken = null;
      sessionExpiredHandler?.();
      const errBody = await parseResponseBody(response).catch(() => undefined);
      throw parseApiErrorResponse(401, errBody);
    }

    const parsedBody = await parseResponseBody(response);
    if (!response.ok) {
      throw parseApiErrorResponse(response.status, parsedBody);
    }

    return parsedBody as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }

    if (timedOut) {
      throw new ApiError({
        status: 0,
        code: 'timeout',
        message: 'The request timed out.',
        isTimeout: true,
      });
    }

    if (signal?.aborted) {
      throw new ApiError({
        status: 0,
        code: 'aborted',
        message: 'The request was cancelled.',
      });
    }

    if (retryOnNetworkError && method === 'GET') {
      return apiRequest<T>(path, {
        ...options,
        retryOnNetworkError: false,
      });
    }

    throw new ApiError({
      status: 0,
      code: 'network_error',
      message: 'Unable to reach the Fiscally API server.',
      isNetworkError: true,
    });
  } finally {
    globalThis.clearTimeout(timeoutHandle);
    if (signal) {
      signal.removeEventListener('abort', onExternalAbort);
    }
  }
}
