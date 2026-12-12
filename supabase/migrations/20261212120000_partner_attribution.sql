-- Partner attribution. A link such as deal-intelligence.app/contact?topic=institutional&ref=boardlot carries a partner
-- tag. Until now the tag reached only the enquiry email. These tables keep it so a partner's monthly report can count
-- the visits, enquiries, sign-ups and paying subscriptions that came through the partner's link.
--
-- Nothing here holds personal data about a reader: an account is linked to a partner slug and nothing else, and the
-- monthly report returns counts only. All access is through the shared-secret functions below; the tables have no
-- policies, as with the other usage tables.

create table if not exists public.account_referrals (
  user_id uuid primary key references auth.users (id) on delete cascade,
  partner text not null check (partner ~ '^[a-z0-9][a-z0-9_-]{0,39}$'),
  created_at timestamptz not null default now()
);
create index if not exists account_referrals_partner_idx on public.account_referrals (partner, created_at);
alter table public.account_referrals enable row level security;

create table if not exists public.partner_events (
  id bigint generated always as identity primary key,
  partner text not null check (partner ~ '^[a-z0-9][a-z0-9_-]{0,39}$'),
  kind text not null check (kind in ('enquiry')),
  created_at timestamptz not null default now()
);
create index if not exists partner_events_partner_idx on public.partner_events (partner, created_at);
alter table public.partner_events enable row level security;

-- First touch wins: an account keeps the partner it first arrived from.
create or replace function public.record_partner_account(secret text, p_user uuid, p_partner text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  if p_partner !~ '^[a-z0-9][a-z0-9_-]{0,39}$' then return; end if;
  insert into public.account_referrals (user_id, partner) values (p_user, p_partner) on conflict (user_id) do nothing;
end;
$$;

create or replace function public.record_partner_event(secret text, p_partner text, p_kind text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform private.check_secret(secret);
  if p_partner !~ '^[a-z0-9][a-z0-9_-]{0,39}$' or p_kind <> 'enquiry' then return; end if;
  insert into public.partner_events (partner, kind) values (p_partner, p_kind);
end;
$$;

-- The monthly report for one partner and one calendar month (p_month is any date in that month). Counts only.
-- "Visitors" are distinct browsers whose landing address carried the partner's tag (recorded as the visit's
-- utm_source, which the site stores on a session's first page only); "views" are all the pages those browsers opened
-- in the month, and "engaged" browsers opened two or more. Subscription figures are the position now for
-- every account the partner brought, because a subscription's status is not dated by month. paying_now counts
-- active subscriptions only (not those set to stop renewing, not cancelled), the count the 25% threshold uses.
create or replace function public.partner_report(secret text, p_partner text, p_month date)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  m0 date := date_trunc('month', p_month)::date;
  m1 date := (date_trunc('month', p_month) + interval '1 month')::date;
  out jsonb;
begin
  perform private.check_secret(secret);
  select jsonb_build_object(
    'partner', p_partner,
    'month', to_char(m0, 'YYYY-MM'),
    'views', (select count(*) from public.visits v where v.day >= m0 and v.day < m1 and v.visitor in (
        select t.visitor from public.visits t where t.utm_source = p_partner and t.day >= m0 and t.day < m1)),
    'visitors', (select count(distinct t.visitor) from public.visits t where t.utm_source = p_partner and t.day >= m0 and t.day < m1),
    'engaged_visitors', (select count(*) from (
        select v.visitor from public.visits v where v.day >= m0 and v.day < m1 and v.visitor in (
          select t.visitor from public.visits t where t.utm_source = p_partner and t.day >= m0 and t.day < m1)
        group by v.visitor having count(*) >= 2) e),
    'enquiries', (select count(*) from public.partner_events e where e.partner = p_partner and e.kind = 'enquiry'
                  and e.created_at >= m0 and e.created_at < m1),
    'signups_in_month', (select count(*) from public.account_referrals r where r.partner = p_partner
                         and r.created_at >= m0 and r.created_at < m1),
    'signups_total', (select count(*) from public.account_referrals r where r.partner = p_partner),
    'subscriptions', coalesce((
      select jsonb_object_agg(status, n) from (
        select s.status, count(*) n from public.account_referrals r
        join public.billing_subscriptions s on s.user_id = r.user_id
        where r.partner = p_partner group by s.status) x), '{}'::jsonb),
    'paying_now', (select count(*) from public.account_referrals r
                   join public.billing_subscriptions s on s.user_id = r.user_id
                   where r.partner = p_partner and s.status = 'active')
  ) into out;
  return out;
end;
$$;

revoke execute on function public.record_partner_account(text, uuid, text) from public;
revoke execute on function public.record_partner_event(text, text, text) from public;
revoke execute on function public.partner_report(text, text, date) from public;
grant execute on function public.record_partner_account(text, uuid, text) to anon;
grant execute on function public.record_partner_event(text, text, text) to anon;
grant execute on function public.partner_report(text, text, date) to anon;
