"""Clarity checks for both kinds of players — people new to Love Letter and people who know it.
Plays real games with taps on phone-sized screens and checks, at every step, for every player:

  G1 BANNER      a banner says who is acting (and, for new players, what to do) — visible without scrolling
  G2 MY_TURN     on your turn, both of your cards fit on screen without scrolling
  G3 WAY_FORWARD every pop-up and the play bar has a usable button, or says exactly what's missing
  G4 EXPLAINED   after every move, the centre names who played what, in that player's colour
  G5 REFERENCE   the 📖 Cards quick look is always on screen and explains all 10 cards
  G6 GUIDE       "How a turn works" shows once per phone, and only once
  G7 READABLE    instructions are at least 14px
  G8 HELPER      new players: "Compare my 2 cards" explains both choices
  G9 TEACHING    new players get a note for every card the first time they hold it;
                 experienced players never see teaching notes
  G10 TAPS       experienced players finish a turn in at most 4 taps (card, player, guess, play)
  G11 WHO        every seat has its own colour, and its played cards match what that player played
  G12 MEMORY     after you peek with a Priest, that player's seat shows "You saw: <card>"

Needs `npm run serve:test` running.   python3 tests/browser/guidance.py [new|pro] [360x740 ...]
"""
import asyncio, random, sys, time
from playwright.async_api import async_playwright
BASE = 'http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888&cpu=fast'
RUNS = [('new', 360, 740, 5), ('pro', 360, 740, 5), ('new', 390, 844, 3), ('pro', 412, 915, 2)]
args = sys.argv[1:]
if any(a in ('new', 'pro') for a in args): RUNS = [r for r in RUNS if r[0] in args]
if any('x' in a for a in args): RUNS = [r for r in RUNS if f'{r[1]}x{r[2]}' in args]
TGT = '.seat[data-t], #meSeat[data-t] .mehead'
rnd = random.Random(7)
fails = []
def fail(code, msg):
    fails.append(f'{code}: {msg}'); print('  FAIL', code, msg)

async def tap(loc):
    for _ in range(4):
        try: await loc.scroll_into_view_if_needed(timeout=2000); await loc.tap(timeout=2000); return True
        except Exception: await asyncio.sleep(.3)
    return False

async def top_checks(pg, where, mode):
    await pg.evaluate("() => window.scrollTo(0, 0)"); await asyncio.sleep(.1)
    r = await pg.evaluate("""() => { const L = window.__ll, v = L.net.view, me = L.myId, H = innerHeight;
      const vis = (e) => { if (!e) return false; const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= H + 1 && r.height > 0 };
      const b = document.querySelector('[data-guide=banner]'), cards = [...document.querySelectorAll('.hand .card')];
      const seats = [...document.querySelectorAll('.seat')].map(s => ({ id: s.dataset.p, pc: s.style.getPropertyValue('--pc'), played: s.querySelectorAll('.played .pc').length }));
      const cav = document.querySelector('#cplay .cline .av');
      return { phase: v.phase, mine: v.turn === me && v.stage === 'play', sel: !!document.querySelector('.hand .card.sel'),
        bannerText: b ? b.innerText.trim() : '', bannerVisible: vis(b), bannerPx: b ? parseFloat(getComputedStyle(b).fontSize) : 0,
        cardsVisible: cards.length > 0 && cards.every(vis), center: document.querySelector('#cplay')?.innerText || '', centerVisible: vis(document.querySelector('#cplay')),
        centerColor: cav ? cav.style.getPropertyValue('--pc') : null, last: v.last, names: Object.fromEntries(v.players.map(p => [p.id, p.name])), me,
        seats, discards: Object.fromEntries(Object.entries(v.discards).map(([k, d]) => [k, d.length])), cardsBtn: vis(document.querySelector('[data-guide=reference]')),
        feedRows: document.querySelectorAll('#cplay .prow').length, histLen: (v.history || []).length, notes: [...document.querySelectorAll('[data-guide=note]')].map(n => n.innerText), hand: v.hands[me] } }""")
    if r['phase'] != 'play': return r
    if not r['sel']:
        if not r['bannerText'] or not r['bannerVisible']: fail('G1 BANNER', f'{where}: banner missing or not visible without scrolling ({r["bannerText"][:40]!r})')
        if r['bannerPx'] < 14: fail('G7 READABLE', f'{where}: banner text is {r["bannerPx"]}px')
    if r['mine'] and not r['cardsVisible']: fail('G2 MY_TURN', f'{where}: on my turn my cards are not fully on screen without scrolling')
    if not r['cardsBtn']: fail('G5 REFERENCE', f'{where}: 📖 Cards button not visible')
    L = r['last']
    if L:
        actor = 'You' if L['by'] == r['me'] else r['names'].get(L['by'], '#').split(' ')[0]
        if actor not in r['center'] or not r['centerVisible']: fail('G4 EXPLAINED', f'{where}: centre does not name {actor!r}: {r["center"][:60]!r}')
        seat_pc = next((s['pc'] for s in r['seats'] if s['id'] == L['by']), None)
        if seat_pc and r['centerColor'] and seat_pc.strip() != r['centerColor'].strip(): fail('G11 WHO', f'{where}: centre colour {r["centerColor"]} differs from seat colour {seat_pc}')
    if r['feedRows'] != r['histLen']: fail('G12 FEED', f'{where}: table feed shows {r["feedRows"]} plays, round has {r["histLen"]}')
    pcs = [s['pc'] for s in r['seats']]
    if len(set(pcs)) != len(pcs): fail('G11 WHO', f'{where}: two seats share a colour {pcs}')
    for s in r['seats']:
        if s['played'] != r['discards'].get(s['id'], 0): fail('G11 WHO', f'{where}: seat shows {s["played"]} played cards, player has played {r["discards"].get(s["id"])}')
    if mode == 'pro' and r['notes']: fail('G9 TEACHING', f'{where}: experienced player was shown teaching notes {r["notes"][:1]}')
    return r

