import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';

// Square <-> world mapping. White (light side) sits at +Z; file a is at -X.
export const FILES = 'abcdefgh';
export function sqToFR(sq) { return [FILES.indexOf(sq[0]), Number(sq[1]) - 1]; }
export function frToSq(f, r) { return FILES[f] + (r + 1); }
export function squareToWorld(sq, y = 0) {
  const [f, r] = sqToFR(sq);
  return new THREE.Vector3(f - 3.5, y, 3.5 - r);
}

export const BOARD_THEMES = {
  holo: { name: 'Holo Blue', light: '#1b4660', dark: '#06131c', line: '#5fd0ff', accent: '#5fd0ff' },
  dejarik: { name: 'Dejarik Classic', light: '#2f3b38', dark: '#080b0b', line: '#9fe8c8', accent: '#e8f7c0' },
  imperial: { name: 'Imperial Red', light: '#4a1d1d', dark: '#0d0606', line: '#ff6a55', accent: '#ff8f6a' },
  amber: { name: 'Amber Glass', light: '#5a4316', dark: '#120c04', line: '#ffc865', accent: '#ffd98a' },
  ivory: { name: 'Ivory & Onyx', light: '#8d8a80', dark: '#14161a', line: '#f1ead8', accent: '#f6e7b8' },
};

const BoardShader = {
  name: 'HoloBoard',
  uniforms: {
    color: { value: null },
    tDiffuse: { value: null },
    textureMatrix: { value: null },
    uTime: { value: 0 },
    uStates: { value: null },
    uHover: { value: new THREE.Vector2(-10, -10) },
    uReflect: { value: 0.6 },
    uLight: { value: new THREE.Color() },
    uDark: { value: new THREE.Color() },
    uLine: { value: new THREE.Color() },
    uAccent: { value: new THREE.Color() },
    uShowLegal: { value: 1 },
    uShowLast: { value: 1 },
  },
  vertexShader: /* glsl */ `
    uniform mat4 textureMatrix;
    varying vec4 vUv;
    varying vec2 vBoard;
    void main() {
      vUv = textureMatrix * vec4(position, 1.0);
      vBoard = position.xy;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform sampler2D uStates;
    uniform float uTime;
    uniform vec2 uHover;
    uniform float uReflect;
    uniform vec3 uLight;
    uniform vec3 uDark;
    uniform vec3 uLine;
    uniform vec3 uAccent;
    uniform float uShowLegal;
    uniform float uShowLast;
    varying vec4 vUv;
    varying vec2 vBoard;

    float box(vec2 p, vec2 b) { vec2 d = abs(p) - b; return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0); }

    void main() {
      vec2 bp = vBoard + 4.0;              // 0..8 on the playing field
      vec3 refl = texture2DProj(tDiffuse, vUv).rgb;
      vec3 col;
      float inside = step(0.0, bp.x) * step(bp.x, 8.0) * step(0.0, bp.y) * step(bp.y, 8.0);
      if (inside > 0.5) {
        vec2 cell = floor(min(bp, vec2(7.999)));
        vec2 f = bp - cell;
        float parity = mod(cell.x + cell.y, 2.0);   // a1 = dark
        vec3 base = mix(uDark, uLight, parity);
        float dEdge = min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y));
        float r = length(f - 0.5);
        // inner bevel glow + faint holo sub-grid
        base *= 0.85 + 0.3 * smoothstep(0.5, 0.0, r);
        float sub = (1.0 - smoothstep(0.0, 0.012, abs(fract(f.x * 4.0) - 0.5) * 0.25)) + (1.0 - smoothstep(0.0, 0.012, abs(fract(f.y * 4.0) - 0.5) * 0.25));
        col = base + uLine * sub * 0.025;
        col += refl * uReflect * mix(0.55, 0.32, parity);
        float line = 1.0 - smoothstep(0.0, 0.02, dEdge);
        col += uLine * line * 0.35;

        vec4 st = texture2D(uStates, (cell + 0.5) / 8.0);
        float pulse = 0.75 + 0.25 * sin(uTime * 4.0);
        // last move
        if (st.b > 0.5 && uShowLast > 0.5) {
          col = mix(col, uAccent * 0.55, 0.28);
          col += uAccent * (1.0 - smoothstep(0.0, 0.06, dEdge)) * 0.5;
        }
        // selected square
        if (st.a > 0.9) {
          col += uLine * (0.18 + 0.9 * (1.0 - smoothstep(0.0, 0.08, dEdge))) * pulse;
        }
        // king in check
        if (st.a > 0.35 && st.a < 0.65) {
          col += vec3(1.0, 0.16, 0.1) * (0.9 * (1.0 - smoothstep(0.0, 0.5, r)) + 0.8 * (1.0 - smoothstep(0.0, 0.05, dEdge))) * (0.6 + 0.4 * sin(uTime * 7.0));
        }
        if (uShowLegal > 0.5) {
          // legal quiet move: glowing dot
          if (st.r > 0.5) col += uLine * (1.0 - smoothstep(0.09, 0.13, r)) * 1.4 * pulse + uLine * 0.06;
          // legal capture: corner brackets
          if (st.g > 0.5) {
            vec2 q = abs(f - 0.5);
            float corner = step(0.36, q.x) * step(0.36, q.y) * (1.0 - step(0.47, max(q.x, q.y)));
            col += vec3(1.0, 0.35, 0.25) * (corner * 1.6 + 0.12) * pulse;
          }
        }
        // hover
        if (all(equal(cell, uHover))) col += uLine * (0.1 + 0.6 * (1.0 - smoothstep(0.0, 0.05, dEdge)));
        // slow scanning sweep
        float sw = fract(bp.y / 8.0 - uTime * 0.07);
        col += uLine * 0.05 * smoothstep(0.0, 0.02, sw) * (1.0 - smoothstep(0.02, 0.08, sw));
      } else {
        // frame / border
        float d = box(vBoard, vec2(4.0));          // distance outside the field
        col = uDark * 0.6 + refl * uReflect * 0.25;
        col += uLine * (1.0 - smoothstep(0.0, 0.03, d)) * 0.9;
        col += uLine * (1.0 - smoothstep(0.0, 0.015, abs(d - 0.46))) * 0.6;
        // tick marks between squares along the frame
        vec2 g = fract(vBoard + 4.0);
        float tick = (1.0 - smoothstep(0.0, 0.02, min(abs(g.x - 0.0), abs(g.x - 1.0)))) * step(abs(vBoard.y), 4.6) * step(4.0, abs(vBoard.y))
                   + (1.0 - smoothstep(0.0, 0.02, min(abs(g.y - 0.0), abs(g.y - 1.0)))) * step(abs(vBoard.x), 4.6) * step(4.0, abs(vBoard.x));
        col += uLine * tick * 0.25 * (1.0 - smoothstep(0.1, 0.4, d));
      }
      gl_FragColor = vec4(col, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }
  `,
};

