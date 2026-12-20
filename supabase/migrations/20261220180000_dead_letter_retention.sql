create or replace function public.purge_old_logs()
returns table(request_log_deleted bigint, dead_letter_deleted bigint)
language plpgsql
security definer
set search_path to 'public'
as $function$
declare n bigint; total bigint := 0; d bigint; d2 bigint;
begin
  loop
    delete from public.request_log
    where id in (
      select id from public.request_log
      where occurred_at < now() - interval '30 days'
      limit 10000
    );
    get diagnostics n = row_count;
    total := total + n;
    exit when n < 10000;
  end loop;

  delete from public.usage_event_dead_letter
  where replayed_at is not null
    and replayed_at < now() - interval '30 days';
  get diagnostics d = row_count;

  delete from public.usage_event_dead_letter
  where replayed_at is null
    and created_at < now() - interval '90 days';
  get diagnostics d2 = row_count;

  return query select total, d + d2;
end $function$;
