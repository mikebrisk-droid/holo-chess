// Chess rules engine.
//
// Internals: 0x88 board (Uint8Array(128)), integer-encoded moves, make/unmake with
// a typed-array undo stack, incremental Zobrist hashing split into two 32-bit halves.
// The public `Chess` class wraps the fast `Position` with a friendly chess.js-like API.
// Plain ES module, no dependencies; runs in browsers, Web Workers and Node.

export const START_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';

// ---------------------------------------------------------------------------
// Encoding
// ---------------------------------------------------------------------------

export const WHITE = 0;
export const BLACK = 1;
export const PAWN = 1;
export const KNIGHT = 2;
export const BISHOP = 3;
export const ROOK = 4;
export const QUEEN = 5;
export const KING = 6;
// piece code = type | (color << 3): white pawn 1 .. white king 6, black pawn 9 .. black king 14

// Move layout (always a positive 31-bit int):
//   bits  0-6   from square (0x88)
//   bits  7-13  to square (0x88)
//   bits 14-16  promotion piece type (0 = none)
//   bit  17     capture
//   bit  18     en passant
//   bit  19     double pawn push
//   bit  20     castle
//   bits 21-24  captured piece code
//   bits 25-28  moving piece code
export const F_CAPTURE = 1 << 17;
export const F_EP = 1 << 18;
export const F_DOUBLE = 1 << 19;
export const F_CASTLE = 1 << 20;
export const PROMO_MASK = 7 << 14;

export const moveFrom = (m) => m & 127;
export const moveTo = (m) => (m >> 7) & 127;
export const movePromo = (m) => (m >> 14) & 7;
export const moveCaptured = (m) => (m >>> 21) & 15;
export const movePiece = (m) => (m >>> 25) & 15;

const WK = 1, WQ = 2, BK = 4, BQ = 8;

const FILES = 'abcdefgh';
const RANKS = '12345678';
const TYPE_CHARS = ' pnbrqk';
const SAN_PIECE = ['', '', 'N', 'B', 'R', 'Q', 'K'];
const FEN_CHARS = ['', 'P', 'N', 'B', 'R', 'Q', 'K', '', '', 'p', 'n', 'b', 'r', 'q', 'k'];
const FEN_CODE = { P: 1, N: 2, B: 3, R: 4, Q: 5, K: 6, p: 9, n: 10, b: 11, r: 12, q: 13, k: 14 };
const PROMO_TYPE = { n: KNIGHT, b: BISHOP, r: ROOK, q: QUEEN };

const KNIGHT_D = [33, 31, 18, 14, -14, -18, -31, -33];
const KING_D = [17, 16, 15, 1, -1, -15, -16, -17];
const BISHOP_D = [17, 15, -15, -17];
const ROOK_D = [16, 1, -1, -16];

/** The 64 valid 0x88 squares, a1..h8. */
export const SQ64 = new Uint8Array(64);
for (let i = 0; i < 64; i++) SQ64[i] = ((i >> 3) << 4) | (i & 7);

/** ALIGN[to - from + 119] = ray step if `to` lies on a queen line from `from`, else 0. */
export const ALIGN = new Int8Array(240);
for (let i = 0; i < 64; i++) {
  const f = SQ64[i];
  for (const d of KING_D) {
    for (let t = f + d; !(t & 0x88); t += d) ALIGN[t - f + 119] = d;
  }
}

const CASTLE_MASK = new Uint8Array(128).fill(15);
CASTLE_MASK[0x00] = 15 & ~WQ;
CASTLE_MASK[0x07] = 15 & ~WK;
CASTLE_MASK[0x04] = 15 & ~(WK | WQ);
CASTLE_MASK[0x70] = 15 & ~BQ;
CASTLE_MASK[0x77] = 15 & ~BK;
CASTLE_MASK[0x74] = 15 & ~(BK | BQ);

// ---------------------------------------------------------------------------
// Zobrist keys (deterministic so UI and worker agree)
// ---------------------------------------------------------------------------

let seed = 0x2f6b3a1d;
function rnd32() {
  // xorshift32
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return seed | 0;
}
const ZP_LO = new Int32Array(16 * 128);
const ZP_HI = new Int32Array(16 * 128);
for (let i = 0; i < ZP_LO.length; i++) {
  ZP_LO[i] = rnd32();
  ZP_HI[i] = rnd32();
}
const ZC_LO = new Int32Array(16);
const ZC_HI = new Int32Array(16);
for (let i = 1; i < 16; i++) {
  ZC_LO[i] = rnd32();
  ZC_HI[i] = rnd32();
}
const ZE_LO = new Int32Array(8);
const ZE_HI = new Int32Array(8);
for (let i = 0; i < 8; i++) {
  ZE_LO[i] = rnd32();
  ZE_HI[i] = rnd32();
}
const ZS_LO = rnd32();
const ZS_HI = rnd32();

// ---------------------------------------------------------------------------
// Square helpers
// ---------------------------------------------------------------------------

/** 0x88 index -> 'e4' */
export function sqName(sq) {
  return FILES[sq & 7] + RANKS[sq >> 4];
}

/** 'e4' -> 0x88 index, or -1 if invalid */
export function parseSq(s) {
  if (typeof s !== 'string' || s.length !== 2) return -1;
  const f = s.charCodeAt(0) - 97;
  const r = s.charCodeAt(1) - 49;
  if (f < 0 || f > 7 || r < 0 || r > 7) return -1;
  return (r << 4) | f;
}

// ---------------------------------------------------------------------------
// Position: the fast core
// ---------------------------------------------------------------------------

