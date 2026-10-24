// Chess AI: negamax alpha-beta (PVS) with iterative deepening, transposition table,
// quiescence search, null-move pruning, LMR, killer/history ordering and a tapered
// PeSTO-style evaluation with king safety and pawn-structure terms.
// Plain ES module; runs in a Web Worker (see ai.worker.js) or Node.

import {
  Position, START_FEN, parseMove, moveToSan, sqName, SQ64,
  WHITE, BLACK, PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING,
  F_CAPTURE, PROMO_MASK,
} from './engine.js';

export const MATE = 100000;
const MATE_BOUND = MATE - 1000;
const INF = 1000000;
const MAX_PLY = 100;
const SLOT = 320; // move-buffer slot per ply
const CONTEMPT = 12;

const now = () => (typeof performance !== 'undefined' ? performance.now() : Date.now());

// ---------------------------------------------------------------------------
// Levels (personas used by the UI)
// ---------------------------------------------------------------------------

export const LEVELS = [
  {
    level: 1,
    name: 'Astromech Unit',
    blurb: 'Beeps with great confidence and calculates almost nothing. Plays any move that looks roughly fine and now and then rolls straight off a ledge.',
    timeMs: 400,
    minDepth: 1,
    maxDepth: 2,
    randomness: 150,
    blunderChance: 0.12,
  },
  {
    level: 2,
    name: 'Protocol Droid',
    blurb: 'Fluent in millions of forms of etiquette, rather less so in tactics. Looks three plies ahead and worries about all of them.',
    timeMs: 800,
    minDepth: 3,
    maxDepth: 3,
    randomness: 30,
    blunderChance: 0,
  },
  {
    level: 3,
    name: 'Smuggler',
    blurb: 'Quick on the draw and allergic to being told the odds. Half a second of thought, plenty of nerve.',
    timeMs: 500,
    maxDepth: 64,
    randomness: 12,
    blunderChance: 0,
  },
  {
    level: 4,
    name: 'Wookiee',
    blurb: 'Big, strong and a famously sore loser. Over a second of solid calculation per move.',
    timeMs: 1200,
    maxDepth: 64,
    randomness: 6,
    blunderChance: 0,
  },
  {
    level: 5,
    name: 'Jedi Master',
    blurb: 'Calm, patient, deep. Has usually seen the tactic before you finish thinking of it.',
    timeMs: 2500,
    maxDepth: 64,
    randomness: 0,
    blunderChance: 0,
  },
  {
    level: 6,
    name: 'Sith Lord',
    blurb: 'Unlimited power, five seconds at a time. No mercy and no randomness.',
    timeMs: 5000,
    maxDepth: 64,
    randomness: 0,
    blunderChance: 0,
  },
];

// ---------------------------------------------------------------------------
// Evaluation (PeSTO tables, a8..h8 first row = white's view)
// ---------------------------------------------------------------------------

const MG_VAL = [0, 82, 337, 365, 477, 1025, 0];
const EG_VAL = [0, 94, 281, 297, 512, 936, 0];
const PHASE_INC = [0, 0, 1, 1, 2, 4, 0];
// Simple values for ordering / pruning decisions
const VAL = [0, 100, 320, 330, 500, 900, 20000];

const MG_PST = [
  null,
  // pawn
  [
    0, 0, 0, 0, 0, 0, 0, 0,
    98, 134, 61, 95, 68, 126, 34, -11,
    -6, 7, 26, 31, 65, 56, 25, -20,
    -14, 13, 6, 21, 23, 12, 17, -23,
    -27, -2, -5, 12, 17, 6, 10, -25,
    -26, -4, -4, -10, 3, 3, 33, -12,
    -35, -1, -20, -23, -15, 24, 38, -22,
    0, 0, 0, 0, 0, 0, 0, 0,
  ],
  // knight
  [
    -167, -89, -34, -49, 61, -97, -15, -107,
    -73, -41, 72, 36, 23, 62, 7, -17,
    -47, 60, 37, 65, 84, 129, 73, 44,
    -9, 17, 19, 53, 37, 69, 18, 22,
    -13, 4, 16, 13, 28, 19, 21, -8,
    -23, -9, 12, 10, 19, 17, 25, -16,
    -29, -53, -12, -3, -1, 18, -14, -19,
    -105, -21, -58, -33, -17, -28, -19, -23,
  ],
  // bishop
  [
    -29, 4, -82, -37, -25, -42, 7, -8,
    -26, 16, -18, -13, 30, 59, 18, -47,
    -16, 37, 43, 40, 35, 50, 37, -2,
    -4, 5, 19, 50, 37, 37, 7, -2,
    -6, 13, 13, 26, 34, 12, 10, 4,
    0, 15, 15, 15, 14, 27, 18, 10,
    4, 15, 16, 0, 7, 21, 33, 1,
    -33, -3, -14, -21, -13, -12, -39, -21,
  ],
  // rook
  [
    32, 42, 32, 51, 63, 9, 31, 43,
    27, 32, 58, 62, 80, 67, 26, 44,
    -5, 19, 26, 36, 17, 45, 61, 16,
    -24, -11, 7, 26, 24, 35, -8, -20,
    -36, -26, -12, -1, 9, -7, 6, -23,
    -45, -25, -16, -17, 3, 0, -5, -33,
    -44, -16, -20, -9, -1, 11, -6, -71,
    -19, -13, 1, 17, 16, 7, -37, -26,
  ],
  // queen
  [
    -28, 0, 29, 12, 59, 44, 43, 45,
    -24, -39, -5, 1, -16, 57, 28, 54,
    -13, -17, 7, 8, 29, 56, 47, 57,
    -27, -27, -16, -16, -1, 17, -2, 1,
    -9, -26, -9, -10, -2, -4, 3, -3,
    -14, 2, -11, -2, -5, 2, 14, 5,
    -35, -8, 11, 2, 8, 15, -3, 1,
    -1, -18, -9, 10, -15, -25, -31, -50,
  ],
  // king
  [
    -65, 23, 16, -15, -56, -34, 2, 13,
    29, -1, -20, -7, -8, -4, -38, -29,
    -9, 24, 2, -16, -20, 6, 22, -22,
    -17, -20, -12, -27, -30, -25, -14, -36,
    -49, -1, -27, -39, -46, -44, -33, -51,
    -14, -14, -22, -46, -44, -30, -15, -27,
    1, 7, -8, -64, -43, -16, 9, 8,
    -15, 36, 12, -54, 8, -28, 24, 14,
  ],
];

