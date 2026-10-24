"""Obi-Wan Kenobi (Revenge of the Sith) from the user's rigged GLB: squared up into a Soresu guard — blade raised
in front, off hand reaching forward — with a blue blade added to his hilt, and action poses for a diagonal
cut: blade drawn back over his right shoulder, driven forward level, then down across to his left.

  blender -b --factory-startup -P blender/rigged/obiwan.py -- assets/vendor/obiwan/obiwan_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/obiwan/obiwan_posed.glb --id obiwan ...
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from biped import Biped, principal_axis, world_points  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/obiwan/obiwan_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

# the pack nests four 0.01 scales and stands turned ~30 degrees; scale to ~1.85 tall and square him to face -Y
b = Biped.load("assets/vendor/obiwan/obiwan.glb", root_scale=100, yaw=30)
import bpy  # noqa: E402

# hilt = the mesh skinned to a free-floating weapon bone: bake it into a rigid part carried by his right hand.
# Its emitter is the end away from the grip (the hilt hangs blade-down in his fist).
hilt = b.rigid_copy(bpy.data.objects["Object_12"], "R Hand", "hilt_R")
pts = world_points(hilt)
c, axis, lo, hi = principal_axis(pts)
hand = b.joint(b.bone("R Hand"))
ends = (c + axis * lo, c + axis * hi)
emitter = max(ends, key=lambda p: (p - hand).length)
b.add_blade("R", emitter, (emitter - c).normalized(), length=0.92, radius=0.016, bone="R Hand", material="obi_blade")

GUARD_L = ((0.30, -0.50, -0.81), (0.15, -0.97, 0.18))    # off hand reaching toward the opponent


def pose(r_upper, r_fore, blade, l_arm=GUARD_L, turn=0.0):
    if turn:
        b.turn("Spine1", (0, 0, 1), turn)
    b.arm("R", r_upper, r_fore)
    b.arm("L", *l_arm)
    b.aim_blade("R", blade)


# Soresu guard: sword hand at the chest, blade angled up and forward
pose((-0.22, -0.35, -0.91), (0.20, -0.93, 0.30), (0.10, -0.45, 0.89))


def windup(r):
    pose((-0.55, 0.25, 0.80), (-0.10, 0.35, 0.93), (-0.30, 0.30, 0.90), turn=-20)


def swing(r):
    pose((-0.20, -0.75, 0.62), (0.00, -0.95, 0.30), (0.00, -0.95, 0.30))


def strike(r):
    pose((0.00, -0.90, -0.40), (0.35, -0.85, -0.38), (0.45, -0.60, -0.65),
         l_arm=((0.40, 0.20, -0.90), (0.20, -0.30, -0.93)), turn=22)


KEEP = ["Object_8", "Object_10", "hilt_R", "blade_R"]
COLOURS = {"high_ObiwanKenobi": None, "high_ObiwanKenobi_wp": None, "obi_blade": "glow:#3d8bff"}
b.export(KEEP, COLOURS, OUT, preview=PREVIEW, poses={"windup": windup, "swing": swing, "strike": strike})