export class Position {
  constructor(fen) {
    this.board = new Uint8Array(128);
    this.side = WHITE;
    this.castle = 0;
    this.ep = 0; // en passant target square, 0 = none (a1 can never be one)
    this.halfmove = 0;
    this.fullmove = 1;
    this.kingSq = new Int32Array(2);
    this.count = new Int32Array(16); // piece counts by code
    this.lo = 0;
    this.hi = 0;
    this.ply = 0;
    this.cap = 0;
    this._grow(256);
    this._scratch = new Int32Array(320);
    this._pbuf = null;
    if (fen !== undefined) this.setFen(fen);
  }

  _grow(n) {
    const old = this.cap;
    const mk = (Ctor, prev) => {
      const a = new Ctor(n);
      if (prev) a.set(prev.subarray(0, old));
      return a;
    };
    this.uMove = mk(Int32Array, this.uMove);
    this.uCastle = mk(Uint8Array, this.uCastle);
    this.uEp = mk(Uint8Array, this.uEp);
    this.uHalf = mk(Int32Array, this.uHalf);
    this.uLo = mk(Int32Array, this.uLo);
    this.uHi = mk(Int32Array, this.uHi);
    this.cap = n;
  }

  clone() {
    const p = new Position();
    p.board.set(this.board);
    p.side = this.side;
    p.castle = this.castle;
    p.ep = this.ep;
    p.halfmove = this.halfmove;
    p.fullmove = this.fullmove;
    p.kingSq.set(this.kingSq);
    p.count.set(this.count);
    p.lo = this.lo;
    p.hi = this.hi;
    p._grow(this.cap);
    p.ply = this.ply;
    p.uMove.set(this.uMove);
    p.uCastle.set(this.uCastle);
    p.uEp.set(this.uEp);
    p.uHalf.set(this.uHalf);
    p.uLo.set(this.uLo);
    p.uHi.set(this.uHi);
    return p;
  }

  // ---- FEN ---------------------------------------------------------------

  setFen(fen) {
    if (typeof fen !== 'string') throw new Error('Invalid FEN: expected a string');
    const parts = fen.trim().split(/\s+/);
    if (parts.length < 4 || parts.length > 6) throw new Error('Invalid FEN: expected 6 space-separated fields');
    const [placement, sideStr, castleStr, epStr, halfStr = '0', fullStr = '1'] = parts;
    const rows = placement.split('/');
    if (rows.length !== 8) throw new Error('Invalid FEN: piece placement must have 8 ranks');
    const board = new Uint8Array(128);
    const count = new Int32Array(16);
    let wk = -1, bk = -1;
    for (let i = 0; i < 8; i++) {
      const rank = 7 - i;
      let file = 0;
      let prevDigit = false;
      for (const ch of rows[i]) {
        if (ch >= '1' && ch <= '8') {
          if (prevDigit) throw new Error('Invalid FEN: consecutive digits in rank ' + (rank + 1));
          file += ch.charCodeAt(0) - 48;
          prevDigit = true;
          continue;
        }
        prevDigit = false;
        const code = FEN_CODE[ch];
        if (!code) throw new Error(`Invalid FEN: unknown piece '${ch}'`);
        if (file > 7) throw new Error('Invalid FEN: too many squares in rank ' + (rank + 1));
        if ((code & 7) === PAWN && (rank === 0 || rank === 7)) throw new Error('Invalid FEN: pawn on first or last rank');
        const sq = (rank << 4) | file;
        board[sq] = code;
        count[code]++;
        if (code === 6) {
          if (wk >= 0) throw new Error('Invalid FEN: more than one white king');
          wk = sq;
        } else if (code === 14) {
          if (bk >= 0) throw new Error('Invalid FEN: more than one black king');
          bk = sq;
        }
        file++;
      }
      if (file !== 8) throw new Error('Invalid FEN: rank ' + (rank + 1) + ' does not describe 8 squares');
    }
    if (wk < 0 || bk < 0) throw new Error('Invalid FEN: each side needs exactly one king');

    if (sideStr !== 'w' && sideStr !== 'b') throw new Error('Invalid FEN: side to move must be w or b');
    const side = sideStr === 'w' ? WHITE : BLACK;

    if (!/^(-|K?Q?k?q?)$/.test(castleStr)) throw new Error('Invalid FEN: bad castling field');
    let castle = 0;
    // Rights that do not match the king/rook placement are dropped silently.
    if (castleStr.includes('K') && board[0x04] === 6 && board[0x07] === 4) castle |= WK;
    if (castleStr.includes('Q') && board[0x04] === 6 && board[0x00] === 4) castle |= WQ;
    if (castleStr.includes('k') && board[0x74] === 14 && board[0x77] === 12) castle |= BK;
    if (castleStr.includes('q') && board[0x74] === 14 && board[0x70] === 12) castle |= BQ;

    let ep = 0;
    if (epStr !== '-') {
      const sq = parseSq(epStr);
      if (sq < 0) throw new Error('Invalid FEN: bad en passant square');
      const r = sq >> 4;
      if ((side === WHITE && r !== 5) || (side === BLACK && r !== 2)) {
        throw new Error('Invalid FEN: en passant square on wrong rank');
      }
      const pawnSq = side === WHITE ? sq - 16 : sq + 16;
      const theirPawn = side === WHITE ? 9 : 1;
      const origin = side === WHITE ? sq + 16 : sq - 16;
      if (board[pawnSq] !== theirPawn || board[sq] !== 0 || board[origin] !== 0) {
        throw new Error('Invalid FEN: en passant square without a matching double-pushed pawn');
      }
      // Only keep it if a capture is actually possible (pseudo-legally), like modern FEN writers.
      const ours = side === WHITE ? 1 : 9;
      if (board[pawnSq - 1] === ours || board[pawnSq + 1] === ours) ep = sq;
    }

    if (!/^\d+$/.test(halfStr)) throw new Error('Invalid FEN: bad halfmove clock');
    if (!/^\d+$/.test(fullStr)) throw new Error('Invalid FEN: bad fullmove number');
    const halfmove = parseInt(halfStr, 10);
    const fullmove = Math.max(1, parseInt(fullStr, 10));

    this.board = board;
    this.count = count;
    this.side = side;
    this.castle = castle;
    this.ep = ep;
    this.halfmove = halfmove;
    this.fullmove = fullmove;
    this.kingSq[0] = wk;
    this.kingSq[1] = bk;
    this.ply = 0;
    this._computeHash();
    if (this.attacked(this.kingSq[side ^ 1], side)) {
      throw new Error('Invalid FEN: the side not to move is in check');
    }
  }

