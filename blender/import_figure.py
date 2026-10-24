"""
Import an externally made figure (AI-generated, bought, or sculpted) into Holochess.

  blender -b --factory-startup -P blender/import_figure.py -- SOURCE --id anakin --name "Anakin Skywalker" \
      --side light --piece n [--kind character] [--yaw 0] [--height 1.0] [--scale-bias 1.0] \
      [--budget 40000] [--tex 1024] [--glow auto|none] [--up z|y]

SOURCE may be .glb/.gltf/.fbx/.obj/.stl. The figure is:
  * joined into one mesh, transforms applied;
  * oriented so it faces -Y (glTF/most generators face +Z, which Blender's importer already maps to -Y;
    use --yaw to correct, e.g. --yaw 180 if it imports facing away);
  * centred on its feet and dropped onto z = 0, then scaled so the top is --height (default 1.0);
  * decimated to --budget triangles (UVs kept), textures downscaled to --tex px and embedded;
  * exported to public/models/<id>.glb with <id>.json metadata, plus previews in blender/previews/.
A skinned source (a recipe's figure carrying its own skeleton, see rigged/skeleton.py) keeps its skeleton through all
of that, and gets a walk cycle authored on it from its gait in blender/gaits.json (rigged/walk.py).
--glow auto flags very bright, saturated texels (lightsaber blades, eyes) as emissive in the game shader.
"""
import bpy, sys, os, json, math, argparse
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from holo import core  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("--id", required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--side", default="neutral", choices=["light", "dark", "neutral"])
ap.add_argument("--piece", default=None, choices=["k", "q", "r", "b", "n", "p"])
ap.add_argument("--kind", default="character", choices=["character", "monster", "prop"])
ap.add_argument("--yaw", type=float, default=0.0)
ap.add_argument("--up", default="auto", choices=["auto", "z", "y"])
ap.add_argument("--height", type=float, default=1.0)
ap.add_argument("--scale-bias", type=float, default=1.0)
ap.add_argument("--budget", type=int, default=40000)
ap.add_argument("--tex", type=int, default=1024)
ap.add_argument("--glow", default="auto", choices=["auto", "none"])
ap.add_argument("--face-z", type=float, default=None)
ap.add_argument("--colors", default=None,
                help='paint per source material, e.g. "Default=#8f949c,black=#2b2d31,lights=glow:#ff3020" (untextured models)')
ap.add_argument("--ao", type=float, default=0.0, help="bake ambient occlusion into vertex colours (strength 0..1)")
args = ap.parse_args(argv)

src = os.path.abspath(args.source)
core.reset()
ext = os.path.splitext(src)[1].lower()
if ext in (".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=src)
elif ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=src)
elif ext == ".obj":
    bpy.ops.wm.obj_import(filepath=src)
elif ext == ".stl":
    bpy.ops.wm.stl_import(filepath=src)
else:
    raise SystemExit(f"unsupported format: {ext}")

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("no meshes found in " + src)
# a skeleton the meshes are skinned to rides along (its rest pose is the figure's pose)
skinned = {m.object for o in meshes for m in o.modifiers if m.type == "ARMATURE" and m.object}
arm = next(iter(skinned)) if len(skinned) == 1 else None
# apply transforms (including parent empties / armature rest pose) and join
bpy.context.view_layer.update()
for o in bpy.context.scene.objects:
    o.select_set(False)
for o in meshes:
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mw
    for m in list(o.modifiers):
        if m.type == "ARMATURE":
            o.modifiers.remove(m)
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
if arm:
    for o in bpy.context.scene.objects:
        o.select_set(False)
    arm.parent = None
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.context.view_layer.objects.active = ob
for o in list(bpy.context.scene.objects):
    if o is not ob and o is not arm:
        bpy.data.objects.remove(o, do_unlink=True)
me = ob.data


def transform(M):
    """Move the figure (and its skeleton) by M."""
    me.transform(M, shape_keys=True)
    if arm:
        arm.data.transform(M)

# orientation: OBJ/STL from some tools are Y-up and not converted
if args.up == "y" or (args.up == "auto" and ext in (".obj", ".stl")):
    zs = [v.co.z for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    if (max(ys) - min(ys)) > 1.4 * (max(zs) - min(zs)):
        transform(Matrix.Rotation(math.radians(90), 4, "X"))
if args.yaw:
    transform(Matrix.Rotation(math.radians(args.yaw), 4, "Z"))

# normalise: feet on the floor, centred on the feet, scaled to the target height
co = [v.co.copy() for v in me.vertices]
zmin = min(c.z for c in co)
zmax = max(c.z for c in co)
H = zmax - zmin
feet = [c for c in co if c.z < zmin + H * 0.12] or co
cx = (min(c.x for c in feet) + max(c.x for c in feet)) / 2
cy = (min(c.y for c in feet) + max(c.y for c in feet)) / 2
s = args.height / H
transform(Matrix.Translation(Vector((-cx, -cy, -zmin))))
transform(Matrix.Scale(s, 4))
me.update()

# decimate (keeps UVs). Modifiers can't be applied with shape keys (action poses), so each key's offset
# rides along as a vertex attribute through the collapse and is rebuilt afterwards.
tris = sum(len(p.vertices) - 2 for p in me.polygons)
if tris > args.budget:
    pose_keys = []
    if me.shape_keys:
        kb = me.shape_keys.key_blocks
        base = [c for v in kb[0].data for c in v.co]
        for k in kb[1:]:
            co = [c for v in k.data for c in v.co]
            a = me.attributes.new("_mk_" + k.name, "FLOAT_VECTOR", "POINT")
            a.data.foreach_set("vector", [x - y for x, y in zip(co, base)])
            pose_keys.append(k.name)
        ob.shape_key_clear()
    dm = ob.modifiers.new("Dec", "DECIMATE")
    dm.ratio = args.budget / tris
    dm.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dm.name)
    me = ob.data
    if pose_keys:
        ob.shape_key_add(name="Basis", from_mix=False)
        base = [c for v in me.vertices for c in v.co]
        for name in pose_keys:
            a = me.attributes["_mk_" + name]
            d = [0.0] * len(base)
            a.data.foreach_get("vector", d)
            k = ob.shape_key_add(name=name, from_mix=False)
            k.data.foreach_set("co", [x + y for x, y in zip(base, d)])
            me.attributes.remove(me.attributes["_mk_" + name])
me = ob.data
me.shade_smooth()
for k in (me.shape_keys.key_blocks[1:] if me.shape_keys else []):
    k.value = 0.0   # action poses rest at zero weight (glTF import can bring them in at 1)

# ---- optional: paint untextured models per source material (+ glow slots), bake AO
if args.colors:
    spec = {}
    for item in args.colors.split(","):
        k, v = item.split("=", 1)
        spec[k.strip()] = v.strip()

    def lin(h):
        h = h.lstrip("#")
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    default = spec.get("*", "#8a8f98")
    src_names = [m.name if m else "" for m in me.materials]
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    data = [0.0] * (len(me.loops) * 4)
    glow_faces = []
    for poly in me.polygons:
        nm = src_names[poly.material_index] if poly.material_index < len(src_names) else ""
        base_nm = nm.split(".")[0]
        sp = spec.get(nm, spec.get(base_nm, default))
        is_glow = sp.startswith("glow:")
        c = lin(sp.split(":")[-1])
        glow_faces.append(is_glow)
        for li in poly.loop_indices:
            data[li * 4:li * 4 + 4] = (c[0], c[1], c[2], 1.0)
    col.data.foreach_set("color", data)
    me.color_attributes.active_color = col
    skin = bpy.data.materials.new("Skin")
    glow = bpy.data.materials.new("Glow")
    me.materials.clear()
    me.materials.append(skin)
    me.materials.append(glow)
    me.polygons.foreach_set("material_index", [1 if g else 0 for g in glow_faces])

elif not me.color_attributes:
    # plain (untextured) materials -> bake their base colour into vertex colours; textured ones stay white
    def mat_color(m):
        if not m:
            return (0.8, 0.8, 0.8), False
        has_tex = m.use_nodes and any(n.type == "TEX_IMAGE" and n.image for n in m.node_tree.nodes)
        if has_tex:
            return (1.0, 1.0, 1.0), True
        c = m.diffuse_color[:3]
        if m.use_nodes and "Principled BSDF" in m.node_tree.nodes:
            c = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3]
        return tuple(c), False
    cols = [mat_color(m) for m in me.materials]
    if cols and not all(t for _, t in cols):
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        data = [0.0] * (len(me.loops) * 4)
        for poly in me.polygons:
            c = cols[poly.material_index][0] if poly.material_index < len(cols) else (0.8, 0.8, 0.8)
            for li in poly.loop_indices:
                data[li * 4:li * 4 + 4] = (c[0], c[1], c[2], 1.0)
        col.data.foreach_set("color", data)
        me.color_attributes.active_color = col
        for m in me.materials:
            if m and m.use_nodes:
                bsdf = m.node_tree.nodes.get("Principled BSDF")
                tex = next((n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)
                vc = m.node_tree.nodes.new("ShaderNodeVertexColor")
                vc.layer_name = "Col"
                if bsdf and not tex:
                    m.node_tree.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])

