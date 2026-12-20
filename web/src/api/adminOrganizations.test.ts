import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('./client', () => ({
  ApiError: class extends Error {},
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

import { getAdminOrganizations } from './admin';

beforeEach(() => apiRequest.mockReset());

describe('admin organizations api', () => {
  it('calls the endpoint with session auth and maps options', async () => {
    apiRequest.mockResolvedValue({
      organizations: [
        { id: 'o1', name: 'Zeta Lab', role: 'owner' },
        { id: 'o2', name: null, role: null },
      ],
    });
    const orgs = await getAdminOrganizations();
    expect(apiRequest).toHaveBeenCalledWith('/admin/v1/organizations', { auth: 'session' });
    expect(orgs).toEqual([
      { id: 'o1', name: 'Zeta Lab', role: 'owner' },
      { id: 'o2', name: 'o2', role: '' },
    ]);
  });
});
