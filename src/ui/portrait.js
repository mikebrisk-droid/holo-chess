import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createSolidMaterial } from '../scene/hologram.js';

// Head-and-shoulders portraits of the AI commanders, rendered once from their figures in the painted style under
// cool holo-blue light, on a clear background (the panel supplies its own). Cached as data URLs by figure id.
const cache = new Map();
const W = 192, H = 288; // CSS px are half this
// framing for figures shaped unlike a person: face (height, a fraction of the figure) and span (how much shows)
const FRAME = { r2d2: { face: 0.9, span: 0.5 }, yoda: { span: 0.52 }, c3po: { face: 0.9 } };

export function portrait(library, id) {
  if (!cache.has(id)) cache.set(id, render(library, id).catch(() => null));
  return cache.get(id);
}

async function render(library, id) {
  if (!library.has(id)) return null;
  const asset = await library.load(id);
  const meta = asset.meta || {};
  const h = meta.height || 1;
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  const r = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  r.toneMapping = THREE.ACESFilmicToneMapping;
  r.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  const pm = new THREE.PMREMGenerator(r);
  scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.35;
  const key = new THREE.DirectionalLight('#cfe4ff', 1.6); key.position.set(-1.2, 1.6, 2.2);
  const rim = new THREE.DirectionalLight('#5fd0ff', 2.4); rim.position.set(2.2, 1.0, -1.6);
  const fill = new THREE.DirectionalLight('#7aa8d8', 0.45); fill.position.set(1.5, 0.2, 2);
  scene.add(key, rim, fill, new THREE.HemisphereLight('#9cc8ff', '#0a1018', 0.35));
  const mats = [];
  for (const part of asset.parts) {
    const mat = createSolidMaterial({ team: '#4fc3ff', glow: part.glow, map: part.map, hasColor: part.hasColor !== false, autoGlow: part.autoGlow });
    mat.userData.uniforms.uBreath.value = 0;
    mats.push(mat);
    scene.add(new THREE.Mesh(part.geometry, mat));
  }
  // frame the face (meta.face_z: its height as a fraction of the figure) and shoulders, turned a little
  const fr = FRAME[id] || {};
  const face = (fr.face || meta.face_z || 0.85) * h;
  const cam = new THREE.PerspectiveCamera(22, W / H, 0.01 * h, 20 * h);
  const span = (fr.span || 0.36) * h;          // how much of the figure shows, top to bottom
  const dist = span / 2 / Math.tan(THREE.MathUtils.degToRad(11));
  const yaw = THREE.MathUtils.degToRad(24);
  const look = new THREE.Vector3(0, face - 0.08 * h, 0);
  cam.position.set(Math.sin(yaw) * dist, look.y + 0.03 * h, Math.cos(yaw) * dist);
  cam.lookAt(look);
  r.render(scene, cam);
  const url = canvas.toDataURL('image/png');
  for (const m of mats) m.dispose();
  scene.environment.dispose();
  pm.dispose();
  r.dispose();
  r.forceContextLoss();
  return url;
}
