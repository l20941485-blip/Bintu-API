import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', async () => {
  class ApiError extends Error {
    status: number;
    code?: string;
    constructor(status: number, message: string, code?: string) {
      super(message);
      this.status = status;
      this.code = code;
    }
  }
  return { ApiError, apiRequest: (...args: unknown[]) => apiRequest(...args) };
});

import { ApiError } from './client';
import { createAdminKey, describeAdminError, listAdminKeys, revokeAdminKey } from './admin';

beforeEach(() => apiRequest.mockReset());

describe('admin keys api', () => {
  it('lists keys with session-only auth and normalises ids', async () => {
    apiRequest.mockResolvedValue({
      keys: [{ id: 'k1', name: 'prod', scopes: ['read'], created_at: '2026-12-20T00:00:00Z' }],
    });
    const keys = await listAdminKeys();
    expect(keys[0]).toMatchObject({ id: 'k1', name: 'prod', revokedAt: null, lastUsedAt: null });
    expect(apiRequest).toHaveBeenCalledWith('/admin/v1/keys', { auth: 'session' });
  });

  it('adds organization_id to the query string', async () => {
    apiRequest.mockResolvedValue({ keys: [] });
    await listAdminKeys('org-1');
    expect(apiRequest.mock.calls[0][0]).toBe('/admin/v1/keys?organization_id=org-1');
  });

  it('creates a key and returns the one-time secret', async () => {
    apiRequest.mockResolvedValue({
      api_key_id: 'k2', name: 'x', scopes: [], organization_id: null, secret: 'bk_secret',
    });
    const created = await createAdminKey({ name: 'x', scopes: [] });
    expect(created.secret).toBe('bk_secret');
    const [, options] = apiRequest.mock.calls[0];
    expect(options.auth).toBe('session');
    expect(JSON.parse(options.body)).toEqual({ name: 'x', scopes: [], organization_id: null });
  });

  it('revokes with an encoded id and session auth', async () => {
    apiRequest.mockResolvedValue(undefined);
    await revokeAdminKey('a/b', 'org-1');
    expect(apiRequest).toHaveBeenCalledWith(
      '/admin/v1/keys/a%2Fb?organization_id=org-1',
      { method: 'DELETE', auth: 'session' }
    );
  });

  it('maps backend error codes to friendly messages', () => {
    expect(describeAdminError(new ApiError(409, 'raw', 'key_limit_reached'))).toMatch(/20 active keys/);
    expect(describeAdminError(new ApiError(500, 'boom'))).toBe('boom');
  });
});
