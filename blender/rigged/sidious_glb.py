"""Darth Sidious from the user's high-detail Sketchfab GLB (static sculpt, no rig): sleeves soft-posed so his
clawed hands come forward, with Force-lightning action poses — arms drawn up and back to gather power, then both
hands thrust at the target.

  blender -b --factory-startup -P blender/rigged/sidious_glb.py -- assets/vendor/sidious-glb/sidious_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/sidious-glb/sidious_posed.glb --id sidious ...
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from softpose import Figure, Arm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/sidious-glb/sidious_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

f = Figure.load("assets/vendor/sidious-glb/sidious.glb")
# ~2.86 tall, faces -Y, his left is +X; rest arms (A-pose) run from the shoulder down to the hands at the sides.
# inner keeps the robe's body still; radius covers the wide sleeves.
L = Arm(shoulder=(0.36, -0.08, 2.24), elbow=(0.72, -0.14, 1.88), hand=(1.05, -0.20, 1.52), radius=0.2, inner=0.4)
R = Arm(shoulder=(-0.36, -0.08, 2.24), elbow=(-0.72, -0.14, 1.88), hand=(-1.05, -0.20, 1.52), radius=0.2, inner=0.4)


def mirror(d):
    return (-d[0], d[1], d[2])


def both(upper, fore):
    return {L: (upper, fore), R: (mirror(upper), mirror(fore))}


BASE = both((0.50, -0.22, -0.84), (0.30, -0.80, -0.52))          # claws held forward at the waist
POSES = {
    "windup": both((0.82, 0.18, 0.10), (0.25, -0.20, 0.95)),      # hands drawn up beside his head
    "strike": both((0.28, -0.92, -0.26), (0.10, -0.99, 0.02)),    # both hands thrust at the target
}
f.export(OUT, base=BASE, poses=POSES, preview=PREVIEW)
