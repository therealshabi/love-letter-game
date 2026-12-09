"""Landscape table: phone turned sideways must show the whole table with no scrolling.

Fails if any card, seat, side panel or toolbar button sticks out of the screen, if two
seats overlap, or if the page scrolls. Run with tests/browser/local-server.js up.
"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE = 'http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888&cpu=fast'
CHECK = """() => { const H = innerHeight, W = innerWidth, bad = [];
  document.querySelectorAll('.hand .card,.seat,.gside,.gfeed,.top button').forEach((e) => { const b = e.getBoundingClientRect();
    if (b.bottom > H + 1 || b.right > W + 1 || b.left < -1 || b.top < -1) bad.push('off-screen: ' + e.className.split(' ')[0]); });
  const s = [...document.querySelectorAll('.seat')].map((e) => e.getBoundingClientRect());
  for (let i = 0; i < s.length; i++) for (let j = i + 1; j < s.length; j++) { const a = s[i], c = s[j];
    if (a.left < c.right - 6 && c.left < a.right - 6 && a.top < c.bottom - 6 && c.top < a.bottom - 6) bad.push('seats overlap'); }
  if (document.scrollingElement.scrollHeight > H + 2) bad.push('page scrolls');
  return bad; }"""
async def run(b, w, h, cpus):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True)
    await ctx.add_init_script("localStorage.setItem('ll_tips_seen','1')")
    pg = await ctx.new_page()
    await pg.goto(BASE); await pg.fill('#nm', 'Friend'); await pg.tap('#create')
    await pg.wait_for_selector('#addbot')
    for _ in range(cpus): await pg.tap('#addbot'); await asyncio.sleep(.2)
    await pg.tap('#start'); await pg.wait_for_selector('.seat')
    for _ in range(120):
        await asyncio.sleep(.25)
        if await pg.locator('#okr').count(): await pg.locator('#okr').first.tap(); continue
        if await pg.evaluate("() => { const L = window.__ll, v = L.net.view; return v.turn === L.myId && v.stage === 'play' }"): break
    bad = await pg.evaluate(CHECK)
    if await pg.locator('.hand .card:not(.locked)').count():  # may have been knocked out before my turn
        await pg.locator('.hand .card:not(.locked)').first.tap(); await asyncio.sleep(.3)
        bad += [x + ' (card picked)' for x in await pg.evaluate(CHECK)]
    await ctx.close()
    print(f'{w}x{h} {cpus + 1} players: ' + ('OK' if not bad else 'FAIL ' + '; '.join(sorted(set(bad)))))
    return bad
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); bad = []
        for w, h, n in [(667, 375, 3), (740, 360, 5), (844, 390, 3), (915, 412, 5)]: bad += await run(b, w, h, n)
        await b.close()
    sys.exit(1 if bad else 0)
asyncio.run(main())
