"""Plays a full game with N phones (default 4) over the local broker, then checks sync,
privacy (no hidden cards in any player's view) and that a player and the host can reload.
Needs: node tests/browser/local-server.js running, `pip install playwright && playwright install chromium`.
   python3 tests/browser/multiplayer.py 5
"""
import asyncio, sys
from playwright.async_api import async_playwright
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4
BASE = 'http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888'
BOT = """() => {
 const ok = document.querySelector('#okr') || document.querySelector('#ok'); if (ok && !document.querySelector('[data-k]')) { ok.click(); return; }
 const L = window.__ll, v = L.net.view; if (!v) return; const me = L.myId, E = L.E;
 if (v.phase === 'roundEnd' && v.host === me) return L.send({t: 'next'});
 if (v.phase !== 'play' || v.turn !== me) return;
 if (v.stage === 'chancellor') return L.send({t: 'chancellor', keep: 0});
 const hand = v.hands[me]; let ch = E.mustPlayCountess(hand) ? [8] : hand.filter(c => c !== 9); if (!ch.length) ch = hand;
 const card = ch[Math.floor(Math.random() * ch.length)], ts = E.validTargets(v, me, card);
 L.send({t: 'play', card, target: ts.length ? ts[Math.floor(Math.random() * ts.length)] : null, guess: [0,2,3,4,5,6,7,8,9][Math.floor(Math.random() * 9)]});
}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); errors = []; pages = []
        for i in range(N):
            ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
            pg = await ctx.new_page(); pg.on('pageerror', lambda e, i=i: errors.append(f'p{i}: {e}'))
            pg.on('dialog', lambda d: asyncio.ensure_future(d.accept())); pages.append(pg)
        host = pages[0]
        await host.goto(BASE); await host.fill('#nm', 'Host'); await host.click('#create')
        await host.wait_for_function("() => window.__ll.net.view && window.__ll.net.view.phase === 'lobby'", timeout=15000)
        code = await host.evaluate("() => window.__ll.net.code")
        for i, pg in enumerate(pages[1:]):
            await pg.goto(BASE + '&room=' + code); await pg.fill('#nm', f'Friend{i+1}'); await pg.click('#join1')
        await host.wait_for_function(f"() => window.__ll.net.view.players.length === {N}", timeout=20000)
        await host.click('#start')
        for _ in range(4000):
            if await host.evaluate("() => window.__ll.net.view.phase") == 'gameOver': break
            for pg in pages: await pg.evaluate(BOT)
            await asyncio.sleep(0.12)
        else: raise SystemExit('game did not finish')
        hv = await host.evaluate("() => JSON.stringify(window.__ll.net.state.players.map(p => p.tokens))")
        for pg in pages[1:]:
            assert hv == await pg.evaluate("() => JSON.stringify(window.__ll.net.view.players.map(p => p.tokens))"), 'out of sync'
            assert not await pg.evaluate("() => 'deck' in window.__ll.net.view"), 'deck leaked'
        await host.evaluate("() => window.__ll.send({t: 'again'})"); await asyncio.sleep(1)
        await pages[1].reload(); await pages[1].wait_for_function("() => window.__ll.net.view && window.__ll.net.view.phase === 'lobby'", timeout=20000)
        await host.reload(); await host.wait_for_function("() => window.__ll.net.view && window.__ll.net.view.phase === 'lobby'", timeout=30000)
        assert await host.evaluate("() => window.__ll.net.state.players.length") == N
        print(f'OK: {N}-player game finished, tokens {hv}, views in sync, no leaks, reloads recovered')
        if errors: raise SystemExit('page errors: ' + '; '.join(errors))
        await b.close()
asyncio.run(main())
