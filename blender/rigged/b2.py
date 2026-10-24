"""B2 super battle droid from the user's Sketchfab GLB (rigid parts, no rig). His right wrist blaster already
points forward; for battles he brings both wrist blasters level and fires from each arm in turn.

  blender -b --factory-startup -P blender/rigged/b2.py -- assets/vendor/b2/b2_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/b2/b2_posed.glb --id b2 ...
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector as V
from softpose import Figure, turn_parts  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/b2/b2_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

f = Figure.load("assets/vendor/b2/b2.glb")
# ~2.04 tall (z -1.08..0.96), faces -Y, his left is +X. Forearm assemblies (named after their parent empties):
LEFT_FORE = ["Plane.012_24", "Cube.006_18", "Cube.007_19", "Cube.008_20", "Cube.009_21", "Cube.010_22", "Cylinder.001_23"]
RIGHT_FORE = ["Plane.010_39", "Cube.013_34", "Cube.014_33", "Cube.015_36", "Cube.016_35", "Cube.017_37", "Cylinder.003_38"]
L_ELBOW, R_ELBOW = V((0.53, 0.0, 0.19)), V((-0.60, -0.17, 0.26))
L_DIR, R_DIR = V((0.0, -0.36, -0.93)), V((0.04, -0.72, 0.69))   # rest forearm directions (elbow -> wrist)
L_IDS = {f.part_of[n] for n in LEFT_FORE}
R_IDS = {f.part_of[n] for n in RIGHT_FORE}


def aim(left_dir, right_dir):
    def pose(rest):
        c = turn_parts(rest, f.parts, L_IDS, L_ELBOW, L_DIR.rotation_difference(V(left_dir).normalized()))
        return turn_parts(c, f.parts, R_IDS, R_ELBOW, R_DIR.rotation_difference(V(right_dir).normalized()))
    return pose


POSES = {
    "windup": aim((0.02, -0.80, -0.60), (0.04, -0.55, 0.83)),   # left arm swinging up, right cocked high
    "strike": aim((0.03, -0.97, 0.22), (-0.03, -0.97, 0.22)),   # both wrist blasters levelled at the target
}
# the skeleton's arms for walking: shoulders inside the shell, each forearm from its elbow along its rest direction
ARMS = {"shoulder.L": (0.45, 0.0, 0.55), "elbow.L": L_ELBOW, "wrist.L": L_ELBOW + L_DIR * 0.45,
        "shoulder.R": (-0.45, -0.05, 0.55), "elbow.R": R_ELBOW, "wrist.R": R_ELBOW + R_DIR * 0.45}
f.export(OUT, poses=POSES, preview=PREVIEW, joints=ARMS)
