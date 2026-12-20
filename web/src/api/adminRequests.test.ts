import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', () => ({
  ApiError: class extends Error {},
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

import { getAdminRequests } from './admin';

beforeEach(() => apiRequest.mockReset());

describe('admin requests api', () => {
  it('builds the query string with session auth', async () => {
    apiRequest.mockResolvedValue({ requests: [], next_before: null });
    await getAdminRequests({ organizationId: 'org-1', statusClass: '5xx', before: 'x' });
    expect(apiRequest).toHaveBeenCalledWith(
      '/admin/v1/requests?limit=50&organization_id=org-1&status_class=5xx&before=x',
      { auth: 'session' }
    );
  });

  it('maps rows and the next cursor', async () => {
    apiRequest.mockResolvedValue({
      requests: [
        { id: 7, occurred_at: '2026-12-20T10:00:00Z', method: 'POST', endpoint: '/api/v1/x', status_code: 200, latency_ms: '120', cache_hit: false },
        { id: 'b', occurred_at: '2026-12-20T09:00:00Z' },
      ],
      next_before: '2026-12-20T09:00:00Z',
    });
    const page = await getAdminRequests();
    expect(page.nextBefore).toBe('2026-12-20T09:00:00Z');
    expect(page.rows[0]).toMatchObject({ id: '7', method: 'POST', statusCode: 200, latencyMs: 120 });
    expect(page.rows[1]).toMatchObject({ id: 'b', method: '', endpoint: '', statusCode: null });
  });
});
