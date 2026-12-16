-- Week in review for more exchanges. NGX and Nairobi keep their stored daily closes (public.african_prices). Every other
-- exchange has no daily-close table, so its closes are read from the quote snapshots the ingest already stores twice a
-- day: one close per symbol per trading day, taken from the quote's own market date (not the day it was captured), the
-- latest capture winning. A symbol that has not traded in the window simply has no close on the newest day and is left
-- out of the week, rather than being carried forward.

create or replace function public.market_week_data(secret text, p_market text, p_country text, p_since date)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare result jsonb; closes jsonb; indices jsonb;
begin
  perform private.check_secret(secret);
  if p_since is null or p_since < current_date - 60 then
    raise exception 'p_since must be within the last 60 days';
  end if;
  if p_market not in ('ngx', 'nse', 'jse', 'egx', 'bvc', 'brvm', 'bvmt', 'sem', 'gse') then
    raise exception 'unsupported market';
  end if;

  if p_market in ('ngx', 'nse') then
    select coalesce(jsonb_agg(jsonb_build_object('symbol', symbol, 'day', day, 'close', close)), '[]'::jsonb)
      into closes from public.african_prices where market = p_market and day >= p_since;
  else
    select coalesce(jsonb_agg(jsonb_build_object('symbol', sym, 'day', d, 'close', p)), '[]'::jsonb)
      into closes
      from (select distinct on (r->>'symbol', r->>'date')
                   r->>'symbol' as sym, (r->>'date')::date as d, (r->>'price')::double precision as p
            from public.market_snapshots s, jsonb_array_elements(s.payload->'rows') r
            where s.kind = 'quotes' and s.scope = p_market and s.snapshot_date >= p_since
              and (r->>'date') ~ '^\d{4}-\d{2}-\d{2}$' and (r->>'date')::date >= p_since
              and (r->>'price') ~ '^[0-9]+(\.[0-9]+)?$' and (r->>'price')::double precision > 0
            order by r->>'symbol', r->>'date', s.snapshot_date desc) x;
  end if;

  if p_market in ('ngx', 'nse') then
    select coalesce(jsonb_agg(jsonb_build_object('date', s.snapshot_date, 'level', (r->>'level')::numeric) order by s.snapshot_date), '[]'::jsonb)
      into indices
      from public.market_snapshots s, jsonb_array_elements(s.payload->'rows') r
      where s.kind = 'indices' and s.snapshot_date >= p_since and r->>'exchange' = p_market;
  else
    -- the level on each market date (not the day it was captured), the latest capture winning, with its source
    select coalesce(jsonb_agg(jsonb_build_object('date', d, 'level', lvl, 'source', src, 'estimated', est) order by d), '[]'::jsonb)
      into indices
      from (select distinct on (r->>'date') (r->>'date')::date as d, (r->>'level')::numeric as lvl, r->>'source' as src,
                   coalesce((r->>'estimated')::boolean, false) as est
            from public.market_snapshots s, jsonb_array_elements(s.payload->'rows') r
            where s.kind = 'indices' and s.snapshot_date >= p_since and r->>'exchange' = p_market
              and (r->>'date') ~ '^\d{4}-\d{2}-\d{2}$' and (r->>'date')::date >= p_since and (r->>'level') ~ '^[0-9]+(\.[0-9]+)?$'
            order by r->>'date', s.snapshot_date desc) x;
  end if;

  select jsonb_build_object(
    'closes', closes,
    'indices', indices,
    'deals', coalesce((select jsonb_agg(jsonb_build_object(
                          'id', id, 'announced', announced, 'deal_type', deal_type, 'headline', data->>'headline',
                          'target', data->>'target', 'buyer', data->>'buyer', 'seller', data->>'seller',
                          'amount_usd', data->>'amount_usd', 'sources', data->'sources') order by announced desc)
                       from public.deals
                       where country = any(string_to_array(p_country, ',')) and announced >= p_since
                         and data->>'excluded' is null and data->>'merged_into' is null), '[]'::jsonb)
  ) into result;
  return result;
end; $$;

revoke all on function public.market_week_data(text, text, text, date) from public;
grant execute on function public.market_week_data(text, text, text, date) to anon, authenticated, service_role;
