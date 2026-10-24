import * as THREE from 'three';

// Combat effects for captures: blaster bolts, saber swing arcs, Force lightning, beams and shockwaves.
// Every effect is driven by update(dt) and returns a promise that resolves at its key moment (impact / end).
const UP = new THREE.Vector3(0, 1, 0);

function glowColor(c, k = 2.6) {
  return new THREE.Color(c).multiplyScalar(k);
}

export class BattleFX {
  constructor(scene) {
    this.scene = scene;
    this.items = [];
    this.speed = 1;
  }

  _add(item) {
    this.items.push(item);
    return item.promise;
  }

  // Blaster bolt: glowing capsule flying from -> to. Resolves on impact.
  bolt(from, to, color = '#ff3020', { speed = 7.5, length = 0.5, radius = 0.03 } = {}) {
    const a = from.clone(), b = to.clone();
    const dir = b.clone().sub(a);
    const dist = dir.length();
    dir.normalize();
    const group = new THREE.Group();
    const outer = new THREE.Mesh(new THREE.CapsuleGeometry(radius, length, 4, 8),
      new THREE.MeshBasicMaterial({ color: glowColor(color, 2.4), transparent: true, opacity: 0.85, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }));
    const core = new THREE.Mesh(new THREE.CapsuleGeometry(radius * 0.45, length * 0.9, 4, 8),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(2.2, 2.2, 2.2), depthWrite: false, toneMapped: false }));
    group.add(outer, core);
    group.quaternion.setFromUnitVectors(UP, dir);
    group.position.copy(a);
    group.renderOrder = 6;
    this.scene.add(group);
    let resolve;
    const promise = new Promise((r) => { resolve = r; });
    let t = 0;
    const dur = dist / speed;
    return this._add({
      promise,
      update: (dt) => {
        t += dt * this.speed;
        const k = Math.min(1, t / dur);
        group.position.lerpVectors(a, b, k);
        if (k >= 1) { this._dispose(group); resolve(b); return true; }
        return false;
      },
    });
  }

  // Lightsaber swing: a glowing ribbon arc around `center` from yaw0 to yaw1 (radians, 0 = +Z),
  // sweeping between heights y0 -> y1. Resolves when the swing reaches its end (the hit).
  saberArc(center, yaw0, yaw1, color = '#4aa8ff', { radius = 0.6, inner = 0.18, y0 = 0.9, y1 = 0.35, duration = 0.28 } = {}) {
    const seg = 40;
    const pos = new Float32Array((seg + 1) * 2 * 3);
    const uv = new Float32Array((seg + 1) * 2 * 2);
    const idx = [];
    for (let i = 0; i <= seg; i++) {
      const u = i / seg;
      const yaw = yaw0 + (yaw1 - yaw0) * u;
      const y = y0 + (y1 - y0) * u;
      const s = Math.sin(yaw), c = Math.cos(yaw);
      pos.set([s * inner, y, c * inner, s * radius, y + (y1 - y0) * 0.08, c * radius], i * 6);
      uv.set([u, 0, u, 1], i * 4);
      if (i < seg) { const k = i * 2; idx.push(k, k + 1, k + 2, k + 1, k + 3, k + 2); }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    geo.setIndex(idx);
    const mat = new THREE.ShaderMaterial({
      uniforms: { uP: { value: 0 }, uColor: { value: glowColor(color, 2.2) }, uFade: { value: 1 } },
      vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
      fragmentShader: /* glsl */ `uniform float uP; uniform vec3 uColor; uniform float uFade; varying vec2 vUv;
        void main(){
          float head = 1.0 - smoothstep(uP, uP + 0.03, vUv.x);
          float trail = smoothstep(uP - 0.45, uP, vUv.x);
          float edge = pow(vUv.y, 2.2);
          float a = head * trail * edge * uFade;
          vec3 c = mix(uColor, vec3(2.2), smoothstep(0.85, 1.0, vUv.y) * 0.6);
          gl_FragColor = vec4(c * a, a);
        }`,
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, toneMapped: false,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.copy(center);
    mesh.renderOrder = 6;
    this.scene.add(mesh);
    let resolve;
    const promise = new Promise((r) => { resolve = r; });
    let t = 0, hit = false;
    return this._add({
      promise,
      update: (dt) => {
        t += dt * this.speed;
        const k = t / duration;
        mat.uniforms.uP.value = Math.min(1.0, k);
        if (k >= 1 && !hit) { hit = true; resolve(); }
        if (k > 1) mat.uniforms.uFade.value = Math.max(0, 1 - (k - 1) * 4);
        if (k > 1.3) { this._dispose(mesh); return true; }
        return false;
      },
    });
  }

  // Force lightning / droid zap: jagged glowing bolts re-randomised every frame between two (moving) points.
  // fromFn/toFn return Vector3s. Resolves after `duration`.
  lightning(fromFn, toFn, color = '#9fdcff', { duration = 1.2, bolts = 3, radius = 0.012, jag = 0.12, branches = true } = {}) {
    const group = new THREE.Group();
    group.renderOrder = 6;
    this.scene.add(group);
    const mat = new THREE.MeshBasicMaterial({ color: glowColor(color, 1.9), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false });
    const core = new THREE.MeshBasicMaterial({ color: new THREE.Color(2.4, 2.4, 2.6), depthWrite: false, toneMapped: false });
    let resolve;
    const promise = new Promise((r) => { resolve = r; });
    let t = 0, regen = 0;
    const rebuild = () => {
      for (const c of [...group.children]) { group.remove(c); c.geometry.dispose(); }
      const a = fromFn(), b = toFn();
      for (let i = 0; i < bolts; i++) {
        const pts = jagged(a, b, jag * (0.7 + Math.random() * 0.6));
        const curve = new THREE.CatmullRomCurve3(pts);
        group.add(new THREE.Mesh(new THREE.TubeGeometry(curve, pts.length * 2, radius * (i ? 0.7 : 1), 5, false), i ? mat : core));
        if (i === 0) group.add(new THREE.Mesh(new THREE.TubeGeometry(curve, pts.length * 2, radius * 2.4, 5, false), mat));
        if (branches && Math.random() < 0.6) {
          const p = pts[2 + Math.floor(Math.random() * (pts.length - 4))];
          const end = p.clone().add(new THREE.Vector3((Math.random() - 0.5) * 0.4, (Math.random() - 0.4) * 0.3, (Math.random() - 0.5) * 0.4));
          group.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(jagged(p, end, 0.05, 4)), 8, radius * 0.6, 4, false), mat));
        }
      }
    };
    rebuild();
    return this._add({
      promise,
      update: (dt) => {
        t += dt * this.speed;
        regen -= dt;
        if (regen <= 0) { rebuild(); regen = 0.045; }
        group.visible = Math.random() > 0.08;
        if (t >= duration) {
          for (const c of [...group.children]) c.geometry.dispose();
          this.scene.remove(group); mat.dispose(); core.dispose();
          resolve();
          return true;
        }
        return false;
      },
    });
  }

  // Straight energy beam (superlaser). Resolves when it reaches full strength (the hit); fades after.
  beam(from, to, color = '#5aff5a', { duration = 1.0, radius = 0.05 } = {}) {
    const dir = to.clone().sub(from);
    const len = dir.length();
    const group = new THREE.Group();
    const outer = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, len, 12, 1, true),
      new THREE.MeshBasicMaterial({ color: glowColor(color, 2.6), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false, side: THREE.DoubleSide }));
    const core = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.35, radius * 0.35, len, 8, 1, true),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(2.4, 2.6, 2.4), depthWrite: false, toneMapped: false }));
    group.add(outer, core);
    group.position.copy(from).addScaledVector(dir, 0.5);
    group.quaternion.setFromUnitVectors(UP, dir.clone().normalize());
    group.renderOrder = 6;
    this.scene.add(group);
    let resolve;
    const promise = new Promise((r) => { resolve = r; });
    let t = 0, hit = false;
    return this._add({
      promise,
      update: (dt) => {
        t += dt * this.speed;
        const k = t / duration;
        const w = k < 0.25 ? k / 0.25 : k > 0.75 ? Math.max(0, (1 - k) / 0.25) : 1;
        group.scale.set(0.2 + w * (0.9 + 0.15 * Math.sin(t * 60)), 1, 0.2 + w * (0.9 + 0.15 * Math.sin(t * 60)));
        if (k >= 0.3 && !hit) { hit = true; resolve(); }
        if (k >= 1) { this._dispose(group); return true; }
        return false;
      },
    });
  }

  // Force push: a translucent ring rushing outward along `dir` from `origin`. Resolves when it reaches `reach`.
  shockwave(origin, dir, color = '#bfe9ff', { reach = 1.0, duration = 0.35 } = {}) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.03, 8, 40),
      new THREE.MeshBasicMaterial({ color: glowColor(color, 2.0), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }));
    const d = dir.clone().setY(0).normalize();
    ring.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), d);
    ring.position.copy(origin);
    ring.renderOrder = 6;
    this.scene.add(ring);
    let resolve;
    const promise = new Promise((r) => { resolve = r; });
    let t = 0;
    return this._add({
      promise,
      update: (dt) => {
        t += dt * this.speed;
        const k = Math.min(1, t / duration);
        ring.position.copy(origin).addScaledVector(d, reach * k);
        const s = 1 + k * 2.2;
        ring.scale.set(s, s, s);
        ring.material.opacity = 1 - k * 0.8;
        if (k >= 1) { this._dispose(ring); resolve(); return true; }
        return false;
      },
    });
  }

  // Lobbed energy ball (a Gungan booma): glowing sphere on a parabola from -> to. Resolves on impact.
  lob(from, to, color = '#5fb8ff', { height = 0.6, duration = 0.6, radius = 0.07 } = {}) {
    const a = from.clone(), b = to.clone();
    const group = new THREE.Group();
    group.add(
      new THREE.Mesh(new THREE.SphereGeometry(radius * 1.8, 16, 12),
        new THREE.MeshBasicMaterial({ color: glowColor(color, 1.6), transparent: true, opacity: 0.45, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false })),
      new THREE.Mesh(new THREE.SphereGeometry(radius, 16, 12),
        new THREE.MeshBasicMaterial({ color: glowColor(color, 2.2), toneMapped: false })),
    );
    group.renderOrder = 6;
    group.position.copy(a);
    this.scene.add(group);
    let resolve;
    const promise = new Promise((r) => { resolve = r; });
    let t = 0;
    return this._add({
      promise,
      update: (dt) => {
        t += dt * this.speed;
        const k = Math.min(1, t / duration);
        group.position.lerpVectors(a, b, k);
        group.position.y += Math.sin(Math.PI * k) * height;
        const wob = 1 + Math.sin(t * 40) * 0.12;   // wobbly jelly
        group.scale.set(wob, 2 - wob, wob);
        if (k >= 1) { this._dispose(group); resolve(b); return true; }
        return false;
      },
    });
  }

  _dispose(obj) {
    this.scene.remove(obj);
    obj.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
  }

  update(dt) {
    if (!this.items.length) return;
    this.items = this.items.filter((it) => !it.update(dt));
  }
}

function jagged(a, b, amp, n = 10) {
  const pts = [];
  const dir = b.clone().sub(a);
  const side = new THREE.Vector3().crossVectors(dir, UP).normalize();
  if (side.lengthSq() < 1e-6) side.set(1, 0, 0);
  const up2 = new THREE.Vector3().crossVectors(side, dir).normalize();
  for (let i = 0; i <= n; i++) {
    const k = i / n;
    const p = a.clone().lerp(b, k);
    if (i > 0 && i < n) {
      const env = Math.sin(Math.PI * k);
      p.addScaledVector(side, (Math.random() - 0.5) * 2 * amp * env);
      p.addScaledVector(up2, (Math.random() - 0.5) * 2 * amp * env);
    }
    pts.push(p);
  }
  return pts;
}
