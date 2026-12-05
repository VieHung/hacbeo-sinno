-- Local check of schema.sql on plain Postgres with fake Supabase roles. See tools/sqltest.sh.
-- Each step echoes what should happen. "back-date" steps run as the owner to fake time passing.
\set QUIET on
\pset footer off
set role anon;
\echo '1 expect created=true: A signs up as "Hạc Xanh"'
select (r->>'token') as ta, r->>'created' as created, r->>'name' as name from (select public.lb_login('  A@X.com ', '1234', ' Hạc   Xanh ') r) t \gset
\echo :created :name
\echo '2 expect name_taken: B signs up as " hạc  XANH"'
select public.lb_login('b@x.com', '5678', ' hạc  XANH');
\echo '3 expect need_name: B signs up without a name'
select public.lb_login('b@x.com', '5678');
\echo '4 expect ok: B signs up as "Cò Deadline"'
select (public.lb_login('b@x.com', '5678', 'Cò Deadline'))->>'token' as tb \gset
\echo '5 expect bad_email / bad_pin_format'
select public.lb_login('not-an-email', '1234', 'X');
select public.lb_login('c@x.com', '12', 'X');

\echo '6 expect run_rank 1: A starts a run, 20 s pass, submits 150 (100 m in 18 s, 5 envelopes)'
select public.lb_start() as ra1 \gset
reset role; update public.lb_starts set started_at = now() - interval '20 seconds' where id = :'ra1'; set role anon;
select public.lb_submit(:'ta', :'ra1', '#3a3f8f', 150, 5, 100, 18);
\echo '7 expect bad_run: the same run id again'
select public.lb_submit(:'ta', :'ra1', '#3a3f8f', 150, 5, 100, 18);
\echo '8 expect too_fast: A, fresh run, within 8 s of the last save'
select public.lb_start() as ra2 \gset
reset role; update public.lb_starts set started_at = now() - interval '60 seconds' where id = :'ra2'; set role anon;
select public.lb_submit(:'ta', :'ra2', '#3a3f8f', 300, 10, 200, 40);
\echo '9 expect bad_session; bad_run (unknown id); bad_run (null id)'
select public.lb_submit('00000000-0000-0000-0000-000000000000', :'ra2', '#3a3f8f', 50, 0, 50, 10);
select public.lb_submit(:'tb', '00000000-0000-0000-0000-000000000000', '#3a3f8f', 50, 0, 50, 10);
select public.lb_submit(:'tb', null, '#3a3f8f', 50, 0, 50, 10);

\echo '10 cheats on a real 40 s run of B — expect: too_long, implausible x3, too_long, implausible, ok, too_long, then lb_score_sum violation'
select public.lb_start() as rb1 \gset
reset role; update public.lb_starts set started_at = now() - interval '40 seconds' where id = :'rb1'; set role anon;
\echo '   claims 2 h of running (the old hole: 1.1 million points with no waiting) — too_long'
select public.lb_submit(:'tb', :'rb1', '#d8392f', 1109120, 100830, 100820, 7200);
\echo '   claims 300 s on a 40 s clock'
select public.lb_submit(:'tb', :'rb1', '#d8392f', 3000, 0, 3000, 300);
\echo '   2000 m in 40 s (max ≈ 291)'
select public.lb_submit(:'tb', :'rb1', '#d8392f', 2000, 0, 2000, 40);
\echo '   200 envelopes over 200 m (max 130)'
select public.lb_submit(:'tb', :'rb1', '#d8392f', 2200, 200, 200, 40);
\echo '   2026-12-05 "vapco": 39230 m, 28995 envelopes in 2936 s on a real ~50 min clock — expect too_long'
reset role; update public.lb_starts set started_at = now() - interval '3000 seconds' where id = :'rb1'; set role anon;
select public.lb_submit(:'tb', :'rb1', '#d8392f', 329180, 28995, 39230, 2936);
reset role; update public.lb_starts set started_at = now() - interval '920 seconds' where id = :'rb1'; set role anon;
\echo '   vapco-style 74 envelopes per 100 m on a full 15 min run (11750 m) — expect implausible'
select public.lb_submit(:'tb', :'rb1', '#d8392f', 98700, 8695, 11750, 900);
\echo '   a perfect 15 min run: 11750 m, 45 envelopes per 100 m — expect ok, so roll it back'
begin; select public.lb_submit(:'tb', :'rb1', '#d8392f', 64620, 5287, 11750, 900) ->> 'run_rank' as perfect_ok; rollback;
\echo '   901 s of running — expect too_long'
select public.lb_submit(:'tb', :'rb1', '#d8392f', 1100, 10, 1000, 901);
reset role; update public.lb_starts set started_at = now() - interval '40 seconds' where id = :'rb1'; set role anon;
select public.lb_submit(:'tb', :'rb1', '#d8392f', 99999, 0, 200, 40);
\echo '11 expect run_rank 1 for B with 300 on the same run (errors above rolled back, so the run id is still good)'
select public.lb_submit(:'tb', :'rb1', '#d8392f', 300, 10, 200, 40);
\echo '12 expect run_expired: a run started 2 h 10 min ago'
select public.lb_start() as rb2 \gset
reset role;
update public.lb_starts set started_at = now() - interval '130 minutes' where id = :'rb2';
update public.lb_runs set created_at = created_at - interval '1 minute';
set role anon;
select public.lb_submit(:'tb', :'rb2', '#d8392f', 300, 10, 200, 40);
\echo '13 expect function does not exist: the old 6-argument submit is gone'
select public.lb_submit(:'tb', '#d8392f', 300, 10, 200, 40);
\echo '14 expect lb_start sweeps starts older than 3 h: 1 stale row before, 0 after'
reset role; update public.lb_starts set started_at = now() - interval '4 hours' where id = :'rb2';
select count(*) as stale_before from public.lb_starts where started_at < now() - interval '3 hours';
set role anon; select public.lb_start() is not null as started; reset role;
select count(*) as stale_after from public.lb_starts where started_at < now() - interval '3 hours';
set role anon;

