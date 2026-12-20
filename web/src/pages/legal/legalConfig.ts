export const LEGAL = {
  operator: "Bubacarr Minteh",
  contactEmail: "mintehb8@outlook.com",
  country: "The Gambia",
  version: '2026-12-20.2',
  updated: '2026-12-20',
} as const;

// Keep in sync with public.purge_expired_data() in the database.
export const RETENTION = [
  { data: 'API request log (endpoint, status, latency, target host)', period: '30 days' },
  { data: 'Failed usage records awaiting retry', period: '30 days after retry, 90 days if never retried' },
  { data: 'Usage events (feature and quantity counters)', period: '13 months' },
  { data: 'Cached page extractions (not reused after 24 hours)', period: 'Up to 30 days' },
  { data: 'Organization invitations (after accepted, revoked or expired)', period: '30 days' },
  { data: 'Audit events', period: '12 months' },
] as const;