const EG_PST = [
  null,
  [
    0, 0, 0, 0, 0, 0, 0, 0,
    178, 173, 158, 134, 147, 132, 165, 187,
    94, 100, 85, 67, 56, 53, 82, 84,
    32, 24, 13, 5, -2, 4, 17, 17,
    13, 9, -3, -7, -7, -8, 3, -1,
    4, 7, -6, 1, 0, -5, -1, -8,
    13, 8, 8, 10, 13, 0, 2, -7,
    0, 0, 0, 0, 0, 0, 0, 0,
  ],
  [
    -58, -38, -13, -28, -31, -27, -63, -99,
    -25, -8, -25, -2, -9, -25, -24, -52,
    -24, -20, 10, 9, -1, -9, -19, -41,
    -17, 3, 22, 22, 22, 11, 8, -18,
    -18, -6, 16, 25, 16, 17, 4, -18,
    -23, -3, -1, 15, 10, -3, -20, -22,
    -42, -20, -10, -5, -2, -20, -23, -44,
    -29, -51, -23, -15, -22, -18, -50, -64,
  ],
  [
    -14, -21, -11, -8, -7, -9, -17, -24,
    -8, -4, 7, -12, -3, -13, -4, -14,
    2, -8, 0, -1, -2, 6, 0, 4,
    -3, 9, 12, 9, 14, 10, 3, 2,
    -6, 3, 13, 19, 7, 10, -3, -9,
    -12, -3, 8, 10, 13, 3, -7, -15,
    -14, -18, -7, -1, 4, -9, -15, -27,
    -23, -9, -23, -5, -9, -16, -5, -17,
  ],
  [
    13, 10, 18, 15, 12, 12, 8, 5,
    11, 13, 13, 11, -3, 3, 8, 3,
    7, 7, 7, 5, 4, -3, -5, -3,
    4, 3, 13, 1, 2, 1, -1, 2,
    3, 5, 8, 4, -5, -6, -8, -11,
    -4, 0, -5, -1, -7, -12, -8, -16,
    -6, -6, 0, 2, -9, -9, -11, -3,
    -9, 2, 3, -1, -5, -13, 4, -20,
  ],
  [
    -9, 22, 22, 27, 27, 19, 10, 20,
    -17, 20, 32, 41, 58, 25, 30, 0,
    -20, 6, 9, 49, 47, 35, 19, 9,
    3, 22, 24, 45, 57, 40, 57, 36,
    -18, 28, 19, 47, 31, 34, 39, 23,
    -16, -27, 15, 6, 9, 17, 10, 5,
    -22, -23, -30, -16, -16, -23, -36, -32,
    -33, -28, -22, -43, -5, -32, -20, -41,
  ],
  [
    -74, -35, -18, -18, -11, 15, 4, -17,
    -12, 17, 14, 17, 17, 38, 23, 11,
    10, 17, 23, 15, 20, 45, 44, 13,
    -8, 22, 24, 27, 26, 33, 26, 3,
    -18, -4, 21, 24, 27, 23, 9, -11,
    -19, -3, 11, 21, 23, 16, 7, -9,
    -27, -11, 4, 13, 14, 4, -5, -17,
    -53, -34, -21, -11, -28, -14, -24, -43,
  ],
];

// Combined value+PST indexed by (pieceCode << 7 | sq0x88); black entries are negated.
const PST_MG = new Int32Array(16 * 128);
const PST_EG = new Int32Array(16 * 128);
for (let t = 1; t <= 6; t++) {
  for (let r = 0; r < 8; r++) {
    for (let f = 0; f < 8; f++) {
      const sq = (r << 4) | f;
      const wi = (7 - r) * 8 + f;
      const bi = r * 8 + f;
      PST_MG[(t << 7) | sq] = MG_VAL[t] + MG_PST[t][wi];
      PST_EG[(t << 7) | sq] = EG_VAL[t] + EG_PST[t][wi];
      PST_MG[((t | 8) << 7) | sq] = -(MG_VAL[t] + MG_PST[t][bi]);
      PST_EG[((t | 8) << 7) | sq] = -(EG_VAL[t] + EG_PST[t][bi]);
    }
  }
}

