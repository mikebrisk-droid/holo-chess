"""
Turn a downloaded environment (e.g. a Sketchfab "glTF (autoconverted)" zip) into a Holochess background set.

  blender -b --factory-startup -P blender/import_scene.py -- SOURCE --id falcon [--probe]
  blender -b --factory-startup -P blender/import_scene.py -- SOURCE --id falcon --anchor 0,0,0 [--scale 4.2] \
      [--yaw 0] [--clear 1.6] [--drop "regex"] [--budget 150000] [--tex 2048]

SOURCE: a .zip (unpacked into assets/vendor/scenes/<id>/), a folder holding scene.gltf, or a .gltf/.glb file.

The game's board is a hologram table at y = 0 with the room's floor at y = -4.2 (FLOOR in environments.js), so a
room modelled in metres is scaled ~4.2x (a 1 m tall holotable). --anchor is the point in the *source* scene
(Blender Z-up coordinates, after import) on the floor directly under where the board should stand; it ends up at
(0, 0, -4.2). --clear removes geometry within that radius of the anchor (above the floor) so the holotable has room.

--probe prints the scene's size and renders previews (top, front, game-eye) without exporting, for choosing
the anchor. Otherwise the scene is decimated to --budget triangles, textures downscaled to --tex px, and written
to public/environments/<id>.glb plus previews in blender/previews/env_<id>_*.png.
"""
import bpy, bmesh, sys, os, re, math, argparse, zipfile, json
from mathutils import Vector, Matrix

V = Vector
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FLOOR = -4.2

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("--id", required=True)
ap.add_argument("--probe", action="store_true")
ap.add_argument("--anchor", default=None, help="x,y,z in source coordinates: floor point under the board")
ap.add_argument("--scale", type=float, default=4.2)
ap.add_argument("--yaw", type=float, default=0.0, help="turn the room about the anchor (degrees)")
ap.add_argument("--clear", type=float, default=0.0, help="remove geometry within this radius of the anchor (game units)")
ap.add_argument("--clear-height", type=float, default=5.5, help="...up to this height above the floor (game units)")
ap.add_argument("--clear-mat", default=None, help="regex: only clear faces whose material matches (e.g. stray laser bolts)")
ap.add_argument("--cut-above", type=float, default=0.0, help="delete every face higher than this above the floor (game units)")
ap.add_argument("--weld", action="store_true", help="merge duplicate vertices (keeps the original shading normals)")
ap.add_argument("--drop", default=None, help="regex of object/material names to delete")
ap.add_argument("--budget", type=int, default=150000)
ap.add_argument("--tex", type=int, default=2048)
ap.add_argument("--format", default="WEBP", choices=["WEBP", "JPEG", "AUTO"], help="texture encoding in the GLB (WEBP keeps alpha, small)")
ap.add_argument("--look", action="store_true", help="place the board, render the game's views, don't export")
args = ap.parse_args(argv)


# ---------------------------------------------------------------- load
def resolve_source(src):
    src = os.path.abspath(src)
    if src.lower().endswith(".zip"):
        dest = os.path.join(ROOT, "assets", "vendor", "scenes", args.id)
        os.makedirs(dest, exist_ok=True)
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():   # refuse paths that would escape the folder
                if n.startswith("/") or ".." in n.split("/"):
                    raise SystemExit(f"unsafe path in zip: {n}")
            z.extractall(dest)
        src = dest
    if os.path.isdir(src):
        for dirpath, _, files in os.walk(src):
            for f in files:
                if f.lower().endswith((".gltf", ".glb", ".obj")):
                    return os.path.join(dirpath, f)
        raise SystemExit("no .gltf/.glb/.obj found in " + src)
    return src


