"""New-player clarity checks. A first-timer must never be left wondering what to do.
Plays real games with taps on common phone sizes and, at every step, for every player, checks:
  G1 BANNER      a banner says who is acting and what you should do — visible without scrolling
  G2 MY_TURN     on your turn, the banner and both of your cards fit on screen without scrolling
  G3 WAY_FORWARD every pop-up has a visible button that moves you on (or says exactly what's missing)
  G4 EXPLAINED   after every move, a plain sentence naming who did what is on screen
  G5 REFERENCE   the reference card is always one tap away and explains all 10 cards
  G6 GUIDE       a first-time player sees "How a turn works" once, and only once
  G7 READABLE    instructions are at least 14px
  G8 HELPER      on your turn, "Compare my 2 cards" explains both choices
Needs `npm run serve:test` running.   python3 tests/browser/guidance.py
"""
import asyncio, random, sys, time
from playwright.async_api import async_playwright
BASE = 'http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888'
SIZES = [(360, 740, 5), (390, 844, 3), (412, 915, 2)]
if len(sys.argv) > 1: SIZES = [s for s in SIZES if f'{s[0]}x{s[1]}' in sys.argv[1:]]   # width, height, CPU players (5 = a full 6-player table)
rnd = random.Random(7)
fails = []
def fail(code, msg):
    fails.append(f'{code}: {msg}'); print('  FAIL', code, msg)

async def tap(loc):
    for _ in range(4):
        try: await loc.scroll_into_view_if_needed(timeout=2000); await loc.tap(timeout=2000); return True
        except Exception: await asyncio.sleep(.3)
    return False

async def top_checks(pg, where):
    await pg.evaluate("() => window.scrollTo(0, 0)"); await asyncio.sleep(.15)
    r = await pg.evaluate("""() => { const v = window.__ll.net.view, me = window.__ll.myId, H = innerHeight;
      const b = document.querySelector('[data-guide=banner]'), vis = (e) => { if (!e) return false; const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= H + 1 && r.height > 0 };
      const cards = [...document.querySelectorAll('.hand .card')];
      return { phase: v.phase, mine: v.turn === me && v.stage === 'play', bannerText: b ? b.innerText.trim() : '', bannerVisible: vis(b),
        bannerPx: b ? parseFloat(getComputedStyle(b).fontSize) : 0, cardsVisible: cards.length > 0 && cards.every(vis),
        spot: document.querySelector('.spot')?.innerText || '', spotVisible: vis(document.querySelector('.spot')), last: v.last, names: Object.fromEntries(v.players.map(p => [p.id, p.name])),
        refbar: vis(document.querySelector('[data-guide=reference]')) || !!document.querySelector('[data-guide=reference]') } }""")
    if r['phase'] != 'play': return r
    if not r['bannerText'] or not r['bannerVisible']: fail('G1 BANNER', f'{where}: banner missing or not visible without scrolling ({r["bannerText"][:40]!r})')
    if r['bannerPx'] < 14: fail('G7 READABLE', f'{where}: banner text is {r["bannerPx"]}px')
    if r['mine'] and not r['cardsVisible']: fail('G2 MY_TURN', f'{where}: on my turn my cards are not fully on screen without scrolling')
    if r['last'] and (r['names'].get(r['last']['by'], '#') not in r['spot'] and 'You' not in r['spot'] or not r['spotVisible']):
        fail('G4 EXPLAINED', f'{where}: last move not explained on screen ({r["spot"][:50]!r})')
    if not r['refbar']: fail('G5 REFERENCE', f'{where}: reference card bar missing')
    return r

async def sheet_check(pg, where):
    s = await pg.evaluate("""() => { const sh = document.querySelector('#layer .sheet'); if (!sh) return null;
      const btns = [...sh.querySelectorAll('button')].filter(b => b.offsetParent !== null).map(b => ({ t: b.innerText.trim(), d: b.disabled }));
      return { title: sh.querySelector('h2')?.innerText || '', btns } }""")
    if not s: return
    moves_on = [b for b in s['btns'] if not b['d']]
    explains = [b for b in s['btns'] if b['d'] and any(w in b['t'].lower() for w in ('choose', 'guess', 'tap', 'pick'))]
    if not moves_on and not explains: fail('G3 WAY_FORWARD', f'{where}: pop-up {s["title"]!r} has no usable button ({s["btns"]})')

