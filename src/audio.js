// Sound: synthesised holo blips / whirs / hum, plus Star Wars clips for blasters, lightsabers, the Force, explosions,
// alarms, droids, character voices, vehicles, scene ambience and music. Clips live in public/audio/sw (from
// soundboard.com/sb/starwarsfx) and public/audio/sw101 (from 101soundboards.com, Star Wars soundboard); each folder has a
// manifest.json of sources. A clip that hasn't loaded yet (or failed) falls back to the synthesised sound.
const CLIP_DIR = import.meta.env.BASE_URL + 'audio/';

// name -> { file (or a list to pick from), start/length (s) to play part of a longer recording,
//           segments: [[start, length], ...] distinct takes inside one recording, one picked at random }
const CLIPS = {
  // lightsabers
  saberOn: { file: 'sw101/lightsaber-ignition.mp3', start: 0.5, length: 1.8 },
  kyloSaberOn: { file: 'sw101/kylo-lightsaber-ignition.mp3', start: 0.3, length: 1.3 },
  saberOff: { file: 'sw101/lightsaber-extinguish.mp3', start: 0.2, length: 1.3 },
  saberSwing: { file: 'sw101/lightsaber-swing.mp3', segments: [[0, 0.6], [0.7, 0.55], [1.2, 0.6], [1.8, 0.6], [2.9, 0.5], [3.4, 0.6]] },
  saberClash: { file: 'sw101/lightsaber-clashes.mp3', segments: [[0, 0.4], [1.05, 0.5], [1.65, 0.5], [2.2, 0.6], [3.4, 0.6]] },
  saberHit: { file: 'sw101/lightsaber-deflect.mp3' },
  // blasters (one take each)
  dl44: { file: 'sw101/han-solo-blaster.mp3', segments: [[0.35, 0.6]] },
  e11: { file: 'sw101/e11-blaster.mp3', segments: [[0, 0.4], [0.4, 0.6]] },
  e5: { file: 'sw101/e5-blaster.mp3', segments: [[1.05, 0.55], [1.6, 0.6]] },
  dh17: { file: 'sw101/dh17-blaster.mp3', segments: [[0.1, 0.45]] },
  imperialBlaster: { file: 'sw101/imperial-blaster.mp3', segments: [[0.2, 0.55], [1.9, 0.5]] },
  blasterGeneric: { file: 'sw101/blaster.mp3', segments: [[0.7, 0.6]] },
  atatCannon: { file: 'sw101/atat-cannon.mp3', segments: [[0.3, 0.55], [0.8, 0.6]] },
  tieFire: { file: 'sw/tie-fighter-fire-1.mp3' },
  quadLaser: { file: 'sw/quad-laser-turret-fire.mp3' },
  // the Force
  forcePush: { file: 'sw101/force-push.mp3', length: 1.6 },
  choking: { file: 'sw101/choking.mp3', start: 0.1, length: 3.0 },
  vaderBreath: { file: 'sw101/darth-vader-breathing.mp3', start: 1.0, length: 3.0 },
  superlaser: { file: 'sw/superlaser-fire-sequence.mp3', start: 5.3, length: 2.8 },
  // explosions, alarms, doors
  tieExplode: { file: 'sw/tie-fighter-explode.mp3', length: 2.4 },
  xwingExplode: { file: 'sw/x-wing-explode.mp3' },
  imperialAlarm: { file: 'sw101/rogueimperialalarm.mp3', start: 0.5, length: 1.6 },
  trap: { file: 'sw101/its-a-trap.mp3' },
  blastDoor: { file: 'sw/blast-door.mp3', length: 2.2 },
  // vehicles and creatures
  atst: { file: 'sw/at-st.mp3', length: 1.8 },
  troopers: { file: 'sw/stormtroopers-on-the-move.mp3', length: 1.6 },
  roar: { file: 'sw101/chewie-sound.mp3', start: 1.5, length: 1.6 },
  r2happy: { file: ['sw/happy-confirmation.mp3', 'sw/happy-three-chirp.mp3', 'sw/sing-song-response.mp3', 'sw/lonely-hello.mp3'] },
  r2upset: { file: ['sw/upset-two-tone.mp3', 'sw/unconvinced-grumbling.mp3', 'sw/curt-reply.mp3'] },
  r2alarm: { file: ['sw/startled-whoop.mp3', 'sw/alarmed-trill.mp3', 'sw/abrupt-burst.mp3', 'sw/testy-blowup.mp3', 'sw/weeeooooww.mp3'] },
  // endings
  lightWins: { file: 'sw101/victory-celebration.mp3', length: 9 },
  darkWins: { file: 'sw101/imperial-march.mp3', length: 10 },
  hyperdriveTrouble: { file: 'sw/hyperdrive-trouble.mp3' },
};
// how each blaster-carrying figure's weapon sounds (others: Imperial blaster for the dark side, DH-17 for the light)
const BLASTERS = { han: 'dl44', trooper: 'e11', b1: 'e5', b2: 'e5', c3po: 'blasterGeneric' };

