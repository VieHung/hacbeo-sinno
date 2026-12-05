# Leaderboard UI flow against a mocked Supabase API (mirrors supabase/schema.sql). Serve this folder on :8766 first.
# Covers: name hints, sign-up in the customize tab, auto-save of a run, "second device" sign-in from the
# game-over card (wrong PIN, then right PIN → same name + run saved), rename, and the live dashboard.
import asyncio, json, os, re, uuid, datetime
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.shots') + '/'
MOCK = 'https://mock-sb.test'
now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()
key = lambda n: ' '.join(n.split()).lower()
players, sessions, runs, starts = {}, {}, [], set()           # email → {id,pin,name}, token → id, [{pid,hood,score,env,dist,created_at}]
def add_player(email, pin, name):
    pid = str(uuid.uuid4()); players[email] = dict(id=pid, pin=pin, name=name); return pid
for e, n, h, sc, env, dist in [('a@x.com', 'Hạc Navy', '#3a3f8f', 1840, 96, 880), ('b@x.com', 'Cò Deadline', '#d8392f', 1210, 51, 700),
                               ('c@x.com', 'Bé Ngọc', '#16807d', 640, 20, 440)]:
    runs.append(dict(pid=add_player(e, '1111', n), hood=h, score=sc, env=env, dist=dist, created_at=now()))
by_id = lambda pid: next(p for p in players.values() if p['id'] == pid)
def board():
    best = {}
    for r in runs:
        if r['pid'] not in best or r['score'] > best[r['pid']]['score']: best[r['pid']] = r
    return sorted((dict(name=by_id(r['pid'])['name'], **{k: r[k] for k in ('hood', 'score', 'env', 'dist', 'created_at')}) for r in best.values()),
                  key=lambda r: -r['score'])
rank = lambda s: 1 + sum(1 for r in board() if r['score'] > s)
def profile(p):
    b = max((r['score'] for r in runs if r['pid'] == p['id']), default=None)
    return dict(name=p['name'], best=b, rank=None if b is None else rank(b))
class E(Exception): pass
class NotFound(Exception): pass
LEGACY = os.environ.get('LEGACY') == '1'   # LEGACY=1: server without lb_start (schema before anti-cheat)
def rpc(fn, a):
    if fn == 'lb_login':
        e = a['p_email'].strip().lower()
        if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', e): raise E('bad_email')
        if not re.match(r'^[0-9]{4,6}$', a['p_pin'] or ''): raise E('bad_pin_format')
        created = e not in players
        if not created:
            p = players[e]
            if p['pin'] != a['p_pin']: return {'error': 'wrong_pin'}
        else:
            nm = ' '.join((a.get('p_name') or '').split())
            if not nm: raise E('need_name')
            if any(key(q['name']) == key(nm) for q in players.values()): raise E('name_taken')
            add_player(e, a['p_pin'], nm); p = players[e]
        t = str(uuid.uuid4()); sessions[t] = p['id']
        return {**profile(p), 'token': t, 'created': created}
    if fn == 'lb_name_status':
        o = next((q['id'] for q in players.values() if key(q['name']) == key(a['p_name'])), None)
        return 'free' if o is None else 'mine' if o == sessions.get(a.get('p_token')) else 'taken'
    if fn == 'lb_start':
        if LEGACY: raise NotFound()
        r = str(uuid.uuid4()); starts.add(r); return r
    pid = sessions.get(a.get('p_token'))
    if not pid: raise E('bad_session')
    p = by_id(pid)
    if fn == 'lb_me': return profile(p)
    if fn == 'lb_rename':
        nm = ' '.join(a['p_name'].split())
        if any(key(q['name']) == key(nm) and q['id'] != pid for q in players.values()): raise E('name_taken')
        p['name'] = nm; return profile(p)
    if fn == 'lb_submit':
        if LEGACY: assert 'p_run' not in a
        elif a.get('p_run') not in starts: raise E('bad_run')
        starts.discard(a.get('p_run'))
        assert a['p_score'] == a['p_dist'] + a['p_env'] * 10
        runs.append(dict(pid=pid, hood=a['p_hood'], score=a['p_score'], env=a['p_env'], dist=a['p_dist'], created_at=now()))
        return {'run_rank': rank(a['p_score']), **profile(p)}
    raise E('unknown')
calls = []
CORS = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*',
        'access-control-expose-headers': 'content-range'}
async def handle(route):
    req = route.request; u = urlparse(req.url); q = parse_qs(u.query)
    if req.method == 'OPTIONS': return await route.fulfill(status=204, headers=CORS)
    assert req.headers.get('apikey') == 'test-key'
    if u.path.startswith('/rest/v1/rpc/'):
        fn = u.path.rsplit('/', 1)[1]; a = json.loads(req.post_data or '{}'); calls.append(fn)
        try: return await route.fulfill(status=200, headers={**CORS, 'content-type': 'application/json'}, body=json.dumps(rpc(fn, a)))
        except NotFound: return await route.fulfill(status=404, headers={**CORS, 'content-type': 'application/json'}, body=json.dumps({'code': 'PGRST202', 'message': 'Could not find the function public.lb_start without parameters in the schema cache'}))
        except E as e: return await route.fulfill(status=400, headers={**CORS, 'content-type': 'application/json'}, body=json.dumps({'code': 'P0001', 'message': str(e)}))
    if u.path == '/rest/v1/leaderboard':
        b = board(); lim = int(q.get('limit', ['1000'])[0])
        return await route.fulfill(status=200, headers={**CORS, 'content-type': 'application/json', 'content-range': f'0-{max(0, min(lim, len(b)) - 1)}/{len(b)}'},
                                   body=json.dumps(b[:lim]))
    await route.fulfill(status=404, headers=CORS)