  fen() {
    const b = this.board;
    let s = '';
    for (let r = 7; r >= 0; r--) {
      let empty = 0;
      for (let f = 0; f < 8; f++) {
        const p = b[(r << 4) | f];
        if (!p) {
          empty++;
        } else {
          if (empty) {
            s += empty;
            empty = 0;
          }
          s += FEN_CHARS[p];
        }
      }
      if (empty) s += empty;
      if (r) s += '/';
    }
    let c = '';
    if (this.castle & WK) c += 'K';
    if (this.castle & WQ) c += 'Q';
    if (this.castle & BK) c += 'k';
    if (this.castle & BQ) c += 'q';
    return `${s} ${this.side === WHITE ? 'w' : 'b'} ${c || '-'} ${this.ep ? sqName(this.ep) : '-'} ${this.halfmove} ${this.fullmove}`;
  }

  _computeHash() {
    let lo = 0, hi = 0;
    for (let i = 0; i < 64; i++) {
      const sq = SQ64[i];
      const p = this.board[sq];
      if (p) {
        lo ^= ZP_LO[(p << 7) | sq];
        hi ^= ZP_HI[(p << 7) | sq];
      }
    }
    lo ^= ZC_LO[this.castle];
    hi ^= ZC_HI[this.castle];
    if (this.ep) {
      lo ^= ZE_LO[this.ep & 7];
      hi ^= ZE_HI[this.ep & 7];
    }
    if (this.side === BLACK) {
      lo ^= ZS_LO;
      hi ^= ZS_HI;
    }
    this.lo = lo;
    this.hi = hi;
  }

  /** Position key as a 16-hex-digit string. */
  key() {
    return (this.hi >>> 0).toString(16).padStart(8, '0') + (this.lo >>> 0).toString(16).padStart(8, '0');
  }

  // ---- attacks -----------------------------------------------------------

  /** Is square `sq` attacked by any piece of color `by`? */
  attacked(sq, by) {
    const b = this.board;
    let t;
    if (by === WHITE) {
      t = sq - 15;
      if (!(t & 0x88) && b[t] === 1) return true;
      t = sq - 17;
      if (!(t & 0x88) && b[t] === 1) return true;
    } else {
      t = sq + 15;
      if (!(t & 0x88) && b[t] === 9) return true;
      t = sq + 17;
      if (!(t & 0x88) && b[t] === 9) return true;
    }
    const c = by << 3;
    const kn = KNIGHT | c;
    for (let i = 0; i < 8; i++) {
      t = sq + KNIGHT_D[i];
      if (!(t & 0x88) && b[t] === kn) return true;
    }
    const kg = KING | c;
    for (let i = 0; i < 8; i++) {
      t = sq + KING_D[i];
      if (!(t & 0x88) && b[t] === kg) return true;
    }
    const q = QUEEN | c;
    const r = ROOK | c;
    for (let i = 0; i < 4; i++) {
      const d = ROOK_D[i];
      for (t = sq + d; !(t & 0x88); t += d) {
        const p = b[t];
        if (p) {
          if (p === r || p === q) return true;
          break;
        }
      }
    }
    const bi = BISHOP | c;
    for (let i = 0; i < 4; i++) {
      const d = BISHOP_D[i];
      for (t = sq + d; !(t & 0x88); t += d) {
        const p = b[t];
        if (p) {
          if (p === bi || p === q) return true;
          break;
        }
      }
    }
    return false;
  }

  /** All squares holding pieces of color `by` that attack `sq` (pseudo-attacks; pins ignored). */
  attackersOf(sq, by) {
    const b = this.board;
    const out = [];
    let t;
    const pawn = PAWN | (by << 3);
    const pd = by === WHITE ? [-15, -17] : [15, 17];
    for (const d of pd) {
      t = sq + d;
      if (!(t & 0x88) && b[t] === pawn) out.push(t);
    }
    const c = by << 3;
    for (const d of KNIGHT_D) {
      t = sq + d;
      if (!(t & 0x88) && b[t] === (KNIGHT | c)) out.push(t);
    }
    for (const d of KING_D) {
      t = sq + d;
      if (!(t & 0x88) && b[t] === (KING | c)) out.push(t);
    }
    for (const d of KING_D) {
      const diag = d === 17 || d === 15 || d === -15 || d === -17;
      for (t = sq + d; !(t & 0x88); t += d) {
        const p = b[t];
        if (p) {
          if (p === (QUEEN | c) || p === ((diag ? BISHOP : ROOK) | c)) out.push(t);
          break;
        }
      }
    }
    return out;
  }

  inCheck() {
    return this.attacked(this.kingSq[this.side], this.side ^ 1);
  }

  // ---- move generation ----------------------------------------------------

