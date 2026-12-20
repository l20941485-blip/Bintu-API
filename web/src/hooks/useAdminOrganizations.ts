import { useQuery } from '@tanstack/react-query';
import { getAdminOrganizations } from '../api/admin';

export function useAdminOrganizations() {
  return useQuery({
    queryKey: ['admin', 'organizations'],
    queryFn: getAdminOrganizations,
    staleTime: 60_000,
  });
}
