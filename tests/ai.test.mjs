// AI tests: tactics, legality at every level, timing, depth reached.
// Run: node tests/ai.test.mjs
import { Chess, START_FEN } from '../src/chess/engine.js';
import { searchBestMove, evaluateFen, clearTT, LEVELS, MATE } from '../src/chess/ai.js';

let failures = 0;
let passes = 0;
function check(name, cond, detail = '') {
  if (cond) {
    passes++;
    console.log(`  ok   ${name}${detail ? '  (' + detail + ')' : ''}`);
  } else {
    failures++;
    console.log(`  FAIL ${name}${detail ? '  (' + detail + ')' : ''}`);
  }
}

/** Independent brute-force solver: can the side to move force mate within n moves? */
function forcesMate(c, n) {
  for (const m of c.moves()) {
    c.move(m.lan);
    let ok;
    if (c.isCheckmate()) ok = true;
    else if (n <= 1 || c.isGameOver()) ok = false;
    else {
      ok = true;
      for (const r of c.moves()) {
        c.move(r.lan);
        const sub = forcesMate(c, n - 1);
        c.undo();
        if (!sub) {
          ok = false;
          break;
        }
      }
    }
    c.undo();
    if (ok) return true;
  }
  return false;
}

/** After `move` is played, does the side that played it still force mate in n-1? */
function moveForcesMate(fen, move, n) {
  const c = new Chess(fen);
  if (!c.move(move)) return false;
  if (c.isCheckmate()) return true;
  for (const r of c.moves()) {
    c.move(r.lan);
    const ok = forcesMate(c, n - 1);
    c.undo();
    if (!ok) return false;
  }
  return true;
}

function isLegal(fen, moves, move) {
  const c = new Chess(fen);
  for (const m of moves) if (!c.move(m)) return false;
  return c.move(move) !== null;
}

// ---------------------------------------------------------------------------
console.log('Levels');
check('six levels exported', LEVELS.length === 6 && LEVELS.every((l, i) => l.level === i + 1 && l.name && l.blurb && l.timeMs > 0 && l.maxDepth > 0 && typeof l.randomness === 'number'));
check('Sith Lord has no randomness', LEVELS[5].randomness === 0 && LEVELS[5].name === 'Sith Lord');

// ---------------------------------------------------------------------------
console.log('Mate in 1');
{
  const cases = [
    { name: 'back rank', fen: '6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1', moves: [], want: 'Rd8#' },
    { name: "fool's mate via move history", fen: START_FEN, moves: [{ from: 'f2', to: 'f3' }, { from: 'e7', to: 'e5' }, { from: 'g2', to: 'g4' }], want: 'Qh4#' },
    { name: 'smothered', fen: '6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1', moves: [], want: 'Nf7#' },
    { name: 'promotion mate', fen: '7k/4P3/6K1/8/8/8/8/8 w - - 0 1', moves: [], want: 'e8=Q#' },
  ];
  for (const t of cases) {
    for (let level = 2; level <= 6; level++) {
      // Repeat the noisy levels a few times: randomness must never skip a mate in one.
      const reps = LEVELS[level - 1].randomness > 0 ? 4 : 1;
      let ok = true, got = '';
      for (let r = 0; r < reps && ok; r++) {
        const res = searchBestMove({ startFen: t.fen, moves: t.moves, level, timeMs: 300 });
        got = res.san;
        ok = res.san === t.want && res.score === MATE - 1;
      }
      check(`${t.name} L${level}`, ok, got);
    }
  }
}

