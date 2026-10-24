"""
Pose un-rigged figures (static sculpts / scans such as the C-3PO and Sidious packs) by bending their arms
procedurally, and bake action poses as shape keys for the game.

Each arm is described by three rest-pose points (shoulder, elbow, hand). Every vertex gets a smooth upper-arm
weight and forearm weight from where it projects along that line and how far it sits from it, so sleeves and
joints bend softly instead of tearing. A pose aims the upper arm and the forearm along world directions:

    from softpose import Figure, Arm
    f = Figure.load("model.glb", skip=["Icosphere"])
    right = Arm(shoulder=(-24, 0, 140), elbow=(-44, 0, 112), hand=(-60, 3, 92), radius=9)
    f.export(out, base={right: ((-0.2, -0.3, -0.93), (0.1, -0.8, -0.6))},   # the figure's own pose
             poses={"windup": {right: (...)}})                              # action poses -> shape keys
Every pose bends the original (rest) mesh; arms a pose doesn't mention keep their base-pose aim.

Run with:  blender -b --factory-startup -P blender/rigged/<char>.py -- OUT.glb [--preview PREFIX]
"""
import bpy, math, os
from mathutils import Vector, Quaternion

V = Vector


def smoothstep(a, b, x):
    if a == b:
        return 1.0 if x >= b else 0.0
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Arm:
    def __init__(self, shoulder, elbow, hand, radius, feather=0.08, reach=1.25, inner=None):
        """radius: distance from the arm line that still follows it fully (sleeves); feather: blend length at the
        shoulder and elbow as a fraction of the arm; inner: |x| below which nothing moves (keeps the torso still)."""
        self.S, self.E, self.H = V(shoulder), V(elbow), V(hand)
        self.radius, self.feather, self.reach = radius, feather, reach
        self.side = 1.0 if self.H.x > 0 else -1.0
        self.inner = inner if inner is not None else abs(self.S.x) * 0.55

    def weights(self, co):
        d = self.H - self.S
        L = d.length
        dn = d / L
        t = (co - self.S).dot(dn) / L
        closest = self.S + dn * (min(max(t, 0.0), self.reach) * L)
        wr = 1.0 - smoothstep(self.radius, self.radius * 1.7, (co - closest).length)
        wr *= smoothstep(self.inner, self.inner + abs(self.S.x) * 0.25, co.x * self.side)
        f = self.feather
        te = (self.E - self.S).dot(dn) / L
        return smoothstep(-f, f, t) * wr, smoothstep(te - f, te + f, t) * wr


def _partial(q, w):
    return Quaternion().slerp(q, w)


def bend(co_list, arms):
    """arms: {Arm: (upper_dir, fore_dir[, twist_deg])} world directions. Returns new positions."""
    out = [c.copy() for c in co_list]
    for arm, spec in arms.items():
        up_dir, fore_dir = V(spec[0]).normalized(), V(spec[1]).normalized()
        qs = (arm.E - arm.S).normalized().rotation_difference(up_dir)
        if len(spec) > 2 and spec[2]:
            qs = Quaternion(up_dir, math.radians(spec[2])) @ qs
        E1 = arm.S + qs @ (arm.E - arm.S)
        qf = (qs @ (arm.H - arm.E)).normalized().rotation_difference(fore_dir)
        for i, c in enumerate(co_list):
            wa, wf = arm.weights(c)
            if wa <= 0.0:
                continue
            p = arm.S + _partial(qs, wa) @ (out[i] - arm.S)
            if wf > 0.0:
                p = E1 + _partial(qf, wf) @ (p - E1)
            out[i] = p
    return out


def simplify_materials(ob):
    """Keep only each material's colour texture (the game ignores normal/roughness maps; they'd bloat the GLB)."""
    from arp import albedo_image
    for i, m in enumerate(ob.data.materials):
        img = albedo_image(m)
        nm = bpy.data.materials.new(m.name if m else f"mat{i}")
        nm.use_nodes = True
        nt = nm.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        if img:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        elif m and m.use_nodes and m.node_tree.nodes.get("Principled BSDF"):
            bsdf.inputs["Base Color"].default_value = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
        ob.data.materials[i] = nm


