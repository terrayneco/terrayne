-- Terrayne Monitor (Dec 2026): deal details on saved places, so Team lenders can track a loan book.
-- Each saved place can carry the scheme size, stage, height, loan and rate; account.html works out the
-- Terrayne Grade and timeline from data/timeline.json and remembers the last grade to flag changes.
alter table public.saved_places add column if not exists homes int check (homes is null or homes between 1 and 100000);
alter table public.saved_places add column if not exists stage text check (stage is null or stage in ('pre', 'approved', 'building'));
alter table public.saved_places add column if not exists tall boolean not null default false;
alter table public.saved_places add column if not exists loan numeric check (loan is null or loan between 0 and 10000000000);
alter table public.saved_places add column if not exists rate numeric check (rate is null or rate between 0 and 100);
alter table public.saved_places add column if not exists borough text;
alter table public.saved_places add column if not exists grade text check (grade is null or grade in ('A', 'B', 'C', 'D'));
alter table public.saved_places add column if not exists grade_prev text check (grade_prev is null or grade_prev in ('A', 'B', 'C', 'D'));
alter table public.saved_places add column if not exists grade_at date;

-- Make the new columns visible to the API straight away.
notify pgrst, 'reload schema';
