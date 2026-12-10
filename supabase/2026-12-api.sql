-- Terrayne Index & API (Dec 2026): API keys for Team members and licensed customers.
-- Keys are stored only as a SHA-256 hash; the full key is shown once when created (supabase/functions/api).
create table if not exists public.api_keys (
  id bigint generated always as identity primary key,
  owner uuid not null references public.profiles(id) on delete cascade,
  name text not null default '',
  prefix text not null,
  key_hash text not null unique,
  daily_limit int not null default 1000,
  revoked boolean not null default false,
  created_at timestamptz not null default now(),
  last_used date
);
create index if not exists api_keys_owner on public.api_keys(owner);
alter table public.api_keys enable row level security;
drop policy if exists "see own keys" on public.api_keys;
create policy "see own keys" on public.api_keys for select using (owner = auth.uid());
-- (no insert/update/delete policies: keys are created and revoked only through the api function)

create table if not exists public.api_usage (
  key_id bigint not null references public.api_keys(id) on delete cascade,
  day date not null,
  n int not null default 0,
  primary key (key_id, day)
);
alter table public.api_usage enable row level security;
drop policy if exists "see own usage" on public.api_usage;
create policy "see own usage" on public.api_usage for select using (key_id in (select id from public.api_keys where owner = auth.uid()));

-- Count one call atomically and say whether it is within the key's daily limit.
create or replace function public.api_count(k bigint) returns boolean
language plpgsql security definer set search_path = public as $$
declare used int; lim int;
begin
  insert into public.api_usage(key_id, day, n) values (k, current_date, 1)
  on conflict (key_id, day) do update set n = public.api_usage.n + 1 returning n into used;
  select daily_limit into lim from public.api_keys where id = k;
  update public.api_keys set last_used = current_date where id = k;
  return used <= lim;
end $$;
revoke all on function public.api_count(bigint) from public, anon, authenticated;

-- A data licence without a Team plan: an admin sets this on the customer's profile.
alter table public.profiles add column if not exists api_access boolean not null default false;

-- Users must never grant themselves API access: same guard as schema.sql, plus api_access.
create or replace function public.guard_profile() returns trigger
language plpgsql as $$
begin
  if current_user in ('authenticated','anon') then
    new.plan := old.plan; new.status := old.status; new.billing_interval := old.billing_interval;
    new.current_period_end := old.current_period_end; new.cancel_at_period_end := old.cancel_at_period_end;
    new.stripe_customer_id := old.stripe_customer_id; new.stripe_subscription_id := old.stripe_subscription_id;
    new.email := old.email; new.id := old.id; new.is_admin := old.is_admin;
    new.api_access := old.api_access;
    -- members may leave a team (set null) but not join one themselves
    if new.team_owner is distinct from old.team_owner and new.team_owner is not null then new.team_owner := old.team_owner; end if;
  end if;
  return new;
end $$;

-- Make the new tables visible to the API straight away.
notify pgrst, 'reload schema';
