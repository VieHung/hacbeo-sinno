// Leaderboard client (Supabase REST). Shared by the game (index.html) and the dashboard (leaderboard.html).
// The anon key is meant to be public: what it may do is decided by the row-level security in supabase/schema.sql
// (insert runs, read the best-per-player view — nothing else).
export const LB_URL = '';   // e.g. https://abcdefgh.supabase.co
export const LB_KEY = '';   // the project's "anon public" / publishable key

export const enabled = () => !!(LB_URL && LB_KEY);
const headers = (extra = {}) => ({ apikey: LB_KEY, Authorization: 'Bearer ' + LB_KEY, ...extra });

let memId = null;
export function clientId() {
  try {
    let id = localStorage.getItem('hacbeo-cid');
    if (!id) { id = crypto.randomUUID(); localStorage.setItem('hacbeo-cid', id); }
    return id;
  } catch { return memId ||= crypto.randomUUID(); }
}

// run = {name, hood, score, env, dist, dur}
export async function submit(run) {
  const r = await fetch(`${LB_URL}/rest/v1/scores`, {
    method: 'POST',
    headers: headers({ 'Content-Type': 'application/json', Prefer: 'return=minimal' }),
    body: JSON.stringify({ client_id: clientId(), ...run }),
  });
  if (!r.ok) throw new Error(`submit ${r.status}: ${await r.text()}`);
}

// 1 + number of players whose best is higher than this score
export async function rankOf(score) {
  const r = await fetch(`${LB_URL}/rest/v1/leaderboard?select=score&score=gt.${Math.floor(score)}`, {
    method: 'HEAD', headers: headers({ Prefer: 'count=exact' }),
  });
  if (!r.ok) throw new Error(`rank ${r.status}`);
  return (parseInt((r.headers.get('content-range') || '').split('/')[1], 10) || 0) + 1;
}

export async function top(n = 20) {
  const r = await fetch(`${LB_URL}/rest/v1/leaderboard?select=name,hood,score,env,dist,created_at&order=score.desc,created_at.asc&limit=${n}`,
    { headers: headers({ Prefer: 'count=exact' }) });
  if (!r.ok) throw new Error(`top ${r.status}`);
  const total = parseInt((r.headers.get('content-range') || '').split('/')[1], 10);
  return { rows: await r.json(), players: Number.isFinite(total) ? total : null };
}