// character lines: said now and then by the winner of a fight (specials: attacker>victim), or cried by the victim
const V = (f) => 'sw101/' + f + '.mp3';
const QUOTES = {
  vader: [V('all-too-easy'), V('impressive'), V('i-find-your-lack-of-faith-disturbing'), V('the-force-is-strong-with-this-one')],
  sidious: [V('unlimited-power'), V('let-the-hate-flow-through-you'), V('so-be-it-jedi')],
  obiwan: [V('hello-there'), V('uncivilized'), V('i-have-the-high-ground'), V('dont-try-it')],
  grievous: [V('a-fine-addition'), V('you-are-a-bold-one')],
  yoda: [V('do-or-do-not-there-is-no-try'), V('size-matters-not'), V('yoda-laugh')],
  han: [V('dont-get-cocky'), V('odds'), V('punch-it')],
  maul: [V('we-will-have-revenge')],
  kylo: [V('let-the-past-die')],
  jarjar: [V('exsqueeze-me'), V('jar-jar-binks-big-doo-doo'), V('meesa-called')],
  b1: [V('roger-roger')],
  b2: [V('roger-roger')],
};
const SPECIAL = {
  'grievous>obiwan': V('general-kenobi'),
  'obiwan>grievous': V('hello-there'),
  'obiwan>vader': V('you-were-the-chosen-one'),
  'han>chewbacca': V('han-solo-fuzzball'),
};
const CRIES = {
  trooper: V('stormtrooper-scream'),
  r2d2: V('r2d2-scream'),
  chewbacca: { file: V('chewie-sound'), start: 1.5, length: 1.6 },
  grievous: V('grievous-coughing'),
  b1: V('roger-roger'),
  vader: V('darth-vader-no'),
  jarjar: V('how-rude'),
};

