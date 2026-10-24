import * as THREE from 'three';

// Spark bursts and landing ripples (additive, cheap).
const MAX = 1200;

export class Effects {
  constructor(scene) {
    this.scene = scene;
    const geo = new THREE.BufferGeometry();
    this.pos = new Float32Array(MAX * 3);
    this.col = new Float32Array(MAX * 3);
    this.size = new Float32Array(MAX);
    this.vel = new Float32Array(MAX * 3);
    this.life = new Float32Array(MAX);
    this.maxLife = new Float32Array(MAX);
    geo.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    geo.setAttribute('size', new THREE.BufferAttribute(this.size, 1));
    this.geo = geo;
    const mat = new THREE.ShaderMaterial({
      uniforms: { uPR: { value: Math.min(window.devicePixelRatio, 2) } },
      vertexShader: /* glsl */ `
        attribute float size; varying vec3 vC; uniform float uPR;
        void main(){ vC = color; vec4 mv = modelViewMatrix * vec4(position,1.0); gl_PointSize = size * uPR * (300.0 / -mv.z); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: /* glsl */ `
        varying vec3 vC;
        void main(){ float d = length(gl_PointCoord - 0.5); if (d > 0.5) discard; float a = pow(max(1.0 - d * 2.0, 0.0), 1.6); gl_FragColor = vec4(vC * a * 2.2, a); }`,
      vertexColors: true,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.points = new THREE.Points(geo, mat);
    this.points.frustumCulled = false;
    this.points.renderOrder = 5;
    scene.add(this.points);
    this.cursor = 0;
    this.ripples = [];
    this.rippleTex = makeRingTexture();
  }

  burst(origin, color, count = 90, { speed = 2.2, up = 1.2, spread = 0.35, life = 0.9, size = 0.06 } = {}) {
    const c = new THREE.Color(color);
    for (let i = 0; i < count; i++) {
      const k = this.cursor; this.cursor = (this.cursor + 1) % MAX;
      const a = Math.random() * Math.PI * 2;
      const r = Math.random();
      this.pos[k * 3] = origin.x + Math.cos(a) * spread * r;
      this.pos[k * 3 + 1] = origin.y + Math.random() * 1.0;
      this.pos[k * 3 + 2] = origin.z + Math.sin(a) * spread * r;
      const s = speed * (0.3 + Math.random() * 0.7);
      this.vel[k * 3] = Math.cos(a) * s;
      this.vel[k * 3 + 1] = up * (0.4 + Math.random());
      this.vel[k * 3 + 2] = Math.sin(a) * s;
      const w = Math.random() < 0.3 ? 1 : 0;
      this.col[k * 3] = c.r + w * 0.6; this.col[k * 3 + 1] = c.g + w * 0.6; this.col[k * 3 + 2] = c.b + w * 0.6;
      this.maxLife[k] = this.life[k] = life * (0.5 + Math.random() * 0.8);
      this.size[k] = size * (0.5 + Math.random());
    }
  }

  ripple(origin, color, { radius = 0.9, duration = 0.7 } = {}) {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(1, 1),
      new THREE.MeshBasicMaterial({ map: this.rippleTex, color: new THREE.Color(color).multiplyScalar(1.6), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }),
    );
    m.rotation.x = -Math.PI / 2;
    m.position.set(origin.x, 0.012, origin.z);
    m.renderOrder = 3;
    this.scene.add(m);
    this.ripples.push({ m, t: 0, duration, radius });
  }

  update(dt) {
    for (let k = 0; k < MAX; k++) {
      if (this.life[k] <= 0) continue;
      this.life[k] -= dt;
      if (this.life[k] <= 0) { this.size[k] = 0; continue; }
      this.vel[k * 3 + 1] -= 3.2 * dt;
      this.vel[k * 3] *= 0.985; this.vel[k * 3 + 2] *= 0.985;
      this.pos[k * 3] += this.vel[k * 3] * dt;
      this.pos[k * 3 + 1] = Math.max(0.02, this.pos[k * 3 + 1] + this.vel[k * 3 + 1] * dt);
      this.pos[k * 3 + 2] += this.vel[k * 3 + 2] * dt;
      const f = this.life[k] / this.maxLife[k];
      this.col[k * 3] *= 0.99; this.col[k * 3 + 1] *= 0.99; this.col[k * 3 + 2] *= 0.99;
      if (f < 0.3) this.size[k] *= 0.95;
    }
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
    this.geo.attributes.size.needsUpdate = true;
    for (const r of this.ripples) {
      r.t += dt;
      const k = r.t / r.duration;
      const s = 0.2 + k * r.radius * 2;
      r.m.scale.set(s, s, s);
      r.m.material.opacity = 1 - k;
    }
    this.ripples = this.ripples.filter((r) => {
      if (r.t >= r.duration) { this.scene.remove(r.m); r.m.geometry.dispose(); r.m.material.dispose(); return false; }
      return true;
    });
  }
}

export function makeRingTexture(inner = 0.78, soft = 0.18) {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  grd.addColorStop(0, 'rgba(255,255,255,0)');
  grd.addColorStop(Math.max(0, inner - soft), 'rgba(255,255,255,0)');
  grd.addColorStop(inner, 'rgba(255,255,255,1)');
  grd.addColorStop(Math.min(1, inner + soft * 0.6), 'rgba(255,255,255,0.15)');
  grd.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 256, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
