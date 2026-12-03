# Leaderboard flow against a mocked Supabase REST API (no real project needed). Serve this folder on :8766 first.
import asyncio, json, os, re, datetime
from urllib.parse import urlparse, parse_qs
from playwright.async_api import async_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.shots') + '/'
MOCK = 'https://mock-sb.test'
now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()
rows = [  # client_id, name, hood, score, env, dist, created_at
  dict(client_id='a', name='Hạc Navy', hood='#3a3f8f', score=1840, env=96, dist=880, created_at=now()),
  dict(client_id='b', name='Cò Deadline', hood='#d8392f', score=1210, env=51, dist=700, created_at=now()),
  dict(client_id='c', name='Bé Ngọc', hood='#16807d', score=640, env=20, dist=440, created_at=now()),
  dict(client_id='d', name='Hạc đêm khuya có cái tên rất dài', hood='#2b2b38', score=300, env=8, dist=220, created_at=now()),
]
submitted = []
def board():
    best = {}
    for r in rows:
        if r['client_id'] not in best or r['score'] > best[r['client_id']]['score']: best[r['client_id']] = r
    return sorted(({k: v for k, v in r.items() if k != 'client_id'} for r in best.values()), key=lambda r: -r['score'])
CORS = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*',
        'access-control-expose-headers': 'content-range'}
async def handle(route):
    req = route.request; u = urlparse(req.url); q = parse_qs(u.query)
    if req.method == 'OPTIONS': return await route.fulfill(status=204, headers=CORS)
    assert req.headers.get('apikey') == 'test-key', 'missing apikey'
    if u.path == '/rest/v1/scores' and req.method == 'POST':
        body = json.loads(req.post_data); submitted.append(body)
        ok = body['score'] == body['dist'] + body['env'] * 10 and 1 <= len(body['name']) <= 18 and body['dur'] >= 1
        if not ok: return await route.fulfill(status=400, headers=CORS, body='check violation')
        rows.append({**body, 'created_at': now()}); return await route.fulfill(status=201, headers=CORS)
    if u.path == '/rest/v1/leaderboard':
        b = board()
        if 'score' in q: b = [r for r in b if r['score'] > int(q['score'][0].split('.')[1])]
        lim = int(q.get('limit', ['1000'])[0])
        return await route.fulfill(status=200, headers={**CORS, 'content-type': 'application/json', 'content-range': f'0-{max(0, min(lim, len(b)) - 1)}/{len(b)}'},
                                   body='' if req.method == 'HEAD' else json.dumps(b[:lim]))
    await route.fulfill(status=404, headers=CORS)
async def fake_lb(route):
    src = open(os.path.join(os.path.dirname(__file__), '..', 'lb.js')).read()
    src = re.sub(r"LB_URL = '[^']*'", f"LB_URL = '{MOCK}'", src); src = re.sub(r"LB_KEY = '[^']*'", "LB_KEY = 'test-key'", src)
    await route.fulfill(status=200, headers={'content-type': 'text/javascript'}, body=src)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 1280, 'height': 760})
        await ctx.route('**/lb.js', fake_lb); await ctx.route(MOCK + '/**', handle)
        errs = []
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8766/index.html'); await pg.wait_for_function("window.__g", timeout=60000)
        await pg.click('#tRun'); await pg.wait_for_timeout(400)
        note = await pg.is_visible('#lbNote')
        await pg.click('#go'); await pg.wait_for_function("__g.G.state==='run'", timeout=30000)
        await pg.wait_for_function("__g.G.dist>40", timeout=60000)
        await pg.evaluate("__g.G.state='crash';__g.G.crashT=0;__g.G.why='test'")
        await pg.wait_for_function("document.getElementById('lbMsg').textContent.includes('hạng #')", timeout=20000)
        msg = await pg.text_content('#lbMsg'); await pg.screenshot(path=OUT + 'lb_over.png')
        print(json.dumps({'note_visible': note, 'over_msg': msg, 'submitted': submitted}, ensure_ascii=False))
        d = await ctx.new_page(); d.on('pageerror', lambda e: errs.append(str(e)))
        await d.goto('http://localhost:8766/leaderboard.html'); await d.wait_for_selector('#list li')
        rows.append(dict(client_id='z', name='Hạc mới toanh', hood='#d8392f', score=1500, env=60, dist=900, created_at=now()))
        await d.wait_for_selector('#list li.new', timeout=8000); await d.wait_for_timeout(300)
        await d.screenshot(path=OUT + 'lb_dash.png', full_page=True)
        info = await d.evaluate("({n:document.querySelectorAll('#list li').length,new:[...document.querySelectorAll('#list li.new .nm')].map(e=>e.textContent),live:document.getElementById('liveT').textContent,count:document.getElementById('count').textContent})")
        await d.set_viewport_size({'width': 390, 'height': 844}); await d.wait_for_timeout(500); await d.screenshot(path=OUT + 'lb_dash_mobile.png', full_page=True)
        print(json.dumps(info, ensure_ascii=False)); print(errs or 'no page errors')
        await b.close()
asyncio.run(main())
