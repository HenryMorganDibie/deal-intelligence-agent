-- The source switches on admin Settings stored nothing: this function still refused the "sources" key, although the
-- table check and disabled_sources() already allow it. Same body as before with the key added.
create or replace function public.admin_set_site_setting(secret text, p_key text, p_value jsonb)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $$
begin
  perform private.check_secret(secret);
  if p_key not in ('announcement', 'signups', 'ai', 'sources') or jsonb_typeof(p_value) <> 'object' then
    raise exception 'invalid_setting' using errcode = '22023';
  end if;
  insert into public.site_settings (key, value, updated_at) values (p_key, p_value, now())
  on conflict (key) do update set value = excluded.value, updated_at = now();
  return public.site_settings_public();
end; $$;

revoke all on function public.admin_set_site_setting(text, text, jsonb) from public;
grant execute on function public.admin_set_site_setting(text, text, jsonb) to anon, authenticated, service_role;
