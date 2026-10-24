import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { GroundedSkybox } from 'three/addons/objects/GroundedSkybox.js';

// Background "sets". Each factory returns { group, update(dt, t), dispose(), background, fog, exposure, envIntensity }.
// Board plane is y = 0, table floor is y = FLOOR.
export const FLOOR = -4.2;
const HDRI_CREDIT = 'Star Wars HDRI pack (assets/vendor/hdri)';

export const ENVIRONMENTS = {
  lounge: { name: 'Freighter Lounge', desc: 'The hold of a battered light freighter.', create: createLounge },
  space: { name: 'Deep Space', desc: 'Adrift among nebulae and a ringed gas giant.', create: createSpace },
  desert: { name: 'Twin Suns', desc: 'A desert homestead at binary sunset.', create: createDesert },
  hangar: { name: 'Hangar Bay', desc: 'Star-destroyer hangar with a magnetic shield.', create: createHangar },
  ice: { name: 'Ice Cavern', desc: 'A frozen rebel outpost carved into a glacier.', create: createIce },
  void: { name: 'Holo Grid', desc: 'Minimal training simulation — maximum focus.', create: createVoid },
  // downloaded scenes (blender/import_scenes.sh; see glbSet below). `credit` shows in Settings › Scene.
  falcon: { name: "Falcon Hold", desc: "The Millennium Falcon’s curved main hold — holochess’s home.", create: glbSet('falcon', { sky: '#cfe0ff', ground: '#3a2c22', hemi: 0.75, key: '#ffe2b8', keyIntensity: 150, accents: [['#5fb8ff', 80, -10, 5, -12], ['#ff9a52', 60, 12, 3, -6]], bg: '#07090c', fog: 0.008, exposure: 1.1, dust: '#ffe8c8' }),
    credit: "Star Wars Galaxies - YT1300 (Inside) by Zorg_Sinister (CC Attribution) — https://sketchfab.com/3d-models/star-wars-galaxies-yt1300-inside-400abf08c94e4b4e809fca0aa51a5e00" },
  bridge: { name: "Star Destroyer Bridge", desc: "The command deck of an Imperial Star Destroyer, stars beyond the viewports.", create: glbSet('bridge', { base: 'space', hide: ['platform'], lights: true, sky: '#9fb4d8', ground: '#1a1d24', hemi: 0.6, key: '#e8f0ff', keyIntensity: 150, accents: [['#7fb2ff', 60, 0, 6, -20]], maxDistance: 26 }),
    credit: "Star Destroyer Bridge (Star Wars) by KLGaming (CC Attribution) — https://sketchfab.com/3d-models/star-destroyer-bridge-star-wars-40656d2870fa43cba1b53785363611f7" },
  cantina: { name: "Mos Eisley Cantina", desc: "A wretched hive of scum and villainy. Mind the bar.", create: glbSet('cantina', { sky: '#ffd9a8', ground: '#3a2618', hemi: 0.6, key: '#ffcf99', keyIntensity: 160, accents: [['#ff8a3c', 60, 10, 4, 6], ['#4fb0ff', 30, -12, 5, -8]], bg: '#0c0805', fog: 0.01, exposure: 1.1, dust: '#ffd8a8' }),
    credit: "Mos Eisley Cantina Star Wars by AndreOrla (CC Attribution) — https://sketchfab.com/3d-models/mos-eisley-cantina-star-wars-b7a8cd1783c9403486a216bdd16f3124" },
  council: { name: "Jedi Council", desc: "The High Council chamber atop the Jedi Temple, Coruscant at dusk.", create: glbSet('council', { unlit: true, skyboxScale: 0.1, sky: '#ffe4c8', ground: '#2a2420', hemi: 0.7, key: '#ffe9d0', keyIntensity: 130, bg: '#1a1420', fog: false, maxDistance: 26 }),
    credit: "Jedi Council (baked) by Elin (CC Attribution) — https://sketchfab.com/3d-models/jedi-council-baked-a0dcc01e19b24903a7a7fb00684eed8f" },
  mustafar: { name: "Mustafar Control Room", desc: "The Separatist bunker on the lava planet. Rivers of fire outside.", create: glbSet('mustafar', { sky: '#ffb38a', ground: '#2a0d06', hemi: 0.18, key: '#ffd2b0', keyIntensity: 75, accents: [['#ff5a1a', 45, 14, 2, 0], ['#ff7a2a', 30, -12, 3, 6]], bg: '#b8400c', fogColor: '#2a0a02', fog: 0.006, exposure: 0.85, envIntensity: 0.1, envMap: 0.15, maxDistance: 14, dust: '#ff9a52' }),
    credit: "Star Wars - Mustafar Control Room by lazae (CC Attribution) — https://sketchfab.com/3d-models/star-wars-mustafar-control-room-1e5f5e8a5bc546e1a778fc94fb452bda" },
  briefing: { name: "Rebel Briefing Room", desc: "Home One’s briefing room, where the Endor plan was drawn up.", create: glbSet('briefing', { sky: '#b8d2ff', ground: '#20242c', hemi: 0.5, key: '#e6f0ff', keyIntensity: 120, accents: [['#5fb8ff', 60, 0, 6, 0]], bg: '#05070b', fog: 0.006, exposure: 0.88 }),
    credit: "Star Wars: Home One Briefing Room by Daniel (CC Attribution) — https://sketchfab.com/3d-models/star-wars-home-one-briefing-room-4bf57f80b26843adbdf4bfa9080232e1" },
  trench: { name: "Death Star Trench", desc: "Down in the meridian trench. Stay on target.", create: glbSet('trench', { base: 'space', hide: ['platform'], lights: true, sky: '#aab8d0', ground: '#151820', hemi: 0.55, key: '#f0f4ff', keyIntensity: 150, accents: [['#ff4030', 40, 0, 8, -30]], maxDistance: 28 }),
    credit: "Death Star Trench Run by Daniel (CC Attribution) — https://sketchfab.com/3d-models/death-star-trench-run-9f2a107b73e44941b4978444ff65593a" },
  homestead: { name: "Lars Homestead", desc: "The moisture farm on Tatooine, under the twin suns.", create: glbSet('homestead', { base: 'desert', hide: ['pad', 'vaporator'] }),
    credit: "Star Wars The Lars Homestead by tegnemaskin (Free Standard) — https://sketchfab.com/3d-models/star-wars-the-lars-homestead-6143007fb48b431a90823e8ce9606f3d" },
  atat: { name: "Battle of Hoth", desc: "In front of the Rebel trench line as the walkers advance.", create: glbSet('atat', { sky: '#e8f2ff', ground: '#9aa8b8', hemi: 0.75, key: '#ffffff', keyIntensity: 140, bg: '#c8d4e2', fog: 0.0014, exposure: 0.9, emissive: 0.35, maxDistance: 30, dust: '#ffffff' }),
    credit: "Star Wars: AT-AT Battle by Therealyton (CC Attribution) — https://sketchfab.com/3d-models/star-wars-at-at-battle-29f9cba568ce4b1b8bd4a56379d200c8" },
  geonosis: { name: "Geonosis Arena", desc: "The execution arena, where the Clone Wars began.", create: glbSet('geonosis', { base: 'desert', hide: ['ground', 'mesa', 'vaporator', 'pad'], maxDistance: 30 }),
    credit: "Geonosis Arena by StrangeUsernames1 (CC Attribution) — https://sketchfab.com/3d-models/geonosis-arena-797d475ee192467399c0ee6ee15b41ed" },
  isdhangar: { name: 'Star Destroyer Hangar', desc: 'On a catwalk over an Imperial hangar deck.', create: glbSet('isdhangar', { unlit: true, cullBack: false, sky: '#c8d4ff', ground: '#22262e', hemi: 0.7, key: '#eef2ff', keyIntensity: 140, bg: '#000000', fog: false, maxDistance: 26 }),
    credit: "imperial star destroyer hangar (fake 3D test) by Elin (CC Attribution) — https://sketchfab.com/3d-models/imperial-star-destroyer-hangar-fake-3d-test-98a0b8049a224c6a80af804a563dc075" },
  // from the SciFi3D archive (.3ds converted with assimp; see blender/import_scenes.sh)
  carbon: { name: "Carbon-Freezing Chamber", desc: "Cloud City’s freezing platform, beside the pit where Han was frozen.", create: glbSet('carbon', { sky: '#ffb48a', ground: '#24120a', hemi: 0.5, key: '#ffcf9e', keyIntensity: 120, accents: [['#ff5a1a', 90, 17.5, -2, 0], ['#ff3a12', 40, -14, 8, -12]], bg: '#090504', fogColor: '#1c0c06', fog: 0.012, emissive: 0.6, maxDistance: 18, dust: '#ffc8a0' }),
    credit: "Carbon Freezing Chamber by Dr. Jones (SciFi3D, non-commercial) — http://www.theforce.net/scifi3d/" },
  senate: { name: "Galactic Senate", desc: "On the Chancellor’s podium, ringed by a thousand delegation pods.", create: glbSet('senate', { sky: '#dce6ff', ground: '#2c3038', hemi: 0.65, key: '#f4f6ff', keyIntensity: 130, accents: [['#8fb4ff', 50, 0, 10, 0]], bg: '#0a0c12', fog: 0.004, maxDistance: 26 }),
    credit: "Galactic Senate by Scott S. Zier (SciFi3D, non-commercial) — http://www.theforce.net/scifi3d/" },
  mosespa: { name: "Mos Espa Arena", desc: "On the sand before the grandstands. Boonta Eve race day.", create: glbSet('mosespa', { base: 'desert', hide: ['ground', 'vaporator', 'pad'], maxDistance: 28 }),
    credit: "Mos Espa Arena by Jason Malloy, Mista, Sebastiaan van Halm and Topa (SciFi3D, non-commercial) — http://www.theforce.net/scifi3d/" },
  // 360° HDRI panoramas (see hdriSet below)
  wreck: { name: "Star Destroyer Wreck", desc: "Inside a fallen Star Destroyer, half buried in the sands of Jakku.", create: hdriSet('wreck', { dust: '#ffd2a0' }), credit: HDRI_CREDIT },
  dshangar: { name: "Death Star Hangar", desc: "The docking bay where the tractor beam pulled the Falcon in.", create: hdriSet('dshangar', { yaw: -78 }), credit: HDRI_CREDIT },
  tractor: { name: "Tractor Beam Generator", desc: "Deep inside the Death Star, by the power terminal Ben switched off.", create: hdriSet('tractor', {}), credit: HDRI_CREDIT },
  jabba: { name: "Jabba’s Throne Room", desc: "In the Hutt’s palace on Tatooine. Mind the trapdoor.", create: hdriSet('jabba', {}), credit: HDRI_CREDIT },
  maz: { name: "Maz’s Castle", desc: "Before Maz Kanata’s castle on Takodana, under the flags of a hundred crews.", create: hdriSet('maz', {}), credit: HDRI_CREDIT },
  canteen: { name: "Mos Eisley Canteen", desc: "A quieter watering hole off the spaceport’s back streets.", create: hdriSet('canteen', { exposure: 0.8 }), credit: HDRI_CREDIT },
  yavin: { name: "Rebel Base, Yavin 4", desc: "Outside the Massassi temple at dusk.", create: hdriSet('yavin', { yaw: 100 }), credit: HDRI_CREDIT },
};

