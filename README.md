# Love Letter — friends' table

A mobile-first web version of the card game **Love Letter** (2019 edition rules) for 2–6 players.
Everyone plays on their own phone, from anywhere, with no accounts or app installs. Empty seats can be filled with CPU players.

**Play:** https://love-letter-friends.vercel.app

> This is an unofficial fan project for playing with friends. It is not affiliated with or endorsed by the publishers of Love Letter, and "Love Letter" is their trademark. The rules text is original, and the card and player art was generated for this project with an AI image model (ChatGPT).

## Screenshots

<p><img src="docs/screenshots/08-table-landscape.webp" width="560" alt="The table with the phone held sideways"> <img src="docs/screenshots/09-table-portrait.webp" width="180" alt="The table with the phone upright"></p>

Turn the phone sideways for the full table; held upright it shows the same table, stacked. The older screenshots below show the earlier design.

Captured on the live site on an iPhone-sized screen, during a real game with a friend and two CPU players.

<table>
<tr><td><img src="docs/screenshots/01-home.webp" width="200" alt="Create or join a table"></td><td><img src="docs/screenshots/02-lobby.webp" width="200" alt="Lobby with a friend and CPU players"></td><td><img src="docs/screenshots/03-your-turn.webp" width="200" alt="Your turn"></td><td><img src="docs/screenshots/04-play-guard.webp" width="200" alt="Playing a Guard: pick a player, guess a card"></td></tr>
<tr><td align="center"><sub>Create or join a table</sub></td><td align="center"><sub>Lobby with a friend and CPU players</sub></td><td align="center"><sub>Your turn</sub></td><td align="center"><sub>Playing a Guard: pick a player, guess a card</sub></td></tr>
<tr><td><img src="docs/screenshots/05-chancellor.webp" width="200" alt="Chancellor: keep one, return two"></td><td><img src="docs/screenshots/06-reference.webp" width="200" alt="Reference card with unseen counts"></td><td><img src="docs/screenshots/07-round-end.webp" width="200" alt="End of a round"></td></tr>
<tr><td align="center"><sub>Chancellor: keep one, return two</sub></td><td align="center"><sub>Reference card with unseen counts</sub></td><td align="center"><sub>End of a round</sub></td></tr>
</table>

## How to play

1. One person opens the link, enters a name and taps **Create a table**.
2. They share the 4-letter code or the invite link. Friends open it on their phones and join.
3. The host can add CPU players (🤖 Raja Vikram, Rani Padmavati, …) to fill seats, then taps **Deal the cards**.

The screen is laid out like a table: players sit around an oval with their portrait, name and hearts, the deck and the last card played are in the middle, and the cards each player has played sit by their seat; tap a seat to see what they did this round. To play, tap a card, then tap the player you're aiming at. **📖 Cards** is always on screen.

Each phone picks **New to Love Letter** (cards are explained the first times you hold or see them, plus a "compare my 2 cards" helper) or **I've played before** (just the table). **Practice against 3 CPUs** starts a solo game.
First to 6/5/4/3/3 tokens (for 2/3/4/5–6 players) wins.

## How it works

- **Host-authoritative.** The host's phone runs the rules engine (`src/engine.js`) and holds the real deck. Each player is sent only their own view, so nobody can see another player's hand.
- **Transport.** Phones talk through four free public MQTT relays at once (EMQX, HiveMQ, Mosquitto, Eclipse). Messages go out on all of them and duplicates are dropped, so the game keeps working while any one relay is reachable.
- **End-to-end encryption.** Each player agrees a key with the host (ECDH P-256 → AES-GCM), so the public relays only see ciphertext. A seat is bound to its player's key, so nobody can take over someone else's seat.
- **Resilience.** Pages reconnect by themselves. Actions sent while the host's phone is asleep are resent when it comes back. The host's game is saved locally and resumes after a reload.
- **CPU players** run on the host's phone and decide only from what their own seat could see.

Known limits: the host's screen has to stay on, and the public relays come with no uptime guarantee. A proper game server (for example Vercel Functions WebSockets plus Redis) would remove both.

## Project layout

```
src/index.src.html   the whole UI (HTML, CSS and app code)
src/engine.js        rules engine, CPU logic, per-player view redaction (pure JS, no DOM)
art/                 card portraits (c0–c9) and player avatars (a0–a7), webp
scripts/build.py     builds deploy/ and dist/
deploy/              what Vercel serves (libraries and fonts from jsDelivr, pinned, with SRI)
dist/                love-letter.html, one self-contained file (gitignored, build it)
tests/               engine + CPU tests (Node), browser tests (Playwright)
```

## Develop

```bash
npm install
npm run build          # deploy/ and dist/love-letter.html
npm test               # 3,000 simulated games + 2,000 CPU games + Chancellor deck-order check
```

Browser tests run against a local MQTT broker:

```bash
pip install playwright && playwright install chromium
npm run serve:test                         # in one terminal
python3 tests/browser/multiplayer.py 5     # full 5-phone game: sync, privacy, reload recovery
python3 tests/browser/layout.py            # nothing overflows at 280–430px wide
python3 tests/browser/stress.py 4          # plays only by tapping/scrolling; fails on HANG, DEAD_TAP, BLOCKED, NO_SCROLL, STALL, JS_ERROR
python3 tests/browser/guidance.py          # clarity for new and experienced players (G1–G12, see the file header)
python3 tests/browser/tutorial.py          # a first-timer who only taps what glows must finish "Learn to play"
python3 tests/browser/landscape.py         # phone turned sideways: whole table fits, no overlaps, no scrolling (4 and 6 players)
```

Add `&cpu=fast` to a test URL to make CPU players move instantly (the tests do this); real games keep the 3–4 second pause.

Run all of these before every deploy. `stress.py` and `guidance.py` exist because of real problems players hit:
a CSS rule that stopped finger scrolling and left people stuck at the bottom of the page, and new players not knowing what to do next.

Open `http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888` to play against the local broker.
The `mq` parameter (comma-separated for several) overrides the relay list.

## Deploy

`deploy/` is a static site. With the Vercel CLI:

```bash
cd deploy && npx vercel --prod
```

Or import this repo at vercel.com/new and set the output directory to `deploy`.
