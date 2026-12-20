import { z } from 'zod';
import { ApiError, apiRequest } from './client';

const BASE = '/admin/v1';

const keyRowSchema = z.object({
  id: z.string().nullish(),
  api_key_id: z.string().nullish(),
  name: z.string(),
  scopes: z.array(z.string()).nullish(),
  organization_id: z.string().nullish(),
  created_at: z.string().nullish(),
  last_used_at: z.string().nullish(),
  revoked_at: z.string().nullish(),
});
const keyListSchema = z.object({ keys: z.array(keyRowSchema) });
const createdKeySchema = z.object({
  api_key_id: z.string(),
  name: z.string(),
  scopes: z.array(z.string()),
  organization_id: z.string().nullable(),
  secret: z.string(),
});

export interface AdminKey {
  id: string;
  name: string;
  scopes: string[];
  organizationId: string | null;
  createdAt: string | null;
  lastUsedAt: string | null;
  revokedAt: string | null;
}
export type CreatedAdminKey = z.infer<typeof createdKeySchema>;

function parse<T>(schema: z.ZodType<T>, payload: unknown, label: string): T {
  const result = schema.safeParse(payload);
  if (!result.success) {
    const issue = result.error.issues[0];
    throw new Error(`Invalid ${label} response at ${issue?.path.join('.') || 'root'}: ${issue?.message}`);
  }
  return result.data;
}

function withOrg(path: string, organizationId?: string | null): string {
  return organizationId ? `${path}?${new URLSearchParams({ organization_id: organizationId })}` : path;
}

export async function listAdminKeys(organizationId?: string | null): Promise<AdminKey[]> {
  const raw = await apiRequest<unknown>(withOrg(`${BASE}/keys`, organizationId), { auth: 'session' });
  return parse(keyListSchema, raw, 'key list').keys.map((row) => {
    const id = row.api_key_id ?? row.id;
    if (!id) throw new Error('Invalid key list response: key has no id');
    return {
      id,
      name: row.name,
      scopes: row.scopes ?? [],
      organizationId: row.organization_id ?? null,
      createdAt: row.created_at ?? null,
      lastUsedAt: row.last_used_at ?? null,
      revokedAt: row.revoked_at ?? null,
    };
  });
}

export async function createAdminKey(input: {
  name: string;
  scopes: string[];
  organizationId?: string | null;
}): Promise<CreatedAdminKey> {
  const raw = await apiRequest<unknown>(`${BASE}/keys`, {
    method: 'POST',
    auth: 'session',
    body: JSON.stringify({
      name: input.name,
      scopes: input.scopes,
      organization_id: input.organizationId || null,
    }),
  });
  return parse(createdKeySchema, raw, 'create key');
}

export async function revokeAdminKey(id: string, organizationId?: string | null): Promise<void> {
  await apiRequest<void>(withOrg(`${BASE}/keys/${encodeURIComponent(id)}`, organizationId), {
    method: 'DELETE',
    auth: 'session',
  });
}

const ADMIN_ERRORS: Record<string, string> = {
  key_limit_reached: 'You have reached the limit of 20 active keys. Revoke one first.',
  insufficient_role: 'Your role does not allow this action.',
  organization_not_found: 'Organization not found.',
  session_required: 'Sign in again to use the admin panel.',
  key_not_found: 'That key was already revoked or does not exist.',
  member_not_found: 'That member no longer belongs to this organization.',
  last_owner: 'An organization must keep at least one owner.',
  organization_limit: 'You have reached the organization limit.',
  invite_exists: 'A pending invite already exists for this email.',
  invite_email_mismatch: 'This invite was sent to a different email address.',
  invite_invalid: 'This invite is invalid or has expired.',
  invite_not_found: 'That invite was already revoked or does not exist.',
};

export function describeAdminError(error: unknown): string {
  if (error instanceof ApiError) {
    return (error.code && ADMIN_ERRORS[error.code]) || error.message;
  }
  return error instanceof Error ? error.message : 'Something went wrong.';
}