// ------------------------------------------------------------------ shared helpers
const GLSL_NOISE = /* glsl */ `
  float h3(vec3 p){ p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
  float n3(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
    return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),
               mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z); }
  float fbm(vec3 p){ float a = 0.5, s = 0.0; for (int i = 0; i < 6; i++){ s += a * n3(p); p = p * 2.03 + 17.1; a *= 0.5; } return s; }
`;

function skyDome(fragBody, uniforms = {}, radius = 600) {
  const mat = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, ...uniforms },
    vertexShader: /* glsl */ `varying vec3 vDir; void main(){ vDir = normalize(position); vec4 p = projectionMatrix * modelViewMatrix * vec4(position,1.0); gl_Position = p.xyww; }`,
    fragmentShader: /* glsl */ `uniform float uTime; varying vec3 vDir; ${GLSL_NOISE} ${Object.keys(uniforms).map((k) => uniformDecl(k, uniforms[k].value)).join('\n')}
      void main(){ vec3 d = normalize(vDir); vec3 col = vec3(0.0); ${fragBody} gl_FragColor = vec4(col, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
      }`,
    side: THREE.BackSide,
    depthWrite: false,
  });
  const m = new THREE.Mesh(new THREE.SphereGeometry(radius, 64, 32), mat);
  m.renderOrder = -10;
  m.frustumCulled = false;
  return m;
}
function uniformDecl(k, v) {
  if (v?.isColor || v?.isVector3) return `uniform vec3 ${k};`;
  if (v?.isVector2) return `uniform vec2 ${k};`;
  return `uniform float ${k};`;
}

