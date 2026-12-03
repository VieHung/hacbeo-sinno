-- Hạc béo chạy — leaderboard backend for Supabase.
-- Run once in the Supabase dashboard: SQL Editor → New query → paste → Run. Safe to re-run.
--
-- Identity: a player is an email + a 4–6 digit PIN (no email is ever sent). The first sign-in with an email creates
-- the player with a unique display name; signing in again with the same email + PIN on any device continues the same
-- player (same name, same best). The browser keeps a random session token, never the PIN.
-- The public API can only: call the lb_* functions below and read the leaderboard view. Emails, PIN hashes, tokens
-- and raw runs are never readable from outside (you can see them in the Supabase dashboard).

create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;   -- already enabled on Supabase

-- Canonical form of a display name for uniqueness: NFC, trimmed, single spaces, lower case.
create or replace function public.lb_name_key(p text) returns text
language sql immutable as $$ select lower(regexp_replace(btrim(normalize(p, NFC)), '\s+', ' ', 'g')) $$;
create or replace function public.lb_clean_name(p text) returns text
language sql immutable as $$ select regexp_replace(btrim(normalize(p, NFC)), '\s+', ' ', 'g') $$;

create table if not exists public.lb_players (
  id           uuid        primary key default gen_random_uuid(),
  email        text        not null unique,          -- lower-cased, trimmed
  pin_hash     text        not null,                 -- bcrypt
  name         text        not null,
  name_key     text        not null unique,
  fails        integer     not null default 0,       -- wrong PINs in a row
  locked_until timestamptz,
  created_at   timestamptz not null default now(),
  constraint lb_name_len check (char_length(name) between 1 and 18)
);

create table if not exists public.lb_sessions (
  token      uuid        primary key default gen_random_uuid(),
  player_id  uuid        not null references public.lb_players(id) on delete cascade,
  created_at timestamptz not null default now()
);

create table if not exists public.lb_runs (
  id         bigint generated always as identity primary key,
  player_id  uuid        not null references public.lb_players(id) on delete cascade,
  hood       text        not null,
  score      integer     not null,
  env        integer     not null,                 -- envelopes collected
  dist       integer     not null,                 -- metres run
  dur        integer     not null,                 -- seconds of running
  created_at timestamptz not null default now(),
  -- plausibility checks: the game computes score = dist + env*10, top speed 27 u/s → 13.5 m/s
  constraint lb_hood_hex  check (hood ~ '^#[0-9a-fA-F]{6}$'),
  constraint lb_nonneg    check (score >= 0 and env >= 0 and dist >= 0),
  constraint lb_dur_range check (dur between 1 and 7200),
  constraint lb_score_sum check (score = dist + env * 10),
  constraint lb_speed_cap check (dist <= dur * 14 + 20),
  constraint lb_env_cap   check (env <= dist + 10)
);
create index if not exists lb_runs_player_idx on public.lb_runs (player_id, score desc);
create index if not exists lb_runs_score_idx  on public.lb_runs (score desc);

-- Lock everything down; access goes through the security-definer functions and the view.
alter table public.lb_players  enable row level security;
alter table public.lb_sessions enable row level security;
alter table public.lb_runs     enable row level security;
revoke all on public.lb_players, public.lb_sessions, public.lb_runs from anon, authenticated;

-- Public leaderboard: each player's best run, under their current name.
drop view if exists public.leaderboard;
create view public.leaderboard as
select p.name, b.hood, b.score, b.env, b.dist, b.created_at
from public.lb_players p
join lateral (
  select r.hood, r.score, r.env, r.dist, r.created_at from public.lb_runs r
  where r.player_id = p.id order by r.score desc, r.created_at asc limit 1
) b on true;
revoke all on public.leaderboard from anon, authenticated;
grant select on public.leaderboard to anon, authenticated;

-- helpers --------------------------------------------------------------------------------------------------------
create or replace function public.lb_rank(p_score integer) returns integer
language sql stable security definer set search_path = public as $$
  select 1 + count(*)::int from public.leaderboard where score > p_score $$;

create or replace function public.lb_player(p_token uuid) returns public.lb_players
language sql stable security definer set search_path = public as $$
  select p.* from public.lb_sessions s join public.lb_players p on p.id = s.player_id where s.token = p_token $$;

create or replace function public.lb_profile(p public.lb_players) returns jsonb
language sql stable security definer set search_path = public as $$
  select jsonb_build_object('name', p.name,
    'best', (select max(score) from public.lb_runs where player_id = p.id),
    'rank', (select case when max(score) is null then null else public.lb_rank(max(score)) end
             from public.lb_runs where player_id = p.id)) $$;

-- Sign in, or create the player on first use. Errors: bad_email, bad_pin_format, wrong_pin, locked,
-- need_name, bad_name, name_taken. Returns {token, name, best, rank, created}.
create or replace function public.lb_login(p_email text, p_pin text, p_name text default null) returns jsonb
language plpgsql security definer set search_path = public, extensions as $$
declare
  e text := lower(btrim(coalesce(p_email, '')));
  nm text := public.lb_clean_name(coalesce(p_name, ''));
  p public.lb_players;
  t uuid;
