-- Terrayne AI (supabase/functions/ai). Run once in Supabase → SQL Editor.
-- ai_cache: AI answers keyed by postcode, radius, language and data week, so the same report is never paid for twice.
-- ai_usage: one row per Ask Terrayne question, for the daily limit.
-- Only the server (service role) touches these tables: RLS is on with no policies, so the public anon key can't read them.

create table if not exists public.ai_cache (
  key text primary key,
  value jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.ai_cache enable row level security;

create table if not exists public.ai_usage (
  id bigserial primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  mode text not null,
  created_at timestamptz not null default now()
);
create index if not exists ai_usage_user_time on public.ai_usage (user_id, created_at);
alter table public.ai_usage enable row level security;
