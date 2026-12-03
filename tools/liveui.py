# Game + dashboard against the REAL Supabase in lb.js, signing in as the test player made by tools/livetest.py
# (hacbeo-test@example.com / 2468) from the game-over card. Serve this folder on :8766 first.
import asyncio, json, os
from playwright.async_api import async_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.shots') + '/'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        ctx = await b.new_context(viewport={'width': 1280, 'height': 760}); errs = []
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8766/index.html'); await pg.wait_for_function("window.__g", timeout=60000)
        await pg.click('#tRun'); await pg.wait_for_timeout(400); await pg.click('#go')
        await pg.wait_for_function("__g.G.state==='run'", timeout=30000)
        await pg.wait_for_function("__g.G.dist>45", timeout=90000)
        await pg.evaluate("__g.G.state='crash';__g.G.crashT=0;__g.G.why='test'")
        await pg.wait_for_selector('#lbForm:not([hidden])', timeout=20000)
        await pg.fill('#lbE', 'hacbeo-test@example.com'); await pg.fill('#lbP', '2468'); await pg.click('#lbForm button[type=submit]')
        await pg.wait_for_function("/hạng #|Gửi nhanh|Chưa kết nối|không nhận/.test(document.getElementById('lbMsg').textContent)", timeout=30000)
        msg = await pg.text_content('#lbMsg'); name = await pg.evaluate("__g.cfg.name"); await pg.screenshot(path=OUT + 'live_over.png')
        d = await ctx.new_page(); d.on('pageerror', lambda e: errs.append(str(e)))
        await d.goto('http://localhost:8766/leaderboard.html'); await d.wait_for_selector('#list li', timeout=20000)
        rows = await d.evaluate("[...document.querySelectorAll('#list li')].map(li=>li.querySelector('.nm').textContent+' '+li.querySelector('.sc').firstChild.textContent)")
        live = await d.text_content('#liveT'); await d.screenshot(path=OUT + 'live_dash.png')
        print(json.dumps({'over_msg': msg, 'adopted_name': name, 'dashboard': rows, 'live': live}, ensure_ascii=False))
        print(errs or 'no page errors'); await b.close()
asyncio.run(main())
