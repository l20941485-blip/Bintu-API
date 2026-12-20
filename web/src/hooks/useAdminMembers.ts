import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  changeMemberRole,
  listAdminMembers,
  removeAdminMember,
  type MemberRole,
} from '../api/admin';

const membersKey = (org: string | null) => ['admin', 'members', org ?? 'none'] as const;

export function useAdminMembers(organizationId: string | null) {
  return useQuery({
    queryKey: membersKey(organizationId),
    queryFn: () => listAdminMembers(organizationId as string),
    enabled: Boolean(organizationId),
  });
}

export function useChangeMemberRole(organizationId: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { userId: string; role: MemberRole }) =>
      changeMemberRole(organizationId as string, input.userId, input.role),
    onSettled: () => qc.invalidateQueries({ queryKey: membersKey(organizationId) }),
  });
}

export function useRemoveAdminMember(organizationId: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => removeAdminMember(organizationId as string, userId),
    onSettled: () => qc.invalidateQueries({ queryKey: membersKey(organizationId) }),
  });
}
