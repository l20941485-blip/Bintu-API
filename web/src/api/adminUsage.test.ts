import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', () => ({
  ApiError: class extends Error {},
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

import { getAdminUsage, totalsByFeature } from './admin';

beforeEach(() => apiRequest.mockReset());

describe('admin usage api', () => {
  it('requests the window with session auth and org', async () => {
    apiRequest.mockResolvedValue({ from: 'a', to: 'b', rows: [] });
    await getAdminUsage(7, 'org-1');
    expect(apiRequest).toHaveBeenCalledWith('/admin/v1/usage?days=7&organization_id=org-1', {
      auth: 'session',
    });
  });

  it('coerces bigint strings and fills missing labels', async () => {
    apiRequest.mockResolvedValue({
      from: 'a',
      to: 'b',
      rows: [{ day: '2026-12-08', source: null, feature: 'chat', quantity: '12', events: 3 }],
    });
    const usage = await getAdminUsage();
    expect(usage.rows[0]).toEqual({
      day: '2026-12-08',
      source: 'unknown',
      feature: 'chat',
      quantity: 12,
      events: 3,
    });
  });

  it('totals by feature, largest first', () => {
    const rows = [
      { day: 'd1', source: 'a', feature: 'x', quantity: 1, events: 1 },
      { day: 'd2', source: 'a', feature: 'y', quantity: 5, events: 2 },
      { day: 'd2', source: 'b', feature: 'x', quantity: 2, events: 1 },
    ];
    expect(totalsByFeature(rows)).toEqual([
      { feature: 'y', quantity: 5, events: 2 },
      { feature: 'x', quantity: 3, events: 2 },
    ]);
  });
});
