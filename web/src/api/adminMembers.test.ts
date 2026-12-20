import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', () => ({
  ApiError: class extends Error {
    status: number;
    code?: string;
    constructor(status: number, message: string, code?: string) {
      super(message);
      this.status = status;
      this.code = code;
    }
  },
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

import { ApiError } from './client';
import { changeMemberRole, describeAdminError, listAdminMembers, removeAdminMember } from './admin';

beforeEach(() => apiRequest.mockReset());

describe('admin members api', () => {
  it('lists members with session auth', async () => {
    apiRequest.mockResolvedValue({
      members: [{ user_id: 'u1', role: 'owner', created_at: '2026-12-01T00:00:00Z' }, { user_id: 'u2', role: 'viewer' }],
    });
    const members = await listAdminMembers('org-1');
    expect(members).toEqual([
      { userId: 'u1', role: 'owner', createdAt: '2026-12-01T00:00:00Z' },
      { userId: 'u2', role: 'viewer', createdAt: null },
    ]);
    expect(apiRequest).toHaveBeenCalledWith('/admin/v1/organizations/org-1/members', { auth: 'session' });
  });

  it('patches a role with a JSON body', async () => {
    apiRequest.mockResolvedValue({ user_id: 'u2', role: 'admin' });
    await changeMemberRole('org-1', 'u2', 'admin');
    const [url, options] = apiRequest.mock.calls[0];
    expect(url).toBe('/admin/v1/organizations/org-1/members/u2');
    expect(options).toMatchObject({ method: 'PATCH', auth: 'session' });
    expect(JSON.parse(options.body)).toEqual({ role: 'admin' });
  });

  it('removes a member with an encoded id', async () => {
    apiRequest.mockResolvedValue(undefined);
    await removeAdminMember('org-1', 'a/b');
    expect(apiRequest).toHaveBeenCalledWith('/admin/v1/organizations/org-1/members/a%2Fb', {
      method: 'DELETE',
      auth: 'session',
    });
  });

  it('maps member error codes', () => {
    expect(describeAdminError(new ApiError(409, 'raw', 'last_owner'))).toMatch(/at least one owner/);
    expect(describeAdminError(new ApiError(404, 'raw', 'member_not_found'))).toMatch(/no longer belongs/);
  });
});