export class Board {
  constructor(scene, renderer) {
    this.scene = scene;
    this.renderer = renderer;
    this.group = new THREE.Group();
    this.group.name = 'board';
    scene.add(this.group);

    this.stateData = new Uint8Array(8 * 8 * 4);
    this.states = new THREE.DataTexture(this.stateData, 8, 8, THREE.RGBAFormat);
    this.states.magFilter = THREE.NearestFilter;
    this.states.minFilter = THREE.NearestFilter;
    this.states.needsUpdate = true;

    this.shared = {
      uTime: { value: 0 },
      uStates: { value: this.states },
      uHover: { value: new THREE.Vector2(-10, -10) },
      uLight: { value: new THREE.Color() },
      uDark: { value: new THREE.Color() },
      uLine: { value: new THREE.Color() },
      uAccent: { value: new THREE.Color() },
      uShowLegal: { value: 1 },
      uShowLast: { value: 1 },
    };

    const size = 9.0;
    this.geometry = new THREE.PlaneGeometry(size, size, 1, 1);

    // plain (non-reflective) variant
    const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1, THREE.RGBAFormat);
    black.needsUpdate = true;
    const plainMat = new THREE.ShaderMaterial({
      uniforms: { ...THREE.UniformsUtils.clone(BoardShader.uniforms), ...this.shared },
      vertexShader: BoardShader.vertexShader,
      fragmentShader: BoardShader.fragmentShader,
    });
    plainMat.uniforms.tDiffuse.value = black;
    plainMat.uniforms.textureMatrix.value = new THREE.Matrix4();
    plainMat.uniforms.uReflect.value = 0;
    this.plain = new THREE.Mesh(this.geometry, plainMat);
    this.plain.rotation.x = -Math.PI / 2;
    this.plain.position.y = 0.001;
    this.group.add(this.plain);

    this.reflector = null;
    this.reflectionScale = 0.5;

    // labels
    this.labels = this._makeLabels();
    this.group.add(this.labels);

