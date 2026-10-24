import * as THREE from 'three';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { createHoloMaterial, createSolidMaterial, createRig, createRigDepthMaterial, materialUniforms } from './hologram.js';
import { squareToWorld, sqToFR } from './board.js';
import { tweens, ease } from './tween.js';
import { makeRingTexture } from './effects.js';
import { GLYPHS, variantFor } from '../game/roster.js';
import { BattleFX } from './battle-fx.js';
import { combatStyle, MELEE } from '../game/combat.js';
import { gaitFor } from '../game/gaits.js';

export const TEAM = { w: '#4fc3ff', b: '#ff5040' };
export const TARGET_HEIGHT = { k: 1.34, q: 1.24, b: 1.1, n: 1.0, r: 1.02, p: 0.74 };
const FORWARD_YAW = { w: Math.PI, b: 0 }; // models face +Z; light side looks toward -Z

let baseTex = null;
let beamMat = null;

const smooth = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
// a quick sink-and-recover just after a foot lands (u: progress through the next step)
const settle = (u) => (u < 0.35 ? Math.sin((Math.PI * u) / 0.35) : 0);
const _foot = new THREE.Vector3();
const _hip = new THREE.Vector3();
const _euler = new THREE.Euler(0, 0, 0, 'YXZ'); // the shader's gaitRot order: yaw, then pitch, then roll

// Where a figure's hip joints and ankles stand (model units, [left, right]), from its legs' own vertices: the middle
// of each upper thigh and of each lower shin. Cached on the asset.
function measureLegs(asset, r, h) {
  const key = `${r.hip}/${r.foot}/${r.legX}/${r.side}`;
  if (asset.legs?.key === key) return asset.legs;
  const acc = [[0, 0, 0, 0, 0], [0, 0, 0, 0, 0]]; // thigh |x|, thigh z, count, shin z, count
  for (const part of asset.parts) {
    if (part.glow) continue;
    const pos = part.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), y = pos.getY(i) / h, ax = Math.abs(x) / h;
      if (ax < r.side) continue;
      const a = acc[x > 0 ? 0 : 1];
      if (y > r.hip - 0.12 && y < r.hip - 0.04 && ax < r.legX) { a[0] += Math.abs(x); a[1] += pos.getZ(i); a[2]++; }
      else if (y > r.foot + 0.02 && y < r.foot + 0.07) { a[3] += pos.getZ(i); a[4]++; }
    }
  }
  const legs = { key, lx: [], hz: [], az: [] };
  for (const a of acc) {
    legs.lx.push(a[2] ? a[0] / a[2] : 0.08 * h);
    legs.hz.push(a[2] ? a[1] / a[2] : 0);
    legs.az.push(a[4] ? a[3] / a[4] : legs.hz.at(-1));
  }
  asset.legs = legs;
  return legs;
}