\echo '15 expect A on another device: created=false, name "Hạc Xanh", best 150, rank 2'
select public.lb_login('a@x.com', '1234');
\echo '16 expect 5 x wrong_pin then locked, and the right PIN is locked too'
select public.lb_login('a@x.com', '0000') ->> 'error' as e1;
select public.lb_login('a@x.com', '0000') ->> 'error' as e2;
select public.lb_login('a@x.com', '0000') ->> 'error' as e3;
select public.lb_login('a@x.com', '0000') ->> 'error' as e4;
select public.lb_login('a@x.com', '0000') ->> 'error' as e5;
select public.lb_login('a@x.com', '1234');
\echo '17 expect name_taken, then ok rename to "Cò Bay"'
select public.lb_rename(:'tb', 'HẠC xanh');
select public.lb_rename(:'tb', 'Cò Bay');
\echo '18 expect: taken | mine | free'
select public.lb_name_status('hạc xanh', :'tb') a, public.lb_name_status('cò bay', :'tb') b, public.lb_name_status('Hạc Mới') c;
\echo '19 expect leaderboard: Cò Bay 300, Hạc Xanh 150 (no emails, no ids)'
select * from public.leaderboard order by score desc;
\echo '20 expect lb_me for A; and a fresh player has best/rank null'
select public.lb_login('new@x.com', '4321', 'Hạc Mới');
select public.lb_me(:'ta');
\echo '21 expect permission denied x7 (players, runs, sessions, starts, 3 internal helpers)'
select count(*) from public.lb_players;
select count(*) from public.lb_runs;
select count(*) from public.lb_sessions;
select count(*) from public.lb_starts;
select public.lb_rank(1);
select public.lb_max_dist(10);
select public.lb_max_env(10);

\echo '22 ban B (owner) → leaderboard shows only Hạc Xanh 150; B still saves runs and A is now rank 1'
reset role; update public.lb_players set banned = true where email = 'b@x.com'; set role anon;
select * from public.leaderboard order by score desc;
select public.lb_start() as rb3 \gset
reset role; update public.lb_starts set started_at = now() - interval '40 seconds' where id = :'rb3'; set role anon;
select public.lb_submit(:'tb', :'rb3', '#d8392f', 250, 5, 200, 40) ->> 'best' as b_best_still_300;
select public.lb_me(:'ta') ->> 'rank' as a_rank;
reset role; update public.lb_players set banned = false where email = 'b@x.com';

\echo '23 (owner) players: email stored lower-case, PIN hashed, A locked; runs carry the server clock'
select email, name, left(pin_hash, 7) as hash, fails, locked_until is not null as locked, banned from public.lb_players order by email;
select p.name, r.score, r.dur, r.secs from public.lb_runs r join public.lb_players p on p.id = r.player_id order by r.id;
\echo '24 (owner) the physics bounds: max metres at 10 / 100 / 600 s (59 / 950 / 7700); max envelopes over 200 m (130)'
select round(public.lb_max_dist(10), 1) d10, public.lb_max_dist(100) d100, public.lb_max_dist(600) d600, public.lb_max_env(200) e200;
\echo '25 (owner) admin.sql queries run'
\i supabase/admin.sql