// Chebyshev / Manhattan distance by 0x88 difference
const CHEB = new Int8Array(240);
const MANH = new Int8Array(240);
for (let dr = -7; dr <= 7; dr++) {
  for (let df = -7; df <= 7; df++) {
    CHEB[dr * 16 + df + 119] = Math.max(Math.abs(dr), Math.abs(df));
    MANH[dr * 16 + df + 119] = Math.abs(dr) + Math.abs(df);
  }
}
const CENTER_MANH = new Int8Array(128);
for (let i = 0; i < 64; i++) {
  const sq = SQ64[i];
  const f = sq & 7, r = sq >> 4;
  CENTER_MANH[sq] = Math.max(3 - f, f - 4) + Math.max(3 - r, r - 4);
}

const PASSED_MG = [0, 5, 10, 15, 30, 50, 80, 0];
const PASSED_EG = [0, 10, 20, 35, 60, 100, 150, 0];
const KING_DANGER = [0, 0, 4, 10, 18, 28, 40, 54, 70, 88, 108, 130, 154, 180, 208, 238, 270, 300];
const TEMPO = 10;

// scratch for pawn structure (index = file + 1, padded)
const wCnt = new Int32Array(10), bCnt = new Int32Array(10);
const wMin = new Int32Array(10), wMax = new Int32Array(10);
const bMin = new Int32Array(10), bMax = new Int32Array(10);
const rookSq = new Int32Array(32);