class PieceView {
  constructor(set, { type, color, square, modelId, asset }) {
    this.set = set;
    this.type = type;
    this.color = color;
    this.square = square;
    this.modelId = modelId;
    this.group = new THREE.Group();
    this.group.position.copy(squareToWorld(square));
    this.yaw = FORWARD_YAW[color];
    this.group.rotation.y = this.yaw;
    this.phase = Math.random();
    this.mats = [];
    this.highlight = 0;
    this.danger = 0;
    this.hover = 0;
    this.fidget = 0;
    this.lift = 0; // extra vertical offset driven by hop/lunge tweens
    this.swingYaw = 0; // battle body motion (model-local): twist, forward tilt, forward lunge
    this.swingTilt = 0;
    this.lunge = 0;
    this.pose = {}; // action-pose morph weights by name (windup, strike, ...), when the figure has them
    this.morphMeshes = [];
    // walking: the gait's pose in model axes (+Z forward), world units / radians — each foot's and the body's offset,
    // and the (pitch, roll, yaw) of the body above the hips and of the head above the neck
    this.rig = createRig();
    this.depthMats = null; // shadow casters for the solid style (body, rigid blades)
    // (pelvis: the hips' pitch, roll and yaw, under the torso's bodyRot; toes: extra ankle pitch, left and right;
    // clip: for a figure with a baked walk cycle, where it is in the cycle (0..1, the left foot swinging in the first
    // half) and how much of it shows)
    this.gaitPose = { footL: new THREE.Vector3(), footR: new THREE.Vector3(), bodyPos: new THREE.Vector3(), bodyRot: new THREE.Vector3(),
      pelvis: new THREE.Vector3(), headRot: new THREE.Vector3(), toes: new THREE.Vector3(), clip: new THREE.Vector3() };
    this.mixer = null; // a skinned figure's animation mixer and its walk cycle
    this.walkAction = null;
    this.moving = false;
    this.tremor = 0; // shaking from a heavy walker's footfall nearby

    // holo projector disc + faint beam
    if (!baseTex) baseTex = makeRingTexture(0.82, 0.3);
    const disc = new THREE.Mesh(
      new THREE.CircleGeometry(0.44, 40),
      new THREE.MeshBasicMaterial({ map: baseTex, color: new THREE.Color(TEAM[color]).multiplyScalar(1.3), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false }),
    );
    disc.rotation.x = -Math.PI / 2;
    disc.position.y = 0.008;
    disc.renderOrder = 1;
    this.disc = disc;
    this.group.add(disc);
    if (!beamMat) beamMat = makeBeamMaterial();
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.3, 0.32, 32, 1, true), beamMat.clone());
    beam.material.uniforms.uColor.value = new THREE.Color(TEAM[color]);
    beam.position.y = 0.16;
    beam.renderOrder = 1;
    this.beam = beam;
    this.group.add(beam);

    // hit target for picking
    const hit = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, TARGET_HEIGHT[type], 10), new THREE.MeshBasicMaterial({ visible: false }));
    hit.position.y = TARGET_HEIGHT[type] / 2;
    hit.userData.view = this;
    this.hit = hit;
    this.group.add(hit);

    this.model = new THREE.Group();
    this.group.add(this.model);
    this.setAsset(asset);

    this.glyph = makeGlyph(GLYPHS[color][type], TEAM[color]);
    this.glyph.position.y = TARGET_HEIGHT[type] + 0.32;
    this.group.add(this.glyph);
  }

  setAsset(asset) {
    this.asset = asset;
    for (const c of [...this.model.children]) this.model.remove(c);
    for (const m of this.mats) m.dispose();
    this.skeleton?.dispose();
    this.mats = [];
    this.pose = {};
    this.morphMeshes = [];
    const meta = asset.meta || {};
    const h = meta.height || 1;
    const s = (TARGET_HEIGHT[this.type] * (meta.scale_bias || 1)) / h;
    this.model.scale.setScalar(s);
    this.scale = s;
    this.gait = gaitFor(meta);
    this.h = h;
    // a figure with its own skeleton walks by its baked cycle, whose stride the walk then keeps to
    const walkClip = asset.clips?.walk && meta.walk;
    if (walkClip) this.gait = { ...this.gait, stride: meta.walk.stride };
    const r = walkClip ? null : this.gait.rig, U = this.rig;
    this.legs = r?.knees ? measureLegs(asset, r, h) : null;
    if (this.legs) {
      // jointed legs: hip, knee (half way down) and ankle; the waist a little above the hips
      U.uRigA.value.set(r.hip * h, r.neck * h, r.pz * h, r.side * h);
      U.uRigB.value.set(r.foot * h, ((r.hip + r.foot) / 2) * h, 0.04 * h, 1);
      U.uRigC.value.set((r.hip + 0.12) * h, r.legX * h, 0, 0);
      U.uLegZ.value.set(this.legs.hz[0], this.legs.az[0], this.legs.hz[1], this.legs.az[1]);
    } else if (r && r.hip > 0 && this.gait.legs > 0) {
      U.uRigA.value.set(r.hip * h, r.neck * h, r.pz * h, r.side * h);
      U.uRigB.value.set(r.foot * h, 9, 0.04 * h, 0);
      U.uRigC.value.set(r.hip * h, 9, 0, 0);
    } else {
      // no legs to step: everything moves together, rocking about the ground
      U.uRigA.value.set(-0.1 * h, (r?.neck ?? 9) * h, (r?.pz || 0) * h, 0.02 * h);
      U.uRigB.value.set(-0.2 * h, 9, 0.04 * h, 0);
      U.uRigC.value.set(-0.1 * h, 9, 0, 0);
    }
    const style = this.set.style;
    if (style === 'solid' && !this.depthMats) this.depthMats = [createRigDepthMaterial(this.rig), createRigDepthMaterial(this.rig, true)];
    // skinned: a copy of the figure's own scene (its skeleton and skinned meshes, in parts order) for this piece
    const root = asset.scene ? SkeletonUtils.clone(asset.scene) : null;
    const skinnedMeshes = [];
    root?.traverse((o) => { if (o.isMesh) skinnedMeshes.push(o); });
    this.skeleton = skinnedMeshes.find((m) => m.isSkinnedMesh)?.skeleton || null;
    if (root) this.model.add(root);
    this.mixer = root && walkClip ? new THREE.AnimationMixer(root) : null;
    this.walkAction = this.mixer ? this.mixer.clipAction(asset.clips.walk) : null;
    if (this.walkAction) {
      this.walkAction.play();
      this.walkAction.weight = 0;
      const times = asset.clips.walk.tracks[0].times;
      this.walkSpan = [times[0], times[times.length - 1]];
    }
    asset.parts.forEach((part, pi) => {
      const make = style === 'solid' ? createSolidMaterial : createHoloMaterial;
      const mat = make({ team: TEAM[this.color], glow: part.glow, phase: this.phase, map: part.map, hasColor: part.hasColor !== false, autoGlow: part.autoGlow, rig: this.rig });
      const u = materialUniforms(mat);
      u.uScale.value = s;
      const mesh = root ? skinnedMeshes[pi] : new THREE.Mesh(part.geometry, mat);
      if (root) { mesh.material = mat; mesh.frustumCulled = false; }
      mesh.castShadow = style === 'solid';
      if (mesh.castShadow) mesh.customDepthMaterial = this.depthMats[part.glow ? 1 : 0];
      mesh.renderOrder = 4;
      if (mesh.morphTargetInfluences) this.morphMeshes.push(mesh);
      mesh.userData.partName = part.name || '';
      if (!root) this.model.add(mesh);
      this.mats.push(mat);
    });
    this.applyUniforms();
  }

  uniforms() { return this.mats.map(materialUniforms); }
  hasPose(name) { return this.morphMeshes.some((m) => name in m.morphTargetDictionary); }
  setPose(name, w) {
    this.pose[name] = w;
    for (const m of this.morphMeshes) {
      const i = m.morphTargetDictionary[name];
      if (i !== undefined) m.morphTargetInfluences[i] = w;
    }
  }
  clearPose() { for (const name of Object.keys(this.pose)) this.setPose(name, 0); }
  clearGait() { for (const k of Object.keys(this.gaitPose)) this.gaitPose[k].set(0, 0, 0); }
  // push the gait pose (plus the idle fidget and any tremor) into the shared rig uniforms
  applyGait(fidget) {
    const P = this.gaitPose, R = this.rig, inv = 1 / this.scale;
    const legs = this.gait.legs;
    R.uBodyPos.value.copy(P.bodyPos);
    if (this.tremor > 0) R.uBodyPos.value.addScaledVector(_foot.random().subScalar(0.5), this.tremor * 0.02);
    R.uBodyPos.value.multiplyScalar(inv);
    // a robe or cape (legs < 1) only partly follows its feet
    R.uFootL.value.copy(_foot.copy(P.footL).sub(P.bodyPos).multiplyScalar(legs).add(P.bodyPos)).multiplyScalar(inv);
    R.uFootR.value.copy(_foot.copy(P.footR).sub(P.bodyPos).multiplyScalar(legs).add(P.bodyPos)).multiplyScalar(inv);
    R.uPelvis.value.copy(P.pelvis);
    R.uBodyRot.value.copy(P.bodyRot);
    R.uHeadRot.value.copy(P.headRot);
    if (this.gait.idle === 'head') R.uHeadRot.value.z += fidget;
    else if (this.gait.idle === 'body') R.uBodyRot.value.z += fidget;
    if (this.legs) { this._legIK(0, R.uFootL.value, P.toes.x, R.uLegL.value, R.uHipL.value); this._legIK(1, R.uFootR.value, P.toes.y, R.uLegR.value, R.uHipR.value); }
    if (this.walkAction) {
      const [t0, t1] = this.walkSpan;
      const c = ((P.clip.x % 1) + 1) % 1;
      this.walkAction.weight = P.clip.y;
      this.walkAction.time = t0 + c * (t1 - t0);
      this.mixer.update(0);
    }
  }

  // Jointed legs: bend hip, knee and ankle so the ankle reaches its foot's offset from where the pelvis has carried
  // the hip joint (thigh and shin are each half the rest leg). A foot out of reach rises onto its toes behind, or its
  // heel in front; the ankle otherwise keeps the sole flat. Writes the joint pitches and the hip joint's move.
  _legIK(i, foot, toe, out, hipMove) {
    const R = this.rig, L = this.legs, h = this.h;
    const hipY = R.uRigA.value.x, ankleY = R.uRigB.value.x, pz = R.uRigA.value.z;
    const hz = L.hz[i], az = L.az[i];
    const pel = R.uPelvis.value;
    _hip.set(i ? -L.lx[i] : L.lx[i], 0, hz - pz).applyEuler(_euler.set(pel.x, pel.z, pel.y));
    _hip.y += hipY; _hip.z += pz;
    _hip.add(R.uBodyPos.value);
    hipMove.set(_hip.x - (i ? -L.lx[i] : L.lx[i]), _hip.y - hipY, _hip.z - hz);
    let vy = ankleY + foot.y - _hip.y, vz = az + foot.z - _hip.z;
    const ry = ankleY - hipY, rz = az - hz;
    const len = Math.hypot(ry, rz), rho = Math.atan2(rz, -ry), reach = len * 0.995;
    let d = Math.hypot(vy, vz);
    if (d > reach) {
      const z = Math.max(-0.97 * reach, Math.min(0.97 * reach, vz));
      const y = -Math.sqrt(reach * reach - z * z);
      const lift = y - vy;
      toe += z < 0 ? Math.asin(Math.min(0.85, lift / (0.12 * h))) : -Math.min(0.4, lift / (0.06 * h));
      vy = y; vz = z; d = reach;
    }
    const beta = Math.atan2(vz, -vy), alpha = Math.acos(Math.min(1, d / len));
    out.set(rho - (beta + alpha), 2 * alpha, beta - alpha - rho + toe);
  }
  setDissolve(v) { for (const u of this.uniforms()) u.uDissolve.value = v; this.disc.material.opacity = 1 - v; this.beam.material.uniforms.uFade.value = 1 - v; }
  applyUniforms() {
    this.disc.material.color.set(TEAM[this.color]).multiplyScalar(1.3 + this.highlight * 2.2 + this.hover * 0.8);
    for (const u of this.uniforms()) {
      u.uHighlight.value = Math.max(this.highlight, this.hover * 0.45);
      u.uDanger.value = this.danger;
      u.uBreath.value = this.set.idle ? 1 : 0;
    }
  }

  dispose() {
    this.group.parent?.remove(this.group);
    for (const m of this.mats) m.dispose();
    this.skeleton?.dispose();
    this.depthMats?.forEach((m) => m.dispose());
    this.disc.geometry.dispose(); this.disc.material.dispose();
    this.beam.geometry.dispose(); this.beam.material.dispose();
    this.hit.geometry.dispose();
    this.glyph.material.map.dispose(); this.glyph.material.dispose();
  }
}

function makeBeamMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: { uColor: { value: new THREE.Color() }, uTime: { value: 0 }, uFade: { value: 1 } },
    vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor; uniform float uFade; varying vec2 vUv;
      void main(){ float a = pow(clamp(1.0 - vUv.y, 0.0, 1.0), 2.2) * 0.22 * uFade; gl_FragColor = vec4(uColor * 1.4, a); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
  });
}

function makeGlyph(char, color) {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  g.font = '96px "Segoe UI Symbol", "Apple Symbols", "DejaVu Sans", serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.shadowColor = color; g.shadowBlur = 16;
  g.fillStyle = color; g.fillText(char, 64, 70);
  g.shadowBlur = 0; g.fillStyle = '#ffffff'; g.globalAlpha = 0.85; g.fillText(char, 64, 70);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, depthTest: false, toneMapped: false }));
  s.scale.setScalar(0.42);
  s.renderOrder = 10;
  return s;
}

export class PieceSet {
  constructor(scene, library, effects) {
    this.scene = scene;
    this.library = library;
    this.effects = effects;
    this.group = new THREE.Group();
    this.group.name = 'pieces';
    scene.add(this.group);
    this.views = new Map(); // square -> PieceView
    this.graveyard = [];
    this.style = 'holo';
    this.idle = true;
    this.speed = 1;
    this.showSymbols = false;
    this.showBases = true;
    this.roster = null;
    this.battles = true;
    this.fx = new BattleFX(scene);
    this.sfx = null; // (name) => play a sound; set by the app
  }

  modelIdFor(type, color, file) {
    const side = color === 'w' ? 'light' : 'dark';
    const slot = this.roster?.[side]?.[type];
    return this.library.resolve(variantFor(slot, file), type, color);
  }

  async _assetFor(type, color, file) {
    const id = this.modelIdFor(type, color, file);
    return { id, asset: await this.library.load(id) };
  }

