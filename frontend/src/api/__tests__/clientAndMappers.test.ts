import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  apiRequest,
  buildUrl,
  getAccessToken,
  registerSessionExpiredHandler,
  setAccessToken,
} from '@/api/client';
import { ApiError } from '@/api/errors';
import {
  decimalStringToMinor,
  decimalStringToMinorOrNull,
  minorToDecimalString,
} from '@/api/mappers';

describe('API client and decimal mappers', () => {
  beforeEach(() => {
    setAccessToken(null);
    registerSessionExpiredHandler(null);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('serializes query parameters cleanly without empty/undefined keys', () => {
    const url = buildUrl('/transactions', {
      page: 2,
      page_size: 20,
      search: '',
      account_id: undefined,
      direction: 'debit',
    });
    expect(url).toContain('/transactions?');
    expect(url).toContain('page=2');
    expect(url).toContain('page_size=20');
    expect(url).toContain('direction=debit');
    expect(url).not.toContain('search=');
    expect(url).not.toContain('account_id=');
  });

  it('converts decimal strings to minor units and back without float drift', () => {
    expect(decimalStringToMinor('165000.50')).toBe(16500050);
    expect(decimalStringToMinor('-4250.05')).toBe(-425005);
    expect(decimalStringToMinor('0.00')).toBe(0);
    expect(decimalStringToMinorOrNull(null)).toBeNull();
    expect(minorToDecimalString(16500050)).toBe('165000.50');
    expect(minorToDecimalString(-425005)).toBe('-4250.05');
  });

  it('performs single-flight refresh on 401 and retries failed GET once', async () => {
    setAccessToken('expired-token');
    let callCount = 0;

    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/auth/refresh')) {
        return new Response(
          JSON.stringify({
            access_token: 'fresh-token',
            token_type: 'bearer',
            expires_in: 900,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }

      callCount += 1;
      if (callCount === 1) {
        return new Response(JSON.stringify({ detail: 'Expired' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    });

    const res = await apiRequest<{ ok: boolean }>('/accounts');
    expect(res.ok).toBe(true);
    expect(getAccessToken()).toBe('fresh-token');
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it('invokes sessionExpiredHandler when refresh fails on 401', async () => {
    setAccessToken('expired-token');
    const onExpired = vi.fn();
    registerSessionExpiredHandler(onExpired);

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/auth/refresh')) {
        return new Response(JSON.stringify({ detail: 'Invalid refresh' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(JSON.stringify({ detail: 'Unauthorized' }), {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      });
    });

    await expect(apiRequest('/overview/summary')).rejects.toBeInstanceOf(ApiError);
    expect(onExpired).toHaveBeenCalledTimes(1);
    expect(getAccessToken()).toBeNull();
  });

  it('does not retry non-idempotent POST on network failure', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Connection reset'));

    await expect(
      apiRequest('/transactions', { method: 'POST', body: { description: 'Test' } }),
    ).rejects.toMatchObject({ isNetworkError: true });

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
