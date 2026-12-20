import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', () => ({
  ApiError: class extends Error {},
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

import { acceptPolicy, deleteMyAccount, deleteOrganization, listAuditEvents } from './adminPrivacy';

beforeEach(() => apiRequest.mockReset());

describe('admin privacy api', () => {
  it('requires the DELETE confirmation when deleting an account', async () => {
    apiRequest.mockResolvedValue({ deleted: true });
    await deleteMyAccount();
    const [url, opts] = apiRequest.mock.calls[0] as [string, { method: string; auth: string; body: string }];
    expect(url).toBe('/admin/v1/privacy/delete-account');
    expect(opts).toMatchObject({ method: 'POST', auth: 'session' });
    expect(JSON.parse(opts.body)).toEqual({ confirm: 'DELETE' });
  });

  it('sends the typed organization name as an encoded query parameter', async () => {
    apiRequest.mockResolvedValue({ deleted: true });
    await deleteOrganization('org-1', 'Team & Co');
    const [url, opts] = apiRequest.mock.calls[0] as [string, { method: string; auth: string }];
    expect(url).toBe('/admin/v1/organizations/org-1?confirm_name=Team+%26+Co');
    expect(opts).toMatchObject({ method: 'DELETE', auth: 'session' });
  });

  it('maps audit events', async () => {
    apiRequest.mockResolvedValue({
      events: [
        {
          occurred_at: '2026-12-20T10:00:00Z',
          actor_user_id: 'u1',
          actor_type: 'user',
          action: 'collection.read',
          outcome: 'allowed',
          reason: 'member',
        },
      ],
    });
    const events = await listAuditEvents('org-1', 50);
    expect(apiRequest.mock.calls[0][0]).toBe('/admin/v1/organizations/org-1/audit-log?limit=50');
    expect(events).toEqual([
      {
        occurredAt: '2026-12-20T10:00:00Z',
        actor: 'u1',
        actorType: 'user',
        action: 'collection.read',
        outcome: 'allowed',
        reason: 'member',
        resourceType: null,
        resourceId: null,
        policyVersion: null,
      },
    ]);
  });

  it('records a policy acceptance', async () => {
    apiRequest.mockResolvedValue({ document: 'terms', version: 'v1' });
    await acceptPolicy('terms', 'v1');
    const opts = apiRequest.mock.calls[0][1] as { body: string };
    expect(JSON.parse(opts.body)).toEqual({ document: 'terms', version: 'v1' });
  });
});
