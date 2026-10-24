import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { tweens, ease } from './tween.js';

export const VIEWS = {
  light: { name: 'Light side', key: '1', pos: [0, 7.4, 9.8], target: [0, 0, 0.7] },
  dark: { name: 'Dark side', key: '2', pos: [0, 7.4, -9.8], target: [0, 0, -0.7] },
  top: { name: 'Overhead', key: '3', pos: [0, 15.5, 0.01], target: [0, 0, 0] },
  wookiee: { name: 'Wookiee seat', key: '4', pos: [-10.6, 3.9, 2.6], target: [0, 0.4, 0] },
  droid: { name: 'Droid’s eye', key: '5', pos: [6.6, 1.5, 6.6], target: [0, 0.7, 0] },
  cinematic: { name: 'Cinematic', key: '6', pos: [8.5, 6.5, 8.5], target: [0, 0.3, 0] },
};

const tmpSph = new THREE.Spherical();

// does a piece standing at `o` (board plane) sit in the line of sight from `cam` to fighter `f`?
function blocks(cam, f, o) {
  const ax = f.x - cam.x, az = f.z - cam.z;
  const len2 = ax * ax + az * az;
  const t = ((o.x - cam.x) * ax + (o.z - cam.z) * az) / len2;
  if (t < 0.05 || t > 0.9) return false;
  const px = cam.x + ax * t - o.x, pz = cam.z + az * t - o.z;
  return px * px + pz * pz < 0.36 * 0.36;
}

export class CameraRig {
  constructor(camera, dom) {
    this.camera = camera;
    this.controls = new OrbitControls(camera, dom);
    const c = this.controls;
    c.enableDamping = true;
    c.dampingFactor = 0.08;
    c.minDistance = 3.2;
    c.maxDistance = 32;
    c.maxPolarAngle = Math.PI * 0.485;
    c.rotateSpeed = 0.7;
    c.zoomSpeed = 0.9;
    c.panSpeed = 0.8;
    c.screenSpacePanning = true;
    c.autoRotateSpeed = 0.55;
    this.current = 'light';
    this.fit = 1; // distance multiplier so the board fits narrow viewports
    this.cinematic = false;
    this.busy = false;
    this.userActive = false;
    c.addEventListener('start', () => { this.userActive = true; tweens.cancel('cam'); this.busy = false; });
    c.addEventListener('end', () => { this.userActive = false; });
    this.setView('light', false);
  }

  setFov(fov) { this.baseFov = fov; this.camera.fov = fov; this.camera.updateProjectionMatrix(); this.onFov?.(); }

  setView(name, animate = true, duration = 1.4) {
    const v = VIEWS[name];
    if (!v) return Promise.resolve();
    this.current = name;
    this.setCinematic(name === 'cinematic');
    const target = new THREE.Vector3(...v.target);
    const off = new THREE.Vector3(...v.pos).sub(target).multiplyScalar(this.fit);
    if (this.portrait && (name === 'light' || name === 'dark')) {
      // tall screens: look down more steeply so the near rank isn't wider than the screen
      const sph = new THREE.Spherical().setFromVector3(off);
      sph.phi = Math.min(sph.phi, 0.6);
      off.setFromSpherical(sph);
    }
    return this.flyTo(off.add(target), target, animate ? duration : 0);
  }

  // Keep the board framed: shift the projection away from the side panel and back off on narrow screens.
  setFraming(width, height, panelPx) {
    const usable = Math.max(240, width - panelPx);
    const aspect = usable / height;
    const prev = this.fit;
    // portrait screens: widen the lens instead of backing out of the room
    const base = this.baseFov || this.camera.fov;
    this.portrait = aspect < 1;
    this.camera.fov = aspect < 1 ? Math.min(80, base / Math.pow(aspect, 0.88)) : base;
    this.fit = THREE.MathUtils.clamp(1.42 / aspect, 1, aspect < 1 ? 1.35 : 2.3) * (45 / this.camera.fov) ** 0.85;
    if (panelPx > 0) this.camera.setViewOffset(width, height, panelPx / 2, 0, width, height);
    else this.camera.clearViewOffset();
    this.camera.updateProjectionMatrix();
    if (Math.abs(prev - this.fit) > 0.02 && !this.userActive && !this.busy) {
      const off = this.camera.position.clone().sub(this.controls.target).multiplyScalar(this.fit / prev);
      this.camera.position.copy(this.controls.target).add(off);
    }
  }

  setCinematic(on) {
    this.cinematic = on;
    this.controls.autoRotate = on;
  }

