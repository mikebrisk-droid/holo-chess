import { Chess, START_FEN } from '../chess/engine.js';
import { LEVELS } from '../chess/ai.js';
import { quip, PERSONAS } from './personas.js';
import { audio } from '../audio.js';
import { squareToWorld } from '../scene/board.js';
import { tweens } from '../scene/tween.js';

// `?nosave` in the URL: start fresh and never write the autosave (handy for testing beside a real game).
const NOSAVE = typeof location !== 'undefined' && new URLSearchParams(location.search).has('nosave');

// Game flow: modes, selection/move input, AI turns, undo, status events.
export class GameController extends EventTarget {
  constructor({ board, pieces, camera, settings }) {
    super();
    this.board = board;
    this.pieces = pieces;
    this.camera = camera;
    this.settings = settings;
    this.chess = new Chess();
    this.startFen = START_FEN;
    this.mode = 'ai'; // 'ai' | 'local' | 'aivai'
    this.human = 'w';
    this.levels = { w: 3, b: 3 };
    this.selected = null;
    this.busy = false;
    this.thinking = false;
    this.searchId = 0;
    this.hint = null;
    this.paused = false;
    this.worker = new Worker(new URL('../chess/ai.worker.js', import.meta.url), { type: 'module' });
    this.worker.onmessage = (e) => this._onWorker(e.data);
    this.pending = new Map();
  }

  emit(type, detail = {}) { this.dispatchEvent(new CustomEvent(type, { detail })); }

  // ---------------------------------------------------------------- persistence
  save() {
    if (NOSAVE) return;
    try {
      const moves = this.chess.history().map((m) => m.lan);
      localStorage.setItem('holochess.game.v1', JSON.stringify({ startFen: this.startFen, moves, mode: this.mode, human: this.human, levels: this.levels }));
    } catch { /* storage unavailable */ }
  }

  static loadSaved() {
    if (NOSAVE) return null;
    try {
      const g = JSON.parse(localStorage.getItem('holochess.game.v1') || 'null');
      if (!g || !Array.isArray(g.moves) || !g.moves.length) return null;
      return g;
    } catch { return null; }
  }

  // Resume a saved game: replay moves, then show the position (no move animations).
  async resume(saved) {
    await this.newGame({ mode: saved.mode, human: saved.human, levels: saved.levels, fen: saved.startFen, replay: saved.moves });
    if (this.chess.isGameOver()) await this.newGame({ mode: saved.mode, human: saved.human, levels: saved.levels });
  }

  get levelsList() { return LEVELS; }
  persona(color) {
    const level = this.levels[color];
    const L = LEVELS.find((l) => l.level === level) || LEVELS[2];
    return { ...L, ...(PERSONAS[level] || {}) };
  }
  aiColors() {
    if (this.mode === 'ai') return [this.human === 'w' ? 'b' : 'w'];
    if (this.mode === 'aivai') return ['w', 'b'];
    return [];
  }
  isAiTurn() { return this.aiColors().includes(this.chess.turn()); }
  isHumanTurn() { return !this.isAiTurn() && !this.chess.isGameOver(); }

  async newGame({ mode = this.mode, human = this.human, levels = this.levels, fen = START_FEN, replay = null } = {}) {
    this.searchId++;
    this.thinking = false;
    this.emit('thinking', { on: false });
    tweens.finishAll();
    this.mode = mode;
    this.human = human === 'random' ? (Math.random() < 0.5 ? 'w' : 'b') : human;
    this.levels = { ...levels };
    this.startFen = fen;
    if (!replay) audio.newGame();   // blast doors part for a fresh game (not when resuming a saved one)
    this.chess = new Chess(fen);
    if (replay) for (const lan of replay) { if (!this.chess.move(lan)) break; }
    this.worker.postMessage({ id: 0, type: 'clear' });
    this.selected = null;
    this.hint = null;
    this.busy = true;
    this.pieces.clear();
    await this.pieces.sync(this.chess.pieces(), { animate: false });
    this._refreshBoard();
    // dramatic materialise, rank by rank from the centre outward
    const views = this.pieces.allViews();
    for (const v of views) v.setDissolve(1);
    await this.beforeMaterialize?.();   // e.g. compile shaders while every piece is still invisible
    await Promise.all(views.map((v) => {
      const p = squareToWorld(v.square);
      const delay = 0.25 + Math.abs(p.z) * 0.12 + Math.random() * 0.15;
      return tweens.add({ delay, duration: 0.7, update: (k) => v.setDissolve(1 - k) });
    }));
    this.busy = false;
    const viewSide = this.mode === 'ai' ? this.human : this.mode === 'local' ? this.chess.turn() : 'w';
    this.camera.setView(viewSide === 'w' ? 'light' : 'dark');
    this.emit('update');
    if (!replay) for (const c of this.aiColors()) this.say(c, 'start');
    this.save();
    this._maybeAi();
  }

