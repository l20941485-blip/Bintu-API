import type { ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import { useAdminOrganizations } from '../../hooks/useAdminOrganizations';
import { hasAdminRole } from '../../lib/roles';

export function RequireOrgAdmin({ children }: { children: ReactNode }) {
  const orgs = useAdminOrganizations();

  if (orgs.isLoading) {
    return <p className="p-6 text-sm text-slate-500">Checking your permissions…</p>;
  }
  if (orgs.isError) {
    return (
      <p className="p-6 text-sm text-red-600">
        Could not verify your organization role. Please try again.
      </p>
    );
  }
  if (!hasAdminRole(orgs.data)) {
    return <Navigate to="/admin/keys" replace />;
  }
  return <>{children}</>;
}