  async preload(roster) {
    this.roster = roster;
    const jobs = [];
    for (const color of ['w', 'b']) for (const type of ['k', 'q', 'r', 'b', 'n', 'p']) for (const file of [0, 7]) jobs.push(this._assetFor(type, color, file));
    await Promise.all(jobs);
  }

  async createView(type, color, square, originFile = null) {
    const [f] = sqToFR(square);
    const { id, asset } = await this._assetFor(type, color, originFile ?? f);
    const v = new PieceView(this, { type, color, square, modelId: id, asset });
    v.originFile = originFile ?? f;
    v.glyph.visible = this.showSymbols;
    v.disc.visible = v.beam.visible = this.showBases;
    this.group.add(v.group);
    return v;
  }

  // Swap to a new roster in place (keeps positions).
  async setRoster(roster) {
    this.roster = roster;
    await this.preload(roster);
    for (const v of this.allViews()) {
      const { id, asset } = await this._assetFor(v.type, v.color, v.originFile);
      if (id !== v.modelId) { v.modelId = id; v.setAsset(asset); }
    }
  }

  setStyle(style) {
    this.style = style;
    for (const v of this.allViews()) v.setAsset(v.asset);
  }

  setShowSymbols(on) { this.showSymbols = on; for (const v of this.allViews()) v.glyph.visible = on; }
  setShowBases(on) { this.showBases = on; for (const v of this.allViews()) { v.disc.visible = on; v.beam.visible = on; } }
  setIdle(on) { this.idle = on; for (const v of this.allViews()) v.applyUniforms(); }

  allViews() { return [...this.views.values()]; }
  at(sq) { return this.views.get(sq) || null; }

  clear() {
    for (const v of this.allViews()) v.dispose();
    for (const v of this.graveyard) v.dispose();
    this.views.clear();
    this.graveyard = [];
  }

  // Bring the visual state in line with an engine position. Keeps matching views, moves/adds/removes the rest.
  async sync(pieces, { animate = true } = {}) {
    const want = new Map(pieces.map((p) => [p.square, p]));
    const keep = new Map();
    const loose = [];
    for (const [sq, v] of this.views) {
      const w = want.get(sq);
      if (w && w.type === v.type && w.color === v.color) keep.set(sq, v);
      else loose.push(v);
    }
    const missing = pieces.filter((p) => !keep.has(p.square));
    const pool = [...loose, ...this.graveyard.slice().reverse()];
    const used = new Set();
    const moves = [];
    const created = [];
    for (const p of missing) {
      let best = null, bestD = Infinity;
      for (const v of pool) {
        if (used.has(v) || v.type !== p.type || v.color !== p.color) continue;
        const d = v.group.position.distanceTo(squareToWorld(p.square)) + (this.graveyard.includes(v) ? 2 : 0);
        if (d < bestD) { bestD = d; best = v; }
      }
      if (best) { used.add(best); moves.push([best, p.square]); }
      else created.push(p);
    }
    const removed = loose.filter((v) => !used.has(v));
    this.views = new Map(keep);
    const jobs = [];
    for (const [v, sq] of moves) {
      const fromGrave = this.graveyard.includes(v);
      if (fromGrave) {
        this.graveyard = this.graveyard.filter((g) => g !== v);
        v.model.rotation.set(0, 0, 0);
        v.model.position.set(0, 0, 0);
        v.swingYaw = v.swingTilt = v.lunge = v.lift = 0;
        v.clearPose();
        v.clearGait();
        v.danger = 0;
        v.applyUniforms();
        v.group.position.copy(squareToWorld(sq));
        v.group.visible = true;
        v.square = sq;
        jobs.push(this._materialize(v, animate));
      } else {
        v.square = sq;
        jobs.push(animate ? this._glide(v, sq, 0.45) : Promise.resolve(v.group.position.copy(squareToWorld(sq))));
      }
      v.yaw = FORWARD_YAW[v.color];
      v.group.rotation.y = v.yaw;
      this.views.set(sq, v);
    }
    for (const v of removed) jobs.push(this._derez(v, animate, true));
    for (const p of created) {
      jobs.push(this.createView(p.type, p.color, p.square).then((v) => {
        this.views.set(p.square, v);
        return this._materialize(v, animate);
      }));
    }
    await Promise.all(jobs);
  }

  async _materialize(v, animate) {
    if (!animate) { v.setDissolve(0); return; }
    v.setDissolve(1);
    await tweens.add({ duration: 0.6 / this.speed, update: (k) => v.setDissolve(1 - k), ease: ease.out });
  }

  async _derez(v, animate, dispose) {
    if (animate) {
      await tweens.add({ duration: 0.55 / this.speed, update: (k) => v.setDissolve(k), ease: ease.in });
    }
    if (dispose) v.dispose();
    else { v.group.visible = false; this.graveyard.push(v); }
  }

  // Turn on the spot to face `yaw`, in the figure's own way: legged figures step round, and one with a headLead (the
  // AT-ST, R2's dome) swings its head round first and the body follows, the head holding its aim.
  async _turn(v, yaw, duration = 0.2) {
    const g = v.gait, P = v.gaitPose, h = this._height(v);
    const from = v.group.rotation.y;
    let d = yaw - from;
    d = Math.atan2(Math.sin(d), Math.cos(d));
    if (Math.abs(d) < 0.01) return;
    v.moving = true;
    const stepping = g.turnStep && g.rig?.hip > 0 && g.legs > 0;
    let T = duration * (0.4 + Math.abs(d) / Math.PI);
    if (stepping) T = Math.max(T, Math.abs(d) * g.step * 0.8); // about a step per 50 degrees
    // the head gets a head start: it swings round over `th`, and the body sets off part way through
    const look = g.headLead ? Math.min(g.headLead, Math.abs(d)) : 0;
    const th = look ? 0.2 + look * 0.25 : 0;
    const lag = th * 0.6;
    if (look) T = Math.max(T, Math.abs(d) * 0.3);
    const m = stepping ? Math.max(2, Math.round(Math.abs(d) / 0.9)) : 0;
    const lead = d > 0 ? 1 : -1; // the foot on the side it turns toward goes first (+1 = left)
    let landed = 0;
    await tweens.add({ duration: this._t(lag + T), ease: ease.linear, update: (_k, raw) => {
      const time = raw * (lag + T);
      const body = raw >= 1 ? 1 : Math.max(0, (time - lag) / T);
      const k = ease.inOut(body);
      v.group.rotation.y = from + d * k;
      // the head aims for the new heading, no further round from the body than headLead
      if (look) P.headRot.z = raw >= 1 ? 0 : Math.max(-look, Math.min(look, d * smooth(time / th) - d * k));
      if (!m) return;
      const tau = body * m, i = Math.min(m - 1, Math.floor(tau)), u = tau - i;
      const side = i % 2 ? -lead : lead;
      if (v.walkAction) {
        // step round on the spot with the baked cycle (lightly)
        P.clip.set((tau + 0.5 + (lead > 0 ? 0 : 1)) / 2, raw < 1 ? 0.8 * Math.sin(Math.PI * body) : 0, 0);
        if (Math.floor(tau) > landed) { landed = Math.floor(tau); this._footfall(v, side, 0.6); }
        return;
      }
      const lift = body > 0 && body < 1 ? g.lift * 0.7 * h * Math.sin(Math.PI * u) : 0;
      (side > 0 ? P.footL : P.footR).set(0, lift, 0);
      (side > 0 ? P.footR : P.footL).set(0, 0, 0);
      P.bodyPos.set(0, i > 0 && body < 1 ? -g.dip * h * settle(u) : 0, 0);
      if (Math.floor(tau) > landed) { landed = Math.floor(tau); this._footfall(v, side, 0.6); }
    } });
    v.moving = false;
  }

