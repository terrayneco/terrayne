-- Exact Momentum scores for every map square are paid data. The weekly build uploads them to this private bucket
-- (scripts/private_data.py) and the public website only gets each square's band. The `score` Edge Function reads them
-- with the service role and counts free postcode checks in score_usage. Run once in Supabase → SQL editor.

insert into storage.buckets (id, name, public)
values ('private-data', 'private-data', false)
on conflict (id) do update set public = false;
-- No storage policies are added, so only the service role (the weekly build and Edge Functions) can read or write it.

create table if not exists public.score_usage (
  id text primary key,                 -- "f:<hashed visitor+month>" free full checks, "b:<hashed visitor+day>" previews
  n int not null default 0,
  keys text[] not null default '{}',
  updated_at timestamptz not null default now()
);
alter table public.score_usage enable row level security;
revoke all on public.score_usage from anon, authenticated;
