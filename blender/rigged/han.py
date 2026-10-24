"""Han Solo from the user's Fortnite-style GLB (static A-pose, no rig): arms soft-posed down by his sides, and a
quick draw for battles — a DL-44 (modelled here, collapsed out of sight inside the holster at rest) comes up into
his right hand as he draws, then his arm snaps level and he fires. Han shoots first.

  blender -b --factory-startup -P blender/rigged/han.py -- assets/vendor/han/han_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/han/han_posed.glb --id han ...
"""
import bpy, bmesh, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector as V, Matrix
from softpose import Figure, Arm, bend  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/han/han_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

f = Figure.load("assets/vendor/han/han.glb")
ob, me = f.ob, f.ob.data
# ~1.68 tall, faces -Y, his left is +X; A-pose arms slope ~40 degrees from the shoulders down to the hands.
# inner keeps his shirt's sides (|x| < 0.19) out of the arm blend.
L = Arm(shoulder=(0.17, 0.06, 1.32), elbow=(0.335, 0.04, 1.18), hand=(0.557, -0.068, 0.945), radius=0.105,
        reach=1.35, inner=0.19)
R = Arm(shoulder=(-0.17, 0.06, 1.32), elbow=(-0.335, 0.04, 1.18), hand=(-0.557, -0.068, 0.945), radius=0.105,
        reach=1.35, inner=0.19)
HOLSTER = V((-0.21, -0.02, 0.80))

# --- DL-44, modelled along +X (barrel) with +Z up, origin at the grip where his fist closes
mat = bpy.data.materials.new("Blaster")
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1)
me.materials.append(mat)
mi = len(me.materials) - 1
n0 = len(me.vertices)
bm = bmesh.new()
bm.from_mesh(me)
new = []


def box(size, at):
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=V(size), verts=r["verts"])
    bmesh.ops.translate(bm, vec=V(at), verts=r["verts"])
    new.extend(r["verts"])


def tube(radius, length, at):   # along X
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=radius, radius2=radius, depth=length,
                              matrix=Matrix.Translation(V(at)) @ Matrix.Rotation(1.5708, 4, "Y"))
    new.extend(r["verts"])


box((0.15, 0.035, 0.055), (0.05, 0, 0.045))      # receiver
tube(0.011, 0.13, (0.18, 0, 0.055))               # barrel
tube(0.019, 0.045, (0.25, 0, 0.055))              # flash hider
tube(0.012, 0.085, (0.06, 0, 0.095))              # scope
box((0.035, 0.03, 0.10), (0.0, 0, -0.01))         # grip
for fc in {fc for v in new for fc in v.link_faces}:
    fc.material_index = mi
bm.to_mesh(me)
bm.free()
GUN = list(range(n0, len(me.vertices)))
LOCAL = [me.vertices[i].co.copy() for i in GUN]   # local gun shape


def place_gun(cos, at, forward, scale=1.0):
    fwd = V(forward).normalized()
    side = fwd.cross(V((0, 0, 1))).normalized()
    up = side.cross(fwd).normalized()
    M = Matrix((fwd, -side, up)).transposed()      # local X -> forward, Y -> left of the barrel, Z -> up
    for i, p in zip(GUN, LOCAL):
        cos[i] = V(at) + M @ (p * scale)


def hand_point(arm, upper, fore):
    qs = (arm.E - arm.S).normalized().rotation_difference(V(upper).normalized())
    e1 = arm.S + qs @ (arm.E - arm.S)
    qf = (qs @ (arm.H - arm.E)).normalized().rotation_difference(V(fore).normalized())
    return e1 + qf @ (qs @ (arm.H - arm.E))


def mirror(d):
    return (-d[0], d[1], d[2])


BASE_L = ((0.18, 0.0, -0.98), (0.10, -0.25, -0.96))
BASE = {L: BASE_L, R: (mirror(BASE_L[0]), mirror(BASE_L[1]))}


def pose(arms, gun_dir):
    """arms override the base; the gun sits in the right fist pointing along gun_dir."""
    def solve(rest):
        a = {**BASE, **arms}
        cos = bend(rest, a)
        up, fore = a[R]
        place_gun(cos, hand_point(R, up, fore) + V(gun_dir).normalized() * 0.01, gun_dir)
        return cos
    return solve


def base(rest):
    cos = bend(rest, BASE)
    place_gun(cos, HOLSTER, (0, 0, -1), scale=0.0)   # collapsed inside the holster: invisible at rest
    return cos


POSES = {
    "windup": pose({R: ((-0.12, 0.10, -0.99), (0.00, -0.30, -0.95))}, (0.0, -0.70, -0.70)),      # the draw
    "strike": pose({R: ((-0.05, -0.99, 0.06), (0.02, -0.999, 0.04)),
                    L: ((0.40, -0.25, -0.88), (0.25, -0.55, -0.80))}, (0.0, -1.0, 0.03)),      # levelled, firing
}
f.export(OUT, base=base, poses=POSES, preview=PREVIEW, arms=BASE)