function makeStars(count = 5000, radius = 500, { minY = -1, size = 1.6 } = {}) {
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  const siz = new Float32Array(count);
  const c = new THREE.Color();
  let i = 0;
  while (i < count) {
    const v = new THREE.Vector3().randomDirection();
    if (v.y < minY) continue;
    v.multiplyScalar(radius * (0.9 + Math.random() * 0.1));
    pos.set([v.x, v.y, v.z], i * 3);
    const t = Math.random();
    c.setHSL(t < 0.7 ? 0.6 : t < 0.85 ? 0.08 : 0.0, t < 0.7 ? 0.25 : 0.6, 0.75 + Math.random() * 0.25);
    col.set([c.r, c.g, c.b], i * 3);
    siz[i] = size * (Math.random() < 0.03 ? 3.2 : 0.4 + Math.random() * Math.random() * 1.6);
    i++;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  g.setAttribute('size', new THREE.BufferAttribute(siz, 1));
  const m = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uPR: { value: Math.min(window.devicePixelRatio, 2) } },
    vertexShader: /* glsl */ `attribute float size; varying vec3 vC; uniform float uTime; uniform float uPR;
      void main(){ vC = color * (0.75 + 0.25 * sin(uTime * (1.0 + fract(position.x) * 3.0) + position.y)); vec4 mv = modelViewMatrix * vec4(position,1.0); gl_PointSize = size * uPR; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: /* glsl */ `varying vec3 vC; void main(){ float d = length(gl_PointCoord - 0.5); float a = smoothstep(0.5, 0.0, d); gl_FragColor = vec4(vC * a * 1.6, a); }`,
    vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
  const p = new THREE.Points(g, m);
  p.frustumCulled = false;
  p.renderOrder = -9;
  return p;
}

function makeDust(count = 400, radius = 12, color = '#9fd8ff', { height = 8, y0 = -3, size = 0.05 } = {}) {
  const pos = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const a = Math.random() * Math.PI * 2, r = 2 + Math.random() * radius;
    pos.set([Math.cos(a) * r, y0 + Math.random() * height, Math.sin(a) * r], i * 3);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const m = new THREE.PointsMaterial({ color, size, transparent: true, opacity: 0.55, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true });
  const pts = new THREE.Points(g, m);
  pts.userData.drift = (dt, t) => {
    const a = g.attributes.position.array;
    for (let i = 0; i < count; i++) {
      a[i * 3 + 1] += Math.sin(t * 0.3 + i) * dt * 0.05 + dt * 0.03;
      a[i * 3] += Math.cos(t * 0.2 + i * 0.7) * dt * 0.04;
      if (a[i * 3 + 1] > y0 + height) a[i * 3 + 1] = y0;
    }
    g.attributes.position.needsUpdate = true;
  };
  pts.userData.isDust = true;
  return pts;
}

function canvasTexture(w, h, draw, { repeat = null, srgb = true } = {}) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  return t;
}

function disposeGroup(group) {
  group.traverse((o) => {
    o.geometry?.dispose();
    const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
    for (const m of mats) { for (const k in m) if (m[k]?.isTexture) m[k].dispose(); m.dispose(); }
  });
}

function base(group, extra = {}) {
  return {
    group,
    update() {},
    dispose() { disposeGroup(group); },
    background: new THREE.Color('#000000'),
    fog: null,
    exposure: 1.0,
    envIntensity: 0.6,
    ...extra,
  };
}

// ------------------------------------------------------------------ Freighter lounge (Blender set)
function createLounge() {
  const group = new THREE.Group();
  const loader = new GLTFLoader();
  const glowMats = [];
  loader.load(import.meta.env.BASE_URL + 'models/set_lounge.glb', (gltf) => {
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      const glow = /glow/i.test(o.material.name);
      if (glow) {
        o.material = new THREE.MeshBasicMaterial({ vertexColors: true, color: new THREE.Color(1.6, 1.6, 1.6) });
        glowMats.push(o.material);
      } else {
        o.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.78, metalness: 0.25, envMapIntensity: 0.5 });
        o.receiveShadow = true;
      }
    });
    gltf.scene.traverse((o) => o.layers.set(1));
    group.add(gltf.scene);
  }, undefined, () => {
    // set not built yet: simple curved walls as a placeholder
    const wall = new THREE.Mesh(new THREE.CylinderGeometry(14, 14, 11, 48, 1, true), new THREE.MeshStandardMaterial({ color: '#30343a', roughness: 0.9, side: THREE.BackSide }));
    wall.position.y = FLOOR + 5.5;
    group.add(wall);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(14, 48), new THREE.MeshStandardMaterial({ color: '#25282d', roughness: 0.85 }));
    floor.rotation.x = -Math.PI / 2; floor.position.y = FLOOR;
    group.add(floor);
  });
  const hemi = new THREE.HemisphereLight('#bcd6ff', '#3a2c22', 0.55);
  group.add(hemi);
  const key = new THREE.SpotLight('#ffe2b8', 130, 40, Math.PI / 5, 0.6, 1.6);
  key.position.set(3, 10.5, 4);
  key.target.position.set(0, 0, 0);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.bias = -0.0004;
  group.add(key, key.target);
  const rim = new THREE.PointLight('#5fb8ff', 90, 34, 1.5);
  rim.position.set(-8, 4, -10);
  group.add(rim);
  const warm = new THREE.PointLight('#ff9a52', 70, 30, 1.5);
  warm.position.set(12, 2, -5);
  group.add(warm);
  const dust = makeDust(600, 16, '#ffe8c8', { height: 13, y0: -4, size: 0.035 });
  group.add(dust);
  return base(group, {
    background: new THREE.Color('#07090c'),
    fog: new THREE.FogExp2('#0a0d12', 0.012),
    exposure: 1.05,
    envIntensity: 0.45,
    maxDistance: 17,
    update(dt, t) {
      dust.userData.drift(dt, t);
      for (let i = 0; i < glowMats.length; i++) glowMats[i].color.setScalar(1.5 + 0.25 * Math.sin(t * 2.3 + i));
      rim.intensity = 55 + Math.sin(t * 0.8) * 8;
    },
  });
}

// ------------------------------------------------------------------ Deep space
function createSpace() {
  const group = new THREE.Group();
  const sky = skyDome(/* glsl */ `
    float n = fbm(d * 2.2 + vec3(0.0, uTime * 0.003, 0.0));
    float n2 = fbm(d * 4.5 + 7.0);
    float band = exp(-pow(dot(d, normalize(vec3(0.3, 0.25, -1.0))) * 2.2, 2.0));
    vec3 neb = mix(vec3(0.05, 0.02, 0.12), vec3(0.45, 0.12, 0.55), smoothstep(0.45, 0.8, n));
    neb = mix(neb, vec3(0.1, 0.45, 0.7), smoothstep(0.55, 0.85, n2) * 0.7);
    col = vec3(0.004, 0.006, 0.014) + neb * band * 0.75 * smoothstep(0.35, 0.75, n);
    float sd = max(dot(d, normalize(vec3(-0.6, 0.15, -0.8))), 0.0);
    col += vec3(1.0, 0.8, 0.6) * (pow(sd, 6000.0) * 2.2 + pow(sd, 400.0) * 0.25 + pow(sd, 40.0) * 0.05);
  `);
  group.add(sky);
  group.add(makeStars(7000, 520));
  // ringed gas giant
  const planetMat = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uSun: { value: new THREE.Vector3(-0.6, 0.15, -0.8).normalize() } },
    vertexShader: /* glsl */ `varying vec3 vN; varying vec3 vP; void main(){ vN = normalize(mat3(modelMatrix) * normal); vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
    fragmentShader: /* glsl */ `uniform vec3 uSun; uniform float uTime; varying vec3 vN; varying vec3 vP; ${GLSL_NOISE}
      void main(){ vec3 p = normalize(vP); float b = p.y * 7.0 + fbm(p * 3.0 + vec3(uTime*0.002,0,0)) * 2.5;
        vec3 c = mix(vec3(0.55, 0.32, 0.2), vec3(0.95, 0.78, 0.55), 0.5 + 0.5 * sin(b));
        c = mix(c, vec3(0.35, 0.2, 0.18), smoothstep(0.6, 0.9, fbm(p * 9.0)) * 0.5);
        float l = max(dot(vN, uSun), 0.0); float rim = pow(1.0 - abs(dot(vN, normalize(cameraPosition - vP))), 3.0);
        gl_FragColor = vec4(c * (0.04 + l * 1.1) + vec3(1.0, 0.7, 0.45) * rim * l * 0.6, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const planet = new THREE.Mesh(new THREE.SphereGeometry(60, 96, 64), planetMat);
  planet.position.set(140, -40, -260);
  group.add(planet);
  const ringTex = canvasTexture(1024, 8, (g, w) => {
    for (let x = 0; x < w; x++) {
      const t = x / w;
      const a = (0.25 + 0.75 * Math.abs(Math.sin(t * 40) * Math.sin(t * 13 + 1))) * Math.sin(t * Math.PI);
      g.fillStyle = `rgba(${200 + 40 * Math.sin(t * 20)},${170 + 30 * Math.sin(t * 9)},${140},${a * 0.8})`;
      g.fillRect(x, 0, 1, 8);
    }
  });
  const ringGeo = new THREE.RingGeometry(80, 140, 128, 1);
  const uv = ringGeo.attributes.uv; const p = ringGeo.attributes.position;
  for (let i = 0; i < uv.count; i++) { const r = Math.hypot(p.getX(i), p.getY(i)); uv.setXY(i, (r - 80) / 60, 0.5); }
  const ring = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ map: ringTex, transparent: true, side: THREE.DoubleSide, depthWrite: false, color: new THREE.Color(0.9, 0.85, 0.8) }));
  ring.position.copy(planet.position);
  ring.rotation.set(-1.25, 0.25, 0.3);
  group.add(ring);
  // moon
  const moon = new THREE.Mesh(new THREE.SphereGeometry(9, 48, 32), new THREE.MeshStandardMaterial({ color: '#8a8f99', roughness: 1 }));
  moon.position.set(-150, 70, -170);
  group.add(moon);
  // floating observation platform under the table
  const plat = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 7.5, 0.6, 64), new THREE.MeshStandardMaterial({ color: '#2b3038', metalness: 0.45, roughness: 0.62 }));
  plat.position.y = FLOOR - 0.3;
  plat.name = 'platform';
  group.add(plat);
  const platGlow = new THREE.Mesh(new THREE.TorusGeometry(9.5, 0.05, 8, 128), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.25, 0.8, 1.5) }));
  platGlow.rotation.x = Math.PI / 2; platGlow.position.y = FLOOR;
  platGlow.name = 'platform';
  group.add(platGlow);
  const sun = new THREE.DirectionalLight('#ffe0c0', 1.5);
  sun.position.set(-60, 15, -80);
  group.add(sun);
  group.add(new THREE.HemisphereLight('#7a8cff', '#201028', 0.35));
  const rimL = new THREE.PointLight('#8a6bff', 30, 30, 1.5); rimL.position.set(5, 4, 8); group.add(rimL);
  const dust = makeDust(300, 14, '#c8b8ff', { height: 10, y0: -5, size: 0.04 });
  group.add(dust);
  return base(group, {
    background: new THREE.Color('#000000'),
    exposure: 1.1,
    envIntensity: 0.5,
    update(dt, t) {
      sky.material.uniforms.uTime.value = t;
      planetMat.uniforms.uTime.value = t;
      group.children.forEach((c) => c.isPoints && c.material.uniforms?.uTime && (c.material.uniforms.uTime.value = t));
      planet.rotation.y += dt * 0.004;
      dust.userData.drift(dt, t);
    },
  });
}

// ------------------------------------------------------------------ Twin suns desert
function createDesert() {
  const group = new THREE.Group();
  const sun1 = new THREE.Vector3(-0.55, 0.075, -0.83).normalize();
  const sun2 = new THREE.Vector3(-0.38, 0.14, -0.92).normalize();
  const sky = skyDome(/* glsl */ `
    float h = d.y;
    vec3 zen = vec3(0.10, 0.12, 0.32), mid = vec3(0.62, 0.34, 0.36), hor = vec3(1.0, 0.58, 0.3);
    col = mix(hor, mid, smoothstep(0.0, 0.18, h));
    col = mix(col, zen, smoothstep(0.15, 0.7, h));
    col = mix(col, vec3(0.55, 0.32, 0.22), smoothstep(0.0, -0.1, h));
    float s1 = max(dot(d, uSun1), 0.0), s2 = max(dot(d, uSun2), 0.0);
    col += vec3(1.0, 0.78, 0.5) * (pow(s1, 5000.0) * 3.0 + pow(s1, 300.0) * 0.3 + pow(s1, 12.0) * 0.06);
    col += vec3(1.0, 0.58, 0.38) * (pow(s2, 8000.0) * 2.6 + pow(s2, 400.0) * 0.24 + pow(s2, 14.0) * 0.05);
    float cl = fbm(vec3(d.xz / max(d.y + 0.25, 0.05) * 1.2, uTime * 0.01));
    col = mix(col, col * vec3(1.15, 0.85, 0.8) + vec3(0.15, 0.06, 0.05), smoothstep(0.55, 0.8, cl) * smoothstep(0.02, 0.25, h) * 0.6);
  `, { uSun1: { value: sun1 }, uSun2: { value: sun2 } });
  group.add(sky);
  group.add(makeStars(600, 520, { minY: 0.35, size: 1.1 }));
  // dunes
  const geo = new THREE.PlaneGeometry(700, 700, 220, 220);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  const simplex = (x, z) => Math.sin(x * 0.045 + Math.sin(z * 0.03) * 2.0) * 3.2 + Math.sin(z * 0.06 + x * 0.02) * 2.2 + Math.sin((x + z) * 0.11) * 0.6;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i);
    const r = Math.hypot(x, z);
    const flat = THREE.MathUtils.smoothstep(r, 10, 40);
    p.setY(i, FLOOR + simplex(x, z) * flat * (1 + r * 0.01));
  }
  geo.computeVertexNormals();
  const sandTex = canvasTexture(512, 512, (g, w, h) => {
    g.fillStyle = '#c98f5a'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 9000; i++) { g.fillStyle = `rgba(${150 + Math.random() * 80},${100 + Math.random() * 60},${60 + Math.random() * 30},0.25)`; g.fillRect(Math.random() * w, Math.random() * h, 2, 2); }
    g.strokeStyle = 'rgba(120,70,40,0.18)'; g.lineWidth = 3;
    for (let y = 0; y < h; y += 14) { g.beginPath(); for (let x = 0; x <= w; x += 8) g.lineTo(x, y + Math.sin(x * 0.05 + y) * 4); g.stroke(); }
  }, { repeat: [60, 60] });
  const ground = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: sandTex, color: '#e0a670', roughness: 0.95 }));
  ground.name = 'ground';
  ground.receiveShadow = true;
  group.add(ground);
  // mesas on the horizon
  const rockMat = new THREE.MeshStandardMaterial({ color: '#8a5236', roughness: 1, flatShading: true });
  for (let i = 0; i < 9; i++) {
    const a = -2.2 + i * 0.5 + Math.random() * 0.2;
    const m = new THREE.Mesh(new THREE.CylinderGeometry(12 + Math.random() * 18, 20 + Math.random() * 20, 18 + Math.random() * 20, 7, 3), rockMat);
    const r = 230 + Math.random() * 60;
    m.position.set(Math.cos(a) * r, FLOOR + 4, Math.sin(a) * r);
    const mp = m.geometry.attributes.position;
    for (let k = 0; k < mp.count; k++) mp.setX(k, mp.getX(k) * (0.85 + Math.random() * 0.3));
    m.geometry.computeVertexNormals();
    m.name = 'mesa';
    group.add(m);
  }
  // moisture vaporators
  const metal = new THREE.MeshStandardMaterial({ color: '#b9b2a6', roughness: 0.55, metalness: 0.6 });
  const vapProfile = [[0.9, 0], [0.7, 0.3], [0.35, 0.5], [0.3, 4.5], [0.55, 4.8], [0.55, 5.4], [0.25, 5.6], [0.18, 7.2], [0.05, 7.4]].map(([r, y]) => new THREE.Vector2(r, y));
  for (const [x, z, s] of [[-16, -14, 1.0], [19, -20, 1.2], [-30, 12, 0.9], [26, 18, 1.1]]) {
    const v = new THREE.Group();
    v.name = 'vaporator';
    v.add(new THREE.Mesh(new THREE.LatheGeometry(vapProfile, 20), metal));
    for (let k = 0; k < 3; k++) {
      const fin = new THREE.Mesh(new THREE.BoxGeometry(0.08, 1.4, 1.6), metal);
      fin.position.set(0, 3.6, 0); fin.rotation.y = (k * Math.PI * 2) / 3; fin.translateZ(0.7);
      v.add(fin);
    }
    v.scale.setScalar(s);
    v.position.set(x, FLOOR - 0.2, z);
    v.traverse((o) => { o.castShadow = true; });
    group.add(v);
  }
  // a sunken courtyard pad for the table
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(10, 10.5, 0.4, 64), new THREE.MeshStandardMaterial({ color: '#b48a62', roughness: 0.9 }));
  pad.position.y = FLOOR - 0.15; pad.receiveShadow = true;
  pad.name = 'pad';
  group.add(pad);
  const sunL = new THREE.DirectionalLight('#ffb070', 2.4);
  sunL.position.copy(sun1).multiplyScalar(60);
  sunL.castShadow = true;
  sunL.shadow.mapSize.set(2048, 2048);
  Object.assign(sunL.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, near: 1, far: 140 });
  sunL.shadow.bias = -0.0005;
  group.add(sunL);
  const sunL2 = new THREE.DirectionalLight('#ff7a50', 1.2);
  sunL2.position.copy(sun2).multiplyScalar(60);
  group.add(sunL2);
  group.add(new THREE.HemisphereLight('#8aa0ff', '#c0703a', 0.5));
  const dust = makeDust(600, 20, '#ffd2a0', { height: 4, y0: -4.2, size: 0.05 });
  group.add(dust);
  return base(group, {
    fog: new THREE.Fog('#d58a5a', 60, 420),
    exposure: 0.85,
    envIntensity: 0.55,
    update(dt, t) {
      sky.material.uniforms.uTime.value = t;
      dust.userData.drift(dt * 3, t);
    },
  });
}

// ------------------------------------------------------------------ Hangar bay
function createHangar() {
  const group = new THREE.Group();
  const floorTex = canvasTexture(1024, 1024, (g, w, h) => {
    g.fillStyle = '#2a2e35'; g.fillRect(0, 0, w, h);
    const n = 8, s = w / n;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      const v = 38 + Math.random() * 10;
      g.fillStyle = `rgb(${v},${v + 3},${v + 8})`; g.fillRect(i * s + 3, j * s + 3, s - 6, s - 6);
      if (Math.random() < 0.3) { g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(i * s + s * 0.2, j * s + s * 0.45, s * 0.6, s * 0.1); }
    }
  }, { repeat: [16, 16] });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(160, 160), new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.38, metalness: 0.6 }));
  floor.rotation.x = -Math.PI / 2; floor.position.y = FLOOR; floor.receiveShadow = true;
  group.add(floor);
  const wallMat = new THREE.MeshStandardMaterial({ color: '#3a3f47', roughness: 0.6, metalness: 0.5 });
  const lightMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.6, 1.8, 2.2) });
  const W = 60, D = 46, H = 26;
  // back wall + side walls with ribs
  const back = new THREE.Mesh(new THREE.BoxGeometry(W * 2, H, 1), wallMat); back.position.set(0, FLOOR + H / 2, D); group.add(back);
  for (const sx of [-1, 1]) {
    const side = new THREE.Mesh(new THREE.BoxGeometry(1, H, D * 2), wallMat); side.position.set(sx * W, FLOOR + H / 2, 0); group.add(side);
    for (let z = -D + 6; z < D; z += 9) {
      const rib = new THREE.Mesh(new THREE.BoxGeometry(2.4, H, 2.2), wallMat); rib.position.set(sx * (W - 1.2), FLOOR + H / 2, z); group.add(rib);
      const strip = new THREE.Mesh(new THREE.BoxGeometry(0.3, H * 0.7, 0.3), lightMat); strip.position.set(sx * (W - 2.5), FLOOR + H * 0.45, z); group.add(strip);
    }
  }
  // ceiling with light strips
  const ceil = new THREE.Mesh(new THREE.BoxGeometry(W * 2, 1, D * 2), wallMat); ceil.position.set(0, FLOOR + H, 0); group.add(ceil);
  for (let x = -W + 10; x < W; x += 12) {
    const s = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.2, D * 1.8), lightMat); s.position.set(x, FLOOR + H - 0.6, 0); group.add(s);
  }
  // magnetic shield opening toward -Z with starfield beyond
  const frameMat = new THREE.MeshStandardMaterial({ color: '#4a505a', roughness: 0.5, metalness: 0.6 });
  const top = new THREE.Mesh(new THREE.BoxGeometry(W * 2, 5, 3), frameMat); top.position.set(0, FLOOR + H - 2.5, -D); group.add(top);
  const shieldMat = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 } },
    vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
    fragmentShader: /* glsl */ `uniform float uTime; varying vec2 vUv; ${GLSL_NOISE}
      void main(){ float n = fbm(vec3(vUv * vec2(12.0, 5.0), uTime * 0.15)); float e = pow(1.0 - abs(vUv.y - 0.5) * 2.0, 0.3);
      float lines = 0.5 + 0.5 * sin(vUv.y * 240.0 + uTime * 2.0);
      gl_FragColor = vec4(vec3(0.25, 0.55, 1.0) * (n * 0.5 + 0.08 * lines), (0.05 + n * 0.18) * e); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
  });
  const shield = new THREE.Mesh(new THREE.PlaneGeometry(W * 2, H - 5), shieldMat);
  shield.position.set(0, FLOOR + (H - 5) / 2, -D); group.add(shield);
  const stars = makeStars(5000, 500); group.add(stars);
  // hazard stripe at the opening
  const hazTex = canvasTexture(512, 32, (g, w, h) => { g.fillStyle = '#1a1a1a'; g.fillRect(0, 0, w, h); g.fillStyle = '#d9a520'; for (let x = -32; x < w; x += 32) { g.beginPath(); g.moveTo(x, h); g.lineTo(x + 16, 0); g.lineTo(x + 32, 0); g.lineTo(x + 16, h); g.fill(); } }, { repeat: [12, 1] });
  const haz = new THREE.Mesh(new THREE.PlaneGeometry(W * 2, 1.4), new THREE.MeshStandardMaterial({ map: hazTex, roughness: 0.7 }));
  haz.rotation.x = -Math.PI / 2; haz.position.set(0, FLOOR + 0.01, -D + 2); group.add(haz);
  // cargo crates and a gantry
  const crateMat = new THREE.MeshStandardMaterial({ color: '#59606b', roughness: 0.6, metalness: 0.4 });
  for (const [x, z, s] of [[-22, 14, 3], [-25, 18, 2.2], [24, 20, 3.4], [27, 15, 2], [-30, -10, 2.6], [32, -16, 3]]) {
    const c = new THREE.Mesh(new THREE.BoxGeometry(s, s, s), crateMat); c.position.set(x, FLOOR + s / 2, z); c.castShadow = c.receiveShadow = true; group.add(c);
  }
  // simple shuttle silhouette parked in the distance
  const hull = new THREE.MeshStandardMaterial({ color: '#c9ccd2', roughness: 0.45, metalness: 0.3 });
  const shuttle = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(4, 3.2, 8), hull); body.position.y = 3; shuttle.add(body);
  const cock = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.7, 3, 8), hull); cock.rotation.x = Math.PI / 2; cock.position.set(0, 3, -5); shuttle.add(cock);
  const wingT = new THREE.Mesh(new THREE.BoxGeometry(0.5, 9, 4), hull); wingT.position.set(0, 9, 1); shuttle.add(wingT);
  for (const sx of [-1, 1]) { const w = new THREE.Mesh(new THREE.BoxGeometry(0.5, 8, 4), hull); w.position.set(sx * 3.5, -1.5, 1); w.rotation.z = sx * 0.35; shuttle.add(w); }
  shuttle.position.set(-26, FLOOR + 3, -18); shuttle.rotation.y = 0.8; shuttle.scale.setScalar(1.3);
  shuttle.traverse((o) => { o.castShadow = true; });
  group.add(shuttle);
  // lights
  group.add(new THREE.HemisphereLight('#c8d8ff', '#20242a', 0.9));
  const key = new THREE.DirectionalLight('#e8f0ff', 1.8); key.position.set(8, 30, 12); key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
  Object.assign(key.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 80 }); key.shadow.bias = -0.0005;
  group.add(key);
  const blue = new THREE.PointLight('#4a8cff', 120, 60, 1.4); blue.position.set(0, 4, -30); group.add(blue);
  return base(group, {
    background: new THREE.Color('#000000'),
    fog: new THREE.Fog('#10141a', 40, 160),
    exposure: 1.0,
    envIntensity: 0.8,
    update(dt, t) {
      shieldMat.uniforms.uTime.value = t;
      stars.material.uniforms.uTime.value = t;
    },
  });
}

