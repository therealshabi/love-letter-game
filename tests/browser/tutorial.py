"""Guided first game: a complete beginner who only taps what glows must finish it.

Fails if the walkthrough stalls (no glowing next step), throws a JS error, never
reaches the 'You won the round' screen, or the follow-up practice game doesn't start.
Needs the local broker + static server (tests/browser/local-server.js) running.
"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE = 'http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888&cpu=fast'

async def run(b, w, h):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True)
    await ctx.add_init_script("localStorage.setItem('ll_mode', JSON.stringify('new'))")
    pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(BASE); await pg.fill('#nm', 'Friend'); await pg.tap('#learn')
    await pg.wait_for_selector('.seat', timeout=20000)
    idle, taps, done = 0, 0, False
    for _ in range(400):
        await asyncio.sleep(.25)
        if await pg.locator('#pr').count(): done = True; break
        g = pg.locator('.tutgo')
        if await g.count():
            idle = 0
            try: await g.first.tap(timeout=2000, force=True); taps += 1
            except Exception: pass
        else:
            idle += 1
            mine = await pg.evaluate("() => { const L = window.__ll, v = L.net.view; return v.phase === 'play' && v.turn === L.myId }")
            if mine and idle > 12: break  # my turn but nothing to follow
    probs = []
    if errs: probs.append(f'JS errors: {errs[:2]}')
    if not done: probs.append(f'never reached the end screen (taps={taps})')
    elif taps < 8: probs.append(f'only {taps} guided taps')
    if done:
        await pg.tap('#pr')
        try:
            await pg.wait_for_selector('.seat', timeout=20000)
            if await pg.evaluate("() => !!window.__ll.net.view.tutorial"): probs.append('practice game after tutorial is still a tutorial')
        except Exception: probs.append('practice game did not start after the tutorial')
    await ctx.close()
    print(f'{w}x{h}: ' + ('OK' if not probs else 'FAIL ' + '; '.join(probs)))
    return probs

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); bad = []
        for w, h in [(360, 740), (412, 915)]: bad += await run(b, w, h)
        await b.close()
    sys.exit(1 if bad else 0)
asyncio.run(main())
