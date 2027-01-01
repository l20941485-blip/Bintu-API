export const ADMIN_ROLES = ['owner', 'admin'] as const;

export const ORG_ADMIN_PATHS: readonly string[] = ['/admin/members', '/admin/requests'];

export function isAdminRole(role?: string | null): boolean {
  return !!role && (ADMIN_ROLES as readonly string[]).includes(role.trim().toLowerCase());
}

export function hasAdminRole(orgs?: ReadonlyArray<{ role?: string | null }> | null): boolean {
  return !!orgs?.some((o) => isAdminRole(o.role));
}
