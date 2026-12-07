-- Preserve the authoritative relational deal_type when an incoming payload omits it.
-- Repair legacy JSON payloads from the already-validated relational column.
update public.deals
set data = jsonb_set(data, '{deal_type}', to_jsonb(deal_type), true),
    updated_at = now()
where nullif(btrim(data->>'deal_type'), '') is null
  and nullif(btrim(deal_type), '') is not null;

create or replace function public.upsert_deals(secret text, p_rows jsonb)
returns int
language plpgsql
security definer
set search_path = ''
as $$
declare
  n int;
begin
  perform private.check_secret(secret);

  -- A missing type on an existing row is recovered from its authoritative column.
  -- A new row with no usable type is skipped rather than aborting the entire batch.
  with incoming as (
    select
      r,
      nullif(btrim(r->>'deal_type'), '') as incoming_type,
      d.deal_type as stored_type
    from jsonb_array_elements(coalesce(p_rows, '[]'::jsonb)) as payload(r)
    left join public.deals d on d.id = r->>'id'
  ),
  normalized as (
    select
      r,
      coalesce(incoming_type, stored_type) as resolved_type
    from incoming
    where coalesce(incoming_type, stored_type) is not null
      and nullif(btrim(r->>'id'), '') is not null
  )
  insert into public.deals (id, announced, deal_type, country, sector, data, updated_at)
  select
    r->>'id',
    nullif(r->>'announced', '')::date,
    resolved_type,
    r->>'country',
    r->>'sector',
    jsonb_set(r, '{deal_type}', to_jsonb(resolved_type), true),
    now()
  from normalized
  on conflict (id) do update set
    announced = excluded.announced,
    deal_type = excluded.deal_type,
    country = excluded.country,
    sector = excluded.sector,
    data = excluded.data,
    updated_at = now();

  get diagnostics n = row_count;
  return n;
end;
$$;