const usageRowSchema = z.object({
  day: z.string(),
  source: z.string().nullish(),
  feature: z.string().nullish(),
  quantity: z.coerce.number(),
  events: z.coerce.number(),
});
const usageSchema = z.object({
  from: z.string(),
  to: z.string(),
  rows: z.array(usageRowSchema),
});

export interface UsageRow {
  day: string;
  source: string;
  feature: string;
  quantity: number;
  events: number;
}
export interface AdminUsage {
  from: string;
  to: string;
  rows: UsageRow[];
}
export interface FeatureTotal {
  feature: string;
  quantity: number;
  events: number;
}

export async function getAdminUsage(days = 30, organizationId?: string | null): Promise<AdminUsage> {
  const params = new URLSearchParams({ days: String(days) });
  if (organizationId) params.set('organization_id', organizationId);
  const raw = await apiRequest<unknown>(`${BASE}/usage?${params}`, { auth: 'session' });
  const data = parse(usageSchema, raw, 'usage');
  return {
    from: data.from,
    to: data.to,
    rows: data.rows.map((r) => ({
      day: r.day,
      source: r.source ?? 'unknown',
      feature: r.feature ?? 'unknown',
      quantity: r.quantity,
      events: r.events,
    })),
  };
}

export function totalsByFeature(rows: UsageRow[]): FeatureTotal[] {
  const map = new Map<string, FeatureTotal>();
  for (const r of rows) {
    const t = map.get(r.feature) ?? { feature: r.feature, quantity: 0, events: 0 };
    t.quantity += r.quantity;
    t.events += r.events;
    map.set(r.feature, t);
  }
  return [...map.values()].sort((a, b) => b.quantity - a.quantity);
}

const planFeatureSchema = z.object({
  feature: z.string(),
  limit: z.coerce.number().nullish(),
  used: z.coerce.number().nullish(),
  remaining: z.coerce.number().nullish(),
});
const planSchema = z.object({
  plan: z.string().nullish(),
  status: z.string().nullish(),
  source: z.string().nullish(),
  period_start: z.string().nullish(),
  period_end: z.string().nullish(),
  features: z.array(planFeatureSchema).nullish(),
});

export interface PlanFeature {
  feature: string;
  limit: number | null;
  used: number;
  remaining: number | null;
}
export interface AdminPlan {
  plan: string;
  status: string;
  isFallback: boolean;
  periodStart: string | null;
  periodEnd: string | null;
  features: PlanFeature[];
}

export async function getAdminPlan(organizationId?: string | null): Promise<AdminPlan> {
  const raw = await apiRequest<unknown>(withOrg(`${BASE}/plan`, organizationId), { auth: 'session' });
  const data = parse(planSchema, raw, 'plan');
  return {
    plan: data.plan ?? 'free',
    status: data.status ?? 'active',
    isFallback: data.source === 'fallback',
    periodStart: data.period_start ?? null,
    periodEnd: data.period_end ?? null,
    features: (data.features ?? []).map((f) => ({
      feature: f.feature,
      limit: f.limit ?? null,
      used: f.used ?? 0,
      remaining: f.remaining ?? null,
    })),
  };
}

export const MEMBER_ROLES = ['owner', 'admin', 'member', 'viewer'] as const;
export type MemberRole = (typeof MEMBER_ROLES)[number];

const memberSchema = z.object({
  user_id: z.string(),
  role: z.string(),
  created_at: z.string().nullish(),
});
const memberListSchema = z.object({ members: z.array(memberSchema) });

export interface AdminMember {
  userId: string;
  role: string;
  createdAt: string | null;
}

const membersPath = (organizationId: string) =>
  `${BASE}/organizations/${encodeURIComponent(organizationId)}/members`;

export async function listAdminMembers(organizationId: string): Promise<AdminMember[]> {
  const raw = await apiRequest<unknown>(membersPath(organizationId), { auth: 'session' });
  return parse(memberListSchema, raw, 'member list').members.map((m) => ({
    userId: m.user_id,
    role: m.role,
    createdAt: m.created_at ?? null,
  }));
}

export async function changeMemberRole(
  organizationId: string,
  userId: string,
  role: MemberRole
): Promise<void> {
  await apiRequest<unknown>(`${membersPath(organizationId)}/${encodeURIComponent(userId)}`, {
    method: 'PATCH',
    auth: 'session',
    body: JSON.stringify({ role }),
  });
}

