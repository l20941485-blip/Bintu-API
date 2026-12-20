import { useQuery } from '@tanstack/react-query';
import { getAdminRequests, type RequestFilters } from '../api/admin';

export function useAdminRequests(filters: RequestFilters) {
  return useQuery({
    queryKey: [
      'admin',
      'requests',
      filters.organizationId ?? 'personal',
      filters.statusClass ?? 'all',
      filters.endpoint ?? '',
      filters.before ?? 'latest',
    ],
    queryFn: () => getAdminRequests(filters),
  });
}
