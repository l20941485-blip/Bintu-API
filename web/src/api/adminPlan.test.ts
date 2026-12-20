import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', () => ({
  ApiError: class extends Error {},
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

import { getAdminPlan } from './admin';

beforeEach(() => apiRequest.mockReset());

describe('admin plan api', () => {
  it('requests the plan with session auth and org', async () => {
    apiRequest.mockResolvedValue({});
    await getAdminPlan('org-1');
    expect(apiRequest).toHaveBeenCalledWith('/admin/v1/plan?organization_id=org-1', {
      auth: 'session',
    });
  });

  it('maps fallback plans and unlimited features', async () => {
    apiRequest.mockResolvedValue({
      plan: 'free',
      status: 'active',
      source: 'fallback',
      period_start: '2026-12-01T00:00:00Z',
      period_end: '2027-01-01T00:00:00Z',
      features: [
        { feature: 'rag.answer', limit: 100, used: '40', remaining: 60 },
        { feature: 'rag.ingest', limit: null, used: 3, remaining: null },
      ],
    });
    const plan = await getAdminPlan();
    expect(plan.isFallback).toBe(true);
    expect(plan.features[0]).toEqual({ feature: 'rag.answer', limit: 100, used: 40, remaining: 60 });
    expect(plan.features[1]).toEqual({ feature: 'rag.ingest', limit: null, used: 3, remaining: null });
  });

  it('tolerates an empty response', async () => {
    apiRequest.mockResolvedValue({});
    const plan = await getAdminPlan();
    expect(plan).toMatchObject({ plan: 'free', features: [], isFallback: false });
  });
});