if args.ao > 0 and me.color_attributes.get("Col"):
    import bmesh, random
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    H = max(v.co.z for v in bm.verts)
    dist = 0.08 * H
    rays = []
    g = math.pi * (3 - math.sqrt(5))
    for i in range(12):
        z = 1 - (i + 0.5) / 12
        r = math.sqrt(max(0.0, 1 - z * z))
        rays.append(Vector((math.cos(g * i) * r, math.sin(g * i) * r, z)))
    shade = []
    for v in bm.verts:
        n = v.normal
        if n.length < 1e-6:
            shade.append(1.0)
            continue
        q = n.to_track_quat("Z", "Y")
        o = v.co + n * dist * 0.01
        hit = 0.0
        for d in rays:
            loc, _, _, dd = bvh.ray_cast(o, q @ d, dist)
            if loc is not None:
                hit += 1 - dd / dist
        shade.append(1.0 - args.ao * hit / len(rays))
    bm.free()
    col = me.color_attributes["Col"]
    data = [0.0] * (len(me.loops) * 4)
    col.data.foreach_get("color", data)
    for poly in me.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            k = shade[vi]
            data[li * 4] *= k
            data[li * 4 + 1] *= k
            data[li * 4 + 2] *= k
    col.data.foreach_set("color", data)

