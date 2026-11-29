create table if not exists private.shared_research_results (
  id uuid primary key,
  result jsonb not null check (jsonb_typeof(result) = 'object'),
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '180 days')
);

alter table private.shared_research_results enable row level security;
revoke all on table private.shared_research_results from public, anon, authenticated;

create or replace function public.save_shared_research(
  secret text, p_id uuid, p_result jsonb
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  if p_id is null or jsonb_typeof(p_result) <> 'object'
     or p_result->>'result_id' is distinct from p_id::text then
    raise exception 'invalid shared research payload';
  end if;
  insert into private.shared_research_results (id, result)
  values (p_id, p_result)
  on conflict (id) do nothing;
  return p_id;
end;
$$;

create or replace function public.get_shared_research(
  secret text, p_id uuid
)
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
  select result || jsonb_build_object('share_expires_at', expires_at)
    into saved
  from private.shared_research_results
  where id = p_id and expires_at > now();
  return saved;
end;
$$;

revoke execute on function public.save_shared_research(text, uuid, jsonb) from public;
revoke execute on function public.get_shared_research(text, uuid) from public;
grant execute on function public.save_shared_research(text, uuid, jsonb) to anon, authenticated;
grant execute on function public.get_shared_research(text, uuid) to anon, authenticated;