// background music: Settings › Audio picks one track (looped), shuffles them all, or turns music off
export const MUSIC_TRACKS = [
  { id: 'main', name: 'Main Title', files: ['sw101/main-theme.mp3'] },
  { id: 'imperial', name: 'The Imperial March', files: ['sw101/imperial-march.mp3'] },
  { id: 'duel', name: 'Duel of the Fates', files: ['sw101/duel-of-the-fates.mp3'] },
  { id: 'heroes', name: 'Battle of the Heroes', files: ['sw101/battle-of-the-heroes.mp3'] },
  { id: 'sunset', name: 'Binary Sunset', files: ['sw101/binary-sunset.mp3'] },
  { id: 'stars', name: 'Across the Stars', files: ['sw101/across-the-stars.mp3'] },
  { id: 'asteroids', name: 'The Asteroid Field', files: ['sw101/the-asteroid-field.mp3'] },
  { id: 'chase', name: 'Falcon Asteroid Chase', files: ['sw/music-asteroid-chase.mp3'] },
  { id: 'jedi', name: 'Jedi Steps', files: ['sw101/jedi-steps.mp3'] },
  { id: 'leia', name: 'Princess Leia’s Theme', files: ['sw101/leia-theme.mp3'] },
  { id: 'cantina', name: 'Cantina Band', files: ['sw/cantina-band.mp3', 'sw/cantina-band-2.mp3', 'sw/cantina-band-3.mp3', 'sw101/cantina-band.mp3'] },
];
// occasional sounds of each scene, played under the hum
const AMBIENCE = {
  desert: ['sw/sandcrawler.mp3', 'sw/sail-barge.mp3', 'sw/landspeeder-approach.mp3', 'sw/speeder-bike-flyby.mp3',
    'sw/landspeeder-decelerate.mp3', 'sw101/tusken-raider.mp3', 'sw101/utini.mp3'],
  lounge: ['sw/com-chatter.mp3', 'sw/hyperdrive-trouble.mp3', 'sw/falcon-landing.mp3'],
  space: ['sw/falcon-flyby-1.mp3', 'sw/falcon-flyby-2.mp3', 'sw/tie-fighter-flyby-1.mp3', 'sw/tie-fighter-flyby-3.mp3',
    'sw/tie-fighter-flyby-5.mp3', 'sw/x-wing-flyby-2.mp3', 'sw/x-wing-flyby-3.mp3', 'sw/x-wing-flyby-6.mp3'],
  void: [],
  // downloaded sets
  falcon: ['sw/com-chatter.mp3', 'sw/hyperdrive-trouble.mp3', 'sw/falcon-landing.mp3'],
  bridge: ['sw/com-chatter.mp3', 'sw/tie-fighter-flyby-1.mp3', 'sw/tie-fighter-flyby-4.mp3', 'sw101/darth-vader-breathing.mp3'],
  council: [],
  mustafar: ['sw/com-chatter.mp3'],
  briefing: ['sw/com-chatter.mp3', 'sw/x-wing-flyby-3.mp3'],
  trench: ['sw/x-wing-flyby-2.mp3', 'sw/tie-fighter-flyby-3.mp3', 'sw/tie-fighter-fire-3.mp3', 'sw/trench-tower-cannons.mp3'],
  geonosis: ['sw/tie-fighter-flyby-5.mp3', 'sw/x-wing-flyby-2.mp3'],
  isdhangar: ['sw/stormtroopers-on-the-move.mp3', 'sw/com-chatter.mp3', 'sw/tie-fighter-flyby-2.mp3'],
  senate: ['sw/com-chatter.mp3'],
  wreck: ['sw/sandcrawler.mp3', 'sw/speeder-bike-flyby.mp3', 'sw/tie-fighter-flyby-5.mp3'],
  dshangar: ['sw/stormtroopers-on-the-move.mp3', 'sw/com-chatter.mp3', 'sw/blast-door.mp3', 'sw101/darth-vader-breathing.mp3'],
  tractor: ['sw/deactivating-the-tractor-beam.mp3', 'sw/com-chatter.mp3', 'sw/stormtroopers-on-the-move.mp3'],
  jabba: ['sw/bar-cheer.mp3', 'sw/stifled-laugh.mp3'],
  maz: ['sw/x-wing-flyby-3.mp3', 'sw/tie-fighter-flyby-6.mp3', 'sw/bar-cheer.mp3'],
  canteen: ['sw/bar-cheer.mp3', 'sw/bar-fight.mp3'],
  yavin: ['sw/x-wing-flyby-2.mp3', 'sw/x-wing-flyby-6.mp3', 'sw/com-chatter.mp3'],
};
const pick = (a) => (Array.isArray(a) ? a[Math.floor(Math.random() * a.length)] : a);

class HoloAudio {
  constructor() {
    this.ctx = null;
    this.enabled = true;
    this.ambientOn = true;
    this.volume = 0.6;
    this.ambient = null;
    this.musicOn = true;
    this.musicTrack = 'shuffle';
    this.musicVolume = 0.35;
    this.environment = 'lounge';
    this.buffers = new Map();   // file -> Promise<AudioBuffer|null>
    this.ready = new Map();     // file -> AudioBuffer (decoded)
    this.music = null;
    this.musicToken = 0;
    this.playlist = [];
    this.lastGrumble = 0;
    this.lastBreath = 0;
    this.voices = true;
  }

