import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createHoloMaterial, createSolidMaterial, holoGlobals } from '../scene/hologram.js';
import { TEAM } from '../scene/pieces.js';
import { makeRingTexture } from '../scene/effects.js';
import { PIECE_NAMES } from '../game/roster.js';

// "Holo-Archive": turntable viewer for every figure in the model library.
const h = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export class Gallery {
  constructor(library) {
    this.library = library;
    this.style = 'solid';
    this.team = 'w';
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
            <button class="btn" data-style="holo">Hologram</button><button class="btn" data-style="solid">Painted</button>
            <span style="width:10px"></span>
            <button class="btn" data-team="w">Light</button><button class="btn" data-team="b">Dark</button>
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
    this.node = node;
    this.canvas = node.querySelector('canvas');
    this._refreshButtons();
    return node;
  }

  _refreshButtons() {
    this.node.querySelectorAll('[data-style]').forEach((b) => b.classList.toggle('active', b.dataset.style === this.style));
    this.node.querySelectorAll('[data-team]').forEach((b) => b.classList.toggle('active', b.dataset.team === this.team));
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
    const asset = await this.library.load(id);
    if (this.current !== id || !this.running) return;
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
    this.controls.target.set(0, top * 0.5, 0);
    this.node.querySelector('.g-name').textContent = meta.name || id;
    const bits = [];
    if (meta.kind) bits.push({ character: 'Character', monster: 'Creature', prop: 'Prop', fallback: 'Stand-in' }[meta.kind] || meta.kind);
    if (meta.piece) bits.push(`designed as ${PIECE_NAMES[meta.piece]}`);
    if (meta.side && meta.side !== 'neutral') bits.push(meta.side === 'light' ? 'Light side' : 'Dark side');
    if (meta.triangles) bits.push(`${meta.triangles.toLocaleString()} tris`);
    this.node.querySelector('.g-meta').textContent = bits.join(' · ');
  }

  stop() {
    this.running = false;
    this.ro?.disconnect();
    for (const m of this.mats || []) m.dispose();
    this.mats = [];
    this.renderer?.dispose();
    this.renderer?.forceContextLoss?.();
    this.renderer = null;
  }
}