/** Static evaluation in centipawns from the side to move's point of view. */
export function evaluate(pos) {
  const b = pos.board;
  let mg = 0, eg = 0, phase = 0;
  for (let f = 0; f < 10; f++) {
    wCnt[f] = 0; bCnt[f] = 0;
    wMax[f] = -1; bMax[f] = -1;
    wMin[f] = 8; bMin[f] = 8;
  }
  const wk = pos.kingSq[0], bk = pos.kingSq[1];
  let wB = 0, bB = 0, wAtt = 0, bAtt = 0, nRooks = 0;
  for (let i = 0; i < 64; i++) {
    const sq = SQ64[i];
    const p = b[sq];
    if (p === 0) continue;
    const k = (p << 7) | sq;
    mg += PST_MG[k];
    eg += PST_EG[k];
    switch (p) {
      case 1: {
        const f = (sq & 7) + 1, r = sq >> 4;
        wCnt[f]++;
        if (r > wMax[f]) wMax[f] = r;
        if (r < wMin[f]) wMin[f] = r;
        break;
      }
      case 9: {
        const f = (sq & 7) + 1, r = sq >> 4;
        bCnt[f]++;
        if (r > bMax[f]) bMax[f] = r;
        if (r < bMin[f]) bMin[f] = r;
        break;
      }
      case 2:
        phase += 1;
        if (CHEB[sq - bk + 119] <= 2) wAtt += 2;
        break;
      case 10:
        phase += 1;
        if (CHEB[sq - wk + 119] <= 2) bAtt += 2;
        break;
      case 3:
        phase += 1;
        wB++;
        if (CHEB[sq - bk + 119] <= 2) wAtt += 1;
        break;
      case 11:
        phase += 1;
        bB++;
        if (CHEB[sq - wk + 119] <= 2) bAtt += 1;
        break;
      case 4:
        phase += 2;
        rookSq[nRooks++] = sq;
        if (CHEB[sq - bk + 119] <= 2) wAtt += 2;
        break;
      case 12:
        phase += 2;
        rookSq[nRooks++] = sq;
        if (CHEB[sq - wk + 119] <= 2) bAtt += 2;
        break;
      case 5: {
        phase += 4;
        const d = CHEB[sq - bk + 119];
        if (d <= 2) wAtt += 4;
        else if (d === 3) wAtt += 2;
        break;
      }
      case 13: {
        phase += 4;
        const d = CHEB[sq - wk + 119];
        if (d <= 2) bAtt += 4;
        else if (d === 3) bAtt += 2;
        break;
      }
    }
  }

  // Pawn structure
  for (let f = 1; f <= 8; f++) {
    const wc = wCnt[f];
    if (wc) {
      if (wc > 1) { mg -= 10 * (wc - 1); eg -= 20 * (wc - 1); }
      if (!wCnt[f - 1] && !wCnt[f + 1]) { mg -= 10 * wc; eg -= 14 * wc; }
      const r = wMax[f];
      if (bMax[f - 1] <= r && bMax[f] <= r && bMax[f + 1] <= r) {
        mg += PASSED_MG[r];
        eg += PASSED_EG[r];
        const front = ((r + 1) << 4) | (f - 1);
        eg += ((2 * CHEB[bk - front + 119] - CHEB[wk - front + 119]) * r) >> 1;
        if (b[front]) eg -= PASSED_EG[r] >> 2;
      }
    }
    const bc = bCnt[f];
    if (bc) {
      if (bc > 1) { mg += 10 * (bc - 1); eg += 20 * (bc - 1); }
      if (!bCnt[f - 1] && !bCnt[f + 1]) { mg += 10 * bc; eg += 14 * bc; }
      const r = bMin[f];
      if (wMin[f - 1] >= r && wMin[f] >= r && wMin[f + 1] >= r) {
        const rr = 7 - r;
        mg -= PASSED_MG[rr];
        eg -= PASSED_EG[rr];
        const front = ((r - 1) << 4) | (f - 1);
        eg -= ((2 * CHEB[wk - front + 119] - CHEB[bk - front + 119]) * rr) >> 1;
        if (b[front]) eg += PASSED_EG[rr] >> 2;
      }
    }
  }

  // Rooks on open / semi-open files
  for (let i = 0; i < nRooks; i++) {
    const sq = rookSq[i];
    const f = (sq & 7) + 1;
    if (b[sq] === 4) {
      if (!wCnt[f]) {
        if (!bCnt[f]) { mg += 25; eg += 10; } else { mg += 12; eg += 6; }
      }
    } else if (!bCnt[f]) {
      if (!wCnt[f]) { mg -= 25; eg -= 10; } else { mg -= 12; eg -= 6; }
    }
  }

  // Bishop pair
  if (wB >= 2) { mg += 30; eg += 50; }
  if (bB >= 2) { mg -= 30; eg -= 50; }

  // King safety (middlegame only; tapered out naturally)
  const c = pos.count;
  {
    let ks = 0;
    const kf = wk & 7, kr = wk >> 4;
    if (kr <= 1) {
      for (let f = kf > 0 ? kf - 1 : 0, fe = kf < 7 ? kf + 1 : 7; f <= fe; f++) {
        if (b[((kr + 1) << 4) | f] === 1) { /* intact */ } else if (b[((kr + 2) << 4) | f] === 1) ks -= 10;
        else ks -= 22;
        if (!wCnt[f + 1]) { ks -= 12; if (!bCnt[f + 1]) ks -= 10; }
      }
    }
    const danger = KING_DANGER[bAtt < 17 ? bAtt : 17];
    ks -= c[13] ? danger : danger >> 2;
    mg += ks;
  }
  {
    let ks = 0;
    const kf = bk & 7, kr = bk >> 4;
    if (kr >= 6) {
      for (let f = kf > 0 ? kf - 1 : 0, fe = kf < 7 ? kf + 1 : 7; f <= fe; f++) {
        if (b[((kr - 1) << 4) | f] === 9) { /* intact */ } else if (b[((kr - 2) << 4) | f] === 9) ks -= 10;
        else ks -= 22;
        if (!bCnt[f + 1]) { ks -= 12; if (!wCnt[f + 1]) ks -= 10; }
      }
    }
    const danger = KING_DANGER[wAtt < 17 ? wAtt : 17];
    ks -= c[5] ? danger : danger >> 2;
    mg -= ks;
  }

  if (phase > 24) phase = 24;
  let score = ((mg * phase + eg * (24 - phase)) / 24) | 0;

  // Endgame knowledge
  const wNP = c[2] * 320 + c[3] * 330 + c[4] * 500 + c[5] * 900;
  const bNP = c[10] * 320 + c[11] * 330 + c[12] * 500 + c[13] * 900;
  if (score > 0 && c[1] === 0 && wNP - bNP < 400) score = (score / 4) | 0;
  else if (score < 0 && c[9] === 0 && bNP - wNP < 400) score = (score / 4) | 0;
  // Mop-up: drive a bare king to the edge and bring our king closer
  if (bNP === 0 && c[9] === 0 && wNP >= 500) {
    score += 200 + 12 * CENTER_MANH[bk] + 5 * (14 - MANH[wk - bk + 119]);
  } else if (wNP === 0 && c[1] === 0 && bNP >= 500) {
    score -= 200 + 12 * CENTER_MANH[wk] + 5 * (14 - MANH[wk - bk + 119]);
  }

  return (pos.side === WHITE ? score : -score) + TEMPO;
}

// ---------------------------------------------------------------------------
// Transposition table (typed arrays, lazily allocated, persists across searches)
// ---------------------------------------------------------------------------

const TT_BITS = 20;
const TT_SIZE = 1 << TT_BITS;
const TT_MASK = TT_SIZE - 1;
const TT_EXACT = 1, TT_LOWER = 2, TT_UPPER = 3;
let ttKey = null, ttMove = null, ttScore = null, ttDepth = null, ttFlag = null;
let ttGen = 0;

function ensureTT() {
  if (ttKey) return;
  ttKey = new Int32Array(TT_SIZE);
  ttMove = new Int32Array(TT_SIZE);
  ttScore = new Int32Array(TT_SIZE);
  ttDepth = new Int8Array(TT_SIZE);
  ttFlag = new Uint8Array(TT_SIZE); // low 2 bits flag, high 6 bits generation
}

/** Clear the transposition table (e.g. on "new game"). */
export function clearTT() {
  if (!ttKey) return;
  ttKey.fill(0);
  ttMove.fill(0);
  ttScore.fill(0);
  ttDepth.fill(0);
  ttFlag.fill(0);
}

