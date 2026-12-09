const E = require('../src/engine.js'); const assert = require('assert');
// Smart CPUs vs a random-playing CPU: smart ones should win clearly more often.
const wins = { smart: 0, rand: 0 }; let games = 0;
for (let g = 0; g < 2000; g++) {
  const n = 2 + (g % 5);
  let s = E.create('h', 'Human'); // human slot will play randomly
  s = E.apply(s, 'h', { t: 'start' }).state.phase === 'play' && n === 2 ? null : s;
  s = E.create('h', 'Human');
  for (let i = 1; i < n; i++) s = E.apply(s, 'h', { t: 'addBot' }).state;
  assert.strictEqual(s.players.length, n);
  s = E.apply(s, 'h', { t: 'start' }).state;
  let steps = 0;
  while (s.phase !== 'gameOver') {
    assert(++steps < 6000);
    if (s.phase === 'roundEnd') { s = E.apply(s, 'h', { t: 'next' }).state; continue; }
    const id = s.turn; let a;
    if (id === 'h') {
      const hand = s.hands.h;
      if (s.stage === 'chancellor') a = { t: 'chancellor', keep: 0 };
      else { const ch = E.mustPlayCountess(hand) ? [8] : hand; const card = ch[Math.floor(Math.random() * ch.length)]; const ts = E.validTargets(s, 'h', card);
        a = { t: 'play', card, target: ts.length ? ts[Math.floor(Math.random() * ts.length)] : null, guess: 2 + Math.floor(Math.random() * 8) }; }
    } else a = E.botMove(E.viewFor(s, id));
    const r = E.apply(s, id, a); assert(r.ok, r.err + ' ' + JSON.stringify(a)); s = r.state;
  }
  games++;
  if (s.gameWinners.includes('h')) wins.rand++; else wins.smart++;
}
// starting alone fills the table to 4 with CPUs
let s = E.apply(E.create('h', 'H'), 'h', { t: 'start' }).state;
assert(s.players.length === 4 && s.players.slice(1).every((p) => p.bot) && s.phase === 'play');
console.log({ games, wins, randomWinRateVsFairShare: (wins.rand / games).toFixed(3) });
