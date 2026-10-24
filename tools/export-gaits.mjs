// Write every figure's resolved gait (src/game/gaits.js) to blender/gaits.json, so the Blender walk author bakes
// walk cycles from the same stride, lift, sway and so on the game moves the figure by. Run it after changing a gait,
// then rebuild the figure (bash blender/rigged/rebuild.sh <id>).
//
//   node tools/export-gaits.mjs
import fs from 'node:fs';
import { GAITS, gaitFor } from '../src/game/gaits.js';

const out = {};
for (const id of Object.keys(GAITS)) out[id] = gaitFor({ id });
fs.writeFileSync(new URL('../blender/gaits.json', import.meta.url), JSON.stringify(out, null, 1) + '\n');
console.log(`blender/gaits.json: ${Object.keys(out).length} gaits`);
