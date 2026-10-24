"""
Pose the user-supplied rigged Vader (assets/vendor/vader-src/VADER/VADER.blend) into the Disney-Infinity
reference stance, push the proportions toward the vinyl-figure look, bake colours and export an
intermediate GLB for blender/import_figure.py.

  blender -b -Y assets/vendor/vader-src/VADER/VADER.blend -P blender/rigged/vader_pose.py -- OUT.glb [--preview PREFIX]

(-Y keeps the .blend's embedded rig UI script from running; posing uses plain data + simple drivers.)
"""
import bpy, sys, math, os
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/vader/vader_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

KEEP = ["ARM", "ARM.001", "BELT", "CHEST", "DRESS VADER", "GLOW STICK", "HAND", "HAND1", "HELMET", "HIP1",
        "HIZA_L_001_geo", "HIZA_L_001_geo.001", "MUNE3__slerp_MUNE2__i70_002_geo", "VADER BODY", "VADER NECK", "WEAPON"]
# game colours per source material (sRGB hex); None = keep the material's image texture (vertex colour white)
COLOURS = {"metal.003": "#2f3137", "cloth": "#24252a", "CLOTH": "#2a2b30", "GLASS": "#3a2224", "glove": None,
           "utility ": None, "weapon.002": "#b8bcc4", "plastic": "#34353a", "glow": "#ff0a08", "boot": "#2a2b30"}

scene = bpy.context.scene
rig = bpy.data.objects["rig"]
V = Vector


def upd():
    bpy.context.view_layer.update()


def srgb_to_lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


# ---------------------------------------------------------------- reset to a clean, controllable pose
if rig.animation_data:
    rig.animation_data.action = None
    for t in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(t)
for pb in rig.pose.bones:
    pb.location = (0, 0, 0)
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.rotation_euler = (0, 0, 0)
    pb.scale = (1, 1, 1)
for n in ("c_hand_ik.l", "c_hand_ik.r", "c_foot_ik.l", "c_foot_ik.r"):
    rig.pose.bones[n]["ik_fk_switch"] = 1.0  # FK
for o in bpy.data.objects:
    for m in o.modifiers:
        if m.type == "CLOTH":
            m.show_viewport = m.show_render = False
upd()


def aim(name, d, roll=0.0):
    """Rotate a pose bone (about its head) so its Y axis points along world direction d."""
    pb = rig.pose.bones[name]
    M = pb.matrix.copy()
    head = M.translation.copy()
    y = (M.to_3x3() @ V((0, 1, 0))).normalized()
    q = y.rotation_difference(V(d).normalized())
    R = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head)
    if roll:
        R = Matrix.Translation(head) @ Matrix.Rotation(math.radians(roll), 4, V(d).normalized()) @ Matrix.Translation(-head) @ R
    pb.matrix = R @ M
    upd()


def scale(name, s):
    rig.pose.bones[name].scale = (s, s, s) if isinstance(s, (int, float)) else s
    upd()


# figure faces -Y, its LEFT is +X.  Reference: left arm raised reaching forward with a big claw hand,
# right hand low holding the saber pointing down/forward, right foot forward.
# vinyl-figure proportions first (bone scales propagate to children): heavy upper body, big
# helmet and hands, slightly shorter legs
scale("c_spine_01.x", 1.13)
scale("c_head.x", 1.10)
scale("c_thigh_fk.l", (1.06, 0.93, 1.06))
scale("c_thigh_fk.r", (1.06, 0.93, 1.06))
scale("c_leg_fk.l", (1.05, 0.95, 1.05))
scale("c_leg_fk.r", (1.05, 0.95, 1.05))
aim("c_spine_01.x", (0.03, -0.10, 1.0))
aim("c_neck.x", (0.05, -0.14, 1.0))
aim("c_head.x", (0.14, -0.30, 1.0))
# left arm reaches forward/up toward the viewer, wrist cocked back, fingers spread in a claw
aim("c_arm_fk.l", (0.40, -0.80, 0.45))
aim("c_forearm_fk.l", (0.22, -0.88, 0.42))
aim("c_hand_fk.l", (0.10, -0.35, 0.93), roll=-15)
# right arm low, saber hand in front of the right thigh
aim("c_arm_fk.r", (-0.30, -0.12, -0.95))
aim("c_forearm_fk.r", (-0.12, -0.55, -0.83))
aim("c_hand_fk.r", (-0.05, -0.75, -0.66))
# wide stance, right foot forward
aim("c_thigh_fk.r", (-0.22, -0.32, -0.92))
aim("c_leg_fk.r", (-0.10, 0.02, -1.0))
aim("c_foot_fk.r", (-0.18, -1.0, -0.10))
aim("c_thigh_fk.l", (0.27, 0.20, -0.94))
aim("c_leg_fk.l", (0.18, 0.12, -0.98))
aim("c_foot_fk.l", (0.32, -1.0, -0.10))
scale("c_hand_fk.l", 1.6)
scale("c_hand_fk.r", 1.35)


