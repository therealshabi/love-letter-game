// Love Letter (2019 edition rules) — pure game engine. Host-authoritative.
const Engine = (() => {
  const CARDS = {
    0: { name: 'Spy', count: 2, text: 'No effect now. At round end, if you are the only player left who played a Spy, gain 1 ♥.' },
    1: { name: 'Guard', count: 6, text: 'Choose another player and name a non-Guard card. If they hold it, they are out of the round.' },
    2: { name: 'Priest', count: 2, text: 'Choose another player and secretly look at their hand.' },
    3: { name: 'Baron', count: 2, text: 'Choose another player. Secretly compare hands; the lower card is out of the round.' },
    4: { name: 'Handmaid', count: 2, text: 'Until your next turn, other players cannot choose you for their card effects.' },
    5: { name: 'Prince', count: 2, text: 'Choose any player (including yourself). They discard their hand and draw a new card.' },
    6: { name: 'Chancellor', count: 2, text: 'Draw 2 cards. Keep 1 of your 3 and put the other 2 at the bottom of the deck.' },
    7: { name: 'King', count: 1, text: 'Choose another player and trade hands with them.' },
    8: { name: 'Countess', count: 1, text: 'No effect, but if you hold the King or a Prince, you must play the Countess.' },
    9: { name: 'Princess', count: 1, text: 'If you play or discard the Princess, you are out of the round.' },
  };
  const TOKENS_TO_WIN = { 2: 6, 3: 5, 4: 4, 5: 3, 6: 3 };
  const TARGETED = new Set([1, 2, 3, 5, 7]);
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const nm = (s, id) => (s.players.find((p) => p.id === id) || { name: '?' }).name;
  const cn = (c) => CARDS[c].name;

  function shuffle(a) {
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }
  function fullDeck() { const d = []; for (const k in CARDS) for (let i = 0; i < CARDS[k].count; i++) d.push(+k); return d; }

  const okAv = (a) => (Number.isInteger(a) && a >= 0 && a < 8 ? a : null); // portrait picked by the player, or null = initial only
  function create(hostId, hostName, av) {
    return { phase: 'lobby', host: hostId, players: [{ id: hostId, name: hostName, tokens: 0, av: okAv(av) }], round: 0, seq: 0, log: [], reveals: [], rules: { princessCatch: true },
      deck: [], aside: null, faceUp: [], hands: {}, discards: {}, out: {}, prot: {}, turn: null, stage: null, lastWinners: [], roundResult: null, gameWinners: [], left: {} };
  }
  function log(s, text) { s.seq++; s.log.push({ n: s.seq, text }); if (s.log.length > 60) s.log.shift(); }
  function reveal(s, to, data) { s.seq++; const dl = {}; for (const id in s.discards) dl[id] = s.discards[id].length; s.reveals.push({ n: s.seq, to, round: s.round, dl, ...data }); if (s.reveals.length > 30) s.reveals.shift(); }

  const alive = (s) => s.players.filter((p) => !s.out[p.id]).map((p) => p.id);
  // table rule (on unless the host turns it off): a Guard who catches the Princess wins the round on the spot
  const princessCatch = (s) => !(s.rules && s.rules.princessCatch === false);

  function addPlayer(s, id, name, av) {
    const was = s.players.find((p) => p.id === id);
    if (was) { was.name = name; if (av !== undefined) was.av = okAv(av); return { ok: true }; }
    if (s.phase !== 'lobby') return { ok: false, err: 'Game already started' };
    if (s.players.length >= 6) return { ok: false, err: 'Table is full (6 players)' };
    s.players.push({ id, name, tokens: 0, av: okAv(av) }); log(s, `${name} joined the table.`);
    return { ok: true };
  }

  const BOT_NAMES = ['Raja Vikram', 'Rani Padmavati', 'Nawab Asif', 'Rajkumari Meera', 'Kunwar Arjun', 'Begum Noor', 'Thakur Ranveer', 'Diwan Harish'];
  // portraits art/a0..a7: women 0,2,5,7 · men 1,3,4,6 — CPUs get one that matches their name
  const BOT_WOMEN = new Set(['Rani Padmavati', 'Rajkumari Meera', 'Begum Noor']);
  function addBot(s) {
    const used = new Set(s.players.map((p) => p.name));
    const name = BOT_NAMES.find((n) => !used.has(n)) || 'CPU ' + s.players.length;
    let id; do { id = 'cpu-' + Math.random().toString(36).slice(2, 8); } while (s.players.find((p) => p.id === id));
    const taken = new Set(s.players.map((p) => p.av)), pool = BOT_WOMEN.has(name) ? [0, 2, 5, 7] : [1, 3, 4, 6];
    const av = pool.find((a) => !taken.has(a)); // none left: plain initial
    s.players.push({ id, name, tokens: 0, bot: true, av: av ?? null }); log(s, `${name} (CPU) joined the table.`);
  }

  // ---------- CPU player: decides only from what its own view shows ----------
  function botKnowledge(v) {
    const me = v.me, known = {};
    for (const r of v.reveals) {
      if (r.round !== v.round) continue;
      if (r.kind === 'priest') known[r.who] = { card: r.card, dl: r.dl[r.who] };
      if (r.kind === 'baron') { const o = r.a === me ? r.b : r.a; known[o] = { card: r.a === me ? r.bc : r.ac, dl: r.dl[o] }; }
      if (r.kind === 'king') { const o = r.a === me ? r.b : r.a; known[o] = { card: r.a === me ? r.ac : r.bc, dl: (r.dl[o] || 0) + (r.a === me ? 0 : 1) }; }
    }
    for (const id in known) {
      const k = known[id];
      if (v.out[id] || (v.discards[id] || []).slice(k.dl).includes(k.card)) delete known[id];
    }
    return known;
  }
  function unseenFor(v) {
    const left = {}; for (const k in CARDS) left[k] = CARDS[k].count;
    for (const id in v.discards) for (const c of v.discards[id]) left[c]--;
    for (const c of v.faceUp) left[c]--; for (const c of v.hands[v.me] || []) left[c]--;
    return left;
  }
  function botMove(v) {
    const me = v.me, hand = v.hands[me];
    const known = botKnowledge(v), left = unseenFor(v);
    const tok = (id) => (v.players.find((p) => p.id === id) || { tokens: 0 }).tokens;
    if (v.stage === 'chancellor') {
      let keep = 0; hand.forEach((c, i) => { if (c > hand[keep]) keep = i; });
      return { t: 'chancellor', keep };
    }
    if (mustPlayCountess(hand)) return { t: 'play', card: 8, target: null };
    const lateGame = v.deckCount <= 3;
    const pickTarget = (ts, pref) => ts.slice().sort((a, b) => pref(b) - pref(a))[0];
    const options = [];
    for (const card of new Set(hand)) {
      const keep = hand[hand.indexOf(card) === 0 ? 1 : 0];
      const ts = validTargets(v, me, card);
      const others = ts.filter((id) => id !== me);
      let score = keep * (lateGame ? 1.2 : 0.4), target = null, guess;
      const leaderPref = (id) => tok(id) * 2 + Math.random();
      switch (card) {
        case 9: score = -1000; break;
        case 0: score += 3; break;
        case 1: {
          if (!others.length) { score += 0.5; break; }
          const sure = others.find((id) => known[id] && known[id].card !== 1);
          if (sure) { target = sure; guess = known[sure].card; score += 40; break; }
          target = pickTarget(others, leaderPref);
          let best = 0, bestW = -1, tot = 0;
          for (const g of [0, 2, 3, 4, 5, 6, 7, 8, 9]) tot += Math.max(0, left[g]);
          for (const g of [0, 2, 3, 4, 5, 6, 7, 8, 9]) { const w = Math.max(0, left[g]) * (g === 9 && princessCatch(v) ? 2.5 : 1) + g * 0.05; if (w > bestW) { bestW = w; best = g; } }
          guess = best; score += 4 + (tot ? 10 * Math.max(0, left[best]) / tot : 0); break;
        }
        case 2: target = others.length ? pickTarget(others.filter((id) => !known[id]).concat(others), leaderPref) : null; score += others.length ? 4 : 0.5; break;
        case 3: {
          if (!others.length) { score += 0.5; break; }
          const win = others.find((id) => known[id] && known[id].card < keep);
          const lose = others.find((id) => known[id] && known[id].card > keep);
          if (win) { target = win; score += 30; break; }
          target = pickTarget(others.filter((id) => id !== lose).length ? others.filter((id) => id !== lose) : others, leaderPref);
          score += keep >= 6 ? 6 : keep >= 4 ? 1 : -6; break;
        }
        case 4: score += 5; break;
        case 5: {
          const princess = others.find((id) => known[id] && known[id].card === 9);
          if (princess) { target = princess; score += 50; break; }
          if (others.length) { const hi = others.find((id) => known[id] && known[id].card >= 6); target = hi || pickTarget(others, leaderPref); score += hi ? 8 : 3; }
          else { target = me; score += keep <= 2 ? 1 : -8; if (keep === 9) score = -500; }
          break;
        }
        case 6: score += v.deckCount ? 4 : 1; break;
        case 7: {
          if (!others.length) { score += 0.5; break; }
          target = pickTarget(others, (id) => (known[id] ? known[id].card * 3 : 0) + leaderPref(id));
          score += keep <= 3 ? 3 : -4 - keep; if (known[target] && known[target].card > keep) score += 10; break;
        }
        case 8: score += 2; break;
      }
      if (TARGETED.has(card) && !ts.length) target = null;
      options.push({ score: score + Math.random() * 0.5, a: { t: 'play', card, target, guess } });
    }
    options.sort((x, y) => y.score - x.score);
    return options[0].a;
  }

  function startRound(s) {
    s.round++; s.phase = 'play'; s.roundResult = null; s.last = null; s.history = [];
    if (s.rig) { // scripted deal (tutorial): pops = [aside, one card per player in seat order, then draws in order]
      const rest = fullDeck(); for (const c of s.rig.pops) rest.splice(rest.indexOf(c), 1);
      s.deck = shuffle(rest).concat([...s.rig.pops].reverse());
    } else s.deck = shuffle(fullDeck());
    s.aside = s.deck.pop(); s.faceUp = [];
    if (s.players.length === 2) s.faceUp = [s.deck.pop(), s.deck.pop(), s.deck.pop()];
    s.hands = {}; s.discards = {}; s.out = {}; s.prot = {};
    for (const p of s.players) { s.hands[p.id] = [s.deck.pop()]; s.discards[p.id] = []; s.out[p.id] = !!s.left[p.id]; }
    let first;
    const lw = s.lastWinners.filter((id) => !s.out[id] && s.players.find((p) => p.id === id));
    if (lw.length) first = lw[Math.floor(Math.random() * lw.length)];
    else { const a = alive(s); first = a[Math.floor(Math.random() * a.length)]; }
    if (s.rig) { first = s.players[s.rig.first].id; delete s.rig; }
    log(s, `— Round ${s.round} begins. ${nm(s, first)} goes first. —`);
    beginTurn(s, first);
  }

  function beginTurn(s, id) {
    s.turn = id; s.stage = 'play'; s.prot[id] = false;
    s.hands[id].push(s.deck.pop());
  }

  function eliminate(s, id, why) {
    s.out[id] = true; s.prot[id] = false;
    for (const c of s.hands[id]) s.discards[id].push(c);
    s.hands[id] = [];
    log(s, `💔 ${nm(s, id)} is out of the round${why ? ' (' + why + ')' : ''}.`);
  }

  function validTargets(s, actor, card) {
    if (!TARGETED.has(card)) return [];
    return s.players.map((p) => p.id).filter((id) => !s.out[id] && (id === actor ? card === 5 : !s.prot[id]));
  }

  function mustPlayCountess(hand) { return hand.includes(8) && (hand.includes(5) || hand.includes(7)); }

  function apply(s0, actor, a) {
    const s = clone(s0);
    const r = applyMut(s, actor, a);
    return r && r.err ? { ok: false, err: r.err, state: s0 } : { ok: true, state: s };
  }

  function applyMut(s, actor, a) {
    const isHost = actor === s.host;
    switch (a.t) {
      case 'addBot': {
        if (!isHost) return { err: 'Only the host can add CPU players' };
        if (s.phase !== 'lobby') return { err: 'Game already started' };
        if (s.players.length >= 6) return { err: 'Table is full (6 players)' };
        addBot(s); return;
      }
      case 'start':
        if (!isHost) return { err: 'Only the host can start' };
        if (s.phase !== 'lobby') return { err: 'Already started' };
        // alone with CPUs? make it a real table of 4. Friends together can play as few as 2.
        // (the scripted tutorial deals for exactly its own seats, so it is never topped up)
        while (s.players.length < (s.players.filter((p) => !p.bot).length < 2 && !s.rig ? 4 : 2)) addBot(s);
        s.players.forEach((p) => (p.tokens = 0));
        s.goal = TOKENS_TO_WIN[s.players.length];
        log(s, `Game on! First to ${s.goal} favor tokens wins.`);
        startRound(s); return;
      case 'rule': {
        if (!isHost) return { err: 'Only the host can change table rules' };
        if (a.key !== 'princessCatch') return { err: 'Unknown rule' };
        s.rules = { ...(s.rules || {}), princessCatch: !!a.on };
        log(s, a.on ? '📜 Table rule on: catch the Princess with a Guard and you win the round.' : '📜 Table rule off: catching the Princess only knocks her holder out.');
        return;
      }
      case 'next':
        if (!isHost) return { err: 'Only the host can deal the next round' };
        if (s.phase !== 'roundEnd') return { err: 'Round not finished' };
        startRound(s); return;
      case 'again':
        if (!isHost) return { err: 'Only the host can restart' };
        if (s.phase !== 'gameOver') return { err: 'Game not over' };
        s.players = s.players.filter((p) => !s.left[p.id]); s.left = {};
        s.phase = 'lobby'; s.round = 0; s.lastWinners = []; s.gameWinners = []; s.roundResult = null; s.turn = null;
        s.players.forEach((p) => (p.tokens = 0)); log(s, 'New game — waiting for the host to start.'); return;
      case 'leave': a = { t: 'kick', id: actor }; // falls through
      case 'kick': {
        if (!isHost && a.id !== actor) return { err: 'Only the host can remove players' };
        if (a.id === s.host) return { err: "Can't remove the host" };
        const p = s.players.find((x) => x.id === a.id); if (!p) return { err: 'No such player' };
        if (s.phase === 'lobby') { s.players = s.players.filter((x) => x.id !== a.id); log(s, `${p.name} left the table.`); return; }
        s.left[a.id] = true;
        log(s, `${p.name} left the game.`);
        if (s.phase === 'play' && !s.out[a.id]) {
          const wasTurn = s.turn === a.id;
          if (wasTurn && s.stage === 'chancellor') { const h = s.hands[a.id]; while (h.length > 1) s.deck.unshift(h.pop()); }
          eliminate(s, a.id, 'left');
          if (wasTurn || alive(s).length <= 1) endTurn(s, a.id);
        }
        return;
      }
      case 'play': return play(s, actor, a);
      case 'chancellor': return chancellor(s, actor, a);
      default: return { err: 'Unknown action' };
    }
  }

  function play(s, actor, a) {
    if (s.phase !== 'play' || s.turn !== actor || s.stage !== 'play') return { err: "It's not your turn" };
    const hand = s.hands[actor];
    const card = a.card;
    const idx = hand.indexOf(card);
    if (idx < 0) return { err: "You don't hold that card" };
    if (mustPlayCountess(hand) && card !== 8) return { err: 'You must play the Countess' };
    const targets = validTargets(s, actor, card);
    let target = a.target ?? null;
    if (TARGETED.has(card)) {
      if (targets.length === 0) target = null;
      else if (!targets.includes(target)) return { err: 'Choose a valid player' };
    }
    if (card === 1 && target && !(Number.isInteger(a.guess) && a.guess !== 1 && a.guess >= 0 && a.guess <= 9)) return { err: 'Name a non-Guard card' };
    const seq0 = s.seq;
    hand.splice(idx, 1); s.discards[actor].push(card);
    const A = nm(s, actor), T = target ? nm(s, target) : null;
    const noEffect = () => log(s, `${A} played ${cn(card)} — everyone is protected, no effect.`);

    switch (card) {
      case 0: log(s, `${A} played the Spy.`); break;
      case 1:
        if (!target) { noEffect(); break; }
        log(s, `${A} played Guard on ${T}, guessing ${cn(a.guess)} (${a.guess}).`);
        if (s.hands[target][0] === a.guess) { log(s, `🎯 Correct!`); eliminate(s, target, 'Guard'); if (a.guess === 9 && princessCatch(s)) s.caught = actor; }
        else log(s, `✗ Wrong guess.`);
        break;
      case 2:
        if (!target) { noEffect(); break; }
        log(s, `${A} played Priest and looked at ${T}'s hand.`);
        reveal(s, [actor], { kind: 'priest', who: target, card: s.hands[target][0] });
        break;
      case 3: {
        if (!target) { noEffect(); break; }
        const mine = hand[0], theirs = s.hands[target][0];
        log(s, `${A} played Baron against ${T}.`);
        reveal(s, [actor, target], { kind: 'baron', a: actor, b: target, ac: mine, bc: theirs });
        if (mine > theirs) eliminate(s, target, 'Baron');
        else if (theirs > mine) eliminate(s, actor, 'Baron');
        else log(s, `It's a tie — nobody is out.`);
        break;
      }
      case 4: s.prot[actor] = true; log(s, `${A} played Handmaid and is protected until their next turn.`); break;
      case 5: {
        const discarded = s.hands[target].shift();
        s.discards[target].push(discarded);
        log(s, `${A} played Prince on ${target === actor ? 'themselves' : T}; ${target === actor ? 'they' : T} discarded ${cn(discarded)}.`);
        if (discarded === 9) { eliminate(s, target, 'discarded the Princess'); break; }
        let drew;
        if (s.deck.length) drew = s.deck.pop(); else { drew = s.aside; s.aside = null; }
        s.hands[target].push(drew);
        reveal(s, [target], { kind: 'prince', by: actor, lost: discarded, card: drew });
        break;
      }
      case 6:
        if (!s.deck.length) { log(s, `${A} played Chancellor, but the deck is empty.`); break; }
        { const n = Math.min(2, s.deck.length); for (let i = 0; i < n; i++) hand.push(s.deck.pop());
          log(s, `${A} played Chancellor and drew ${n} card${n > 1 ? 's' : ''}.`); }
        s.stage = 'chancellor';
        recordLast(s, seq0, actor, card, target, a.guess);
        return;
      case 7: {
        if (!target) { noEffect(); break; }
        const mine = hand[0], theirs = s.hands[target][0];
        s.hands[actor] = [theirs]; s.hands[target] = [mine];
        log(s, `${A} played King and traded hands with ${T}.`);
        reveal(s, [actor, target], { kind: 'king', a: actor, b: target, ac: mine, bc: theirs });
        break;
      }
      case 8: log(s, `${A} played the Countess.`); break;
      case 9: log(s, `${A} played the Princess!`); eliminate(s, actor, 'played the Princess'); break;
    }
    recordLast(s, seq0, actor, card, target, card === 1 ? a.guess : null);
    endTurn(s, actor);
  }

  function recordLast(s, seq0, by, card, target, guess) {
    s.last = { n: s.seq, by, card, target, guess: guess ?? null, lines: s.log.filter((l) => l.n > seq0).map((l) => l.text) };
    (s.history = s.history || []).push(clone(s.last));
  }
  function chancellor(s, actor, a) {
    if (s.phase !== 'play' || s.turn !== actor || s.stage !== 'chancellor') return { err: 'Nothing to choose' };
    const hand = s.hands[actor];
    const keep = a.keep, order = a.bottom; // order: indexes, top-most first; the last one ends up at the very bottom
    if (!Number.isInteger(keep) || keep < 0 || keep >= hand.length) return { err: 'Pick a card to keep' };
    const others = hand.map((_, i) => i).filter((i) => i !== keep);
    const ord = Array.isArray(order) && order.length === others.length && others.every((i) => order.includes(i)) ? order : others;
    const kept = hand[keep];
    for (const i of ord) s.deck.unshift(hand[i]);
    s.hands[actor] = [kept];
    log(s, `${nm(s, actor)} kept one card and put ${ord.length} on the bottom of the deck.`);
    if (s.last) { s.last.lines.push(s.log[s.log.length - 1].text); s.last.n = s.seq; if (s.history && s.history.length) s.history[s.history.length - 1] = clone(s.last); }
    s.stage = 'play';
    endTurn(s, actor);
  }

  function endTurn(s, actor) {
    if (s.caught) { const w = s.caught; delete s.caught; return endRound(s, [w], 'princess'); }
    const a = alive(s);
    if (a.length <= 1) return endRound(s, a, 'last');
    if (s.deck.length === 0) {
      const best = Math.max(...a.map((id) => s.hands[id][0]));
      return endRound(s, a.filter((id) => s.hands[id][0] === best), 'showdown');
    }
    const ids = s.players.map((p) => p.id);
    let i = ids.indexOf(actor);
    for (let k = 0; k < ids.length; k++) { i = (i + 1) % ids.length; if (!s.out[ids[i]]) break; }
    beginTurn(s, ids[i]);
  }

  function endRound(s, winners, reason) {
    s.phase = 'roundEnd'; s.turn = null; s.stage = null;
    const spies = alive(s).filter((id) => s.discards[id].includes(0));
    const spy = spies.length === 1 ? spies[0] : null;
    for (const p of s.players) { if (winners.includes(p.id)) p.tokens++; if (p.id === spy) p.tokens++; }
    const names = winners.map((id) => nm(s, id)).join(' & ');
    log(s, reason === 'princess' ? `🏆 ${names} caught the Princess and wins the round!` : reason === 'last' ? `🏆 ${names} is the last one standing and wins the round!` : `🏆 Deck is empty — ${names} wins the round with the highest card!`);
    if (spy) log(s, `🕵️ ${nm(s, spy)} was the only Spy left and gains a bonus token.`);
    s.roundResult = { winners, reason, spy, hands: clone(s.hands), aside: s.aside };
    s.lastWinners = winners;
    const goal = s.goal || TOKENS_TO_WIN[s.players.length];
    const champs = s.players.filter((p) => p.tokens >= goal).map((p) => p.id);
    if (champs.length) { s.phase = 'gameOver'; s.gameWinners = champs; log(s, `👑 ${champs.map((id) => nm(s, id)).join(' & ')} won the Princess's heart!`); }
  }

  // What a given player is allowed to see.
  function viewFor(s, pid) {
    const v = clone(s);
    const showAll = s.phase === 'roundEnd' || s.phase === 'gameOver';
    v.deckCount = s.deck.length; delete v.deck; delete v.rig; delete v.script;
    if (!showAll) v.aside = s.aside === null ? null : -1;
    for (const id in v.hands) if (id !== pid && !showAll) v.hands[id] = v.hands[id].map(() => -1);
    v.reveals = s.reveals.filter((r) => r.to.includes(pid));
    v.me = pid;
    return v;
  }

  return { princessCatch, CARDS, TOKENS_TO_WIN, TARGETED, botMove, botKnowledge, create, addPlayer, apply, viewFor, validTargets, mustPlayCountess, alive, fullDeck };
})();
if (typeof module !== 'undefined') module.exports = Engine;
