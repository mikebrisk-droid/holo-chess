// Persistent user settings with change notifications.
const KEY = 'holochess.settings.v1';

export const DEFAULTS = {
  // scene
  environment: 'bridge',
  showTable: true,
  dust: false,
  // pieces
  pieceStyle: 'solid', // 'solid' (painted miniatures) | 'holo'
  teamTint: 0,
  flicker: 0,
  opacity: 0.4,
  showSymbols: false,
  showBases: false,
  idleAnim: true,
  battles: true,
  animSpeed: 1,
  // board
  boardTheme: 'ivory',
  reflections: true,
  showLegal: true,
  showLastMove: true,
  showCoords: true,
  showThreats: false,
  // camera
  autoFlip: true,
  cinematic: false,
  actionCam: true,
  fov: 35,
  // effects
  bloom: 0.2,
  quality: 'high', // 'low' | 'medium' | 'high'
  // audio
  sound: true,
  ambient: true,
  volume: 0.6,
  musicTrack: 'shuffle', // 'off' | 'shuffle' | a track id (see MUSIC_TRACKS in audio.js)
  musicVolume: 0.35,
  voices: true,
  // game
  rosterPreset: 'classic',
  roster: null, // custom roster {light:{k,q,b,n,r,p}, dark:{...}} — each value an id or [queensideId, kingsideId]
  showEval: false,
  settingsVersion: 3,
};

class Settings extends EventTarget {
  constructor() {
    super();
    let saved = {};
    try { saved = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch { saved = {}; }
    // move older saves onto new defaults once
    const from = saved.settingsVersion || 1;
    if (from < 2) saved.pieceStyle = 'solid';      // v2: painted miniatures became the default style
    if (from < 3) saved.environment = 'bridge';    // v3: the Star Destroyer bridge became the default scene
    if (from < DEFAULTS.settingsVersion) {
      saved.settingsVersion = DEFAULTS.settingsVersion;
      try { localStorage.setItem(KEY, JSON.stringify({ ...DEFAULTS, ...saved })); } catch { /* storage unavailable */ }
    }
    this.values = { ...DEFAULTS, ...saved };
  }
  get(k) { return this.values[k]; }
  set(k, v) {
    if (this.values[k] === v) return;
    this.values[k] = v;
    try { localStorage.setItem(KEY, JSON.stringify(this.values)); } catch { /* storage unavailable */ }
    this.dispatchEvent(new CustomEvent('change', { detail: { key: k, value: v } }));
  }
  on(k, fn) {
    this.addEventListener('change', (e) => { if (k === '*' || e.detail.key === k) fn(e.detail.value, e.detail.key); });
  }
  reset() {
    for (const k of Object.keys(DEFAULTS)) this.set(k, DEFAULTS[k]);
  }
}

export const settings = new Settings();