  /**
   * Generate pseudo-legal moves into `buf` starting at index `n`; returns the new end index.
   * mode 0 = all moves; mode 1 = captures and queen promotions only (quiescence).
   */
  gen(buf, n, mode) {
    const b = this.board;
    const us = this.side;
    const them = us ^ 1;
    for (let i = 0; i < 64; i++) {
      const sq = SQ64[i];
      const p = b[sq];
      if (p === 0 || (p >> 3) !== us) continue;
      const base = (p << 25) | sq;
      switch (p & 7) {
        case PAWN: {
          const fwd = us === WHITE ? 16 : -16;
          const r = sq >> 4;
          const promoting = us === WHITE ? r === 6 : r === 1;
          const t = sq + fwd;
          if (b[t] === 0) {
            if (promoting) {
              const mv = base | (t << 7);
              buf[n++] = mv | (QUEEN << 14);
              if (mode === 0) {
                buf[n++] = mv | (ROOK << 14);
                buf[n++] = mv | (BISHOP << 14);
                buf[n++] = mv | (KNIGHT << 14);
              }
            } else if (mode === 0) {
              buf[n++] = base | (t << 7);
              if (r === (us === WHITE ? 1 : 6) && b[t + fwd] === 0) {
                buf[n++] = base | ((t + fwd) << 7) | F_DOUBLE;
              }
            }
          }
          for (let k = -1; k <= 1; k += 2) {
            const c = t + k;
            if (c & 0x88) continue;
            const q = b[c];
            if (q !== 0) {
              if ((q >> 3) === them) {
                const mv = base | (c << 7) | F_CAPTURE | (q << 21);
                if (promoting) {
                  buf[n++] = mv | (QUEEN << 14);
                  if (mode === 0) {
                    buf[n++] = mv | (ROOK << 14);
                    buf[n++] = mv | (BISHOP << 14);
                    buf[n++] = mv | (KNIGHT << 14);
                  }
                } else {
                  buf[n++] = mv;
                }
              }
            } else if (c === this.ep && c !== 0) {
              buf[n++] = base | (c << 7) | F_CAPTURE | F_EP | ((PAWN | (them << 3)) << 21);
            }
          }
          break;
        }
        case KNIGHT: {
          for (let k = 0; k < 8; k++) {
            const t = sq + KNIGHT_D[k];
            if (t & 0x88) continue;
            const q = b[t];
            if (q === 0) {
              if (mode === 0) buf[n++] = base | (t << 7);
            } else if ((q >> 3) === them) {
              buf[n++] = base | (t << 7) | F_CAPTURE | (q << 21);
            }
          }
          break;
        }
        case BISHOP:
          n = this._slide(buf, n, mode, sq, base, BISHOP_D, them);
          break;
        case ROOK:
          n = this._slide(buf, n, mode, sq, base, ROOK_D, them);
          break;
        case QUEEN:
          n = this._slide(buf, n, mode, sq, base, KING_D, them);
          break;
        case KING: {
          for (let k = 0; k < 8; k++) {
            const t = sq + KING_D[k];
            if (t & 0x88) continue;
            const q = b[t];
            if (q === 0) {
              if (mode === 0) buf[n++] = base | (t << 7);
            } else if ((q >> 3) === them) {
              buf[n++] = base | (t << 7) | F_CAPTURE | (q << 21);
            }
          }
          if (mode === 0 && this.castle) {
            // Rights imply king and rook are on their home squares.
            if (us === WHITE) {
              if ((this.castle & WK) && b[0x05] === 0 && b[0x06] === 0 &&
                  !this.attacked(0x04, BLACK) && !this.attacked(0x05, BLACK)) {
                buf[n++] = base | (0x06 << 7) | F_CASTLE;
              }
              if ((this.castle & WQ) && b[0x03] === 0 && b[0x02] === 0 && b[0x01] === 0 &&
                  !this.attacked(0x04, BLACK) && !this.attacked(0x03, BLACK)) {
                buf[n++] = base | (0x02 << 7) | F_CASTLE;
              }
            } else {
              if ((this.castle & BK) && b[0x75] === 0 && b[0x76] === 0 &&
                  !this.attacked(0x74, WHITE) && !this.attacked(0x75, WHITE)) {
                buf[n++] = base | (0x76 << 7) | F_CASTLE;
              }
              if ((this.castle & BQ) && b[0x73] === 0 && b[0x72] === 0 && b[0x71] === 0 &&
                  !this.attacked(0x74, WHITE) && !this.attacked(0x73, WHITE)) {
                buf[n++] = base | (0x72 << 7) | F_CASTLE;
              }
            }
          }
          break;
        }
      }
    }
    return n;
  }

  _slide(buf, n, mode, sq, base, dirs, them) {
    const b = this.board;
    for (let k = 0; k < dirs.length; k++) {
      const d = dirs[k];
      for (let t = sq + d; !(t & 0x88); t += d) {
        const q = b[t];
        if (q === 0) {
          if (mode === 0) buf[n++] = base | (t << 7);
        } else {
          if ((q >> 3) === them) buf[n++] = base | (t << 7) | F_CAPTURE | (q << 21);
          break;
        }
      }
    }
    return n;
  }

  // ---- make / unmake -------------------------------------------------------

