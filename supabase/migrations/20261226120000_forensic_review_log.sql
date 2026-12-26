-- The owner's record of what was decided about a document the forensic check flagged.
--
-- Append-only on purpose: a later decision about the same file does not overwrite an earlier one, so the history of
-- what was concluded, when and why stays intact. Each decision stores the flags the check raised at the time, so the
-- decision can be read against the evidence the reviewer saw, and so a flag's real-world precision can be measured
-- later (how often a flag was followed by "alteration likely" and how often by "explained as routine").
--
-- A decision is a judgement by a person. None of these outcomes marks a document verified or authentic.

create table if not exists public.forensic_reviews (
  id bigint generated always as identity primary key,
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  url text check (url is null or char_length(url) <= 2000),
  filename text check (filename is null or char_length(filename) <= 160),
  decision text not null check (decision in ('alteration_likely', 'explained_routine', 'issuer_copy_requested', 'unresolved')),
  rationale text not null check (char_length(btrim(rationale)) between 20 and 2000),
  flags jsonb not null default '[]'::jsonb check (jsonb_typeof(flags) = 'array' and jsonb_array_length(flags) <= 60),
  engine jsonb not null default '{}'::jsonb check (jsonb_typeof(engine) = 'object'),
  reviewer text not null default 'owner' check (char_length(reviewer) <= 80),
  created_at timestamptz not null default now()
);
create index if not exists forensic_reviews_sha_idx on public.forensic_reviews (sha256, created_at desc);
alter table public.forensic_reviews enable row level security;
revoke all on table public.forensic_reviews from public, anon, authenticated;

create or replace function private.forensic_reviews_append_only()
returns trigger
language plpgsql
set search_path to ''
as $$
begin
  raise exception 'forensic_reviews is append-only' using errcode = '42501';
end; $$;

drop trigger if exists forensic_reviews_no_change on public.forensic_reviews;
create trigger forensic_reviews_no_change
  before update or delete on public.forensic_reviews
  for each row execute function private.forensic_reviews_append_only();

create or replace function public.admin_forensic_review_add(
  secret text, p_sha256 text, p_url text, p_filename text, p_decision text, p_rationale text, p_flags jsonb, p_engine jsonb)
returns jsonb
language plpgsql
security definer
set search_path to ''
as $$
declare
  row public.forensic_reviews;
begin
  perform private.check_secret(secret);
  insert into public.forensic_reviews (sha256, url, filename, decision, rationale, flags, engine)
  values (lower(p_sha256), nullif(btrim(p_url), ''), nullif(btrim(p_filename), ''), p_decision, btrim(p_rationale),
          coalesce(p_flags, '[]'::jsonb), coalesce(p_engine, '{}'::jsonb))
  returning * into row;
  return to_jsonb(row);
end; $$;

-- With a file hash: every decision about that file, newest first. Without one: the newest decision per file (the
-- current state of each reviewed document), the newest decisions overall, and how each flag has fared.
create or replace function public.admin_forensic_reviews(secret text, p_sha256 text default null)
returns jsonb
language plpgsql
stable
security definer
set search_path to ''
as $$
begin
  perform private.check_secret(secret);
  if p_sha256 is not null then
    return jsonb_build_object('reviews', coalesce((
      select jsonb_agg(to_jsonb(r) order by r.created_at desc, r.id desc)
      from public.forensic_reviews r where r.sha256 = lower(p_sha256)), '[]'::jsonb));
  end if;
  return jsonb_build_object(
    'reviews', coalesce((
      select jsonb_agg(to_jsonb(r) order by r.created_at desc, r.id desc)
      from (select * from public.forensic_reviews order by created_at desc, id desc limit 25) r), '[]'::jsonb),
    'current', coalesce((
      select jsonb_object_agg(d, n)
      from (select decision as d, count(*) as n
            from (select distinct on (sha256) sha256, decision from public.forensic_reviews
                  order by sha256, created_at desc, id desc) latest
            group by decision) c), '{}'::jsonb),
    'flag_outcomes', coalesce((
      select jsonb_agg(jsonb_build_object('flag', f, 'reviewed', total, 'alteration_likely', likely,
                                          'explained_routine', routine) order by total desc, f)
      from (select f.value ->> 'id' as f, count(*) as total,
                   count(*) filter (where d.decision = 'alteration_likely') as likely,
                   count(*) filter (where d.decision = 'explained_routine') as routine
            from (select distinct on (sha256) sha256, decision, flags from public.forensic_reviews
                  order by sha256, created_at desc, id desc) d
            cross join lateral jsonb_array_elements(d.flags) as f(value)
            where d.decision in ('alteration_likely', 'explained_routine')
            group by f.value ->> 'id') s), '[]'::jsonb));
end; $$;

-- Like the other admin functions: callable with the API key, refused without the shared secret.
revoke all on function public.admin_forensic_review_add(text, text, text, text, text, text, jsonb, jsonb) from public;
revoke all on function public.admin_forensic_reviews(text, text) from public;
grant execute on function public.admin_forensic_review_add(text, text, text, text, text, text, jsonb, jsonb) to anon, authenticated, service_role;
grant execute on function public.admin_forensic_reviews(text, text) to anon, authenticated, service_role;