function ttStore(lo, hi, move, score, depth, flag, ply) {
  const i = lo & TT_MASK;
  if (score > MATE_BOUND) score += ply;
  else if (score < -MATE_BOUND) score -= ply;
  const same = ttKey[i] === hi;
  if (same || depth >= ttDepth[i] || (ttFlag[i] >> 2) !== ttGen || ttFlag[i] === 0) {
    if (move || !same) ttMove[i] = move;
    ttKey[i] = hi;
    ttScore[i] = score;
    ttDepth[i] = depth;
    ttFlag[i] = (ttGen << 2) | flag;
  }
}

// ---------------------------------------------------------------------------
// Search state
// ---------------------------------------------------------------------------

let pos = null;
let nodes = 0;
let stopped = false;
let canStop = false;
let deadline = 0;
const moveBuf = new Int32Array(MAX_PLY * SLOT + SLOT);
const scoreBuf = new Int32Array(MAX_PLY * SLOT + SLOT);
const killers = new Int32Array(MAX_PLY * 2 + 4);
const hist = new Int32Array(16 * 128);
const pvTable = new Int32Array((MAX_PLY + 1) * (MAX_PLY + 1));
const pvLen = new Int32Array(MAX_PLY + 1);
const FUT_MARGIN = [0, 120, 260, 400];

function checkTime() {
  if (canStop && now() >= deadline) stopped = true;
}

function drawScore(ply) {
  // Root side (even plies) dislikes draws slightly.
  return (ply & 1) ? CONTEMPT : -CONTEMPT;
}

let rootPly = 0;

/**
 * Repetition draw for search purposes: the position repeats one inside the search tree
 * (2-fold, the side to move can always repeat again), or it is a third occurrence overall.
 */
function isRepetitionDraw(p) {
  const lo = p.lo, hi = p.hi;
  const stop = Math.max(0, p.ply - p.halfmove);
  let count = 0;
  for (let i = p.ply - 2; i >= stop; i -= 2) {
    if (p.uLo[i] === lo && p.uHi[i] === hi) {
      if (i >= rootPly || ++count >= 2) return true;
    }
  }
  return false;
}

function hasNonPawn(p, side) {
  const c = p.count, o = side << 3;
  return c[o | KNIGHT] + c[o | BISHOP] + c[o | ROOK] + c[o | QUEEN] > 0;
}

function scoreMoves(off, end, ttm, ply) {
  const k1 = killers[ply * 2], k2 = killers[ply * 2 + 1];
  const them = pos.side ^ 1;
  for (let i = off; i < end; i++) {
    const m = moveBuf[i];
    let s;
    if (m === ttm) {
      s = 1 << 29;
    } else if (m & F_CAPTURE) {
      const victim = (m >>> 21) & 7, attacker = (m >>> 25) & 7;
      s = 1000000 + VAL[victim] * 16 - attacker;
      if (m & PROMO_MASK) s += 50000;
      else if (VAL[attacker] > VAL[victim] && pos.attacked((m >> 7) & 127, them)) s -= 500000; // likely losing
    } else if (m & PROMO_MASK) {
      s = ((m >> 14) & 7) === QUEEN ? 950000 : -100000;
    } else if (m === k1) {
      s = 900000;
    } else if (m === k2) {
      s = 800000;
    } else {
      s = hist[((m >>> 25) << 7) | ((m >> 7) & 127)];
    }
    scoreBuf[i] = s;
  }
}

function pickNext(i, end) {
  let bi = i, bs = scoreBuf[i];
  for (let j = i + 1; j < end; j++) {
    if (scoreBuf[j] > bs) { bs = scoreBuf[j]; bi = j; }
  }
  const m = moveBuf[bi];
  if (bi !== i) {
    moveBuf[bi] = moveBuf[i];
    moveBuf[i] = m;
    scoreBuf[bi] = scoreBuf[i];
    scoreBuf[i] = bs;
  }
  return m;
}

function qsearch(alpha, beta, ply) {
  const p = pos;
  pvLen[ply] = ply;
  if ((++nodes & 2047) === 0) checkTime();
  if (stopped) return 0;
  if (ply >= MAX_PLY - 1) return evaluate(p);
  const us = p.side, them = us ^ 1;
  const inCheck = p.attacked(p.kingSq[us], them);
  let best, standPat = 0;
  if (inCheck) {
    best = -MATE + ply;
  } else {
    standPat = evaluate(p);
    if (standPat >= beta) return standPat;
    if (standPat > alpha) alpha = standPat;
    best = standPat;
  }
  const off = ply * SLOT;
  const end = p.gen(moveBuf, off, inCheck ? 0 : 1);
  // MVV-LVA only (no TT / killers in quiescence)
  for (let i = off; i < end; i++) {
    const m = moveBuf[i];
    scoreBuf[i] = (m & F_CAPTURE)
      ? 1000000 + VAL[(m >>> 21) & 7] * 16 - ((m >>> 25) & 7) + ((m & PROMO_MASK) ? 50000 : 0)
      : ((m & PROMO_MASK) ? 900000 : 0);
  }
  let legal = 0;
  for (let i = off; i < end; i++) {
    const m = pickNext(i, end);
    if (!inCheck) {
      const promo = (m & PROMO_MASK) !== 0;
      if (!promo) {
        const victim = VAL[(m >>> 21) & 7];
        // delta pruning
        if (standPat + victim + 200 <= alpha) continue;
        // crude SEE: don't take a defended cheaper piece with a more valuable one
        if (VAL[(m >>> 25) & 7] > victim && p.attacked((m >> 7) & 127, them)) continue;
      }
    }
    if (!p.tryMake(m, inCheck)) continue;
    legal++;
    const s = -qsearch(-beta, -alpha, ply + 1);
    p.unmake();
    if (stopped) return 0;
    if (s > best) {
      best = s;
      if (s > alpha) {
        alpha = s;
        if (s >= beta) break;
      }
    }
  }
  if (inCheck && legal === 0) return -MATE + ply;
  return best;
}

