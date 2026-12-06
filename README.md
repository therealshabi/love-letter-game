# Love Letter — friends' table

A mobile-first web version of the card game **Love Letter** (2019 edition rules) for 2–6 players.
Everyone plays on their own phone, from anywhere, with no accounts or app installs. Empty seats can be filled with CPU players.

**Play:** https://love-letter-friends.vercel.app

> This is an unofficial fan project for playing with friends. It is not affiliated with or endorsed by the publishers of Love Letter, and "Love Letter" is their trademark. The card art and rules text here are original.

## How to play

1. One person opens the link, enters a name and taps **Create a table**.
2. They share the 4-letter code or the invite link. Friends open it on their phones and join.
3. The host can add CPU players (🤖 Raja Vikram, Rani Padmavati, …) to fill seats, then taps **Deal the cards**.

Every player has an on-screen reference card listing each card's power and how many are still unseen.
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
```

Open `http://127.0.0.1:8081/?mq=ws://127.0.0.1:8888` to play against the local broker.
The `mq` parameter (comma-separated for several) overrides the relay list.

## Deploy

`deploy/` is a static site. With the Vercel CLI:

```bash
cd deploy && npx vercel --prod
```

Or import this repo at vercel.com/new and set the output directory to `deploy`.
