-- Adds the Nigeria Election Monitor series to the editions offered in the owner daily post-drafts email.
-- Returns, per monitor series, the newest unexpired edition published within the last p_days days.
-- Guarded by the same API secret as the other shared-research functions.
create or replace function public.latest_monitor_editions(
  secret text, p_days integer default 3
)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  return coalesce((
    select jsonb_agg(x.j order by x.published_at desc)
    from (
      select distinct on (r.result->>'question')
             r.created_at as published_at,
             jsonb_build_object(
               'id', r.id,
               'question', r.result->>'question',
               'published_at', r.created_at,
               'answer', left(r.result->>'answer', 6000)
             ) as j
      from private.shared_research_results r
      where r.result->>'question' in ('African Deal Flow Monitor', 'African Climate & Green Finance Monitor', 'Nigeria Election Monitor')
        and r.expires_at > now()
        and r.created_at > now() - make_interval(days => greatest(1, least(coalesce(p_days, 3), 30)))
      order by r.result->>'question', r.created_at desc
    ) x
  ), '[]'::jsonb);
end;
$$;

revoke execute on function public.latest_monitor_editions(text, integer) from public;
grant execute on function public.latest_monitor_editions(text, integer) to anon, authenticated;