// ------------------------------------------------------------------ Ice cavern
function createIce() {
  const group = new THREE.Group();
  const caveGeo = new THREE.SphereGeometry(28, 120, 80);
  const cp = caveGeo.attributes.position;
  const v = new THREE.Vector3();
  for (let i = 0; i < cp.count; i++) {
    v.fromBufferAttribute(cp, i);
    const n = Math.sin(v.x * 0.35) * Math.cos(v.z * 0.3) * 2.2 + Math.sin(v.y * 0.5 + v.x * 0.2) * 1.6 + Math.sin(v.z * 0.9 + v.y) * 0.5;
    v.multiplyScalar(1 + n / 28);
    if (v.y < FLOOR) v.y = FLOOR - 0.05 + Math.sin(v.x * 0.3) * 0.15;
    v.y *= v.y > 0 ? 0.55 : 1;
    cp.setXYZ(i, v.x, v.y, v.z);
  }
  caveGeo.computeVertexNormals();
  const iceMat = new THREE.MeshStandardMaterial({ color: '#6f9bb4', roughness: 0.35, metalness: 0.1, side: THREE.BackSide, flatShading: true, emissive: '#06182a', emissiveIntensity: 0.5 });
  group.add(new THREE.Mesh(caveGeo, iceMat));
  // icicles
  const icicleMat = new THREE.MeshStandardMaterial({ color: '#9cc6dc', roughness: 0.15, transparent: true, opacity: 0.8 });
  for (let i = 0; i < 70; i++) {
    const a = Math.random() * Math.PI * 2, r = 8 + Math.random() * 16;
    const len = 1 + Math.random() * 3.5;
    const ic = new THREE.Mesh(new THREE.ConeGeometry(0.15 + Math.random() * 0.25, len, 6), icicleMat);
    ic.rotation.x = Math.PI;
    ic.position.set(Math.cos(a) * r, 11 - r * 0.25 - len / 2, Math.sin(a) * r);
    group.add(ic);
  }
  // snow floor
  const snow = new THREE.Mesh(new THREE.CircleGeometry(30, 64), new THREE.MeshStandardMaterial({ color: '#a9bfcc', roughness: 0.95 }));
  snow.rotation.x = -Math.PI / 2; snow.position.y = FLOOR; snow.receiveShadow = true;
  group.add(snow);
  // outpost light pylons
  const pyMat = new THREE.MeshStandardMaterial({ color: '#7d848e', metalness: 0.6, roughness: 0.4 });
  const lampMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.6, 1.3, 0.9) });
  for (const [x, z] of [[-12, -9], [13, -7], [-10, 11], [11, 12]]) {
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.2, 5, 10), pyMat); pole.position.set(x, FLOOR + 2.5, z); group.add(pole);
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.3, 0.5), lampMat); lamp.position.set(x, FLOOR + 5, z); group.add(lamp);
    const pl = new THREE.PointLight('#ffc98a', 30, 22, 1.6); pl.position.set(x, FLOOR + 4.6, z); group.add(pl);
  }
  group.add(new THREE.HemisphereLight('#9fd0ff', '#2a3a48', 0.45));
  const key = new THREE.DirectionalLight('#dff2ff', 0.9); key.position.set(-5, 20, 6); key.castShadow = true; key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12 }); group.add(key);
  const snowfall = makeDust(900, 20, '#dff2ff', { height: 14, y0: -4.2, size: 0.05 });
  snowfall.userData.drift = (dt) => {
    const a = snowfall.geometry.attributes.position.array;
    for (let i = 0; i < a.length; i += 3) { a[i + 1] -= dt * 0.6; a[i] += Math.sin(a[i + 1] + i) * dt * 0.1; if (a[i + 1] < FLOOR) a[i + 1] = FLOOR + 14; }
    snowfall.geometry.attributes.position.needsUpdate = true;
  };
  group.add(snowfall);
  return base(group, {
    background: new THREE.Color('#0c1a24'),
    fog: new THREE.FogExp2('#2a4558', 0.03),
    exposure: 0.85,
    envIntensity: 0.5,
    update(dt, t) { snowfall.userData.drift(dt, t); },
  });
}