    // raycast target
    this.hit = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), new THREE.MeshBasicMaterial({ visible: false }));
    this.hit.rotation.x = -Math.PI / 2;
    this.group.add(this.hit);

    this.setTheme('holo');
  }

  _ensureReflector() {
    if (this.reflector) return;
    const w = Math.floor(window.innerWidth * Math.min(window.devicePixelRatio, 2) * this.reflectionScale);
    const h = Math.floor(window.innerHeight * Math.min(window.devicePixelRatio, 2) * this.reflectionScale);
    this.reflector = new Reflector(this.geometry, {
      shader: BoardShader,
      textureWidth: w,
      textureHeight: h,
      clipBias: 0.003,
      multisample: 2,
    });
    const u = this.reflector.material.uniforms;
    for (const k of Object.keys(this.shared)) u[k] = this.shared[k];
    u.uReflect.value = 0.55;
    this.reflector.rotation.x = -Math.PI / 2;
    this.reflector.position.y = 0.001;
    this.group.add(this.reflector);
  }

  setReflections(on, scale = this.reflectionScale) {
    if (on) {
      if (this.reflector && scale !== this.reflectionScale) {
        this.group.remove(this.reflector);
        this.reflector.dispose();
        this.reflector = null;
      }
      this.reflectionScale = scale;
      this._ensureReflector();
      this.reflector.visible = true;
      this.plain.visible = false;
    } else {
      if (this.reflector) this.reflector.visible = false;
      this.plain.visible = true;
    }
  }

  resize() {
    if (!this.reflector) return;
    const pr = Math.min(window.devicePixelRatio, 2) * this.reflectionScale;
    this.reflector.getRenderTarget().setSize(Math.floor(window.innerWidth * pr), Math.floor(window.innerHeight * pr));
  }

  setTheme(name) {
    const t = BOARD_THEMES[name] || BOARD_THEMES.holo;
    this.theme = t;
    this.shared.uLight.value.set(t.light);
    this.shared.uDark.value.set(t.dark);
    this.shared.uLine.value.set(t.line);
    this.shared.uAccent.value.set(t.accent);
    this._drawLabels();
  }

  setShowLegal(on) { this.shared.uShowLegal.value = on ? 1 : 0; }
  setShowLast(on) { this.shared.uShowLast.value = on ? 1 : 0; }
  setCoords(on) { this.labels.visible = on; }

  _makeLabels() {
    this.labelCanvas = document.createElement('canvas');
    this.labelCanvas.width = this.labelCanvas.height = 1152;
    this.labelTex = new THREE.CanvasTexture(this.labelCanvas);
    this.labelTex.colorSpace = THREE.SRGBColorSpace;
    this.labelTex.anisotropy = 8;
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(9, 9),
      new THREE.MeshBasicMaterial({ map: this.labelTex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }),
    );
    m.rotation.x = -Math.PI / 2;
    m.position.y = 0.004;
    m.renderOrder = 2;
    return m;
  }

  _drawLabels() {
    if (!this.labelCanvas) return;
    const c = this.labelCanvas.getContext('2d');
    const S = this.labelCanvas.width;
    const u = S / 9; // pixels per square
    c.clearRect(0, 0, S, S);
    c.fillStyle = this.theme.line;
    c.globalAlpha = 0.85;
    c.font = `600 ${Math.round(u * 0.26)}px Orbitron, sans-serif`;
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    for (let i = 0; i < 8; i++) {
      const x = (i + 0.5 + 0.5) * u;
      // files along the white edge (bottom) and black edge (top, rotated)
      c.fillText(FILES[i], x, S - u * 0.25);
      c.save(); c.translate(x, u * 0.25); c.rotate(Math.PI); c.fillText(FILES[i], 0, 0); c.restore();
      const y = (8 - i - 0.5 + 0.5) * u;
      c.save(); c.translate(u * 0.25, y); c.rotate(Math.PI / 2); c.fillText(String(i + 1), 0, 0); c.restore();
      c.save(); c.translate(S - u * 0.25, y); c.rotate(-Math.PI / 2); c.fillText(String(i + 1), 0, 0); c.restore();
    }
    this.labelTex.needsUpdate = true;
  }

  // states: { selected, legal: [], captures: [], last: [from, to], check }
  setStates({ selected = null, legal = [], captures = [], last = [], check = null } = {}) {
    const d = this.stateData;
    d.fill(0);
    const set = (sq, ch, v) => {
      if (!sq) return;
      const [f, r] = sqToFR(sq);
      d[(r * 8 + f) * 4 + ch] = v;
    };
    for (const s of legal) set(s, 0, 255);
    for (const s of captures) set(s, 1, 255);
    for (const s of last) set(s, 2, 255);
    if (check) set(check, 3, 128);
    if (selected) set(selected, 3, 255);
    this.states.needsUpdate = true;
  }

  setHover(sq) {
    if (!sq) this.shared.uHover.value.set(-10, -10);
    else {
      const [f, r] = sqToFR(sq);
      this.shared.uHover.value.set(f, r);
    }
  }

  // Raycast helper: returns square under the ray or null
  pick(raycaster) {
    const hits = raycaster.intersectObject(this.hit, false);
    if (!hits.length) return null;
    const p = hits[0].point;
    const f = Math.floor(p.x + 4);
    const r = Math.floor(4 - p.z);
    if (f < 0 || f > 7 || r < 0 || r > 7) return null;
    return frToSq(f, r);
  }

  update(t) {
    this.shared.uTime.value = t;
  }
}