  // Walk (or roll, float, hop) to a world position in the figure's gait. n strides take n + 1 steps — the first and
  // last are half steps, so the feet start and finish together — and each foot stays planted while the body passes
  // over it, whatever the pace. onProgress gets the walk's progress, 0..1.
  _walk(v, to, { onProgress } = {}) {
    const g = v.gait, P = v.gaitPose, h = this._height(v);
    const from = v.group.position.clone().setY(0);
    const dest = to.clone().setY(0);
    const dist = from.distanceTo(dest);
    if (dist < 1e-3) { v.group.position.copy(dest); return Promise.resolve(); }
    const hop = g.hop > 0;
    const extra = hop ? 0 : 1; // n strides take n + 1 steps, or n hops
    let n = Math.max(1, Math.round(dist / (g.stride * h)));
    let step = g.step;
    if ((n + extra) * step > g.maxTime) {
      // a long way: strides up to a third longer (not a baked cycle's: its feet would slide), then quicker steps
      if (!v.walkAction) n = Math.max(1, Math.min(n, Math.max(Math.ceil(dist / (g.stride * h * 1.33)), Math.floor(g.maxTime / step) - extra)));
      step = Math.min(step, g.maxTime / (n + extra));
    }
    const steps = n + extra;
    const stepping = !g.roll && !hop;
    const lead = Math.random() < 0.5 ? 1 : -1; // which foot steps off first (+1 = left)
    const plant = (j) => (dist * Math.min(Math.max(j, 0), n)) / n;          // where the j-th footfall lands
    const edge = (j) => (j <= 0 ? 0 : j > n ? dist : (dist * (2 * j - 1)) / (2 * n)); // the body, at the end of step j
    let landed = 0;
    v.moving = true;
    return tweens.add({ duration: this._t(steps * step), ease: ease.linear, update: (_k, raw) => {
      const tau = raw * steps;
      const i = Math.min(steps - 1, Math.floor(tau));
      const u = tau - i;
      // how far along the body is: rolling and floating glide evenly; steps ease in on the first, out on the last,
      // and a lurching gait stops dead at every footfall
      let b;
      if (hop) b = (dist * (i + smooth(u))) / n;
      else if (!stepping) b = dist * ease.inOut(raw);
      else {
        const lin = i === 0 ? u * u : i === steps - 1 ? 1 - (1 - u) * (1 - u) : u;
        b = edge(i) + (edge(i + 1) - edge(i)) * (lin + (smooth(u) - lin) * g.lurch);
      }
      v.group.position.lerpVectors(from, dest, b / dist);
      const env = smooth(Math.min(tau, steps - tau));          // ramps in over the first step, out over the last
      const cruise = smooth(Math.min(tau, steps - tau) / 0.8);
      const j = i + 1; // the footfall this step ends on
      if (v.walkAction) {
        // the baked cycle, as far through as the body has come: it starts half way through the first swing, with the
        // feet together, and fades in over that half step and out over the last
        const sp = (b * n) / dist + 0.5;
        P.clip.set((sp + (lead > 0 ? 0 : 1)) / 2, smooth(2 * Math.min(sp - 0.5, n + 0.5 - sp)), 0);
      } else this._gaitPose(v, { tau, i, u, lead, env, cruise, b, back: plant(j - 2), ahead: plant(j), planted: plant(j - 1) });
      if (g.spin) P.bodyRot.z += g.spin * smooth(raw);
      if (raw >= 1) { v.clearGait(); v.moving = false; }
      if (stepping || hop) {
        const fell = Math.floor(tau + 1e-6);
        if (fell > landed) { landed = fell; this._footfall(v, (fell - 1) % 2 ? -lead : lead, hop || fell === steps ? 1.2 : 1); }
      }
      onProgress?.(raw);
    } });
  }

  // The gait's pose at one moment of a walk: tau counts steps (u: progress through step i), env and cruise fade the
  // motion in and out, lead is the foot that stepped off first (+1 = left) and b how far the body has come. A stepping
  // gait's swinging foot goes from `back` to `ahead` while the other stays `planted` (distances along the way), so
  // each foot keeps still on the ground as the body passes over it.
  _gaitPose(v, { tau, i, u, lead, env, cruise, b = 0, back = 0, ahead = 0, planted = 0 }) {
    const g = v.gait, P = v.gaitPose, h = this._height(v);
    const wave = Math.sin(Math.PI * tau) * env * lead;        // + over the right foot while the left one swings
    const reach = Math.sin(Math.PI * (tau - 0.5)) * env * lead; // + as the left foot lands in front
    const land = i > 0 ? settle(u) : 0;
    P.bodyPos.set(-wave * g.shift * h, 0, 0);
    P.bodyRot.set(g.lean * cruise + g.nod * land, wave * g.sway, reach * g.twist + wave * g.wiggle);
    P.pelvis.set(0, 0, 0);
    P.toes.set(0, 0, 0);
    if (v.legs) {
      // the hips: the swinging leg's side drops and turns forward with it, the torso keeping its own sway and twist
      P.pelvis.set(0, -wave * g.hipDrop, -reach * g.hipTwist);
      P.bodyRot.y += wave * g.hipDrop;
      P.bodyRot.z += reach * g.hipTwist;
    }
    if (g.hop) {
      P.bodyPos.y = g.hop * h * Math.sin(Math.PI * u) - 0.03 * h * land;
      P.bodyRot.x += 0.15 * Math.sin(Math.PI * 2 * u) * env;
      P.footL.copy(P.bodyPos); P.footR.copy(P.bodyPos);
      return;
    }
    if (g.roll) {
      P.bodyPos.y = g.hover * h * cruise + g.bob * h * Math.sin(Math.PI * u) ** 2;
      P.footL.copy(P.bodyPos); P.footR.copy(P.bodyPos);
      return;
    }
    P.bodyPos.y = g.bob * h * Math.sin(Math.PI * u) ** 2 - g.dip * h * land - g.crouch * h * cruise;
    const swing = i % 2 ? -lead : lead;
    // a jointed leg lifts its foot early in the swing (the knee bending as it leaves) and lets the toes hang
    const lift = v.legs ? Math.sin(Math.PI * u ** 0.7) : Math.sin(Math.PI * u);
    (swing > 0 ? P.footL : P.footR).set(0, g.lift * h * lift, back + (ahead - back) * smooth(u) - b);
    (swing > 0 ? P.footR : P.footL).set(0, 0, planted - b);
    if (v.legs) P.toes[swing > 0 ? 'x' : 'y'] = 0.3 * Math.sin(Math.PI * u);
    P.headRot.x = g.headNod * Math.sin(Math.PI * u) ** 2 * env;
  }

  // Walk on the spot until going() turns false (the Holo-Archive): the gait's steady stride, as in the middle of a
  // walk, with the feet sliding back under a body that stays put.
  async walkInPlace(v, going) {
    const g = v.gait, P = v.gaitPose, s = g.stride * this._height(v);
    const lead = 1;
    let landed = 0;
    v.moving = true;
    for (let k = 0; going(); k += 2) {
      await tweens.add({ duration: this._t(2 * g.step), ease: ease.linear, update: (_k, raw) => {
        const tau = k + 2 * raw, i = Math.min(k + 1, Math.floor(tau)), u = tau - i;
        const f = g.hop ? smooth(u) : u + (smooth(u) - u) * g.lurch;
        if (v.walkAction) P.clip.set((i + f + 0.5) / 2, smooth(tau), 0);
        else this._gaitPose(v, { tau, i, u, lead, env: smooth(tau), cruise: smooth(tau / 0.8), b: (i - 0.5 + f) * s, back: (i - 1) * s, ahead: (i + 1) * s, planted: i * s });
        if (g.spin) P.bodyRot.z += (g.spin * tau) / 8; // one turn every 8 steps
        const fell = Math.floor(tau + 1e-6);
        if (fell > landed) { landed = fell; this._footfall(v, (fell - 1) % 2 ? -lead : lead); }
      } });
    }
    v.clearGait();
    v.moving = false;
  }

  // A knight's jump, in character: crouch, spring, an arc through the air (tucked, pitched, maybe spinning), a landing
  // that squashes the legs.
  _leap(v, to, { arc = 0.85, duration = 1, onProgress } = {}) {
    const L = v.gait.leap, P = v.gaitPose, h = this._height(v);
    const from = v.group.position.clone().setY(0);
    const dest = to.clone().setY(0);
    const c = 0.2, l = 0.18; // shares of the time spent crouching and landing
    let down = false;
    v.moving = true;
    return tweens.add({ duration: this._t(duration), ease: ease.linear, update: (_k, raw) => {
      const air = Math.min(1, Math.max(0, (raw - c) / (1 - c - l)));
      v.group.position.lerpVectors(from, dest, ease.inOut(air));
      const crouch = raw < c ? smooth(raw / c) : Math.max(0, 1 - (raw - c) / 0.06); // springs up out of the crouch
      const squash = raw > 1 - l ? Math.sin((Math.PI * (raw - (1 - l))) / l) : 0;
      const y = Math.sin(Math.PI * air) * arc - (L.crouch * crouch + L.land * squash) * h;
      P.bodyPos.set(0, y, 0);
      P.bodyRot.set(0.12 * crouch + L.pitch * Math.sin(Math.PI * air) + 0.08 * squash, 0, L.spin * smooth(air));
      const tuck = L.tuck * h * Math.sin(Math.PI * air);
      const flail = L.spin ? Math.sin(air * Math.PI * 6) * 0.08 * h * Math.sin(Math.PI * air) : 0; // legs flapping
      P.footL.set(0, Math.sin(Math.PI * air) * arc + tuck, flail);
      P.footR.set(0, Math.sin(Math.PI * air) * arc + tuck, -flail);
      if (v.walkAction) P.clip.set(0.4, Math.sin(Math.PI * air), 0);   // a baked cycle's stride, mid-air
      if (!down && air >= 1) { down = true; this._footfall(v, 0, 1.3); }
      if (raw >= 1) { v.clearGait(); v.moving = false; }
      onProgress?.(raw);
    } });
  }