  make(m) {
    const ply = this.ply;
    if (ply + 1 >= this.cap) this._grow(this.cap * 2);
    const b = this.board;
    this.uMove[ply] = m;
    this.uCastle[ply] = this.castle;
    this.uEp[ply] = this.ep;
    this.uHalf[ply] = this.halfmove;
    this.uLo[ply] = this.lo;
    this.uHi[ply] = this.hi;

    const from = m & 127;
    const to = (m >> 7) & 127;
    const piece = (m >>> 25) & 15;
    const cap = (m >>> 21) & 15;
    const promo = (m >> 14) & 7;
    const us = this.side;
    let lo = this.lo, hi = this.hi;
    let k = (piece << 7) | from;
    lo ^= ZP_LO[k];
    hi ^= ZP_HI[k];
    b[from] = 0;

    if (cap !== 0) {
      let csq = to;
      if (m & F_EP) {
        csq = us === WHITE ? to - 16 : to + 16;
        b[csq] = 0;
      }
      k = (cap << 7) | csq;
      lo ^= ZP_LO[k];
      hi ^= ZP_HI[k];
      this.count[cap]--;
      this.halfmove = 0;
    } else if ((piece & 7) === PAWN) {
      this.halfmove = 0;
    } else {
      this.halfmove++;
    }

    let np = piece;
    if (promo !== 0) {
      np = promo | (us << 3);
      this.count[piece]--;
      this.count[np]++;
    }
    b[to] = np;
    k = (np << 7) | to;
    lo ^= ZP_LO[k];
    hi ^= ZP_HI[k];

    if ((piece & 7) === KING) {
      this.kingSq[us] = to;
      if (m & F_CASTLE) {
        let rf, rt;
        if (to > from) {
          rf = from + 3;
          rt = from + 1;
        } else {
          rf = from - 4;
          rt = from - 1;
        }
        const rook = ROOK | (us << 3);
        b[rf] = 0;
        b[rt] = rook;
        lo ^= ZP_LO[(rook << 7) | rf] ^ ZP_LO[(rook << 7) | rt];
        hi ^= ZP_HI[(rook << 7) | rf] ^ ZP_HI[(rook << 7) | rt];
      }
    }

    const oc = this.castle;
    if (oc !== 0) {
      const nc = oc & CASTLE_MASK[from] & CASTLE_MASK[to];
      if (nc !== oc) {
        lo ^= ZC_LO[oc] ^ ZC_LO[nc];
        hi ^= ZC_HI[oc] ^ ZC_HI[nc];
        this.castle = nc;
      }
    }

    if (this.ep !== 0) {
      lo ^= ZE_LO[this.ep & 7];
      hi ^= ZE_HI[this.ep & 7];
      this.ep = 0;
    }
    if (m & F_DOUBLE) {
      // Record the e.p. square only when an enemy pawn could actually capture.
      const ep = (from + to) >> 1;
      const ePawn = PAWN | ((us ^ 1) << 3);
      // to±1 can be an off-board "ghost" square; those always hold 0.
      if (b[to + 1] === ePawn || b[to - 1] === ePawn) {
        this.ep = ep;
        lo ^= ZE_LO[ep & 7];
        hi ^= ZE_HI[ep & 7];
      }
    }

    if (us === BLACK) this.fullmove++;
    this.side = us ^ 1;
    this.lo = lo ^ ZS_LO;
    this.hi = hi ^ ZS_HI;
    this.ply = ply + 1;
  }

  unmake() {
    const ply = --this.ply;
    const m = this.uMove[ply];
    this.castle = this.uCastle[ply];
    this.ep = this.uEp[ply];
    this.halfmove = this.uHalf[ply];
    this.lo = this.uLo[ply];
    this.hi = this.uHi[ply];
    const us = this.side ^ 1;
    this.side = us;
    if (us === BLACK) this.fullmove--;

    const b = this.board;
    const from = m & 127;
    const to = (m >> 7) & 127;
    const piece = (m >>> 25) & 15;
    const cap = (m >>> 21) & 15;
    const promo = (m >> 14) & 7;

    b[from] = piece;
    if (promo !== 0) {
      this.count[piece]++;
      this.count[promo | (us << 3)]--;
    }
    if (m & F_EP) {
      b[to] = 0;
      b[us === WHITE ? to - 16 : to + 16] = cap;
    } else {
      b[to] = cap;
    }
    if (cap !== 0) this.count[cap]++;
    if ((piece & 7) === KING) {
      this.kingSq[us] = from;
      if (m & F_CASTLE) {
        let rf, rt;
        if (to > from) {
          rf = from + 3;
          rt = from + 1;
        } else {
          rf = from - 4;
          rt = from - 1;
        }
        b[rt] = 0;
        b[rf] = ROOK | (us << 3);
      }
    }
  }

  /** Pass the turn (for null-move pruning). Resets the halfmove clock so repetition scans stop here. */
  makeNull() {
    const ply = this.ply;
    if (ply + 1 >= this.cap) this._grow(this.cap * 2);
    this.uMove[ply] = 0;
    this.uCastle[ply] = this.castle;
    this.uEp[ply] = this.ep;
    this.uHalf[ply] = this.halfmove;
    this.uLo[ply] = this.lo;
    this.uHi[ply] = this.hi;
    let lo = this.lo ^ ZS_LO, hi = this.hi ^ ZS_HI;
    if (this.ep !== 0) {
      lo ^= ZE_LO[this.ep & 7];
      hi ^= ZE_HI[this.ep & 7];
      this.ep = 0;
    }
    this.lo = lo;
    this.hi = hi;
    this.halfmove = 0;
    this.side ^= 1;
    this.ply = ply + 1;
  }

  unmakeNull() {
    const ply = --this.ply;
    this.castle = this.uCastle[ply];
    this.ep = this.uEp[ply];
    this.halfmove = this.uHalf[ply];
    this.lo = this.uLo[ply];
    this.hi = this.uHi[ply];
    this.side ^= 1;
  }

  /**
   * Make a pseudo-legal move if it is legal. Returns true (move made) or false (position unchanged).
   * Skips the expensive king-safety test when the move provably cannot expose the king.
   */
  tryMake(m, inCheck) {
    const us = this.side;
    const test = inCheck || (m & F_EP) !== 0 || ((m >>> 25) & 7) === KING ||
      ALIGN[(m & 127) - this.kingSq[us] + 119] !== 0;
    this.make(m);
    if (test && this.attacked(this.kingSq[us], us ^ 1)) {
      this.unmake();
      return false;
    }
    return true;
  }

