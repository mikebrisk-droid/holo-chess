// Web Worker wrapper around the AI search.
// Load with: new Worker(new URL('./ai.worker.js', import.meta.url), { type: 'module' })
//
// In:  { id, type: 'search', startFen, moves, level, timeMs? }
// Out: { id, type: 'info', depth, score, nodes, pv, timeMs }   (throttled progress)
//      { id, type: 'result', move, san, score, depth, nodes, pv, timeMs }
// In:  { id, type: 'eval', fen }  ->  Out: { id, type: 'eval', score }   (white POV centipawns)
// In:  { id, type: 'clear' }      ->  Out: { id, type: 'cleared' }       (reset hash table, e.g. new game)
// Errors: { id, type: 'error', message }

import { searchBestMove, evaluateFen, clearTT } from './ai.js';

const INFO_INTERVAL_MS = 100;

self.onmessage = (e) => {
  const data = e.data || {};
  const id = data.id;
  try {
    if (data.type === 'search') {
      let last = -Infinity;
      const res = searchBestMove({
        startFen: data.startFen,
        moves: data.moves || [],
        level: data.level,
        timeMs: data.timeMs,
        onInfo: (info) => {
          const t = performance.now();
          if (t - last < INFO_INTERVAL_MS) return;
          last = t;
          self.postMessage({ id, type: 'info', ...info });
        },
      });
      self.postMessage({ id, type: 'result', ...res });
    } else if (data.type === 'eval') {
      self.postMessage({ id, type: 'eval', score: evaluateFen(data.fen) });
    } else if (data.type === 'clear') {
      clearTT();
      self.postMessage({ id, type: 'cleared' });
    } else {
      throw new Error('Unknown message type: ' + data.type);
    }
  } catch (err) {
    self.postMessage({ id, type: 'error', message: String((err && err.message) || err) });
  }
};
