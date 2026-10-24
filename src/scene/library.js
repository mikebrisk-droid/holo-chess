import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// Loads Blender-built figures (public/models/<id>.glb + index.json) and provides procedural
// stand-ins for any model that hasn't been built yet.
const BASE = import.meta.env.BASE_URL + 'models/';

export class ModelLibrary {
  constructor() {
    this.loader = new GLTFLoader();
    this.index = [];
    this.byId = new Map();
    this.cache = new Map();
  }

  async init() {
    try {
      const res = await fetch(BASE + 'index.json', { cache: 'no-cache' });
      this.index = res.ok ? await res.json() : [];
    } catch {
      this.index = [];
    }
    for (const m of this.index) this.byId.set(m.id, m);
  }

  list(kindFilter = null) {
    return this.index
      .filter((m) => m.kind === 'character' || m.kind === 'monster' || (m.kind === 'prop' && m.piece))
      .filter((m) => !kindFilter || m.kind === kindFilter);
  }

  has(id) { return this.byId.has(id); }
  meta(id) { return this.byId.get(id); }

  // Pick a usable model id: requested id if built, else something designed for the same slot.
  resolve(id, pieceType, side) {
    if (id && this.byId.has(id)) return id;
    const sideKey = side === 'w' ? 'light' : 'dark';
    const same = this.list().filter((m) => m.piece === pieceType);
    // prefer a figure from the same side, then a neutral creature, never the opposing side if avoidable
    const pick = same.find((m) => m.side === sideKey) || same.find((m) => m.side === 'neutral') || same[0];
    return pick ? pick.id : `__fallback_${pieceType}`;
  }

  // Returns { parts: [{ geometry, glow }], meta }, plus for a figure that carries its skeleton the glTF scene to clone
  // per piece (its meshes in the same order as parts) and its animation clips by name
  async load(id) {
    if (this.cache.has(id)) return this.cache.get(id);
    const p = this._load(id);
    this.cache.set(id, p);
    return p;
  }

  async _load(id) {
    if (id.startsWith('__fallback_')) return fallbackPiece(id.slice(-1));
    const meta = this.byId.get(id);
    try {
      const gltf = await this.loader.loadAsync(BASE + id + '.glb');
      const parts = [];
      gltf.scene.updateMatrixWorld(true);
      let skinned = false;
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        const g = o.geometry.clone();
        // a skinned mesh stays in its own space, bound to its skeleton
        const mw = o.isSkinnedMesh ? new THREE.Matrix4() : o.matrixWorld;
        if (o.isSkinnedMesh) skinned = true;
        g.applyMatrix4(mw);
        // action-pose morph targets (relative offsets): carry them into world space and keep their names
        const morphPos = g.morphAttributes.position;
        if (morphPos) {
          const lin = new THREE.Matrix3().setFromMatrix4(mw);
          const rot = new THREE.Matrix3().getNormalMatrix(mw);
          rot.multiplyScalar(1 / Math.cbrt(Math.abs(rot.determinant()) || 1));
          morphPos.forEach((a) => a.applyMatrix3(lin));
          (g.morphAttributes.normal || []).forEach((a) => a.applyMatrix3(rot));
          for (const [name, i] of Object.entries(o.morphTargetDictionary || {})) {
            morphPos[i].name = name;
            if (g.morphAttributes.normal?.[i]) g.morphAttributes.normal[i].name = name;
          }
        }
        if (!g.attributes.normal) g.computeVertexNormals();
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        const glow = mats.some((m) => /glow/i.test(m.name || ''));
        const map = mats.find((m) => m.map)?.map || null;
        parts.push({ geometry: g, glow, map, hasColor: !!g.attributes.color, autoGlow: !!meta?.auto_glow, name: mats[0]?.name || '' });
      });
      if (!skinned) return { parts, meta };
      return { parts, meta, scene: gltf.scene, clips: Object.fromEntries(gltf.animations.map((a) => [a.name, a])) };
    } catch (e) {
      console.warn('model load failed', id, e);
      return fallbackPiece(meta?.piece || 'p');
    }
  }
}

// ---- procedural stand-in chess pieces (used until a Blender model exists) ----
function lathe(points, color) {
  const g = new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), 40);
  return colorize(g, color);
}
function colorize(g, color) {
  const c = new THREE.Color(color);
  const n = g.attributes.position.count;
  const arr = new Float32Array(n * 3);
  const pos = g.attributes.position;
  let maxY = 0;
  for (let i = 0; i < n; i++) maxY = Math.max(maxY, pos.getY(i));
  for (let i = 0; i < n; i++) {
    const k = 0.55 + 0.45 * (pos.getY(i) / (maxY || 1));
    arr[i * 3] = c.r * k; arr[i * 3 + 1] = c.g * k; arr[i * 3 + 2] = c.b * k;
  }
  g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
  return g;
}

const PROFILES = {
  p: [[0, 0], [0.3, 0], [0.3, 0.06], [0.2, 0.12], [0.12, 0.35], [0.17, 0.4], [0.1, 0.44], [0.16, 0.52], [0.16, 0.62], [0.08, 0.7], [0, 0.72]],
  r: [[0, 0], [0.34, 0], [0.34, 0.08], [0.24, 0.16], [0.2, 0.72], [0.3, 0.78], [0.3, 0.98], [0.22, 0.98], [0.22, 0.9], [0, 0.9]],
  b: [[0, 0], [0.32, 0], [0.32, 0.07], [0.2, 0.14], [0.12, 0.62], [0.22, 0.68], [0.12, 0.74], [0.18, 0.86], [0.14, 0.98], [0.04, 1.06], [0, 1.08]],
  q: [[0, 0], [0.35, 0], [0.35, 0.08], [0.22, 0.16], [0.13, 0.78], [0.25, 0.84], [0.16, 0.9], [0.27, 1.12], [0.12, 1.12], [0.08, 1.18], [0, 1.22]],
  k: [[0, 0], [0.36, 0], [0.36, 0.08], [0.23, 0.16], [0.14, 0.86], [0.26, 0.92], [0.17, 0.98], [0.24, 1.16], [0.06, 1.18], [0, 1.2]],
  n: [[0, 0], [0.33, 0], [0.33, 0.08], [0.22, 0.15], [0.18, 0.42], [0, 0.44]],
};

function fallbackPiece(type) {
  const color = '#c8d4dc';
  const parts = [{ geometry: lathe(PROFILES[type] || PROFILES.p, color), glow: false }];
  if (type === 'k') {
    const a = colorize(new THREE.BoxGeometry(0.06, 0.24, 0.06).translate(0, 1.3, 0), color);
    const b = colorize(new THREE.BoxGeometry(0.18, 0.06, 0.06).translate(0, 1.32, 0), color);
    parts.push({ geometry: a, glow: false }, { geometry: b, glow: false });
  }
  if (type === 'n') {
    const head = colorize(new THREE.BoxGeometry(0.2, 0.5, 0.42).translate(0, 0.66, 0.06).rotateX(-0.25), color);
    const snout = colorize(new THREE.BoxGeometry(0.17, 0.18, 0.3).translate(0, 0.78, 0.28), color);
    parts.push({ geometry: head, glow: false }, { geometry: snout, glow: false });
  }
  const top = { k: 1.42, q: 1.22, b: 1.08, n: 0.95, r: 0.98, p: 0.72 }[type] || 1;
  return { parts, meta: { id: `__fallback_${type}`, name: 'Holo Piece', height: top, scale_bias: 1, kind: 'fallback' } };
}