  /** Legality test for a pseudo-legal move without leaving it on the board. */
  isLegal(m, inCheck) {
    if (this.tryMake(m, inCheck)) {
      this.unmake();
      return true;
    }
    return false;
  }

  /** Array of legal move ints. */
  legalMoves() {
    const buf = this._scratch;
    const n = this.gen(buf, 0, 0);
    const inCheck = this.inCheck();
    const out = [];
    for (let i = 0; i < n; i++) {
      const m = buf[i];
      if (this.isLegal(m, inCheck)) out.push(m);
    }
    return out;
  }

  hasLegalMove() {
    const buf = this._scratch;
    const n = this.gen(buf, 0, 0);
    const inCheck = this.inCheck();
    for (let i = 0; i < n; i++) {
      if (this.isLegal(buf[i], inCheck)) return true;
    }
    return false;
  }

  // ---- draw helpers ----------------------------------------------------------

  /** True if the current position already occurred (2-fold) since the last irreversible move. */
  isRepetition() {
    const lo = this.lo, hi = this.hi;
    const stop = Math.max(0, this.ply - this.halfmove);
    for (let i = this.ply - 2; i >= stop; i -= 2) {
      if (this.uLo[i] === lo && this.uHi[i] === hi) return true;
    }
    return false;
  }

  /** Number of times the current position has occurred (including now). */
  repetitionCount() {
    const lo = this.lo, hi = this.hi;
    const stop = Math.max(0, this.ply - this.halfmove);
    let n = 1;
    for (let i = this.ply - 2; i >= stop; i -= 2) {
      if (this.uLo[i] === lo && this.uHi[i] === hi) n++;
    }
    return n;
  }

  insufficientMaterial() {
    const c = this.count;
    if (c[1] || c[9] || c[4] || c[12] || c[5] || c[13]) return false;
    const minors = c[2] + c[3] + c[10] + c[11];
    if (minors <= 1) return true;
    if (c[2] || c[10]) return false;
    // Only bishops left: dead position if they all live on one square color.
    let color = -1;
    for (let i = 0; i < 64; i++) {
      const sq = SQ64[i];
      const p = this.board[sq];
      if ((p & 7) === BISHOP) {
        const sc = ((sq >> 4) + (sq & 7)) & 1;
        if (color < 0) color = sc;
        else if (color !== sc) return false;
      }
    }
    return true;
  }

  // ---- perft -------------------------------------------------------------------

  perft(depth) {
    if (depth <= 0) return 1;
    if (!this._pbuf || this._pbuf.length < (depth + 1) * 320) this._pbuf = new Int32Array((depth + 1) * 320);
    return this._perft(depth, 0);
  }

  _perft(depth, off) {
    const buf = this._pbuf;
    const end = this.gen(buf, off, 0);
    const us = this.side;
    const them = us ^ 1;
    const inCheck = this.attacked(this.kingSq[us], them);
    let nodes = 0;
    if (depth === 1) {
      const k = this.kingSq[us];
      for (let i = off; i < end; i++) {
        const m = buf[i];
        if (!inCheck && (m & F_EP) === 0 && ((m >>> 25) & 7) !== KING && ALIGN[(m & 127) - k + 119] === 0) {
          nodes++;
          continue;
        }
        this.make(m);
        if (!this.attacked(this.kingSq[us], them)) nodes++;
        this.unmake();
      }
      return nodes;
    }
    for (let i = off; i < end; i++) {
      if (this.tryMake(buf[i], inCheck)) {
        nodes += this._perft(depth - 1, end);
        this.unmake();
      }
    }
    return nodes;
  }
}

// ---------------------------------------------------------------------------
// SAN / move parsing helpers (operate on a Position)
// ---------------------------------------------------------------------------

/** UCI-style long algebraic: 'e2e4', 'e7e8q' */
export function moveToLan(m) {
  const promo = (m >> 14) & 7;
  return sqName(m & 127) + sqName((m >> 7) & 127) + (promo ? TYPE_CHARS[promo] : '');
}

/** SAN without the check/mate suffix. `legal` = legal move ints of the position. */
function sanBase(m, legal) {
  const from = m & 127;
  const to = (m >> 7) & 127;
  const type = (m >>> 25) & 7;
  const promo = (m >> 14) & 7;
  if (m & F_CASTLE) return to > from ? 'O-O' : 'O-O-O';
  if (type === PAWN) {
    let s = (m & F_CAPTURE) ? FILES[from & 7] + 'x' + sqName(to) : sqName(to);
    if (promo) s += '=' + SAN_PIECE[promo];
    return s;
  }
  let s = SAN_PIECE[type];
  let ambiguous = false, sameFile = false, sameRank = false;
  for (let i = 0; i < legal.length; i++) {
    const o = legal[i];
    if (o === m || ((o >>> 25) & 7) !== type || ((o >> 7) & 127) !== to) continue;
    const of = o & 127;
    if (of === from) continue;
    ambiguous = true;
    if ((of & 7) === (from & 7)) sameFile = true;
    if ((of >> 4) === (from >> 4)) sameRank = true;
  }
  if (ambiguous) {
    if (!sameFile) s += FILES[from & 7];
    else if (!sameRank) s += RANKS[from >> 4];
    else s += sqName(from);
  }
  if (m & F_CAPTURE) s += 'x';
  return s + sqName(to);
}

/** Returns 0 (no check), 1 (check) or 2 (checkmate) for a legal move. */
function checkState(pos, m) {
  pos.make(m);
  let r = 0;
  if (pos.inCheck()) r = pos.hasLegalMove() ? 1 : 2;
  pos.unmake();
  return r;
}

/** Full SAN (with +/#) for a legal move. `legal` is optional (computed if omitted). */
export function moveToSan(pos, m, legal) {
  const l = legal || pos.legalMoves();
  const cs = checkState(pos, m);
  return sanBase(m, l) + (cs === 2 ? '#' : cs === 1 ? '+' : '');
}

