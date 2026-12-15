-- The newest day counts only once it is a full capture (half the listings of the busiest day or more): the exchanges'
-- lists show just the names traded so far while a session is in progress, so a half-captured today is not a failure.
-- The freshness check now also reads the stored daily closes behind the NGX and NSE week in review: for each exchange
-- the newest day with a close, how many listings it carries against the most on any day of the last 21, and the newest
-- day of the exchange's own index close. Counts and dates only.

create or replace function public.market_feed_freshness(secret text)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare result jsonb; closes jsonb;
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

  with per_day as (
    select market, day, count(*) as n
    from public.african_prices
    where market in ('ngx', 'nse') and symbol not like '^%' and day >= current_date - 21
    group by market, day
  ),
  busiest as (select market, max(n) as most from per_day group by market),
  newest as (select distinct on (p.market) p.market, p.day, p.n from per_day p join busiest b using (market)
             where p.n >= 0.5 * b.most order by p.market, p.day desc),
  idx as (
    select market, max(day) as day from public.african_prices
    where (market = 'ngx' and symbol = '^ASI') or (market = 'nse' and symbol = '^NASI') group by market
  )
  select coalesce(jsonb_agg(row order by row->>'kind', row->>'scope'), '[]'::jsonb) into closes from (
    select jsonb_build_object('kind', 'closes', 'scope', n.market, 'latest', n.day, 'age_days', current_date - n.day,
                              'listed', b.most, 'fresh', n.n) as row
    from newest n join busiest b using (market)
    union all
    select jsonb_build_object('kind', 'close_index', 'scope', i.market, 'latest', i.day, 'age_days', current_date - i.day)
    from idx i
  ) t;
  return result || closes;
end; $$;

revoke all on function public.market_feed_freshness(text) from public;
grant execute on function public.market_feed_freshness(text) to anon, authenticated, service_role;
