"""C-3PO from the user's Sketchfab GLB (static A-pose, no rig): arms soft-posed into his stiff, elbows-bent
stance, with action poses for battles — throwing his arms up in a panic, then aiming a blaster hand forward
(the Attack of the Clones droid-factory gag).

  blender -b --factory-startup -P blender/rigged/c3po.py -- assets/vendor/c3po/c3po_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/c3po/c3po_posed.glb --id c3po ...
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from softpose import Figure, Arm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/c3po/c3po_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

f = Figure.load("assets/vendor/c3po/c3po.glb")
# model units: ~183 tall, faces -Y, his left is +X. Rest arms hang ~53 degrees below horizontal.
L = Arm(shoulder=(25, 1, 138), elbow=(43, 1, 114), hand=(58, 3, 93), radius=7.5)
R = Arm(shoulder=(-25, 1, 138), elbow=(-43, 1, 114), hand=(-58, 3, 93), radius=7.5)


def mirror(d):
    return (-d[0], d[1], d[2])


def both(upper, fore):
    return {L: (upper, fore), R: (mirror(upper), mirror(fore))}


BASE = both((0.30, -0.06, -0.95), (0.16, -0.52, -0.84))          # arms close, elbows bent forward
POSES = {
    "windup": both((0.78, -0.12, 0.62), (0.30, -0.30, 0.90)),     # "We're doomed!" - arms flung up
    "strike": {R: ((-0.14, -0.98, 0.10), (-0.05, -0.99, 0.10)),    # right arm levelled at the target
               L: ((0.60, -0.15, 0.30), (0.30, -0.45, 0.84))},     # left still up in alarm
}
f.export(OUT, base=BASE, poses=POSES, preview=PREVIEW)
