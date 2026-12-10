"""Checks that nothing runs off the screen at phone widths from 280px to 430px
(home, lobby, guide, your turn, playing a card, menu, rules, round end), with the real fonts.
Needs the local server running (see multiplayer.py).   python3 tests/browser/layout.py
"""
import asyncio
from playwright.async_api import async_playwright
BASE = 'http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888&cpu=fast'
CHECK = """() => { const W = innerWidth, bad = [];
 for (const e of document.querySelectorAll('body *')) { const r = e.getBoundingClientRect(); if (!r.width || e.classList.contains('toast')) continue;
   if (r.right > W + 1 || r.left < -1) bad.push((e.id || e.className || e.tagName).toString().slice(0, 30)); }
 return { W, sw: document.documentElement.scrollWidth, bad: [...new Set(bad)].slice(0, 6) }; }"""
PLAY = """() => { const o = document.querySelector('#okr'); if (o) { o.click(); return; } const L = window.__ll, v = L.net.view; if (v.phase !== 'play' || v.turn !== L.myId) return;
 if (v.stage === 'chancellor') return L.send({t: 'chancellor', keep: 0}); const h = v.hands[L.myId]; const c = L.E.mustPlayCountess(h) ? 8 : (h.find(x => x !== 9) ?? h[0]);
 const ts = L.E.validTargets(v, L.myId, c); L.send({t: 'play', card: c, target: ts[0] ?? null, guess: 3}); }"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); failed = False
        for w in [280, 300, 320, 360, 390, 412, 430]:
            ctx = await b.new_context(viewport={'width': w, 'height': 780}, is_mobile=True, has_touch=True)
            pg = await ctx.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); res = {}
            await pg.goto(BASE); await pg.evaluate("document.fonts.ready"); res['home'] = await pg.evaluate(CHECK)
            await pg.fill('#nm', 'Shahbaz Hussain'); await pg.click('#create')
            await pg.wait_for_function("() => window.__ll.net.view", timeout=15000)
            for _ in range(5): await pg.click('#addbot'); await asyncio.sleep(0.1)
            res['lobby'] = await pg.evaluate(CHECK); await pg.click('#start'); await asyncio.sleep(0.6)
            res['guide'] = await pg.evaluate(CHECK)
            if await pg.locator('#ok').count(): await pg.click('#ok')
            for _ in range(400):
                if await pg.evaluate("() => { const v = window.__ll.net.view; return v.phase === 'play' && v.turn === window.__ll.myId && v.stage === 'play' }"): break
                if await pg.locator('#okr').count(): await pg.click('#okr')
                if await pg.locator('#nx').count(): await pg.click('#nx')
                await asyncio.sleep(0.5)
            res['turn'] = await pg.evaluate(CHECK)
            while await pg.locator('#okr').count(): await pg.click('#okr'); await asyncio.sleep(0.2)  # dismiss any notice that arrived with the turn
            await pg.locator('.hand .card:not(.locked)').first.click(); await asyncio.sleep(0.3)
            res['play'] = await pg.evaluate(CHECK); await pg.click('#cx')
            await pg.click('#menu'); res['menu'] = await pg.evaluate(CHECK)
            await pg.click('#r'); res['rules'] = await pg.evaluate(CHECK); await pg.click('#lx')
            for _ in range(300):
                if await pg.locator('#nx').count(): break
                await pg.evaluate(PLAY); await asyncio.sleep(0.5)
            res['roundEnd'] = await pg.evaluate(CHECK)
            bad = {k: v['bad'] for k, v in res.items() if v['bad'] or v['sw'] > v['W']}
            print(f"{w}px: {bad or 'OK'}"); failed |= bool(bad); await ctx.close()
        await b.close()
        if failed: raise SystemExit(1)
asyncio.run(main())
