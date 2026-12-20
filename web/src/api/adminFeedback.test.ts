import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', () => ({
  ApiError: class extends Error {},
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

import { getAdminFeedback, submitAdminFeedback } from './admin';

beforeEach(() => apiRequest.mockReset());

describe('admin feedback api', () => {
  it('posts trimmed feedback with session auth and omits empty optionals', async () => {
    apiRequest.mockResolvedValue({ id: 'f1', status: 'new' });
    await submitAdminFeedback({ category: 'bug', message: '  broken tab  ', page: '', organizationId: null });
    const [url, opts] = apiRequest.mock.calls[0] as [string, { method: string; auth: string; body: string }];
    expect(url).toBe('/admin/v1/feedback');
    expect(opts).toMatchObject({ method: 'POST', auth: 'session' });
    expect(JSON.parse(opts.body)).toEqual({ category: 'bug', message: 'broken tab' });
  });

  it('includes page and organization_id when given', async () => {
    apiRequest.mockResolvedValue({ id: 'f2', status: 'new' });
    await submitAdminFeedback({ category: 'idea', message: 'add export', page: '/admin/keys', organizationId: 'org-1' });
    const opts = apiRequest.mock.calls[0][1] as { body: string };
    expect(JSON.parse(opts.body)).toEqual({
      category: 'idea',
      message: 'add export',
      page: '/admin/keys',
      organization_id: 'org-1',
    });
  });

  it('maps the feedback list', async () => {
    apiRequest.mockResolvedValue({
      feedback: [
        { id: 3, category: 'bug', message: 'hi there', page: null, status: 'new', created_at: '2026-12-20T10:00:00Z' },
        { id: 'x', category: 'idea', message: 'more', created_at: '2026-12-19T10:00:00Z' },
      ],
    });
    const items = await getAdminFeedback();
    expect(items[0]).toMatchObject({ id: '3', page: null, status: 'new' });
    expect(items[1]).toMatchObject({ id: 'x', page: null, status: 'new' });
  });
});
