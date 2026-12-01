-- Weekly returns for peer betas: an index of every listing on the exchange, weighted by current market cap when
-- weights are given (equal weights otherwise), for weeks with at least eight names, and the weekly returns of the
-- requested listings. A week's close is the last stored close that week; a return is used only between consecutive
-- weeks, and a weekly move beyond ±50% is treated as a data error and left out.
drop function if exists public.peer_beta_inputs(text, text, text[], date);
create or replace function public.peer_beta_inputs(secret text, p_exchange text, p_symbols text[], p_since date,
                                                   p_weights jsonb default null)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  result jsonb;
begin
  perform private.check_secret(secret);
  if p_exchange !~ '^[a-z]{2,8}$' or cardinality(p_symbols) > 40 then
    raise exception 'invalid request' using errcode = '22023';
  end if;
  with px as (
    select h.symbol, make_date(h.year, 1, 1) + (u.dd - 1) as d, u.cc::float8 as c, 2 as pri
    from public.price_history_years h
    cross join lateral unnest(h.days, h.closes) as u(dd, cc)
    where h.exchange = p_exchange and h.year >= extract(year from p_since) and u.cc > 0
    union all
    select upper(a.symbol), a.day, a.close::float8, 1
    from public.african_prices a
    where a.market = p_exchange and a.day >= p_since and a.close > 0
  ), daily as (
    select distinct on (symbol, d) symbol, d, c from px where d >= p_since order by symbol, d, pri
  ), wk as (
    select distinct on (symbol, date_trunc('week', d)) symbol, date_trunc('week', d)::date as w, c
    from daily order by symbol, date_trunc('week', d), d desc
  ), r as (
    select symbol, w, c / lag(c) over s - 1 as ret, w - lag(w) over s as gap
    from wk window s as (partition by symbol order by w)
  ), ok as (
    select symbol, w, ret, case when p_weights is null then 1.0
                                else coalesce((p_weights->>symbol)::float8, 0.0) end as wt
    from r where gap = 7 and ret is not null and abs(ret) <= 0.5
  ), market as (
    select w, sum(ret * wt) / sum(wt) as ret from ok where wt > 0 group by w having count(*) >= 8 and sum(wt) > 0
  )
  select jsonb_build_object(
    'market', coalesce((select jsonb_object_agg(w::text, round(ret::numeric, 6)) from market), '{}'::jsonb),
    'names', coalesce((select count(distinct symbol) from ok), 0),
    'peers', coalesce((
      select jsonb_object_agg(symbol, series) from (
        select symbol, jsonb_object_agg(w::text, round(ret::numeric, 6)) as series
        from ok where symbol = any (select upper(x) from unnest(p_symbols) x) group by symbol
      ) p), '{}'::jsonb)
  ) into result;
  return result;
end;
$$;

revoke execute on function public.peer_beta_inputs(text, text, text[], date, jsonb) from public;
grant execute on function public.peer_beta_inputs(text, text, text[], date, jsonb) to anon, authenticated;
