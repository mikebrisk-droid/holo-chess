import './style.css';
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

import { settings } from './settings.js';
import { audio } from './audio.js';
import { Board } from './scene/board.js';
import { PieceSet } from './scene/pieces.js';
import { ModelLibrary } from './scene/library.js';
import { CameraRig, VIEWS } from './scene/camera.js';
import { Effects } from './scene/effects.js';
import { ENVIRONMENTS, setDustVisible } from './scene/environments.js';
import { holoGlobals } from './scene/hologram.js';
import { tweens } from './scene/tween.js';
import { GameController } from './game/controller.js';
import { TEAM } from './scene/pieces.js';
import { resolveRoster } from './game/roster.js';
import { Hud } from './ui/hud.js';

const loaderStatus = (txt, pct) => {
  document.getElementById('loader-status').textContent = txt;
  if (pct !== undefined) document.getElementById('loader-fill').style.width = `${pct}%`;
};

// ------------------------------------------------------------------ renderer & scene
const canvas = document.getElementById('stage');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(settings.get('fov'), innerWidth / innerHeight, 0.1, 1500);
const pmrem = new THREE.PMREMGenerator(renderer);
const roomEnv = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;   // lighting for sets that don't bring their own
scene.environment = roomEnv;

const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.9, 0.5, 0.92);
composer.addPass(bloom);
composer.addPass(new OutputPass());

const rig = new CameraRig(camera, canvas);
const effects = new Effects(scene);
const board = new Board(scene, renderer);
const library = new ModelLibrary();
const pieces = new PieceSet(scene, library, effects);
pieces.sfx = (name, ...args) => audio[name]?.(...args);