  // A foot coming down (side: +1 left, -1 right, 0 both): heavy walkers raise dust, shake the figures nearby, thud.
  _footfall(v, side, weight = 1) {
    const g = v.gait;
    if (!g.stomp && !g.sound) return;
    const yaw = v.group.rotation.y;
    const w = (g.rig?.side ? 0.18 : 0.1) * this._height(v) * side;
    const at = v.group.position.clone().add(new THREE.Vector3(Math.cos(yaw) * w, 0.02, -Math.sin(yaw) * w));
    const k = g.stomp * weight;
    if (k > 0) {
      this.effects?.burst(at, TEAM[v.color], Math.round(4 + 14 * k), { speed: 0.5 + 0.5 * k, up: 0.35, spread: 0.06, life: 0.45, size: 0.035 });
      if (k >= 0.4) this.effects?.ripple(at, TEAM[v.color], { radius: 0.22 + 0.25 * k, duration: 0.45 });
      for (const o of this.views.values()) {
        if (o === v) continue;
        const d = o.group.position.distanceTo(v.group.position);
        if (d < 2.2) o.tremor = Math.max(o.tremor, k * 0.8 * (1 - d / 2.2));
      }
    }
    if (g.sound) this._snd('step', g.sound, Math.min(1, weight));
  }

  _glide(v, sq, duration, { arc = 0, hop = true, onProgress } = {}) {
    const from = v.group.position.clone();
    const to = squareToWorld(sq);
    const dist = from.distanceTo(to);
    const steps = Math.max(1, Math.round(dist * 1.6));
    return tweens.add({
      duration: duration / this.speed,
      ease: ease.inOut,
      update: (k, raw) => {
        v.group.position.lerpVectors(from, to, k);
        let y = 0;
        if (arc > 0) y = Math.sin(Math.PI * k) * arc;
        else if (hop) y = Math.abs(Math.sin(Math.PI * k * steps)) * 0.06;
        v.group.position.y = y;
        onProgress?.(raw);
      },
    });
  }

  selectFx(sq) {
    const v = this.at(sq);
    if (!v) return;
    tweens.add({ duration: 0.32 / this.speed, ease: ease.linear, update: (k) => { v.lift = Math.sin(Math.PI * k) * 0.12; } });
  }

  setSelected(sq) {
    for (const v of this.allViews()) v.highlight = v.square === sq ? 1 : 0;
    for (const v of this.allViews()) v.applyUniforms();
  }

  setHover(sq) {
    for (const v of this.allViews()) v.hover = v.square === sq ? 1 : 0;
    for (const v of this.allViews()) v.applyUniforms();
  }

  setCheck(sq) {
    for (const v of this.allViews()) { v.danger = v.square === sq ? 1 : 0; v.applyUniforms(); }
  }

  // Animate an engine Move object. Returns when the board is settled.
  async animateMove(move, { onImpact, onBattleStart } = {}) {
    const v = this.views.get(move.from);
    if (!v) return;
    const capSq = move.captured ? (move.captureSquare || move.to) : null;
    const victim = capSq ? this.views.get(capSq) : null;
    this.views.delete(move.from);
    if (capSq) this.views.delete(capSq);
    v.square = move.to;
    this.views.set(move.to, v);

    const target = squareToWorld(move.to);
    const dir = target.clone().sub(v.group.position);
    const yaw = Math.atan2(dir.x, dir.z);
    const jobs = [];

    // castling rook moves alongside the king
    if (move.flags?.castle && move.rookFrom) {
      const rook = this.views.get(move.rookFrom);
      if (rook) {
        this.views.delete(move.rookFrom);
        rook.square = move.rookTo;
        this.views.set(move.rookTo, rook);
        const rd = squareToWorld(move.rookTo).sub(rook.group.position);
        jobs.push((async () => {
          await tweens.wait(0.15 / this.speed);
          await this._turn(rook, Math.atan2(rd.x, rd.z));
          await this._walk(rook, squareToWorld(move.rookTo));
          await this._turn(rook, FORWARD_YAW[rook.color], 0.3);
        })());
      }
    }

    const isKnight = v.type === 'n';
    const dist = dir.length();
    const dur = Math.min(1.35, 0.42 + dist * 0.13) * (isKnight ? 1.1 : 1);
    const finish = async () => {
      this.effects?.ripple(target, TEAM[v.color]);
      if (move.promotion) {
        await this._derez(v, true, true);
        const nv = await this.createView(move.promotion, v.color, move.to, v.originFile);
        this.views.set(move.to, nv);
        this.effects?.burst(target, TEAM[v.color], 140, { up: 2.2 });
        await this._materialize(nv, true);
      } else {
        await this._turn(v, FORWARD_YAW[v.color], 0.35);
      }
    };

    if (victim && this.battles) {
      jobs.push((async () => {
        await this._battle(v, victim, { onBattleStart, onImpact, move, isKnight });
        // take the square
        const left = squareToWorld(move.to).sub(v.group.position).length();
        if (left > 0.05) {
          await this._turn(v, Math.atan2(target.x - v.group.position.x, target.z - v.group.position.z), 0.15);
          await this._walk(v, target);
        }
        await finish();
      })());
      await Promise.all(jobs);
      return;
    }

    let impacted = false;
    const impact = () => {
      if (impacted) return;
      impacted = true;
      if (victim) {
        victim.danger = 1; victim.applyUniforms();
        const pos = victim.group.position.clone();
        this.effects?.burst(pos, TEAM[victim.color], 110);
        this.effects?.burst(pos, '#ffffff', 30, { speed: 3, life: 0.5, size: 0.04 });
        onImpact?.(move, pos);
        jobs.push(this._derez(victim, true, false));
      }
    };
    jobs.push((async () => {
      await this._turn(v, yaw, 0.22);
      const onProgress = (raw) => { if (victim && raw > 0.62) impact(); };
      await (isKnight ? this._leap(v, target, { arc: 0.85, duration: dur * 1.2, onProgress }) : this._walk(v, target, { onProgress }));
      impact();
      if (victim) {
        // victory lunge
        await tweens.add({ duration: 0.22 / this.speed, ease: ease.linear, update: (k) => { v.lift = Math.sin(Math.PI * k) * 0.1; } });
      }
      await finish();
    })());
    await Promise.all(jobs);
  }

  // ------------------------------------------------------------------ battles
  _height(v) { return (v.asset.meta?.height || 1) * v.scale; }
  _style(v) { return combatStyle(v.asset.meta || {}, v.asset.parts?.some((p) => p.glow)); }
  _t(sec) { return sec / this.speed; }
  _snd(name, ...args) { try { this.sfx?.(name, ...args); } catch { /* audio optional */ } }

  _hitFlash(victim, strength = 1) {
    victim.danger = Math.max(victim.danger, strength);
    victim.applyUniforms();
    tweens.add({ duration: this._t(0.35), update: (k) => { victim.danger = strength * (1 - k); victim.applyUniforms(); } });
  }

  _jolt(victim, dir, amount = 0.08) {
    const base = victim.group.position.clone();
    return tweens.add({ duration: this._t(0.22), ease: ease.out, update: (k) => {
      const s = Math.sin(Math.PI * k) * amount;
      victim.group.position.set(base.x + dir.x * s, base.y, base.z + dir.z * s);
      victim.model.rotation.x = -Math.sin(Math.PI * k) * amount * 2.5;
    } });
  }

