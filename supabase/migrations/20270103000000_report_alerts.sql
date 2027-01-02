-- Report alerts: a signed-in account's subscription to newly published research reports, sent to its own confirmed
-- email address, to a webhook (Slack, Teams, Discord, Google Chat or JSON), or both. Additive only: two new tables
-- and new functions; no existing function is changed. Same shape as the election alerts, and it reuses
-- election_alert_recipient for the confirmed address, so an alert can only ever email its own account.
-- A report version is sent to a subscription at most once: the delivery job claims it before sending and releases
-- the claim if delivery fails.
create table if not exists public.report_alert_subs (
  id uuid primary key default gen_random_uuid(),
  owner uuid not null references auth.users (id) on delete cascade,
  name text not null check (char_length(name) between 1 and 80),
  webhook_url text check (webhook_url is null or (webhook_url like 'https://%' and char_length(webhook_url) <= 500)),
  email boolean not null default false,
  topics text[] not null default '{}' check (cardinality(topics) <= 10),
  active boolean not null default true,
  created_at timestamptz not null default now(),
  constraint report_alert_subs_destination_check check (webhook_url is not null or email)
);
create index if not exists report_alert_subs_owner_idx on public.report_alert_subs (owner);
create table if not exists public.report_alert_sent (
  sub_id uuid not null references public.report_alert_subs (id) on delete cascade,
  report_key text not null,
  sent_at timestamptz not null default now(),
  primary key (sub_id, report_key)
);
alter table public.report_alert_subs enable row level security;
alter table public.report_alert_sent enable row level security;
revoke all on public.report_alert_subs, public.report_alert_sent from public, anon, authenticated;

create or replace function public.report_alert_create(secret text, p_owner uuid, p_name text, p_url text,
  p_topics text[], p_email boolean, p_max integer)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare r public.report_alert_subs;
begin
  perform private.check_secret(secret);
  perform pg_advisory_xact_lock(hashtextextended('report_alerts:' || p_owner::text, 0));
  if (select count(*) from public.report_alert_subs where owner = p_owner) >= greatest(coalesce(p_max, 0), 0) then
    raise exception 'alert_limit' using errcode = '23514';
  end if;
  if coalesce(p_email, false) and not exists (select 1 from auth.users u where u.id = p_owner and u.email_confirmed_at is not null) then
    raise exception 'email_not_confirmed' using errcode = '22023';
  end if;
  insert into public.report_alert_subs (owner, name, webhook_url, topics, email)
  values (p_owner, p_name, nullif(p_url, ''), coalesce(p_topics, '{}'), coalesce(p_email, false)) returning * into r;
  return to_jsonb(r);
end; $$;

create or replace function public.report_alert_list(secret text, p_owner uuid)
returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  perform private.check_secret(secret);
  return (select coalesce(jsonb_agg(to_jsonb(s) || jsonb_build_object('sent',
            (select count(*) from public.report_alert_sent x where x.sub_id = s.id)) order by s.created_at), '[]'::jsonb)
          from public.report_alert_subs s where s.owner = p_owner);
end; $$;

create or replace function public.report_alert_delete(secret text, p_owner uuid, p_id uuid)
returns boolean language plpgsql security definer set search_path = '' as $$
begin
  perform private.check_secret(secret);
  delete from public.report_alert_subs where id = p_id and owner = p_owner;
  return found;
end; $$;

-- Every active subscription, for the delivery job.
create or replace function public.report_alert_active(secret text)
returns jsonb language plpgsql stable security definer set search_path = '' as $$
begin
  perform private.check_secret(secret);
  return (select coalesce(jsonb_agg(to_jsonb(s)), '[]'::jsonb) from public.report_alert_subs s where s.active);
end; $$;

-- Pause or resume an alert (the unsubscribe link pauses it).
create or replace function public.report_alert_set_active(secret text, p_id uuid, p_active boolean)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare r public.report_alert_subs;
begin
  perform private.check_secret(secret);
  update public.report_alert_subs set active = p_active where id = p_id returning * into r;
  return case when r.id is null then null else jsonb_build_object('id', r.id, 'name', r.name, 'active', r.active) end;
end; $$;

-- Claim report versions for a subscription; returns only those not sent before.
create or replace function public.report_alert_claim(secret text, p_sub uuid, p_keys text[])
returns text[] language plpgsql security definer set search_path = '' as $$
declare claimed text[];
begin
  perform private.check_secret(secret);
  with ins as (
    insert into public.report_alert_sent (sub_id, report_key)
    select p_sub, unnest(p_keys) on conflict do nothing returning report_key)
  select coalesce(array_agg(report_key), '{}') into claimed from ins;
  return claimed;
end; $$;

create or replace function public.report_alert_release(secret text, p_sub uuid, p_keys text[])
returns integer language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  perform private.check_secret(secret);
  delete from public.report_alert_sent where sub_id = p_sub and report_key = any(p_keys);
  get diagnostics n = row_count;
  return n;
end; $$;

revoke execute on function public.report_alert_create(text, uuid, text, text, text[], boolean, integer) from public, authenticated;
revoke execute on function public.report_alert_list(text, uuid) from public, authenticated;
revoke execute on function public.report_alert_delete(text, uuid, uuid) from public, authenticated;
revoke execute on function public.report_alert_active(text) from public, authenticated;
revoke execute on function public.report_alert_set_active(text, uuid, boolean) from public, authenticated;
revoke execute on function public.report_alert_claim(text, uuid, text[]) from public, authenticated;
revoke execute on function public.report_alert_release(text, uuid, text[]) from public, authenticated;
grant execute on function public.report_alert_create(text, uuid, text, text, text[], boolean, integer) to anon;
grant execute on function public.report_alert_list(text, uuid) to anon;
grant execute on function public.report_alert_delete(text, uuid, uuid) to anon;
grant execute on function public.report_alert_active(text) to anon;
grant execute on function public.report_alert_set_active(text, uuid, boolean) to anon;
grant execute on function public.report_alert_claim(text, uuid, text[]) to anon;
grant execute on function public.report_alert_release(text, uuid, text[]) to anon;
