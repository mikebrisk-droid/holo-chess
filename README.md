# Holochess

Real chess played as a flickering hologram on a dejarik-style table. The pieces are
procedurally modelled in **Blender** (galactic heroes, Sith, and dejarik creatures) and
rendered in **three.js** with a custom hologram shader, bloom, and a mirror-finish board.

A personal fan project. The characters are Lucasfilm/Disney IP — don't distribute it commercially.

## Run it

```bash
npm install
npm run dev
```

Open http://localhost:5173. `npm run build` produces a static site in `dist/`.

### Getting the assets

The built figures, scenes, HDRIs and sounds in `public/` are stored with Git LFS. Install it before cloning (`brew install git-lfs`, then `git lfs install`) and `git clone` fetches them with the code.

The original downloads that the Blender scripts build from (`assets/vendor/`: source models, rigs and scene packs, about 1.3 GB) are kept out of git. They're attached as two zips to the repo's private release `sources-2026-10-23`. You only need them to rebuild figures or scenes. From the repo root:

```bash
gh release download sources-2026-10-23 -R mikebrisk-droid/holo-chess -D /tmp/holochess-sources
unzip -o /tmp/holochess-sources/holochess-sources-figures.zip -d .
unzip -o /tmp/holochess-sources/holochess-sources-scenes.zip -d .
```

Of the SciFi3D pack only the environments the game uses are kept. When the downloads change, zip `assets/vendor/` again and upload the zips as a new release (each file must stay under 2 GiB).

## Playing

- Click a piece, then a highlighted square: dots mark moves, brackets mark captures. Click the piece again to deselect.
- **New game** (`N`) offers three modes:
  - **Versus AI**: six opponents, from *Astromech Unit* (beginner) to *Sith Lord* (about 5 s of search per move).
  - **Two players**: on one screen; the camera flips each turn.
  - **Spectate**: AI vs AI.
- **Undo** (`U` / `Ctrl+Z`), **Hint** (`H`), **Holo-Archive** figure viewer (`A`), **Settings** (`S`), **mute** (`M`), **fullscreen** (`F`), **chess symbols** over pieces (`G`).
- The Holo-Archive shows each figure on a turntable. **Walk** has it walk on the spot in its own gait, and **Fight** has it capture a battle droid.

### Camera

Drag to orbit, right-drag to pan, scroll or pinch to zoom. The view presets are:

| Key | View |
|---|---|
| `1` | Light side |
| `2` | Dark side |
| `3` | Overhead |
| `4` | Wookiee seat |
| `5` | Droid's eye |
| `6` | Cinematic orbit |

An optional action camera swoops in on captures.

### Settings

- **Scene**:
  - Background sets: Freighter Lounge, Deep Space, Twin Suns, Holo Grid, plus the downloaded scenes below (Falcon hold, Star Destroyer bridge and hangar, Jedi Council, Mustafar, Home One briefing room, Death Star trench, Geonosis and Galactic Senate), and 360° HDRI sets (Star Destroyer wreck, Death Star hangar, tractor beam generator, Jabba's throne room, Maz's castle, Mos Eisley canteen, Yavin 4 rebel base).
  - Table on/off, particles, glow, render quality.
- **Pieces**: hologram or painted-miniature style, team tint, flicker/glitch, opacity, symbols, projector bases, idle animation, animation speed.
- **Roster**: presets, or *Custom* to choose the figure for every piece on each side. Paired pieces can use two different figures (queenside/kingside).
- **Board**: five themes, reflections, legal-move hints, last move, coordinates, evaluation bar.
- **Camera**: field of view, auto-flip, action camera.
- **Audio**: synthesised sound effects and ambient hum, with volume.

## Models (Blender)

Each figure is a Python script in `blender/models/<id>.py` built with the toolkit in `blender/holo/`:

- `core.py`:
  - Primitives, lofts with creased cage edges, subdivision and solidified cloth panels.
  - Vertex-colour painting with baked AO.
  - GLB export and preview renders.
