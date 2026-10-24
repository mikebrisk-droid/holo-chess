"""General Grievous from the user's Grievous_horizontal.blend — already posed with four lightsabers; this
recolours (the pack's textures aren't included), makes the blades glow, and bakes a GLB.

  blender -b -Y assets/vendor/grievous-src/Grievous_horizontal.blend -P blender/rigged/grievous.py -- assets/vendor/grievous/grievous_posed.glb [--preview PREFIX]
"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/grievous/grievous_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

r = Rig("Rig")   # keep the authored pose: no reset
# freeze the authored pose (frame 200 of the rig's and saber empties' actions) into plain values, then drop
# those actions so they can't overwrite the pose edits below
dg = bpy.context.evaluated_depsgraph_get()
for o in [r.rig] + [o for o in bpy.data.objects if o.name.startswith("parent_")]:
    if not (o.animation_data and o.animation_data.action):
        continue
    ev = o.evaluated_get(dg)
    if o.type == "ARMATURE":
        for pb in o.pose.bones:
            e = ev.pose.bones[pb.name]
            pb.rotation_mode = e.rotation_mode
            pb.location, pb.rotation_quaternion = e.location.copy(), e.rotation_quaternion.copy()
            pb.rotation_euler, pb.scale = e.rotation_euler.copy(), e.scale.copy()
            for c, ce in zip(pb.constraints, e.constraints):
                c.influence = ce.influence
    o.location, o.rotation_euler, o.scale = ev.location.copy(), ev.rotation_euler.copy(), ev.scale.copy()
    o.animation_data.action = None
for o in bpy.data.objects:
    for m in o.modifiers:
        if m.type == "CLOTH":
            m.show_viewport = m.show_render = False
r.upd()


# --- action poses (morph targets). Grievous fights with all four arms: he rears up with the blades fanned,
# sweeps them in, and drives all four forward in a thrusting stab (his "thrust surge").
# Upper arms = upper_arm_1.*, lower arms = upper_arm_2.* (the visible forearms follow via Child Of constraints).
# He faces -Y; his left is +X. About world Z, + turns a right (-X) arm forward; about world Y, + raises it.
# The sabers hang off empties that follow his palm bones through Child Of constraints caught in dependency
# cycles, so they can lag a pose behind. Each pose instead carries every saber part explicitly by its palm's motion.
SABER_PALM = {"parent_adi": "palm_1.R", "parent_anakin": "palm_2.R", "parent_luke": "palm_1.L", "parent_obi": "palm_2.L"}


def descendants(o):
    out = []
    for c in o.children:
        out.append(c)
        out.extend(descendants(c))
    return out


def palm_world(name):
    ev = r.rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return (ev.matrix_world @ ev.pose.bones[name].matrix).copy()


for _ in range(3):
    r.upd()
BASE_PALM = {e: palm_world(b) for e, b in SABER_PALM.items()}
_dg = bpy.context.evaluated_depsgraph_get()
SABER_PARTS = {e: [(c.name, c.evaluated_get(_dg).matrix_world.copy()) for c in descendants(bpy.data.objects[e])]
               for e in SABER_PALM}


def reseat():
    for _ in range(3):
        r.upd()
    for e, b in SABER_PALM.items():
        T = palm_world(b) @ BASE_PALM[e].inverted()
        for name, W in SABER_PARTS[e]:
            c = bpy.data.objects[name]
            c.parent = None
            c.matrix_world = T @ W
    r.upd()


def arm(side, which, fwd, up):
    sg = 1 if side == "R" else -1
    n = f"upper_arm_{which}.{side}"
    r.rotate_about(n, (0, 0, 1), fwd * sg)
    r.rotate_about(n, (0, 1, 0), up * sg)


def windup(r):
    r.rotate_about("chest", (1, 0, 0), -8)
    for s in "RL":
        arm(s, 1, -22, 22)
        arm(s, 2, -32, 12)
    reseat()


def swing(r):
    r.rotate_about("chest", (1, 0, 0), 5)
    for s in "RL":
        arm(s, 1, 40, -8)
        arm(s, 2, 45, 18)
    reseat()


def strike(r):
    r.rotate_about("chest", (1, 0, 0), 12)
    for s in "RL":
        arm(s, 1, 68, -22)
        arm(s, 2, 68, 34)
    reseat()
KEEP = [o.name for o in bpy.context.scene.objects if o.type == "MESH" and o.data.polygons and o.visible_get()
        and not o.hide_render and not o.name.startswith(("WGT", "cs_"))]
HILT = "#c4c8cf"
COLOURS = {"base": "#d9cfb5", "grey_metal": "#6f6466", "dark_grey": "#3d3e42", "chest_details": "#6e6766",
           "tubes": "#45464a", "piel": "#4a2a1e", "ojos": "glow:#ffcc33", "chest": "#5a3328",
           "Anakin_lightsaber": HILT, "adi_gallia_lightsaber": HILT, "luke_lightsaber": HILT, "obiwan_lightsaber": HILT,
           "saber_light_blue": "glow:#2a6cff", "saber_light_green": "glow:#2cff3c"}
r.export(KEEP, COLOURS, OUT, default="#6f6466", preview=PREVIEW,
         poses={"windup": windup, "swing": swing, "strike": strike})
