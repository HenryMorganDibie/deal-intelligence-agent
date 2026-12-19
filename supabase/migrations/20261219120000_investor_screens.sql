create table public.investor_screens (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  name text not null check (length(btrim(name)) between 1 and 60),
  filters jsonb not null check (jsonb_typeof(filters) = 'object'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index investor_screens_user_updated_idx
  on public.investor_screens (user_id, updated_at desc);

alter table public.investor_screens enable row level security;

create policy "users can read their investor screens"
  on public.investor_screens for select to authenticated
  using ((select auth.uid()) = user_id);

create policy "users can create their investor screens"
  on public.investor_screens for insert to authenticated
  with check ((select auth.uid()) = user_id);

create policy "users can update their investor screens"
  on public.investor_screens for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy "users can delete their investor screens"
  on public.investor_screens for delete to authenticated
  using ((select auth.uid()) = user_id);

grant select, insert, update, delete on public.investor_screens to authenticated;

create trigger investor_screens_touch_updated_at
  before update on public.investor_screens
  for each row execute function private.touch_updated_at();
