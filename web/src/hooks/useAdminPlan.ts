import { useQuery } from '@tanstack/react-query';
import { getAdminPlan } from '../api/admin';

export function useAdminPlan(organizationId?: string | null) {
  return useQuery({
    queryKey: ['admin', 'plan', organizationId ?? 'personal'],
    queryFn: () => getAdminPlan(organizationId),
  });
}
