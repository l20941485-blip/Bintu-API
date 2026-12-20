import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { createAdminKey, listAdminKeys, revokeAdminKey } from '../api/admin';

const keysKey = (org?: string | null) => ['admin', 'keys', org ?? 'personal'] as const;

export function useAdminKeys(organizationId?: string | null) {
  return useQuery({ queryKey: keysKey(organizationId), queryFn: () => listAdminKeys(organizationId) });
}

export function useCreateAdminKey(organizationId?: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { name: string; scopes: string[] }) =>
      createAdminKey({ ...input, organizationId }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keysKey(organizationId) }),
  });
}

export function useRevokeAdminKey(organizationId?: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => revokeAdminKey(id, organizationId),
    onSuccess: () => qc.invalidateQueries({ queryKey: keysKey(organizationId) }),
  });
}