# downscale textures, rename the (first) material so the game treats it as the body
for mat in me.materials:
    if not mat:
        continue
    if not mat.name.lower().startswith("glow"):
        mat.name = "Skin_" + mat.name
    if mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and max(n.image.size) > args.tex:
                k = args.tex / max(n.image.size)
                n.image.scale(max(1, int(n.image.size[0] * k)), max(1, int(n.image.size[1] * k)))
                n.image.pack()

# skinned: back onto its skeleton, and a walk cycle authored on it
walk = None
if arm:
    ob.parent = arm
    ob.modifiers.new("Armature", "ARMATURE").object = arm
    sys.path.insert(0, os.path.join(HERE, "rigged"))
    from walk import author_walk  # noqa: E402
    gaits_path = os.path.join(HERE, "gaits.json")
    gait = json.load(open(gaits_path)).get(args.id) if os.path.exists(gaits_path) else None
    if gait:
        names = [g.name for g in ob.vertex_groups]
        weighted = {names[g.group] for v in me.vertices for g in v.groups if g.weight > 0.01}
        walk = author_walk(arm, gait, height=max(v.co.z for v in me.vertices), weighted=weighted)

os.makedirs(core.MODELS_DIR, exist_ok=True)
out = os.path.join(core.MODELS_DIR, args.id + ".glb")
for o in bpy.context.scene.objects:
    o.select_set(False)
ob.select_set(True)
if arm:
    arm.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=not arm,
                          export_yup=True, export_normals=True, export_texcoords=True,
                          export_materials="EXPORT", export_image_format="AUTO",
                          export_vertex_color="ACTIVE", export_morph=True, export_morph_normal=True,
                          export_skins=bool(arm), export_animations=bool(walk), export_animation_mode="ACTIONS",
                          export_force_sampling=True, export_optimize_animation_size=False,
                          export_cameras=False, export_lights=False)
if arm:
    arm.data.pose_position = "REST"   # previews show the figure's own pose
xs = [v.co.x for v in me.vertices]
ys = [v.co.y for v in me.vertices]
zs = [v.co.z for v in me.vertices]
meta = {"id": args.id, "name": args.name, "side": args.side, "kind": args.kind, "piece": args.piece,
        "height": round(max(zs), 4), "scale_bias": args.scale_bias, "source": "imported",
        "auto_glow": args.glow == "auto",
        "bounds": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4), round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
        "triangles": sum(len(p.vertices) - 2 for p in me.polygons)}
if args.face_z is not None:
    meta["face_z"] = args.face_z
if me.shape_keys:
    meta["poses"] = [k.name for k in me.shape_keys.key_blocks[1:]]
if arm:
    meta["skeleton"] = len(arm.data.bones)
if walk:
    meta["walk"] = walk
with open(os.path.join(core.MODELS_DIR, args.id + ".json"), "w") as fh:
    json.dump(meta, fh, indent=2)

# previews (textured workbench)
try:
    core.render_preview(ob, os.path.join(core.PREVIEW_DIR, args.id + ".png"), color_type="TEXTURE")
    core.render_hero(ob, os.path.join(core.PREVIEW_DIR, args.id + "_hero.png"), meta, color_type="TEXTURE")
except Exception as e:  # previews are a convenience
    print("[holo] preview failed:", e)

# refresh the model index
index = []
for f in sorted(os.listdir(core.MODELS_DIR)):
    if f.endswith(".json") and f != "index.json" and not f.startswith("_"):
        try:
            with open(os.path.join(core.MODELS_DIR, f)) as fh:
                m = json.load(fh)
            if os.path.exists(os.path.join(core.MODELS_DIR, m["id"] + ".glb")):
                index.append(m)
        except Exception:
            pass
with open(os.path.join(core.MODELS_DIR, "index.json"), "w") as fh:
    json.dump(index, fh, indent=1)
print(f"[holo] imported {args.id}: {meta['triangles']} tris, height {meta['height']} -> {out}")
