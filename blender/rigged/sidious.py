"""Darth Sidious from the user's darth_sidious.blend: hooded robe with a sculpted face (unrigged).
The pack's face/robe textures aren't included, so parts are painted; Sith-yellow eyes are fitted into the
eye sockets by ray casting the face.

  blender -b -Y assets/vendor/sidious-src/darth_sidious.blend -P blender/rigged/sidious.py -- assets/vendor/sidious/sidious_posed.glb [--preview PREFIX]
"""
import bpy, bmesh, sys, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

V = Vector
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/sidious/sidious_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

r = Rig(None)
LEVELS = {"head": 2, "hoody": 3, "toga": 2}
for o in bpy.context.scene.objects:
    if o.type == "MESH" and o.name not in LEVELS:
        o.hide_render = True


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


for name, mname in (("head", "SidFace"), ("hoody", "SidHood"), ("toga", "SidRobe")):
    o = bpy.data.objects[name]
    for m in o.modifiers:
        if m.type == "SUBSURF":
            m.levels = m.render_levels = LEVELS[name]
    o.data.materials.clear()
    o.data.materials.append(material(mname))
r.upd()

# eyes: cast rays from in front of the face at eye height; the sockets are the deepest hits
head = bpy.data.objects["head"]
dg = bpy.context.evaluated_depsgraph_get()
bm = bmesh.new()
bm.from_object(head, dg)
bm.transform(head.matrix_world)
bvh = BVHTree.FromBMesh(bm)
zs = [v.co.z for v in bm.verts]
z0, z1 = min(zs), max(zs)
eye_z = z0 + (z1 - z0) * 0.585
eyes = []
for side in (-1, 1):
    hits = []
    for i in range(9):
        x = side * (0.11 + i * 0.018)
        for j in range(7):
            z = eye_z + (j - 3) * 0.02
            hit = bvh.ray_cast(V((x, -5.0, z)), V((0, 1, 0)), 10)
            if hit[0] is not None:
                hits.append(hit[0])
    front = min(h.y for h in hits)
    # deepest point of the socket, ignoring rays that fell through an open eye hole to the back of the head
    socket = [h for h in hits if h.y < front + 0.14]
    eyes.append(max(socket, key=lambda h: h.y) if socket else None)
bm.free()
eye_objs = []
print("[sidious] eyes at", [tuple(round(c, 3) for c in p) if p else None for p in eyes], "eye_z", round(eye_z, 3))
for k, p in enumerate(eyes):
    if p is None:
        continue
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.045, segments=16, ring_count=10, location=p + V((0, -0.012, 0)))
    e = bpy.context.active_object
    e.name = f"sid_eye{k}"
    e.scale = (1.25, 0.5, 0.45)
    e.data.materials.append(material("SidEyes"))
    eye_objs.append(e.name)
r.upd()

KEEP = ["head", "hoody", "toga"] + eye_objs
COLOURS = {"SidFace": "#d9c6ad", "SidHood": "#23242a", "SidRobe": "#2a2b31", "SidEyes": "glow:#ffbf1f"}
r.export(KEEP, COLOURS, OUT, preview=PREVIEW)
