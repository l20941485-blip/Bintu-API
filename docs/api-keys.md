# Bintu API keys

Per-user API keys let MCP clients (Mistral, other connectors) and scripts reach the knowledge base as one Supabase user. They are not the same as the `BINTU_MCP_API_KEY` / `API_KEY` environment secrets, which are shared service secrets and are not tied to a person.

## Scopes

| Scope | Allows |
| --- | --- |
| none (default) | Read-only: list and ask the knowledge base |
| `knowledge:read` | Read |
| `knowledge:write` | Ingest, update, delete |

Keys with no scopes are read-only. Grant `knowledge:write` only to keys you control directly. Use read-only keys for third-party connectors.

## Issue a key

Requires `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in the local environment. The service role key is highly privileged, so never commit it or paste it into chats.

```bash
# Read-only (default), for connectors
python -m bintu.api.cli issue-api-key \
  --user-id <SUPABASE_USER_UUID> \
  --name <connector-name>

# With write access, for admin use only
python -m bintu.api.cli issue-api-key \
  --user-id <SUPABASE_USER_UUID> \
  --name <name> \
  --scope knowledge:read --scope knowledge:write

# Optionally bind to one organization: --organization-id <ORG_ID>
```

The command prints `api_key_id`, the scopes and the secret. The secret is shown once, and only a hash is stored. Copy it directly into the connector's secret store.

## Use a key

Send it in the `X-API-Key` header:

```bash
curl -s -X POST [https://bintu-api.onrender.com/mcp](https://bintu-api.onrender.com/mcp) \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "X-API-Key: $K" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"knowledge","arguments":{"domain":"knowledge","action":"manage_knowledge","operation":"list","limit":3}}}'
```

## Revoke a key

```bash
python -m bintu.api.cli revoke-api-key \
  --user-id <SUPABASE_USER_UUID> \
  --api-key-id <API_KEY_ID>
```

Revoke immediately if a secret is exposed, then issue a replacement.

## Verify scope enforcement

1. Issue a read-only key.
2. Call `manage_knowledge` with `operation: list`. It should return documents.
3. Call it with `operation: delete`. It should return `access_denied`.
4. Check the audit log:

```sql
select occurred_at, actor_type, action, outcome, reason, detail
from audit_events
order by occurred_at desc
limit 5;
```

Expected for the denied delete: `action = delete`, `outcome = denied`, `reason = api_key_write_scope_required`, and `detail.api_key_id` set to the key used. The client sees only `access_denied`. The specific reason is recorded in the audit log, not returned.

## Audit trail

Every key-authenticated call is written to `audit_events` with `actor_type = api_key`. `detail` records the key ID, its scopes and, for allowed calls, the role. Use it to answer which key did what.

## Operational rules

- One key per connector or client, named after it, so it can be revoked on its own.
- Default to read-only. Add `knowledge:write` only when the client needs to write.
- Never paste secrets into issue trackers, chats or logs.
- Rotate by issuing a new key, switching the client over, then revoking the old key.
