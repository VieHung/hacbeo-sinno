# Envelope height vs flight: near envelopes must sit at sky height while flying and back at ground height after.
import asyncio, json
from playwright.async_api import async_playwright
NEAR = """() => __g.G.objs.filter(o => o.userData.type === 'env' && o.position.z > -12 && o.position.z < 0)
  .map(o => +o.position.y.toFixed(2))"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', headless=True, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        pg = await b.new_page(viewport={'width': 1280, 'height': 760})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('http://localhost:8766/index.html')
        await pg.wait_for_function("window.__g", timeout=60000)
        await pg.click('#tRun'); await pg.wait_for_timeout(400); await pg.click('#go')
        await pg.wait_for_function("__g.G.state==='run'", timeout=30000)
        # clear obstacles so the run survives, keep spawning rows
        await pg.evaluate("__g.G.objs.forEach(o=>o.removeFromParent());__g.G.objs.length=0;__g.G.speed=20")
        env0 = await pg.evaluate("__g.G.env")
        await pg.evaluate("__g.G.flyT=14")
        # autopilot: steer into the lane of the nearest envelope ahead
        await pg.evaluate("""(function ap(){const G=__g.G,e=G.objs.filter(o=>o.userData.type==='env'&&o.position.z<1).sort((a,b)=>b.position.z-a.position.z)[0];if(e)G.lane=e.userData.lane;if(G.flyT>0)requestAnimationFrame(ap)})()""")
        await pg.wait_for_function("__g.G.flyT<3", timeout=90000, polling=200)
        fly_near = await pg.evaluate(NEAR); st1 = await pg.evaluate("[__g.G.flyT.toFixed(1), __g.G.y.toFixed(2), __g.G.env]")
        await pg.wait_for_function("__g.G.flyT<=0 && __g.G.y<=0.001", timeout=30000)
        await pg.evaluate("__g.G.objs.filter(o=>o.userData.type!=='env').forEach(o=>o.removeFromParent());__g.G.objs=__g.G.objs.filter(o=>o.userData.type==='env')")
        await pg.wait_for_timeout(1500)
        ground_near = await pg.evaluate(NEAR)
        print(json.dumps({'collected_during_fly': st1[2] - env0, 'fly_state': st1[:2], 'near_env_y_flying': fly_near,
                          'near_env_y_after': ground_near, 'state': await pg.evaluate("__g.G.state")}))
        print(errs or 'no page errors')
        await b.close()
asyncio.run(main())
