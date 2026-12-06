"""Plays games the way people do — only real taps and scrolls, never internal calls — and fails
the moment a player could get stuck. Catches:
  HANG       the page stops responding (JS busy / frozen)
  DEAD_TAP   tapping a playable card on your turn does nothing
  BLOCKED    an invisible layer sits on top of the page and swallows taps
  NO_SCROLL  the page can't be scrolled back to the top
  STALL      the game stops moving (no new move for too long)
  JS_ERROR   any uncaught error in the page
Needs `npm run serve:test` running.   python3 tests/browser/stress.py [games] [seed]
"""
import asyncio, random, sys, time, json
from playwright.async_api import async_playwright
GAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 3
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
BASE = 'http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888&cpu=fast'
STALL_S, HANG_S = 25, 4
rnd = random.Random(SEED)

class Stuck(Exception): pass

async def alive(pg, who):
    try: return await asyncio.wait_for(pg.evaluate("1"), HANG_S)
    except Exception: raise Stuck(f'HANG: {who} page did not respond within {HANG_S}s')

async def view(pg):
    return await pg.evaluate("""() => { const L = window.__ll, v = L && L.net.view; if (!v) return null;
      return { phase: v.phase, seq: v.seq, mine: v.turn === L.myId, stage: v.stage, out: !!v.out[L.myId], host: v.host === L.myId,
               sheet: document.querySelector('#layer .sheet') ? (document.querySelector('#layer .sheet h2')?.textContent || 'sheet') : null } }""")

async def check_layout(pg, who):
    # nothing invisible may cover the page when no sheet is open
    r = await pg.evaluate("""() => { if (document.querySelector('#layer').children.length) return null;
      const pts = [[innerWidth/2, innerHeight/2], [innerWidth/2, innerHeight-80], [40, 120]];
      for (const [x, y] of pts) { const e = document.elementFromPoint(x, y); if (!e) return 'nothing at ' + x + ',' + y;
        if (e.closest('#layer') || (getComputedStyle(e).position === 'fixed' && !e.classList.contains('conn') && !e.classList.contains('toast'))) return 'covered by ' + (e.className || e.tagName); }
      return null; }""")
    if r: raise Stuck(f'BLOCKED: {who}: {r}')

async def check_scroll(pg, who):
    se = await pg.evaluate("() => { const s = document.scrollingElement; return [s.scrollHeight, innerHeight] }")
    if se[0] <= se[1] + 40: return
    await pg.mouse.wheel(0, 4000); await asyncio.sleep(0.25)
    await pg.mouse.wheel(0, -8000); await asyncio.sleep(0.35)
    top = await pg.evaluate("() => Math.round(Math.max(scrollY, document.scrollingElement.scrollTop, document.body.scrollTop))")
    if top > 5: raise Stuck(f'NO_SCROLL: {who} could not scroll back to the top (still at {top}px)')

LAST_TAP_ERR = ['']
async def tap(pg, loc):
    # the screen redraws on every update, so an element can be replaced mid-tap: retry like a person would
    for attempt in range(4):
        try:
            await loc.scroll_into_view_if_needed(timeout=2000); await loc.tap(timeout=2000); return True
        except Exception as e:
            LAST_TAP_ERR[0] = str(e).split('\n')[0][:200] + ' | ' + ' / '.join(l.strip() for l in str(e).split('\n') if 'intercept' in l or 'stable' in l or 'visible' in l)[:300]
            if 'not attached' in str(e) or 'detached' in str(e) or 'Timeout' in str(e): await asyncio.sleep(0.3); continue
            raise
    return False

