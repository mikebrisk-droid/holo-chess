# Holochess model style guide

Every chess piece is a procedurally modelled figure built by a Python script in
`blender/models/<id>.py` using the toolkit in `blender/holo/core.py` (read its docstrings first).
The three.js game loads `public/models/<id>.glb` + `<id>.json` and renders each figure as a
flickering, translucent hologram (team-tinted, scanlines, fresnel rim, bloom) or as a solid painted
miniature (setting). Both modes use the baked vertex colours.

## Build & iterate

```bash
blender -b --factory-startup -P blender/build.py -- <id> [<id> ...]
```
Then look at `blender/previews/<id>.png` (front, 3/4, side, back views; cyan line = ground,
orange line = 1.0 height, small cyan ticks = ±0.42 footprint). Iterate until it reads well.
Build time per model should stay under ~20 s.

## Hard conventions
* 1 unit = 1 chess square. Stand on z=0, centred at the origin, **front faces −Y**.
* Footprint: body within radius ~0.42 of the origin (weapons/capes may poke out to ~0.5).
* Natural heights: adult humanoid ≈ 1.0 (top of head/hair), Chewbacca ≈ 1.15, Yoda ≈ 0.6.
  The game rescales each model to its chess slot; set `META["scale_bias"]` (<1 for small
  characters like Yoda so they still look small next to others).
* `finalize()` budget: ≤ 16k triangles (it auto-decimates). Prefer `subsurf=1..2` on skin parts.
* Use `glow=True` only for light sources: lightsaber blades, monster eyes, control lights.
* Never use pure black: darkest colour ≈ `#24262b` (Vader/Kylo black ≈ `#2a2c31`) so the
  baked AO and form still read when rendered as a hologram. Keep strong value contrast between
  colour blocks (white tunic vs brown boots, etc.).

## META
```python
META = {"id": "luke", "name": "Luke Skywalker", "side": "light",   # light | dark | neutral
        "kind": "character",                                        # character | monster | prop
        "piece": "k",                                               # designed chess slot k q r b n p
        "scale_bias": 1.0}
```

## Quality bar v2 (characters) — sculpted vinyl, not inflated blobs
The user explicitly wants professional Disney Infinity 3.0–level figures. Smooth skin-modifier
blobs are NOT acceptable for characters. Build **cage meshes + creases + subdivision**:
* `core.loft(rings, crease_rings=..., crease_seams=...)` with `core.ring(center, core.superellipse(...))`
  sections for torso, limbs, boots, helmets; hand-placed vertex rings for heads and hands.
* `core.crease(part, fn)` / crease loops on jaw lines, brow ridges, cheek planes, lapels, cuffs,
  boot straps, armour plates; then `core.subsurf(part, 2..3)`.
* Cloth panels (tabards, tunic flaps, capes, robe layers, sashes, vest lapels):
  `core.surface(...)` sheet → `core.solidify(part, thickness)` (crisp creased rim) → `core.subsurf`.
  Hems end in clean angular points; a few strong folds, no noise.
* Separate parts at colour boundaries so paint edges stay crisp.
* Faces: planar & chiselled — angular jaw, squared chin, cheekbones, heavy brow ridge angled toward
  the nose, defined nose bridge, almond eyes with thick upper lids, defined lips. Hair = a few big
  sculpted clumps with sharp tips.
* Proportions: broad shoulders/chest, narrow waist, long legs, BIG hands, chunky banded boots.
* Strong line of action in the pose (lunge / crouch / reach).
* Budget up to 32k tris (`FINALIZE = {"budget": 32000}`); control density with cage resolution.
* Judge with `blender/previews/<id>_hero.png` (big 3/4 clay render + face close-up, made
  automatically for kind="character"; set `META["face_z"]` = eye height for the close-up).

## Look: characters (Disney Infinity 3.0 figure style)
Stylised vinyl action figures, not realistic: big head (~1/5 of height), strong jaw/chin for men,
large expressive almond eyes, chunky hands (mitten-like with a separate thumb is fine), large
boots/feet, broad shoulders and narrow waist on heroes, sculpted solid-mass hair, clothes as clean
colour blocks with a few sculpted folds, belts/pouches as separate rounded pieces. **Dynamic
action pose** (wide stance, slight crouch, weapon raised or aimed) but compact enough to fit the
square. Signature props make them instantly recognisable from across the board (sabers, blasters,
helmets, hair, capes).

## Look: monsters (dejarik stop-motion creatures)
Reference photos: `/private/tmp/claude-501/-Users-brisk-CODE-holo-chess/e781bf18-668c-4b4f-a92b-42763eafe604/images/1.webp`
(film still), `2.webp` and `3.webp` (prop replicas). Lumpy hand-sculpted clay creatures:
exaggerated anatomy, wrinkled/warty skin (use `displace=` noise and `mottled()` colours), open
toothy maws, gnarled limbs, hunched dynamic poses, muted naturalistic colours (pale blue-grey,
violet, ochre, olive, flesh).

## Readability
Pieces are seen from ~3–8 squares away at 30–60° elevation. Silhouette first, then big colour
blocks, then detail. Each figure must be distinguishable from all others at a glance.