def curl(side, finger, angles, spread=0.0):
    """Bend the three phalanges of a finger (degrees about each bone's local X)."""
    for i, a in enumerate(angles, start=1):
        pb = rig.pose.bones.get(f"c_{finger}{i}.{side}")
        if not pb:
            continue
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (math.radians(a * CURL_SIGN), 0.0, math.radians(spread) if i == 1 else 0.0)
    upd()


CURL_SIGN = float(os.environ.get("CURL_SIGN", "1"))
CLAW = [float(x) for x in os.environ.get("CLAW", "30,40,30").split(",")]
THUMB = [float(x) for x in os.environ.get("THUMB", "25,22,18").split(",")]
THUMB_AXIS = os.environ.get("THUMB_AXIS", "Z")
SPREAD = float(os.environ.get("SPREAD", "0.6"))
for f, sp in (("index", -10), ("middle", 0), ("ring", 8), ("pinky", 16)):
    curl("l", f, CLAW, spread=sp * SPREAD)           # Force grip: open, gently curled like holding a ball
    curl("r", f, (80, 90, 70))                     # fist around the hilt
for i, a in enumerate(THUMB, start=1):
    pb = rig.pose.bones.get(f"c_thumb{i}.l")
    if pb:
        pb.rotation_mode = "XYZ"
        r_ = math.radians(a)
        pb.rotation_euler = (r_, 0, 0) if THUMB_AXIS == "X" else ((0, 0, r_) if THUMB_AXIS == "Z" else (0, r_, 0))
FIST_THUMB = [float(x) for x in os.environ.get("FIST_THUMB", "-30,-30,-20").split(",")]
for i, a in enumerate(FIST_THUMB, start=1):
    pb = rig.pose.bones.get(f"c_thumb{i}.r")
    if pb:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, math.radians(a))
upd()

# ---------------------------------------------------------------- the saber, seated in the right fist
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

R = Rig(rig)
hilt = bpy.data.objects["WEAPON"]
blade = bpy.data.objects["GLOW STICK"]


def world_verts(o):
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def fist_grip(side="r"):
    """Centre of a curled fist: between the knuckles and the fingertip phalanges."""
    k1 = [rig.matrix_world @ rig.pose.bones[f"c_{f}1.{side}"].head for f in ("index", "middle", "ring", "pinky")]
    k3 = [rig.matrix_world @ rig.pose.bones[f"c_{f}3.{side}"].head for f in ("index", "middle", "ring", "pinky")]
    return (sum(k1, V()) / 4).lerp(sum(k3, V()) / 4, 0.5)


def saber_axis():
    hp, bp = world_verts(hilt), world_verts(blade)
    hc = sum(hp, V()) / len(hp)
    return hc, (sum(bp, V()) / len(bp) - hc).normalized(), hp


def seat_saber(direction):
    """Hilt centre into the right fist, blade pointing along `direction`."""
    hc, axis, _ = saber_axis()
    q = axis.rotation_difference(V(direction).normalized())
    T = Matrix.Translation(fist_grip("r")) @ q.to_matrix().to_4x4() @ Matrix.Translation(-hc)
    for o in (hilt, blade):
        W = T @ o.matrix_world
        o.parent = None
        o.matrix_world = W
    upd()


seat_saber((0.04, -0.70, -0.71))
_, AXIS0, HP0 = saber_axis()
HILT_LEN = max((p - sum(HP0, V()) / len(HP0)).dot(AXIS0) for p in HP0) - min((p - sum(HP0, V()) / len(HP0)).dot(AXIS0) for p in HP0)
# keep the blade tip above the soles: shorten the blade if needed
feet_z = min(p.z for p in world_verts(bpy.data.objects["VADER BODY"]))
bp2 = world_verts(blade)
tip = min(bp2, key=lambda p: p.z)
if tip.z < feet_z + 0.4:
    base = max(bp2, key=lambda p: p.z)
    k = max(0.3, (base.z - (feet_z + 0.4)) / max(1e-3, base.z - tip.z))
    S = Matrix.Translation(base) @ Matrix.Scale(k, 4, V((0.04, -0.70, -0.71)).normalized()) @ Matrix.Translation(-base)
    blade.matrix_world = S @ blade.matrix_world
    upd()