function negamax(depth, alpha, beta, ply, nullOk) {
  const p = pos;
  pvLen[ply] = ply;
  if ((++nodes & 2047) === 0) checkTime();
  if (stopped) return 0;
  if (p.halfmove >= 100 || isRepetitionDraw(p) || p.insufficientMaterial()) return drawScore(ply);
  // mate distance pruning
  if (alpha < -MATE + ply) alpha = -MATE + ply;
  if (beta > MATE - ply - 1) beta = MATE - ply - 1;
  if (alpha >= beta) return alpha;
  if (ply >= MAX_PLY - 1) return evaluate(p);

  const us = p.side, them = us ^ 1;
  const inCheck = p.attacked(p.kingSq[us], them);
  if (inCheck) depth++; // check extension
  if (depth <= 0) return qsearch(alpha, beta, ply);

  const pvNode = beta - alpha > 1;
  const lo = p.lo, hi = p.hi;
  const ti = lo & TT_MASK;
  let ttm = 0;
  if (ttKey[ti] === hi) {
    ttm = ttMove[ti];
    if (!pvNode && ttDepth[ti] >= depth) {
      let s = ttScore[ti];
      if (s > MATE_BOUND) s -= ply;
      else if (s < -MATE_BOUND) s += ply;
      const f = ttFlag[ti] & 3;
      if (f === TT_EXACT || (f === TT_LOWER && s >= beta) || (f === TT_UPPER && s <= alpha)) return s;
    }
  }

  let staticEval = 0;
  if (!inCheck) {
    staticEval = evaluate(p);
    if (!pvNode && beta < MATE_BOUND && beta > -MATE_BOUND) {
      // reverse futility pruning
      if (depth <= 3 && staticEval - 90 * depth >= beta) return staticEval - 90 * depth;
      // null-move pruning (guarded against zugzwang by requiring non-pawn material)
      if (nullOk && depth >= 3 && staticEval >= beta && hasNonPawn(p, us)) {
        const R = depth >= 7 ? 3 : 2;
        p.makeNull();
        const s = -negamax(depth - 1 - R, -beta, -beta + 1, ply + 1, false);
        p.unmakeNull();
        if (stopped) return 0;
        if (s >= beta) return s >= MATE_BOUND ? beta : s;
      }
    }
  }

  const off = ply * SLOT;
  const end = p.gen(moveBuf, off, 0);
  scoreMoves(off, end, ttm, ply);
  const k1 = killers[ply * 2], k2 = killers[ply * 2 + 1];
  const futile = !pvNode && !inCheck && depth <= 3 && alpha > -MATE_BOUND && alpha < MATE_BOUND &&
    staticEval + FUT_MARGIN[depth] <= alpha;

  let legal = 0, best = -INF, bestMove = 0, flag = TT_UPPER;
  const rowBase = ply * (MAX_PLY + 1);
  for (let i = off; i < end; i++) {
    const m = pickNext(i, end);
    if (!p.tryMake(m, inCheck)) continue;
    legal++;
    const quiet = (m & (F_CAPTURE | PROMO_MASK)) === 0;
    const givesCheck = p.attacked(p.kingSq[them], us);
    if (futile && quiet && !givesCheck && legal > 1) {
      p.unmake();
      continue;
    }
    let s;
    if (legal === 1) {
      s = -negamax(depth - 1, -beta, -alpha, ply + 1, true);
    } else {
      let R = 0;
      if (depth >= 3 && quiet && !inCheck && !givesCheck && legal > (pvNode ? 4 : 2) && m !== k1 && m !== k2) {
        R = 1;
        if (depth >= 5 && legal > 8) R++;
        if (pvNode && R > 1) R--;
      }
      s = -negamax(depth - 1 - R, -alpha - 1, -alpha, ply + 1, true);
      if (s > alpha && R > 0 && !stopped) s = -negamax(depth - 1, -alpha - 1, -alpha, ply + 1, true);
      if (s > alpha && s < beta && !stopped) s = -negamax(depth - 1, -beta, -alpha, ply + 1, true);
    }
    p.unmake();
    if (stopped) return 0;
    if (s > best) {
      best = s;
      bestMove = m;
      if (s > alpha) {
        alpha = s;
        flag = TT_EXACT;
        // update PV
        const childBase = (ply + 1) * (MAX_PLY + 1);
        pvTable[rowBase + ply] = m;
        const cl = pvLen[ply + 1];
        for (let j = ply + 1; j < cl; j++) pvTable[rowBase + j] = pvTable[childBase + j];
        pvLen[ply] = cl > ply + 1 ? cl : ply + 1;
        if (s >= beta) {
          flag = TT_LOWER;
          if (quiet) {
            if (killers[ply * 2] !== m) {
              killers[ply * 2 + 1] = killers[ply * 2];
              killers[ply * 2] = m;
            }
            const hi2 = ((m >>> 25) << 7) | ((m >> 7) & 127);
            hist[hi2] += depth * depth;
            if (hist[hi2] > 400000) for (let j = 0; j < hist.length; j++) hist[j] >>= 1;
          }
          break;
        }
      }
    }
  }
  if (legal === 0) return inCheck ? -MATE + ply : drawScore(ply);
  ttStore(lo, hi, bestMove, best, depth, flag, ply);
  return best;
}