async def way_forward(pg, where):
    s = await pg.evaluate("""() => { const sh = document.querySelector('#layer .sheet') || document.querySelector('[data-guide=action]'); if (!sh) return null;
      const btns = [...sh.querySelectorAll('button')].filter(b => b.offsetParent !== null).map(b => ({ t: b.innerText.trim(), d: b.disabled }));
      return { title: (sh.querySelector('h2') || sh.querySelector('.actt'))?.innerText || '', btns } }""")
    if not s: return
    ok = [b for b in s['btns'] if not b['d']] or [b for b in s['btns'] if b['d'] and any(w in b['t'].lower() for w in ('choose', 'guess', 'tap', 'pick'))]
    if not ok: fail('G3 WAY_FORWARD', f'{where}: {s["title"][:40]!r} has no usable button ({s["btns"]})')

async def play_turn(pg, where, mode, state):
    taps = 0
    if mode == 'new' and not state.get('helper') and await pg.locator('#help').count():
        state['helper'] = True
        await tap(pg.locator('#help')); await asyncio.sleep(.3)
        n = await pg.locator('[data-play]').count()
        if n != 2: fail('G8 HELPER', f'{where}: compare helper shows {n} choices, expected 2')
        await way_forward(pg, where + ' compare'); await tap(pg.locator('[data-play]').nth(rnd.randrange(max(1, n)))); taps += 1
    else:
        cards = pg.locator('.hand .card:not(.locked)'); await tap(cards.nth(rnd.randrange(await cards.count()))); taps += 1
    await asyncio.sleep(.25); await way_forward(pg, where + ' play bar')
    for _ in range(3):
        if await pg.locator(TGT).count() and not await pg.locator('.tgt').count(): await tap(pg.locator(TGT).first); taps += 1; await way_forward(pg, where + ' target')
        if await pg.locator('[data-g]').count() and not await pg.locator('[data-g].on').count(): await tap(pg.locator('[data-g]').nth(rnd.randrange(9))); taps += 1; await way_forward(pg, where + ' guess')
    await tap(pg.locator('#go')); taps += 1
    if mode == 'pro' and taps > 4: fail('G10 TAPS', f'{where}: turn took {taps} taps')

async def new_ctx(b, mode, w, h):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True)
    await ctx.add_init_script(f"if (!localStorage.getItem('ll_mode')) localStorage.setItem('ll_mode', JSON.stringify('{mode}'))")
    pg = await ctx.new_page(); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); return ctx, pg

async def start_table(pg, cpus):
    await pg.goto(BASE); await pg.fill('#nm', 'New Player'); await tap(pg.locator('#create'))
    await pg.wait_for_function("() => window.__ll && window.__ll.net.view", timeout=15000)
    for _ in range(cpus): await tap(pg.locator('#addbot'))
    await tap(pg.locator('#start')); await asyncio.sleep(.8)

