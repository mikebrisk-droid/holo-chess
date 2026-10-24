// How each figure gets about the board. Lengths are fractions of the figure's height, angles are radians, times seconds.
//
// rig: where the figure bends — hip: top of the legs (they step and plant their feet below it; omit for no legs),
//   neck: where the head or turret turns on its own, foot: top of the rigid foot (the ankle), side: half-width of the
//   band between the left and right leg, pz: depth of the hip and neck pivots (+ forward). knees: the legs bend at
//   hip, knee and ankle (else they stay stiff, as a chicken walker's or under a robe); legX: the outer edge of the
//   thighs, beyond which hanging hands aren't taken for legs. Figures without legs move whole.
// legs: how firmly the feet plant (1 = planted; below 1 the hem of a robe or cape swishes instead).
// stride: ground covered per step. step: seconds per step. maxTime: a long walk lengthens its strides (up to a third
//   longer), then quickens, to finish within this.
// lift: foot lift. bob: the body rises mid-step. dip: it sinks as each foot lands. sway: side-to-side roll over the
//   standing foot. shift: side-to-side slide. twist: shoulder counter-twist. lean: forward lean on the move (- leans
//   back). nod: forward pitch kick at each footfall. headNod: the head (above rig.neck) bobs forward each step.
//   lurch: 0 = an even pace, 1 = the body stops dead at every footfall.
//   Jointed legs only: crouch: the body sinks this low on the move, knees soft; hipDrop: the swinging leg's hip drops
//   (radians); hipTwist: and turns forward with it. A jointed stride is at most 0.85 of the leg's length.
//   swing: [left, right] how far each arm swings (radians), for figures that walk on their own skeleton — a hand
//   holding a weapon keeps it steady. Those figures' walk cycles are baked from these settings in Blender
//   (node tools/export-gaits.mjs, then rebuild the figure); their stride comes from the cycle.
// roll: rolls along rather than stepping (sway becomes a waddle). hover: floats this high while moving. spin: turns
//   about itself this far on the way (whole turns, so it arrives facing the same way). hop: hops with both feet this
//   high instead of stepping. wiggle: a slither's side-to-side yaw.
// stomp: footfall weight, 0..1 (dust, a tremor through nearby figures, a thud). sound: footfall sound (audio.step).
// headLead: the head turns toward a new heading first, by up to this angle, and the body follows.
// turnStep: the feet step round when turning on the spot. idle: what fidgets at rest — 'body' twists above the hips,
//   'head' turns the head or turret, 'none'.
// leap (knights): crouch before take-off, tuck of the legs in the air, pitch forward in the air, spin (turns in the
//   air), land (squash on landing).
const BASE = {
  rig: null, legs: 1, stride: 0.42, step: 0.3, maxTime: 2.4,
  lift: 0.05, bob: 0.015, dip: 0, sway: 0.03, shift: 0.008, twist: 0.04, lean: 0.04, nod: 0, headNod: 0, lurch: 0,
  crouch: 0.01, hipDrop: 0.05, hipTwist: 0.07, swing: [0.3, 0.3],
  roll: false, hover: 0, spin: 0, hop: 0, wiggle: 0,
  stomp: 0, sound: null, headLead: 0, turnStep: true, idle: 'body',
  leap: { crouch: 0.08, tuck: 0.06, pitch: 0.15, spin: 0, land: 0.06 },
};