export async function removeAdminMember(organizationId: string, userId: string): Promise<void> {
  await apiRequest<void>(`${membersPath(organizationId)}/${encodeURIComponent(userId)}`, {
    method: 'DELETE',
    auth: 'session',
  });
}

const requestRowSchema = z.object({
  id: z.union([z.string(), z.number()]).transform(String),
  occurred_at: z.string(),
  request_id: z.string().nullish(),
  api_key_id: z.string().nullish(),
  source: z.string().nullish(),
  method: z.string().nullish(),
  endpoint: z.string().nullish(),
  status_code: z.coerce.number().nullish(),
  latency_ms: z.coerce.number().nullish(),
  feature: z.string().nullish(),
  quantity: z.coerce.number().nullish(),
  cache_hit: z.boolean().nullish(),
  target_host: z.string().nullish(),
});
const requestListSchema = z.object({
  requests: z.array(requestRowSchema),
  next_before: z.string().nullish(),
});

export type StatusClass = '2xx' | '4xx' | '5xx';

export interface RequestRow {
  id: string;
  occurredAt: string;
  method: string;
  endpoint: string;
  statusCode: number | null;
  latencyMs: number | null;
  feature: string | null;
  cacheHit: boolean | null;
  source: string | null;
  apiKeyId: string | null;
}
export interface RequestPage {
  rows: RequestRow[];
  nextBefore: string | null;
}
export interface RequestFilters {
  organizationId?: string | null;
  statusClass?: StatusClass | null;
  endpoint?: string | null;
  before?: string | null;
  limit?: number;
}

export async function getAdminRequests(filters: RequestFilters = {}): Promise<RequestPage> {
  const params = new URLSearchParams({ limit: String(filters.limit ?? 50) });
  if (filters.organizationId) params.set('organization_id', filters.organizationId);
  if (filters.statusClass) params.set('status_class', filters.statusClass);
  if (filters.endpoint) params.set('endpoint', filters.endpoint);
  if (filters.before) params.set('before', filters.before);
  const raw = await apiRequest<unknown>(`${BASE}/requests?${params}`, { auth: 'session' });
  const data = parse(requestListSchema, raw, 'request list');
  return {
    rows: data.requests.map((r) => ({
      id: r.id,
      occurredAt: r.occurred_at,
      method: r.method ?? '',
      endpoint: r.endpoint ?? '',
      statusCode: r.status_code ?? null,
      latencyMs: r.latency_ms ?? null,
      feature: r.feature ?? null,
      cacheHit: r.cache_hit ?? null,
      source: r.source ?? null,
      apiKeyId: r.api_key_id ?? null,
    })),
    nextBefore: data.next_before ?? null,
  };
}

export type FeedbackCategory = 'bug' | 'idea' | 'question' | 'other';

const feedbackItemSchema = z.object({
  id: z.union([z.string(), z.number()]).transform(String),
  category: z.string(),
  message: z.string(),
  page: z.string().nullish(),
  status: z.string().nullish(),
  created_at: z.string(),
});
const feedbackListSchema = z.object({ feedback: z.array(feedbackItemSchema) });

export interface FeedbackItem {
  id: string;
  category: string;
  message: string;
  page: string | null;
  status: string;
  createdAt: string;
}
export interface FeedbackInput {
  category: FeedbackCategory;
  message: string;
  page?: string | null;
  organizationId?: string | null;
}

export async function getAdminFeedback(): Promise<FeedbackItem[]> {
  const raw = await apiRequest<unknown>(`${BASE}/feedback`, { auth: 'session' });
  const data = parse(feedbackListSchema, raw, 'feedback list');
  return data.feedback.map((f) => ({
    id: f.id,
    category: f.category,
    message: f.message,
    page: f.page ?? null,
    status: f.status ?? 'new',
    createdAt: f.created_at,
  }));
}

