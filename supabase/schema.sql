-- Hạc béo chạy — leaderboard backend for Supabase.
-- Run once in the Supabase dashboard: SQL Editor → New query → paste → Run.
-- Safe to re-run.

create table if not exists public.scores (
  id         bigint generated always as identity primary key,
  client_id  uuid        not null,                 -- random id kept in the player's browser (localStorage)
  name       text        not null,
  hood       text        not null default '#3a3f8f',
  score      integer     not null,
  env        integer     not null,                 -- envelopes collected
  dist       integer     not null,                 -- metres run
  dur        integer     not null,                 -- seconds of running
  created_at timestamptz not null default now(),
  -- plausibility checks: the game computes score = dist + env*10, top speed is 27 u/s → 13.5 m/s
  constraint name_len   check (char_length(btrim(name)) between 1 and 18),
  constraint hood_hex   check (hood ~ '^#[0-9a-fA-F]{6}$'),
  constraint nonneg     check (score >= 0 and env >= 0 and dist >= 0),
  constraint dur_range  check (dur between 1 and 7200),
  constraint score_sum  check (score = dist + env * 10),
  constraint speed_cap  check (dist <= dur * 14 + 20),
  constraint env_cap    check (env <= dist + 10)
);

create index if not exists scores_score_idx  on public.scores (score desc);
create index if not exists scores_client_idx on public.scores (client_id, score desc);

-- Basic anti-spam: one run per browser every 8 seconds, server clock for created_at.
create or replace function public.scores_guard() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  new.created_at := now();
  new.name := btrim(new.name);
  if exists (select 1 from public.scores s
             where s.client_id = new.client_id and s.created_at > now() - interval '8 seconds') then
    raise exception 'too many submissions, slow down';
  end if;
  return new;
end $$;

drop trigger if exists scores_guard on public.scores;
create trigger scores_guard before insert on public.scores
  for each row execute function public.scores_guard();

-- Row level security: anyone may insert; nobody reads the raw table (it holds client ids) and
-- nobody updates/deletes (you still can in the Supabase dashboard, e.g. to remove a rude name).
alter table public.scores enable row level security;
drop policy if exists "scores readable" on public.scores;
drop policy if exists "scores insertable" on public.scores;
create policy "scores insertable" on public.scores for insert to anon, authenticated with check (true);
revoke select, update, delete on public.scores from anon, authenticated;
grant insert on public.scores to anon, authenticated;

-- Public leaderboard: best run per player, without client ids.
-- Runs with the view owner's rights on purpose, so the raw table can stay unreadable.
drop view if exists public.leaderboard;
create view public.leaderboard as
select name, hood, score, env, dist, created_at from (
  select distinct on (client_id) client_id, name, hood, score, env, dist, created_at
  from public.scores
  order by client_id, score desc, created_at asc
) best;
revoke all on public.leaderboard from anon, authenticated;
grant select on public.leaderboard to anon, authenticated;
