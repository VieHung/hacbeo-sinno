# Headless smoke test: serve this folder on :8766 first (python3 -m http.server 8766), then run this.
import asyncio, os
from playwright.async_api import async_playwright
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','.shots')+'/'
os.makedirs(OUT,exist_ok=True)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        pg=await b.new_page(viewport={'width':1280,'height':760})
        logs=[]
        pg.on('console',lambda m: logs.append(f'{m.type}: {m.text}') if m.type in('error','warning') else None)
        pg.on('pageerror',lambda e: logs.append(f'PAGEERROR: {e}'))
        await pg.goto('http://localhost:8766/index.html')
        await pg.wait_for_function("window.__g",timeout=60000)
        await pg.wait_for_timeout(1500)
        for name,yaw in [('a_34',0.75),('b_front',0),('c_side',1.571),('d_back',3.1416)]:
            await pg.evaluate(f"__g.view({yaw})"); await pg.wait_for_timeout(1300)
            await pg.screenshot(path=OUT+name+'.png')
        await pg.click('#views button[data-v=face]'); await pg.wait_for_timeout(1500); await pg.screenshot(path=OUT+'e_close.png')
        await pg.evaluate("__g.view(0.75)")
        for a in ['run','jump','slide','fly','wave']:
            await pg.evaluate(f"__g.anim('{a}');__g.view({1.571 if a in ('run','slide') else 0.6})"); await pg.wait_for_timeout(1100)
            await pg.screenshot(path=OUT+'f_'+a+'.png')
        await pg.evaluate("__g.anim('idle')")
        await pg.click('#tCustom'); await pg.wait_for_timeout(300)
        for k in ['glasses','cap','scarf','bag']:
            await pg.click(f'#accs button[data-k={k}]')
        await pg.click('#hoods button:nth-child(2)')
        await pg.fill('#fat','1.4'); await pg.dispatch_event('#fat','input')
        await pg.wait_for_timeout(1500); await pg.screenshot(path=OUT+'g_custom.png')
        await pg.click('#reset'); await pg.wait_for_timeout(400)
        await pg.click('#toRun'); await pg.wait_for_timeout(800); await pg.screenshot(path=OUT+'h_ready.png')
        await pg.click('#go'); await pg.wait_for_timeout(4500); await pg.screenshot(path=OUT+'i_run.png')
        await pg.keyboard.press('ArrowUp'); await pg.wait_for_timeout(250); await pg.screenshot(path=OUT+'j_jump.png')
        await pg.wait_for_timeout(500); await pg.keyboard.press('ArrowDown'); await pg.wait_for_timeout(250); await pg.screenshot(path=OUT+'k_slide.png')
        await pg.evaluate("__g.G.flyT=4"); await pg.wait_for_timeout(1200); await pg.screenshot(path=OUT+'l_fly.png')
        await pg.wait_for_timeout(9000)
        await pg.screenshot(path=OUT+'m_later.png')
        print(await pg.evaluate("JSON.stringify({st:__g.G.state,d:Math.round(__g.G.dist),env:__g.G.env,objs:__g.G.objs.length,why:__g.G.why})"))
        print('\n'.join(logs[:20]))
        await b.close()
asyncio.run(main())
