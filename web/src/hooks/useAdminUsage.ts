import { useQuery } from '@tanstack/react-query';
import { getAdminUsage } from '../api/admin';

export function useAdminUsage(days: number, organizationId?: string | null) {
  return useQuery({
    queryKey: ['admin', 'usage', organizationId ?? 'personal', days],
    queryFn: () => getAdminUsage(days, organizationId),
  });
}
