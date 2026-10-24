// How each figure fights when it captures. type: saber | blaster | cannon | lightning | choke | push | zap | punch | booma | bite | superlaser
// Optional flags: dual (two sabers), staff (double-bladed), multi (four arms), alt (sometimes uses another attack),
// spin (whirls through the finishing slash), arc: [start, end] heights of the slash as a fraction of the figure,
// muzzle: [forward, height, side] where shots / lightning leave, as fractions of the figure's height (side + = its left),
// alternate (shots swap arms), roar (punch opens with a roar), sideways (how far a punch knocks the victim aside),
// acrobat (somersaults in to attack), blade: { part, len } a blade the game ignites from that hilt part for the fight,
// chop (the finishing blow is a vertical overhead cut rather than a sweep).
// Figures with baked action poses (windup / swing / strike morphs) move their arms through each attack.
export const COMBAT = {
  vader: { type: 'saber', color: '#ff2418', alt: 'choke', chop: true, arc: [1.05, 0.2] }, // Djem So overhead chop
  maul: { type: 'saber', color: '#ff2418', staff: true, spin: true, arc: [0.62, 0.5] },   // whirling saberstaff
  ahsoka: { type: 'saber', color: '#a6f24e', dual: true, spin: true, arc: [0.72, 0.5] }, // Jar'Kai: spinning level sweeps
  luke: { type: 'saber', color: '#4aa8ff' },
  anakin: { type: 'saber', color: '#4aa8ff' },
  obiwan: { type: 'saber', color: '#4aa8ff' },
  kylo: { type: 'saber', color: '#ff2418' },
  rey: { type: 'saber', color: '#ffd23a' },
  kanan: { type: 'saber', color: '#4aa8ff' },
  ezra: { type: 'saber', color: '#4aa8ff' },
  grievous: { type: 'saber', color: '#3d8bff', multi: true },
  sidious: { type: 'lightning', color: '#6fb8ff', muzzle: [0.36, 0.66, 0.16] },
  emperor: { type: 'lightning', color: '#6fb8ff' },
  trooper: { type: 'blaster', color: '#ff2a18', shots: 3 },
  b1: { type: 'blaster', color: '#ff2a18', shots: 3 },
  b2: { type: 'blaster', color: '#ff2a18', shots: 4, muzzle: [0.29, 0.71, 0.28], alternate: true }, // both wrist blasters
  han: { type: 'blaster', color: '#ff2a18', shots: 2, muzzle: [0.46, 0.83, -0.11] }, // quick draw - shoots first
  boba: { type: 'blaster', color: '#ff2a18', shots: 3 },
  leia: { type: 'blaster', color: '#ff2a18', shots: 2 },
  finn: { type: 'blaster', color: '#ff2a18', shots: 3 },
  poe: { type: 'blaster', color: '#ff2a18', shots: 3 },
  chewbacca: { type: 'punch', roar: true, sideways: 0 },  // roars, then a two-fisted hammer blow
  atst: { type: 'cannon', color: '#ff3a18', shots: 4 },
  r2d2: { type: 'zap', color: '#7fd4ff' },
  yoda: { type: 'saber', color: '#5cff5c', spin: true, acrobat: true, arc: [0.75, 0.45],
    blade: { part: /hilt/i, len: 0.62 } }, // Ataru: somersaults in, ignites his blade from the hilt, whirls
  jarjar: { type: 'booma', color: '#5fb8ff', muzzle: [0.28, 0.6, 0] }, // flails, trips, a booma flies
  c3po: { type: 'blaster', color: '#ff2a18', shots: 2, muzzle: [0.36, 0.75, -0.13] }, // the droid-factory blaster gag
  k2so: { type: 'punch', color: '#ffffff' },
  grogu: { type: 'push', color: '#c8ecff' },
  deathstar: { type: 'superlaser', color: '#4dff4d' },
};

export function combatStyle(meta = {}, hasGlow = false) {
  const s = COMBAT[meta.id];
  if (s) return s;
  if (meta.kind === 'monster' || meta.kind === 'fallback') return { type: 'bite', color: '#ffffff' };
  if (hasGlow) return { type: 'saber', color: '#4aa8ff' };
  return { type: 'blaster', color: '#ff2a18', shots: 2 };
}

export const MELEE = new Set(['saber', 'bite', 'punch']);
