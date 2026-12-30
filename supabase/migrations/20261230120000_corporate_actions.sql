-- Corporate actions on African listed shares: the days a share's price was re-based by an entitlement.
--
-- Not deals. A deal record means new money or a change of control; a bonus issue, split, reconstruction,
-- redenomination or cash dividend brings neither, so none of them is added to public.deals. A rights issue is both an
-- action and a capital raise: it keeps its row here and is joined to its deal record by deal_id, never copied.
--
-- One row per share and ex-day, for any exchange we hold history for (exchange uses the codes of price_history_years).
-- country is the issuer's, not the exchange's (the BRVM serves eight countries from one market).
--
-- Evidence only moves up, and no row is marked confirmed or verified by hand:
--   exchange_reference  the exchange's own daily list shows a reference price that differs from the previous close.
--                       It proves a re-pricing took effect that day; it cannot name the type, which stays 'unclassified'.
--   press_report        a named press report gives the type and terms.
--   notice              an exchange or issuer notice gives the type and terms.
-- The checks below are the same rules as src/engines/corporate_actions.py (problems), so a row the engine would refuse
-- is refused here too.

create or replace function private.sources_https(j jsonb)
returns boolean
language sql
immutable
set search_path to ''
as $$
  select coalesce(bool_and(e ->> 'url' like 'https://%'), true) from jsonb_array_elements(j) as e;
$$;