  async _battle(v, victim, { onBattleStart, onImpact, move, isKnight }) {
    this.fx.speed = this.speed;
    const style = this._style(v);
    let type = style.type;
    if (style.alt === 'choke' && Math.random() < 0.45 && !['atst', 'deathstar'].includes(victim.modelId)) type = 'choke';
    const vp = victim.group.position.clone();
    const dir = vp.clone().sub(v.group.position).setY(0);
    const dist = dir.length();
    dir.normalize();
    const faceA = Math.atan2(dir.x, dir.z);
    // melee fighters close the distance; ranged attackers advance only if very far away
    let stand = null;
    if (MELEE.has(type)) stand = vp.clone().addScaledVector(dir, -({ bite: 0.62, punch: 0.7 }[type] || 0.78));
    else if (dist > 3.6) stand = vp.clone().addScaledVector(dir, -3.0);
    let endBattle;
    const over = new Promise((r) => { endBattle = r; });
    onBattleStart?.(move, {
      a: (stand || v.group.position).clone(), b: vp.clone(), type,
      height: Math.max(this._height(v), this._height(victim)), until: over,
      obstacles: [...this.views.values()].filter((o) => o !== v && o !== victim).map((o) => o.group.position.clone()),
    });
    await Promise.all([this._turn(v, faceA, 0.2), this._turn(victim, faceA + Math.PI, 0.25)]);
    if (stand && stand.distanceTo(v.group.position) > 0.08) {
      const flip = !!style.acrobat;
      if (flip) this._snd('saberSwing');
      await this._glideTo(v, stand, Math.min(1.1, 0.3 + stand.distanceTo(v.group.position) * 0.16) * (flip ? 1.25 : 1),
        { arc: flip ? 0.6 : isKnight ? 0.85 : 0, flip: flip ? this._height(v) * 0.5 : 0 });
    }
    const victimSaber = this._style(victim).type === 'saber';
    const kill = (impactPos) => {
      onImpact?.(move, impactPos || victim.group.position.clone());
    };
    switch (type) {
      case 'saber': await this._atkSaber(v, victim, style, dir, victimSaber); break;
      case 'blaster': await this._atkBlaster(v, victim, style, dir, false); break;
      case 'cannon': await this._atkBlaster(v, victim, style, dir, true); break;
      case 'lightning': await this._atkLightning(v, victim, style, dir); break;
      case 'zap': await this._atkZap(v, victim, style, dir); break;
      case 'punch': await this._atkPunch(v, victim, style, dir); break;
      case 'booma': await this._atkBooma(v, victim, style, dir); break;
      case 'choke': await this._atkChoke(v, victim, dir); break;
      case 'push': await this._atkPush(v, victim, style, dir); break;
      case 'superlaser': await this._atkLaser(v, victim, style, dir); break;
      default: await this._atkBite(v, victim, dir); break;
    }
    kill(victim.group.position.clone());
    this._snd('quote', v.modelId, victim.modelId);   // the winner's line (sometimes), the loser's cry
    this._snd('cry', victim.modelId);
    // death: knocked back, sparks, derez
    const pos = victim.group.position.clone();
    const hv = this._height(victim);
    this.effects?.burst(pos.clone().setY(hv * 0.3), TEAM[victim.color], 120);
    this.effects?.burst(pos.clone().setY(hv * 0.3), '#ffffff', 35, { speed: 3, life: 0.5, size: 0.04 });
    const base = victim.group.position.clone();
    const fall = ['push', 'choke', 'punch'].includes(type) ? 0 : 1;
    await Promise.all([
      tweens.add({ duration: this._t(0.5), ease: ease.out, update: (k) => {
        if (fall) {
          victim.group.position.set(base.x + dir.x * 0.25 * k, base.y, base.z + dir.z * 0.25 * k);
          victim.model.rotation.x = -0.9 * k;
        }
      } }),
      this._derez(victim, true, false),
    ]);
    v.swingYaw = v.swingTilt = v.lunge = 0;
    v.clearPose();
    endBattle();
  }

  // flip: somersault about this height (the figure's middle) while airborne; otherwise a knight leaps (arc) and the
  // rest walk in their own gait
  _glideTo(v, pos, duration, { arc = 0, flip = 0 } = {}) {
    if (!flip) return arc > 0 ? this._leap(v, pos, { arc, duration }) : this._walk(v, pos);
    const from = v.group.position.clone();
    const to = pos.clone().setY(0);
    const steps = Math.max(1, Math.round(from.distanceTo(to) * 1.6));
    return tweens.add({ duration: this._t(duration), ease: ease.inOut, update: (k) => {
      v.group.position.lerpVectors(from, to, k);
      v.group.position.y = arc > 0 ? Math.sin(Math.PI * k) * arc : Math.abs(Math.sin(Math.PI * k * steps)) * 0.05;
      if (flip) {
        const th = k >= 1 ? 0 : Math.PI * 2 * Math.min(1, Math.max(0, (k - 0.15) / 0.7));
        v.swingTilt = th; // forward roll, kept centred on the figure's middle
        v.lift = flip * (1 - Math.cos(th));
        v.lunge = -flip * Math.sin(th);
      }
    } });
  }

  // A lightsaber blade the game ignites from a figure's hilt part (style.blade), e.g. Yoda's.
  _igniteBlade(v, style) {
    const spec = style.blade;
    let hilt = null;
    v.model.traverse((m) => { if (!hilt && m.isMesh && spec.part.test(m.userData.partName || '')) hilt = m; });
    if (!hilt) return null;
    hilt.geometry.computeBoundingBox();
    const bb = hilt.geometry.boundingBox;
    const len = spec.len * (v.asset.meta?.height || 1);
    const r = len * 0.022;
    const group = new THREE.Group();
    group.position.set((bb.min.x + bb.max.x) / 2, bb.max.y, (bb.min.z + bb.max.z) / 2);
    const core = new THREE.CylinderGeometry(r, r, len, 10).translate(0, len / 2, 0);
    const glow = new THREE.CylinderGeometry(r * 2.4, r * 2.4, len * 1.02, 10).translate(0, len / 2, 0);
    group.add(
      new THREE.Mesh(core, new THREE.MeshBasicMaterial({ color: new THREE.Color(style.color).multiplyScalar(1.7), toneMapped: false })),
      new THREE.Mesh(glow, new THREE.MeshBasicMaterial({ color: new THREE.Color(style.color).multiplyScalar(1.4), transparent: true, opacity: 0.35, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false })),
    );
    group.scale.set(1, 0.001, 1);
    v.model.add(group);
    tweens.add({ duration: this._t(0.18), ease: ease.out, update: (k) => group.scale.set(1, Math.max(0.001, k), 1) });
    return group;
  }

