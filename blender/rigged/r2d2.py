"""R2-D2 from the user's R2-D2 pack: relink the shipped base-colour texture and bake a GLB.

  blender -b -Y assets/vendor/r2-src/R2-D2.blend -P blender/rigged/r2d2.py -- assets/vendor/r2d2/r2d2_posed.glb [--preview PREFIX]
"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/r2d2/r2d2_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None
TEX = os.path.abspath("assets/vendor/r2-src/Textures")

r = Rig(None)
ob = bpy.data.objects["R2-D2"]
m = bpy.data.materials.new("R2Body")
m.use_nodes = True
img = bpy.data.images.load(os.path.join(TEX, "R2D2_BaseColor.png"))
if max(img.size) > 2048:
    k = 2048 / max(img.size)
    img.scale(int(img.size[0] * k), int(img.size[1] * k))
t = m.node_tree.nodes.new("ShaderNodeTexImage")
t.image = img
m.node_tree.links.new(t.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
ob.data.materials.clear()
ob.data.materials.append(m)
r.upd()
r.export(["R2-D2"], {"R2Body": None}, OUT, preview=PREVIEW)
