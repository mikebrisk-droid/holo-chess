// Which figure plays which chess piece. A slot value is a model id, or [queensideId, kingsideId]
// so paired pieces (bishops, knights, rooks) can be two different characters.
export const PIECE_NAMES = { k: 'King', q: 'Queen', r: 'Rook', b: 'Bishop', n: 'Knight', p: 'Pawn' };
export const PIECE_ORDER = ['k', 'q', 'r', 'b', 'n', 'p'];
export const GLYPHS = {
  w: { k: '♔', q: '♕', r: '♖', b: '♗', n: '♘', p: '♙' },
  b: { k: '♚', q: '♛', r: '♜', b: '♝', n: '♞', p: '♟' },
};

export const PRESETS = {
  classic: {
    name: 'Galactic Classic',
    desc: 'Obi-Wan, Ahsoka, Yoda, Han, Chewie, the droids and a squad of Grogus against Vader, Sidious, Kylo, Grievous, a B2 and the stormtroopers.',
    light: { k: 'obiwan', q: 'ahsoka', r: ['r2d2', 'k2so'], b: ['yoda', 'c3po'], n: ['han', 'chewbacca'], p: 'grogu' },
    dark: { k: 'vader', q: 'sidious', r: 'atst', b: ['maul', 'kylo'], n: ['grievous', 'b2'], p: 'trooper' },
  },
  clonewars: {
    name: 'Clone Wars',
    desc: 'Yoda, Ahsoka, C-3PO, R2-D2, Jar Jar and Grogu pawns against Grievous, B2s and the droid army.',
    light: { k: 'yoda', q: 'ahsoka', r: 'r2d2', b: 'c3po', n: ['jarjar', 'chewbacca'], p: 'grogu' },
    dark: { k: 'grievous', q: 'sidious', r: 'atst', b: 'maul', n: 'b2', p: 'b1' },
  },
  dejarik: {
    name: 'Dejarik Beasts',
    desc: 'All monsters — just like the freighter’s hologame.',
    light: { k: 'savrip', q: 'wraith', r: 'towerworm', b: 'shaman', n: 'fangbeast', p: 'hopper' },
    dark: { k: 'strider', q: 'wraith', r: 'towerworm', b: 'shaman', n: 'fangbeast', p: 'monnok' },
  },
  legends: {
    name: 'Jedi vs Sith',
    desc: 'Lightsabers on every rank that can hold one.',
    light: { k: 'obiwan', q: 'ahsoka', r: ['kanan', 'ezra'], b: ['yoda', 'c3po'], n: ['anakin', 'rey'], p: 'hopper' },
    dark: { k: 'vader', q: 'sidious', r: 'deathstar', b: ['maul', 'kylo'], n: ['boba', 'savrip'], p: 'crawler' },
  },
  rebels: {
    name: 'Spectres & Resistance',
    desc: 'The Ghost crew and the Resistance against the First Order.',
    light: { k: 'kanan', q: 'sabine', r: ['zeb', 'chewbacca'], b: ['ezra', 'ahsoka'], n: ['poe', 'finn'], p: 'hopper' },
    dark: { k: 'kylo', q: 'sidious', r: 'deathstar', b: ['maul', 'shaman'], n: ['boba', 'fangbeast'], p: 'crawler' },
  },
};

export function variantFor(slot, file) {
  // file index 0..7 -> queenside (a-d) uses [0], kingside (e-h) uses [1]
  if (!Array.isArray(slot)) return slot;
  return file < 4 ? slot[0] : slot[1] ?? slot[0];
}

export function resolveRoster(settings) {
  const preset = PRESETS[settings.get('rosterPreset')] || PRESETS.classic;
  const custom = settings.get('rosterPreset') === 'custom' ? settings.get('roster') : null;
  const base = custom || { light: PRESETS.classic.light, dark: PRESETS.classic.dark };
  return custom ? base : { light: preset.light, dark: preset.dark };
}
