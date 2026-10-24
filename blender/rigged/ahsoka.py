"""Ahsoka Tano from the user's Rigify-rigged "Ahsoka Rig" pack: crouched X-guard with both sabers crossed.

  blender -b -Y "assets/vendor/ahsoka-rig-src/Ahsoka Rig/[XP]Ahsoka_Rig.blend" -P blender/rigged/ahsoka.py -- assets/vendor/ahsoka/ahsoka_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/ahsoka/ahsoka_posed.glb --id ahsoka --name "Ahsoka Tano" --side light --piece q
"""
import bpy, sys, os, math
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

V = Vector
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/ahsoka/ahsoka_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None
CURL = float(os.environ.get("CURL_SIGN", "1"))

r = Rig("ahsokaaa_Rig")
r.reset()   # clears pose, sets IK_FK=1 (FK) wherever the property exists, freezes cloth
rig = r.rig

# vinyl-figure proportions: bigger head and hands
r.scale("head", 1.12)
for s in "LR":
    r.scale(f"hand_fk.{s}", 1.2)

# figure faces -Y, its LEFT is +X (".L"). Standing tall, feet a little apart, back straight.
# The mesh follows the FK spine chain, and its upper half inherits half the "chest" control's turn, so aim the chest
# first and then stand each spine bone up (aiming the chest alone folds the upper back forward into a hunch).
r.aim("chest", (0.0, 0.02, 1.0))
for name, d in (("spine_fk", (0.0, 0.06, 1.0)), ("spine_fk.001", (0.0, 0.0, 1.0)),
                ("spine_fk.002", (0.0, -0.05, 1.0)), ("spine_fk.003", (0.0, -0.08, 1.0))):
    r.aim(name, d)
r.aim("neck", (0.0, -0.02, 1.0))
r.aim("head", (0.04, -0.08, 1.0))
r.aim("thigh_fk.R", (-0.10, -0.03, -1.0))
r.aim("shin_fk.R", (-0.03, 0.04, -1.0))
r.aim("foot_fk.R", (-0.2, -1.0, -0.15))
r.aim("thigh_fk.L", (0.10, 0.02, -1.0))
r.aim("shin_fk.L", (0.04, 0.05, -1.0))
r.aim("foot_fk.L", (0.25, -1.0, -0.15))

# hands crossed in front at waist height (model units: ~12 tall)
right_hand = V((-0.30, -2.35, 7.55))
left_hand = V((0.35, -2.15, 7.15))
r.ik("upper_arm_fk.R", "forearm_fk.R", "hand_fk.R", right_hand, pole=(-0.9, 0.4, -0.4))
r.ik("upper_arm_fk.L", "forearm_fk.L", "hand_fk.L", left_hand, pole=(0.9, 0.4, -0.4))
r.aim("hand_fk.R", (0.25, -0.75, 0.6))
r.aim("hand_fk.L", (-0.25, -0.75, 0.6))
# fists (Rigify finger controls bend about local X)
for s in "LR":
    for f in ("f_index", "f_middle", "f_ring", "f_pinky"):
        for i, a in enumerate((70, 85, 60), start=1):
            pb = rig.pose.bones.get(f"{f}.0{i}.{s}")
            if pb:
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = (math.radians(a * CURL), 0, 0)
    for i, a in enumerate((20, 30, 25), start=1):
        pb = rig.pose.bones.get(f"thumb.0{i}.{s}")
        if pb:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (math.radians(a * CURL), 0, 0)
r.upd()

# --- re-seat both sabers: hilt in the fist, blades crossing in an X in front of her
HILT_MAT, BLADE_MAT = "Ahsoka_Tano_rig_v1_1:MI_LightSabers", "Ahsoka_Tano_rig_v1_1:MI_LightSaberBarShort"
SABERS = (("Ahsoka_Tano_rig_v1_1:saberShort", "ORG-hand.R"), ("Ahsoka_Tano_rig_v1_1:saberShort.001", "ORG-hand.L"))