// hologame table (Blender model); rim lights lean toward the colour of the side to move
const turnColor = { value: new THREE.Color(TEAM.w) };
const table = new THREE.Group();
scene.add(table);
const tableLights = [];
new GLTFLoader().load(import.meta.env.BASE_URL + 'models/holotable.glb', (gltf) => {
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    if (/glow/i.test(o.material.name)) {
      o.material = new THREE.ShaderMaterial({
        uniforms: { uTime: holoGlobals.uTime, uTurn: turnColor },
        vertexShader: /* glsl */ `varying vec3 vC; varying vec3 vP; void main(){ vC = color; vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
        fragmentShader: /* glsl */ `uniform float uTime; uniform vec3 uTurn; varying vec3 vC; varying vec3 vP;
          void main(){ float a = atan(vP.z, vP.x); float chase = 0.55 + 0.45 * sin(a * 12.0 - uTime * 2.2);
          float blink = step(0.5, fract(sin(floor(a * 11.5) * 91.7 + floor(uTime * 1.3)) * 43758.5));
          vec3 c = mix(vC, uTurn * dot(vC, vec3(0.33)) * 1.6, 0.45);
          gl_FragColor = vec4(c * (1.4 + 1.6 * chase) * (0.75 + 0.25 * blink), 1.0);
          #include <colorspace_fragment>
          }`,
        vertexColors: true,
      });
      tableLights.push(o.material);
    } else {
      o.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.5, metalness: 0.45, envMapIntensity: 0.7 });
      o.receiveShadow = true;
    }
  });
  table.add(gltf.scene);
});

// ------------------------------------------------------------------ environments
// Set geometry lives on layer 1: the main camera sees it, the board's mirror camera (layer 0) doesn't,
// so reflections show only the holograms and the table. Lights stay on layer 0 so they light everything.
const ENV_LAYER = 1;
camera.layers.enable(ENV_LAYER);
function markEnvLayer(root) {
  root.traverse((o) => { if (!o.isLight) o.layers.set(ENV_LAYER); });
}

// Compile a subtree's shaders (in parallel where the browser supports it) and upload its textures before it's drawn,
// so a new set or a fresh board appears without a first-frame stutter. `target` is the scene it will be lit in.
function warmUp(root, target = scene) {
  root.traverse((o) => {
    for (const m of [o.material].flat()) if (m) for (const k in m) if (m[k]?.isTexture) renderer.initTexture(m[k]);
  });
  return renderer.compileAsync(root, camera, target).catch(() => {});
}

let env = null;
function setEnvironment(key) {
  const def = ENVIRONMENTS[key] || ENVIRONMENTS.lounge;
  if (env) { scene.remove(env.group); env.dispose(); }
  env = def.create({ renderer, scene, camera, warmUp });
  scene.add(env.group);
  markEnvLayer(env.group);
  scene.background = env.background;
  scene.environment = env.environment ?? roomEnv;   // an HDRI set swaps in its own panorama once loaded
  scene.environmentRotation.set(0, 0, 0);
  scene.fog = env.fog;
  scene.environmentIntensity = env.envIntensity ?? 0.6;
  renderer.toneMappingExposure = env.exposure ?? 1;
  rig.controls.maxDistance = env.maxDistance ?? 32;
  setDustVisible(env, settings.get('dust'));
  applyQuality();
}

// ------------------------------------------------------------------ settings application
function applyQuality() {
  const q = settings.get('quality');
  const pr = q === 'low' ? 1 : q === 'medium' ? Math.min(devicePixelRatio, 1.5) : Math.min(devicePixelRatio, 2);
  renderer.setPixelRatio(pr);
  renderer.setSize(innerWidth, innerHeight, false);
  composer.setPixelRatio(pr);
  composer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = q !== 'low';
  board.setReflections(settings.get('reflections') && q !== 'low', q === 'high' ? 0.5 : 0.33);
  scene.traverse((o) => { if (o.material) o.material.needsUpdate = true; });
}

function applyAll() {
  holoGlobals.uTint.value = settings.get('teamTint');
  holoGlobals.uFlicker.value = settings.get('flicker');
  holoGlobals.uOpacity.value = settings.get('opacity');
  bloom.strength = settings.get('bloom');
  bloom.enabled = settings.get('bloom') > 0.01;
  board.setTheme(settings.get('boardTheme'));
  board.setShowLegal(settings.get('showLegal'));
  board.setShowLast(settings.get('showLastMove'));
  board.setCoords(settings.get('showCoords'));
  table.visible = settings.get('showTable');
  rig.setFov(settings.get('fov'));
  pieces.setShowSymbols(settings.get('showSymbols'));
  pieces.setShowBases(settings.get('showBases'));
  pieces.setIdle(settings.get('idleAnim'));
  pieces.speed = settings.get('animSpeed');
  pieces.battles = settings.get('battles');
  audio.setEnabled(settings.get('sound'));
  audio.setAmbient(settings.get('ambient'));
  audio.setVolume(settings.get('volume'));
  audio.setMusicTrack(settings.get('musicTrack'));
  audio.setMusicVolume(settings.get('musicVolume'));
  audio.setVoices(settings.get('voices'));
  audio.setEnvironment(settings.get('environment'));
}

settings.on('*', (value, key) => {
  switch (key) {
    case 'environment': setEnvironment(value); audio.setEnvironment(value); break;
    case 'quality': case 'reflections': applyQuality(); break;
    case 'pieceStyle': pieces.setStyle(value); break;
    case 'dust': if (env) setDustVisible(env, value); break;
    case 'rosterPreset': case 'roster': pieces.setRoster(resolveRoster(settings)); break;
    default: applyAll();
  }
});

// ------------------------------------------------------------------ input
const raycaster = new THREE.Raycaster();
const ndc = new THREE.Vector2();
let downAt = null;
function pickSquare(ev) {
  const r = canvas.getBoundingClientRect();
  ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
  raycaster.setFromCamera(ndc, camera);
  const boardSq = board.pick(raycaster);
  // with a piece selected, a legal destination under the cursor beats a piece hitbox in front of it
  if (boardSq && game.isLegalTarget(boardSq)) return boardSq;
  const hits = raycaster.intersectObjects(pieces.allViews().map((v) => v.hit), false);
  if (hits.length) return hits[0].object.userData.view.square;
  return boardSq;
}
canvas.addEventListener('pointerdown', (ev) => { downAt = { x: ev.clientX, y: ev.clientY, t: performance.now() }; audio.unlock(); });
canvas.addEventListener('pointerup', (ev) => {
  if (!downAt) return;
  const moved = Math.hypot(ev.clientX - downAt.x, ev.clientY - downAt.y);
  downAt = null;
  if (moved > 6 || ev.button !== 0) return; // it was a camera drag
  game.clickSquare(pickSquare(ev));
});
let hoverSq = null;
canvas.addEventListener('pointermove', (ev) => {
  if (ev.pointerType !== 'mouse' || ev.buttons) return;
  const sq = pickSquare(ev);
  if (sq === hoverSq) return;
  hoverSq = sq;
  board.setHover(sq);
  const p = sq && game.chess.get(sq);
  pieces.setHover(p && game.isHumanTurn() && p.color === game.chess.turn() ? sq : null);
  canvas.style.cursor = p && game.isHumanTurn() && p.color === game.chess.turn() ? 'pointer' : sq && game.selected ? 'crosshair' : '';
});
canvas.addEventListener('pointerleave', () => { hoverSq = null; board.setHover(null); pieces.setHover(null); });

window.addEventListener('keydown', (e) => {
  if (e.target.closest?.('input, select, textarea')) return;
  if (hud.modalOpen) { if (e.key === 'Escape' && hud.modalDismissable) hud.closeModal(); return; }
  const k = e.key.toLowerCase();
  if ((e.ctrlKey || e.metaKey) && k === 'z') { e.preventDefault(); game.undo(); return; }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const view = Object.entries(VIEWS).find(([, v]) => v.key === e.key);
  if (view) { rig.setView(view[0]); hud.markView(view[0]); return; }
  switch (k) {
    case 'escape': if (game.selected) game.clickSquare(game.selected); break;
    case 'n': hud.action('new'); break;
    case 'u': hud.action('undo'); break;
    case 'h': hud.action('hint'); break;
    case 's': hud.action('settings'); break;
    case 'p': hud.action('panel'); break;
    case 'm': hud.action('sound'); break;
    case 'f': hud.action('full'); break;
    case 'g': settings.set('showSymbols', !settings.get('showSymbols')); break;
    case 'a': hud.action('archive'); break;
  }
});

function frameBoard() {
  const panel = document.querySelector('.side');
  const px = panel && !panel.classList.contains('hidden') && innerWidth > 680 ? panel.offsetWidth + 14 : 0;
  rig.setFraming(innerWidth, innerHeight, px);
}
window.addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight, false);
  composer.setSize(innerWidth, innerHeight);
  board.resize();
  frameBoard();
});
rig.onFov = () => frameBoard();

// ------------------------------------------------------------------ boot
const game = new GameController({ board, pieces, camera: rig, settings });
const hud = new Hud(document.getElementById('hud'), { game, settings, library, camera: rig });
game.addEventListener('update', () => turnColor.value.set(TEAM[game.chess.turn()]));
hud.onPanelToggle = () => setTimeout(frameBoard, 0);
frameBoard();
window.holochess = { game, settings, pieces, rig, scene, renderer, library, audio }; // handy for debugging

const clock = new THREE.Clock();
function frame() {
  const dt = Math.min(clock.getDelta(), 0.05);
  const t = clock.elapsedTime;
  holoGlobals.uTime.value = t;
  tweens.update(dt);
  rig.update(dt, t);
  board.update(t);
  pieces.update(dt, t);
  effects.update(dt);
  env?.update(dt, t);
  if (!hud.paused3d) composer.render(dt);
}

async function boot() {
  loaderStatus('Scanning holo-archive…', 15);
  await library.init();
  setEnvironment(settings.get('environment'));
  pieces.style = settings.get('pieceStyle');
  applyAll();
  loaderStatus(`Projecting ${library.list().length} figures…`, 45);
  await pieces.preload(resolveRoster(settings));
  loaderStatus('Engaging projector…', 90);
  renderer.setAnimationLoop(frame);
  // the first board's shaders compile and its textures upload behind the loader; later games reuse them
  game.beforeMaterialize = async () => {
    await warmUp(scene);
    if (!document.getElementById('loader').classList.contains('done')) {
      document.getElementById('loader').classList.add('done');
      loaderStatus('Ready', 100);
    }
  };
  const saved = GameController.loadSaved();
  if (saved) {
    await game.resume(saved);
    hud.toast('GAME RESUMED');
  } else {
    await game.newGame({ mode: 'ai', human: 'w', levels: { w: 3, b: 3 } });
  }
  hud.refresh();
}
boot().catch((e) => {
  console.error(e);
  loaderStatus('Projector malfunction: ' + e.message);
});
