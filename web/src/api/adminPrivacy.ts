import { z } from 'zod';
import { apiRequest } from './client';

const BASE = '/admin/v1';

const auditEventSchema = z.object({
  occurred_at: z.string(),
  actor_user_id: z.string(),
  actor_type: z.string(),
  action: z.string(),
  outcome: z.string(),
  reason: z.string().nullish(),
  resource_type: z.string().nullish(),
  resource_id: z.string().nullish(),
  policy_version: z.string().nullish(),
});
const auditListSchema = z.object({ events: z.array(auditEventSchema) });
const acceptanceListSchema = z.object({
  acceptances: z.array(
    z.object({ document: z.string(), version: z.string(), accepted_at: z.string() })
  ),
});

export type PolicyDocument = 'terms' | 'privacy';

export interface AuditEvent {
  occurredAt: string;
  actor: string;
  actorType: string;
  action: string;
  outcome: string;
  reason: string;
  resourceType: string | null;
  resourceId: string | null;
  policyVersion: string | null;
}

export interface PolicyAcceptance {
  document: string;
  version: string;
  acceptedAt: string;
}

function parse<T>(schema: z.ZodType<T>, payload: unknown, label: string): T {
  const result = schema.safeParse(payload);
  if (!result.success) {
    const issue = result.error.issues[0];
    throw new Error(`Invalid ${label} response at ${issue?.path.join('.') || 'root'}: ${issue?.message}`);
  }
  return result.data;
}

export async function exportMyData(): Promise<unknown> {
  return apiRequest<unknown>(`${BASE}/privacy/export`, { auth: 'session' });
}

export async function exportOrganizationData(organizationId: string): Promise<unknown> {
  return apiRequest<unknown>(`${BASE}/organizations/${encodeURIComponent(organizationId)}/export`, {
    auth: 'session',
  });
}

export async function deleteMyAccount(): Promise<void> {
  await apiRequest<unknown>(`${BASE}/privacy/delete-account`, {
    method: 'POST',
    auth: 'session',
    body: JSON.stringify({ confirm: 'DELETE' }),
  });
}

export async function deleteOrganization(organizationId: string, confirmName: string): Promise<void> {
  const query = new URLSearchParams({ confirm_name: confirmName });
  await apiRequest<unknown>(`${BASE}/organizations/${encodeURIComponent(organizationId)}?${query}`, {
    method: 'DELETE',
    auth: 'session',
  });
}

export async function listAuditEvents(organizationId: string, limit = 100): Promise<AuditEvent[]> {
  const query = new URLSearchParams({ limit: String(limit) });
  const raw = await apiRequest<unknown>(
    `${BASE}/organizations/${encodeURIComponent(organizationId)}/audit-log?${query}`,
    { auth: 'session' }
  );
  return parse(auditListSchema, raw, 'audit log').events.map((e) => ({
    occurredAt: e.occurred_at,
    actor: e.actor_user_id,
    actorType: e.actor_type,
    action: e.action,
    outcome: e.outcome,
    reason: e.reason ?? '',
    resourceType: e.resource_type ?? null,
    resourceId: e.resource_id ?? null,
    policyVersion: e.policy_version ?? null,
  }));
}

export async function listPolicyAcceptances(): Promise<PolicyAcceptance[]> {
  const raw = await apiRequest<unknown>(`${BASE}/privacy/acceptances`, { auth: 'session' });
  return parse(acceptanceListSchema, raw, 'acceptances').acceptances.map((a) => ({
    document: a.document,
    version: a.version,
    acceptedAt: a.accepted_at,
  }));
}

export async function acceptPolicy(doc: PolicyDocument, version: string): Promise<void> {
  await apiRequest<unknown>(`${BASE}/privacy/acceptances`, {
    method: 'POST',
    auth: 'session',
    body: JSON.stringify({ document: doc, version }),
  });
}

export function downloadJson(data: unknown, filename: string): void {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