// ---------------------------------------------------------------------------
// Root / iterative deepening
// ---------------------------------------------------------------------------

function pvToSan(p, moves) {
  const out = [];
  let made = 0;
  for (const m of moves) {
    const legal = p.legalMoves();
    if (!legal.includes(m)) break;
    out.push(moveToSan(p, m, legal));
    p.make(m);
    made++;
  }
  while (made--) p.unmake();
  return out;
}

function moveToPlain(m) {
  const promo = (m >> 14) & 7;
  const o = { from: sqName(m & 127), to: sqName((m >> 7) & 127) };
  if (promo) o.promotion = ' pnbrqk'[promo];
  return o;
}

function isMateScore(s) {
  return s >= MATE_BOUND || s <= -MATE_BOUND;
}

function collectRootPv(m) {
  const out = [m];
  const base = 1 * (MAX_PLY + 1);
  for (let j = 1; j < pvLen[1]; j++) out.push(pvTable[base + j]);
  return out;
}

function iterativeDeepening(rootMoves, bonus, maxDepth, onInfo, t0) {
  const n = rootMoves.length;
  const rootNodes = new Float64Array(n);
  let bestMove = rootMoves[0];
  let bestScore = 0; // includes randomness bonus
  let bestRaw = 0; // pure search score
  let bestPv = [bestMove];
  let completed = 0;

  for (let depth = 1; depth <= maxDepth; depth++) {
    canStop = depth > 1;
    let alpha = -INF, beta = INF;
    if (depth >= 5 && !isMateScore(bestScore)) {
      alpha = bestScore - 40;
      beta = bestScore + 40;
    }
    let done = false;
    let passIdx = -1, passBest = -INF, passRaw = 0, passPv = null;
    while (!done) {
      let a = alpha;
      passIdx = -1;
      passBest = -INF;
      passPv = null;
      for (let i = 0; i < n; i++) {
        const m = rootMoves[i], bo = bonus[i];
        const n0 = nodes;
        pos.make(m);
        let s;
        if (i === 0) {
          s = -negamax(depth - 1, -(beta - bo), -(a - bo), 1, true);
        } else {
          s = -negamax(depth - 1, -(a - bo) - 1, -(a - bo), 1, true);
          if (!stopped && s + bo > a && s + bo < beta) s = -negamax(depth - 1, -(beta - bo), -(a - bo), 1, true);
        }
        pos.unmake();
        if (stopped) break;
        rootNodes[i] += nodes - n0;
        const total = isMateScore(s) ? s : s + bo;
        if (total > passBest) {
          passBest = total;
          passIdx = i;
          passRaw = s;
          if (total > a) {
            a = total;
            passPv = collectRootPv(m);
          }
          if (total >= beta) break;
        }
      }
      if (stopped) break;
      if (passBest <= alpha && alpha > -INF) {
        alpha = -INF; // fail low: re-search with open window below
      } else if (passBest >= beta && beta < INF) {
        beta = INF; // fail high
      } else {
        done = true;
      }
    }

    if (stopped) {
      // Use a move from the unfinished iteration only if it was fully searched and beat the window.
      if (passPv && passIdx >= 0 && passBest > alpha) {
        bestMove = rootMoves[passIdx];
        bestScore = passBest;
        bestRaw = passRaw;
        bestPv = passPv;
      }
      break;
    }

    completed = depth;
    bestMove = rootMoves[passIdx];
    bestScore = passBest;
    bestRaw = passRaw;
    bestPv = passPv || [bestMove];

    // Reorder root moves: best first, the rest by subtree size.
    const order = [];
    for (let i = 0; i < n; i++) order.push(i);
    order.sort((x, y) => (x === passIdx ? -1 : y === passIdx ? 1 : rootNodes[y] - rootNodes[x]));
    const rm = order.map((i) => rootMoves[i]);
    const bn = order.map((i) => bonus[i]);
    const nn = order.map((i) => rootNodes[i]);
    for (let i = 0; i < n; i++) {
      rootMoves[i] = rm[i];
      bonus[i] = bn[i];
      rootNodes[i] = nn[i];
    }

    if (onInfo) {
      try {
        onInfo({
          depth,
          score: bestRaw,
          nodes,
          timeMs: Math.round(now() - t0),
          pv: pvToSan(pos, bestPv),
        });
      } catch { /* ignore callback errors */ }
    }

    if (isMateScore(bestRaw) && depth >= MATE - Math.abs(bestRaw) + 2) break; // forced mate fully resolved
    if (now() >= deadline) break;
  }
  return { bestMove, bestRaw, bestPv, completed };
}

