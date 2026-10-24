"""K-2SO from the user's rigged Sketchfab GLB (T-pose skeleton plus a walk cycle): posed standing with his long
arms hanging, and action poses for battle — the reprogrammed security droid winds up and clubs his target with a swinging arm
(how he deals with stormtroopers in Rogue One).

  blender -b --factory-startup -P blender/rigged/k2so.py -- assets/vendor/k2so/k2so_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/k2so/k2so_posed.glb --id k2so ...
"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/k2so/k2so_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath("assets/vendor/k2so/k2so.glb"))
for o in [o for o in bpy.context.scene.objects if o.name == "Icosphere"]:
    bpy.data.objects.remove(o, do_unlink=True)
r = Rig("Object_4")
r.reset()   # drops the walk cycle, back to the T-pose rest

# ~3.15 tall, faces -Y, his left is +X ("l_" bones). Shoulder -> elbow -> wrist.
ARM = {s: (f"{s}_shoulder_{a}", f"{s}_elbow_{b}", f"{s}_wrist_{c}") for s, a, b, c in (("l", "034", "035", "037"), ("r", "068", "069", "070"))}


def arm(side, upper, fore):
    sh, el, wr = ARM[side]
    r.aim_child(sh, el, upper)
    r.aim_child(el, wr, fore)


def mirror(d):
    return (-d[0], d[1], d[2])


# standing tall: long arms hanging a little forward of the hips (no stoop - his rest neck already leans forward)
r.rotate_about("neckA_027", (1, 0, 0), -10)
BASE_L = ((0.16, -0.06, -0.98), (0.06, -0.28, -0.96))
arm("l", *BASE_L)
arm("r", mirror(BASE_L[0]), mirror(BASE_L[1]))


def windup(r):
    """Coils to his right, right elbow drawn back and out, fist cocked by his head for a swinging blow."""
    r.rotate_about("spineD_024", (0, 0, 1), -24)
    arm("r", (-0.68, 0.58, 0.20), (0.15, 0.10, 0.98))


def strike(r):
    """Unwinds through the swing, right arm flung across and forward at chest height."""
    r.rotate_about("spineD_024", (0, 0, 1), 28)
    r.rotate_about("spineD_024", (1, 0, 0), 6)
    arm("r", (0.05, -0.97, 0.20), (0.55, -0.82, 0.10))


KEEP = ["0", "1", "2"]
COLOURS = {"Body": None, "Head": None, "Misc": None}
r.export(KEEP, COLOURS, OUT, preview=PREVIEW, poses={"windup": windup, "strike": strike})
