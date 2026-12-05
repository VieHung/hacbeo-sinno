# The 15-minute cap: fast-forward a run to 899.9 s and check the game ends it ("HẾT GIỜ!") and submits dur=900.
# Mocked Supabase, signed-in session. Serve this folder on :8766 first: python3 -m http.server 8766
import asyncio, json, os, re, uuid
from playwright.async_api import async_playwright
MOCK = 'https://mock-sb.test'; sent = []
async def handle(route):
    r = route.request; fn = r.url.rsplit('/', 1)[1]; a = json.loads(r.post_data or '{}')
    if r.method == 'OPTIONS': return await route.fulfill(status=204, headers={'access-control-allow-origin': '*', 'access-control-allow-headers': '*'})
    body = {'lb_start': str(uuid.uuid4()), 'lb_me': {'name': 'Hạc Test', 'best': None, 'rank': None}}.get(fn)
    if fn == 'lb_submit': sent.append(a); body = {'run_rank': 1, 'best': a['p_score'], 'rank': 1, 'name': 'Hạc Test'}
    await route.fulfill(status=200, headers={'access-control-allow-origin': '*', 'content-type': 'application/json'}, body=json.dumps(body))
async def fake_lb(route):
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lb.js')).read()
    src = re.sub(r"LB_URL = '[^']*'", f"LB_URL = '{MOCK}'", src)
    await route.fulfill(status=200, headers={'content-type': 'text/javascript'}, body=src)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 1280, 'height': 760}); errs = []
        await ctx.add_init_script("localStorage.setItem('hacbeo-lb', JSON.stringify({token:'t', email:'t@x.com', name:'Hạc Test'}))")
        await ctx.route('**/lb.js', fake_lb); await ctx.route(MOCK + '/**', handle)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8766/index.html'); await pg.wait_for_function('window.__g', timeout=60000)
        await pg.click('#tRun'); await pg.wait_for_timeout(400); await pg.click('#go')
        await pg.wait_for_function("__g.G.state==='run'", timeout=30000)
        await pg.evaluate('__g.G.time=899.9')
        await pg.wait_for_selector('#over:not([hidden])', timeout=20000)
        await pg.wait_for_function("document.getElementById('lbMsg').textContent.includes('hạng')", timeout=10000)
        R = {'title': await pg.text_content('#oT'), 'reason': await pg.text_content('#oS'), 'lbMsg': await pg.text_content('#lbMsg'),
             'submitted_dur': [s['p_dur'] for s in sent], 'has_run_id': all(s.get('p_run') for s in sent), 'page_errors': errs or 'none'}
        print(json.dumps(R, ensure_ascii=False, indent=1)); await b.close()
asyncio.run(main())
