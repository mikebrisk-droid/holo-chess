// Rules-engine tests: perft against standard reference counts, SAN, game status, undo.
// Run: node tests/perft.test.mjs
import { Chess, START_FEN } from '../src/chess/engine.js';

let failures = 0;
let passes = 0;
function check(name, cond, detail = '') {
  if (cond) {
    passes++;
  } else {
    failures++;
    console.log(`  FAIL ${name}${detail ? ' — ' + detail : ''}`);
  }
}
function eq(name, actual, expected) {
  const ok = JSON.stringify(actual) === JSON.stringify(expected);
  check(name, ok, ok ? '' : `expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
}
function throws(name, fn) {
  let threw = false;
  try {
    fn();
  } catch {
    threw = true;
  }
  check(name, threw, 'expected an exception');
}

// ---------------------------------------------------------------------------
// Perft
// ---------------------------------------------------------------------------

const PERFT = [
  { name: 'start', fen: START_FEN, counts: [20, 400, 8902, 197281, 4865609] },
  {
    name: 'kiwipete',
    // Standard Kiwipete (note: the e5 knight, '3PN3'; '3P4' would be a different position)
    fen: 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1',
    counts: [48, 2039, 97862, 4085603],
  },
  { name: 'pos3', fen: '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1', counts: [14, 191, 2812, 43238, 674624] },
  {
    name: 'pos4',
    fen: 'r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1',
    counts: [6, 264, 9467, 422333],
  },
  {
    name: 'pos4-mirrored',
    fen: 'r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1',
    counts: [6, 264, 9467, 422333],
  },
  {
    name: 'pos5',
    fen: 'rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8',
    counts: [44, 1486, 62379, 2103487],
  },
  {
    name: 'pos6',
    fen: 'r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10',
    counts: [46, 2079, 89890, 3894594],
  },
];

// PERFT_DEEP=1 adds the slow, deeper reference counts.
if (process.env.PERFT_DEEP) {
  PERFT[0].counts.push(119060324);
  PERFT[1].counts.push(193690690);
  PERFT[2].counts.push(11030083);
  PERFT[3].counts.push(15833292);
  PERFT[5].counts.push(89941194);
}

console.log('Perft' + (process.env.PERFT_DEEP ? ' (deep)' : ''));
let totalNodes = 0;
let totalMs = 0;
for (const t of PERFT) {
  const c = new Chess(t.fen);
  const before = c.fen();
  for (let d = 1; d <= t.counts.length; d++) {
    const t0 = performance.now();
    const n = c.perft(d);
    const ms = performance.now() - t0;
    totalNodes += n;
    totalMs += ms;
    const ok = n === t.counts[d - 1];
    check(`perft ${t.name} d${d}`, ok, `expected ${t.counts[d - 1]}, got ${n}`);
    if (d === t.counts.length) {
      const nps = ms > 0 ? Math.round(n / (ms / 1000)) : 0;
      console.log(
        `  ${ok ? 'ok  ' : 'BAD '} ${t.name.padEnd(14)} d${d} = ${String(n).padStart(8)}  ${ms.toFixed(0).padStart(5)} ms  ${(nps / 1e6).toFixed(2)} Mnps`,
      );
    }
  }
  eq(`perft ${t.name} leaves position intact`, c.fen(), before);
}
console.log(`  total ${totalNodes} nodes in ${totalMs.toFixed(0)} ms = ${(totalNodes / totalMs / 1000).toFixed(2)} Mnps`);

// ---------------------------------------------------------------------------
// FEN
// ---------------------------------------------------------------------------

console.log('FEN');
{
  const fens = [
    START_FEN,
    'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1',
    'rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8',
    'rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3',
  ];
  for (const f of fens) eq(`fen roundtrip ${f}`, new Chess(f).fen(), f);
  throws('invalid fen: garbage', () => new Chess('hello'));
  throws('invalid fen: 7 ranks', () => new Chess('8/8/8/8/8/8/8 w - - 0 1'));
  throws('invalid fen: no kings', () => new Chess('8/8/8/8/8/8/8/8 w - - 0 1'));
  throws('invalid fen: bad side', () => new Chess('4k3/8/8/8/8/8/8/4K3 x - - 0 1'));
  throws('invalid fen: bad piece', () => new Chess('4k3/8/8/8/8/8/8/4X3 w - - 0 1'));
  throws('invalid fen: pawn on rank 8', () => new Chess('P3k3/8/8/8/8/8/8/4K3 w - - 0 1'));
  throws('invalid fen: opponent in check', () => new Chess('4k3/8/8/8/8/8/8/4R1K1 w - - 0 1'));
  const c = new Chess();
  try {
    c.load('nonsense');
  } catch {}
  eq('failed load keeps previous game', c.fen(), START_FEN);
  // e.p. square is only kept when a capture is possible
  eq('ep dropped when no capturer', new Chess('4k3/8/8/8/4P3/8/8/4K3 b - e3 0 1').fen(), '4k3/8/8/8/4P3/8/8/4K3 b - - 0 1');
  const g = new Chess();
  g.move('e4');
  eq('no ep square after e4 with nothing to capture', g.fen(), 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1');
}

// ---------------------------------------------------------------------------
// SAN
// ---------------------------------------------------------------------------

console.log('SAN');
{
  // File disambiguation: knights on b1 and f1 both reach d2
  let c = new Chess('4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1');
  let sans = c.moves().map((m) => m.san);
  check('file disambiguation Nbd2', sans.includes('Nbd2') && sans.includes('Nfd2'), sans.join(' '));
  check('no disambiguation when unique (Nc3, Ng3)', sans.includes('Nc3') && sans.includes('Ng3'), sans.join(' '));

  // Rank disambiguation: rooks on a1 and a5
  c = new Chess('4k3/8/8/R7/8/8/8/R3K3 w - - 0 1');
  sans = c.moves().map((m) => m.san);
  check('rank disambiguation R1a3', sans.includes('R1a3'), sans.join(' '));
  check('rank disambiguation R5a3', sans.includes('R5a3'));
  check('no disambiguation Rb1', sans.includes('Rb1'));

  // Both: queens on a1, a3, c1 can all go to b2
  c = new Chess('4k3/8/8/8/8/Q7/8/Q1Q1K3 w - - 0 1');
  sans = c.moves().map((m) => m.san);
  check('double disambiguation Qa1b2', sans.includes('Qa1b2'), sans.filter((s) => s.includes('b2')).join(' '));
  check('rank disambiguation Q3b2', sans.includes('Q3b2'));
  check('file disambiguation Qcb2', sans.includes('Qcb2'));

  // Pinned piece does not cause disambiguation
  c = new Chess('4k3/8/8/8/4r3/8/4N3/2N1K3 w - - 0 1');
  sans = c.moves().map((m) => m.san);
  check('pinned knight ignored for disambiguation', sans.includes('Nd3') && !sans.includes('Ncd3'), sans.join(' '));

  // Castling
  c = new Chess('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1');
  let mv = c.move('O-O');
  check('O-O by SAN', mv && mv.san === 'O-O' && mv.flags.castle === 'k' && mv.rookFrom === 'h1' && mv.rookTo === 'f1');
  mv = c.move('0-0-0');
  check('0-0-0 accepted', mv && mv.san === 'O-O-O' && mv.rookFrom === 'a8' && mv.rookTo === 'd8');
  eq('fen after castles', c.fen(), '2kr3r/8/8/8/8/8/8/R4RK1 w - - 2 2');

  // Castling legality
  c = new Chess('r3k2r/8/8/8/8/8/5r2/R3K2R w KQkq - 0 1'); // f2 rook attacks f1? no: f2 rook attacks f1 -> through check
  sans = c.moves().map((m) => m.san);
  check('cannot castle through attacked square', !sans.includes('O-O'), sans.join(' '));
  check('can castle queenside', sans.includes('O-O-O'));
  c = new Chess('r3k2r/8/8/8/8/8/8/R3K1rR w KQkq - 0 1');
  check('cannot castle out of check', !c.moves().some((m) => m.flags.castle));
  c = new Chess('r3k2r/8/8/8/8/8/6r1/R3K2R w KQkq - 0 1');
  sans = c.moves().map((m) => m.san);
  check('cannot castle into check', !sans.includes('O-O') && sans.includes('O-O-O'), sans.join(' '));
  c = new Chess('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1');
  // b1 attacked does not prevent O-O-O
  c = new Chess('1r2k2r/8/8/8/8/8/8/R3K2R w KQk - 0 1');
  check('b1 attacked still allows O-O-O', c.moves().some((m) => m.san === 'O-O-O'));
  // rook captured on home square removes rights
  c = new Chess('r3k2r/8/8/8/8/8/6B1/R3K2R w KQkq - 0 1');
  c.move('Bxa8');
  check('capturing rook on a8 removes q right', c.fen().split(' ')[2] === 'KQk', c.fen());
  c = new Chess('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1');
  c.move('Rh2');
  c.move('Rh7');
  check('rook move removes rights', c.fen().split(' ')[2] === 'Qq', c.fen());

  // Promotion
  c = new Chess('1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1');
  sans = c.moves().map((m) => m.san);
  check('promotion SAN', ['a8=Q', 'a8=R', 'a8=B', 'a8=N', 'axb8=Q+', 'axb8=N'].every((s) => sans.includes(s)), sans.join(' '));
  mv = c.move({ from: 'a7', to: 'a8' });
  check('promotion defaults to queen', mv && mv.promotion === 'q' && mv.san === 'a8=Q', mv && mv.san);
  c.undo();
  mv = c.move('e8=Q');
  check('illegal SAN returns null', mv === null);
  mv = c.move('a8=N');
  check('underpromotion via SAN', mv && mv.promotion === 'n' && mv.lan === 'a7a8n');
  c.undo();
  mv = c.move({ from: 'a7', to: 'b8', promotion: 'r' });
  check('capture-promotion object', mv && mv.san === 'axb8=R+' && mv.captured === 'n');
  c.undo();
  mv = c.move('a8Q');
  check('sloppy a8Q', mv && mv.san === 'a8=Q');

  // Check / mate suffix and tolerant input
  c = new Chess();
  for (const s of ['e4', 'e5', 'Bc4', 'Nc6', 'Qh5', 'Nf6']) check(`play ${s}`, c.move(s) !== null);
  mv = c.move('Qxf7#');
  check('mate suffix', mv && mv.san === 'Qxf7#' && mv.flags.checkmate && mv.flags.check);
  c = new Chess();
  c.move('e4');
  c.move('f5');
  mv = c.move('Qh5+');
  check('check suffix', mv && mv.san === 'Qh5+' && mv.flags.check && !mv.flags.checkmate);
  c.undo();
  mv = c.move('Qh5');
  check('SAN without suffix accepted', mv && mv.san === 'Qh5+');
  c = new Chess();
  check('Nf3+ tolerated (trailing suffix)', c.move('Nf3+') !== null);
  check('lan e7e5 accepted', c.move('e7e5') !== null);
  check('illegal move returns null', c.move('Ke3') === null);
  check('garbage returns null', c.move('zz9') === null && c.move(null) === null && c.move({}) === null);
  check('object illegal returns null', c.move({ from: 'e2', to: 'e5' }) === null);

  // En passant + flags
  c = new Chess('rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3');
  mv = c.move('exf6');
  check('ep capture', mv && mv.flags.enPassant && mv.captureSquare === 'f5' && mv.to === 'f6' && mv.san === 'exf6');
  c.undo();
  check('"exf6 e.p." accepted', c.move('exf6 e.p.') !== null);
  check('ep removed pawn', c.get('f5') === null && c.get('f6').type === 'p');
  // Pinned en passant (horizontal): capturing would expose the king
  c = new Chess('8/8/8/K2pP2r/8/8/8/7k w - d6 0 1');
  check('pinned ep illegal', !c.moves().some((m) => m.flags.enPassant));
  c = new Chess('8/8/8/8/k2Pp2Q/8/8/3K4 b - d3 0 1');
  check('pinned ep illegal (black)', !c.moves().some((m) => m.flags.enPassant));
  // ep that resolves check
  c = new Chess('8/8/8/2k5/3Pp3/8/8/4K3 b - d3 0 1');
  check('ep capture evades pawn check', c.moves().some((m) => m.san === 'exd3'));

  // Move object fields
  c = new Chess();
  mv = c.move('e4');
  eq('move object', { from: mv.from, to: mv.to, color: mv.color, piece: mv.piece, san: mv.san, lan: mv.lan, dp: mv.flags.doublePush }, { from: 'e2', to: 'e4', color: 'w', piece: 'p', san: 'e4', lan: 'e2e4', dp: true });
  eq('moves({square})', c.moves({ square: 'g8' }).map((m) => m.san).sort(), ['Nf6', 'Nh6']);
}

// ---------------------------------------------------------------------------
// Status
// ---------------------------------------------------------------------------

console.log('Status');
{
  // Scholar's mate
  let c = new Chess();
  for (const s of ['e4', 'e5', 'Qh5', 'Nc6', 'Bc4', 'Nf6', 'Qxf7#']) c.move(s);
  check('scholar mate isCheckmate', c.isCheckmate());
  eq('scholar mate status', c.status(), { over: true, result: '1-0', reason: 'checkmate', check: true });
  check('game over', c.isGameOver() && !c.isDraw() && c.moves().length === 0);
  eq('pgn', c.pgn(), '1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7#');
  check('move after mate is null', c.move('Ke7') === null);

  // Fool's mate (black wins)
  c = new Chess();
  for (const s of ['f3', 'e5', 'g4', 'Qh4#']) c.move(s);
  eq('fools mate result', c.status().result, '0-1');

  // Stalemate
  c = new Chess('7k/5Q2/6K1/8/8/8/8/8 b - - 0 1');
  check('stalemate', c.isStalemate() && !c.inCheck() && c.isDraw());
  eq('stalemate status', c.status(), { over: true, result: '1/2-1/2', reason: 'stalemate', check: false });
  c = new Chess('7k/8/6K1/8/8/8/8/5Q2 w - - 0 1');
  c.move('Qf7');
  check('stalemate after move', c.isStalemate());

  // Threefold via knight shuffles
  c = new Chess();
  const shuffle = ['Nf3', 'Nf6', 'Ng1', 'Ng8'];
  for (const s of shuffle) c.move(s);
  check('2-fold is not threefold', !c.isThreefoldRepetition());
  for (const s of shuffle) c.move(s);
  check('threefold after 2 shuffles', c.isThreefoldRepetition());
  eq('threefold status', c.status().reason, 'repetition');
  c.undo();
  check('undo breaks threefold', !c.isThreefoldRepetition());

  // Insufficient material
  const insuff = [
    ['K vs K', '8/8/8/4k3/8/8/8/4K3 w - - 0 1', true],
    ['K+N vs K', '8/8/8/4k3/8/8/8/4KN2 w - - 0 1', true],
    ['K+B vs K', '8/8/8/4k3/8/8/8/4KB2 w - - 0 1', true],
    ['K+B vs K+B same color', '8/8/8/4kb2/8/8/8/4KB2 w - - 0 1', true],
    ['K+B vs K+B opposite color', '8/8/8/4k1b1/8/8/8/4KB2 w - - 0 1', false],
    ['K+N+N vs K', '8/8/8/4k3/8/8/8/3NKN2 w - - 0 1', false],
    ['K+P vs K', '8/8/8/4k3/8/8/4P3/4K3 w - - 0 1', false],
    ['K+R vs K', '8/8/8/4k3/8/8/8/4KR2 w - - 0 1', false],
  ];
  for (const [name, fen, want] of insuff) eq(`insufficient ${name}`, new Chess(fen).isInsufficientMaterial(), want);
  eq('insufficient status', new Chess('8/8/8/4k3/8/8/8/4KN2 w - - 0 1').status().reason, 'insufficient-material');
  c = new Chess('8/8/8/4k3/8/8/4p3/4KB2 w - - 0 1');
  c.move('Kxe2');
  check('insufficient after capture', c.isInsufficientMaterial() && c.isDraw());

  // Fifty-move rule
  c = new Chess('8/8/8/4k3/8/8/8/R3K3 w - - 99 80');
  check('not yet fifty', !c.isFiftyMoveRule());
  c.move('Ra2');
  check('fifty-move rule', c.isFiftyMoveRule() && c.status().reason === 'fifty-move');

  // Misc API
  c = new Chess();
  eq('turn', c.turn(), 'w');
  eq('get e1', c.get('e1'), { type: 'k', color: 'w' });
  eq('get e4', c.get('e4'), null);
  eq('pieces count', c.pieces().length, 32);
  eq('kingSquare', [c.kingSquare('w'), c.kingSquare('b')], ['e1', 'e8']);
  c = new Chess('4k3/8/8/3n4/8/2p5/8/4K3 w - - 0 1');
  eq('attackers of d3', c.attackers('d3', 'b').sort(), []);
  eq('attackers of b2/d2', [c.attackers('b2', 'b'), c.attackers('e3', 'b')], [['c3'], ['d5']]);
  c = new Chess('4k3/8/8/8/1b6/8/3R4/4K3 w - - 0 1');
  eq('attackers default color (target occupied)', c.attackers('d2'), ['b4']);
  eq('pgn black first', (() => { const g = new Chess('4k3/8/8/8/8/8/4P3/4K3 b - - 0 7'); g.move('Kd7'); g.move('e4'); g.move('Kd6'); return g.pgn(); })(), '7... Kd7 8. e4 Kd6');
  const h1 = new Chess();
  h1.move('Nf3');
  h1.move('Nf6');
  h1.move('Ng1');
  h1.move('Ng8');
  eq('hash equal for same position', h1.hash(), new Chess().hash());
  check('hash differs by side to move', new Chess('4k3/8/8/8/8/8/8/4K3 w - - 0 1').hash() !== new Chess('4k3/8/8/8/8/8/8/4K3 b - - 0 1').hash());
}

// ---------------------------------------------------------------------------
// Undo restores fen exactly (random games)
// ---------------------------------------------------------------------------

console.log('Undo');
{
  let rng = 12345;
  const rand = (n) => {
    rng = (rng * 1103515245 + 12345) & 0x7fffffff;
    return rng % n;
  };
  let ok = true;
  let plies = 0;
  for (let game = 0; game < 60 && ok; game++) {
    const c = new Chess(game % 3 === 1 ? 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1' : START_FEN);
    const fens = [c.fen()];
    const hashes = [c.hash()];
    for (let i = 0; i < 120; i++) {
      const ms = c.moves();
      if (!ms.length || c.isGameOver()) break;
      const mv = ms[rand(ms.length)];
      const played = c.move(mv.san);
      if (!played || played.lan !== mv.lan) {
        ok = false;
        console.log('  SAN roundtrip failed for', mv.san, c.fen());
        break;
      }
      // Incremental hash must equal hash recomputed from FEN
      if (new Chess(c.fen()).hash() !== c.hash()) {
        ok = false;
        console.log('  incremental hash mismatch at', c.fen());
        break;
      }
      fens.push(c.fen());
      hashes.push(c.hash());
      plies++;
    }
    while (c.history().length) {
      fens.pop();
      hashes.pop();
      const u = c.undo();
      if (!u || c.fen() !== fens[fens.length - 1] || c.hash() !== hashes[hashes.length - 1]) {
        ok = false;
        console.log('  undo mismatch', c.fen(), fens[fens.length - 1]);
        break;
      }
    }
    if (c.undo() !== null) ok = false;
  }
  check(`random games: SAN roundtrip, incremental hash, undo restores fen (${plies} plies)`, ok);
}

console.log(`\n${passes} passed, ${failures} failed`);
if (failures) process.exit(1);
