import { describe, expect, it } from 'vitest';
import { hasAdminRole, isAdminRole } from './roles';

describe('roles', () => {
  it('treats owner and admin as admin roles', () => {
    expect(isAdminRole('owner')).toBe(true);
    expect(isAdminRole(' Admin ')).toBe(true);
  });
  it('rejects member, viewer and empty roles', () => {
    expect(isAdminRole('member')).toBe(false);
    expect(isAdminRole('viewer')).toBe(false);
    expect(isAdminRole('')).toBe(false);
    expect(isAdminRole(null)).toBe(false);
  });
  it('detects an admin in any organization', () => {
    expect(hasAdminRole([{ role: 'viewer' }, { role: 'owner' }])).toBe(true);
    expect(hasAdminRole([{ role: 'member' }])).toBe(false);
    expect(hasAdminRole(undefined)).toBe(false);
  });
});