/** Build the public Move object for a legal move (before it is played). */
export function moveToObject(pos, m, legal) {
  const l = legal || pos.legalMoves();
  const from = m & 127;
  const to = (m >> 7) & 127;
  const piece = (m >>> 25) & 15;
  const cap = (m >>> 21) & 15;
  const promo = (m >> 14) & 7;
  const color = pos.side === WHITE ? 'w' : 'b';
  const cs = checkState(pos, m);
  const castle = (m & F_CASTLE) ? (to > from ? 'k' : 'q') : null;
  const mv = {
    from: sqName(from),
    to: sqName(to),
    color,
    piece: TYPE_CHARS[piece & 7],
    san: sanBase(m, l) + (cs === 2 ? '#' : cs === 1 ? '+' : ''),
    lan: moveToLan(m),
    flags: {
      capture: cap !== 0,
      enPassant: (m & F_EP) !== 0,
      doublePush: (m & F_DOUBLE) !== 0,
      castle,
      promotion: promo !== 0,
      check: cs !== 0,
      checkmate: cs === 2,
    },
  };
  if (cap) {
    mv.captured = TYPE_CHARS[cap & 7];
    mv.captureSquare = sqName((m & F_EP) ? (color === 'w' ? to - 16 : to + 16) : to);
  }
  if (promo) mv.promotion = TYPE_CHARS[promo];
  if (castle) {
    mv.rookFrom = sqName(castle === 'k' ? from + 3 : from - 4);
    mv.rookTo = sqName(castle === 'k' ? from + 1 : from - 1);
  }
  return mv;
}

const SAN_RE = /^([NBRQK])?([a-h])?([1-8])?(x)?([a-h][1-8])(?:=?([NBRQnbrq]))?$/;

/**
 * Resolve user input to a legal move int (0 if illegal / unparseable).
 * Accepts { from, to, promotion? } objects, SAN ('Nf3', 'exd5', 'O-O', 'e8=Q', trailing +/# ok)
 * and long algebraic ('e2e4', 'e7e8q').
 */
