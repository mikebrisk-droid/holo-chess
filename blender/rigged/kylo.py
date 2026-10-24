"""Kylo Ren from the user's rigged GLB: turned to face -Y, crossguard saber re-hung on his sword hand (the pack
leaves the blades on the armature), main blade lengthened to film proportions, and posed in a low, aggressive
guard with his off hand clawed forward. Action poses: the saber hauled up over his right shoulder, then a heavy
chopping blow — Kylo fights with raw power rather than finesse.

  blender -b --factory-startup -P blender/rigged/kylo.py -- assets/vendor/kylo/kylo_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/kylo/kylo_posed.glb --id kylo ...
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix  # noqa: E402
from biped import Biped, principal_axis, world_points  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/kylo/kylo_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

b = Biped.load("assets/vendor/kylo/kylo.glb", yaw=156)   # the pack faces away, turned; square him to -Y
import bpy  # noqa: E402

# main blade (Object_15) and crossguard (Object_13): carry both on the sword hand; stretch the main blade 1.35x
blade, guard = bpy.data.objects["Object_15"], bpy.data.objects["Object_13"]
c, axis, lo, hi = principal_axis(world_points(blade))
hand = b.joint(b.bone("R Hand"))
if (c + axis * hi - hand).length < (c + axis * lo - hand).length:
    axis, lo, hi = -axis, -hi, -lo
emitter = c + axis * lo
blade.matrix_world = Matrix.Translation(emitter) @ Matrix.Scale(1.35, 4, axis) @ Matrix.Translation(-emitter) @ blade.matrix_world
for o in (blade, guard):
    b.carry(o, "R Hand")
b.register_blade("R", blade, axis)

GUARD_L = ((0.35, -0.50, -0.79), (0.20, -0.95, 0.25))   # off hand clawed toward the enemy


def pose(r_upper, r_fore, blade_dir, l_arm=GUARD_L, turn=0.0, lean=0.0):
    if turn:
        b.turn("Spine1", (0, 0, 1), turn)
    if lean:
        b.turn("Spine1", (1, 0, 0), lean)
    b.arm("R", r_upper, r_fore)
    b.arm("L", *l_arm)
    b.aim_blade("R", blade_dir)


# low guard: sword hand at his hip, blade angled up toward the opponent
pose((-0.25, -0.20, -0.95), (0.10, -0.85, 0.50), (0.15, -0.75, 0.64))


def windup(r):
    pose((-0.40, 0.15, 0.90), (0.10, 0.25, 0.96), (-0.15, 0.50, 0.85), turn=-15)


def swing(r):
    pose((-0.15, -0.70, 0.70), (0.05, -0.90, 0.42), (0.00, -0.80, 0.60))


def strike(r):
    pose((-0.05, -0.85, -0.50), (0.10, -0.80, -0.60), (0.10, -0.55, -0.83),
         l_arm=((0.40, 0.10, -0.91), (0.25, -0.40, -0.88)), turn=10, lean=8)


KEEP = ["Object_7", "Object_9", "Object_11", "Object_13", "Object_15"]
COLOURS = {"high_kyloRen_body": None, "high_kyloRen_cape": None, "high_kyloRen_head": None, "blue_glow": "glow:#ff2418"}
b.export(KEEP, COLOURS, OUT, preview=PREVIEW, poses={"windup": windup, "swing": swing, "strike": strike})
