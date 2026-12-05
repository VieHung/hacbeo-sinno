# Smoke test against the REAL Supabase project configured in lb.js. Creates the test player
# hacbeo-test@example.com ("Hạc thử nghiệm"); remove it afterwards in the SQL editor with:
#   delete from public.lb_players where email like 'hacbeo-test%@example.com';
import json, re, os, urllib.request, urllib.error
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lb.js')).read()
U = re.search(r"LB_URL = '([^']+)'", src).group(1); K = re.search(r"LB_KEY = '([^']+)'", src).group(1)
def call(method, path, body=None):
    req = urllib.request.Request(U + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={'apikey': K, 'Authorization': 'Bearer ' + K, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, json.loads(r.read() or 'null')
    except urllib.error.HTTPError as e:
        t = e.read().decode()
        try: return e.code, json.loads(t).get('message')
        except Exception: return e.code, t[:120]
rpc = lambda fn, a: call('POST', f'/rest/v1/rpc/{fn}', a)
hide = lambda r: {k: ('…' if k == 'token' else v) for k, v in r.items()} if isinstance(r, dict) else r
s, r = rpc('lb_login', {'p_email': 'hacbeo-test@example.com', 'p_pin': '2468', 'p_name': 'Hạc thử nghiệm'})
print('1 login/create      ', s, hide(r)); tok = r['token']
print('2 wrong PIN         ', *rpc('lb_login', {'p_email': 'hacbeo-test@example.com', 'p_pin': '0000'}))
print('3 name taken        ', *rpc('lb_login', {'p_email': 'hacbeo-test2@example.com', 'p_pin': '1357', 'p_name': 'hạc THỬ   nghiệm'}))
import time
s, run = rpc('lb_start', {}); print('4 start run         ', s, 'run id' if s == 200 else run)
sub = lambda **k: rpc('lb_submit', {'p_token': tok, 'p_run': run, 'p_hood': '#3a3f8f', **k})
print('5 cheat: 2 h claimed', *sub(p_score=1109120, p_env=100830, p_dist=100820, p_dur=7200))
print('6 cheat: too far    ', *sub(p_score=2000, p_env=0, p_dist=2000, p_dur=2))
time.sleep(12)   # a real 12 s run: at most ~74 m
print('7 submit (10 s run) ', *sub(p_score=110, p_env=6, p_dist=50, p_dur=10))
print('8 same run again    ', *sub(p_score=110, p_env=6, p_dist=50, p_dur=10))
print('9 old API gone      ', *rpc('lb_submit', {'p_token': tok, 'p_hood': '#3a3f8f', 'p_score': 260, 'p_env': 6, 'p_dist': 200, 'p_dur': 20}))
print('10 me               ', *rpc('lb_me', {'p_token': tok}))
print('11 leaderboard      ', *call('GET', '/rest/v1/leaderboard?select=name,score,env,dist&order=score.desc'))
for t in ['lb_players', 'lb_runs', 'lb_sessions', 'lb_starts']:
    print('12 raw table blocked', t, *call('GET', f'/rest/v1/{t}?select=*'))
print('13 helper blocked   ', *rpc('lb_rank', {'p_score': 1}))
