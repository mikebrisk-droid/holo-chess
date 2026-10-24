#!/usr/bin/env bash
# Re-pose / re-bake / re-import every user-supplied figure with its tuned settings.
#   bash blender/rigged/rebuild.sh            # all figures
#   bash blender/rigged/rebuild.sh grievous   # just one
# --scale-bias compensates figures whose measured height includes raised weapons or hands
# (the game scales each figure so its top = the chess slot's height).
# Recipes that pass poses= (or softpose's export poses) also bake battle action poses as morph targets.
set -euo pipefail
cd "$(dirname "$0")/../.."
B="blender -b"
IMPORT="$B --factory-startup -P blender/import_figure.py --"
only="${1:-}"
run() { [[ -z "$only" || "$only" == "$1" ]]; }

if run vader; then
  $B -Y assets/vendor/vader-src/VADER/VADER.blend -P blender/rigged/vader_pose.py -- assets/vendor/vader/vader_posed.glb
  $IMPORT assets/vendor/vader/vader_posed.glb --id vader --name "Darth Vader" --side dark --piece k --scale-bias 0.94 --budget 40000 --face-z 0.92
fi
if run maul; then
  $B -Y "assets/vendor/maul-src/DARTH MAUL/FIGHTER.blend" -P blender/rigged/maul.py -- assets/vendor/maul/maul_posed.glb
  $IMPORT assets/vendor/maul/maul_posed.glb --id maul --name "Darth Maul" --side dark --piece b --budget 40000 --face-z 0.86
fi
if run ahsoka; then
  $B -Y "assets/vendor/ahsoka-rig-src/Ahsoka Rig/[XP]Ahsoka_Rig.blend" -P blender/rigged/ahsoka.py -- assets/vendor/ahsoka/ahsoka_posed.glb
  $IMPORT assets/vendor/ahsoka/ahsoka_posed.glb --id ahsoka --name "Ahsoka Tano" --side light --piece q --budget 40000 --face-z 0.88 --tex 2048 --glow none
fi
if run trooper; then
  $B --factory-startup -P blender/rigged/trooper.py -- assets/vendor/trooper/trooper_posed.glb
  $IMPORT assets/vendor/trooper/trooper_posed.glb --id trooper --name "First Order Stormtrooper" --side dark --piece p --budget 24000 --face-z 0.9 --glow none
fi
if run grievous; then
  $B -Y assets/vendor/grievous-src/Grievous_horizontal.blend -P blender/rigged/grievous.py -- assets/vendor/grievous/grievous_posed.glb
  $IMPORT assets/vendor/grievous/grievous_posed.glb --id grievous --name "General Grievous" --side dark --piece k --scale-bias 1.5 --budget 45000 --glow none
fi
if run grogu; then
  $B -Y "assets/vendor/grogu-src/the child with pendant/The child with pendant.blend" -P blender/rigged/grogu.py -- assets/vendor/grogu/grogu_posed.glb
  $IMPORT assets/vendor/grogu/grogu_posed.glb --id grogu --name "Grogu" --side light --piece p --scale-bias 0.6 --yaw 180 --budget 22000 --glow none
fi
if run b1; then
  $B -Y assets/vendor/b1-src/b1.blend -P blender/rigged/b1.py -- assets/vendor/b1/b1_posed.glb
  $IMPORT assets/vendor/b1/b1_posed.glb --id b1 --name "B1 Battle Droid" --side dark --piece p --budget 20000 --ao 0.5 --glow none
fi
if run sidious; then
  # high-detail sculpt (static) soft-posed; the earlier rigged pack recipe is blender/rigged/sidious.py
  $B --factory-startup -P blender/rigged/sidious_glb.py -- assets/vendor/sidious-glb/sidious_posed.glb
  $IMPORT assets/vendor/sidious-glb/sidious_posed.glb --id sidious --name "Darth Sidious" --side dark --piece q --budget 40000 --tex 2048 --face-z 0.9 --glow none