  _ensure() {
    if (this.ctx) return this.ctx;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    this.ctx = new AC();
    this.master = this.ctx.createGain();
    this.master.gain.value = this.volume;
    this.master.connect(this.ctx.destination);
    this.musicBus = this.ctx.createGain();
    this.musicBus.gain.value = this.musicVolume;
    this.musicBus.connect(this.master);
    this.noiseBuf = this.ctx.createBuffer(1, this.ctx.sampleRate * 1.5, this.ctx.sampleRate);
    const d = this.noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    return this.ctx;
  }

  unlock() {
    const ctx = this._ensure();
    if (ctx?.state === 'suspended') ctx.resume();
    if (!this.preloaded) {   // decode the event clips up front so the first blaster shot isn't silent
      this.preloaded = true;
      for (const c of Object.values(CLIPS)) [].concat(c.file).forEach((f) => this._buffer(f));
      for (const f of [...Object.values(QUOTES).flat(), ...Object.values(SPECIAL)]) this._buffer(f);
      for (const c of Object.values(CRIES)) this._buffer(c.file || c);
    }
    if (this.ambientOn && !this.ambient) this._startAmbient();
    if (this.musicOn && this.enabled && !this.music) this._startMusic();
  }

  setEnabled(on) {
    this.enabled = on;
    if (!on) { this._stopAmbient(); this._stopMusic(); return; }
    if (this.ambientOn && this.ctx) this._startAmbient();
    if (this.musicOn && this.ctx) this._startMusic();
  }
  setAmbient(on) { this.ambientOn = on; if (on && this.enabled && this.ctx) this._startAmbient(); else this._stopAmbient(); }
  setVolume(v) { this.volume = v; if (this.master) this.master.gain.value = v; }
  setMusic(on) { this.musicOn = on; if (on && this.enabled && this.ctx) this._startMusic(); else this._stopMusic(); }
  // 'off', 'shuffle' or a MUSIC_TRACKS id; switching crossfades to the new choice
  setMusicTrack(id) {
    if (id === this.musicTrack && (id === 'off') === !this.musicOn) return;
    this.musicTrack = id;
    this.playlist = [];
    this.musicOn = id !== 'off';
    this._stopMusic();
    if (this.musicOn && this.enabled && this.ctx) this._startMusic();
  }
  setMusicVolume(v) { this.musicVolume = v; if (this.musicBus) this.musicBus.gain.value = v; }
  setEnvironment(name) { this.environment = name; }
  setVoices(on) { this.voices = on; }