  say(color, event) {
    if (!this.aiColors().includes(color)) return;
    const level = this.levels[color];
    const line = quip(level, event);
    if (!line) return;
    this.emit('quip', { color, text: line });
    const snd = PERSONAS[level]?.sound;
    if (snd === 'beep') audio.beep(3 + Math.floor(Math.random() * 3));
    else if (snd === 'growl' && level === 4) audio.growl();
  }

  // ---------------------------------------------------------------- input
  async clickSquare(sq) {
    if (this.busy || this.paused) return;
    if (!this.isHumanTurn()) { if (sq) audio.illegal(); return; }
    const piece = sq ? this.chess.get(sq) : null;
    const turn = this.chess.turn();
    if (this.selected) {
      if (sq === this.selected) { this._select(null); audio.deselect(); return; }
      const candidates = this.chess.moves({ square: this.selected }).filter((m) => m.to === sq);
      if (candidates.length) {
        let promotion;
        if (candidates.some((m) => m.promotion)) {
          promotion = await this._askPromotion(turn);
          if (!promotion) return;
        }
        this._select(null);
        await this.playMove({ from: candidates[0].from, to: sq, promotion });
        return;
      }
      if (piece && piece.color === turn) { this._select(sq); audio.select(this.pieces.at(sq)?.modelId); return; }
      this._select(null);
      audio.illegal();
      return;
    }
    if (piece && piece.color === turn) { this._select(sq); audio.select(this.pieces.at(sq)?.modelId); }
    else if (sq) audio.illegal();
  }

  isLegalTarget(sq) {
    if (!this.selected) return false;
    return this.chess.moves({ square: this.selected }).some((m) => m.to === sq);
  }

  _askPromotion(color) {
    return new Promise((resolve) => this.emit('promotion', { color, resolve }));
  }

  _select(sq) {
    this.selected = sq;
    if (sq) this.pieces.selectFx(sq);
    const v = sq ? this.pieces.at(sq) : null;
    this.emit('selected', v ? { square: sq, type: v.type, color: v.color, modelId: v.modelId } : null);
    this.pieces.setSelected(sq);
    this._refreshBoard();
  }

  _refreshBoard() {
    const legal = [], captures = [];
    if (this.selected) {
      for (const m of this.chess.moves({ square: this.selected })) {
        if (m.captured) captures.push(m.to); else legal.push(m.to);
      }
    }
    const hist = this.chess.history();
    const last = hist.length ? [hist[hist.length - 1].from, hist[hist.length - 1].to] : [];
    const check = this.chess.inCheck() ? this.chess.kingSquare(this.chess.turn()) : null;
    if (this.hint && !this.selected) { legal.push(this.hint.to); }
    this.board.setStates({ selected: this.selected || this.hint?.from || null, legal, captures, last, check });
    this.pieces.setCheck(check);
  }

  // ---------------------------------------------------------------- moves
  async playMove(spec) {
    const move = this.chess.move(spec);
    if (!move) { audio.illegal(); return null; }
    this.hint = null;
    this.busy = true;
    this.board.setStates({ last: [move.from, move.to] });
    if (move.flags?.castle) audio.castle(); else audio.move(this.pieces.at(move.from)?.modelId);
    const actionCam = this.settings.get('actionCam') && move.captured && !this.camera.userActive;
    const battle = this.pieces.battles;
    await this.pieces.animateMove(move, {
      onBattleStart: (_m, shot) => { if (actionCam) this.camera.duelShot(shot); },
      onImpact: (_m, pos) => {
        audio.capture(move.color === 'w' ? 'b' : 'w');
        if (actionCam && !battle) this.camera.actionShot(pos, move.color);
      },
    });
    if (move.promotion) audio.promote(); else if (!move.captured) audio.land();
    // keep visuals honest (cheap no-op when animation already matches)
    await this.pieces.sync(this.chess.pieces(), { animate: true });
    this.busy = false;
    this._refreshBoard();
    const status = this.chess.status();
    if (move.captured) {
      this.say(move.color, 'capture');
      this.say(move.color === 'w' ? 'b' : 'w', 'lost');
    }
    if (status.check && !status.over) {
      audio.check(this.chess.turn());
      this.emit('toast', { text: 'CHECK', danger: true });
      this.say(move.color, 'check');
    }
    this.emit('update', { move });
    this.save();
    if (status.over) { this._gameOver(status); return move; }
    if (this.mode === 'local' && this.settings.get('autoFlip')) {
      this.camera.setView(this.chess.turn() === 'w' ? 'light' : 'dark');
    }
    this._maybeAi();
    return move;
  }