  // turn an ignited blade to point along `dir` (model space: +Z forward, +X the figure's left)
  _bladeTo(blade, dir, duration, e = ease.inOut) {
    if (!blade) return Promise.resolve();
    const q0 = blade.quaternion.clone();
    const q1 = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(...dir).normalize());
    return tweens.add({ duration: this._t(duration), ease: e, update: (k) => blade.quaternion.slerpQuaternions(q0, q1, k) });
  }

  _retractBlade(v, blade) {
    if (!blade) return;
    this._snd('saberOff');
    tweens.add({ duration: this._t(0.2), update: (k) => blade.scale.set(1, Math.max(0.001, 1 - k), 1) }).then(() => {
      v.model.remove(blade);
      blade.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
    });
  }

  // body motion helper: animate swingYaw/swingTilt/lunge (and any action-pose morphs, e.g. windup: 1)
  // from current values to targets
  _pose(v, { yaw = v.swingYaw, tilt = v.swingTilt, lunge = v.lunge, ...morphs }, duration, e = ease.inOut) {
    const y0 = v.swingYaw, t0 = v.swingTilt, l0 = v.lunge;
    const names = Object.keys(morphs).filter((n) => v.hasPose(n));
    const m0 = names.map((n) => v.pose[n] || 0);
    return tweens.add({ duration: this._t(duration), ease: e, update: (k) => {
      v.swingYaw = y0 + (yaw - y0) * k; v.swingTilt = t0 + (tilt - t0) * k; v.lunge = l0 + (lunge - l0) * k;
      names.forEach((n, i) => v.setPose(n, m0[i] + (morphs[n] - m0[i]) * k));
    } });
  }

  async _atkSaber(v, victim, style, dir, victimSaber) {
    const h = this._height(v);
    const f = Math.atan2(dir.x, dir.z);
    const col = style.color;
    const vcol = this._style(victim).color;
    const centre = () => v.group.position.clone();
    const reach = 0.82;
    // figures with baked action poses swing their arms; others just twist the whole body
    const arms = v.hasPose('windup') && v.hasPose('strike');
    this._snd('saberOn', v.modelId);
    const blade = style.blade ? this._igniteBlade(v, style) : null;
    if (blade) await this._bladeTo(blade, [0.15, 0.85, 0.5], 0.18);   // blade raised toward the foe
    const twist = arms ? 0.35 : 1;
    // duel: the defender parries a couple of blows first
    if (victimSaber) {
      for (let i = 0; i < 2; i++) {
        const sgn = i % 2 ? -1 : 1;
        this._snd('saberSwing');
        await Promise.all([
          this._pose(v, { yaw: -0.5 * sgn * twist, tilt: arms ? -0.02 : -0.08, windup: 0.75, strike: 0 }, 0.14),
          this._pose(victim, { windup: 0.55, strike: 0 }, 0.14),
        ]);
        const clash = v.group.position.clone().addScaledVector(dir, 0.42).setY(h * 0.62);
        const a1 = this.fx.saberArc(centre(), f - 1.0 * sgn, f + 0.15 * sgn, col, { radius: reach * 0.62, y0: h * 0.85, y1: h * 0.55, duration: 0.2 });
        this.fx.saberArc(victim.group.position.clone(), f + Math.PI + 0.9 * sgn, f + Math.PI - 0.1 * sgn, vcol, { radius: reach * 0.55, y0: h * 0.5, y1: h * 0.72, duration: 0.2 });
        this._pose(v, { yaw: 0.35 * sgn * twist, tilt: arms ? 0.03 : 0.12, lunge: 0.06, windup: 0.2, swing: 0.8 }, 0.2, ease.out);
        this._pose(victim, { windup: 0.25, swing: 0.4 }, 0.2, ease.out);
        await a1;
        this._snd('saberClash');
        this.effects?.burst(clash, '#ffffff', 40, { speed: 2.6, up: 1.4, spread: 0.05, life: 0.4, size: 0.035 });
        this.effects?.burst(clash, col, 30, { speed: 2.2, up: 1.0, spread: 0.05, life: 0.45, size: 0.04 });
        await this._jolt(victim, dir, 0.05);
      }
      this._pose(victim, { windup: 0, swing: 0, strike: 0 }, 0.25);
    }
    // the finishing blow(s): coil into the wind-up, then slash through (swing) to the strike pose
    const arcs = style.multi ? 2 : style.dual ? 2 : 1;
    const [ay0, ay1] = style.arc || [0.95, 0.3];
    const spin = style.spin ? Math.PI * 2 : 0;
    const mid = v.hasPose('swing');
    this._snd('saberSwing');
    this._bladeTo(blade, [-0.55, 0.7, -0.45], arms ? 0.26 : 0.16);   // drawn back over the right shoulder
    await this._pose(v, { yaw: -0.7 * twist, tilt: arms ? -0.03 : -0.12, lunge: 0, windup: 1, swing: 0, strike: 0 }, arms ? 0.26 : 0.16);
    const strikes = [];
    for (let i = 0; i < arcs; i++) {
      if (spin) {
        // whirl: every blade sweeps the same way, a little apart in angle and height
        strikes.push(this.fx.saberArc(centre(), f - 1.2 - i * 0.6, f + 0.9 + spin - i * 0.6, col, {
          radius: reach * (1 - i * 0.08), y0: h * (ay0 - i * 0.1), y1: h * (ay1 - i * 0.1), duration: 0.34,
        }));
        continue;
      }
      const flip = i % 2 ? -1 : 1;
      const y0 = flip > 0 ? ay0 : ay1, y1 = flip > 0 ? ay1 : ay0;
      const [s0, s1] = style.chop ? [-0.3, 0.2] : [-1.2, 0.9];   // a chop falls nearly straight down in front
      strikes.push(this.fx.saberArc(centre(), f + s0 * flip, f + s1 * flip, col, {
        radius: style.chop ? reach * 0.8 : reach, y0: h * y0, y1: h * y1, duration: 0.24,
      }));
    }
    if (style.staff) strikes.push(this.fx.saberArc(centre(), f + Math.PI, f + Math.PI * 3, col, { radius: reach * 0.7, y0: h * 0.55, y1: h * 0.6, duration: 0.3 }));
    const slash = spin ? 0.34 : 0.22;
    this._bladeTo(blade, [0.65, -0.05, 0.75], slash, ease.out);   // swept level across the front
    const end = { yaw: 0.6 * twist + spin, tilt: arms ? 0.04 : 0.18, lunge: 0.12 };
    if (mid) {
      this._pose(v, { yaw: (end.yaw - 0.7 * twist) / 2, tilt: 0.02, lunge: 0.08, windup: 0, swing: 1 }, slash * 0.5, ease.linear)
        .then(() => this._pose(v, { ...end, swing: 0, strike: 1 }, slash * 0.5, ease.out));
    } else {
      this._pose(v, { ...end, windup: 0, strike: 1 }, slash, ease.out);
    }
    await Promise.all(strikes);
    this._snd('saberHit');
    this._hitFlash(victim, 1);
    this.effects?.burst(victim.group.position.clone().setY(h * 0.55), col, 70, { speed: 2.4, up: 1.2, spread: 0.12, life: 0.6 });
    await this._jolt(victim, dir, 0.1);
    await tweens.wait(this._t(arms ? 0.25 : 0));
    if (spin) v.swingYaw -= spin; // the whirl ends facing the same way it started
    if (mid) await this._pose(v, { yaw: 0.3 * twist, strike: 0, swing: 1 }, 0.16);
    this._pose(v, { yaw: 0, tilt: 0, lunge: 0, windup: 0, swing: 0, strike: 0 }, arms ? 0.4 : 0.3);
    if (blade) this._bladeTo(blade, [0, 1, 0], 0.3).then(() => this._retractBlade(v, blade));
  }

  // where a shot leaves the figure: style.muzzle [forward, height, side] (fractions of its height), else a default
  _muzzle(v, style, dir, fallback, sideSign = 1) {
    const h = this._height(v);
    const side = new THREE.Vector3(dir.z, 0, -dir.x); // the figure's left
    const [fw, up, sd] = style.muzzle || fallback;
    return v.group.position.clone().addScaledVector(dir, fw * h).addScaledVector(side, sd * h * sideSign).setY(up * h);
  }

  async _atkBlaster(v, victim, style, dir, heavy) {
    const h = this._height(v);
    const hv = this._height(victim);
    const side = new THREE.Vector3(dir.z, 0, -dir.x);
    const n = style.shots || 3;
    const shots = [];
    const posed = v.hasPose('strike');
    if (posed) {
      // e.g. C-3PO: arms up in alarm, then levels his blaster hand; B2 brings both wrist blasters up
      if (v.hasPose('windup')) await this._pose(v, { windup: 1, tilt: -0.04 }, 0.32);
      await this._pose(v, { windup: 0, strike: 1, tilt: 0 }, 0.18, ease.out);
    }
    for (let i = 0; i < n; i++) {
      await tweens.wait(this._t(i ? (heavy ? 0.16 : 0.13) : 0.05));
      this._snd(heavy || style.heavy ? 'cannon' : 'blaster', v.color, v.modelId);
      const barrel = heavy ? (i % 2 ? -1 : 1) * 0.12 : 0.08;
      const muzzle = style.muzzle ? this._muzzle(v, style, dir, null, style.alternate && i % 2 ? -1 : 1)
        : v.group.position.clone().addScaledVector(dir, 0.3).addScaledVector(side, barrel).setY(h * (heavy ? 0.7 : 0.55));
      const aim = victim.group.position.clone().setY(hv * (0.4 + Math.random() * 0.25)).addScaledVector(side, (Math.random() - 0.5) * 0.12);
      this._pose(v, { tilt: -0.08, lunge: -0.04 }, 0.05).then(() => this._pose(v, { tilt: 0, lunge: 0 }, 0.12));
      shots.push(this.fx.bolt(muzzle, aim, style.color, heavy || style.heavy ? { radius: 0.048, length: 0.62, speed: 7 } : {}).then((p) => {
        this.effects?.burst(p, style.color, 26, { speed: 1.8, up: 0.8, spread: 0.04, life: 0.35, size: 0.04 });
        this._hitFlash(victim, 0.8);
        this._jolt(victim, dir, 0.05);
      }));
    }
    await Promise.all(shots);
    await tweens.wait(this._t(0.12));
    if (posed) this._pose(v, { strike: 0 }, 0.35);
  }

  _shake(victim, duration, amount = 0.05) {
    const base = victim.group.position.clone();
    return tweens.add({ duration: this._t(duration), ease: ease.linear, update: (k) => {
      const a = amount * (k < 1 ? 1 : 0);
      victim.group.position.set(base.x + (Math.random() - 0.5) * a, base.y, base.z + (Math.random() - 0.5) * a);
      victim.model.rotation.z = (Math.random() - 0.5) * a * 3;
      if (k >= 1) { victim.group.position.copy(base); victim.model.rotation.z = 0; }
    } });
  }

  async _atkLightning(v, victim, style, dir) {
    const h = this._height(v);
    const hv = this._height(victim);
    const side = new THREE.Vector3(dir.z, 0, -dir.x);
    const posed = v.hasPose('strike');
    if (posed) await this._pose(v, { windup: 1, tilt: -0.05 }, 0.4); // gathers the dark side, hands raised
    this._snd('lightning');
    await this._pose(v, { tilt: posed ? 0.05 : 0.15, lunge: 0.05, windup: 0, strike: 1 }, posed ? 0.14 : 0.2, ease.out);
    const from = (s) => () => (style.muzzle ? this._muzzle(v, style, dir, null, Math.sign(s))
      : v.group.position.clone().addScaledVector(dir, 0.3).addScaledVector(side, s).setY(h * 0.6));
    const to = () => victim.group.position.clone().setY(hv * 0.55);
    const glow = tweens.add({ duration: this._t(1.3), ease: ease.linear, update: () => { victim.danger = 0.6 + Math.random() * 0.4; victim.applyUniforms(); } });
    await Promise.all([
      this.fx.lightning(from(0.09), to, style.color, { duration: 1.3, bolts: 2 }),
      this.fx.lightning(from(-0.09), to, style.color, { duration: 1.3, bolts: 2 }),
      this._shake(victim, 1.3, 0.06),
      glow,
    ]);
    this._pose(v, { tilt: 0, lunge: 0, strike: 0 }, posed ? 0.5 : 0.3);
  }

  async _atkZap(v, victim, style, dir) {
    const h = this._height(v);
    const hv = this._height(victim);
    this._snd('zap');
    await this._pose(v, { lunge: 0.06 }, 0.12);
    const from = () => v.group.position.clone().addScaledVector(dir, 0.28).setY(h * 0.45);
    const to = () => victim.group.position.clone().setY(hv * 0.4);
    await Promise.all([
      this.fx.lightning(from, to, style.color, { duration: 0.8, bolts: 2, radius: 0.008, jag: 0.08 }),
      this._shake(victim, 0.8, 0.05),
      tweens.add({ duration: this._t(0.8), update: () => { victim.danger = Math.random(); victim.applyUniforms(); } }),
    ]);
    this._pose(v, { lunge: 0 }, 0.2);
  }

  // K-2SO / Chewbacca: winds up (Chewie roars) and clubs the target, sending it flying
  async _atkPunch(v, victim, style, dir) {
    const hv = this._height(victim);
    this._snd(style.roar ? 'roar' : 'saberSwing');
    await this._pose(v, { windup: 1, yaw: -0.25, tilt: -0.03 }, 0.3);
    await this._pose(v, { windup: 0, strike: 1, yaw: 0.3, lunge: 0.14, tilt: 0.04 }, 0.13, ease.out);
    this._snd('bite');
    this._hitFlash(victim, 1);
    this.effects?.burst(victim.group.position.clone().setY(hv * 0.6), '#ffffff', 40, { speed: 2.4, up: 1.2, spread: 0.1, life: 0.4, size: 0.04 });
    const base = victim.group.position.clone();
    const side = new THREE.Vector3(dir.z, 0, -dir.x);
    const fly = dir.clone().addScaledVector(side, style.sideways ?? 0.45).normalize(); // a swing knocks it aside
    await tweens.add({ duration: this._t(0.5), ease: ease.out, update: (k) => {
      victim.group.position.set(base.x + fly.x * 0.9 * k, Math.sin(Math.PI * k) * hv * 0.45, base.z + fly.z * 0.9 * k);
      victim.model.rotation.z = k * 1.6;
    } });
    this._pose(v, { strike: 0, yaw: 0, lunge: 0, tilt: 0 }, 0.4);
  }

  // Jar Jar: flails in a panic, trips forward, and a booma flies out of his hands onto the target
  async _atkBooma(v, victim, style, dir) {
    const hv = this._height(victim);
    this._snd('boing');
    await this._pose(v, { windup: 1, tilt: -0.06 }, 0.22);
    await tweens.add({ duration: this._t(0.55), ease: ease.linear, update: (k) => {
      v.swingYaw = Math.sin(k * Math.PI * 6) * 0.35 * (1 - k * 0.5);
    } });
    this._snd('push');
    await this._pose(v, { windup: 0, strike: 1, yaw: 0, tilt: 0.38, lunge: 0.1 }, 0.16, ease.out);
    const from = this._muzzle(v, style, dir);
    const to = victim.group.position.clone().setY(hv * 0.45);
    await this.fx.lob(from, to, style.color, { height: 0.35 + from.distanceTo(to) * 0.18, duration: 0.6, radius: 0.06 });
    this._snd('booma');
    this._hitFlash(victim, 1);
    this.effects?.burst(to, style.color, 120, { speed: 2.6, up: 1.4, spread: 0.12, life: 0.6 });
    this.effects?.burst(to, '#ffffff', 30, { speed: 2, up: 1, spread: 0.08, life: 0.4, size: 0.04 });
    this._jolt(victim, dir, 0.12);
    // picks himself up, wobbling
    await this._pose(v, { strike: 0, tilt: -0.12, lunge: 0 }, 0.22, ease.out);
    this._pose(v, { tilt: 0 }, 0.3, ease.out);
  }

  async _atkChoke(v, victim, dir) {
    const hv = this._height(victim);
    this._snd('choke');
    await this._pose(v, { tilt: 0.06, choke: 1 }, v.hasPose('choke') ? 0.3 : 0.2);   // Vader's arm comes up, claw raised
    const base = victim.group.position.clone();
    await tweens.add({ duration: this._t(1.1), ease: ease.out, update: (k) => {
      victim.group.position.set(base.x + (Math.random() - 0.5) * 0.03, base.y + k * hv * 0.38, base.z + (Math.random() - 0.5) * 0.03);
      victim.model.rotation.x = -0.25 * k;
      victim.danger = 0.5 + 0.5 * Math.random(); victim.applyUniforms();
    } });
    await this._shake(victim, 0.35, 0.04);
    this._pose(v, { tilt: 0, choke: 0 }, 0.4);
  }

  async _atkPush(v, victim, style, dir) {
    const h = this._height(v);
    const hv = this._height(victim);
    this._snd('push');
    await this._pose(v, { lunge: -0.04, tilt: -0.06 }, 0.15);
    this._pose(v, { lunge: 0.08, tilt: 0.1 }, 0.15, ease.out);
    const start = v.group.position.clone().addScaledVector(dir, 0.2).setY(Math.max(h * 0.6, 0.25));
    await this.fx.shockwave(start, dir, style.color, { reach: victim.group.position.distanceTo(v.group.position) - 0.2, duration: 0.3 });
    const base = victim.group.position.clone();
    await tweens.add({ duration: this._t(0.6), ease: ease.out, update: (k) => {
      victim.group.position.set(base.x + dir.x * 1.1 * k, Math.sin(Math.PI * k) * hv * 0.6, base.z + dir.z * 1.1 * k);
      victim.model.rotation.x = -k * 2.2;
    } });
    this._pose(v, { lunge: 0, tilt: 0 }, 0.3);
  }

  async _atkLaser(v, victim, style, dir) {
    const h = this._height(v);
    const hv = this._height(victim);
    this._snd('superlaser');
    const dish = v.group.position.clone().addScaledVector(dir, 0.18).setY(h * 0.72);
    await this.fx.beam(dish, victim.group.position.clone().setY(hv * 0.45), style.color, { duration: 1.1 });
    this._hitFlash(victim, 1);
    this.effects?.burst(victim.group.position.clone().setY(hv * 0.4), style.color, 160, { speed: 3.2, up: 1.6 });
  }

  async _atkBite(v, victim, dir) {
    for (let i = 0; i < 2; i++) {
      this._snd('bite');
      await this._pose(v, { tilt: -0.18, lunge: -0.08 }, 0.14);
      await this._pose(v, { tilt: 0.32, lunge: 0.28 }, 0.12, ease.out);
      this._hitFlash(victim, 0.9);
      this.effects?.burst(victim.group.position.clone().setY(this._height(victim) * 0.5), '#ffffff', 30, { speed: 2, up: 1, spread: 0.1, life: 0.4, size: 0.04 });
      await this._jolt(victim, dir, 0.08);
      await this._pose(v, { tilt: 0, lunge: 0 }, 0.14);
    }
  }

  update(dt, t) {
    for (const v of this.views.values()) {
      const bob = this.idle ? Math.sin(t * 1.4 + v.phase * 6.28) * 0.012 : 0;
      v.model.position.y = v.lift + bob;
      v.model.position.z = v.lunge;
      let fid = 0;
      if (this.idle && !v.moving && !v.swingYaw && !v.swingTilt && v.gait.idle !== 'none') {
        // occasional fidget: a twist above the hips, or the head / turret looking one way then the other
        const head = v.gait.idle === 'head';
        const len = head ? 3.2 : 2.2;
        if (v.fidget <= 0 && Math.random() < dt * (head ? 0.06 : 0.02)) { v.fidget = len; v.fidSign = Math.random() < 0.5 ? 1 : -1; }
        if (v.fidget > 0) {
          v.fidget -= dt;
          const k = 1 - v.fidget / len;
          fid = Math.sin(k * Math.PI * 2) * (head ? 0.6 : 0.35) * Math.sin(Math.PI * k) * v.fidSign;
        }
      }
      v.fidYaw = (v.fidYaw || 0) + (fid - (v.fidYaw || 0)) * Math.min(1, dt * (v.gait.idle === 'head' ? 4 : 10));
      if (v.tremor > 0) v.tremor = Math.max(0, v.tremor - dt * 2.5);
      v.applyGait(v.fidYaw);
      v.model.rotation.y = v.swingYaw;
      v.model.rotation.x = v.swingTilt;
      v.glyph.material.opacity = 0.75 + 0.25 * Math.sin(t * 3 + v.phase * 6.28);
    }
    this.fx.update(dt);
  }
}
