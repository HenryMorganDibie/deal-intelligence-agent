-- Shared, atomic IP rate limits for server-proxied Supabase Edge Functions.
-- Only keyed hashes are stored; raw client IP addresses are never persisted.
create table if not exists private.edge_request_limits (
  key_hash text primary key check (key_hash ~ '^[0-9a-f]{64}$'),
  window_bucket bigint not null,
  hits integer not null check (hits > 0),
  updated_at timestamptz not null default clock_timestamp()
);

revoke all on table private.edge_request_limits from public, anon, authenticated;

create or replace function public.check_edge_request_limit(
  secret text,
  p_key_hash text,
  p_limit integer default 120,
  p_window_seconds integer default 60
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  current_bucket bigint;
  current_hits integer;
begin
  perform private.check_secret(secret);

  if p_key_hash is null or p_key_hash !~ '^[0-9a-f]{64}$'
     or p_limit is null or p_limit < 1 or p_limit > 10000
     or p_window_seconds is null or p_window_seconds < 1 or p_window_seconds > 3600 then
    raise exception 'invalid rate limit arguments';
  end if;

  current_bucket := floor(extract(epoch from clock_timestamp()) / p_window_seconds)::bigint;

  insert into private.edge_request_limits as existing (key_hash, window_bucket, hits, updated_at)
  values (p_key_hash, current_bucket, 1, clock_timestamp())
  on conflict (key_hash) do update
    set window_bucket = excluded.window_bucket,
        hits = case
          when existing.window_bucket = excluded.window_bucket then existing.hits + 1
          else 1
        end,
        updated_at = excluded.updated_at
  returning hits into current_hits;

  return current_hits <= p_limit;
end;
$$;

revoke all on function public.check_edge_request_limit(text, text, integer, integer) from public;
grant execute on function public.check_edge_request_limit(text, text, integer, integer) to anon;
