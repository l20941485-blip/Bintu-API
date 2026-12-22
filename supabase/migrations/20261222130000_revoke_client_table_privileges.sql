-- B12: remove write-type privileges from client roles on public tables.
-- RLS already denies writes (no write policies except an inert one on documents),
-- but TRUNCATE, REFERENCES and TRIGGER are not governed by RLS.
-- The web and mobile apps write to no tables; all writes use service_role.
revoke insert, update, delete, truncate, references, trigger
  on all tables in schema public from anon, authenticated;

alter default privileges for role postgres in schema public
  revoke insert, update, delete, truncate, references, trigger
  on tables from anon, authenticated;