fi
if run r2d2; then
  $B -Y assets/vendor/r2-src/R2-D2.blend -P blender/rigged/r2d2.py -- assets/vendor/r2d2/r2d2_posed.glb
  $IMPORT assets/vendor/r2d2/r2d2_posed.glb --id r2d2 --name "R2-D2" --side light --kind character --piece r --scale-bias 0.88 --budget 35000 --tex 2048
fi
if run c3po; then
  $B --factory-startup -P blender/rigged/c3po.py -- assets/vendor/c3po/c3po_posed.glb
  $IMPORT assets/vendor/c3po/c3po_posed.glb --id c3po --name "C-3PO" --side light --kind character --piece b --budget 30000 --glow none
fi
if run k2so; then
  $B --factory-startup -P blender/rigged/k2so.py -- assets/vendor/k2so/k2so_posed.glb
  $IMPORT assets/vendor/k2so/k2so_posed.glb --id k2so --name "K-2SO" --side light --kind character --piece n --scale-bias 1.15 --budget 30000 --tex 2048 --glow none
fi
if run b2; then
  $B --factory-startup -P blender/rigged/b2.py -- assets/vendor/b2/b2_posed.glb
  $IMPORT assets/vendor/b2/b2_posed.glb --id b2 --name "B2 Super Battle Droid" --side dark --kind character --piece n --scale-bias 1.1 --budget 20000 --glow none
fi
if run obiwan; then
  $B --factory-startup -P blender/rigged/obiwan.py -- assets/vendor/obiwan/obiwan_posed.glb
  $IMPORT assets/vendor/obiwan/obiwan_posed.glb --id obiwan --name "Obi-Wan Kenobi" --side light --piece k --scale-bias 1.15 --budget 30000 --face-z 0.88 --glow none
fi
if run kylo; then
  $B --factory-startup -P blender/rigged/kylo.py -- assets/vendor/kylo/kylo_posed.glb
  $IMPORT assets/vendor/kylo/kylo_posed.glb --id kylo --name "Kylo Ren" --side dark --piece b --scale-bias 1.05 --budget 30000 --face-z 0.9 --glow none
fi
if run chewbacca; then
  $B --factory-startup -P blender/rigged/chewbacca.py -- assets/vendor/chewie-glb/chewbacca_posed.glb
  $IMPORT assets/vendor/chewie-glb/chewbacca_posed.glb --id chewbacca --name "Chewbacca" --side light --piece n --scale-bias 1.3 --budget 30000 --glow none
fi
if run yoda; then
  $B --factory-startup -P blender/rigged/yoda.py -- assets/vendor/yoda-glb/yoda_posed.glb
  $IMPORT assets/vendor/yoda-glb/yoda_posed.glb --id yoda --name "Yoda" --side light --piece b --scale-bias 0.72 --budget 40000 --tex 2048 --face-z 0.82 --glow none
fi
if run jarjar; then
  $B --factory-startup -P blender/rigged/jarjar.py -- assets/vendor/jarjar/jarjar_posed.glb
  $IMPORT assets/vendor/jarjar/jarjar_posed.glb --id jarjar --name "Jar Jar Binks" --side light --kind character --piece n --budget 10000 --face-z 0.9 --glow none
fi
if run han; then
  $B --factory-startup -P blender/rigged/han.py -- assets/vendor/han/han_posed.glb
  $IMPORT assets/vendor/han/han_posed.glb --id han --name "Han Solo" --side light --piece n --scale-bias 1.05 --budget 30000 --tex 2048 --face-z 0.9 --glow none
fi
# BD-1 (replaced by C-3PO; files parked in assets/vendor/bd1/parked):
#   $IMPORT assets/vendor/bd1/Untitled.obj --id bd1 --name "BD-1" --side light --kind character --piece p --scale-bias 0.85 --budget 30000 --ao 0.5 --glow none
if run atst; then
  $IMPORT assets/vendor/atst-src/SW_ATST.obj --id atst --name "AT-ST Walker" --side dark --kind prop --piece r --scale-bias 1.12 --budget 45000 --yaw -90 \
    --colors "Default=#7f848d,black=#2c2e33,rubber=#36373b,window=#1a2630,Gear=#5c616a" --ao 0.7
fi
