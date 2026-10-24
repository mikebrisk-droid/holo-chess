import * as THREE from 'three';

// Shared uniforms every holo material reads (time + global look settings).
export const holoGlobals = {
  uTime: { value: 0 },
  uFlicker: { value: 0.5 },
  uTint: { value: 0.35 },
  uOpacity: { value: 0.88 },
};

const NOISE = /* glsl */ `
  float hash13(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
  float hash11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
  float vnoise(vec3 p) {
    vec3 i = floor(p); vec3 f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash13(i), hash13(i + vec3(1,0,0)), f.x), mix(hash13(i + vec3(0,1,0)), hash13(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(hash13(i + vec3(0,0,1)), hash13(i + vec3(1,0,1)), f.x), mix(hash13(i + vec3(0,1,1)), hash13(i + vec3(1,1,1)), f.x), f.y), f.z);
  }
`;

const VERT = /* glsl */ `
  uniform float uTime;
  uniform float uPhase;
  uniform float uBreath;
  uniform float uGlitch;
  uniform float uFlicker;
  varying vec3 vColor;
  varying vec3 vNormalW;
  varying vec3 vPosW;
  varying float vLocalY;
  varying vec2 vUv;
  #include <morphtarget_pars_vertex>
  ${NOISE}
  void main() {
    // action-pose morph targets (windup / strike), when the figure has them
    vec3 objectNormal = vec3(normal);
    vec3 transformed = vec3(position);
    #include <morphnormal_vertex>
    #include <morphtarget_vertex>
    vec3 pos = transformed;
    vUv = uv;
    #ifdef USE_COLOR
      vColor = color.rgb;
    #else
      vColor = vec3(1.0);
    #endif
    // breathing: gentle chest expansion that fades toward the feet
    float b = sin(uTime * 1.7 + uPhase * 6.2831) * uBreath;
    float k = smoothstep(0.05, 0.6, position.y);
    pos.xz *= 1.0 + b * 0.018 * k;
    pos.y *= 1.0 + b * 0.008;
    vec4 wp = modelMatrix * vec4(pos, 1.0);
    // hologram glitch: occasional horizontal slice offsets
    float slice = floor(wp.y * 22.0);
    float tick = floor(uTime * 9.0 + uPhase * 13.0);
    float g = step(0.965, hash11(slice * 7.13 + tick * 3.7)) * step(0.55, hash11(tick + uPhase * 91.0));
    wp.x += g * (uGlitch * uFlicker) * 0.045 * (hash11(slice + tick) - 0.5) * 2.0;
    vPosW = wp.xyz;
    vNormalW = mat3(modelMatrix) * objectNormal;
    vLocalY = position.y;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uPhase;
  uniform vec3 uTeam;
  uniform float uTint;
  uniform float uOpacity;
  uniform float uFlicker;
  uniform float uDissolve;
  uniform float uHighlight;
  uniform float uDanger;
  uniform float uGlowMat;
  uniform float uScale;
  uniform sampler2D uMap;
  uniform float uHasMap;
  uniform float uAutoGlow;
  varying vec3 vColor;
  varying vec3 vNormalW;
  varying vec3 vPosW;
  varying float vLocalY;
  varying vec2 vUv;
  ${NOISE}
  void main() {
    vec3 baseCol = vColor;
    float texGlow = 0.0;
    if (uHasMap > 0.5) {
      vec3 tx = texture2D(uMap, vUv).rgb;
      baseCol *= tx;
      if (uAutoGlow > 0.5) {
        float mx = max(tx.r, max(tx.g, tx.b)), mn = min(tx.r, min(tx.g, tx.b));
        float sat = (mx - mn) / max(mx, 1e-4);
        texGlow = smoothstep(0.55, 0.9, mx) * smoothstep(0.45, 0.8, sat);
      }
    }
    float nl = length(vNormalW);
    vec3 N = nl > 1e-6 ? vNormalW / nl : vec3(0.0, 1.0, 0.0);
    if (!gl_FrontFacing) N = -N;
    vec3 V = normalize(cameraPosition - vPosW);
    float ndv = clamp(dot(N, V), 0.0, 1.0);
    float fres = pow(1.0 - ndv, 2.4);

    // dissolve (materialise / derez)
    float dn = vnoise(vPosW * 16.0) * 0.7 + vnoise(vPosW * 41.0) * 0.3;
    float edge = 0.0;
    if (uDissolve > 0.001) {
      float th = uDissolve * 1.15 - 0.05 + (vLocalY / max(uScale, 0.01)) * 0.0;
      if (dn < th) discard;
      edge = 1.0 - smoothstep(0.0, 0.07, dn - th);
    }

    vec3 teamGlow = uTeam;
    if (uDanger > 0.0) teamGlow = mix(uTeam, vec3(1.0, 0.18, 0.12), uDanger * (0.6 + 0.4 * sin(uTime * 9.0)));

    // projector flicker: fast shimmer + occasional brown-out
    float tick = floor(uTime * 12.0 + uPhase * 17.0);
    float brown = step(0.93, hash11(tick * 1.31 + uPhase * 7.0));
    float flick = 1.0 - uFlicker * (0.06 * sin(uTime * 61.0 + uPhase * 40.0) + 0.28 * brown);

    // scanlines in world space (fine) + slow bright sweep travelling up
    float scan = 0.5 + 0.5 * sin((vPosW.y * 120.0 - uTime * 6.0));
    float sweepP = fract(vPosW.y * 0.55 - uTime * 0.32 + uPhase);
    float sweep = smoothstep(0.0, 0.03, sweepP) * (1.0 - smoothstep(0.03, 0.09, sweepP));

    vec3 col;
    float alpha;
    if (uGlowMat > 0.5) {
      col = baseCol * 1.9 + teamGlow * 0.15;
      alpha = 1.0;
    } else {
      float lum = dot(baseCol, vec3(0.299, 0.587, 0.114));
      vec3 tinted = mix(baseCol, teamGlow * (lum * 1.55 + 0.12), uTint * (1.0 - texGlow));
      vec3 L = normalize(vec3(0.35, 0.85, 0.4));
      float diff = dot(N, L) * 0.5 + 0.5;
      float topLight = N.y * 0.5 + 0.5;
      col = tinted * (0.32 + 0.78 * diff * diff + 0.15 * topLight);
      col += teamGlow * fres * 1.35;
      col *= 0.86 + 0.14 * scan;
      col += teamGlow * sweep * 0.35;
      alpha = uOpacity * (0.82 + 0.18 * scan) + fres * 0.35;
      col += baseCol * texGlow * 2.6;
      alpha = mix(alpha, 1.0, texGlow);
    }
    col += teamGlow * uHighlight * (0.32 + 0.18 * sin(uTime * 6.0)) * (0.4 + fres);
    col += teamGlow * edge * 3.5;
    col *= flick;
    col = clamp(col, 0.0, 64.0);
    gl_FragColor = vec4(col, clamp(alpha, 0.0, 1.0));
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

export function createHoloMaterial({ team, glow = false, phase = Math.random(), map = null, hasColor = true, autoGlow = false }) {
  return new THREE.ShaderMaterial({
    uniforms: {
      uTime: holoGlobals.uTime,
      uFlicker: holoGlobals.uFlicker,
      uTint: holoGlobals.uTint,
      uOpacity: holoGlobals.uOpacity,
      uPhase: { value: phase },
      uBreath: { value: 1 },
      uGlitch: { value: 1 },
      uTeam: { value: new THREE.Color(team) },
      uDissolve: { value: 0 },
      uHighlight: { value: 0 },
      uDanger: { value: 0 },
      uGlowMat: { value: glow ? 1 : 0 },
      uScale: { value: 1 },
      uMap: { value: map },
      uHasMap: { value: map ? 1 : 0 },
      uAutoGlow: { value: autoGlow ? 1 : 0 },
    },
    vertexShader: VERT,
    fragmentShader: FRAG,
    vertexColors: hasColor,
    transparent: true,
    depthWrite: true,
    side: THREE.FrontSide,
  });
}

// Solid "painted miniature" look: standard PBR + team rim light + dissolve, sharing the same uniform names.
export function createSolidMaterial({ team, glow = false, phase = Math.random(), map = null, hasColor = true, autoGlow = false }) {
  const uniforms = {
    uTime: holoGlobals.uTime,
    uPhase: { value: phase },
    uTeam: { value: new THREE.Color(team) },
    uDissolve: { value: 0 },
    uHighlight: { value: 0 },
    uDanger: { value: 0 },
    uBreath: { value: 1 },
    uGlitch: { value: 0 },
    uGlowMat: { value: glow ? 1 : 0 },
    uScale: { value: 1 },
    uAutoGlow: { value: autoGlow && map ? 1 : 0 },
  };
  let mat;
  if (glow) {
    mat = new THREE.MeshBasicMaterial({ vertexColors: hasColor, map, color: new THREE.Color(1.7, 1.7, 1.7) });
  } else {
    mat = new THREE.MeshStandardMaterial({ vertexColors: hasColor, map, roughness: 0.62, metalness: 0.05, envMapIntensity: 0.55 });
  }
  mat.userData.uniforms = uniforms;
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vPosW2;\nvarying vec3 vNrmW2;\nuniform float uTime; uniform float uPhase; uniform float uBreath;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        float bb = sin(uTime * 1.7 + uPhase * 6.2831) * uBreath;
        transformed.xz *= 1.0 + bb * 0.018 * smoothstep(0.05, 0.6, position.y);`)
      .replace('#include <worldpos_vertex>', `#include <worldpos_vertex>
        vPosW2 = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vNrmW2 = mat3(modelMatrix) * ${glow ? 'normal' : 'objectNormal'};`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
        varying vec3 vPosW2; varying vec3 vNrmW2;
        uniform vec3 uTeam; uniform float uDissolve; uniform float uHighlight; uniform float uDanger; uniform float uTime; uniform float uAutoGlow;
        ${NOISE}`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
        float dn2 = vnoise(vPosW2 * 16.0) * 0.7 + vnoise(vPosW2 * 41.0) * 0.3;
        float edge2 = 0.0;
        if (uDissolve > 0.001) { float th2 = uDissolve * 1.15 - 0.05; if (dn2 < th2) discard; edge2 = 1.0 - smoothstep(0.0, 0.07, dn2 - th2); }`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        if (uAutoGlow > 0.5) {
          vec3 dc = diffuseColor.rgb;
          float mx2 = max(dc.r, max(dc.g, dc.b)), mn2 = min(dc.r, min(dc.g, dc.b));
          float g2 = smoothstep(0.55, 0.9, mx2) * smoothstep(0.45, 0.8, (mx2 - mn2) / max(mx2, 1e-4));
          totalEmissiveRadiance += dc * g2 * 3.0;
        }`)
      .replace('#include <opaque_fragment>', `
        vec3 tg = uTeam;
        if (uDanger > 0.0) tg = mix(uTeam, vec3(1.0, 0.18, 0.12), uDanger * (0.6 + 0.4 * sin(uTime * 9.0)));
        vec3 nn2 = length(vNrmW2) > 1e-6 ? normalize(vNrmW2) : vec3(0.0, 1.0, 0.0);
        float fr2 = pow(1.0 - clamp(dot(nn2, normalize(cameraPosition - vPosW2)), 0.0, 1.0), 3.0);
        outgoingLight += tg * fr2 * 0.3 + tg * uHighlight * (0.25 + 0.15 * sin(uTime * 6.0)) + tg * edge2 * 3.0;
        #include <opaque_fragment>`);
  };
  return mat;
}

export function materialUniforms(mat) {
  return mat.uniforms || mat.userData.uniforms;
}
