-- Hạc béo chạy — admin queries. Run them one at a time in the Supabase dashboard (SQL Editor), which has full access.
-- None of this is reachable from the game's public key.

-- 1. Leaderboard with emails (same order and ranks as the public page; banned players listed too, flagged).
select rank() over (partition by p.banned order by b.score desc) as hang,
       p.banned, p.name as ten, p.email, b.score as diem, b.env as phong_bi, b.dist as met,
       b.dur as giay_game, b.secs as giay_server,
       b.created_at at time zone 'Asia/Ho_Chi_Minh' as luc_dat
from public.lb_players p
join lateral (
  select r.* from public.lb_runs r where r.player_id = p.id order by r.score desc, r.created_at asc limit 1
) b on true
order by p.banned, b.score desc, b.created_at asc;

-- 2. Runs worth a look before handing out prizes, most suspicious first.
--    pct_max_dist: share of the most metres the game's physics allow in that many seconds (≈ 85–95 % is a strong
--    runner who rarely got slowed; 100 % means never slowed down at all).
--    env_per_100m: envelopes per 100 m (real players 19–34; a perfect player ~45; the server caps at 50).
--    secs null: submitted before the server clocked runs (no timing proof).
select p.name, p.email, r.score, r.dist, r.env, r.dur, r.secs,
       round(100 * r.dist / nullif(public.lb_max_dist(r.dur + 0.5), 0)) as pct_max_dist,
       round(100.0 * r.env / nullif(r.dist, 0), 1)                     as env_per_100m,
       r.created_at at time zone 'Asia/Ho_Chi_Minh'                    as luc,
       r.id as run_id
from public.lb_runs r join public.lb_players p on p.id = r.player_id
order by (r.secs is null) desc,   -- worst of: distance vs the speed curve, envelopes vs a perfect player (45 per 100 m)
         greatest(r.dist / nullif(public.lb_max_dist(r.dur + 0.5), 0), r.env / nullif(0.45 * r.dist, 0)) desc nulls last, r.score desc
limit 50;

-- 3. All runs of one player.
select r.id, r.score, r.dist, r.env, r.dur, r.secs, r.created_at at time zone 'Asia/Ho_Chi_Minh' as luc
from public.lb_runs r join public.lb_players p on p.id = r.player_id
where p.name ilike 'Tên người chơi'
order by r.score desc;

-- 4. Ban / unban (a banned player can still play and sees their own rank, but is hidden from the public board).
update public.lb_players set banned = true  where name ilike 'Tên người chơi';
update public.lb_players set banned = false where name ilike 'Tên người chơi';

-- 5. Remove one bad run only (run_id from query 2 or 3); the player falls back to their next best run.
delete from public.lb_runs where id = 0;