create table if not exists public.corporate_actions (
  id bigint generated always as identity primary key,
  exchange text not null check (exchange ~ '^[a-z0-9]{2,8}$'),
  symbol text not null check (char_length(btrim(symbol)) between 1 and 20),
  country text not null check (country ~ '^[A-Z]{2}$'),
  currency text check (currency is null or currency ~ '^[A-Z]{3}$'),
  company text check (company is null or char_length(company) <= 200),
  effective_date date not null,
  previous_day date,
  qualification_date date,
  prev_close numeric check (prev_close is null or prev_close > 0),
  reference numeric check (reference is null or reference > 0),
  close numeric check (close is null or close > 0),
  adjustment numeric generated always as (
    case when prev_close > 0 and reference > 0 then round(reference / prev_close, 6) end) stored,
  action_type text not null default 'unclassified' check (action_type in (
    'cash_dividend', 'bonus', 'rights', 'split', 'consolidation', 'reconstruction', 'redenomination', 'multiple',
    'unclassified')),
  terms text check (terms is null or char_length(terms) <= 300),
  ratio_new integer,
  ratio_held integer,
  cash_per_share numeric,
  evidence text not null default 'exchange_reference' check (evidence in ('exchange_reference', 'press_report', 'notice')),
  sources jsonb not null default '[]'::jsonb check (
    jsonb_typeof(sources) = 'array' and jsonb_array_length(sources) <= 10 and private.sources_https(sources)),
  deal_id text references public.deals (id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint corporate_actions_one_per_day unique (exchange, symbol, effective_date),
  constraint corporate_actions_days check (
    (previous_day is null or previous_day < effective_date)
    and (qualification_date is null or qualification_date < effective_date)),
  constraint corporate_actions_reference check (
    reference is null or (prev_close is not null and abs(reference - prev_close) > 0.005)),
  constraint corporate_actions_ratio check (
    (ratio_new is null) = (ratio_held is null) and (ratio_new is null or (ratio_new > 0 and ratio_held > 0))),
  constraint corporate_actions_cash check (cash_per_share is null or (cash_per_share > 0 and currency is not null)),
  constraint corporate_actions_evidence check (
    (evidence = 'exchange_reference' and reference is not null and previous_day is not null
       and action_type = 'unclassified' and jsonb_array_length(sources) = 0)
    or (evidence <> 'exchange_reference' and action_type <> 'unclassified' and jsonb_array_length(sources) >= 1)),
  constraint corporate_actions_deal_link check (deal_id is null or action_type = 'rights')
);
create index if not exists corporate_actions_symbol_idx on public.corporate_actions (symbol, effective_date desc);
create index if not exists corporate_actions_date_idx on public.corporate_actions (effective_date desc);
create index if not exists corporate_actions_deal_idx on public.corporate_actions (deal_id) where deal_id is not null;
alter table public.corporate_actions enable row level security;
revoke all on table public.corporate_actions from public, anon, authenticated;

-- Evidence never goes down and a named type is never blanked: a rescan of the price lists must not undo what a source
-- established. The scripts merge in Python (corporate_actions.merge) before writing; this refuses anything that slips.
create or replace function private.corporate_actions_guard()
returns trigger
language plpgsql
set search_path to ''
as $$
declare
  ranks text[] := array['exchange_reference', 'press_report', 'notice'];
begin
  if array_position(ranks, new.evidence) < array_position(ranks, old.evidence) then
    raise exception 'corporate_actions: evidence cannot be lowered (% to %)', old.evidence, new.evidence
      using errcode = '42501';
  end if;
  if old.action_type <> 'unclassified' and new.action_type = 'unclassified' then
    raise exception 'corporate_actions: a named type cannot be blanked' using errcode = '42501';
  end if;
  new.updated_at := now();
  return new;
end; $$;

drop trigger if exists corporate_actions_guard on public.corporate_actions;
create trigger corporate_actions_guard
  before update on public.corporate_actions
  for each row execute function private.corporate_actions_guard();

-- Writing: callable with the API key, refused without the shared secret, like the other admin functions. Each element
-- of p_rows is a row of the table (the engine's CorporateAction as JSON); an existing share and day is replaced, which
-- the guard above allows only if the new row is at least as well evidenced.
create or replace function public.admin_corporate_actions_upsert(secret text, p_rows jsonb)
returns integer
language plpgsql
security definer
set search_path to ''
as $$
declare
  r jsonb;
  n integer := 0;
begin
  perform private.check_secret(secret);
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 200 then
    raise exception 'p_rows must be an array of at most 200 rows';
  end if;
  for r in select * from jsonb_array_elements(p_rows) loop
    insert into public.corporate_actions (
      exchange, symbol, country, currency, company, effective_date, previous_day, qualification_date, prev_close,
      reference, close, action_type, terms, ratio_new, ratio_held, cash_per_share, evidence, sources, deal_id)
    values (
      r ->> 'exchange', upper(r ->> 'symbol'), r ->> 'country', r ->> 'currency', r ->> 'company',
      (r ->> 'effective_date')::date, (r ->> 'previous_day')::date, (r ->> 'qualification_date')::date,
      (r ->> 'prev_close')::numeric, (r ->> 'reference')::numeric, (r ->> 'close')::numeric,
      coalesce(r ->> 'action_type', 'unclassified'), r ->> 'terms', (r ->> 'ratio_new')::integer,
      (r ->> 'ratio_held')::integer, (r ->> 'cash_per_share')::numeric,
      coalesce(r ->> 'evidence', 'exchange_reference'), coalesce(r -> 'sources', '[]'::jsonb), r ->> 'deal_id')
    on conflict (exchange, symbol, effective_date) do update set
      country = excluded.country, currency = excluded.currency, company = excluded.company,
      previous_day = excluded.previous_day, qualification_date = excluded.qualification_date,
      prev_close = excluded.prev_close, reference = excluded.reference, close = excluded.close,
      action_type = excluded.action_type, terms = excluded.terms, ratio_new = excluded.ratio_new,
      ratio_held = excluded.ratio_held, cash_per_share = excluded.cash_per_share, evidence = excluded.evidence,
      sources = excluded.sources, deal_id = excluded.deal_id;
    n := n + 1;
  end loop;
  return n;
end; $$;

-- Reading: newest first, optionally one share or one exchange.
create or replace function public.admin_corporate_actions(
  secret text, p_symbol text default null, p_exchange text default null, p_limit integer default 200)
returns jsonb
language plpgsql
stable
security definer
set search_path to ''
as $$
begin
  perform private.check_secret(secret);
  return coalesce((
    select jsonb_agg(to_jsonb(a) order by a.effective_date desc, a.id desc)
    from (select * from public.corporate_actions
          where (p_symbol is null or symbol = upper(p_symbol)) and (p_exchange is null or exchange = lower(p_exchange))
          order by effective_date desc, id desc limit least(greatest(coalesce(p_limit, 200), 1), 1000)) a), '[]'::jsonb);
end; $$;

revoke all on function public.admin_corporate_actions_upsert(text, jsonb) from public;
revoke all on function public.admin_corporate_actions(text, text, text, integer) from public;
grant execute on function public.admin_corporate_actions_upsert(text, jsonb) to anon, authenticated, service_role;
grant execute on function public.admin_corporate_actions(text, text, text, integer) to anon, authenticated, service_role;
