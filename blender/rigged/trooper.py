"""First Order Stormtrooper from the user's SWBF2 pack: textured, posed at low-ready with a procedural
F-11D blaster held in both hands.

  blender -b --factory-startup -P blender/rigged/trooper.py -- assets/vendor/trooper/trooper_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/trooper/trooper_posed.glb --id trooper \
      --name "First Order Stormtrooper" --side dark --piece p
"""
import bpy, bmesh, sys, os, math
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

V = Vector
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/trooper/trooper_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None
SRC = os.path.abspath("assets/vendor/trooper-src/Assets")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "Meshes/d_assault_newera_01_mesh.fbx"))
bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "Meshes/gloves_05_mesh.fbx"))
arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
meshes = {o.name.split(":")[-1].split(".")[0]: o for o in bpy.context.scene.objects if o.type == "MESH"}
body = next(o for n, o in meshes.items() if "Body" in n)
helmet = next(o for n, o in meshes.items() if "Helmet" in n)
gloves = next(o for n, o in meshes.items() if "Gloves" in n)


def tex_material(name, path):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    img = bpy.data.images.load(path)
    img.alpha_mode = "NONE"
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


for ob, mname, path in ((body, "TrooperBody", "Textures/body/T_D_Assault_NewEra_01_Body_CS.png"),
                        (helmet, "TrooperHelmet", "Textures/helmet/T_D_Assault_NewEra_01_Helmet_CS.png"),
                        (gloves, "TrooperGloves", "Textures/gloves/T_Gloves_05_Black_CS.png")):
    ob.data.materials.clear()
    ob.data.materials.append(tex_material(mname, os.path.join(SRC, path)))

rigs = [Rig(a) for a in arms]


def pose(r):
    r.upd()
    for side in ("Left", "Right"):
        r.curl_generic(side, angles=(60, 75, 55) if side == "Right" else (40, 50, 40))
    for side in ("Left", "Right"):
        r.scale(f"{side}Hand", 1.15)
    r.scale("Head", 1.12)
    # relaxed wide stance, slight forward lean
    r.aim_child("LeftUpLeg", "LeftLeg", (0.10, 0.02, -1.0))
    r.aim_child("LeftLeg", "LeftFoot", (0.07, 0.04, -1.0))
    r.aim_child("RightUpLeg", "RightLeg", (-0.11, -0.10, -1.0))
    r.aim_child("RightLeg", "RightFoot", (-0.07, -0.02, -1.0))
    r.aim_child("Spine1", "Spine2", (0.0, -0.10, 1.0))
    r.aim_child("Neck", "Head", (0.03, -0.12, 1.0))


for r in rigs:
    pose(r)

# --- blaster pose: right hand on the grip at the right hip, rifle angled forward/left, left hand on the shroud
R0 = rigs[0]
D = V((0.30, -0.93, -0.12)).normalized()
UP = (V((0, 0, 1)) - D * D.z).normalized()
SIDE = UP.cross(D).normalized()            # rifle's left
grip = V((-0.13, -0.24, 1.00))
support = grip + D * 0.25 - UP * 0.035
for r in rigs:
    r.ik("RightArm", "RightForeArm", "RightHand", grip - D * 0.02 + UP * 0.02, pole=(-0.8, 0.5, -0.3))
    r.ik("LeftArm", "LeftForeArm", "LeftHand", support - SIDE * 0.03 - UP * 0.02, pole=(0.7, 0.1, -0.7))
    r.aim_child("RightHand", "RightHandMiddle1", (D * 0.6 - UP * 0.8).normalized())
    r.aim_child("LeftHand", "LeftHandMiddle1", (SIDE * -0.2 + D * 0.5 - UP * 0.2).normalized())


# --- F-11D blaster rifle (local: +X barrel, +Z up, +Y rifle-left), metres
def part(name, bm, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


def cyl(name, r, x0, x1, mat, y=0.0, z=0.0, seg=20):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=x1 - x0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=((x0 + x1) / 2, y, z))
    return part(name, bm, mat)


def boxp(name, sx, sy, sz, cx, cy, cz, mat, tilt=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(sx, sy, sz) * 0.18, segments=2, affect="EDGES")
    if tilt:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(tilt), 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(cx, cy, cz))
    return part(name, bm, mat)


mb = bpy.data.materials.new("BlasterBody")
mm = bpy.data.materials.new("BlasterMetal")
gun = [
    cyl("gun_receiver", 0.030, -0.14, 0.17, mb, z=0.035),
    cyl("gun_shroud", 0.024, 0.17, 0.33, mm, z=0.035, seg=10),
    cyl("gun_muzzle", 0.013, 0.33, 0.39, mb, z=0.035),
    cyl("gun_scope", 0.011, -0.06, 0.10, mb, z=0.078),
    boxp("gun_scopemount", 0.05, 0.012, 0.03, 0.02, 0, 0.06, mb),
    boxp("gun_mag", 0.025, 0.13, 0.03, 0.06, 0.08, 0.035, mb),
    boxp("gun_grip", 0.032, 0.026, 0.085, -0.02, 0, -0.01, mb, tilt=-15),
    boxp("gun_trigger", 0.03, 0.01, 0.025, 0.02, 0, 0.004, mm),
    cyl("gun_stock1", 0.006, -0.32, -0.14, mm, y=0.018, z=0.06, seg=8),
    cyl("gun_stock2", 0.006, -0.32, -0.14, mm, y=-0.018, z=0.06, seg=8),
    boxp("gun_butt", 0.015, 0.05, 0.05, -0.325, 0, 0.05, mb),
]
for i in range(5):
    gun.append(cyl(f"gun_ring{i}", 0.026, 0.19 + i * 0.03, 0.2 + i * 0.03, mb, z=0.035, seg=10))
M = Matrix((D, SIDE, UP)).transposed().to_4x4()
M.translation = grip
for o in gun:
    o.matrix_world = M @ o.matrix_world
bpy.context.view_layer.update()

KEEP = [body.name, helmet.name, gloves.name] + [o.name for o in gun]
COLOURS = {"TrooperBody": None, "TrooperHelmet": None, "TrooperGloves": None,
           "BlasterBody": "#26272b", "BlasterMetal": "#7d828b"}
R0.export(KEEP, COLOURS, OUT, preview=PREVIEW)
