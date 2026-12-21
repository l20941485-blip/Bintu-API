-- Restrict SECURITY DEFINER functions to the backend (service_role).
revoke execute on function public.handle_new_bintu_user()
  from public, anon, authenticated;
revoke execute on function public.check_bintu_entitlement(uuid, uuid, text)
  from public, anon, authenticated;
grant execute on function public.handle_new_bintu_user() to service_role;
grant execute on function public.check_bintu_entitlement(uuid, uuid, text) to service_role;

-- Pin search_path; bodies use qualified names or pg_catalog only.
alter function public.audit_events_reject_change() set search_path = '';
alter function public.privacy_hash(text) set search_path = '';
alter function public.enforce_organization_owner() set search_path = '';
