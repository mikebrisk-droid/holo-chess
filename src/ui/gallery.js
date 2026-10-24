import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createHoloMaterial, createSolidMaterial, holoGlobals } from '../scene/hologram.js';
import { PieceSet, TEAM } from '../scene/pieces.js';
import { Effects, makeRingTexture } from '../scene/effects.js';
import { squareToWorld } from '../scene/board.js';
import { tweens } from '../scene/tween.js';
import { PIECE_NAMES } from '../game/roster.js';
import { audio } from '../audio.js';

// "Holo-Archive": turntable viewer for every figure in the model library. Walk and Fight use the game's own pieces
// code: the figure walks on the spot on the turntable in its gait, or captures a battle droid on a stretch of board.
const FIGHT = { w: ['d3', 'd5'], b: ['d6', 'd4'] }; // attacker's square, target's square
const foeFor = (id) => (id === 'b1' ? 'trooper' : 'b1');
const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export class Gallery {
  constructor(library) {
    this.library = library;
    this.style = 'solid';
    this.team = 'w';
    this.mode = 'pose'; // pose (turntable) | walk | fight
    this.stage = null;  // the walk / fight scene: { group, effects, pieces }
    this.run = 0;       // bumped to end the stage's loop
  }

  build() {
    const models = this.library.list();
    const groups = { character: 'Characters', monster: 'Creatures', prop: 'Props' };
    const node = h(`<div style="display:contents">
      <header><h2>HOLO-ARCHIVE</h2><button class="btn icon" data-close aria-label="Close"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg></button></header>
      <div class="gallery">
        <div class="g-list" role="listbox" aria-label="Figures"></div>
        <div class="g-view">
          <canvas></canvas>
          <div class="g-info"><div class="g-name"></div><div class="g-meta"></div></div>
          <div class="g-ctrls">
            <span class="g-seg"><button class="btn" data-style="holo">Hologram</button><button class="btn" data-style="solid">Painted</button></span>
            <span class="g-seg"><button class="btn" data-team="w">Light</button><button class="btn" data-team="b">Dark</button></span>
            <span class="g-seg"><button class="btn" data-mode="pose">Turntable</button><button class="btn" data-mode="walk">Walk</button><button class="btn" data-mode="fight">Fight</button></span>
          </div>
        </div>
      </div></div>`);
    const list = node.querySelector('.g-list');
    for (const [kind, label] of Object.entries(groups)) {
      const ms = models.filter((m) => m.kind === kind);
      if (!ms.length) continue;
      list.appendChild(h(`<div class="g-group">${label}</div>`));
      for (const m of ms) {
        const b = h(`<button class="g-item" role="option" data-id="${m.id}">${esc(m.name)}<small>${m.piece ? PIECE_NAMES[m.piece] : ''}</small></button>`);
        b.addEventListener('click', () => this.show(m.id));
        list.appendChild(b);
      }
    }
    node.querySelectorAll('[data-style]').forEach((b) => b.addEventListener('click', () => { this.style = b.dataset.style; this._refreshButtons(); this.show(this.current); }));
    node.querySelectorAll('[data-team]').forEach((b) => b.addEventListener('click', () => { this.team = b.dataset.team; this._refreshButtons(); this.show(this.current); }));
    node.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => { this.mode = b.dataset.mode; this._refreshButtons(); this.show(this.current); }));
    this.node = node;
    this.canvas = node.querySelector('canvas');
    this._refreshButtons();
    return node;
  }

  _refreshButtons() {
    this.node.querySelectorAll('[data-style]').forEach((b) => b.classList.toggle('active', b.dataset.style === this.style));
    this.node.querySelectorAll('[data-team]').forEach((b) => b.classList.toggle('active', b.dataset.team === this.team));
    this.node.querySelectorAll('[data-mode]').forEach((b) => b.classList.toggle('active', b.dataset.mode === this.mode));
  }

  start() {
    const canvas = this.canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.scene = new THREE.Scene();
    const pm = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.35;
    this.camera = new THREE.PerspectiveCamera(30, 1, 0.05, 50);
    this.camera.position.set(0.9, 1.0, 2.6);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.target.set(0, 0.55, 0);
    this.controls.enableDamping = true;
    this.controls.autoRotate = true;
    this.controls.autoRotateSpeed = 1.6;
    this.controls.minDistance = 0.6;
    this.controls.maxDistance = 6;
    const key = new THREE.DirectionalLight('#fff2e0', 1.5); key.position.set(2, 3, 2.5);
    const fill = new THREE.DirectionalLight('#9fc8ff', 0.5); fill.position.set(-3, 1.5, -1);
    const rim = new THREE.DirectionalLight('#ffffff', 0.9); rim.position.set(-1, 2, -3);
    this.scene.add(key, fill, rim, new THREE.HemisphereLight('#cfe6ff', '#202428', 0.3));
    const disc = new THREE.Mesh(new THREE.CircleGeometry(0.62, 64), new THREE.MeshBasicMaterial({ map: makeRingTexture(0.84, 0.3), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }));
    disc.rotation.x = -Math.PI / 2;
    this.disc = disc;
    this.scene.add(disc);
    this.holder = new THREE.Group();
    this.scene.add(this.holder);
    this.grid = new THREE.GridHelper(8, 8, '#2a6a8a', '#1a3a4a');
    this.grid.material.transparent = true;
    this.grid.material.opacity = 0.45;
    this.scene.add(this.grid);
    this.clock = new THREE.Clock();
    this.running = true;
    const ro = new ResizeObserver(() => this._resize());
    ro.observe(canvas);
    this.ro = ro;
    const loop = () => {
      if (!this.running) return;
      const dt = this.clock.getDelta();
      this.time = (this.time || 0) + dt;
      for (const m of this.mats || []) { const u = m.uniforms || m.userData.uniforms; if (u?.uTime) u.uTime.value = this.time; }
      this.stage?.pieces.update(dt, this.time);
      this.stage?.effects.update(dt);
      this.controls.update(dt);
      this.renderer.render(this.scene, this.camera);
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
    const first = this.library.list()[0];
    if (first) this.show(this.current || first.id);
  }

  _resize() {
    const w = this.canvas.clientWidth, hh = this.canvas.clientHeight;
    if (!w || !hh) return;
    this.renderer.setSize(w, hh, false);
    this.camera.aspect = w / hh;
    this.camera.updateProjectionMatrix();
  }

  async show(id) {
    if (!id) return;
    this.current = id;
    this.node.querySelectorAll('.g-item').forEach((b) => b.classList.toggle('on', b.dataset.id === id));
    this._endStage();
    const staged = this.mode !== 'pose';
    this.holder.visible = this.disc.visible = !staged;
    this.grid.visible = this.mode === 'fight';
    this.controls.autoRotate = this.mode !== 'fight';
    this._info(id);
    if (staged) { this._stage(id); return; }
    const asset = await this.library.load(id);
    if (this.current !== id || !this.running || this.mode !== 'pose') return;
    for (const c of [...this.holder.children]) this.holder.remove(c);
    for (const m of this.mats || []) m.dispose();
    this.mats = [];
    const meta = asset.meta || {};
    const s = 1.1 * (meta.scale_bias || 1) / (meta.height || 1);
    this.holder.scale.setScalar(s);
    for (const part of asset.parts) {
      const make = this.style === 'solid' ? createSolidMaterial : createHoloMaterial;
      const mat = make({ team: TEAM[this.team], glow: part.glow, phase: 0.3, map: part.map, hasColor: part.hasColor !== false, autoGlow: part.autoGlow });
      // gallery uses its own time uniform so holograms animate while the main scene is paused
      const u = mat.uniforms || mat.userData.uniforms;
      u.uTime = { value: 0 };
      if (mat.uniforms) { mat.uniforms.uFlicker = { value: holoGlobals.uFlicker.value }; mat.uniforms.uTint = { value: holoGlobals.uTint.value }; mat.uniforms.uOpacity = { value: holoGlobals.uOpacity.value }; }
      u.uBreath.value = 0;
      this.mats.push(mat);
      this.holder.add(new THREE.Mesh(part.geometry, mat));
    }
    this.disc.material.color.set(TEAM[this.team]).multiplyScalar(1.4);
    const top = (meta.height || 1) * s;
    this.camera.position.set(0.9, 1.0, 2.6);
    this.controls.target.set(0, top * 0.5, 0);
  }

  _info(id) {
    const meta = this.library.meta(id) || {};
    this.node.querySelector('.g-name').textContent = meta.name || id;
    const bits = [];
    if (meta.kind) bits.push({ character: 'Character', monster: 'Creature', prop: 'Prop', fallback: 'Stand-in' }[meta.kind] || meta.kind);
    if (meta.piece) bits.push(`designed as ${PIECE_NAMES[meta.piece]}`);
    if (meta.side && meta.side !== 'neutral') bits.push(meta.side === 'light' ? 'Light side' : 'Dark side');
    if (meta.triangles) bits.push(`${meta.triangles.toLocaleString()} tris`);
    this.node.querySelector('.g-meta').textContent = bits.join(' · ');
  }

  // Walk or Fight: a PieceSet of its own (pieces, battle effects and sparks all in one group), so ending the stage
  // takes everything with it even mid-move.
  async _stage(id) {
    const run = ++this.run;
    const live = () => this.run === run && this.running;
    const group = new THREE.Group();
    this.scene.add(group);
    const effects = new Effects(group);
    const pieces = new PieceSet(group, this.library, effects);
    pieces.style = this.style;
    pieces.sfx = (name, ...args) => audio[name]?.(...args);
    this.stage = { group, effects, pieces };
    const me = this.team, them = me === 'w' ? 'b' : 'w';
    const foe = foeFor(id);
    const cast = { [me]: id, [them]: foe };
    pieces.modelIdFor = (_type, color) => cast[color];
    const piece = (m) => this.library.meta(m)?.piece || 'p';
    const add = async (type, color, sq) => {
      const v = await pieces.createView(type, color, sq);
      if (live()) pieces.views.set(sq, v);
      else v.dispose();
      return v;
    };
    if (this.mode === 'walk') {
      // on the spot in the middle of the turntable, facing the camera to start
      const v = await add(piece(id), me, 'd4');
      if (!live()) return;
      v.group.position.set(0, 0, 0);
      v.group.rotation.y = 0;
      this.camera.position.set(0.9, 1.0, 2.6);
      this.controls.target.set(0, (v.asset.meta?.height || 1) * v.scale * 0.5, 0);
      await pieces.walkInPlace(v, live);
      return;
    }
    const fwd = me === 'w' ? -1 : 1; // the way the figure faces at rest (world z)
    // fight: it captures the droid two squares ahead, seen from the side; then the scene resets
    const [a, b] = FIGHT[me];
    const z = (squareToWorld(a).z + squareToWorld(b).z) / 2;
    this.camera.position.set(4.2, 1.5, z - fwd * 1.2);
    this.controls.target.set(0, 0.5, z);
    while (live()) {
      pieces.clear();
      const [v, target] = await Promise.all([add(piece(id), me, a), add(piece(foe), them, b)]);
      if (!live()) return;
      await tweens.wait(0.9);
      if (!live()) return;
      await pieces.animateMove({ from: a, to: b, color: me, piece: v.type, captured: target.type, flags: {} });
      await tweens.wait(1.6);
    }
  }

  _endStage() {
    this.run++;
    const st = this.stage;
    if (!st) return;
    this.stage = null;
    st.pieces.sfx = null;  // a move still under way finishes silently, out of sight
    st.pieces.clear();
    this.scene.remove(st.group);
    st.effects.points.geometry.dispose();
    st.effects.points.material.dispose();
  }

  stop() {
    this._endStage();
    this.running = false;
    this.ro?.disconnect();
    for (const m of this.mats || []) m.dispose();
    this.mats = [];
    this.renderer?.dispose();
    this.renderer?.forceContextLoss?.();
    this.renderer = null;
  }
}
