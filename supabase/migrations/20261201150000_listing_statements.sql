-- The last good parsed statements and filings list for each exchange listing (NGX, NSE Kenya). Statements are read
-- live from the exchange; when the exchange does not answer (as NGX's data API did from 1 December 2026), the profile
-- serves this copy, labelled with the date it was saved, instead of showing no statements at all.
create table if not exists private.listing_statements (
  listing text primary key check (listing ~ '^[a-z]{2,6}:[A-Za-z0-9.&-]{1,20}$'),
  data jsonb not null check (jsonb_typeof(data) = 'object'),
  saved_at timestamptz not null default now()
);

alter table private.listing_statements enable row level security;
revoke all on table private.listing_statements from public, anon, authenticated;

create or replace function public.save_listing_statements(secret text, p_listing text, p_data jsonb)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  if jsonb_typeof(p_data) <> 'object' or p_data->'financials' is null then
    raise exception 'invalid listing statements payload';
  end if;
  insert into private.listing_statements (listing, data, saved_at) values (lower(split_part(p_listing, ':', 1)) || ':' || upper(split_part(p_listing, ':', 2)), p_data, now())
  on conflict (listing) do update set data = excluded.data, saved_at = now();
end;
$$;

create or replace function public.get_listing_statements(secret text, p_listing text)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  saved jsonb;
begin
  perform private.check_secret(secret);
  select data || jsonb_build_object('saved_at', saved_at) into saved
  from private.listing_statements
  where listing = lower(split_part(p_listing, ':', 1)) || ':' || upper(split_part(p_listing, ':', 2));
  return saved;
end;
$$;

revoke execute on function public.save_listing_statements(text, text, jsonb) from public;
revoke execute on function public.get_listing_statements(text, text) from public;
grant execute on function public.save_listing_statements(text, text, jsonb) to anon, authenticated;
grant execute on function public.get_listing_statements(text, text) to anon, authenticated;
