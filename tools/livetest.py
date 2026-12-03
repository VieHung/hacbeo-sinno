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
print('4 submit            ', *rpc('lb_submit', {'p_token': tok, 'p_hood': '#3a3f8f', 'p_score': 260, 'p_env': 6, 'p_dist': 200, 'p_dur': 20}))
print('5 too fast          ', *rpc('lb_submit', {'p_token': tok, 'p_hood': '#3a3f8f', 'p_score': 260, 'p_env': 6, 'p_dist': 200, 'p_dur': 20}))
print('6 cheat (rejected)  ', *rpc('lb_submit', {'p_token': tok, 'p_hood': '#3a3f8f', 'p_score': 99999, 'p_env': 0, 'p_dist': 200, 'p_dur': 20}))
print('7 me                ', *rpc('lb_me', {'p_token': tok}))
print('8 leaderboard       ', *call('GET', '/rest/v1/leaderboard?select=name,score,env,dist&order=score.desc'))
for t in ['lb_players', 'lb_runs', 'lb_sessions']:
    print('9 raw table blocked ', t, *call('GET', f'/rest/v1/{t}?select=*'))
print('10 helper blocked   ', *rpc('lb_rank', {'p_score': 1}))