export async function submitAdminFeedback(input: FeedbackInput): Promise<void> {
  const body: Record<string, string> = {
    category: input.category,
    message: input.message.trim(),
  };
  if (input.page) body.page = input.page;
  if (input.organizationId) body.organization_id = input.organizationId;
  await apiRequest<unknown>(`${BASE}/feedback`, {
    method: 'POST',
    body: JSON.stringify(body),
    auth: 'session',
  });
}

const organizationListSchema = z.object({
  organizations: z.array(
    z.object({ id: z.string(), name: z.string().nullish(), role: z.string().nullish() })
  ),
});

export interface OrganizationOption {
  id: string;
  name: string;
  role: string;
}

export async function getAdminOrganizations(): Promise<OrganizationOption[]> {
  const raw = await apiRequest<unknown>(`${BASE}/organizations`, { auth: 'session' });
  const data = parse(organizationListSchema, raw, 'organization list');
  return data.organizations.map((o) => ({ id: o.id, name: o.name || o.id, role: o.role ?? '' }));
}

const createdOrgSchema = z.object({ id: z.string(), name: z.string(), role: z.string() });

export async function createAdminOrganization(name: string): Promise<OrganizationOption> {
  const raw = await apiRequest<unknown>(`${BASE}/organizations`, {
    method: 'POST',
    auth: 'session',
    body: JSON.stringify({ name: name.trim() }),
  });
  return parse(createdOrgSchema, raw, 'create organization');
}

export const INVITE_ROLES = ['admin', 'member', 'viewer'] as const;
export type InviteRole = (typeof INVITE_ROLES)[number];

const inviteRowSchema = z.object({
  id: z.string(),
  email: z.string(),
  role: z.string(),
  expires_at: z.string().nullish(),
  created_at: z.string().nullish(),
});
const inviteListSchema = z.object({ invites: z.array(inviteRowSchema) });
const createdInviteSchema = z.object({
  id: z.string().nullish(),
  email: z.string(),
  role: z.string(),
  expires_at: z.string().nullish(),
  token: z.string(),
});
const acceptedSchema = z.object({ organization_id: z.string() });

export interface AdminInvite {
  id: string;
  email: string;
  role: string;
  expiresAt: string | null;
  createdAt: string | null;
}
export interface CreatedInvite {
  email: string;
  role: string;
  expiresAt: string | null;
  token: string;
}

const invitesPath = (organizationId: string) =>
  `${BASE}/organizations/${encodeURIComponent(organizationId)}/invites`;

export async function listAdminInvites(organizationId: string): Promise<AdminInvite[]> {
  const raw = await apiRequest<unknown>(invitesPath(organizationId), { auth: 'session' });
  return parse(inviteListSchema, raw, 'invite list').invites.map((i) => ({
    id: i.id,
    email: i.email,
    role: i.role,
    expiresAt: i.expires_at ?? null,
    createdAt: i.created_at ?? null,
  }));
}

export async function createAdminInvite(
  organizationId: string,
  input: { email: string; role: InviteRole }
): Promise<CreatedInvite> {
  const raw = await apiRequest<unknown>(invitesPath(organizationId), {
    method: 'POST',
    auth: 'session',
    body: JSON.stringify({ email: input.email.trim(), role: input.role }),
  });
  const data = parse(createdInviteSchema, raw, 'create invite');
  return { email: data.email, role: data.role, expiresAt: data.expires_at ?? null, token: data.token };
}

export async function revokeAdminInvite(organizationId: string, inviteId: string): Promise<void> {
  await apiRequest<void>(`${invitesPath(organizationId)}/${encodeURIComponent(inviteId)}`, {
    method: 'DELETE',
    auth: 'session',
  });
}

export async function acceptAdminInvite(token: string): Promise<string> {
  const raw = await apiRequest<unknown>(`${BASE}/invites/accept`, {
    method: 'POST',
    auth: 'session',
    body: JSON.stringify({ token }),
  });
  return parse(acceptedSchema, raw, 'accept invite').organization_id;
}

export async function changeAdminPlan(input: {
  plan: string;
  organizationId?: string | null;
}): Promise<void> {
  await apiRequest<unknown>(`${BASE}/plan`, {
    method: 'PUT',
    auth: 'session',
    body: JSON.stringify({
      plan: input.plan,
      organization_id: input.organizationId || null,
    }),
  });
}