path = resolve_source(args.source)
bpy.ops.wm.read_factory_settings(use_empty=True)
if path.lower().endswith(".obj"):   # e.g. old 3DS sets converted with assimp (OBJ convention: Y-up)
    bpy.ops.wm.obj_import(filepath=path)
    # 3DS "self-illumination" arrives as a grey Ke: it means "glow in your own colour", not white
    for m in bpy.data.materials:
        b = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
        if not b:
            continue
        for link in list(b.inputs["Normal"].links):   # 3DS bump maps are height maps; as normal maps they shade wrong (NaN on flat UVs)
            m.node_tree.links.remove(link)
        if b.inputs["Emission Color"].is_linked:
            continue
        e, base = b.inputs["Emission Color"], b.inputs["Base Color"]
        glow = max(e.default_value[:3]) * b.inputs["Emission Strength"].default_value
        if glow > 0 and max(e.default_value[:3]) - min(e.default_value[:3]) < 0.01:
            if base.is_linked:
                m.node_tree.links.new(base.links[0].from_socket, e)
            else:
                e.default_value = base.default_value
            b.inputs["Emission Strength"].default_value = glow
else:
    bpy.ops.import_scene.gltf(filepath=path)
sc = bpy.context.scene
bpy.context.view_layer.update()

# bake every mesh's world transform into its own data, drop everything that isn't a mesh
dg = bpy.context.evaluated_depsgraph_get()
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    ev = o.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    me.transform(ev.matrix_world)
    o.modifiers.clear()
    o.data = me
for o in meshes:
    o.parent = None
    o.matrix_world = Matrix.Identity(4)
for o in [o for o in sc.objects if o.type != "MESH"]:
    bpy.data.objects.remove(o, do_unlink=True)
if args.drop:
    rx = re.compile(args.drop, re.I)
    for o in list(sc.objects):
        if rx.search(o.name) or any(s.material and rx.search(s.material.name) for s in o.material_slots):
            bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in sc.objects if o.type == "MESH"]


def all_points(step=1):
    for o in meshes:
        for i, v in enumerate(o.data.vertices):
            if i % step == 0:
                yield v.co


def bbox():
    pts = list(all_points(step=7))
    lo = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def tris():
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)


lo, hi = bbox()
print(f"[scene] {args.id}: {len(meshes)} meshes, {tris()} tris, bbox {tuple(round(x, 2) for x in lo)} .. {tuple(round(x, 2) for x in hi)}")


