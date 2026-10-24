import { VIEWS } from '../scene/camera.js';
import { ENVIRONMENTS } from '../scene/environments.js';
import { BOARD_THEMES } from '../scene/board.js';
import { PRESETS, PIECE_NAMES, PIECE_ORDER, GLYPHS } from '../game/roster.js';
import { audio, MUSIC_TRACKS } from '../audio.js';
import { Gallery } from './gallery.js';
import { portrait } from './portrait.js';

const ICON = {
  plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>',
  undo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 14L4 9l5-5"/><path d="M4 9h11a5 5 0 010 10h-3"/></svg>',
  bulb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18h6M10 22h4M12 2a7 7 0 00-4 12.7V17h8v-2.3A7 7 0 0012 2z"/></svg>',
  gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z"/></svg>',
  sound: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M15.5 8.5a5 5 0 010 7M19 5a10 10 0 010 14"/></svg>',
  mute: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M23 9l-6 6M17 9l6 6"/></svg>',
  panel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/></svg>',
  archive: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2l3 6 6 .9-4.5 4.3 1 6.3L12 16.6 6.5 19.5l1-6.3L3 8.9 9 8z"/></svg>',
  full: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3H5a2 2 0 00-2 2v3M21 8V5a2 2 0 00-2-2h-3M3 16v3a2 2 0 002 2h3M16 21h3a2 2 0 002-2v-3"/></svg>',
  close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg>',
  chevron: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 15l6-6 6 6"/></svg>',
};