// ---------------------------------------------------------------------------
console.log('Mate in 2');
{
  const cases = [
    { name: 'rook ladder', fen: '7k/8/8/8/8/8/R7/1R4K1 w - - 0 1' },
    { name: 'knight sacrifice', fen: 'r2qkb1r/pp2nppp/3p4/2pNN1B1/2BnP3/3P4/PPP2PPP/R2bK2R w KQkq - 1 1' },
    { name: 'rook sacrifice (black)', fen: '6k1/pp4p1/2p5/2bp4/8/P5Pb/1P3rrP/2BRRN1K b - - 0 1' },
  ];
  for (const t of cases) {
    const c = new Chess(t.fen);
    const isM2 = forcesMate(c, 2) && !forcesMate(c, 1);
    check(`${t.name} is a mate in 2 (solver)`, isM2);
    if (!isM2) continue;
    for (let level = 3; level <= 6; level++) {
      const res = searchBestMove({ startFen: t.fen, level, timeMs: 400 });
      const ok = res.score === MATE - 3 && moveForcesMate(t.fen, res.move, 2);
      check(`${t.name} L${level}`, ok, `${res.san} score=${res.score} pv=${res.pv.join(' ')}`);
    }
  }
}

// ---------------------------------------------------------------------------
console.log('Material safety');
{
  // Black queen on d4 is attacked by the c3 pawn: it must step away to a safe square.
  const fen1 = 'rnb1kbnr/pppp1ppp/8/4p3/3q4/2P5/PP1PPPPP/RNBQKBNR b KQkq - 0 3';
  for (let level = 2; level <= 6; level++) {
    const res = searchBestMove({ startFen: fen1, level, timeMs: 300 });
    const c = new Chess(fen1);
    c.move(res.move);
    const q = c.pieces().find((p) => p.type === 'q' && p.color === 'b');
    const safe = q && c.attackers(q.square, 'w').length === 0;
    check(`queen escapes pawn attack L${level}`, safe, res.san);
  }
  // Qxf7+ wins a pawn but loses the queen to Kxf7.
  const fen2 = 'rnbqkbnr/ppp2ppp/3p4/4p3/4P3/5Q2/PPPP1PPP/RNB1KBNR w KQkq - 0 3';
  for (let level = 2; level <= 6; level++) {
    const res = searchBestMove({ startFen: fen2, level, timeMs: 300 });
    check(`no Qxf7+?? L${level}`, res.san !== 'Qxf7+', res.san);
  }
  // A queen left en prise to a knight should be captured.
  const fen3 = 'rnb1kbnr/pppp1ppp/8/4p3/3qP3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3';
  for (let level = 2; level <= 6; level += 2) {
    const res = searchBestMove({ startFen: fen3, level, timeMs: 300 });
    check(`takes a hanging queen L${level}`, res.san === 'Nxd4', res.san);
  }
}

// ---------------------------------------------------------------------------
console.log('Repetition');
{
  // White is a rook down; the knight shuffle has produced the position after Ng1 twice already,
  // so Ng1 now claims a threefold draw. The engine should take it.
  const fen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/1NBQKBNR w Kkq - 0 1';
  const moves = ['Nf3', 'Nc6', 'Ng1', 'Nb8', 'Nf3', 'Nc6', 'Ng1', 'Nb8', 'Nf3', 'Nc6'];
  const res = searchBestMove({ startFen: fen, moves, level: 4, timeMs: 400 });
  const c = new Chess(fen);
  for (const m of moves) c.move(m);
  c.move(res.move);
  check('down a rook, takes the threefold repetition', c.isThreefoldRepetition() && Math.abs(res.score) < 50, `${res.san} score=${res.score}`);
  // Winning side (black is missing the h8 rook) avoids the repetition.
  const fenW = 'rnbqkbn1/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQq - 0 1';
  const res2 = searchBestMove({ startFen: fenW, moves, level: 4, timeMs: 400 });
  const c2 = new Chess(fenW);
  for (const m of moves) c2.move(m);
  c2.move(res2.move);
  check('up a rook, avoids the repetition', !c2.isThreefoldRepetition() && res2.score > 200, `${res2.san} score=${res2.score}`);
}