  // Fly along a spherical arc around the (moving) target so the board stays framed.
  flyTo(pos, target, duration = 1.2) {
    tweens.cancel('cam');
    const c = this.controls;
    if (duration <= 0) {
      c.target.copy(target);
      this.camera.position.copy(pos);
      c.update();
      return Promise.resolve();
    }
    const t0 = c.target.clone();
    const s0 = new THREE.Spherical().setFromVector3(this.camera.position.clone().sub(t0));
    const s1 = new THREE.Spherical().setFromVector3(pos.clone().sub(target));
    let dTheta = s1.theta - s0.theta;
    dTheta = Math.atan2(Math.sin(dTheta), Math.cos(dTheta));
    this.busy = true;
    return tweens.add({
      duration,
      tag: 'cam',
      ease: ease.inOutSine,
      update: (k) => {
        c.target.lerpVectors(t0, target, k);
        tmpSph.radius = s0.radius + (s1.radius - s0.radius) * k;
        tmpSph.phi = s0.phi + (s1.phi - s0.phi) * k;
        // lift the arc a little mid-flight when swinging around the table
        tmpSph.phi -= Math.sin(Math.PI * k) * Math.min(0.25, Math.abs(dTheta) * 0.12);
        tmpSph.theta = s0.theta + dTheta * k;
        this.camera.position.setFromSpherical(tmpSph).add(c.target);
      },
    }).then((r) => { this.busy = false; return r; });
  }

  // Brief dramatic close-up of a point (e.g. a capture), then return.
  async actionShot(point, side, hold = 0.9) {
    if (this.userActive || this.busy) return;
    const back = { pos: this.camera.position.clone(), target: this.controls.target.clone() };
    const wasAuto = this.controls.autoRotate;
    this.controls.autoRotate = false;
    const dir = back.pos.clone().sub(point).setY(0).normalize();
    if (!isFinite(dir.x)) dir.set(0, 0, side === 'w' ? 1 : -1);
    const side3 = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(1.4);
    const pos = point.clone().add(dir.multiplyScalar(3.0)).add(side3).setY(1.7);
    const target = point.clone().setY(0.55);
    await this.flyTo(pos, target, 0.7);
    await tweens.wait(hold);
    if (!this.userActive) await this.flyTo(back.pos, back.target, 0.9);
    this.controls.autoRotate = wasAuto;
  }

  // Side-on shot of a capture fight between attacker position `a` and victim `b`, held until `until` resolves.
  // Filmed across the line of attack (preferably from the victim's side, so the attacker faces the lens) so
  // neither fighter hides the other; of the candidate angles, the one with fewest other pieces in the way wins.
  async duelShot({ a, b, height = 1.2, until, obstacles = [] }) {
    if (this.userActive || this.busy) return;
    const back = { pos: this.camera.position.clone(), target: this.controls.target.clone() };
    const wasAuto = this.controls.autoRotate;
    this.controls.autoRotate = false;
    const mid = a.clone().lerp(b, 0.5).setY(0);
    const along = b.clone().sub(a).setY(0);
    const sep = along.length();
    if (sep < 1e-4) along.set(0, 0, 1); else along.normalize();
    const dist = THREE.MathUtils.clamp(1.3 + sep * 0.65 + height * 0.85, 2.3, 8.5);
    const target = mid.clone().setY(height * 0.5);
    const viewerSide = Math.sign(new THREE.Vector3(-along.z, 0, along.x).dot(back.pos.clone().sub(mid))) || 1;
    let best = null;
    for (const s of [viewerSide, -viewerSide]) {
      for (const tilt of [0.38, 0.75, -0.3]) {   // toward the victim's side first; toward the attacker last
        const view = new THREE.Vector3(-along.z * s, 0, along.x * s).multiplyScalar(Math.cos(tilt)).addScaledVector(along, Math.sin(tilt));
        const pos = target.clone().addScaledVector(view, dist * 0.94).setY(target.y + dist * 0.34);
        let score = (s === viewerSide ? 0 : 0.6) + (tilt < 0 ? 0.3 : tilt > 0.5 ? 0.15 : 0);
        for (const o of obstacles) for (const f of [a, b]) if (blocks(pos, f, o)) score += 1;
        if (!best || score < best.score) best = { score, pos };
      }
    }
    const pos = best.pos;
    const minD = this.controls.minDistance;
    this.controls.minDistance = Math.min(minD, dist * 0.9); // allow a tighter shot than free orbiting does
    await this.flyTo(pos, target, 0.65);
    await Promise.race([until, tweens.wait(10)]);
    await tweens.wait(0.2);
    if (!this.userActive) await this.flyTo(back.pos, back.target, 0.9);
    this.controls.minDistance = minD;
    this.controls.autoRotate = wasAuto;
  }

  update(dt, t) {
    if (this.cinematic && !this.userActive) {
      // slow breathing elevation while orbiting
      const off = this.camera.position.clone().sub(this.controls.target);
      tmpSph.setFromVector3(off);
      const goal = 0.95 + Math.sin(t * 0.07) * 0.22;
      tmpSph.phi += (goal - tmpSph.phi) * Math.min(1, dt * 0.3);
      this.camera.position.setFromSpherical(tmpSph).add(this.controls.target);
    }
    this.controls.update(dt);
  }
}