// ------------------------------------------------------------------ Holo grid void
function createVoid() {
  const group = new THREE.Group();
  const gridMat = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uColor: { value: new THREE.Color('#2a9fd8') } },
    vertexShader: /* glsl */ `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */ `uniform float uTime; uniform vec3 uColor; varying vec3 vW;
      float grid(vec2 p, float s){ vec2 g = abs(fract(p / s - 0.5) - 0.5) / fwidth(p / s); return 1.0 - min(min(g.x, g.y), 1.0); }
      void main(){ float d = length(vW.xz); float fade = exp(-d * 0.035);
        float g = grid(vW.xz, 1.0) * 0.35 + grid(vW.xz, 5.0) * 0.8;
        float pulse = smoothstep(0.0, 0.6, sin(d * 0.5 - uTime * 1.5)) * 0.25;
        gl_FragColor = vec4(uColor * (g * (1.0 + pulse) + 0.02) * fade * 1.6, 1.0); }`,
  });
  const grid = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), gridMat);
  grid.rotation.x = -Math.PI / 2; grid.position.y = FLOOR;
  group.add(grid);
  const ringMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.4, 1.4, 2.4), transparent: true, opacity: 0.6 });
  const rings = [];
  for (let i = 0; i < 3; i++) {
    const r = new THREE.Mesh(new THREE.TorusGeometry(10 + i * 4, 0.025, 6, 160), ringMat);
    r.rotation.x = Math.PI / 2; r.position.y = FLOOR + 0.02;
    group.add(r); rings.push(r);
  }
  group.add(new THREE.HemisphereLight('#9fdcff', '#05101a', 0.6));
  const key = new THREE.DirectionalLight('#ffffff', 1.0); key.position.set(4, 12, 6); group.add(key);
  const dust = makeDust(500, 16, '#5fd0ff', { height: 10, y0: -4, size: 0.04 });
  group.add(dust);
  return base(group, {
    background: new THREE.Color('#010407'),
    fog: new THREE.FogExp2('#010407', 0.02),
    exposure: 1.0,
    envIntensity: 0.4,
    update(dt, t) {
      gridMat.uniforms.uTime.value = t;
      rings.forEach((r, i) => { r.position.y = FLOOR + 0.02 + Math.sin(t * 0.6 + i) * 0.4 + i * 1.2; r.rotation.z = t * 0.05 * (i % 2 ? 1 : -1); });
      dust.userData.drift(dt, t);
    },
  });
}

// ------------------------------------------------------------------ downloaded scenes (blender/import_scene.py)
// public/environments/<id>.glb, already placed so the board stands on its floor at the room's centre.
// cfg: lighting mood { sky, ground, hemi, key, keyIntensity, accents: [[colour, intensity, x, y, z]], bg, fog,
// exposure, envIntensity, maxDistance, unlit (scenes with lighting baked into their textures), dust,
// cullBack (default true: single-sided walls so near walls drop away from the orbiting camera),
// base (borrow another set's sky, ground and lights, e.g. 'space' outside a bridge's windows) with hide: [part names],
// skyboxScale (pull a scene's own far skybox in so it sits inside the camera's view distance),
// emissive (scale the scene's self-lit surfaces, e.g. glowing wall panels) }.
function glbSet(id, cfg = {}) {
  return (ctx) => {
    const group = new THREE.Group();
    const under = cfg.base ? ENVIRONMENTS[cfg.base].create(ctx) : null;
    if (under) {
      group.add(under.group);
      const hide = new Set(cfg.hide || []);
      under.group.traverse((o) => { if (hide.has(o.name)) o.visible = false; });
    }
    new GLTFLoader().load(import.meta.env.BASE_URL + `environments/${id}.glb`, (gltf) => {
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        const sky = mats.some((m) => /skybox/i.test(m.name));
        const next = mats.map((m) => {
          if (cfg.unlit || sky) {
            const b = new THREE.MeshBasicMaterial({ map: m.map, color: m.color, transparent: m.transparent, alphaTest: m.alphaTest,
              opacity: m.opacity, side: m.side, vertexColors: m.vertexColors, fog: !sky });
            m.dispose();
            return b;
          }
          if ('envMapIntensity' in m) m.envMapIntensity = cfg.envMap ?? 0.5;
          if (cfg.emissive !== undefined && 'emissiveIntensity' in m) m.emissiveIntensity *= cfg.emissive;
          return m;
        });
        // dollhouse: walls between the orbiting camera and the board show their back faces and vanish
        if (cfg.cullBack !== false && !sky) for (const m of next) m.side = THREE.FrontSide;
        o.material = Array.isArray(o.material) ? next : next[0];
        if (sky) {
          o.scale.setScalar(cfg.skyboxScale ?? 1);
          o.renderOrder = -9;
          for (const m of next) { m.depthWrite = false; m.side = THREE.DoubleSide; }
        }
        o.receiveShadow = !cfg.unlit && !sky;
        o.layers.set(1);
      });
      if (under) gltf.scene.position.y = 0.03;   // sit just above the borrowed ground
      group.add(gltf.scene);
    }, undefined, (e) => console.warn('scene set failed to load', id, e));
    if (!under || cfg.lights) {
      group.add(new THREE.HemisphereLight(cfg.sky ?? '#cfe0ff', cfg.ground ?? '#3a3028', cfg.hemi ?? 0.6));
      const key = new THREE.SpotLight(cfg.key ?? '#fff1dc', cfg.keyIntensity ?? 140, 40, Math.PI / 5, 0.6, 1.6);
      key.position.set(2.5, 11, 4);
      key.target.position.set(0, 0, 0);
      key.castShadow = true;
      key.shadow.mapSize.set(1024, 1024);
      key.shadow.bias = -0.0004;
      group.add(key, key.target);
    }
    for (const [colour, intensity, x, y, z] of cfg.accents || []) {
      const l = new THREE.PointLight(colour, intensity, 40, 1.5);
      l.position.set(x, y, z);
      group.add(l);
    }
    const dust = cfg.dust ? makeDust(500, 16, cfg.dust, { height: 13, y0: FLOOR, size: 0.035 }) : null;
    if (dust) group.add(dust);
    const fog = cfg.fog === undefined ? under?.fog ?? null : cfg.fog ? new THREE.FogExp2(cfg.fogColor ?? cfg.bg ?? '#06080b', cfg.fog) : null;
    return base(group, {
      background: cfg.bg ? new THREE.Color(cfg.bg) : under?.background ?? new THREE.Color('#06080b'),
      fog,
      exposure: cfg.exposure ?? under?.exposure ?? 1.0,
      envIntensity: cfg.envIntensity ?? under?.envIntensity ?? 0.5,
      maxDistance: cfg.maxDistance ?? 22,
      update(dt, t) { under?.update(dt, t); dust?.userData.drift(dt, t); },
    });
  };
}

// ------------------------------------------------------------------ HDRI sets
// public/environments/hdri/<id>.hdr: a 360° panorama wrapped round a dome whose lower half is pressed flat into a floor,
// so the table stands on the ground in the picture; the panorama also lights the scene. cfg: height (how far above the
// floor the picture was taken, in game units; larger magnifies the floor), radius, yaw (degrees: 0 puts the middle of
// the picture behind the board as seen from the light side), exposure, envIntensity, hemi, key, keyIntensity,
// accents, maxDistance, dust.
function hdriSet(id, cfg = {}) {
  return (ctx) => {
    const group = new THREE.Group();
    let disposed = false;
    const env = base(group, {
      background: new THREE.Color(cfg.bg ?? '#000000'),
      exposure: cfg.exposure ?? 1.0,
      envIntensity: cfg.envIntensity ?? 0.6,
      maxDistance: cfg.maxDistance ?? 24,
      environment: null,
    });
    new HDRLoader().load(import.meta.env.BASE_URL + `environments/hdri/${id}.hdr`, (tex) => {
      if (disposed) { tex.dispose(); return; }
      tex.mapping = THREE.EquirectangularReflectionMapping;
      // mipmaps + anisotropy keep the stretched floor crisp at grazing angles instead of shimmering
      tex.generateMipmaps = true;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.anisotropy = ctx.renderer.capabilities.getMaxAnisotropy();
      tex.needsUpdate = true;
      const height = cfg.height ?? 7;
      const sky = new GroundedSkybox(tex, height, cfg.radius ?? 60);
      sky.position.y = FLOOR + height;
      sky.rotation.y = THREE.MathUtils.degToRad(90 + (cfg.yaw ?? 0));
      sky.material.fog = false;
      sky.renderOrder = -9;
      sky.layers.set(1);
      group.add(sky);
      env.environment = tex;
      ctx.scene.environment = tex;
      ctx.scene.environmentRotation.y = sky.rotation.y;
    }, undefined, (e) => console.warn('HDRI set failed to load', id, e));
    // the table's shadow on the pictured floor
    const catcher = new THREE.Mesh(new THREE.CircleGeometry(24, 48), new THREE.ShadowMaterial({ opacity: cfg.shadow ?? 0.35 }));
    catcher.rotation.x = -Math.PI / 2;
    catcher.position.y = FLOOR + 0.01;
    catcher.receiveShadow = true;
    group.add(catcher);
    group.add(new THREE.HemisphereLight(cfg.sky ?? '#ffffff', cfg.ground ?? '#404040', cfg.hemi ?? 0.35));
    const key = new THREE.SpotLight(cfg.key ?? '#fff1dc', cfg.keyIntensity ?? 110, 40, Math.PI / 5, 0.6, 1.6);
    key.position.set(2.5, 11, 4);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.bias = -0.0004;
    group.add(key, key.target);
    for (const [colour, intensity, x, y, z] of cfg.accents || []) {
      const l = new THREE.PointLight(colour, intensity, 40, 1.5);
      l.position.set(x, y, z);
      group.add(l);
    }
    const dust = cfg.dust ? makeDust(500, 16, cfg.dust, { height: 13, y0: FLOOR, size: 0.035 }) : null;
    if (dust) group.add(dust);
    env.update = (dt, t) => dust?.userData.drift(dt, t);
    env.dispose = () => { disposed = true; disposeGroup(group); };
    return env;
  };
}

export function setDustVisible(env, on) {
  env.group.traverse((o) => { if (o.userData?.isDust) o.visible = on; });
}
