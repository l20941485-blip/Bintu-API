import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  createAdminInvite,
  createAdminOrganization,
  listAdminInvites,
  revokeAdminInvite,
  type InviteRole,
} from '../api/admin';

const invitesKey = (org: string | null) => ['admin', 'invites', org ?? 'none'] as const;

export function useAdminInvites(organizationId: string | null) {
  return useQuery({
    queryKey: invitesKey(organizationId),
    queryFn: () => listAdminInvites(organizationId as string),
    enabled: Boolean(organizationId),
  });
}

export function useCreateInvite(organizationId: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { email: string; role: InviteRole }) =>
      createAdminInvite(organizationId as string, input),
    onSettled: () => qc.invalidateQueries({ queryKey: invitesKey(organizationId) }),
  });
}

export function useRevokeInvite(organizationId: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (inviteId: string) => revokeAdminInvite(organizationId as string, inviteId),
    onSettled: () => qc.invalidateQueries({ queryKey: invitesKey(organizationId) }),
  });
}

export function useCreateOrganization() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (name: string) => createAdminOrganization(name),
    onSettled: () => qc.invalidateQueries({ queryKey: ['admin', 'organizations'] }),
  });
}
