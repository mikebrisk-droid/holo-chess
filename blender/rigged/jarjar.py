"""Jar Jar Binks from the user's rigged GLB (Mixamo skeleton plus an idle take): stood up with his long arms
dangling, and comic battle poses — flailing in a panic, then pitching forward with both arms flung out as a
booma (Gungan energy ball) flies from his hands, more by accident than design.

  blender -b --factory-startup -P blender/rigged/jarjar.py -- assets/vendor/jarjar/jarjar_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/jarjar/jarjar_posed.glb --id jarjar ...
"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/jarjar/jarjar_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath("assets/vendor/jarjar/jarjar.glb"))
for o in [o for o in bpy.context.scene.objects if o.name == "Icosphere"]:
    bpy.data.objects.remove(o, do_unlink=True)
rig_ob = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
r = Rig(rig_ob)
r.reset()   # drop the idle take: Mixamo T-pose rest


def bone(name):   # "LeftArm" -> "mixamorig:LeftArm_25"
    return next(pb.name for pb in rig_ob.pose.bones if pb.name.split(":")[-1].rsplit("_", 1)[0] == name)


def arm(side, upper, fore):
    r.aim_child(bone(f"{side}Arm"), bone(f"{side}ForeArm"), upper)
    r.aim_child(bone(f"{side}ForeArm"), bone(f"{side}Hand"), fore)


def mirror(d):
    return (-d[0], d[1], d[2])


# he faces -Y; his left is +X. Long arms hanging loose a little forward, hands floppy
arm("Left", (0.20, -0.10, -0.97), (0.10, -0.35, -0.93))
arm("Right", mirror((0.20, -0.10, -0.97)), mirror((0.10, -0.35, -0.93)))


def windup(r):
    """Panic: one arm flung up, the other windmilling out behind, head thrown back."""
    r.rotate_about(bone("Head"), (1, 0, 0), -14)
    arm("Left", (0.55, 0.10, 0.83), (0.15, -0.30, 0.94))
    arm("Right", (-0.85, 0.45, 0.25), (-0.35, 0.40, 0.85))


def strike(r):
    """Pitching forward, both arms flung out in front (the booma leaves his hands)."""
    r.rotate_about(bone("Spine1"), (1, 0, 0), 12)
    arm("Left", (0.25, -0.95, 0.15), (0.15, -0.97, 0.20))
    arm("Right", (-0.25, -0.95, 0.15), (-0.15, -0.97, 0.20))


KEEP = [o.name for o in bpy.context.scene.objects if o.type == "MESH"]
COLOURS = {m.name: None for m in bpy.data.materials}
r.export(KEEP, COLOURS, OUT, preview=PREVIEW, poses={"windup": windup, "strike": strike})
