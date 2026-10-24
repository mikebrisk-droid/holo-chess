#!/usr/bin/env bash
# Re-import every downloaded background set with its tuned placement (see blender/import_scene.py).
#   bash blender/import_scenes.sh           # all
#   bash blender/import_scenes.sh falcon    # one
# Sources live in assets/vendor/scenes/<id>/source.glb (Sketchfab downloads) or, with src=..., the scifi3d pack converted to OBJ
# (assets/vendor/scenes/scifi3d/<name>/converted.obj, made from the .3ds with assimp). Credits: assets/vendor/scenes/credits.json.
set -euo pipefail
cd "$(dirname "$0")/.."
only="${1:-}"
imp() {
  local id=$1; shift
  [[ -z "$only" || "$only" == "$id" ]] || return 0
  blender -b --factory-startup -P blender/import_scene.py -- "${src:-assets/vendor/scenes/$id/source.glb}" --id "$id" "$@" 2>&1 | grep -E "^\[scene\]|Error|Traceback" || true
}
imp falcon    --anchor=-5.8,-7.2,-1.9 --clear 2.5                      # Millennium Falcon main hold, centre of the curved lounge
imp bridge    --anchor=-0.25,-9.7,0.0 --clear 5.5 --clear-height 30 --cut-above 8.4 --budget 200000 --tex 1024   # ISD bridge, on the command room's holo-projector; ceiling truss and lamp over the board cut off
imp council   --anchor=0,0.5,0 --clear 2                               # Jedi Council chamber (metres; Coruscant skybox around it)
imp mustafar  --anchor=-455,86,-14 --scale 0.042 --clear 11 --clear-height 6   # Mustafar control room (cm), conference table cleared
imp briefing  --anchor=0,0,0.0 --clear 3.5                             # Home One briefing room, on the holo-projector
imp trench    --anchor=10.6,11.6,-1.8 --yaw 90 --budget 200000         # Death Star trench floor, looking down the trench
imp geonosis  --anchor=0,0,751.8 --scale 0.005 --clear 2 --budget 200000   # Geonosis execution arena floor
imp isdhangar --anchor=0,0.5,0 --drop "^Icosphere" --tex 8192         # ISD hangar: high-res panorama sphere, board on its catwalk
SF=assets/vendor/scenes/scifi3d
src=$SF/galacticsenate/converted.obj imp senate  --weld --anchor=-6,2016,1187.9 --scale 0.03 --clear 9 --budget 200000  # Galactic Senate, on the Chancellor's podium