- `humanoid.py`: parametric stylised figure with IK posing, face, hair and clothing kit.
- `figure_kit.py`: helpers for the bespoke figures (fur, lightning, eyes and fingers).
- `monster_kit.py`: helpers for the dejarik creatures.

Rebuild every model, or only the ones you list:

```bash
npm run models
```

```bash
npm run models -- han vader
```

Output goes to `public/models/<id>.glb` plus `<id>.json`, and `index.json` is regenerated. Previews go to `blender/previews/` (a 4-view sheet, and `<id>_hero.png` for characters). See `blender/STYLE.md` for the modelling conventions.

After rebuilding figures or scenes, run `npm run optimize`. It re-encodes their PNG textures as lossless WebP, checking that every pixel stays the same, which makes the figures about a third smaller to download.

New models appear in the game and the Roster picker automatically. A roster slot whose model isn't built yet falls back to another figure designed for the same slot.

### Importing AI-generated or hand-made figures

Any GLB/GLTF/FBX/OBJ/STL figure can replace or extend the roster. Keep the raw downloads in `assets/ai/raw/`, then run:

```bash
blender -b --factory-startup -P blender/import_figure.py -- assets/ai/raw/anakin.glb --id anakin --name "Anakin Skywalker" --side light --piece n
```

The importer:

- Joins the meshes, faces the figure toward −Y, centres it on its feet at z = 0 and scales it to a height of 1.0.
- Decimates to 40k triangles, shrinks textures to 1024 px and embeds them.
- Writes `public/models/<id>.glb` and `.json`, plus 4-view and hero previews.

Useful options:

| Option | Use |
|---|---|
| `--yaw 180` | The figure imports facing away. |
| `--scale-bias 0.7` | Small characters, like Yoda. |
| `--glow none` | Turn off automatic glow for very bright, saturated texels (lightsaber blades, eyes). |

An imported figure replaces a procedural one if it uses the same `--id`.

### Rigged character packs (Auto-Rig Pro)

Your supplied VADER and DARTH MAUL packs are posed straight from their rigs. The figure is unpacked into `assets/vendor/<name>-src/`; then a short recipe in `blender/rigged/<id>.py`:

- Aims the FK controls, curls the fingers into a fist or claw, and re-seats the lightsaber in the right hand.
- Pushes the proportions toward the vinyl-figure look (bigger upper body, hands and head).
- Brightens dark textures and bakes everything into an intermediate GLB.

The shared helpers are in `blender/rigged/arp.py`. Pose and bake Maul:

```bash
blender -b -Y "assets/vendor/maul-src/DARTH MAUL/FIGHTER.blend" -P blender/rigged/maul.py -- assets/vendor/maul/maul_posed.glb --preview /tmp/maul
```

Then import him into the game:

```bash
blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/maul/maul_posed.glb --id maul --name "Darth Maul" --side dark --piece b
```

`-Y` stops the rig's embedded UI script from running. Vader works the same way with `blender/rigged/vader_pose.py`.

Recipes in `blender/rigged/`:

| Recipe | Source | Treatment |
|---|---|---|
| `vader_pose.py` | Auto-Rig Pro rig | Posed; battle poses (two-handed overhead chop, Force-choke arm) |
| `maul.py` | Auto-Rig Pro rig | Posed; battle poses (saberstaff whirl, sweep, thrust) |
| `ahsoka.py` | Rigify rig | Posed upright (Jar'Kai stance); battle poses |
| `trooper.py` | Battlefront II skeleton | Posed; adds a modelled F-11D blaster |
| `b1.py` | Custom IK rig | Posed |
| `grievous.py` | Already posed | Recoloured; blades made to glow; four-arm battle poses |
| `grogu.py` | Unrigged sculpt | Hair-strand islands stripped, then decimated |
| `obiwan.py`, `kylo.py`, `chewbacca.py` | Game "Bip001" skeletons (`biped.py`) | Posed; Obi-Wan gets a blue blade, Kylo's blade is re-hung on his hand; battle poses |
| `k2so.py` | Rigged GLB | Posed; battle poses |
| `c3po.py`, `sidious_glb.py` | Static sculpts (`softpose.py`) | Arms bent procedurally; battle poses |
| `b2.py` | Rigid parts (`softpose.py`) | Wrist blasters aimed per part; battle poses |
| `yoda.py` | Static sculpt (`softpose.py`) | Stick removed; a hilt in his hands that the game ignites in battle |
| `jarjar.py` | Mixamo rig | Posed; comic battle poses |
| `han.py` | Static figure (`softpose.py`) | Arms lowered; a modelled DL-44 hidden in the holster at rest, drawn and fired in battle |

The AT-ST was a plain OBJ and went straight through `import_figure.py`. For untextured models, use `--colors` (paint by material) and `--ao` (baked shading). `bash blender/rigged/rebuild.sh [id]` re-runs any recipe plus its import.

**Battle poses.** A recipe can bake extra action poses (`windup`, `swing`, `strike`) as shape keys. `arp.py`'s `export(..., poses={name: fn})` does this for rigs, and `softpose.py`'s `export(base=..., poses=...)` for sculpts. They reach the game as glTF morph targets, and `import_figure.py` keeps them through decimation. When a figure captures, `src/scene/pieces.js` blends through them so the arms swing, aim or cast. Keep each blade's turn between consecutive poses under about 90° so the linear morph blend doesn't shrink it.

To check one figure in hologram and painted styles without starting a game, run `npm run dev` and open `http://localhost:5173/dev/figure.html?id=maul&team=b`.

**Gaits.** Each figure walks in its own way, set in `src/game/gaits.js`:

- The AT-ST takes slow high steps. It stops dead at each stomp, which raises dust and shakes nearby pieces. Its head rocks with every step and swings round before the legs turn.
- R2-D2 rolls with a waddle and turns his dome first.
- Troopers march, C-3PO shuffles, Jar Jar flops along, Vader strides slowly, and the Death Star floats and spins.
- Knights leap in character: Jar Jar twirls, Grievous pounces.

**Walking skeletons.** The humanoids walk on real skeletons, with a walk cycle baked in Blender:

- A rigged figure keeps its own rig's deform bones (`blender/rigged/skeleton.py`). They're rested in the recipe's pose, so the baked mesh is the bind shape, and the rig's own skin weights come with them, so capes, robes and skirts move with the legs. Props carried on a bone, such as hilts and blades, weigh fully on it. When a rig leaves its deform bones loose (Auto-Rig Pro and Rigify drive theirs from controls), they're joined into one tree.
- A sculpt with no rig (Han, C-3PO, the B2, Sidious, Yoda) gets a plain biped skeleton fitted from its own joints. Its arms come from the recipe's arm pose, and its legs and spine are measured from the mesh. Blender's automatic weights are solved on a voxel-remeshed copy and copied back onto the figure.
- `blender/import_figure.py` keeps the skeleton through decimation and scaling. It then authors a two-step walk cycle on it (`blender/rigged/walk.py`) from the figure's gait in `blender/gaits.json`. The walk author finds the feet, legs, hips, spine, arms and head in any rig. It solves the legs with IK onto planted feet, with toe-off and heel strike, and drops and turns the hips with the swinging leg. The torso counter-turns, the free arms swing (`swing` in the gait; a weapon hand stays steady), and cape and skirt chains follow their thighs.
- The game plays the cycle by the distance walked, not by time, so the feet don't slide whatever the pace. It's also used for stepping round in turns and for a knight's stride mid-leap.

After changing a skeleton figure's gait, export the gaits and rebuild the figure:

```bash
node tools/export-gaits.mjs
```

```bash
bash blender/rigged/rebuild.sh vader
```

Figures without a skeleton (the AT-ST, R2-D2, Grogu, the Death Star and the dejarik creatures) use a vertex-shader rig in `src/scene/hologram.js` instead. It splits each mesh at the heights its gait gives (`hip`, `knee`, `ankle`, `neck`), measured per figure. Legs marked `knees: true` bend at hip, knee and ankle, solved each frame in `pieces.js`; stiff legs (the AT-ST's, a robe's hem) swish instead. The upper body sways about the hip and the head turns about the neck. Glowing parts (lightsaber blades) move rigidly with the body.

To watch the gaits side by side, open `http://localhost:5173/dev/walk.html?ids=atst,r2d2,trooper&team=b`. `moves=leap` shows knight jumps and `moves=turn` shows turning. Add `paused` and drive it from the console with `dev.step(seconds)` and `dev.look(i)`.

### Background sets from downloaded scenes

Scenes downloaded from Sketchfab ("Download 3D Model → glTF (autoconverted)" gives a zip) go through `blender/import_scene.py`:

```bash
blender -b --factory-startup -P blender/import_scene.py -- ~/Downloads/scene.zip --id falcon --probe
blender -b --factory-startup -P blender/import_scene.py -- ~/Downloads/scene.zip --id falcon --anchor X,Y,Z --clear 3
```

`--probe` prints the scene's size and its largest floor heights, and renders top and front previews into `blender/previews/`. Use them to choose `--anchor`, the floor point that should sit under the board.

The real import then:

- scales the room so 1 m becomes 4.2 units, putting the floor at the board's floor height (`--scale`);
- turns it with `--yaw`;
- clears clutter within `--clear` units of the board, and with `--cut-above` lifts off a ceiling that would hide the board from a high camera;
- with `--weld`, merges the duplicate vertices that converted 3DS meshes carry (files shrink by more than half);
- shrinks it to `--budget` triangles and its textures to `--tex` pixels;
- writes `public/environments/<id>.glb`.

To make it selectable, add an entry to `ENVIRONMENTS` in `src/scene/environments.js` with `create: glbSet(id, { lighting… })` and its `credit`. The credit shows under the set list in Settings › Scene.

The downloaded sets (`bash blender/import_scenes.sh [id]` re-imports one with its tuned placement) come from Sketchfab. Their sources are kept in `assets/vendor/scenes/`:

- [Star Wars Galaxies - YT1300 (Inside)](https://sketchfab.com/3d-models/star-wars-galaxies-yt1300-inside-400abf08c94e4b4e809fca0aa51a5e00) by Zorg_Sinister, CC Attribution
- [Star Destroyer Bridge (Star Wars)](https://sketchfab.com/3d-models/star-destroyer-bridge-star-wars-40656d2870fa43cba1b53785363611f7) by KLGaming, CC Attribution
- [Jedi Council (baked)](https://sketchfab.com/3d-models/jedi-council-baked-a0dcc01e19b24903a7a7fb00684eed8f) by Elin, CC Attribution
- [Star Wars - Mustafar Control Room](https://sketchfab.com/3d-models/star-wars-mustafar-control-room-1e5f5e8a5bc546e1a778fc94fb452bda) by lazae, CC Attribution
- [Star Wars: Home One Briefing Room](https://sketchfab.com/3d-models/star-wars-home-one-briefing-room-4bf57f80b26843adbdf4bfa9080232e1) by Daniel, CC Attribution
- [Death Star Trench Run](https://sketchfab.com/3d-models/death-star-trench-run-9f2a107b73e44941b4978444ff65593a) by Daniel, CC Attribution
- [Geonosis Arena](https://sketchfab.com/3d-models/geonosis-arena-797d475ee192467399c0ee6ee15b41ed) by StrangeUsernames1, CC Attribution
- [imperial star destroyer hangar (fake 3D test)](https://sketchfab.com/3d-models/imperial-star-destroyer-hangar-fake-3d-test-98a0b8049a224c6a80af804a563dc075) by Elin, CC Attribution

One more comes from the [SciFi3D](http://www.theforce.net/scifi3d/) archive of fan-made environments: free for non-commercial use with credit. Those archives hold `.3ds` files, which Blender can't open, so they're converted to OBJ first with `assimp export galacticsenate.3ds converted.obj` (`brew install assimp`, and `sevenzip` for the RAR). Their GIF and TGA textures are converted to PNG with `sips` and the `.mtl` pointed at them:

- Galactic Senate by Scott S. Zier

### HDRI sets

A 360° HDRI panorama also makes a set. `hdriSet(id, { yaw, height, radius, exposure })` in `src/scene/environments.js` loads `public/environments/hdri/<id>.hdr`. It wraps the panorama round a dome whose lower half is pressed flat into a floor (three.js `GroundedSkybox`), so the table stands on the ground in the picture with its shadow cast there, and the panorama lights the figures and table. `yaw` turns the part of the picture you want behind the board; `height` is how high the photo was taken, in game units (about 7 for eye level). The 4k panoramas are served from `public/environments/hdri/` (the 2k versions looked blurry), with their preview images in `assets/vendor/hdri/`: Crashed Star Destroyer, Death Star Hangar, Death Star Tractor Beam, Jabba's Throne Room, Maz Castle, Mos Eisley Canteen and Rebel Base.

## Sound

`src/audio.js` mixes synthesised blips and hum with Star Wars clips from two soundboards. Each folder's `manifest.json` lists every clip with its source URL and length:

- `public/audio/sw/` comes from [soundboard.com/sb/starwarsfx](https://www.soundboard.com/sb/starwarsfx): ships, R2-D2, alarms, vehicles and the Cantina band. 11 of its 71 clips sit behind a human-verification page, so they aren't included.
- `public/audio/sw101/` comes from the [101soundboards Star Wars board](https://www.101soundboards.com/boards/34524-star-wars-soundboard): lightsabers, named blasters, the Force, voices and the score.

Sound effects cover fights and board events:

- **Sabers:** each fighter ignites, then swings, clashes and hits.
- **Blasters:** every shooter has its own weapon sound.
- **Destroyed pieces:** TIE and X-wing explosions, plus victims' cries.
- **Voices:** winners sometimes speak a line, such as Grievous meeting Obi-Wan.
- **Check:** "It's a trap!" for the light side, the Imperial alarm for the dark side.
- **Board:** R2-D2 chirps, Vader breathes when selected, and the AT-ST and troopers have footsteps.
- **Endings:** a celebration or the Imperial March when the game ends.

Settings › Audio picks the background music (one theme on repeat, or everything shuffled) and toggles character voices and scene ambience. The clips belong to Lucasfilm, so keep this build personal and don't publish it.

## Code map

| Path | What |
|---|---|
| `src/chess/engine.js` | Rules engine: legal moves, SAN, FEN, draws (perft-verified). |
| `src/chess/ai.js`, `ai.worker.js` | Alpha-beta AI in a Web Worker. |
| `src/game/controller.js` | Game flow, input, AI turns, undo, hints. |
| `src/game/roster.js`, `personas.js` | Who plays which piece; opponent personalities. |
| `src/scene/hologram.js` | Hologram and painted shaders (scanlines, fresnel, flicker, glitch, dissolve). |
| `src/scene/board.js` | Reflective holo board shader and move highlights. |
| `src/scene/pieces.js` | Piece views and move, capture and promotion animations. |
| `src/scene/environments.js` | Background sets. |
| `src/scene/camera.js` | Camera presets, fly-to transitions, action shots. |
| `src/ui/hud.js`, `gallery.js` | HUD, dialogs and the Holo-Archive viewer. |

Run the engine tests (perft and AI):

```bash
npm test
```