def turn_parts(cos, parts, members, pivot, q):
    """Rigidly rotate the vertices whose part index is in `members` by quaternion q about `pivot`."""
    pivot = V(pivot)
    return [pivot + q @ (c - pivot) if parts[i] in members else c for i, c in enumerate(cos)]


class Figure:
    """The figure's meshes joined into one object (materials and UVs kept), posed in world space."""

    def __init__(self, ob):
        self.ob = ob

    @classmethod
    def load(cls, src, skip=(), yaw=0.0):
        """yaw (degrees) turns the figure about Z, e.g. 180 for packs modelled facing +Y."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
        sc = bpy.context.scene
        bpy.context.view_layer.update()
        meshes = [o for o in sc.objects if o.type == "MESH" and o.name not in skip]
        for o in [o for o in sc.objects if o.type == "MESH" and o.name in skip]:
            bpy.data.objects.remove(o, do_unlink=True)
        dg = bpy.context.evaluated_depsgraph_get()
        parent_names = {o.name: (o.parent.name if o.parent else o.name) for o in meshes}
        # bake skinning / parent transforms into plain world-space meshes
        for o in meshes:
            ev = o.evaluated_get(dg)
            me = bpy.data.meshes.new_from_object(ev)
            me.transform(ev.matrix_world)
            if yaw:
                from mathutils import Matrix
                me.transform(Matrix.Rotation(math.radians(yaw), 4, "Z"))
            o.modifiers.clear()
            o.data = me
            o.parent = None
            o.matrix_world = o.matrix_world.Identity(4)
        for o in list(sc.objects):
            if o not in meshes:
                bpy.data.objects.remove(o, do_unlink=True)
        # tag every vertex with its source part, so rigid assemblies (droid limbs) can be posed by part name
        names = {}
        for i, o in enumerate(meshes):
            names[o.name] = i
            names[parent_names[o.name]] = i
            a = o.data.attributes.new("_part", "INT", "POINT")
            a.data.foreach_set("value", [i] * len(o.data.vertices))
        for o in sc.objects:
            o.select_set(o in meshes)
        bpy.context.view_layer.objects.active = meshes[0]
        if len(meshes) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        simplify_materials(ob)
        f = cls(ob)
        f.part_of = {n: i for n, i in names.items()}
        vals = [0] * len(ob.data.vertices)
        ob.data.attributes["_part"].data.foreach_get("value", vals)
        ob.data.attributes.remove(ob.data.attributes["_part"])
        f.parts = vals   # per-vertex part index (into the original mesh list)
        return f

    def coords(self):
        return [v.co.copy() for v in self.ob.data.vertices]

    def set_coords(self, cos):
        self.ob.data.vertices.foreach_set("co", [x for c in cos for x in c])
        self.ob.data.update()

    def export(self, out, base=None, poses=None, preview=None, skeleton=True, arms=None, joints=None):
        """skeleton: fit a skeleton to the posed figure and skin it (see skeleton.auto_rig), so the game can animate it.
        Its legs are placed by the figure's gait in blender/gaits.json (named by OUT, e.g. han_posed.glb -> han), its
        arms by the base pose's Arm aims (or `arms`, the same {Arm: aims}, when base is a function); joints: any joint
        positions to use as given (see skeleton.measure_joints)."""
        ob, me = self.ob, self.ob.data
        rest = self.coords()
        base = base or {}

        def solve(arms):   # a pose is an {Arm: aims} dict, or a function rest_coords -> coords (rigid parts)
            return arms(rest) if callable(arms) else bend(rest, {**base, **arms})
        self.set_coords(solve(base) if base else rest)
        if skeleton:
            self._auto_rig(out, arms or (base if isinstance(base, dict) else {}), joints or {})
        if poses:
            ob.shape_key_add(name="Basis", from_mix=False)
            for name, arms in poses.items():
                k = ob.shape_key_add(name=name, from_mix=False)
                k.data.foreach_set("co", [x for c in solve(arms) for x in c])
                k.value = 0.0
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        sk = getattr(self, "skeleton", None)
        for o in bpy.context.scene.objects:
            o.select_set(o is ob or (sk is not None and o is sk.arm))
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(out), export_format="GLB", use_selection=True,
                                  export_apply=sk is None, export_yup=True, export_normals=True, export_texcoords=True,
                                  export_materials="EXPORT", export_morph=True, export_morph_normal=True,
                                  export_animations=False, export_skins=sk is not None, export_cameras=False, export_lights=False)
        print(f"[softpose] exported {out}: {len(me.polygons)} faces, poses {list(poses or {})}")
        if preview:
            self._preview(preview, None)
            for name in (poses or {}):
                for k in me.shape_keys.key_blocks[1:]:
                    k.value = 1.0 if k.name == name else 0.0
                self._preview(f"{preview}_{name}", name)
            for k in (me.shape_keys.key_blocks[1:] if me.shape_keys else []):
                k.value = 0.0

    def _auto_rig(self, out, base, given):
        import json
        from skeleton import measure_joints, auto_rig
        gid = os.path.basename(out).split("_posed")[0]
        gp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gaits.json")
        rig = (json.load(open(gp)).get(gid) or {}).get("rig") if os.path.exists(gp) else None
        rig = {"hip": 0.45, "foot": 0.05, "legX": 0.14, **(rig or {})}
        if rig.get("legX", 9) > 1:
            rig["legX"] = 0.14
        arms = {}
        for arm in base:
            spec = base.get(arm)
            S, E, Hd = arm.S, arm.E, arm.H
            if spec:
                up, fore = V(spec[0]).normalized(), V(spec[1]).normalized()
                qs = (E - S).normalized().rotation_difference(up)
                if len(spec) > 2 and spec[2]:
                    qs = Quaternion(up, math.radians(spec[2])) @ qs
                E1 = S + qs @ (E - S)
                qf = (qs @ (Hd - E)).normalized().rotation_difference(fore)
                E, Hd = E1, E1 + qf @ (qs @ (Hd - arm.E))
            arms["L" if arm.side > 0 else "R"] = (S, E, Hd)
        joints = measure_joints(self.ob, rig["hip"], rig["foot"], rig["legX"], arms)
        joints.update({k: V(p) for k, p in given.items()})
        for s in ("L", "R"):   # fingertips past a wrist that was given
            w, e = joints["wrist." + s], joints["elbow." + s]
            joints["fingers." + s] = w + (w - e).normalized() * 0.06 * (joints["top"].z - min(j.z for j in joints.values()))
        self.skeleton = auto_rig(self.ob, joints)

    def _preview(self, prefix, _name):
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light, sh.color_type = "STUDIO", "TEXTURE"
        sh.background_type, sh.background_color = "VIEWPORT", (0.72, 0.74, 0.78)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = self.ob.evaluated_get(dg)
        mesh = ev.to_mesh()
        pts = [v.co.copy() for i, v in enumerate(mesh.vertices) if i % 5 == 0]
        ev.to_mesh_clear()
        lo = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ctr, size = (lo + hi) / 2, max(hi - lo)
        cam = sc.camera
        if not cam:
            cam = bpy.data.objects.new("pc", bpy.data.cameras.new("pc"))
            sc.collection.objects.link(cam)
            sc.camera = cam
        cam.data.type, cam.data.ortho_scale = "ORTHO", size * 1.1
        sc.render.resolution_x, sc.render.resolution_y = 520, 640
        sc.render.image_settings.file_format = "PNG"
        for i, yaw in enumerate((0, 90)):
            a = math.radians(yaw)
            cam.location = ctr + V((math.sin(a), -math.cos(a), 0)) * size * 4
            cam.rotation_euler = (math.radians(90), 0, a)
            sc.render.filepath = f"{prefix}_{i}.png"
            bpy.ops.render.render(write_still=True)
