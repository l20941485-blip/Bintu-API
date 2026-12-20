import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  acceptPolicy,
  deleteMyAccount,
  deleteOrganization,
  downloadJson,
  exportMyData,
  exportOrganizationData,
  listAuditEvents,
  listPolicyAcceptances,
} from '../api/adminPrivacy';
import { LEGAL } from '../pages/legal/legalConfig';

const today = () => new Date().toISOString().slice(0, 10);

export function useAuditEvents(organizationId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['admin', 'audit', organizationId ?? 'none'],
    queryFn: () => listAuditEvents(organizationId as string),
    enabled: enabled && Boolean(organizationId),
  });
}

export function useExportMyData() {
  return useMutation({
    mutationFn: async () => {
      downloadJson(await exportMyData(), `bintu-account-export-${today()}.json`);
    },
  });
}

export function useExportOrganization() {
  return useMutation({
    mutationFn: async (organizationId: string) => {
      downloadJson(
        await exportOrganizationData(organizationId),
        `bintu-organization-export-${today()}.json`
      );
    },
  });
}

export function useDeleteAccount() {
  return useMutation({ mutationFn: () => deleteMyAccount() });
}

export function useDeleteOrganization() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { organizationId: string; confirmName: string }) =>
      deleteOrganization(input.organizationId, input.confirmName),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin'] }),
  });
}

export function usePolicyAcceptances() {
  return useQuery({ queryKey: ['admin', 'acceptances'], queryFn: () => listPolicyAcceptances() });
}

export function useAcceptPolicies() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await acceptPolicy('terms', LEGAL.version);
      await acceptPolicy('privacy', LEGAL.version);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin', 'acceptances'] }),
  });
}