// ---------------------------------------------------------------------------
console.log('Evaluation');
{
  const s0 = evaluateFen(START_FEN);
  check('start position roughly equal', Math.abs(s0) < 60, String(s0));
  const s1 = evaluateFen('rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1');
  check('white up a queen is positive', s1 > 700, String(s1));
  const s2 = evaluateFen('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR b KQkq - 0 1');
  check('black up a queen is negative (white POV, black to move)', s2 < -700, String(s2));
  check('checkmated side gets mate score', evaluateFen('rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3') === -MATE);
  check('stalemate is 0', evaluateFen('7k/5Q2/6K1/8/8/8/8/8 b - - 0 1') === 0);
}

// ---------------------------------------------------------------------------
console.log('Every level: legal move, timing, depth');
{
  const MIDDLEGAME = 'r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R1BQ1RK1 w - - 0 8';
  const positions = [
    { fen: MIDDLEGAME, moves: [] },
    { fen: START_FEN, moves: ['e4', 'c5', 'Nf3', 'd6', 'd4', 'cxd4', 'Nxd4', 'Nf6', 'Nc3', 'a6'] },
    { fen: START_FEN, moves: [], quickOnly: true },
  ];
  const depthReport = [];
  for (const L of LEVELS) {
    let legalOk = true;
    let timingOk = true;
    let detail = [];
    let depths = [];
    for (const p of positions) {
      if (p.quickOnly && L.timeMs > 1500) continue;
      clearTT(); // measure a cold search
      const t0 = performance.now();
      const res = searchBestMove({ startFen: p.fen, moves: p.moves, level: L.level });
      const ms = performance.now() - t0;
      if (!res.move || !isLegal(p.fen, p.moves, res.move)) legalOk = false;
      const fixedDepth = L.maxDepth < 10;
      const within = fixedDepth ? ms <= L.timeMs * 1.3 : ms >= L.timeMs * 0.7 && ms <= L.timeMs * 1.3;
      if (!within) timingOk = false;
      detail.push(`${Math.round(ms)}ms d${res.depth} ${res.san}`);
      depths.push(res.depth);
      if (p.fen === MIDDLEGAME) depthReport.push({ level: L.level, name: L.name, depth: res.depth, nodes: res.nodes, ms: Math.round(ms) });
    }
    check(`L${L.level} ${L.name}: legal moves`, legalOk, detail.join(', '));
    check(`L${L.level} ${L.name}: time ${L.maxDepth < 10 ? '<= ' + Math.round(L.timeMs * 1.3) : L.timeMs + ' ±30%'} ms`, timingOk);
  }
  console.log('\n  Depth reached in a middlegame position:');
  for (const r of depthReport) {
    console.log(`    L${r.level} ${r.name.padEnd(15)} depth ${String(r.depth).padStart(2)}  ${String(r.nodes).padStart(9)} nodes  ${String(r.ms).padStart(5)} ms  ${Math.round(r.nodes / Math.max(1, r.ms))}k nps`);
  }
  const l5 = depthReport.find((r) => r.level === 5);
  check('Jedi Master (2.5s) reaches depth >= 6 in a middlegame', l5 && l5.depth >= 6, l5 && `depth ${l5.depth}`);
}

// ---------------------------------------------------------------------------
console.log('Progress callback');
{
  const infos = [];
  const res = searchBestMove({ startFen: START_FEN, level: 3, timeMs: 300, onInfo: (i) => infos.push(i) });
  check('onInfo called per iteration with increasing depth', infos.length >= 3 && infos.every((x, i) => x.depth === i + 1 && Array.isArray(x.pv) && typeof x.nodes === 'number'));
  check('result pv starts with the move', res.pv[0] === res.san, res.pv.join(' '));
}

// ---------------------------------------------------------------------------
console.log('Game over input');
{
  const res = searchBestMove({ startFen: '7k/5Q2/6K1/8/8/8/8/8 b - - 0 1', level: 3 });
  check('no move in stalemate', res.move === null);
  let threw = false;
  try {
    searchBestMove({ startFen: START_FEN, moves: [{ from: 'e2', to: 'e5' }], level: 1 });
  } catch {
    threw = true;
  }
  check('illegal history throws', threw);
}

console.log(`\n${passes} passed, ${failures} failed`);
if (failures) process.exit(1);
