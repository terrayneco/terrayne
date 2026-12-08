-- Whole-website translation (assets/i18n.js → supabase/functions/ai, mode "site"). Run once in Supabase → SQL Editor.
-- ai_site counts how many new strings each visitor (a daily hashed IP, never the address itself) and everyone together
-- ("*") had translated today, so the public translator can't run up the AI bill. Server-only: RLS on, no policies.
create table if not exists public.ai_site (
  ip text not null,
  day date not null,
  n integer not null default 0,
  primary key (ip, day)
);
alter table public.ai_site enable row level security;
