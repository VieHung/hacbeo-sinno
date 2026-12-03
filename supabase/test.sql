-- Local check of schema.sql on plain Postgres with fake Supabase roles. See tools/sqltest.sh.
-- Each step echoes what should happen.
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
\echo '6 expect run_rank 1: A submits 150'
select public.lb_submit(:'ta', '#3a3f8f', 150, 5, 100, 10);
\echo '7 expect too_fast: A again within 8 s'
select public.lb_submit(:'ta', '#3a3f8f', 500, 10, 400, 40);
\echo '8 expect bad_session'
select public.lb_submit('00000000-0000-0000-0000-000000000000', '#3a3f8f', 50, 0, 50, 10);
\echo '9 expect lb_score_sum violation; then lb_speed_cap violation'
select public.lb_submit(:'tb', '#d8392f', 99999, 0, 200, 20);
select public.lb_submit(:'tb', '#d8392f', 2000, 0, 2000, 10);
\echo '10 expect run_rank 1 for B with 300'
select public.lb_submit(:'tb', '#d8392f', 300, 10, 200, 20);
\echo '11 expect A on another device: created=false, name "Hạc Xanh", best 150, rank 2'
select public.lb_login('a@x.com', '1234');
\echo '12 expect 5 x wrong_pin then locked, and the right PIN is locked too'
select public.lb_login('a@x.com', '0000') ->> 'error' as e1;
select public.lb_login('a@x.com', '0000') ->> 'error' as e2;
select public.lb_login('a@x.com', '0000') ->> 'error' as e3;
select public.lb_login('a@x.com', '0000') ->> 'error' as e4;
select public.lb_login('a@x.com', '0000') ->> 'error' as e5;
select public.lb_login('a@x.com', '1234');
\echo '13 expect name_taken, then ok rename to "Cò Bay"'
select public.lb_rename(:'tb', 'HẠC xanh');
select public.lb_rename(:'tb', 'Cò Bay');
\echo '14 expect: taken | mine | free'
select public.lb_name_status('hạc xanh', :'tb') a, public.lb_name_status('cò bay', :'tb') b, public.lb_name_status('Hạc Mới') c;
\echo '15 expect leaderboard: Cò Bay 300, Hạc Xanh 150 (no emails, no ids)'
select * from public.leaderboard order by score desc;
\echo '16 expect lb_me for A; and a fresh player has best/rank null'
select public.lb_login('new@x.com', '4321', 'Hạc Mới');
select public.lb_me(:'ta');
\echo '17 expect permission denied x4 (players, runs, sessions, internal helper)'
select count(*) from public.lb_players;
select count(*) from public.lb_runs;
select count(*) from public.lb_sessions;
select public.lb_rank(1);
reset role;
\echo '18 (owner) players: email stored lower-case, PIN hashed, A locked'
select email, name, left(pin_hash, 7) as hash, fails, locked_until is not null as locked from public.lb_players order by email;