export function parseMove(pos, input, legal) {
  const l = legal || pos.legalMoves();
  if (input && typeof input === 'object') {
    const from = parseSq(input.from);
    const to = parseSq(input.to);
    if (from < 0 || to < 0) return 0;
    let want = 0;
    if (input.promotion != null && input.promotion !== '') {
      want = PROMO_TYPE[String(input.promotion).toLowerCase()] || -1;
    }
    for (let i = 0; i < l.length; i++) {
      const m = l[i];
      if ((m & 127) !== from || ((m >> 7) & 127) !== to) continue;
      const promo = (m >> 14) & 7;
      if (promo === 0) return m; // promotion field is ignored for non-promoting moves
      if (want === -1) return 0;
      if (promo === (want || QUEEN)) return m;
    }
    return 0;
  }
  if (typeof input !== 'string') return 0;
  let s = input.trim().replace(/\s*e\.?p\.?$/i, '').replace(/[+#?!]+$/, '');
  if (s === '0-0' || s === 'o-o') s = 'O-O';
  else if (s === '0-0-0' || s === 'o-o-o') s = 'O-O-O';
  if (!s) return 0;
  // 1) exact SAN
  for (let i = 0; i < l.length; i++) {
    if (sanBase(l[i], l) === s) return l[i];
  }
  // 2) long algebraic (e2e4, e2-e4, e7e8q, e7e8=Q)
  const lan = s.replace(/[-=]/g, '').toLowerCase();
  if (/^[a-h][1-8][a-h][1-8][nbrq]?$/.test(lan)) {
    const m = parseMove(pos, { from: lan.slice(0, 2), to: lan.slice(2, 4), promotion: lan[4] }, l);
    if (m) return m;
  }
  // 3) sloppy SAN: over-disambiguated ('Ngf3'), missing '=' ('e8Q'), missing 'x', 'Pe4'
  const mm = SAN_RE.exec(s.replace(/^P/, ''));
  if (!mm) return 0;
  const type = mm[1] ? ' PNBRQK'.indexOf(mm[1]) : PAWN;
  const ff = mm[2] ? mm[2].charCodeAt(0) - 97 : -1;
  const fr = mm[3] ? mm[3].charCodeAt(0) - 49 : -1;
  const to = parseSq(mm[5]);
  const promo = mm[6] ? PROMO_TYPE[mm[6].toLowerCase()] : 0;
  let found = 0;
  for (let i = 0; i < l.length; i++) {
    const m = l[i];
    if (((m >>> 25) & 7) !== type || ((m >> 7) & 127) !== to) continue;
    const from = m & 127;
    if (ff >= 0 && (from & 7) !== ff) continue;
    if (fr >= 0 && (from >> 4) !== fr) continue;
    const mp = (m >> 14) & 7;
    if (mp !== (promo || (mp ? QUEEN : 0))) continue;
    if (found) return 0; // still ambiguous
    found = m;
  }
  return found;
}

// ---------------------------------------------------------------------------
// Public chess.js-like API
// ---------------------------------------------------------------------------

export class Chess {
  constructor(fen = START_FEN) {
    this.load(fen);
  }

  /** Load a FEN. Throws Error on invalid FEN (the current game is kept in that case). */
  load(fen) {
    const p = new Position();
    p.setFen(fen);
    this._pos = p;
    this._history = [];
    this._startFen = p.fen();
  }

  reset() {
    this.load(START_FEN);
  }

  clone() {
    const c = Object.create(Chess.prototype);
    c._pos = this._pos.clone();
    c._history = this._history.slice();
    c._startFen = this._startFen;
    return c;
  }

  /** The underlying fast Position (shared, do not mutate unless you know what you are doing). */
  get position() {
    return this._pos;
  }

  startFen() {
    return this._startFen;
  }

  fen() {
    return this._pos.fen();
  }

  turn() {
    return this._pos.side === WHITE ? 'w' : 'b';
  }

  get(square) {
    const sq = parseSq(square);
    if (sq < 0) return null;
    const p = this._pos.board[sq];
    if (!p) return null;
    return { type: TYPE_CHARS[p & 7], color: p >> 3 ? 'b' : 'w' };
  }

  pieces() {
    const out = [];
    const b = this._pos.board;
    for (let i = 0; i < 64; i++) {
      const sq = SQ64[i];
      const p = b[sq];
      if (p) out.push({ square: sqName(sq), type: TYPE_CHARS[p & 7], color: p >> 3 ? 'b' : 'w' });
    }
    return out;
  }

  /** 8x8 array, board()[0] is rank 8, board()[0][0] is a8. Empty squares are null. */
  board() {
    const rows = [];
    for (let r = 7; r >= 0; r--) {
      const row = [];
      for (let f = 0; f < 8; f++) {
        const sq = (r << 4) | f;
        const p = this._pos.board[sq];
        row.push(p ? { square: sqName(sq), type: TYPE_CHARS[p & 7], color: p >> 3 ? 'b' : 'w' } : null);
      }
      rows.push(row);
    }
    return rows;
  }

  /** Legal moves as Move objects. opts.square restricts to moves from that square. */
  moves(opts = {}) {
    const pos = this._pos;
    const legal = pos.legalMoves();
    let list = legal;
    if (opts && opts.square !== undefined) {
      const sq = parseSq(opts.square);
      if (sq < 0) return [];
      list = legal.filter((m) => (m & 127) === sq);
    }
    return list.map((m) => moveToObject(pos, m, legal));
  }

  /** Play a move ({from,to,promotion?} or SAN/LAN string). Returns the Move, or null if illegal. */
  move(input) {
    const pos = this._pos;
    let m = 0, legal;
    try {
      legal = pos.legalMoves();
      m = parseMove(pos, input, legal);
    } catch {
      return null;
    }
    if (!m) return null;
    const obj = moveToObject(pos, m, legal);
    pos.make(m);
    this._history.push(obj);
    return obj;
  }

  undo() {
    if (!this._history.length) return null;
    this._pos.unmake();
    return this._history.pop();
  }

  history() {
    return this._history.slice();
  }

  lastMove() {
    return this._history.length ? this._history[this._history.length - 1] : null;
  }

  inCheck() {
    return this._pos.inCheck();
  }

  isCheckmate() {
    return this._pos.inCheck() && !this._pos.hasLegalMove();
  }

  isStalemate() {
    return !this._pos.inCheck() && !this._pos.hasLegalMove();
  }

  isThreefoldRepetition() {
    return this._pos.repetitionCount() >= 3;
  }

  isInsufficientMaterial() {
    return this._pos.insufficientMaterial();
  }

  isFiftyMoveRule() {
    return this._pos.halfmove >= 100 && !this.isCheckmate();
  }

  isDraw() {
    return this.isStalemate() || this.isInsufficientMaterial() || this.isThreefoldRepetition() || this.isFiftyMoveRule();
  }

  isGameOver() {
    return this.status().over;
  }

  status() {
    const pos = this._pos;
    const check = pos.inCheck();
    if (!pos.hasLegalMove()) {
      if (check) return { over: true, result: pos.side === WHITE ? '0-1' : '1-0', reason: 'checkmate', check: true };
      return { over: true, result: '1/2-1/2', reason: 'stalemate', check: false };
    }
    if (pos.insufficientMaterial()) return { over: true, result: '1/2-1/2', reason: 'insufficient-material', check };
    if (pos.repetitionCount() >= 3) return { over: true, result: '1/2-1/2', reason: 'repetition', check };
    if (pos.halfmove >= 100) return { over: true, result: '1/2-1/2', reason: 'fifty-move', check };
    return { over: false, result: null, reason: null, check };
  }

  kingSquare(color = this.turn()) {
    return sqName(this._pos.kingSq[color === 'b' ? BLACK : WHITE]);
  }

  /**
   * Squares of `byColor` pieces attacking `square`. If byColor is omitted: the opponent of the
   * piece on the square, or of the side to move when the square is empty.
   */
  attackers(square, byColor) {
    const sq = parseSq(square);
    if (sq < 0) return [];
    let by;
    if (byColor === 'w' || byColor === 'b') {
      by = byColor === 'w' ? WHITE : BLACK;
    } else {
      const p = this._pos.board[sq];
      by = p ? (p >> 3) ^ 1 : this._pos.side ^ 1;
    }
    return this._pos.attackersOf(sq, by).map(sqName);
  }

  perft(depth) {
    return this._pos.perft(depth);
  }

  /** Movetext with move numbers, e.g. "1. e4 e5 2. Nf3". */
  pgn() {
    const parts = this._startFen.split(' ');
    let num = parseInt(parts[5], 10) || 1;
    let side = parts[1];
    const out = [];
    this._history.forEach((mv, i) => {
      if (side === 'w') {
        out.push(`${num}. ${mv.san}`);
      } else {
        out.push(i === 0 ? `${num}... ${mv.san}` : mv.san);
        num++;
      }
      side = side === 'w' ? 'b' : 'w';
    });
    return out.join(' ');
  }

  /** String key of the current position (placement + turn + castling + capturable e.p.). */
  hash() {
    return this._pos.key();
  }

  moveNumber() {
    return this._pos.fullmove;
  }

  halfmoveClock() {
    return this._pos.halfmove;
  }
}