const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export class Hud {
  constructor(root, { game, settings, library, camera }) {
    this.root = root;
    this.game = game;
    this.settings = settings;
    this.library = library;
    this.camera = camera;
    this.newGameOpts = { mode: 'ai', human: 'w', levels: { w: 3, b: 3 } };
    this._build();
    this._wire();
  }

  _build() {
    const r = this.root;
    r.innerHTML = '';
    this.top = h(`
      <div class="topbar">
        <div class="panel brand">
          <h1>HOLOCHESS</h1>
          <div class="status" id="status"><span class="pip"></span><span class="txt">Light side to move</span></div>
        </div>
        <div class="panel actions" role="toolbar" aria-label="Game actions">
          <button class="btn" data-act="new" title="New game (N)">${ICON.plus}<span>New</span></button>
          <button class="btn icon" data-act="undo" title="Undo (U / Ctrl+Z)" aria-label="Undo">${ICON.undo}</button>
          <button class="btn icon" data-act="hint" title="Hint (H)" aria-label="Hint">${ICON.bulb}</button>
          <button class="btn icon" data-act="archive" title="Holo-Archive: inspect figures (A)" aria-label="Holo-Archive">${ICON.archive}</button>
          <button class="btn icon" data-act="sound" title="Sound (M)" aria-label="Toggle sound">${ICON.sound}</button>
          <button class="btn icon" data-act="panel" title="Side panel (P)" aria-label="Toggle side panel">${ICON.panel}</button>
          <button class="btn icon" data-act="full" title="Fullscreen (F)" aria-label="Fullscreen">${ICON.full}</button>
          <button class="btn icon" data-act="settings" title="Settings (S)" aria-label="Settings">${ICON.gear}</button>
        </div>
      </div>`);
    r.appendChild(this.top);

    this.side = h(`
      <div class="side">
        <div class="panel card commander" id="opp-card">
          <div class="cmd">
            <div class="cmd-portrait" id="opp-portrait"><div class="avatar" id="opp-av">R2</div></div>
            <div class="cmd-body">
              <h3 id="opp-title">Dark commander</h3>
              <div class="opp-name" id="opp-name"></div>
              <div class="opp-blurb" id="opp-blurb"></div>
              <div class="thinking" id="thinking"><i></i><i></i><i></i><span>Standing by</span></div>
            </div>
          </div>
          <div class="quip" id="quip"></div>
          <div class="evalbar" id="evalbar"><div></div></div>
        </div>
        <div class="panel card">
          <h3>Captured</h3>
          <div class="cap-row"><span class="lbl">Light</span><div class="captured" id="cap-w"></div><span class="adv" id="adv-w"></span></div>
          <div class="cap-row"><span class="lbl">Dark</span><div class="captured" id="cap-b"></div><span class="adv" id="adv-b"></span></div>
        </div>
        <div class="panel card moves-card">
          <h3>Battle log</h3>
          <div class="moves" id="moves"></div>
        </div>
      </div>`);
    r.appendChild(this.side);

    this.cambar = h(`
      <div class="panel cambar">
        <button class="btn view-toggle" aria-haspopup="menu" aria-expanded="false" aria-label="Camera view" title="Camera view (1–6)">
          <span class="label">VIEW</span><span class="cur"></span>${ICON.chevron}
        </button>
        <div class="view-menu panel" role="menu" aria-label="Camera views" hidden></div>
      </div>`);
    this.viewToggle = this.cambar.querySelector('.view-toggle');
    this.viewMenu = this.cambar.querySelector('.view-menu');
    for (const [k, v] of Object.entries(VIEWS)) {
      this.viewMenu.appendChild(h(`<button class="view-opt" role="menuitemradio" aria-checked="false" data-view="${k}"><span>${esc(v.name)}</span><kbd>${v.key}</kbd></button>`));
    }
    r.appendChild(this.cambar);

    this.toastEl = h(`<div class="panel toast" role="status" aria-live="polite"></div>`);
    r.appendChild(this.toastEl);
    this.pieceCard = h(`<div class="panel piece-card" aria-live="polite"><i></i><div><b></b><span></span></div></div>`);
    r.appendChild(this.pieceCard);

    this.modalWrap = h(`<div class="modal-wrap" role="dialog" aria-modal="true"><div class="panel modal"></div></div>`);
    r.appendChild(this.modalWrap);
    this.modalWrap.addEventListener('pointerdown', (e) => { if (e.target === this.modalWrap && this.modalDismissable) this.closeModal(); });
  }

  _wire() {
    this.top.addEventListener('click', (e) => {
      const b = e.target.closest('[data-act]');
      if (!b) return;
      audio.ui();
      this.action(b.dataset.act);
    });
    this.viewToggle.addEventListener('click', () => { audio.ui(); this.toggleViewMenu(); });
    this.viewMenu.addEventListener('click', (e) => {
      const b = e.target.closest('[data-view]');
      if (!b) return;
      audio.ui();
      this.camera.setView(b.dataset.view);
      this.markView(b.dataset.view);
      this.toggleViewMenu(false);
    });
    this.cambar.addEventListener('keydown', (e) => {
      if (this.viewMenu.hidden) {
        if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); this.toggleViewMenu(true); }
        return;
      }
      const opts = [...this.viewMenu.querySelectorAll('[data-view]')];
      const i = opts.indexOf(document.activeElement);
      if (e.key === 'Escape') { e.stopPropagation(); this.toggleViewMenu(false); this.viewToggle.focus(); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); opts[(i + 1) % opts.length].focus(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); opts[(i - 1 + opts.length) % opts.length].focus(); }
      else if (e.key === 'Tab') this.toggleViewMenu(false);
    });
    document.addEventListener('pointerdown', (e) => { if (!this.cambar.contains(e.target)) this.toggleViewMenu(false); });
    const g = this.game;
    g.addEventListener('update', () => this.refresh());
    g.addEventListener('thinking', (e) => {
      document.getElementById('thinking').classList.toggle('on', e.detail.on);
      document.querySelector('#thinking span').textContent = e.detail.on ? (e.detail.hint ? 'Consulting the Force' : 'Calculating') : 'Standing by';
    });
    g.addEventListener('quip', (e) => this.showQuip(e.detail));
    g.addEventListener('selected', (e) => this.showPieceCard(e.detail));
    g.addEventListener('toast', (e) => this.toast(e.detail.text, e.detail.danger));
    g.addEventListener('promotion', (e) => this.promotionDialog(e.detail));
    g.addEventListener('gameover', (e) => setTimeout(() => this.gameOverDialog(e.detail), 900));
    g.addEventListener('eval', (e) => {
      const s = Math.max(-1000, Math.min(1000, e.detail.score));
      const pct = 50 + 50 * Math.tanh(s / 600);
      document.querySelector('#evalbar > div').style.width = pct + '%';
    });
    this.settings.on('sound', () => this._soundIcon());
    this.settings.on('showEval', (v) => document.getElementById('evalbar').classList.toggle('on', v));
    document.getElementById('evalbar').classList.toggle('on', this.settings.get('showEval'));
    this._soundIcon();
    this.markView('light');
  }

  markView(name) {
    for (const b of this.viewMenu.querySelectorAll('[data-view]')) b.setAttribute('aria-checked', b.dataset.view === name);
    this.viewToggle.querySelector('.cur').textContent = VIEWS[name]?.name ?? '';
  }

  toggleViewMenu(open = this.viewMenu.hidden) {
    if (open === !this.viewMenu.hidden) return;
    this.viewMenu.hidden = !open;
    this.viewToggle.setAttribute('aria-expanded', open);
    this.cambar.classList.toggle('open', open);
    if (open) (this.viewMenu.querySelector('[aria-checked="true"]') || this.viewMenu.firstElementChild).focus();
  }

  _soundIcon() {
    const b = this.top.querySelector('[data-act="sound"]');
    b.innerHTML = this.settings.get('sound') ? ICON.sound : ICON.mute;
  }

  action(act) {
    switch (act) {
      case 'new': this.newGameDialog(); break;
      case 'undo': this.game.undo(); break;
      case 'hint': this.game.requestHint(); break;
      case 'sound': this.settings.set('sound', !this.settings.get('sound')); break;
      case 'panel': this.side.classList.toggle('hidden'); this.onPanelToggle?.(); break;
      case 'full':
        if (document.fullscreenElement) document.exitFullscreen?.();
        else document.documentElement.requestFullscreen?.().catch(() => {});
        break;
      case 'settings': this.settingsDialog(); break;
      case 'archive': this.archiveDialog(); break;
    }
  }

  toast(text, danger = false) {
    const t = this.toastEl;
    t.textContent = text;
    t.classList.toggle('danger', !!danger);
    t.classList.add('on');
    clearTimeout(this._toastT);
    this._toastT = setTimeout(() => t.classList.remove('on'), 1600);
  }

  showPieceCard(d) {
    const c = this.pieceCard;
    if (!d) { c.classList.remove('on'); return; }
    const meta = this.library.meta(d.modelId);
    c.querySelector('i').textContent = GLYPHS[d.color][d.type];
    c.querySelector('i').style.color = d.color === 'w' ? 'var(--light-team)' : 'var(--dark-team)';
    c.querySelector('b').textContent = meta?.name || 'Holo piece';
    c.querySelector('span').textContent = `${d.color === 'w' ? 'Light' : 'Dark'} ${PIECE_NAMES[d.type]} · ${d.square}`;
    c.classList.add('on');
  }

  // the commander's portrait (rendered from its figure); the initials avatar stands in until it's ready or if it fails
  async _showPortrait(figure) {
    const box = document.getElementById('opp-portrait');
    if (box.dataset.figure === figure) return;
    box.dataset.figure = figure || '';
    box.querySelector('img')?.remove();
    box.classList.remove('ready');
    const url = figure ? await portrait(this.library, figure) : null;
    if (!url || box.dataset.figure !== figure) return;
    const img = document.createElement('img');
    img.src = url;
    img.alt = '';
    box.appendChild(img);
    box.classList.add('ready');
  }

  showQuip({ color, text }) {
    const q = document.getElementById('quip');
    q.textContent = `“${text}”`;
    q.style.borderLeftColor = color === 'w' ? 'var(--light-team)' : 'var(--dark-team)';
    clearTimeout(this._quipT);
    this._quipT = setTimeout(() => { q.textContent = ''; }, 7000);
  }

  // ------------------------------------------------------------------ live state
  refresh() {
    const g = this.game;
    const c = g.chess;
    const st = c.status();
    const turn = c.turn();
    const status = document.getElementById('status');
    const side = turn === 'w' ? 'Light side' : 'Dark side';
    let txt = `${side} to move`;
    if (g.mode === 'ai') txt = turn === g.human ? `Your move · ${side}` : `${g.persona(turn).name} is thinking…`;
    if (st.over) {
      txt = st.reason === 'checkmate' ? `Checkmate · ${turn === 'w' ? 'Dark' : 'Light'} side wins` : `Draw · ${st.reason.replace('-', ' ')}`;
    }
    status.innerHTML = `<span class="pip ${turn === 'b' ? 'dark' : ''}"></span><span class="txt">${esc(txt)}</span>${st.check && !st.over ? '<span class="check">CHECK</span>' : ''}`;

    // opponent card
    const card = document.getElementById('opp-card');
    const aiCols = g.aiColors();
    card.style.display = aiCols.length ? '' : 'none';
    if (aiCols.length) {
      const col = aiCols.length === 2 ? turn : aiCols[0];
      const p = g.persona(col);
      document.getElementById('opp-title').textContent = `${col === 'w' ? 'Light' : 'Dark'} commander`;
      const av = document.getElementById('opp-av');
      av.textContent = p.avatar || 'AI';
      av.classList.toggle('dark', col === 'b');
      document.getElementById('opp-name').textContent = p.name;
      document.getElementById('opp-blurb').textContent = p.blurb;
      this._showPortrait(p.figure);
    }

    // move list
    const hist = c.history();
    const rows = [];
    for (let i = 0; i < hist.length; i += 2) {
      rows.push(`<tr><td class="n">${i / 2 + 1}.</td><td class="m">${esc(hist[i].san)}</td><td class="m">${hist[i + 1] ? esc(hist[i + 1].san) : ''}</td></tr>`);
    }
    const mv = document.getElementById('moves');
    mv.innerHTML = rows.length ? `<table>${rows.join('')}</table>` : '<div class="empty">The holograms await your first move.</div>';
    mv.scrollTop = mv.scrollHeight;

    // captured + material
    const val = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
    const caps = { w: [], b: [] };
    for (const m of hist) if (m.captured) caps[m.color].push(m.captured);
    let mat = 0;
    for (const m of hist) if (m.captured) mat += (m.color === 'w' ? 1 : -1) * val[m.captured];
    for (const m of hist) if (m.promotion) mat += (m.color === 'w' ? 1 : -1) * (val[m.promotion] - 1);
    const order = 'qrbnp';
    for (const col of ['w', 'b']) {
      const opp = col === 'w' ? 'b' : 'w';
      const list = caps[col].sort((a, b) => order.indexOf(a) - order.indexOf(b));
      document.getElementById('cap-' + col).innerHTML = list.map((t) => `<span class="cap ${opp === 'w' ? 'light' : 'dark'}" title="${PIECE_NAMES[t]}">${GLYPHS[opp][t]}</span>`).join('');
      const adv = col === 'w' ? mat : -mat;
      document.getElementById('adv-' + col).textContent = adv > 0 ? `+${adv}` : '';
    }
  }

  // ------------------------------------------------------------------ modals
  openModal(node, { dismissable = true, wide = false, onClose = null } = {}) {
    this._onClose?.();
    this._onClose = onClose;
    const m = this.modalWrap.firstElementChild;
    m.classList.toggle('wide', wide);
    m.innerHTML = '';
    m.appendChild(node);
    this.modalDismissable = dismissable;
    this.modalWrap.classList.add('on');
    this.game.setPaused(true);
    setTimeout(() => m.querySelector('button, select, input')?.focus(), 30);
  }
  closeModal() {
    this._onClose?.();
    this._onClose = null;
    this.modalWrap.classList.remove('on');
    this.game.setPaused(false);
  }
  get modalOpen() { return this.modalWrap.classList.contains('on'); }

  newGameDialog() {
    const o = this.newGameOpts;
    const levels = this.game.levelsList;
    const node = h(`<div style="display:contents">
      <header><h2>NEW GAME</h2><button class="btn icon" data-close aria-label="Close">${ICON.close}</button></header>
      <div class="body">
        <div class="section-title">Mode</div>
        <div class="choice-grid" id="ng-mode">
          <button class="choice" data-v="ai"><b>Versus AI</b><span>Challenge a droid, smuggler, Wookiee, Jedi or Sith.</span></button>
          <button class="choice" data-v="local"><b>Two players</b><span>Hot-seat on one screen; the camera can flip each turn.</span></button>
          <button class="choice" data-v="aivai"><b>Spectate</b><span>Watch two AI commanders battle it out.</span></button>
        </div>
        <div id="ng-ai">
          <div class="section-title">Your side</div>
          <div class="choice-grid" id="ng-side">
            <button class="choice" data-v="w"><b style="color:var(--light-team)">Light side</b><span>Moves first.</span></button>
            <button class="choice" data-v="b"><b style="color:var(--dark-team)">Dark side</b><span>Embrace the power.</span></button>
            <button class="choice" data-v="random"><b>Random</b><span>Let the Force decide.</span></button>
          </div>
          <div class="section-title">Opponent</div>
          <div class="choice-grid" id="ng-level"></div>
        </div>
        <div id="ng-spec">
          <div class="field"><label>Light commander</label><select id="ng-lw"></select></div>
          <div class="field"><label>Dark commander</label><select id="ng-lb"></select></div>
        </div>
        <div class="section-title">Pieces</div>
        <div class="field"><label>Roster<small>Who plays which piece — customise in Settings › Roster.</small></label><select id="ng-roster"></select></div>
      </div>
      <footer><button class="btn" data-close>Cancel</button><button class="btn primary" id="ng-go">Engage</button></footer>
    </div>`);
    const lvl = node.querySelector('#ng-level');
    for (const L of levels) lvl.appendChild(h(`<button class="choice" data-v="${L.level}"><b>${esc(L.name)}</b><span>${esc(L.blurb)}</span></button>`));
    for (const id of ['#ng-lw', '#ng-lb']) {
      const s = node.querySelector(id);
      for (const L of levels) s.appendChild(h(`<option value="${L.level}">${esc(L.name)}</option>`));
    }
    node.querySelector('#ng-lw').value = o.levels.w;
    node.querySelector('#ng-lb').value = o.levels.b;
    const rs = node.querySelector('#ng-roster');
    for (const [k, p] of Object.entries(PRESETS)) rs.appendChild(h(`<option value="${k}">${esc(p.name)}</option>`));
    rs.appendChild(h(`<option value="custom">Custom</option>`));
    rs.value = this.settings.get('rosterPreset');

    const sync = () => {
      for (const b of node.querySelectorAll('#ng-mode .choice')) b.classList.toggle('on', b.dataset.v === o.mode);
      for (const b of node.querySelectorAll('#ng-side .choice')) b.classList.toggle('on', b.dataset.v === o.human);
      const aiLevel = o.human === 'b' ? o.levels.w : o.levels.b;
      for (const b of node.querySelectorAll('#ng-level .choice')) b.classList.toggle('on', Number(b.dataset.v) === aiLevel);
      node.querySelector('#ng-ai').style.display = o.mode === 'ai' ? '' : 'none';
      node.querySelector('#ng-spec').style.display = o.mode === 'aivai' ? '' : 'none';
    };
    node.querySelector('#ng-mode').addEventListener('click', (e) => { const b = e.target.closest('.choice'); if (b) { o.mode = b.dataset.v; audio.ui(); sync(); } });
    node.querySelector('#ng-side').addEventListener('click', (e) => { const b = e.target.closest('.choice'); if (b) { o.human = b.dataset.v; audio.ui(); sync(); } });
    node.querySelector('#ng-level').addEventListener('click', (e) => {
      const b = e.target.closest('.choice'); if (!b) return;
      const v = Number(b.dataset.v);
      o.levels.w = o.levels.b = v;
      audio.ui(); sync();
    });
    node.querySelector('#ng-lw').addEventListener('change', (e) => { o.levels.w = Number(e.target.value); });
    node.querySelector('#ng-lb').addEventListener('change', (e) => { o.levels.b = Number(e.target.value); });
    node.querySelector('#ng-go').addEventListener('click', () => {
      this.settings.set('rosterPreset', rs.value);
      this.closeModal();
      this.game.newGame({ mode: o.mode, human: o.human, levels: { ...o.levels } });
    });
    node.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => this.closeModal()));
    sync();
    this.openModal(node);
  }

  archiveDialog() {
    if (!this.gallery) this.gallery = new Gallery(this.library);
    const node = this.gallery.build();
    node.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => this.closeModal()));
    this.paused3d = true;
    this.openModal(node, { wide: true, onClose: () => { this.gallery.stop(); this.paused3d = false; } });
    this.gallery.start();
  }

  promotionDialog({ color, resolve }) {
    const node = h(`<div style="display:contents">
      <header><h2>PROMOTION</h2></header>
      <div class="body"><p class="result-sub" style="margin-top:0">Your pawn reached the far rank. Choose its new form.</p><div class="promo"></div></div>
      <footer><button class="btn" data-cancel>Cancel move</button></footer></div>`);
    const box = node.querySelector('.promo');
    for (const t of ['q', 'r', 'b', 'n']) {
      const b = h(`<button class="choice" data-v="${t}"><i>${GLYPHS[color][t]}</i><b>${PIECE_NAMES[t]}</b></button>`);
      b.addEventListener('click', () => { this.closeModal(); resolve(t); });
      box.appendChild(b);
    }
    node.querySelector('[data-cancel]').addEventListener('click', () => { this.closeModal(); resolve(null); });
    this.openModal(node, { dismissable: false });
  }

  gameOverDialog({ reason, winner, humanWon }) {
    let title = 'DRAW';
    if (winner) title = this.game.mode === 'ai' ? (humanWon ? 'VICTORY' : 'DEFEAT') : `${winner === 'w' ? 'LIGHT' : 'DARK'} SIDE WINS`;
    const sub = {
      checkmate: 'By checkmate.', stalemate: 'Stalemate — no legal moves remain.', repetition: 'Threefold repetition.',
      'fifty-move': 'Fifty moves without a capture or pawn move.', 'insufficient-material': 'Not enough force left to win.',
    }[reason] || '';
    const node = h(`<div style="display:contents">
      <header><h2>GAME OVER</h2><button class="btn icon" data-close aria-label="Close">${ICON.close}</button></header>
      <div class="body"><div class="result-title">${title}</div><div class="result-sub">${esc(sub)}</div></div>
      <footer><button class="btn" data-close>Review board</button><button class="btn primary" data-again>Play again</button></footer></div>`);
    node.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => this.closeModal()));
    node.querySelector('[data-again]').addEventListener('click', () => { this.closeModal(); this.newGameDialog(); });
    this.openModal(node);
  }

  settingsDialog(tab = this._lastTab || 'scene') {
    const S = this.settings;
    const node = h(`<div style="display:contents">
      <header><h2>SETTINGS</h2><button class="btn icon" data-close aria-label="Close">${ICON.close}</button></header>
      <nav class="tabs" role="tablist">
        ${[['scene', 'Scene'], ['pieces', 'Pieces'], ['roster', 'Roster'], ['board', 'Board'], ['camera', 'Camera'], ['audio', 'Audio'], ['keys', 'Controls']]
          .map(([k, n]) => `<button class="tab" role="tab" data-tab="${k}">${n}</button>`).join('')}
      </nav>
      <div class="body" id="set-body"></div>
      <footer><button class="btn" id="set-reset">Reset to defaults</button><button class="btn primary" data-close>Done</button></footer></div>`);
    const body = node.querySelector('#set-body');
    const sel = (key, label, opts, help = '') => {
      const f = h(`<div class="field"><label>${label}${help ? `<small>${help}</small>` : ''}</label><select data-key="${key}">${opts.map(([v, n]) => `<option value="${v}">${esc(n)}</option>`).join('')}</select></div>`);
      const s = f.querySelector('select'); s.value = String(S.get(key));
      s.addEventListener('change', () => { audio.ui(); S.set(key, isNaN(Number(s.value)) || s.value === '' ? s.value : Number(s.value)); });
      return f;
    };
    const tog = (key, label, help = '') => {
      const f = h(`<div class="field"><label for="t-${key}">${label}${help ? `<small>${help}</small>` : ''}</label><span class="switch"><input type="checkbox" id="t-${key}"><span></span></span></div>`);
      const i = f.querySelector('input'); i.checked = !!S.get(key);
      i.addEventListener('change', () => { audio.ui(); S.set(key, i.checked); });
      return f;
    };
    const rng = (key, label, min, max, step, help = '') => {
      const f = h(`<div class="field"><label for="r-${key}">${label}${help ? `<small>${help}</small>` : ''}</label><input type="range" id="r-${key}" min="${min}" max="${max}" step="${step}"></div>`);
      const i = f.querySelector('input'); i.value = S.get(key);
      i.addEventListener('input', () => S.set(key, Number(i.value)));
      return f;
    };
    const title = (t) => h(`<div class="section-title">${t}</div>`);
    const tabs = {
      scene: () => {
        const wrap = h('<div></div>');
        wrap.appendChild(title('Background set'));
        const grid = h('<div class="choice-grid"></div>');
        const credit = h('<p class="hint-keys"></p>');
        const showCredit = (k) => { credit.textContent = ENVIRONMENTS[k]?.credit ? `Set: ${ENVIRONMENTS[k].credit}` : ''; };
        for (const [k, e] of Object.entries(ENVIRONMENTS)) {
          const b = h(`<button class="choice ${S.get('environment') === k ? 'on' : ''}" data-v="${k}"><b>${esc(e.name)}</b><span>${esc(e.desc)}</span></button>`);
          b.addEventListener('click', () => {
            audio.ui(); S.set('environment', k); showCredit(k);
            grid.querySelectorAll('.choice').forEach((c) => c.classList.toggle('on', c === b));
          });
          grid.appendChild(b);
        }
        wrap.appendChild(grid);
        showCredit(S.get('environment'));
        wrap.appendChild(credit);
        wrap.appendChild(title('Atmosphere'));
        wrap.appendChild(tog('showTable', 'Hologame table', 'The round dejarik console under the board.'));
        wrap.appendChild(tog('dust', 'Floating particles', 'Dust motes, sand or snow depending on the set.'));
        wrap.appendChild(rng('bloom', 'Glow intensity', 0, 2, 0.05, 'Bloom post-processing strength.'));
        wrap.appendChild(sel('quality', 'Render quality', [['low', 'Low (fast)'], ['medium', 'Medium'], ['high', 'High']], 'Resolution, reflections and shadows.'));
        return wrap;
      },
      pieces: () => {
        const wrap = h('<div></div>');
        wrap.appendChild(sel('pieceStyle', 'Piece style', [['solid', 'Painted miniatures'], ['holo', 'Hologram']], 'Solid painted figures or flickering projections.'));
        wrap.appendChild(rng('teamTint', 'Team tint', 0, 1, 0.05, 'How strongly pieces take on their side’s colour.'));
        wrap.appendChild(rng('flicker', 'Flicker & glitch', 0, 1, 0.05, 'Projector instability. 0 = rock steady.'));
        wrap.appendChild(rng('opacity', 'Hologram opacity', 0.4, 1, 0.02));
        wrap.appendChild(tog('showSymbols', 'Chess symbols above pieces', 'Shows ♔♕♖♗♘♙ so roles are unmistakable.'));
        wrap.appendChild(tog('showBases', 'Projector bases', 'Glowing team discs under each piece.'));
        wrap.appendChild(tog('battles', 'Battle animations', 'Captures play out as saber duels, blaster fire and Force attacks.'));
        wrap.appendChild(tog('idleAnim', 'Idle animation', 'Breathing, hovering and fidgeting.'));
        wrap.appendChild(rng('animSpeed', 'Animation speed', 0.5, 2.5, 0.1));
        return wrap;
      },
      roster: () => this._rosterTab(),
      board: () => {
        const wrap = h('<div></div>');
        wrap.appendChild(sel('boardTheme', 'Board theme', Object.entries(BOARD_THEMES).map(([k, t]) => [k, t.name])));
        wrap.appendChild(tog('reflections', 'Reflections', 'Glossy board mirrors the holograms (costs performance).'));
        wrap.appendChild(tog('showLegal', 'Show legal moves'));
        wrap.appendChild(tog('showLastMove', 'Highlight last move'));
        wrap.appendChild(tog('showCoords', 'Coordinates', 'Files a–h and ranks 1–8 around the board.'));
        wrap.appendChild(tog('showEval', 'Evaluation bar', 'Shows who the AI thinks is winning.'));
        return wrap;
      },
      camera: () => {
        const wrap = h('<div></div>');
        wrap.appendChild(rng('fov', 'Field of view', 25, 75, 1));
        wrap.appendChild(tog('autoFlip', 'Auto-flip in two-player games', 'Swing the camera to whoever’s turn it is.'));
        wrap.appendChild(tog('actionCam', 'Action camera on captures', 'Brief dramatic close-up of each capture.'));
        wrap.appendChild(h(`<p class="hint-keys">Drag to orbit · right-drag or two-finger drag to pan · scroll / pinch to zoom. Views: ${Object.values(VIEWS).map((v) => `<kbd>${v.key}</kbd> ${esc(v.name)}`).join(' · ')}</p>`));
        return wrap;
      },
      audio: () => {
        const wrap = h('<div></div>');
        wrap.appendChild(tog('sound', 'Sound', 'Everything below (M mutes it all).'));
        wrap.appendChild(rng('volume', 'Volume', 0, 1, 0.05));
        wrap.appendChild(sel('musicTrack', 'Background music', [['off', 'Off'], ['shuffle', 'Shuffle all'], ...MUSIC_TRACKS.map((t) => [t.id, t.name])],
          'One theme on repeat, or the whole score shuffled.'));
        wrap.appendChild(rng('musicVolume', 'Music volume', 0, 1, 0.05));
        wrap.appendChild(tog('voices', 'Character voices', 'Winners of a fight sometimes speak — “All too easy”, “Hello there”…'));
        wrap.appendChild(tog('ambient', 'Ambience', 'The holo hum, plus sounds of the scene — speeders on the dunes, flybys in space.'));
        return wrap;
      },
      keys: () => h(`<div class="hint-keys">
          <p><b>Play:</b> click a piece, then a highlighted square. Click the piece again to deselect.</p>
          <p><kbd>N</kbd> new game · <kbd>U</kbd> / <kbd>Ctrl</kbd>+<kbd>Z</kbd> undo · <kbd>H</kbd> hint · <kbd>S</kbd> settings · <kbd>P</kbd> side panel · <kbd>M</kbd> mute · <kbd>F</kbd> fullscreen · <kbd>G</kbd> chess symbols · <kbd>Esc</kbd> close / deselect</p>
          <p>Camera: ${Object.values(VIEWS).map((v) => `<kbd>${v.key}</kbd> ${esc(v.name)}`).join(' · ')}</p>
        </div>`),
    };
    const show = (k) => {
      this._lastTab = k;
      node.querySelectorAll('.tab').forEach((t) => t.classList.toggle('on', t.dataset.tab === k));
      body.innerHTML = '';
      body.appendChild(tabs[k]());
    };
    node.querySelector('.tabs').addEventListener('click', (e) => { const t = e.target.closest('.tab'); if (t) { audio.ui(); show(t.dataset.tab); } });
    node.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => this.closeModal()));
    node.querySelector('#set-reset').addEventListener('click', () => { S.reset(); show(this._lastTab); });
    show(tab);
    this.openModal(node);
  }

  _rosterTab() {
    const S = this.settings;
    const wrap = h('<div></div>');
    wrap.appendChild(title('Preset'));
    const grid = h('<div class="choice-grid"></div>');
    const all = [...Object.entries(PRESETS), ['custom', { name: 'Custom', desc: 'Pick every figure yourself below.' }]];
    for (const [k, p] of all) {
      const b = h(`<button class="choice ${S.get('rosterPreset') === k ? 'on' : ''}" data-v="${k}"><b>${esc(p.name)}</b><span>${esc(p.desc)}</span></button>`);
      b.addEventListener('click', () => {
        audio.ui();
        if (k === 'custom' && !S.get('roster')) S.set('roster', JSON.parse(JSON.stringify({ light: PRESETS.classic.light, dark: PRESETS.classic.dark })));
        S.set('rosterPreset', k);
        rebuild();
      });
      grid.appendChild(b);
    }
    wrap.appendChild(grid);
    wrap.appendChild(title('Figures'));
    const table = h('<div class="roster-grid"></div>');
    wrap.appendChild(table);
    const models = this.library.list();
    const groups = { character: 'Characters', monster: 'Creatures', prop: 'Props' };
    const options = (cur) => {
      let html = '';
      for (const [kind, label] of Object.entries(groups)) {
        const ms = models.filter((m) => m.kind === kind);
        if (!ms.length) continue;
        html += `<optgroup label="${label}">${ms.map((m) => `<option value="${m.id}" ${m.id === cur ? 'selected' : ''}>${esc(m.name)}</option>`).join('')}</optgroup>`;
      }
      if (cur && !models.find((m) => m.id === cur)) html = `<option value="${cur}" selected>${esc(cur)} (not built yet)</option>` + html;
      return html;
    };
    const rebuild = () => {
      grid.querySelectorAll('.choice').forEach((c) => c.classList.toggle('on', c.dataset.v === S.get('rosterPreset')));
      const preset = S.get('rosterPreset');
      const roster = preset === 'custom' ? S.get('roster') : PRESETS[preset] || PRESETS.classic;
      const editable = preset === 'custom';
      table.innerHTML = '<div class="h"></div><div class="h light">LIGHT SIDE</div><div class="h dark">DARK SIDE</div>';
      for (const t of PIECE_ORDER) {
        table.appendChild(h(`<div class="pc"><i>${GLYPHS.w[t]}</i>${PIECE_NAMES[t]}</div>`));
        for (const side of ['light', 'dark']) {
          const slot = roster[side][t];
          const cell = h('<div style="display:grid;gap:4px"></div>');
          const vals = Array.isArray(slot) ? slot : [slot];
          vals.forEach((v, i) => {
            const s = h(`<select ${editable ? '' : 'disabled'} aria-label="${side} ${PIECE_NAMES[t]}${vals.length > 1 ? (i ? ' kingside' : ' queenside') : ''}">${options(v)}</select>`);
            s.addEventListener('change', () => {
              const r = JSON.parse(JSON.stringify(S.get('roster')));
              if (Array.isArray(r[side][t])) r[side][t][i] = s.value; else r[side][t] = s.value;
              S.set('roster', r);
            });
            cell.appendChild(s);
          });
          if (editable) {
            const pair = h(`<button class="btn" style="min-height:26px;font-size:11px">${vals.length > 1 ? 'Use one figure' : 'Split queen/kingside'}</button>`);
            pair.addEventListener('click', () => {
              const r = JSON.parse(JSON.stringify(S.get('roster')));
              const cur = r[side][t];
              r[side][t] = Array.isArray(cur) ? cur[0] : [cur, cur];
              S.set('roster', r);
              rebuild();
            });
            if (t !== 'k' && t !== 'q') cell.appendChild(pair);
          }
          table.appendChild(cell);
        }
      }
      if (!editable) table.appendChild(h('<div style="grid-column:1/-1;color:var(--text-dim);font-size:13px;margin-top:6px">Choose “Custom” to edit individual figures. Paired pieces list the queenside figure first.</div>'));
    };
    rebuild();
    return wrap;
  }
}

function title(t) { return h(`<div class="section-title">${t}</div>`); }
