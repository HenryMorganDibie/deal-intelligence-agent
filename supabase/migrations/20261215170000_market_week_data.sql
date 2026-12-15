-- Inputs for the week in review of one exchange: its daily closes and index levels since a date, and the live deal
-- records of its country announced since then. Read only, behind the shared secret like the other service functions.
-- Replaces ngx_week_data, which stays in place for the older API image.

create or replace function public.market_week_data(secret text, p_market text, p_country text, p_since date)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare result jsonb;
begin
  perform private.check_secret(secret);
  if p_since is null or p_since < current_date - 60 then
    raise exception 'p_since must be within the last 60 days';
  end if;
  if p_market not in ('ngx', 'nse') then
    raise exception 'unsupported market';
  end if;
  select jsonb_build_object(
    'closes', coalesce((select jsonb_agg(jsonb_build_object('symbol', symbol, 'day', day, 'close', close))
                        from public.african_prices where market = p_market and day >= p_since), '[]'::jsonb),
    'indices', coalesce((select jsonb_agg(jsonb_build_object('date', s.snapshot_date, 'level', (r->>'level')::numeric) order by s.snapshot_date)
                         from public.market_snapshots s, jsonb_array_elements(s.payload->'rows') r
                         where s.kind = 'indices' and s.snapshot_date >= p_since and r->>'exchange' = p_market), '[]'::jsonb),
    'deals', coalesce((select jsonb_agg(jsonb_build_object(
                          'id', id, 'announced', announced, 'deal_type', deal_type, 'headline', data->>'headline',
                          'target', data->>'target', 'buyer', data->>'buyer', 'seller', data->>'seller',
                          'amount_usd', data->>'amount_usd', 'sources', data->'sources') order by announced desc)
                       from public.deals
                       where country = p_country and announced >= p_since
                         and data->>'excluded' is null and data->>'merged_into' is null), '[]'::jsonb)
  ) into result;
  return result;
end; $$;

revoke all on function public.market_week_data(text, text, text, date) from public;
grant execute on function public.market_week_data(text, text, text, date) to anon, authenticated, service_role;