begin
  if char_length(e) > 254 or e !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then raise exception 'bad_email'; end if;
  if coalesce(p_pin, '') !~ '^[0-9]{4,6}$' then raise exception 'bad_pin_format'; end if;
  select * into p from public.lb_players where email = e for update;
  if found then
    if p.locked_until is not null and p.locked_until > now() then raise exception 'locked'; end if;
    if p.pin_hash <> crypt(p_pin, p.pin_hash) then
      -- returned, not raised: raising would roll back the failure counter. 5 wrong PINs → locked 15 minutes.
      update public.lb_players
        set fails = case when p.fails + 1 >= 5 then 0 else p.fails + 1 end,
            locked_until = case when p.fails + 1 >= 5 then now() + interval '15 minutes' else null end
        where id = p.id;
      return jsonb_build_object('error', 'wrong_pin');
    end if;
    update public.lb_players set fails = 0, locked_until = null where id = p.id;
    insert into public.lb_sessions (player_id) values (p.id) returning token into t;
    return public.lb_profile(p) || jsonb_build_object('token', t, 'created', false);
  end if;
  if nm = '' then raise exception 'need_name'; end if;
  if char_length(nm) > 18 then raise exception 'bad_name'; end if;
  if exists (select 1 from public.lb_players where name_key = public.lb_name_key(nm)) then raise exception 'name_taken'; end if;
  insert into public.lb_players (email, pin_hash, name, name_key)
    values (e, crypt(p_pin, gen_salt('bf', 8)), nm, public.lb_name_key(nm)) returning * into p;
  insert into public.lb_sessions (player_id) values (p.id) returning token into t;
  return public.lb_profile(p) || jsonb_build_object('token', t, 'created', true);
end $$;

-- Change the signed-in player's display name. Errors: bad_session, bad_name, name_taken.
create or replace function public.lb_rename(p_token uuid, p_name text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare p public.lb_players := public.lb_player(p_token); nm text := public.lb_clean_name(coalesce(p_name, ''));
begin
  if p.id is null then raise exception 'bad_session'; end if;
  if nm = '' or char_length(nm) > 18 then raise exception 'bad_name'; end if;
  if exists (select 1 from public.lb_players where name_key = public.lb_name_key(nm) and id <> p.id) then raise exception 'name_taken'; end if;
  update public.lb_players set name = nm, name_key = public.lb_name_key(nm) where id = p.id returning * into p;
  return public.lb_profile(p);
end $$;

-- Is a display name free for me? 'free' | 'mine' | 'taken' (token may be null when not signed in)
create or replace function public.lb_name_status(p_name text, p_token uuid default null) returns text
language sql stable security definer set search_path = public as $$
  select case when o is null then 'free' when o = (public.lb_player(p_token)).id then 'mine' else 'taken' end
  from (select (select id from public.lb_players where name_key = public.lb_name_key(p_name)) as o) t $$;

-- Who am I (for a stored token)? Errors: bad_session.
create or replace function public.lb_me(p_token uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare p public.lb_players := public.lb_player(p_token);
begin
  if p.id is null then raise exception 'bad_session'; end if;
  return public.lb_profile(p);
end $$;

-- Record a finished run. Errors: bad_session, too_fast, or a check-constraint violation.
-- Returns {run_rank (this run), name, best, rank (of the player's best)}.
create or replace function public.lb_submit(p_token uuid, p_hood text, p_score integer, p_env integer, p_dist integer, p_dur integer)
returns jsonb language plpgsql security definer set search_path = public as $$
declare p public.lb_players := public.lb_player(p_token);
begin
  if p.id is null then raise exception 'bad_session'; end if;
  if exists (select 1 from public.lb_runs where player_id = p.id and created_at > now() - interval '8 seconds') then
    raise exception 'too_fast';
  end if;
  insert into public.lb_runs (player_id, hood, score, env, dist, dur) values (p.id, p_hood, p_score, p_env, p_dist, p_dur);
  return jsonb_build_object('run_rank', public.lb_rank(p_score)) || public.lb_profile(p);
end $$;

-- Only the lb_login / lb_rename / lb_name_status / lb_me / lb_submit entry points are callable from the web.
revoke all on function public.lb_rank(integer), public.lb_player(uuid), public.lb_profile(public.lb_players) from public, anon, authenticated;
revoke all on function public.lb_login(text, text, text), public.lb_rename(uuid, text), public.lb_name_status(text, uuid),
  public.lb_me(uuid), public.lb_submit(uuid, text, integer, integer, integer, integer) from public;
grant execute on function public.lb_login(text, text, text), public.lb_rename(uuid, text), public.lb_name_status(text, uuid),
  public.lb_me(uuid), public.lb_submit(uuid, text, integer, integer, integer, integer) to anon, authenticated;
