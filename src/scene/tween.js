// Minimal promise-based tween runner driven by the render loop.
export const ease = {
  linear: (t) => t,
  inOut: (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
  out: (t) => 1 - Math.pow(1 - t, 3),
  in: (t) => t * t * t,
  outBack: (t) => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  inOutSine: (t) => -(Math.cos(Math.PI * t) - 1) / 2,
};

export class Tweens {
  constructor() { this.list = []; }
  add({ duration = 0.5, delay = 0, update, ease: e = ease.inOut, tag = null }) {
    return new Promise((resolve) => {
      const tw = { t: -delay, duration: Math.max(duration, 1e-4), update, e, resolve, tag, done: false };
      this.list.push(tw);
    });
  }
  wait(seconds) { return this.add({ duration: seconds, update: () => {} }); }
  cancel(tag) {
    for (const tw of this.list) if (tw.tag === tag && !tw.done) { tw.done = true; tw.resolve(false); }
    this.list = this.list.filter((tw) => !tw.done);
  }
  finishAll() {
    for (const tw of this.list) if (!tw.done) { tw.update(1); tw.done = true; tw.resolve(true); }
    this.list = [];
  }
  update(dt) {
    if (!this.list.length) return;
    for (const tw of this.list) {
      if (tw.done) continue;
      tw.t += dt;
      if (tw.t < 0) continue;
      const k = Math.min(tw.t / tw.duration, 1);
      tw.update(tw.e(k), k);
      if (k >= 1) { tw.done = true; tw.resolve(true); }
    }
    this.list = this.list.filter((tw) => !tw.done);
  }
}

export const tweens = new Tweens();