if os.environ.get("PROBE"):
    for n in ("c_arm_fk.l", "c_forearm_fk.l", "c_hand_fk.l", "c_arm_fk.r", "c_forearm_fk.r", "c_hand_fk.r", "c_head.x", "c_spine_01.x"):
        print("PROBE", n, tuple(round(x, 2) for x in rig.matrix_world @ rig.pose.bones[n].head))
    print("PROBE grip", tuple(round(x, 2) for x in fist_grip("r")), "hilt", round(HILT_LEN, 2), "feet", round(feet_z, 2))
    raise SystemExit


# ---------------------------------------------------------------- battle poses
def fist_left():
    for f in ("index", "middle", "ring", "pinky"):
        curl("l", f, (80, 90, 70))
    for i, a in enumerate(FIST_THUMB, start=1):
        pb = rig.pose.bones.get(f"c_thumb{i}.l")
        if pb:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0, 0, math.radians(-a))
    upd()


def two_hands(grip, blade_dir, pole_r=(-1, 0.3, 0), pole_l=(1, 0.2, -0.2)):
    """Both fists on the hilt (left below the right, toward the pommel), blade along blade_dir."""
    d = V(blade_dir).normalized()
    R.ik("c_arm_fk.r", "c_forearm_fk.r", "c_hand_fk.r", V(grip), pole=pole_r)
    aim("c_hand_fk.r", d)
    R.ik("c_arm_fk.l", "c_forearm_fk.l", "c_hand_fk.l", V(grip) - d * HILT_LEN * 0.45, pole=pole_l)
    aim("c_hand_fk.l", d)
    fist_left()
    seat_saber(d)


# Djem So: upright, both hands on the hilt, heavy blows that break the guard. Units: ~30 tall, shoulders z 24.4.
def windup(r):
    """Saber hauled up behind his helmet in both hands."""
    aim("c_spine_01.x", (0.03, 0.02, 1.0))
    two_hands((-1.5, 0.5, 31.5), (-0.15, 0.55, 0.82))


def swing(r):
    """Coming over the top: hands forward at helmet height, blade standing up."""
    two_hands((-0.8, -5.5, 27.5), (0.0, -0.55, 0.83))


def strike(r):
    """The chop lands: arms driven forward and down, blade cleaving forward-low."""
    aim("c_spine_01.x", (0.03, -0.20, 1.0))
    two_hands((-0.6, -6.0, 18.5), (0.05, -0.78, -0.62), pole_r=(-1, 0, -0.3), pole_l=(1, 0, -0.3))


def choke(r):
    """Force choke: left arm thrust out and up, claw raised and tightening."""
    aim("c_arm_fk.l", (0.22, -0.82, 0.53))
    aim("c_forearm_fk.l", (0.08, -0.72, 0.69))
    aim("c_hand_fk.l", (0.0, -0.25, 0.97), roll=-15)
    for f, sp in (("index", -10), ("middle", 0), ("ring", 8), ("pinky", 16)):
        curl("l", f, (45, 60, 45), spread=sp * 0.4)


POSES = {"windup": windup, "swing": swing, "strike": strike, "choke": choke}


# ---------------------------------------------------------------- bake to one mesh with game materials
def cape_flare(name, wv):
    """Sweep the cape out behind him (as in the Disney Infinity figure)."""
    if name != "DRESS VADER":
        return
    top, bot = max(p.z for p in wv), min(p.z for p in wv)
    for p in wv:
        d = max(0.0, (top - p.z) / (top - bot))
        back = 1.0 if p.y > 0.4 else 0.35          # the back panel flares most
        side = 1.0 if p.x > -1.0 else 0.45          # sweep toward the figure's left (+X)
        p.x += 6.5 * d ** 1.5 * side * back
        p.y += 3.2 * d ** 1.25 * back
        p.z += 1.4 * d ** 2.0 * back * side


GAME_COLOURS = {k: ("glow:" + v if k == "glow" else v) for k, v in COLOURS.items()}
R.export(KEEP, GAME_COLOURS, OUT, default="#2f3137", deform=cape_flare, preview=PREVIEW, poses=POSES)
