"""Master Yoda from the user's detailed Dagobah sculpt (static, no rig). Turned to face -Y; his gimer stick (which
also pokes through the floor) is set aside and a short hilt placed upright in his clasped hands, as when he drops
the stick to duel in Attack of the Clones. The game ignites a green blade from that hilt ("Hilt" material) and
swings it while he leaps, somersaults and whirls - Ataru, the acrobatic form.

  blender -b --factory-startup -P blender/rigged/yoda.py -- assets/vendor/yoda-glb/yoda_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/yoda-glb/yoda_posed.glb --id yoda ...
"""
import bpy, bmesh, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector as V
from softpose import Figure  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/yoda-glb/yoda_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

# the cornea shells are clear in the source but would bake opaque; the stick goes
f = Figure.load("assets/vendor/yoda-glb/yoda-glb.glb", yaw=180,
                skip=["Staff_Staff_0", "Eye Right_cornea_0", "Eye Left_cornea_0"])
ob, me = f.ob, f.ob.data

# hilt upright between his clasped hands (~69 tall; hands meet at about (0, -3, 35.5))
GRIP, LENGTH, RADIUS = V((0.0, -3.4, 35.6)), 7.5, 0.75   # pokes out above his fists
hilt_mat = bpy.data.materials.new("Hilt")
hilt_mat.use_nodes = True
hilt_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.44, 0.47, 1)
me.materials.append(hilt_mat)
bm = bmesh.new()
bm.from_mesh(me)
ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=RADIUS, radius2=RADIUS * 0.9, depth=LENGTH)
bmesh.ops.translate(bm, verts=ret["verts"], vec=GRIP + V((0, 0, LENGTH * 0.55)))
for fc in {fc for v in ret["verts"] for fc in v.link_faces}:
    fc.material_index = len(me.materials) - 1
bm.to_mesh(me)
bm.free()
# the skeleton's arms for walking: hands clasped on the hilt in front of him
ARMS = {"shoulder.L": (8.5, 0.0, 46.0), "elbow.L": (11.0, -3.0, 39.0), "wrist.L": (3.0, -4.0, 35.6),
        "shoulder.R": (-8.5, 0.0, 46.0), "elbow.R": (-11.0, -3.0, 39.0), "wrist.R": (-3.0, -4.0, 35.6)}
f.export(OUT, preview=PREVIEW, joints=ARMS)