  // ---- recorded clips
  _buffer(file) {
    if (!this.buffers.has(file)) {
      const ctx = this._ensure();
      this.buffers.set(file, !ctx ? Promise.resolve(null) : fetch(CLIP_DIR + file)
        .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(r.status))))
        .then((b) => ctx.decodeAudioData(b))
        .then((buf) => { this.ready.set(file, buf); return buf; })
        .catch(() => null));
    }
    return this.buffers.get(file);
  }

  // Play a clip now if it's decoded (true), else start loading it and return false so the caller can synthesise.
  _clip(name, { vol = 1, rate = 1, bus = null } = {}) {
    const ctx = this._ensure();
    if (!ctx || !this.enabled || ctx.state !== 'running') return false;
    const spec = typeof name === 'object' ? name : CLIPS[name] || { file: name };
    const file = pick(spec.file);
    const buf = this.ready.get(file);
    if (!buf) { this._buffer(file); return false; }
    const t = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.playbackRate.value = rate;
    const g = ctx.createGain();
    g.gain.value = vol;
    const seg = spec.segments ? pick(spec.segments) : [spec.start || 0, spec.length];
    const start = Math.min(seg[0], buf.duration - 0.05);
    const length = Math.min(seg[1] || buf.duration, buf.duration - start);
    if (seg[1]) {   // fade out the part we cut from a longer recording
      g.gain.setValueAtTime(vol, t + Math.max(0, length - 0.35) / rate);
      g.gain.linearRampToValueAtTime(0.0001, t + length / rate);
    }
    src.connect(g).connect(bus || this.master);
    src.start(t, start, length + 0.05);
    return true;
  }

  // ---- music: the chosen track on repeat, or every track shuffled, one after another
  async _startMusic() {
    if (this.music || this.musicStarting) return;
    this.musicStarting = true;
    const token = ++this.musicToken;
    if (!this.playlist.length) {
      const one = MUSIC_TRACKS.find((t) => t.id === this.musicTrack);
      this.playlist = one ? [...one.files] : MUSIC_TRACKS.flatMap((t) => t.files).sort(() => Math.random() - 0.5);
    }
    const file = this.playlist.shift();
    const buf = await this._buffer(file);
    this.musicStarting = false;
    const ctx = this.ctx;
    if (token !== this.musicToken) {   // the choice changed while this track loaded: start the new one instead
      if (this.musicOn && this.enabled) this._startMusic();
      return;
    }
    if (!buf || !this.musicOn || !this.enabled || !ctx) return;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(1, ctx.currentTime + 1.5);
    src.connect(g).connect(this.musicBus);
    src.onended = () => {
      if (this.music?.src !== src) return;
      this.music = null;
      if (this.musicOn && this.enabled) this.musicTimer = setTimeout(() => this._startMusic(), 2500);
    };
    src.start();
    this.music = { src, g };
  }

  _stopMusic() {
    this.musicToken++;
    clearTimeout(this.musicTimer);
    const m = this.music;
    this.music = null;
    if (!m || !this.ctx) return;
    m.g.gain.setTargetAtTime(0.0001, this.ctx.currentTime, 0.25);
    setTimeout(() => { try { m.src.stop(); } catch { /* already stopped */ } }, 1200);
  }

  // ---- scene ambience: now and then, one of the environment's sounds drifts in under the hum
  _scheduleScene() {
    clearTimeout(this.sceneTimer);
    this.sceneTimer = setTimeout(() => {
      if (!this.ambient) return;
      const pool = AMBIENCE[this.environment] || [];
      if (pool.length) this._clip(pick(pool), { vol: 0.32 });
      this._scheduleScene();
    }, 18000 + Math.random() * 26000);
  }

  _env(g, t, a, peak, dec) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t + a + dec);
  }

  _tone(type, f0, f1, dur, peak = 0.2, delay = 0) {
    const ctx = this._ensure(); if (!ctx || !this.enabled) return;
    const t = ctx.currentTime + delay;
    const o = ctx.createOscillator(); o.type = type;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.exponentialRampToValueAtTime(Math.max(f1, 1), t + dur);
    const g = ctx.createGain();
    this._env(g, t, 0.008, peak, dur);
    o.connect(g).connect(this.master);
    o.start(t); o.stop(t + dur + 0.05);
  }

  _noise(dur, { freq = 2000, q = 1, peak = 0.2, type = 'bandpass', sweep = null, delay = 0 } = {}) {
    const ctx = this._ensure(); if (!ctx || !this.enabled) return;
    const t = ctx.currentTime + delay;
    const s = ctx.createBufferSource(); s.buffer = this.noiseBuf;
    const f = ctx.createBiquadFilter(); f.type = type; f.frequency.setValueAtTime(freq, t); f.Q.value = q;
    if (sweep) f.frequency.exponentialRampToValueAtTime(sweep, t + dur);
    const g = ctx.createGain();
    this._env(g, t, 0.01, peak, dur);
    s.connect(f).connect(g).connect(this.master);
    s.start(t); s.stop(t + dur + 0.05);
  }

  select(modelId) {
    if (modelId === 'r2d2' && this._clip('r2happy', { vol: 0.7 })) return;
    if (modelId === 'vader' && performance.now() - this.lastBreath > 9000 && this._clip('vaderBreath', { vol: 0.55 })) {
      this.lastBreath = performance.now();
      return;
    }
    this._tone('sine', 880, 1320, 0.09, 0.12); this._tone('triangle', 1760, 2200, 0.06, 0.05, 0.03);
  }
  deselect() { this._tone('sine', 1000, 600, 0.08, 0.08); }
  illegal() {
    // R2 grumbles now and then; otherwise a short buzz
    const now = performance.now();
    if (now - this.lastGrumble > 4000 && this._clip('r2upset', { vol: 0.4 })) { this.lastGrumble = now; return; }
    this._tone('square', 180, 140, 0.15, 0.06);
  }
  move(modelId) {
    if (modelId === 'atst' && this._clip('atst', { vol: 0.8 })) return;
    if (modelId === 'trooper' && this._clip('troopers', { vol: 0.55 })) return;
    if (modelId === 'r2d2') this._clip('r2happy', { vol: 0.6 });
    this._noise(0.35, { freq: 500, q: 3, peak: 0.12, sweep: 2400 });
    this._tone('sine', 220, 440, 0.3, 0.08);
    this._tone('sine', 660, 990, 0.12, 0.05, 0.22);
  }
  land() { this._tone('sine', 520, 260, 0.18, 0.1); }
  // victim: the colour of the piece destroyed ('w' goes out like an X-wing, 'b' like a TIE fighter)
  capture(victim) {
    if (victim && this._clip(victim === 'w' ? 'xwingExplode' : 'tieExplode', { vol: 0.55 })) return;
    this._tone('sawtooth', 1400, 90, 0.45, 0.12);
    this._noise(0.5, { freq: 3000, q: 0.8, peak: 0.22, sweep: 200 });
    this._tone('square', 60, 40, 0.35, 0.1, 0.05);
  }
  // side: whose king is in check - Ackbar warns the Rebels, the Empire sounds its alarm
  check(side) {
    if (this._clip(side === 'w' ? 'trap' : 'imperialAlarm', { vol: side === 'w' ? 0.8 : 0.45 })) return;
    this._tone('square', 740, 740, 0.12, 0.07); this._tone('square', 554, 554, 0.16, 0.07, 0.16);
  }
  newGame() { this._clip('blastDoor', { vol: 0.6 }); }
  castle() { this.move(); this._tone('triangle', 330, 495, 0.25, 0.08, 0.3); }
  promote() {
    this._clip('r2happy', { vol: 0.7 });
    [523, 659, 784, 1046].forEach((f, i) => this._tone('triangle', f, f * 1.01, 0.25, 0.09, i * 0.07));
  }
  // winner: 'w' / 'b' (the victory celebration or the Imperial March), null for a draw
  gameOver(win, winner) {
    const clip = winner === 'w' ? 'lightWins' : winner === 'b' ? 'darkWins' : 'hyperdriveTrouble';
    if (this._clip(clip, { vol: 0.6 })) return;
    const notes = win ? [392, 523, 659, 784] : [392, 370, 349, 262];
    notes.forEach((f, i) => this._tone('triangle', f, f, 0.5, 0.11, i * 0.18));
  }
  ui() { this._tone('sine', 1200, 1500, 0.04, 0.05); }
  beep(seq = 4) {
    for (let i = 0; i < seq; i++) {
      const f = 900 + Math.random() * 1500;
      this._tone(Math.random() < 0.5 ? 'sine' : 'square', f, f * (0.7 + Math.random() * 0.8), 0.07, 0.05, i * 0.08);
    }
  }
  growl() {
    this._noise(0.7, { freq: 300, q: 4, peak: 0.25, type: 'bandpass', sweep: 180 });
    this._tone('sawtooth', 110, 80, 0.6, 0.08);
  }

  // ---- battle sounds
  saberOn(modelId) { this._clip(modelId === 'kylo' ? 'kyloSaberOn' : 'saberOn', { vol: 0.55 }); }
  saberOff() { this._clip('saberOff', { vol: 0.5 }); }
  saberSwing() {
    if (this._clip('saberSwing', { vol: 0.6, rate: 0.95 + Math.random() * 0.1 })) return;
    this._tone('sawtooth', 95, 140, 0.32, 0.07);
    this._tone('sine', 190, 300, 0.3, 0.05);
    this._noise(0.3, { freq: 600, q: 2, peak: 0.08, sweep: 1600 });
  }
  saberClash() {
    if (this._clip('saberClash', { vol: 0.65 })) return;
    this._noise(0.25, { freq: 3500, q: 1.2, peak: 0.25, sweep: 900 });
    this._tone('square', 1800, 300, 0.18, 0.08);
    this._tone('sawtooth', 120, 70, 0.3, 0.08);
  }
  saberHit() {
    if (this._clip('saberHit', { vol: 0.7 })) return;
    this._noise(0.45, { freq: 2200, q: 0.9, peak: 0.24, sweep: 300 });
    this._tone('sawtooth', 220, 60, 0.4, 0.1);
  }
  // side: the shooter's colour; modelId picks its weapon's sound (Han's DL-44, a trooper's E-11...)
  blaster(side, modelId) {
    const gun = BLASTERS[modelId] || (side === 'w' ? 'dh17' : 'imperialBlaster');
    const rate = (modelId === 'b2' ? 0.86 : 0.96) + Math.random() * 0.08;
    if (this._clip(gun, { vol: 0.55, rate })) return;
    if (this._clip(side === 'w' ? 'quadLaser' : 'tieFire', { vol: 0.5, rate })) return;
    const f = 1800 + Math.random() * 400;
    this._tone('square', f, 180, 0.16, 0.07);
    this._tone('sine', f * 0.5, 120, 0.18, 0.06);
  }
  cannon() {
    if (this._clip('atatCannon', { vol: 0.65, rate: 0.95 + Math.random() * 0.1 })) return;
    if (this._clip('quadLaser', { vol: 0.6, rate: 0.72 + Math.random() * 0.06 })) {
      this._tone('sine', 90, 40, 0.3, 0.12);   // weight under the walker's guns
      return;
    }
    this._tone('square', 900, 70, 0.3, 0.1);
    this._noise(0.35, { freq: 400, q: 1, peak: 0.2, type: 'lowpass', sweep: 120 });
  }
  lightning() {
    for (let i = 0; i < 9; i++) this._noise(0.12, { freq: 1500 + Math.random() * 3000, q: 3, peak: 0.12, delay: i * 0.14 });
    this._tone('sawtooth', 60, 55, 1.3, 0.05);
  }
  zap() {
    this._clip('r2alarm', { vol: 0.7 });
    for (let i = 0; i < 6; i++) this._tone('square', 2400 + Math.random() * 1600, 900, 0.06, 0.04, i * 0.11);
    this._noise(0.7, { freq: 3000, q: 4, peak: 0.06 });
  }
  choke() {
    if (this._clip('choking', { vol: 0.6 })) return;
    this._tone('sine', 55, 40, 1.4, 0.12);
    this._noise(1.2, { freq: 250, q: 6, peak: 0.08, sweep: 160 });
  }
  push() {
    if (this._clip('forcePush', { vol: 0.7 })) return;
    this._noise(0.5, { freq: 300, q: 0.7, peak: 0.25, sweep: 2400 });
    this._tone('sine', 140, 420, 0.35, 0.08);
  }
  superlaser() {
    if (this._clip('superlaser', { vol: 0.8 })) return;
    this._tone('sawtooth', 80, 900, 0.8, 0.08);
    this._noise(0.9, { freq: 200, q: 0.7, peak: 0.25, type: 'lowpass', sweep: 60, delay: 0.5 });
  }
  booma() {
    this._tone('sine', 320, 70, 0.45, 0.14);
    this._noise(0.6, { freq: 900, q: 1.5, peak: 0.18, sweep: 2600 });
    this._tone('triangle', 1200, 300, 0.3, 0.05, 0.05);
  }
  boing() {
    this._tone('sine', 180, 620, 0.16, 0.1);
    this._tone('sine', 620, 160, 0.22, 0.08, 0.15);
  }
  roar() { if (!this._clip('roar', { vol: 0.75 })) this.growl(); }

  // a character's line after winning a fight (not every time), and the loser's cry
  quote(attacker, victim) {
    if (!this.voices || Math.random() > 0.6) return;
    const line = SPECIAL[`${attacker}>${victim}`] || (QUOTES[attacker] && pick(QUOTES[attacker]));
    if (line) this._clip(line, { vol: 0.9 });
  }
  cry(victim) {
    if (!this.voices || !CRIES[victim] || Math.random() > 0.7) return;
    const c = CRIES[victim];
    this._clip(c.file ? c : { file: c }, { vol: 0.6 });
  }

  bite() {
    this._noise(0.22, { freq: 700, q: 2, peak: 0.2, sweep: 200 });
    this._tone('sawtooth', 160, 70, 0.2, 0.08);
  }

  // a footfall (kind from the walker's gait; w: how hard, 0..1)
  step(kind, w = 1) {
    const r = 0.92 + Math.random() * 0.16;
    if (kind === 'walker') {
      // the AT-ST: a deep thud, a clank of the foot pad, then the hiss of the leg's hydraulics
      this._tone('sine', 90 * r, 38, 0.32, 0.22 * w);
      this._noise(0.12, { freq: 1300 * r, q: 4, peak: 0.07 * w, delay: 0.01 });
      this._tone('square', 210 * r, 160, 0.07, 0.025 * w, 0.02);
      this._noise(0.22, { freq: 5200, q: 0.8, peak: 0.035 * w, type: 'highpass', sweep: 3000, delay: 0.09 });
    } else if (kind === 'stomp') {
      this._tone('sine', 120 * r, 50, 0.22, 0.14 * w);
      this._noise(0.08, { freq: 1800 * r, q: 5, peak: 0.05 * w });
    } else if (kind === 'thud') {
      this._tone('sine', 110 * r, 55, 0.16, 0.07 * w);
      this._noise(0.08, { freq: 400 * r, q: 1, peak: 0.04 * w, type: 'lowpass' });
    } else if (kind === 'clank') {
      this._noise(0.05, { freq: 2600 * r, q: 6, peak: 0.025 * w });
    }
  }

  _startAmbient() {
    const ctx = this._ensure(); if (!ctx || this.ambient || !this.enabled) return;
    const g = ctx.createGain(); g.gain.value = 0.0001;
    g.gain.exponentialRampToValueAtTime(0.05, ctx.currentTime + 2);
    const o1 = ctx.createOscillator(); o1.type = 'sine'; o1.frequency.value = 55;
    const o2 = ctx.createOscillator(); o2.type = 'sine'; o2.frequency.value = 82.6;
    const lfo = ctx.createOscillator(); lfo.frequency.value = 0.13;
    const lfoG = ctx.createGain(); lfoG.gain.value = 0.015;
    lfo.connect(lfoG).connect(g.gain);
    const n = ctx.createBufferSource(); n.buffer = this.noiseBuf; n.loop = true;
    const nf = ctx.createBiquadFilter(); nf.type = 'lowpass'; nf.frequency.value = 220;
    const ng = ctx.createGain(); ng.gain.value = 0.35;
    n.connect(nf).connect(ng).connect(g);
    o1.connect(g); o2.connect(g);
    g.connect(this.master);
    [o1, o2, lfo, n].forEach((x) => x.start());
    this.ambient = { g, nodes: [o1, o2, lfo, n] };
    this._scheduleScene();
  }

  _stopAmbient() {
    if (!this.ambient || !this.ctx) return;
    const { g, nodes } = this.ambient;
    clearTimeout(this.sceneTimer);
    g.gain.exponentialRampToValueAtTime(0.0001, this.ctx.currentTime + 0.6);
    setTimeout(() => nodes.forEach((x) => { try { x.stop(); } catch { /* already stopped */ } }), 700);
    this.ambient = null;
  }
}

export const audio = new HoloAudio();
