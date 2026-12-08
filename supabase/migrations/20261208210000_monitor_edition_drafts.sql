-- Automated monitor editions are stored as hidden drafts (expires_at in the past, so no public page or feed shows
-- them) until the owner approves one, which makes it public with no expiry. Only the two deal series can be saved
-- here; the Nigeria Election Monitor stays a manual edition.

create or replace function public.save_monitor_draft(secret text, p_id uuid, p_result jsonb)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  if p_id is null or jsonb_typeof(p_result) <> 'object'
     or p_result->>'result_id' is distinct from p_id::text
     or p_result->>'question' not in ('African Deal Flow Monitor', 'African Climate & Green Finance Monitor')
     or p_result->>'publication_status' is distinct from 'draft' then
    raise exception 'invalid monitor draft';
  end if;
  insert into private.shared_research_results (id, result, expires_at)
  values (p_id, p_result, timestamptz '1970-01-02')
  on conflict (id) do nothing;
  return p_id;
end;
$$;

-- Per series: editions stored so far (published or draft) and when the latest was built.
create or replace function public.monitor_edition_state(secret text)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  return coalesce((
    select jsonb_object_agg(q, jsonb_build_object('editions', n, 'last_built', last_built))
    from (
      select result->>'question' as q, count(*) as n, max(created_at) as last_built
      from private.shared_research_results
      where result->>'question' in ('African Deal Flow Monitor', 'African Climate & Green Finance Monitor')
      group by 1
    ) s
  ), '{}'::jsonb);
end;
$$;

create or replace function public.get_monitor_draft(secret text, p_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  return (select result || jsonb_build_object('draft_state', case when expires_at > now() then 'published' else 'draft' end)
          from private.shared_research_results
          where id = p_id and result->>'publication_status' in ('draft', 'published')
            and result->>'question' in ('African Deal Flow Monitor', 'African Climate & Green Finance Monitor'));
end;
$$;

create or replace function public.approve_monitor_draft(secret text, p_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare out jsonb;
begin
  perform private.check_secret(secret);
  update private.shared_research_results
     set expires_at = timestamptz '9999-12-31',
         created_at = now(),
         result = jsonb_set(jsonb_set(result, '{publication_status}', '"published"'), '{published_at}', to_jsonb(now()))
   where id = p_id and expires_at < now() and result->>'publication_status' = 'draft'
     and result->>'question' in ('African Deal Flow Monitor', 'African Climate & Green Finance Monitor')
  returning result into out;
  return out;
end;
$$;

revoke execute on function public.save_monitor_draft(text, uuid, jsonb) from public;
revoke execute on function public.monitor_edition_state(text) from public;
revoke execute on function public.get_monitor_draft(text, uuid) from public;
revoke execute on function public.approve_monitor_draft(text, uuid) from public;
grant execute on function public.save_monitor_draft(text, uuid, jsonb) to anon, authenticated;
grant execute on function public.monitor_edition_state(text) to anon, authenticated;
grant execute on function public.get_monitor_draft(text, uuid) to anon, authenticated;
grant execute on function public.approve_monitor_draft(text, uuid) to anon, authenticated;
