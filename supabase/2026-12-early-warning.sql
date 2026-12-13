-- Terrayne Early Warning (Dec 2026). Run once in Supabase → SQL editor, after 2026-12-monitor.sql.
-- Adds the deal details Early Warning needs to saved places, one check row per place, and dated, sourced warnings.
-- Written by scripts/early_warning.py (service role, daily). Users only ever read their own (or their team's).

alter table public.saved_places
  add column if not exists borrower text,
  add column if not exists company_number text,
  add column if not exists planning_ref text,
  add column if not exists finish date;

do $$ begin
  alter table public.saved_places add constraint saved_places_company_number_chk
    check (company_number is null or company_number ~ '^[A-Z0-9]{8}$');
exception when duplicate_object then null; end $$;
do $$ begin
  alter table public.saved_places add constraint saved_places_ew_text_chk
    check (coalesce(length(borrower), 0) <= 160 and coalesce(length(planning_ref), 0) <= 60);
exception when duplicate_object then null; end $$;

create table if not exists public.site_checks (
  place_id bigint primary key references public.saved_places(id) on delete cascade,
  checked_at timestamptz not null default now(),
  match jsonb,        -- the permission we matched (ref, borough, dates, expiry, activity, confidence)
  programme jsonb,    -- Terrayne expected and worst-case finish
  borrower jsonb,     -- Companies House summary
  exit jsonb,         -- exit pressure (beta) and the largest competing schemes
  summary jsonb       -- counts by level
);
alter table public.site_checks enable row level security;
drop policy if exists "see checks" on public.site_checks;
create policy "see checks" on public.site_checks for select using (
  exists (select 1 from public.saved_places p where p.id = place_id and public.can_see_owner(p.owner)));

create table if not exists public.site_warnings (
  id bigint generated always as identity primary key,
  place_id bigint not null references public.saved_places(id) on delete cascade,
  key text not null,
  level text not null check (level in ('act', 'watch', 'info', 'good')),
  area text not null check (area in ('permission', 'programme', 'site', 'borrower', 'exit')),
  title text not null,
  detail text,
  source text,
  url text,
  dated date,
  first_seen timestamptz not null default now(),
  last_seen timestamptz not null default now(),
  cleared_at timestamptz,
  emailed_at timestamptz,
  unique (place_id, key)
);
create index if not exists site_warnings_place on public.site_warnings(place_id);
alter table public.site_warnings enable row level security;
drop policy if exists "see warnings" on public.site_warnings;
create policy "see warnings" on public.site_warnings for select using (
  exists (select 1 from public.saved_places p where p.id = place_id and public.can_see_owner(p.owner)));