def centres(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    hs, bs = [], []
    for p in me.polygons:
        name = o.material_slots[p.material_index].material.name
        pts = [o.matrix_world @ me.vertices[i].co for i in p.vertices]
        (bs if name == BLADE_MAT else hs).extend(pts)
    ev.to_mesh_clear()
    return sum(hs, V()) / len(hs), sum(bs, V()) / len(bs), hs


def seat(dir_r, dir_l):
    for (obj_name, bone), d in zip(SABERS, (dir_r, dir_l)):
        o = bpy.data.objects[obj_name]
        hc, bc, hs = centres(o)
        axis = (bc - hc).normalized()
        # grip = the hilt point a quarter of the hilt length from its blade end, so the emitter clears the fist
        proj = [(p - hc).dot(axis) for p in hs]
        grip_pt = hc + axis * (min(proj) + (max(proj) - min(proj)) * 0.45)
        pb = rig.pose.bones[bone]
        fist = rig.matrix_world @ pb.head.lerp(pb.tail, 0.5)
        q = axis.rotation_difference(V(d).normalized())
        o.matrix_world = Matrix.Translation(fist) @ q.to_matrix().to_4x4() @ Matrix.Translation(-grip_pt) @ o.matrix_world
    r.upd()


def arms(rh, lh, pole_r, pole_l, saber_r, saber_l):
    """Hands to world targets, wrists turned between the forearm line and the blade, sabers re-seated."""
    r.ik("upper_arm_fk.R", "forearm_fk.R", "hand_fk.R", V(rh), pole=pole_r)
    r.ik("upper_arm_fk.L", "forearm_fk.L", "hand_fk.L", V(lh), pole=pole_l)
    for s, d in (("R", saber_r), ("L", saber_l)):
        fore = (r.joint(f"hand_fk.{s}") - r.joint(f"forearm_fk.{s}")).normalized()
        r.aim(f"hand_fk.{s}", fore + V(d).normalized())
    seat(saber_r, saber_l)


seat((0.80, -0.34, 0.50), (-0.80, -0.34, 0.50))


# --- action poses (stored as morph targets). Ahsoka fights Jar'Kai (two blades): a low, wide stance with an
# upright back and fast, spinning horizontal sweeps. The game plays base -> windup -> swing -> strike (and spins
# her body through the swing). Blade turns between consecutive poses stay under ~90 degrees so the linear morph
# blend doesn't visibly shrink the blades.
def windup(r):
    """Coiled to her right, back straight, both blades drawn back along her right side, tips up."""
    r.rotate_about("chest", (0, 0, 1), -30)
    r.rotate_about("head", (0, 0, 1), 24)
    arms((-1.6, -0.4, 7.9), (-0.9, -1.4, 8.1), (-0.8, 0.4, -0.4), (0.3, -0.6, -0.7),
         (0.20, -0.50, 0.85), (-0.30, -0.40, 0.87))


def swing(r):
    """Mid-sweep: square to the front, both arms driving forward at chest height, blades level."""
    r.rotate_about("chest", (1, 0, 0), 4)
    arms((-0.2, -3.2, 8.4), (0.6, -2.9, 8.0), (-0.9, 0.1, -0.4), (0.9, 0.1, -0.4),
         (0.50, -0.85, 0.10), (0.30, -0.90, 0.20))


def strike(r):
    """Follow-through: unwound to her left, arms carried across, blades trailing low."""
    r.rotate_about("chest", (0, 0, 1), 32)
    r.rotate_about("head", (0, 0, 1), -22)
    arms((1.9, -2.4, 8.0), (2.6, -1.0, 7.7), (-0.3, -0.2, -0.9), (0.6, 0.6, -0.5),
         (0.85, 0.20, -0.40), (0.90, -0.10, -0.40))


KEEP = [o.name for o in bpy.data.objects if o.type == "MESH" and len(o.data.polygons) > 0
        and not o.name.startswith("WGT") and not o.hide_render and o.name.startswith("Ahsoka_Tano_rig_v1_1:")]
P = "Ahsoka_Tano_rig_v1_1:"
COLOURS = {P + "MI_Body": None, P + "MI_Skin": None, P + "MI_Metal": None, P + "MI_Eyelashes": None,
           P + "MI_EyeBalls": None, P + "MI_HeadTails": None, P + "MI_LightSabers": None,
           P + "MI_Leds": "glow:#5fd0ff", P + "MI_LightSaberBarShort": "glow:#8cf04a"}
r.export(KEEP, COLOURS, OUT, preview=PREVIEW, poses={"windup": windup, "swing": swing, "strike": strike})
