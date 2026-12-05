// Leaderboard client (Supabase REST + RPC). Shared by the game (index.html) and the dashboard (leaderboard.html).
// The anon key is meant to be public: everything it can do is defined in supabase/schema.sql
// (sign in with email + PIN, submit runs, rename, read the leaderboard view — nothing else).
export const LB_URL = 'https://qxzppetusdvrefmmnmxf.supabase.co';   // e.g. https://abcdefgh.supabase.co
export const LB_KEY = 'sb_publishable_p7FnVVzWn8DPDUFJlnrtpg_dUQlgLX_';   // the project's "anon public" / publishable key

export const enabled = () => !!(LB_URL && LB_KEY);
const headers = (extra = {}) => ({ apikey: LB_KEY, Authorization: 'Bearer ' + LB_KEY, ...extra });

// Session = {token, email, name}; the PIN is never stored.
const SKEY = 'hacbeo-lb';
let mem = null;
export function session() {
  try { return JSON.parse(localStorage.getItem(SKEY)) || null; } catch { return mem; }
}
function setSession(s) {
  mem = s;
  try { s ? localStorage.setItem(SKEY, JSON.stringify(s)) : localStorage.removeItem(SKEY); } catch {}
}
export const signOut = () => setSession(null);

class LbError extends Error { constructor(code, detail, status) { super(code + (detail ? ': ' + detail : '')); this.code = code; this.status = status; } }

// POST /rpc/<fn>; server errors come back as {message: '<code>'} → LbError(code)
async function rpc(fn, args) {
  const r = await fetch(`${LB_URL}/rest/v1/rpc/${fn}`, {
    method: 'POST', headers: headers({ 'Content-Type': 'application/json' }), body: JSON.stringify(args),
  });
  const t = await r.text();
  let j = null; try { j = JSON.parse(t); } catch {}
  if (!r.ok) {
    const m = (j && j.message) || '';
    throw new LbError(/^[a-z_]+$/.test(m) ? m : (r.status >= 500 || !r.status ? 'network' : 'rejected'), t, r.status);
  }
  if (j && typeof j === 'object' && j.error) throw new LbError(j.error);
  return j;
}
// a stale/unknown token signs the player out locally
async function withToken(fn, args) {
  const s = session();
  if (!s) throw new LbError('no_session');
  try { return await rpc(fn, { p_token: s.token, ...args }); }
  catch (e) { if (e.code === 'bad_session') signOut(); throw e; }
}

// Sign in, or create the player on first use (name needed then). Resolves {name, best, rank, created}.
// Error codes: bad_email, bad_pin_format, wrong_pin, locked, need_name, bad_name, name_taken, network.
export async function login(email, pin, name) {
  const r = await rpc('lb_login', { p_email: email, p_pin: pin, p_name: name || null });
  setSession({ token: r.token, email: email.trim().toLowerCase(), name: r.name });
  return r;
}
export async function me() {
  const r = await withToken('lb_me', {});
  setSession({ ...session(), name: r.name });
  return r;
}
export async function rename(name) {
  const r = await withToken('lb_rename', { p_name: name });
  setSession({ ...session(), name: r.name });
  return r;
}
// 'free' | 'mine' | 'taken'
export const nameStatus = name => rpc('lb_name_status', { p_name: name, p_token: session()?.token || null });
// A run begins: the server starts its clock and returns the run id that submit() must carry. No sign-in needed.
// Until supabase/schema.sql's anti-cheat part is applied the server has no lb_start (404): runs then go through the
// old submit. Applying it drops that old submit, so this path closes by itself. Safe to delete once applied.
export const start = () => rpc('lb_start', {}).catch(e => { if (e.status === 404) return LEGACY; throw e; });
const LEGACY = 'legacy';
// run = {run (id from start), hood, score, env, dist, dur} → {run_rank, rank, best, name}.
// Error codes: no_session, bad_session, bad_run, run_expired, too_fast, implausible, rejected.
export const submit = run => withToken('lb_submit', {
  ...(run.run === LEGACY ? {} : { p_run: run.run }), p_hood: run.hood, p_score: run.score, p_env: run.env, p_dist: run.dist, p_dur: run.dur,
});

export async function top(n = 20) {
  const r = await fetch(`${LB_URL}/rest/v1/leaderboard?select=name,hood,score,env,dist,created_at&order=score.desc,created_at.asc&limit=${n}`,
    { headers: headers({ Prefer: 'count=exact' }) });
  if (!r.ok) throw new Error(`top ${r.status}`);
  const total = parseInt((r.headers.get('content-range') || '').split('/')[1], 10);
  return { rows: await r.json(), players: Number.isFinite(total) ? total : null };
}