/**
 * Find the best move.
 * @param {object} o
 * @param {string} [o.startFen]
 * @param {Array<{from:string,to:string,promotion?:string}|string>} [o.moves] moves since startFen
 * @param {number} [o.level] 1..6
 * @param {number} [o.timeMs] optional time override (ms)
 * @param {number} [o.maxDepth] optional depth override
 * @param {(info:{depth:number,score:number,nodes:number,pv:string[],timeMs:number})=>void} [o.onInfo]
 */
export function searchBestMove(o = {}) {
  const t0 = now();
  const lv = Math.min(6, Math.max(1, Math.round(Number(o.level) || 3)));
  const cfg = LEVELS[lv - 1];
  const p = new Position(o.startFen || START_FEN);
  for (const mv of o.moves || []) {
    const m = parseMove(p, mv);
    if (!m) throw new Error('Illegal move in history: ' + JSON.stringify(mv));
    p.make(m);
  }
  const legal = p.legalMoves();
  if (legal.length === 0) {
    return { move: null, san: null, score: p.inCheck() ? -MATE : 0, depth: 0, nodes: 0, pv: [], timeMs: 0 };
  }

  const finish = (m, score, depth, pvMoves) => {
    const pv = pvToSan(p, pvMoves && pvMoves.length ? pvMoves : [m]);
    return {
      move: moveToPlain(m),
      san: moveToSan(p, m, legal),
      score,
      depth,
      nodes,
      pv,
      timeMs: Math.round(now() - t0),
    };
  };

  nodes = 0;
  // Levels >= 2 never miss a mate in one, whatever their randomness.
  if (lv >= 2) {
    for (const m of legal) {
      p.make(m);
      const mate = p.inCheck() && !p.hasLegalMove();
      p.unmake();
      if (mate) return finish(m, MATE - 1, 1, [m]);
    }
  }

  ensureTT();
  ttGen = (ttGen + 1) & 63;
  if (ttGen === 0) ttGen = 1;
  killers.fill(0);
  for (let i = 0; i < hist.length; i++) hist[i] >>= 3;
  pos = p;
  rootPly = p.ply;
  stopped = false;

  let limit = o.timeMs != null && Number(o.timeMs) > 0 ? Number(o.timeMs) : cfg.timeMs;
  let maxDepth = o.maxDepth != null ? Math.max(1, o.maxDepth | 0) : cfg.maxDepth;
  if (o.maxDepth == null && cfg.minDepth && cfg.minDepth < maxDepth) {
    maxDepth = cfg.minDepth + Math.floor(Math.random() * (maxDepth - cfg.minDepth + 1));
  }
  if (legal.length === 1) limit = Math.min(limit, 50);
  deadline = t0 + limit;

  // Root ordering: TT move, captures, ...
  const ti = p.lo & TT_MASK;
  const ttm = ttKey[ti] === p.hi ? ttMove[ti] : 0;
  for (let i = 0; i < legal.length; i++) moveBuf[i] = legal[i];
  scoreMoves(0, legal.length, ttm, 0);
  const rootMoves = [];
  for (let i = 0; i < legal.length; i++) rootMoves.push(pickNext(i, legal.length));
  const bonus = rootMoves.map(() => (cfg.randomness > 0 ? Math.floor(Math.random() * (cfg.randomness + 1)) : 0));

  let res;
  try {
    res = iterativeDeepening(rootMoves, bonus, maxDepth, o.onInfo, t0);
  } finally {
    pos = null;
    canStop = false;
  }

  let { bestMove, bestRaw, bestPv } = res;
  // Occasional outright blunder for the weakest persona.
  if (cfg.blunderChance > 0 && Math.random() < cfg.blunderChance && legal.length > 1) {
    bestMove = legal[Math.floor(Math.random() * legal.length)];
    pos = p;
    rootPly = p.ply;
    stopped = false;
    canStop = false;
    p.make(bestMove);
    bestRaw = -qsearch(-INF, INF, 1);
    p.unmake();
    pos = null;
    bestPv = [bestMove];
  }
  return finish(bestMove, bestRaw, Math.max(1, res.completed), bestPv);
}

/** Quiescence-resolved evaluation of a FEN, in centipawns from White's point of view. */
export function evaluateFen(fen) {
  const p = new Position(fen);
  const white = p.side === WHITE;
  if (!p.hasLegalMove()) {
    const s = p.inCheck() ? -MATE : 0;
    return white ? s : -s;
  }
  if (p.insufficientMaterial()) return 0;
  pos = p;
  rootPly = p.ply;
  stopped = false;
  canStop = false;
  nodes = 0;
  let s;
  try {
    s = qsearch(-INF, INF, 0);
  } finally {
    pos = null;
  }
  return white ? s : -s;
}

export { evaluate as evaluatePosition };
