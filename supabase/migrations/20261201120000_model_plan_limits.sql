-- The financial model's plan limits. Free: the full model on screen, with 3 company loads ("Load financials") a month.
-- Pro, Team and Institutional: unlimited loads plus the advanced analyses (Monte Carlo, LBO, bank model) and the Excel
-- workbook. A trial granted in admin with exports on gets the paid model features too.
-- admin_update_plan no longer sets price_month_usd / price_year_usd: api_plans has no such columns, so every call
-- failed at the update and plan edits from admin did not save. admin_settings read the same missing columns, so the
-- admin settings panel could not load; it now returns the model limits instead. Seats are saved too.

alter table public.api_plans add column if not exists model_loads_monthly integer not null default 3;
alter table public.api_plans add column if not exists model_advanced boolean not null default false;
update public.api_plans set model_loads_monthly = 3, model_advanced = false where plan = 'free';
update public.api_plans set model_loads_monthly = 100000, model_advanced = true where plan in ('pro', 'team', 'institutional');

create or replace function private.plan_of(p_user uuid)
 returns public.api_plans
 language plpgsql
 stable security definer
 set search_path to ''
as $function$
declare
  v public.api_plans;
  g public.account_grants;
  v_holder uuid := private.plan_holder(p_user);
begin
  select pl.* into v from public.api_plans pl
   where pl.plan = coalesce((select ap.plan from public.account_plans ap where ap.user_id = v_holder), 'free');
  g := private.active_grant(v_holder);
  if g.user_id is not null then
    v.monthly_requests := coalesce(g.monthly_requests, v.monthly_requests);
    v.ai_monthly := coalesce(g.ai_monthly, v.ai_monthly);
    v.alerts_max := coalesce(g.alerts_max, v.alerts_max);
    v.max_keys := coalesce(g.max_keys, v.max_keys);
    v.exports := coalesce(g.exports, v.exports);
    if g.exports then
      v.model_advanced := true;
      v.model_loads_monthly := greatest(v.model_loads_monthly, 100000);
    end if;
  end if;
  return v;
end; $function$;

create or replace function private.limits_of(p_user uuid)
 returns jsonb
 language sql
 stable security definer
 set search_path to ''
as $function$
  select jsonb_build_object(
    'plan', p.plan, 'label', p.label, 'exports', p.exports,
    'ai_monthly', p.ai_monthly,
    'ai_used', coalesce((select f.used from public.feature_usage f
                          where f.user_id = private.plan_holder(p_user) and f.period = private.current_period()
                            and f.feature = 'ai'), 0),
    'model_advanced', p.model_advanced,
    'model_loads_monthly', p.model_loads_monthly,
    'model_loads_used', coalesce((select f.used from public.feature_usage f
                                   where f.user_id = private.plan_holder(p_user) and f.period = private.current_period()
                                     and f.feature = 'model_load'), 0),
    'alerts_max', p.alerts_max,
    'alerts_used', (select count(*) from public.watchlists w where w.owner_user = p_user and w.deleted_at is null),
    'election_alerts_max', (private.active_grant(private.plan_holder(p_user))).election_alerts_max,
    'granted_until', (private.active_grant(private.plan_holder(p_user))).expires_at,
    'shared_from_owner', private.plan_holder(p_user) <> p_user,
    'resets_at', (private.current_period() + interval '1 month'))
  from private.plan_of(p_user) p;
$function$;

create or replace function public.consume_feature(secret text, p_user uuid, p_feature text)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
declare
  v_limit integer;
  v_used integer;
  v_period date := private.current_period();
  v_holder uuid := private.plan_holder(p_user);
begin
  perform private.check_secret(secret);
  if p_feature = 'ai' then
    v_limit := (private.plan_of(p_user)).ai_monthly;
  elsif p_feature = 'model_load' then
    v_limit := (private.plan_of(p_user)).model_loads_monthly;
  else
    raise exception 'unknown_feature' using errcode = '22023';
  end if;
  insert into public.feature_usage as f (user_id, period, feature, used) values (v_holder, v_period, p_feature, 1)
  on conflict (user_id, period, feature) do update set used = f.used + 1 where f.used < v_limit
  returning used into v_used;
  if v_used is null or v_used > v_limit then
    return jsonb_build_object('ok', false, 'limit', v_limit, 'resets_at', (v_period + interval '1 month'));
  end if;
  return jsonb_build_object('ok', true, 'limit', v_limit, 'used', v_used);
end; $function$;

create or replace function public.billing_catalog()
 returns jsonb
 language sql
 stable security definer
 set search_path to ''
as $function$
  select jsonb_agg(jsonb_build_object('id', p.plan, 'label', p.label, 'monthly_requests', p.monthly_requests,
                                      'seats', p.seats, 'self_serve', p.self_serve,
                                      'price_month_ngn', p.price_month_ngn, 'price_year_ngn', p.price_year_ngn,
                                      'ai_monthly', p.ai_monthly, 'alerts_max', p.alerts_max, 'exports', p.exports,
                                      'model_advanced', p.model_advanced, 'model_loads_monthly', p.model_loads_monthly)
                   order by p.sort)
    from public.api_plans p;
$function$;

create or replace function public.admin_update_plan(secret text, p_plan text, p_fields jsonb)
 returns jsonb
 language plpgsql
 security definer
 set search_path to ''
as $function$
begin
  perform private.check_secret(secret);
  if not exists (select 1 from public.api_plans where plan = p_plan) then
    raise exception 'unknown_plan' using errcode = 'P0002';
  end if;
  update public.api_plans set
    price_month_ngn = coalesce((p_fields->>'price_month_ngn')::integer, price_month_ngn),
    price_year_ngn = coalesce((p_fields->>'price_year_ngn')::integer, price_year_ngn),
    monthly_requests = coalesce((p_fields->>'monthly_requests')::integer, monthly_requests),
    ai_monthly = coalesce((p_fields->>'ai_monthly')::integer, ai_monthly),
    alerts_max = coalesce((p_fields->>'alerts_max')::integer, alerts_max),
    max_keys = coalesce((p_fields->>'max_keys')::integer, max_keys),
    seats = coalesce((p_fields->>'seats')::integer, seats),
    exports = coalesce((p_fields->>'exports')::boolean, exports),
    model_loads_monthly = coalesce((p_fields->>'model_loads_monthly')::integer, model_loads_monthly),
    model_advanced = coalesce((p_fields->>'model_advanced')::boolean, model_advanced)
  where plan = p_plan;
  return public.admin_settings(secret);
end; $function$;

create or replace function public.admin_settings(secret text)
 returns jsonb
 language plpgsql
 stable security definer
 set search_path to ''
as $function$
begin
  perform private.check_secret(secret);
  return jsonb_build_object(
    'site', public.site_settings_public(),
    'currencies', private.billing_currencies(),
    'plans', (select jsonb_agg(jsonb_build_object(
                'plan', p.plan, 'label', p.label, 'price_month_ngn', p.price_month_ngn, 'price_year_ngn', p.price_year_ngn,
                'monthly_requests', p.monthly_requests, 'ai_monthly', p.ai_monthly, 'alerts_max', p.alerts_max,
                'max_keys', p.max_keys, 'seats', p.seats, 'exports', p.exports, 'self_serve', p.self_serve,
                'model_loads_monthly', p.model_loads_monthly, 'model_advanced', p.model_advanced)
              order by p.sort) from public.api_plans p));
end; $function$;