  _gameOver(status) {
    let winner = null;
    if (status.result === '1-0') winner = 'w';
    else if (status.result === '0-1') winner = 'b';
    const humanWon = this.mode === 'ai' ? winner === this.human : null;
    for (const c of this.aiColors()) this.say(c, winner === c ? 'win' : winner ? 'lose' : 'lose');
    audio.gameOver(humanWon !== false, winner);
    if (winner) {
      // the losing king derezzes in defeat
      const k = this.pieces.at(this.chess.kingSquare(winner === 'w' ? 'b' : 'w'));
      if (k) { k.danger = 1; k.applyUniforms(); }
    }
    this.emit('gameover', { ...status, winner, humanWon });
  }

  async undo() {
    if (this.busy) return;
    this.searchId++;
    if (this.thinking) { this.thinking = false; this.emit('thinking', { on: false }); }
    const hist = this.chess.history();
    if (!hist.length) return;
    let n = 1;
    if (this.mode === 'ai') {
      // step back to the human's previous turn
      n = this.chess.turn() === this.human ? 2 : 1;
      if (hist.length < n) n = hist.length;
    }
    for (let i = 0; i < n; i++) this.chess.undo();
    this.hint = null;
    this._select(null);
    this.busy = true;
    await this.pieces.sync(this.chess.pieces(), { animate: true });
    this.busy = false;
    this._refreshBoard();
    this.emit('update');
    this.save();
    this._maybeAi();
  }

  // ---------------------------------------------------------------- AI
  _maybeAi() {
    if (this.paused || this.chess.isGameOver() || !this.isAiTurn()) return;
    const color = this.chess.turn();
    const id = ++this.searchId;
    this.thinking = true;
    this.emit('thinking', { on: true, color });
    const started = performance.now();
    const moves = this.chess.history().map((m) => ({ from: m.from, to: m.to, promotion: m.promotion }));
    this._search(id, { startFen: this.startFen, moves, level: this.levels[color] }).then(async (res) => {
      if (id !== this.searchId || !res) return;
      const minThink = this.mode === 'aivai' ? 900 : 650;
      const wait = minThink - (performance.now() - started);
      if (wait > 0) await new Promise((r) => setTimeout(r, wait));
      if (id !== this.searchId) return;
      this.thinking = false;
      this.emit('thinking', { on: false });
      await this.playMove(res.move);
    });
  }

  _search(id, payload) {
    return new Promise((resolve) => {
      this.pending.set(id, resolve);
      this.worker.postMessage({ id, type: 'search', ...payload });
    });
  }

  _onWorker(msg) {
    if (msg.type === 'info') { this.emit('ai-info', msg); return; }
    if (msg.type === 'cleared') return;
    if (msg.type === 'eval') { this.pending.get(msg.id)?.(msg); this.pending.delete(msg.id); return; }
    const resolve = this.pending.get(msg.id);
    this.pending.delete(msg.id);
    if (msg.type === 'error') { console.error('AI error', msg.message); resolve?.(null); return; }
    if (msg.type === 'result') {
      if (msg.score !== undefined) this.emit('eval', { score: this.chess.turn() === 'w' ? msg.score : -msg.score });
      resolve?.(msg);
    }
  }

  async requestHint() {
    if (!this.isHumanTurn() || this.busy || this.thinking) return;
    const id = ++this.searchId;
    this.thinking = true;
    this.emit('thinking', { on: true, color: this.chess.turn(), hint: true });
    const moves = this.chess.history().map((m) => ({ from: m.from, to: m.to, promotion: m.promotion }));
    const res = await this._search(id, { startFen: this.startFen, moves, level: 4 });
    this.thinking = false;
    this.emit('thinking', { on: false });
    if (id !== this.searchId || !res) return;
    this.hint = res.move;
    this._select(null);
    this.emit('toast', { text: `HINT · ${res.san}` });
  }

  setPaused(p) { this.paused = p; if (!p) this._maybeAi(); }
}