# ---------------------------------------------------------------- previews
def render_views(prefix, centre, size, eye=None, cut=None):
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "TEXTURE"
    sh.background_type, sh.background_color = "VIEWPORT", (0.12, 0.13, 0.15)
    sc.render.resolution_x, sc.render.resolution_y = 900, 600
    sc.render.image_settings.file_format = "PNG"
    cam = bpy.data.objects.new("probe_cam", bpy.data.cameras.new("probe_cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    shots = [("top", "ORTHO", centre + V((0, 0, size)), (0, 0, 0)),
             ("front", "ORTHO", centre + V((0, -size, 0)), (math.radians(90), 0, 0))]
    if cut is not None:   # floor plan: looking down with everything above `cut` sliced away
        shots.append(("plan", "ORTHO", V((centre.x, centre.y, cut + size)), (0, 0, 0)))
    for name, kind, loc, rot in shots:
        cam.data.type = kind
        cam.data.ortho_scale = size * 1.05
        cam.data.clip_start = size if name == "plan" else 0.1
        cam.data.clip_end = size * 6
        cam.location, cam.rotation_euler = loc, rot
        sc.render.filepath = f"{prefix}_{name}.png"
        bpy.ops.render.render(write_still=True)
    if eye is not None:   # roughly the game's default view: behind the light side, looking down at the board
        cam.data.type = "PERSP"
        cam.data.lens = 24
        cam.data.clip_end = 2000
        cam.location = eye
        d = (V((0, 0, 0)) - eye).normalized()
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"{prefix}_eye.png"
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


prev_dir = os.path.join(ROOT, "blender", "previews")
os.makedirs(prev_dir, exist_ok=True)
if args.probe:
    size = max(hi - lo)
    # a floor guess: the most common low height among upward-facing faces
    hist = {}
    for o in meshes:
        for p in o.data.polygons:
            if p.normal.z > 0.9:
                k = round(p.center.z, 1)
                hist[k] = hist.get(k, 0) + p.area
    floors = sorted(hist.items(), key=lambda kv: -kv[1])[:5]
    print("[scene] largest flat (upward) areas by height:", [(h, round(a, 1)) for h, a in floors])
    floor_z = float(os.environ.get("FLOOR_Z", floors[0][0] if floors else lo.z))
    cut = floor_z + float(os.environ.get("CUT", 0.45)) * (hi.z - floor_z)
    print(f"[scene] plan view sliced at z={cut:.2f} (floor {floor_z})")
    render_views(os.path.join(prev_dir, f"env_{args.id}_probe"), (lo + hi) / 2, size, cut=cut)
    print("[scene] probe previews ->", os.path.join(prev_dir, f"env_{args.id}_probe_*.png"))
    raise SystemExit(0)

if not args.anchor:
    raise SystemExit("--anchor x,y,z is required (run with --probe first)")
anchor = V(tuple(float(x) for x in args.anchor.split(",")))

# ---------------------------------------------------------------- place: anchor -> (0, 0, FLOOR), turn, scale
M = (Matrix.Translation(V((0, 0, FLOOR))) @ Matrix.Scale(args.scale, 4) @ Matrix.Rotation(math.radians(args.yaw), 4, "Z")
     @ Matrix.Translation(-anchor))
for o in meshes:
    o.data.transform(M)
    o.data.update()
    bm = bmesh.new()   # a floor wound face-down is culled from above and the room seems to have none: turn it up
    bm.from_mesh(o.data)
    upside = [f for f in bm.faces if f.normal.z < -0.9 and abs(f.calc_center_median().z - FLOOR) < 0.15]
    if upside:
        bmesh.ops.reverse_faces(bm, faces=upside)
        bm.to_mesh(o.data)
    bm.free()

if args.clear > 0:   # make room for the holotable
    mat_rx = re.compile(args.clear_mat, re.I) if args.clear_mat else None
    for o in meshes:
        allowed = {i for i, sl in enumerate(o.material_slots) if not mat_rx or (sl.material and mat_rx.search(sl.material.name))}
        if not allowed:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        doomed = [f for f in bm.faces
                  if f.material_index in allowed
                  and math.hypot(f.calc_center_median().x, f.calc_center_median().y) < args.clear
                  and FLOOR + 0.05 < f.calc_center_median().z < FLOOR + args.clear_height]
        if doomed:
            bmesh.ops.delete(bm, geom=doomed, context="FACES")
            bm.to_mesh(o.data)
        bm.free()

if args.cut_above:   # lift the lid off: a solid ceiling would hide the board from a high camera
    for o in meshes:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        doomed = [f for f in bm.faces if f.calc_center_median().z > FLOOR + args.cut_above]
        if doomed:
            bmesh.ops.delete(bm, geom=doomed, context="FACES")
            bm.to_mesh(o.data)
        bm.free()


def game_view(prefix, eye, target, fov=35):
    """Render from a game camera position (game coordinates are Y-up; Blender's are Z-up: (x, y, z) -> (x, -z, y))."""
    g2b = lambda p: V((p[0], -p[2], p[1]))   # noqa: E731
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "TEXTURE"
    sh.background_type, sh.background_color = "VIEWPORT", (0.05, 0.06, 0.08)
    sc.render.resolution_x, sc.render.resolution_y = 960, 600
    sc.render.image_settings.file_format = "PNG"
    cam = bpy.data.objects.new("look_cam", bpy.data.cameras.new("look_cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle = math.radians(fov)
    cam.data.clip_end = 3000
    cam.location = g2b(eye)
    cam.rotation_euler = (g2b(target) - g2b(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = prefix + ".png"
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


if args.look:
    # the game's own holotable plus a board-sized plate, so the views match what the player sees
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "public", "models", "holotable.glb"))
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 0, 0.01))
    plate = bpy.data.materials.new("board")
    plate.diffuse_color = (0.15, 0.4, 0.6, 1)
    bpy.context.object.data.materials.append(plate)
    sc.display.shading.show_backface_culling = True
    pre = os.path.join(prev_dir, f"env_{args.id}_look")
    game_view(pre + "_light", (0, 7.4, 9.8), (0, 0, 0.7))
    game_view(pre + "_dark", (0, 7.4, -9.8), (0, 0, -0.7))
    game_view(pre + "_wide", (0, 16, 22), (0, 2, 0), fov=50)
    # map: straight down at game scale, everything above head height sliced off (board = blue plate at centre)
    cam = bpy.data.objects.new("map_cam", bpy.data.cameras.new("map_cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = float(os.environ.get("MAP_SIZE", 80))
    cam.location = (0, 0, 200)
    cam.data.clip_start = 200 - (FLOOR + float(os.environ.get("MAP_CUT", 9)))
    cam.data.clip_end = 400
    sc.render.resolution_x = sc.render.resolution_y = 700
    sc.render.filepath = pre + "_map.png"
    bpy.ops.render.render(write_still=True)
    print("[scene] look previews ->", pre + "_{light,dark,wide,map}.png")
    raise SystemExit(0)

# ---------------------------------------------------------------- slim down: join, decimate, textures
for o in sc.objects:
    o.select_set(o.type == "MESH")
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
if args.weld:   # converted 3DS meshes come with every triangle on its own vertices: share them (smaller file, saner decimation)
    me = ob.data   # keep each corner's shading normal through the merge (custom normals don't survive it on their own)
    facing = [None] * len(me.loops)
    for p in me.polygons:
        for li in p.loop_indices:
            facing[li] = p.normal
    # some 3DS normals point out of the back of their face (lit from behind, they render black): turn those round
    normals = [n.vector if n.vector.dot(f) >= 0 else -n.vector for n, f in zip(me.corner_normals, facing)]
    keep = me.attributes.new("_n", "FLOAT_VECTOR", "CORNER")
    keep.data.foreach_set("vector", [c for n in normals for c in n])
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.to_mesh(me)
    bm.free()
    flat = [0.0] * (len(me.loops) * 3)
    me.attributes["_n"].data.foreach_get("vector", flat)
    me.attributes.remove(me.attributes["_n"])
    me.shade_smooth()
    me.normals_split_custom_set([flat[i:i + 3] for i in range(0, len(flat), 3)])
n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
if n > args.budget:
    dm = ob.modifiers.new("Dec", "DECIMATE")
    dm.ratio = args.budget / n
    dm.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dm.name)
for img in list(bpy.data.images):
    if img.size[0] > 0 and max(img.size) > args.tex:
        k = args.tex / max(img.size)
        img.scale(max(1, int(img.size[0] * k)), max(1, int(img.size[1] * k)))
        img.pack()
    if img.size[0] > 0 and img.depth not in (24, 32) and args.format == "WEBP":
        # greyscale / 16-bit PNGs can't be written as WebP: copy them into a plain 8-bit RGBA image
        rgb = bpy.data.images.new(img.name + "_rgb", img.size[0], img.size[1], alpha=True)
        rgb.colorspace_settings.name = img.colorspace_settings.name
        rgb.pixels.foreach_set(list(img.pixels))
        rgb.pack()
        img.user_remap(rgb)

out_dir = os.path.join(ROOT, "public", "environments")
os.makedirs(out_dir, exist_ok=True)
out = os.path.join(out_dir, args.id + ".glb")
for o in sc.objects:
    o.select_set(o is ob)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                          export_normals=True, export_texcoords=True, export_materials="EXPORT", export_image_format=args.format,
                          export_animations=False, export_cameras=False, export_lights=False)
n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
meshes = [ob]
lo, hi = bbox()
info = {"id": args.id, "triangles": n, "anchor": list(anchor), "scale": args.scale, "yaw": args.yaw, "clear": args.clear,
        "bounds": [round(x, 2) for x in (*lo, *hi)]}
with open(os.path.join(out_dir, args.id + ".json"), "w") as fh:
    json.dump(info, fh, indent=1)
render_views(os.path.join(prev_dir, f"env_{args.id}"), V((0, 0, FLOOR + 3)), max(hi - lo), eye=V((0, -13, 9)))
print(f"[scene] wrote {out}: {n} tris, {os.path.getsize(out) / 1e6:.1f} MB, bounds {info['bounds']}")