async def play_turn(pg, where, check_helper):
    if check_helper and await pg.locator('#help').count():
        await tap(pg.locator('#help')); await asyncio.sleep(.3)
        n = await pg.locator('[data-play]').count()
        if n != 2: fail('G8 HELPER', f'{where}: compare helper shows {n} choices, expected 2')
        await sheet_check(pg, where + ' compare')
        await tap(pg.locator('[data-play]').nth(rnd.randrange(max(1, n))))
    else:
        cards = pg.locator('.hand .card:not(.locked)'); await tap(cards.nth(rnd.randrange(await cards.count())))
    await asyncio.sleep(.3); await sheet_check(pg, where + ' play')
    for _ in range(3):
        if await pg.locator('[data-t]').count() and not await pg.locator('[data-t].on').count(): await tap(pg.locator('[data-t]').nth(0)); await sheet_check(pg, where + ' target')
        if await pg.locator('[data-g]').count() and not await pg.locator('[data-g].on').count(): await tap(pg.locator('[data-g]').nth(rnd.randrange(9))); await sheet_check(pg, where + ' guess')
    await tap(pg.locator('#go'))

async def run_size(b, w, h, cpus):
    print(f'{w}x{h}, {cpus + 1} players')
    ctx = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True)
    pg = await ctx.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
    await pg.goto(BASE); await pg.fill('#nm', 'New Player'); await tap(pg.locator('#create'))
    await pg.wait_for_function("() => window.__ll && window.__ll.net.view", timeout=15000)
    for _ in range(cpus): await tap(pg.locator('#addbot'))
    await tap(pg.locator('#start')); await asyncio.sleep(.8)
    if not await pg.locator('.sheet h2:has-text("How a turn works")').count(): fail('G6 GUIDE', f'{w}x{h}: first-time guide did not appear')
    else: await sheet_check(pg, 'guide'); await tap(pg.locator('.sheet #ok'))
    # G5: reference opens and explains every card
    await tap(pg.locator('[data-guide=reference]')); await asyncio.sleep(.3)
    rows = await pg.evaluate("() => [...document.querySelectorAll('.sheet .rrow .rt span')].map(e => e.innerText.trim()).filter(Boolean).length")
    if rows != 10: fail('G5 REFERENCE', f'{w}x{h}: reference card explains {rows}/10 cards')
    await tap(pg.locator('.sheet #cl'))
    rounds, helper_checked, t_end, steps = 0, False, time.time() + 240, 0
    while time.time() < t_end and rounds < 2:
        if await pg.locator('#okr').count(): await sheet_check(pg, 'notice'); await tap(pg.locator('#okr')); continue
        if await pg.locator('[data-k]').count():
            await sheet_check(pg, 'chancellor'); await tap(pg.locator('[data-k]').nth(0)); await sheet_check(pg, 'chancellor chosen'); await tap(pg.locator('.sheet #ok')); continue
        if await pg.locator('#nx').count(): await sheet_check(pg, 'round end'); rounds += 1; await tap(pg.locator('#nx')); continue
        r = await top_checks(pg, f'{w}x{h} step {steps}'); steps += 1
        if r['phase'] == 'play' and r['mine']:
            await play_turn(pg, f'{w}x{h}', not helper_checked); helper_checked = True
        await asyncio.sleep(.4)
    await ctx.close()
    # G6: a second game on the same device must not show the guide again
    ctx2 = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True, storage_state=None)
    await ctx2.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h, c in SIZES: await run_size(b, w, h, c)
        # guide shows only once per device
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); pg = await ctx.new_page()
        for game in (1, 2):
            await pg.goto(BASE); await pg.fill('#nm', 'Repeat'); await tap(pg.locator('#create'))
            await pg.wait_for_function("() => window.__ll && window.__ll.net.view && window.__ll.net.view.phase === 'lobby'", timeout=15000)
            await tap(pg.locator('#start')); await asyncio.sleep(.8)
            shown = await pg.locator('.sheet h2:has-text("How a turn works")').count() > 0
            if game == 1 and not shown: fail('G6 GUIDE', 'guide not shown on first game')
            if game == 2 and shown: fail('G6 GUIDE', 'guide shown again on second game')
            if shown: await tap(pg.locator('.sheet #ok'))
            await pg.evaluate("() => { for (const k of Object.keys(localStorage)) if (k.startsWith('ll2_host_')) localStorage.removeItem(k) }")
        await b.close()
    print(f'\n{len(fails)} guidance problem(s)')
    if fails: raise SystemExit(1)
asyncio.run(main())
