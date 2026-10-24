"""B1 battle droid from the user's B1 DROID.blend: aiming its E-5 blaster at chest height.
The pack's textures aren't included, so parts are painted in B1 tan with darker joints.

  blender -b -Y assets/vendor/b1-src/b1.blend -P blender/rigged/b1.py -- assets/vendor/b1/b1_posed.glb [--preview PREFIX]
"""
import bpy, sys, os
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

V = Vector
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/b1/b1_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None
FLIP = os.environ.get("RIFLE_FLIP", "0") == "1"

r = Rig("droid rig")
rig = r.rig
# the rig is in IK mode (switch = 1): move the IK hand controllers and elbow poles, the chains follow
A = rig.matrix_world.inverted()


def move_to(name, world_pos):
    pb = rig.pose.bones[name]
    M = pb.matrix.copy()
    M.translation = A @ V(world_pos)
    pb.matrix = M
    r.upd()


# figure faces -Y (radio pack on its back, +Y); its LEFT is +X. Rifle shouldered at chest height.
move_to("hand_ik_controller.R", (-0.040, -0.118, 0.492))
move_to("hand_ik_controller.L", (0.012, -0.178, 0.505))
move_to("pole_arm_ik_controller.R", (-0.20, 0.10, 0.40))
move_to("pole_arm_ik_controller.L", (0.20, 0.05, 0.38))

# E-5 blaster: barrel = longest axis of the mesh; grip = its lowest point; seat grip in the right hand
gun = bpy.data.objects["rifle gun"]
dg = bpy.context.evaluated_depsgraph_get()
ev = gun.evaluated_get(dg)
me = ev.to_mesh()
pts = [gun.matrix_world @ v.co for v in me.vertices]
ev.to_mesh_clear()
mn = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
ext = mx - mn
ax_i = max(range(3), key=lambda i: ext[i])
axis = V((0, 0, 0))
axis[ax_i] = 1.0
grip = min(pts, key=lambda p: p.z)            # bottom of the pistol grip
ctr = (mn + mx) / 2
# the muzzle is the end farther from the grip
if (ctr - grip).dot(axis) < 0:
    axis = -axis
if FLIP:
    axis = -axis
q = axis.rotation_difference(V((0.0, -1.0, 0.04)).normalized())
hb = rig.pose.bones["hand.R"]
fist = rig.matrix_world @ hb.head.lerp(hb.tail, 0.6)
grip_top = grip + V((0, 0, ext.z * 0.45))
gun.matrix_world = Matrix.Translation(fist) @ q.to_matrix().to_4x4() @ Matrix.Translation(-grip_top) @ gun.matrix_world
r.upd()

KEEP = [o.name for o in bpy.context.scene.objects if o.type == "MESH" and o.data.polygons and o.visible_get() and not o.hide_render]
TAN, JOINT = "#c8b083", "#9b8763"
COLOURS = {"gun": "#3a3a3d", "Material.042": "glow:#ff6a5a", "Material.032": "#8b8b8e", "Material.031": "#8b8b8e",
           "Material": "#cfb78a", "Material.001": "#c4ac7e"}
for n in ("Material.016", "Material.017", "Material.018", "Material.019", "Material.020", "Material.021",
          "Material.022", "Material.025", "Material.026", "Material.038", "Material.039", "Material.041",
          "Material.006", "Material.007"):
    COLOURS[n] = JOINT
r.export(KEEP, COLOURS, OUT, default=TAN, preview=PREVIEW)
