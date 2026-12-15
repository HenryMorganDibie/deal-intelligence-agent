-- Freshness of every stored market feed, for the daily freshness check. One row per feed: its newest snapshot date and,
-- for share quotes, how many of the listed shares were priced in the last 7 days. Read only, behind the shared
-- secret like the other service functions; it returns counts and dates, nothing else.

create or replace function public.market_feed_freshness(secret text)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare result jsonb;
begin
  perform private.check_secret(secret);
  with latest as (
    select distinct on (kind, scope) kind, scope, snapshot_date, payload
    from public.market_snapshots
    order by kind, scope, snapshot_date desc
  ),
  quotes as (
    select l.scope,
           count(*) as listed,
           count(*) filter (where (r->>'date') ~ '^\d{4}-\d{2}-\d{2}$' and (r->>'date')::date >= current_date - 7) as fresh
    from latest l, jsonb_array_elements(case when jsonb_typeof(l.payload->'rows') = 'array' then l.payload->'rows' else '[]'::jsonb end) r
    where l.kind = 'quotes'
    group by l.scope
  )
  select coalesce(jsonb_agg(jsonb_build_object(
           'kind', l.kind, 'scope', l.scope, 'latest', l.snapshot_date,
           'age_days', current_date - l.snapshot_date,
           'listed', q.listed, 'fresh', q.fresh) order by l.kind, l.scope), '[]'::jsonb)
    into result
  from latest l left join quotes q on l.kind = 'quotes' and q.scope = l.scope;
  return result;
end; $$;

revoke all on function public.market_feed_freshness(text) from public;
grant execute on function public.market_feed_freshness(text) to anon, authenticated, service_role;