async def human_step(pg, who):
    """One thing a real person would do next. Returns a label."""
    if await pg.locator('#okr').count(): await tap(pg, pg.locator('#okr')); return 'ok'
    if await pg.locator('#layer .sheet #cl').count(): await tap(pg, pg.locator('#layer .sheet #cl')); return 'close-info'
    if await pg.locator('.sheet #ok').count() and not await pg.locator('[data-k]').count(): await tap(pg, pg.locator('.sheet #ok')); return 'guide'
    if await pg.locator('[data-k]').count():
        ks = pg.locator('[data-k]'); await tap(pg, ks.nth(rnd.randrange(await ks.count())))
        if rnd.random() < .4 and await pg.locator('#sw').count(): await tap(pg, pg.locator('#sw'))
        await tap(pg, pg.locator('.sheet #ok')); return 'chancellor'
    v = await view(pg)
    if not v: return 'loading'
    if v['phase'] in ('roundEnd', 'gameOver'):
        if v['host'] and await pg.locator('#nx').count(): await tap(pg, pg.locator('#nx')); return 'deal'
        return 'wait'
    if v['phase'] != 'play' or not v['mine'] or v['stage'] != 'play' or v['out']:
        # idle people fiddle: scroll, peek at the reference card, open and close the menu
        x = rnd.random()
        if x < .15 and await pg.locator('#cards').count():
            await tap(pg, pg.locator('#cards')); await asyncio.sleep(.4)
            if rnd.random() < .5 and await pg.locator('#layer .rrow').count():
                await tap(pg, pg.locator('#layer .rrow').nth(rnd.randrange(10))); await asyncio.sleep(.3)
            if await pg.locator('#layer .sheet #cl').count(): await tap(pg, pg.locator('#layer .sheet #cl'))
            return 'cards'
        if x < .25 and await pg.locator('.seat').count():
            await tap(pg, pg.locator('.seat').nth(rnd.randrange(await pg.locator('.seat').count()))); await asyncio.sleep(.3)
            if await pg.locator('#layer .sheet #cl').count(): await tap(pg, pg.locator('#layer .sheet #cl'))
            return 'seat-history'
        if x < .35 and await pg.locator('#menu').count():
            await tap(pg, pg.locator('#menu')); await asyncio.sleep(.3)
            if await pg.locator('#cl').count(): await tap(pg, pg.locator('#cl'))
            return 'menu'
        if x < .5: await pg.mouse.wheel(0, rnd.choice([-600, 600, 1500])); return 'scroll'
        return 'wait'
    # my turn: tap a card I'm allowed to play
    cards = pg.locator('.hand .card:not(.locked)'); n = await cards.count()
    if not n: raise Stuck(f'DEAD_TAP: {who} it is my turn but no card can be tapped')
    i = rnd.randrange(n); box = await cards.nth(i).bounding_box()
    opened = False
    for _ in range(3):  # a person taps again if the first tap didn't register
        await tap(pg, pg.locator('.hand .card:not(.locked)').nth(min(i, max(0, await pg.locator('.hand .card:not(.locked)').count() - 1))))
        try: await pg.wait_for_selector('.hand .card.sel', timeout=1500); opened = True; break
        except Exception:
            v2 = await view(pg)
            if not (v2 and v2['mine'] and v2['stage'] == 'play'): return 'turn-moved-on'
    if not opened:
        hit = await pg.evaluate(f"() => {{ const e = document.elementFromPoint({box['x'] + box['width'] / 2}, {box['y'] + box['height'] / 2}); return e ? (e.className || e.tagName) : 'none' }}")
        raise Stuck(f'DEAD_TAP: {who} tapped a card on their turn and it did not lift (element under finger: {hit})')
    TGT = '.seat[data-t], #meSeat[data-t] .mehead'
    for _ in range(3):
        if await pg.locator(TGT).count() and not await pg.locator('.tgt').count():
            ts = pg.locator(TGT); await tap(pg, ts.nth(rnd.randrange(await ts.count())))
        if await pg.locator('[data-g]').count() and not await pg.locator('[data-g].on').count():
            gs = pg.locator('[data-g]'); await tap(pg, gs.nth(rnd.randrange(await gs.count())))
    if rnd.random() < .1: await tap(pg, pg.locator('#cx')); return 'changed-mind'
    await tap(pg, pg.locator('#go')); return 'play'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        problems, games_done, moves = [], 0, 0
        for g in range(GAMES):
            errs, pages = [], []
            for i in range(2):
                ctx = await b.new_context(viewport={'width': rnd.choice([360, 390, 412]), 'height': rnd.choice([740, 800, 844])}, is_mobile=True, has_touch=True)
                await ctx.add_init_script(f"localStorage.setItem('ll_mode', JSON.stringify('{rnd.choice(['new', 'pro'])}'))")
                pg = await ctx.new_page(); pg.on('pageerror', lambda e, i=i: errs.append(f'p{i}: {e}'))
                pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); pages.append(pg)
            host, friend = pages
            try:
                await host.goto(BASE); await host.fill('#nm', 'Host'); await tap(host, host.locator('#create'))
                await host.wait_for_function("() => window.__ll && window.__ll.net.view", timeout=15000)
                code = await host.evaluate("() => window.__ll.net.code")
                await friend.goto(BASE + '&room=' + code); await friend.fill('#nm', 'Friend'); await tap(friend, friend.locator('#join1'))
                await host.wait_for_function("() => window.__ll.net.view.players.length === 2", timeout=15000)
                for _ in range(rnd.choice([1, 2, 3])): await tap(host, host.locator('#addbot'))
                await tap(host, host.locator('#start'))
                last_seq, last_change = -1, time.time(); t_end = time.time() + 600
                while time.time() < t_end:
                    for pg, who in ((host, 'host'), (friend, 'friend')):
                        await alive(pg, who)
                        await human_step(pg, who); moves += 1
                        await alive(pg, who); await check_layout(pg, who)
                        if rnd.random() < .08: await check_scroll(pg, who)
                    if errs: raise Stuck('JS_ERROR: ' + '; '.join(errs))
                    v = await view(host)
                    if v['phase'] == 'gameOver': break
                    if v['seq'] != last_seq: last_seq, last_change = v['seq'], time.time()
                    elif v['phase'] == 'play' and time.time() - last_change > STALL_S:
                        fv = await view(friend)
                        try:
                            fv['tapErr'] = LAST_TAP_ERR[0]
                        except Exception: pass
                        raise Stuck(f'STALL: no move for {STALL_S}s. host={json.dumps(v)} friend={json.dumps(fv)}')
                    await asyncio.sleep(0.15)
                games_done += 1; print(f'game {g + 1}: finished OK')
            except Stuck as e:
                problems.append(str(e)); print(f'game {g + 1}: {e}')
                for pg, who in ((host, 'host'), (friend, 'friend')):
                    try: await asyncio.wait_for(pg.screenshot(path=f'/tmp/stuck-g{g + 1}-{who}.png'), 5)
                    except Exception: pass
            for pg in pages: await pg.context.close()
        await b.close()
        print(f'\n{games_done}/{GAMES} games clean, {moves} human actions, {len(problems)} problem(s)')
        if problems: raise SystemExit(1)
asyncio.run(main())