async def fake_lb(route):
    src = open(os.path.join(os.path.dirname(__file__), '..', 'lb.js')).read()
    src = re.sub(r"LB_URL = '[^']*'", f"LB_URL = '{MOCK}'", src); src = re.sub(r"LB_KEY = '[^']*'", "LB_KEY = 'test-key'", src)
    await route.fulfill(status=200, headers={'content-type': 'text/javascript'}, body=src)
async def device(b, errs):
    ctx = await b.new_context(viewport={'width': 1280, 'height': 760})
    await ctx.route('**/lb.js', fake_lb); await ctx.route(MOCK + '/**', handle)
    pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto('http://localhost:8766/index.html'); await pg.wait_for_function("window.__g", timeout=60000)
    return ctx, pg
async def play_and_crash(pg):
    await pg.click('#tRun'); await pg.wait_for_timeout(400); note = await pg.text_content('#lbNote')
    await pg.click('#go'); await pg.wait_for_function("__g.G.state==='run'", timeout=30000)
    await pg.wait_for_function("__g.G.dist>30", timeout=60000)
    await pg.evaluate("__g.G.state='crash';__g.G.crashT=0;__g.G.why='test'")
    await pg.wait_for_selector('#over:not([hidden])', timeout=20000)
    return note
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        errs, R = [], {}
        # ---- device 1: hints + sign-up in the customize tab, then an auto-saved run
        ctx1, pg = await device(b, errs)
        await pg.click('#tCustom'); hints = {}
        for nm in ['Hạc béo', '  hạc   NAVY ', 'Hạc Test']:
            await pg.fill('#name', nm); await pg.wait_for_timeout(900); hints[nm] = await pg.text_content('#nameHint')
        R['hints'] = hints
        await pg.fill('#acctE', 'Test@X.com'); await pg.fill('#acctP', '2468'); await pg.click('#acctForm button[type=submit]')
        await pg.wait_for_selector('#acctOn:not([hidden])', timeout=10000)
        R['signup'] = [await pg.text_content('#acctMsg'), await pg.text_content('#acctName'), await pg.text_content('#acctInfo')]
        await pg.wait_for_timeout(300); await pg.screenshot(path=OUT + 'lb_custom.png')
        R['ready_note_signed_in'] = await play_and_crash(pg)
        await pg.wait_for_function("document.getElementById('lbMsg').textContent.includes('hạng #')", timeout=20000)
        R['device1_over'] = await pg.text_content('#lbMsg'); await pg.screenshot(path=OUT + 'lb_over.png')
        await ctx1.close()
        # ---- device 2: not signed in, default name → form on game over; wrong PIN then right PIN
        ctx2, pg = await device(b, errs)
        R['ready_note_signed_out'] = await play_and_crash(pg)
        await pg.wait_for_selector('#lbForm:not([hidden])', timeout=10000); R['device2_ask'] = await pg.text_content('#lbMsg')
        await pg.fill('#lbE', 'test@x.com'); await pg.fill('#lbP', '0000'); await pg.click('#lbForm button[type=submit]')
        await pg.wait_for_function("document.getElementById('lbMsg').textContent.includes('Sai PIN')", timeout=10000)
        R['device2_wrong'] = await pg.text_content('#lbMsg'); await pg.screenshot(path=OUT + 'lb_device2_form.png')
        await pg.fill('#lbP', '2468'); await pg.click('#lbForm button[type=submit]')
        await pg.wait_for_function("document.getElementById('lbMsg').textContent.includes('hạng #')", timeout=20000)
        R['device2_over'] = await pg.text_content('#lbMsg'); R['device2_name'] = await pg.evaluate("__g.cfg.name")
        # rename while signed in, from the customize tab (blur commits)
        await pg.click('#back2'); await pg.wait_for_timeout(300)
        await pg.fill('#name', 'Hạc Test 2'); await pg.press('#name', 'Tab'); await pg.wait_for_timeout(800)
        R['rename'] = [await pg.text_content('#nameHint'), await pg.text_content('#acctName')]
        await ctx2.close()
        # ---- dashboard
        ctx3 = await b.new_context(viewport={'width': 1280, 'height': 760})
        await ctx3.route('**/lb.js', fake_lb); await ctx3.route(MOCK + '/**', handle)
        d = await ctx3.new_page(); d.on('pageerror', lambda e: errs.append(str(e)))
        await d.goto('http://localhost:8766/leaderboard.html'); await d.wait_for_selector('#list li')
        R['dashboard'] = await d.evaluate("[...document.querySelectorAll('#list li')].map(li=>li.querySelector('.nm').textContent+' '+li.querySelector('.sc').firstChild.textContent)")
        await d.screenshot(path=OUT + 'lb_dash.png', full_page=True)
        R['players'] = {e: v['name'] for e, v in players.items()}; R['rpc_calls'] = calls
        print(json.dumps(R, ensure_ascii=False, indent=1)); print(errs or 'no page errors')
        await b.close()
asyncio.run(main())