async def run(b, mode, w, h, cpus):
    print(f'{mode} player, {w}x{h}, {cpus + 1} players')
    ctx, pg = await new_ctx(b, mode, w, h)
    await start_table(pg, cpus)
    if not await pg.locator('.sheet h2:has-text("How a turn works")').count(): fail('G6 GUIDE', f'{w}x{h}: first-time guide did not appear')
    else: await way_forward(pg, 'guide'); await tap(pg.locator('.sheet #ok'))
    rows = 0
    for _ in range(3):  # a notice can pop up at the same moment with fast test CPUs; clear it and try again
        while await pg.locator('#okr').count(): await tap(pg.locator('#okr')); await asyncio.sleep(.2)
        await tap(pg.locator('[data-guide=reference]')); await asyncio.sleep(.3)
        rows = await pg.evaluate("() => [...document.querySelectorAll('.sheet .rrow .rt span')].map(e => e.innerText.trim()).filter(Boolean).length")
        if rows == 10: break
    if rows != 10: fail('G5 REFERENCE', f'{w}x{h}: Cards explains {rows}/10 cards')
    if await pg.locator('.sheet #cl').count(): await tap(pg.locator('.sheet #cl'))
    rounds, state, t_end, steps, taught = 0, {}, time.time() + 200, 0, set()
    while time.time() < t_end and rounds < 2:
        if await pg.locator('#okr').count(): await way_forward(pg, 'notice'); await tap(pg.locator('#okr')); continue
        if await pg.locator('[data-k]').count():
            await way_forward(pg, 'chancellor'); await tap(pg.locator('[data-k]').nth(0)); await way_forward(pg, 'chancellor chosen'); await tap(pg.locator('.sheet #ok')); continue
        if await pg.locator('#nx').count(): await way_forward(pg, 'round end'); rounds += 1; await tap(pg.locator('#nx')); continue
        r = await top_checks(pg, f'{mode} {w}x{h} step {steps}', mode); steps += 1
        if r['phase'] == 'play' and r['mine'] and not r['sel']:
            if mode == 'new':
                for c in set(r['hand']):
                    name = ['Spy', 'Guard', 'Priest', 'Baron', 'Handmaid', 'Prince', 'Chancellor', 'King', 'Countess', 'Princess'][c]
                    if c not in taught:
                        if not any(f'New card: {name}' in n for n in r['notes']): fail('G9 TEACHING', f'{w}x{h}: first time holding {name}, no note explained it')
                        taught.add(c)
            await play_turn(pg, f'{mode} {w}x{h}', mode, state)
        await asyncio.sleep(.25)
    await ctx.close()

async def memory_check(b):
    print('memory: Priest peek is remembered on the seat')
    ctx, pg = await new_ctx(b, 'pro', 390, 844)
    await pg.goto(BASE.replace('&cpu=fast', '')); await pg.fill('#nm', 'New Player'); await tap(pg.locator('#create'))  # normal CPU speed, so the peeked card stays put
    await pg.wait_for_function("() => window.__ll && window.__ll.net.view", timeout=15000)
    for _ in range(2): await tap(pg.locator('#addbot'))
    await tap(pg.locator('#start')); await asyncio.sleep(.8)
    if await pg.locator('.sheet #ok').count(): await tap(pg.locator('.sheet #ok'))
    for _ in range(200):
        if await pg.locator('#okr').count(): await tap(pg.locator('#okr'))
        if await pg.evaluate("() => { const v = window.__ll.net.view; return v.phase === 'play' && v.turn === window.__ll.myId && v.stage === 'play' }"): break
        await asyncio.sleep(.3)
    await pg.evaluate("() => { const L = window.__ll, s = L.net.state; s.hands[L.myId] = [2, 3]; for (const id in s.prot) s.prot[id] = false; L.push(); }")
    await asyncio.sleep(.4)
    while await pg.locator('#okr').count(): await tap(pg.locator('#okr')); await asyncio.sleep(.2)
    await tap(pg.locator('.hand .card').nth(0)); await tap(pg.locator('.seat[data-t]').first)
    target = await pg.evaluate("() => document.querySelector('.seat.tgt')?.dataset.p")
    if not target: fail('G12 MEMORY', 'could not aim the Priest at a seat'); await ctx.close(); return
    await tap(pg.locator('#go')); await asyncio.sleep(.8)
    if await pg.locator('#okr').count(): await tap(pg.locator('#okr'))
    await asyncio.sleep(.3)
    truth = await pg.evaluate(f"() => window.__ll.net.state.hands['{target}'][0]")
    name = ['Spy', 'Guard', 'Priest', 'Baron', 'Handmaid', 'Prince', 'Chancellor', 'King', 'Countess', 'Princess'][truth]
    saw = await pg.evaluate(f"() => document.querySelector('.seat[data-p=\"{target}\"] [data-guide=saw]')?.innerText || ''")
    if name not in saw: fail('G12 MEMORY', f'after peeking, seat shows {saw!r}, expected {name}')
    await ctx.close()

async def guide_once(b):
    ctx, pg = await new_ctx(b, 'new', 390, 844)
    for game in (1, 2):
        await start_table(pg, 0)
        shown = await pg.locator('.sheet h2:has-text("How a turn works")').count() > 0
        if game == 1 and not shown: fail('G6 GUIDE', 'guide not shown on first game')
        if game == 2 and shown: fail('G6 GUIDE', 'guide shown again on second game')
        if shown: await tap(pg.locator('.sheet #ok'))
        await pg.evaluate("() => { for (const k of Object.keys(localStorage)) if (k.startsWith('ll2_host_')) localStorage.removeItem(k) }")
    await ctx.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for m, w, h, c in RUNS: await run(b, m, w, h, c)
        await memory_check(b); await guide_once(b)
        await b.close()
    print(f'\n{len(fails)} guidance problem(s)')
    if fails: raise SystemExit(1)
asyncio.run(main())
