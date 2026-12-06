const E = require('../src/engine.js');
const assert = require('assert');
function cardsInPlay(s) {
  let n = s.deck.length + (s.aside === null ? 0 : 1) + s.faceUp.length;
  for (const id in s.hands) n += s.hands[id].length + s.discards[id].length;
  return n;
}
let games = 0, rounds = 0, spyBonus = 0, chanc = 0, ties = 0;
for (let g = 0; g < 3000; g++) {
  const n = 2 + (g % 5);
  let s = E.create('p0', 'P0');
  for (let i = 1; i < n; i++) s = (E.addPlayer(s, 'p' + i, 'P' + i), s);
  let r = E.apply(s, 'p0', { t: 'start' }); assert(r.ok, r.err); s = r.state;
  let steps = 0;
  while (s.phase !== 'gameOver') {
    if (++steps > 5000) throw new Error('stuck');
    if (s.phase === 'roundEnd') { rounds++; if (s.roundResult.spy) spyBonus++; if (s.roundResult.winners.length > 1) ties++; r = E.apply(s, 'p0', { t: 'next' }); assert(r.ok, r.err); s = r.state; continue; }
    assert.strictEqual(cardsInPlay(s), 21);
    const me = s.turn; const hand = s.hands[me];
    if (s.stage === 'chancellor') {
      chanc++; assert(hand.length >= 2 && hand.length <= 3);
      const keep = Math.floor(Math.random() * hand.length);
      r = E.apply(s, me, { t: 'chancellor', keep }); assert(r.ok, r.err); s = r.state; continue;
    }
    assert.strictEqual(hand.length, 2);
    // wrong player can't act
    const other = s.players.find((p) => p.id !== me).id;
    assert(!E.apply(s, other, { t: 'play', card: hand[0] }).ok);
    let choices = E.mustPlayCountess(hand) ? [8] : hand;
    if (E.mustPlayCountess(hand)) assert(!E.apply(s, me, { t: 'play', card: hand.find((c) => c !== 8), target: null }).ok);
    const card = choices[Math.floor(Math.random() * choices.length)];
    const ts = E.validTargets(s, me, card);
    const target = ts.length ? ts[Math.floor(Math.random() * ts.length)] : null;
    const guess = [0, 2, 3, 4, 5, 6, 7, 8, 9][Math.floor(Math.random() * 9)];
    r = E.apply(s, me, { t: 'play', card, target, guess }); assert(r.ok, r.err + ' ' + card); s = r.state;
    // redaction check
    const v = E.viewFor(s, me);
    for (const id in v.hands) if (id !== me && s.phase === 'play') assert(v.hands[id].every((c) => c === -1));
    assert(!('deck' in v));
  }
  rounds++; games++;
  assert(s.gameWinners.length >= 1);
  for (const w of s.gameWinners) assert(s.players.find((p) => p.id === w).tokens >= E.TOKENS_TO_WIN[n]);
}
// kick mid-game
let s = E.create('a', 'A'); E.addPlayer(s, 'b', 'B'); E.addPlayer(s, 'c', 'C');
s = E.apply(s, 'a', { t: 'start' }).state;
const victim = s.turn === 'a' ? 'b' : s.turn;
s = E.apply(s, 'a', { t: 'kick', id: victim }).state;
assert(s.out[victim] && s.turn !== victim);
assert.strictEqual(cardsInPlay(s), 21);
console.log({ games, rounds, spyBonus, chanc, ties });
// Chancellor: last entry of `bottom` must end up at the very bottom of the deck
{ let s = E.create('a','A'); E.addPlayer(s,'b','B'); s = E.apply(s,'a',{t:'start'}).state;
  s.turn='a'; s.stage='chancellor'; s.hands.a=[9,3,4]; const before=s.deck.length;
  s = E.apply(s,'a',{t:'chancellor',keep:0,bottom:[1,2]}).state;
  assert.deepStrictEqual(s.deck.slice(0,2),[4,3]); assert.deepStrictEqual(s.hands.a,[9]); console.log('chancellor order ok'); }
