# Jump feel check: serve this folder on :8766 first, then run. Prints apex/airtime and whether the jump buffer fires.
import asyncio, os, json
from playwright.async_api import async_playwright
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.shots') + '/'
REC = """() => new Promise(res => {
  const G = __g.G; G.objs.forEach(o => o.removeFromParent()); G.objs.length = 0; G.next = 1e9;
  const t0 = performance.now(); let maxY = 0, up = null, down = null, jumps = 0, buffered = false, prevY = 0;
  __g.act('U');
  (function tick() {
    const t = (performance.now() - t0) / 1000;
    if (G.y > 0.001 && up === null) up = t;
    if (prevY > 0.001 && G.y <= 0.001) { jumps++; if (down === null) down = t; }
    if (prevY <= 0.001 && G.y > 0.001 && up !== null && t > up + 0.05) jumps += 0;  // second takeoff
    maxY = Math.max(maxY, G.y);
    // press jump again while still falling: should be buffered and fire on landing
    if (!buffered && G.vy < 0 && G.y < 0.35 && G.y > 0.001) { __g.act('U'); buffered = true; }
    prevY = G.y;
    if (t < 2.2) requestAnimationFrame(tick); else res({maxY, air: down - up, landings: jumps, state: G.state});
  })();
})"""
FLAP = """() => new Promise(res => {
  const G = __g.G; G.objs.forEach(o => o.removeFromParent()); G.objs.length = 0; G.next = 1e9;
  const t0 = performance.now(); let maxY = 0, up = null, down = null, flapped = false, prevY = 0, glideSeen = false;
  __g.act('U');
  (function tick() {
    const t = (performance.now() - t0) / 1000;
    if (G.y > 0.001 && up === null) up = t;
    if (!flapped && up !== null && G.vy <= 0) { __g.act('U'); flapped = true; }
    if (G.glide > 0) glideSeen = true;
    if (prevY > 0.001 && G.y <= 0.001 && down === null) down = t;
    maxY = Math.max(maxY, G.y); prevY = G.y;
    if (down === null && t < 3) requestAnimationFrame(tick); else res({maxY, air: down - up, glideSeen, state: G.state});
  })();
})"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        pg = await b.new_page(viewport={'width': 1280, 'height': 760})
        logs = []
        pg.on('pageerror', lambda e: logs.append(f'PAGEERROR: {e}'))
        await pg.goto('http://localhost:8766/index.html')
        await pg.wait_for_function("window.__g", timeout=60000)
        await pg.click('#tRun'); await pg.wait_for_timeout(500)
        await pg.click('#go')
        await pg.wait_for_function("__g.G.state==='run'", timeout=30000)
        r = await pg.evaluate(REC)
        print('jump+buffer', json.dumps(r))
        await pg.wait_for_function("__g.G.y<=0.001", timeout=5000); await pg.wait_for_timeout(300)
        print('jump+flap  ', json.dumps(await pg.evaluate(FLAP)))
        # screenshots of a jump over a paper stack
        await pg.evaluate("__g.act('U')"); await pg.wait_for_timeout(120); await pg.screenshot(path=OUT + 'jump_takeoff.png')
        await pg.wait_for_timeout(230); await pg.screenshot(path=OUT + 'jump_apex.png')
        await pg.wait_for_function("__g.G.y<=0.001", timeout=5000); await pg.wait_for_timeout(40); await pg.screenshot(path=OUT + 'jump_land.png')
        await pg.evaluate("__g.act('U')"); await pg.wait_for_function("__g.G.vy<=0", timeout=5000)
        await pg.evaluate("__g.act('U')"); await pg.wait_for_timeout(250); await pg.screenshot(path=OUT + 'jump_flap.png')
        print('\n'.join(logs) or 'no page errors')
        await b.close()
asyncio.run(main())