export const GAITS = {
  // the chicken walker: slow high steps, the body stopping dead at each stomp, the head rocking on top and swinging
  // round to look before the legs follow
  atst: {
    rig: { hip: 0.47, neck: 0.56, foot: 0.07, side: 0.04, pz: 0.02 },
    stride: 0.42, step: 0.55, maxTime: 3.4, lift: 0.13, bob: 0, dip: 0.035, sway: 0.075, shift: 0.012, twist: 0.03,
    lean: 0, nod: 0.06, lurch: 0.85, stomp: 1, sound: 'walker', headLead: 0.9, idle: 'head',
  },
  // rolls on his treads with a side-to-side waddle, leaning back; the dome swivels to look first
  r2d2: {
    rig: { hip: 0, neck: 0.74 }, legs: 0, roll: true, stride: 0.6, step: 0.3, sway: 0.08, shift: 0, twist: 0,
    lean: -0.1, bob: 0, headLead: 1.4, turnStep: false, idle: 'head',
  },
  // tall and loose-limbed, long easy strides
  k2so: { rig: { hip: 0.53, foot: 0.12, legX: 0.13, knees: true }, stride: 0.5, step: 0.34, lift: 0.05, bob: 0.012, sway: 0.03, twist: 0.07, lean: 0.06, lurch: 0.1, sound: 'clank' },
  // a crisp march: even steps, no swagger
  trooper: { rig: { hip: 0.42, foot: 0.07, legX: 0.14, knees: true }, swing: [0.04, 0.04], stride: 0.38, step: 0.27, lift: 0.05, bob: 0.014, sway: 0.012, shift: 0.004, twist: 0, lean: 0.02, lurch: 0.3 },
  // jerky stiff-legged droid steps, leaning forward, head bobbing
  b1: { rig: { hip: 0.5, foot: 0.06, legX: 0.09, knees: true }, swing: [0.04, 0.04], stride: 0.36, step: 0.25, lift: 0.04, bob: 0.02, sway: 0.03, twist: 0, lean: 0.07, nod: 0.05, lurch: 0.5, sound: 'clank' },
  // heavy rolling stomp
  b2: {
    rig: { hip: 0.45, foot: 0.07, legX: 0.16, knees: true }, swing: [0.1, 0.1], stride: 0.36, step: 0.4, lift: 0.05, bob: 0.008, dip: 0.022, sway: 0.055, shift: 0.015, twist: 0.06,
    lean: 0.02, lurch: 0.5, stomp: 0.45, sound: 'stomp', leap: { crouch: 0.06, tuck: 0.04, pitch: 0.05, spin: 0, land: 0.12 },
  },
  // short, stiff, fussy little steps with a waddle
  c3po: { rig: { hip: 0.41, foot: 0.07, legX: 0.13, knees: true }, swing: [0.15, 0.15], stride: 0.22, step: 0.22, lift: 0.022, bob: 0.006, sway: 0.05, shift: 0.008, twist: 0, lean: 0, lurch: 0.4 },
  // a loose swagger
  han: { rig: { hip: 0.44, foot: 0.07, legX: 0.135, knees: true }, stride: 0.46, step: 0.32, lift: 0.05, bob: 0.014, sway: 0.035, shift: 0.008, twist: 0.11, lean: 0.02 },
  // big lumbering strides
  chewbacca: {
    rig: { hip: 0.37, foot: 0.06, legX: 0.15, knees: true }, stride: 0.48, step: 0.4, lift: 0.06, bob: 0.02, dip: 0.015, sway: 0.065, shift: 0.016, twist: 0.08,
    lean: 0.05, stomp: 0.3, sound: 'thud', leap: { crouch: 0.1, tuck: 0.06, pitch: 0.1, spin: 0, land: 0.1 },
  },
  // a loose, bouncing lope, long arms swinging and the head bobbing like a bird's
  jarjar: {
    rig: { hip: 0.42, neck: 0.8, foot: 0.06, legX: 0.14, knees: true }, swing: [0.4, 0.4], stride: 0.48, step: 0.3, lift: 0.08, bob: 0.035, sway: 0.03, shift: 0.006, twist: 0.04,
    lean: 0.02, headNod: 0.12,
    leap: { crouch: 0.1, tuck: 0.1, pitch: -0.2, spin: Math.PI * 2, land: 0.12 },
  },
  // hunched and stalking
  grievous: {
    rig: { hip: 0.44, foot: 0.1, legX: 0.18, knees: true }, swing: [0.05, 0.05], stride: 0.44, step: 0.32, lift: 0.05, bob: 0.012, sway: 0.03, twist: 0.06, lean: 0.12, lurch: 0.15, sound: 'clank',
    leap: { crouch: 0.14, tuck: 0.05, pitch: 0.35, spin: 0, land: 0.08 },
  },
  // a low, quick prowl
  maul: { rig: { hip: 0.4 }, swing: [0.1, 0.08], legs: 0.8, stride: 0.46, step: 0.28, lift: 0.05, bob: 0.01, sway: 0.02, twist: 0.1, lean: 0.1 },
  // angry, heavy strides
  kylo: { rig: { hip: 0.37 }, swing: [0.12, 0.04], legs: 0.7, stride: 0.46, step: 0.32, lift: 0.04, dip: 0.012, sway: 0.03, twist: 0.08, lean: 0.08, lurch: 0.2, stomp: 0.12, sound: 'thud' },
  // slow, deliberate, upright; the cape swings
  vader: {
    rig: { hip: 0.4 }, swing: [0.25, 0.04], legs: 0.55, stride: 0.38, step: 0.48, maxTime: 3.0, lift: 0.035, bob: 0.006, dip: 0.008, sway: 0.015,
    twist: 0.02, lean: 0, lurch: 0.25, stomp: 0.1, sound: 'thud',
  },
  // calm and measured, robe swishing
  obiwan: { rig: { hip: 0.4 }, swing: [0.25, 0.05], legs: 0.5, stride: 0.42, step: 0.32, lift: 0.04, bob: 0.012, sway: 0.025, twist: 0.05, lean: 0.02 },
  // light, quick and springy
  ahsoka: { rig: { hip: 0.49, foot: 0.08, legX: 0.14, knees: true }, swing: [0.06, 0.06], stride: 0.48, step: 0.26, lift: 0.06, bob: 0.02, sway: 0.03, shift: 0.008, twist: 0.08, lean: 0.06 },
  // a slow hunched shuffle
  sidious: { rig: { hip: 0.42 }, swing: [0.05, 0.05], legs: 0.25, stride: 0.24, step: 0.42, maxTime: 3.0, lift: 0.015, bob: 0.004, sway: 0.035, shift: 0.006, twist: 0.02, lean: 0.1, lurch: 0.3 },
  // a hobble, rocking side to side
  yoda: { rig: { hip: 0.3 }, swing: [0.08, 0.08], legs: 0.4, stride: 0.28, step: 0.3, lift: 0.02, bob: 0.02, sway: 0.09, shift: 0.02, twist: 0.05, lean: 0.06, lurch: 0.2 },
  // toddles: tiny quick steps and a big waddle
  grogu: { rig: { hip: 0.22 }, swing: [0.1, 0.1], legs: 0.3, stride: 0.18, step: 0.2, maxTime: 2.2, lift: 0.02, bob: 0.03, sway: 0.14, shift: 0.02, twist: 0.03, lean: 0.04 },
  // floats up off its stand and turns as it drifts
  deathstar: { legs: 0, roll: true, hover: 0.12, spin: Math.PI * 2, stride: 0.8, step: 0.55, sway: 0.02, shift: 0, twist: 0, lean: 0, bob: 0, turnStep: false, idle: 'none' },

  // dejarik creatures
  crawler: { legs: 0, stride: 0.25, step: 0.13, bob: 0.012, sway: 0.04, twist: 0.1, lean: 0.08, leap: { crouch: 0.1, tuck: 0, pitch: 0.2, spin: 0, land: 0.08 } },
  fangbeast: { legs: 0, stride: 0.4, step: 0.3, bob: 0.015, dip: 0.01, sway: 0.02, twist: 0.06, lean: 0.06, leap: { crouch: 0.14, tuck: 0, pitch: 0.35, spin: 0, land: 0.1 } },
  hopper: { legs: 0, hop: 0.2, stride: 0.55, step: 0.4, sway: 0, twist: 0, lean: 0.08, leap: { crouch: 0.16, tuck: 0, pitch: 0.2, spin: 0, land: 0.14 } },
  monnok: { legs: 0, stride: 0.3, step: 0.2, bob: 0.01, sway: 0.05, twist: 0.08, lean: 0 },
  savrip: { rig: { hip: 0.32 }, legs: 0.6, stride: 0.42, step: 0.42, dip: 0.02, sway: 0.08, shift: 0.02, twist: 0.08, lean: 0.08, stomp: 0.4, sound: 'thud' },
  shaman: { rig: { hip: 0.34, foot: 0.06, legX: 0.12, knees: true }, stride: 0.4, step: 0.3, lift: 0.07, bob: 0.02, sway: 0.05, twist: 0.06, lean: 0.06, lurch: 0.3 },
  strider: { rig: { hip: 0.37 }, stride: 0.5, step: 0.42, dip: 0.02, sway: 0.08, shift: 0.02, twist: 0.06, lean: 0.08, stomp: 0.4, sound: 'thud' },
  towerworm: { legs: 0, roll: true, stride: 0.5, step: 0.5, bob: 0.02, sway: 0.05, shift: 0.015, twist: 0, wiggle: 0.18, lean: 0, turnStep: false },
  wraith: { legs: 0, roll: true, hover: 0.06, stride: 0.6, step: 0.6, bob: 0.02, sway: 0.04, shift: 0.01, twist: 0.04, lean: 0.12, turnStep: false },
};
GAITS.emperor = GAITS.sidious;

export function gaitFor(meta = {}) {
  const g = GAITS[meta.id] || {};
  const out = { ...BASE, ...g, rig: g.rig ? { neck: 9, foot: 0.04, side: 0.02, pz: 0, legX: 9, ...g.rig } : null, leap: { ...BASE.leap, ...g.leap } };
  if (out.rig?.knees) out.stride = Math.min(out.stride, 0.85 * (out.rig.hip - out.rig.foot));
  return out;
}
