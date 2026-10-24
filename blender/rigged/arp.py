"""
Helpers for posing user-supplied characters rigged with Auto-Rig Pro (the VADER / DARTH MAUL packs)
and baking them into Holochess figures.

Typical recipe (see vader.py / maul.py):
    from arp import Rig
    r = Rig(texture_dir=...)            # opens on the already-loaded .blend
    r.reset()                            # clear the baked action, FK everywhere, freeze cloth sims
    r.scale("c_spine_01.x", 1.12)        # vinyl-figure proportions (bone scale propagates to children)
    r.aim("c_arm_fk.l", (0.4, -0.8, 0.45))   # point a control bone's Y axis along a world direction
    r.curl("l", "index", (30, 50, 40))   # bend finger phalanges
    r.hold(["WEAPON", "BLADE"], "hand.r", direction=(0, -0.7, -0.7), blades=["BLADE"])
    r.export(keep=[...], colours={...}, out=OUT, tex_gain={"texture1.PNG": 1.6}, deform=fn)
Run with:  blender -b -Y SOURCE.blend -P blender/rigged/<char>.py -- OUT.glb [--preview PREFIX]
(-Y keeps the .blend's embedded rig UI script from running.)
"""
import bpy, math, os
from mathutils import Vector, Matrix

V = Vector


def srgb_to_lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def albedo_image(mat):
    """The colour texture of a material: the image feeding Base Color (through mix/gamma nodes),
    else the first image whose name looks like albedo/diffuse/colour."""
    if not mat or not mat.use_nodes:
        return None
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    seen = set()

    def walk(sock):
        for link in sock.links:
            n = link.from_node
            if n in seen:
                continue
            seen.add(n)
            if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 0:
                return n.image
            for inp in n.inputs:
                r = walk(inp)
                if r:
                    return r
        return None
    if bsdf:
        img = walk(bsdf.inputs["Base Color"])
        if img:
            return img
    imgs = [n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 0]
    for key in ("albedo", "diffuse", "basecolor", "base_color", "color", "_c.", "_cs", "_d."):
        for im in imgs:
            if key in (im.name + " " + im.filepath).lower():
                return im
    bad = ("normal", "rough", "metal", "spec", "ao", "height", "disp")
    return next((im for im in imgs if not any(b in (im.name + im.filepath).lower() for b in bad)), imgs[0] if imgs else None)


class Rig:
    def __init__(self, rig_name="rig", texture_dir=None):
        self.scene = bpy.context.scene
        self.rig = (bpy.data.objects[rig_name] if isinstance(rig_name, str) else rig_name) if rig_name else None
        if texture_dir:
            for img in bpy.data.images:
                fn = os.path.basename(img.filepath.replace("\\", "/"))
                p = os.path.join(texture_dir, fn)
                if fn and os.path.exists(p) and not img.packed_file:
                    img.filepath = p
                    img.reload()

    def upd(self):
        bpy.context.view_layer.update()

    # ------------------------------------------------------------ posing
    def reset(self):
        rig = self.rig
        if rig.animation_data:
            rig.animation_data.action = None
            for t in list(rig.animation_data.nla_tracks):
                rig.animation_data.nla_tracks.remove(t)
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
            pb.scale = (1, 1, 1)
        for pb in rig.pose.bones:
            if "ik_fk_switch" in pb.keys():      # Auto-Rig Pro: 1 = FK
                pb["ik_fk_switch"] = 1.0
            if "IK_FK" in pb.keys():             # Rigify: 1 = FK
                pb["IK_FK"] = 1.0
        for o in bpy.data.objects:
            for m in o.modifiers:
                if m.type == "CLOTH":
                    m.show_viewport = m.show_render = False
        self.upd()

    def aim(self, name, d, roll=0.0):
        pb = self.rig.pose.bones[name]
        M = pb.matrix.copy()
        head = M.translation.copy()
        y = (M.to_3x3() @ V((0, 1, 0))).normalized()
        dn = (self.rig.matrix_world.inverted().to_3x3() @ V(d)).normalized()
        q = y.rotation_difference(dn)
        R = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head)
        if roll:
            R = Matrix.Translation(head) @ Matrix.Rotation(math.radians(roll), 4, dn) @ Matrix.Translation(-head) @ R
        pb.matrix = R @ M
        self.upd()

    # -------- generic (non Auto-Rig Pro) skeletons: aim joints at their child joints, 2-bone IK, finger curls
    def joint(self, name):
        return self.rig.matrix_world @ self.rig.pose.bones[name].head

    def aim_child(self, name, child, d):
        """Rotate bone `name` about its head so the joint->child joint direction points along world d."""
        pb = self.rig.pose.bones[name]
        A = self.rig.matrix_world.inverted()
        cur = (self.rig.pose.bones[child].head - pb.head).normalized()
        dn = (A.to_3x3() @ V(d)).normalized()
        q = cur.rotation_difference(dn)
        head = pb.head.copy()
        pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ pb.matrix
        self.upd()

    def ik(self, upper, lower, end, target, pole):
        """Place joint `end` at world `target` by rotating `upper` and `lower` (pole = elbow/knee direction)."""
        a, b, c = self.joint(upper), self.joint(lower), self.joint(end)
        l1, l2 = (b - a).length, (c - b).length
        t = V(target)
        dvec = t - a
        L = min(max(dvec.length, 1e-5), (l1 + l2) * 0.999)
        dn = dvec.normalized()
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
        hgt = math.sqrt(max(0.0, l1 * l1 - x * x))
        pv = V(pole) - dn * V(pole).dot(dn)
        pv = pv.normalized() if pv.length > 1e-6 else V((0, -1, 0))
        elbow = a + dn * x + pv * hgt
        self.aim_child(upper, lower, elbow - a)
        self.aim_child(lower, end, (a + dn * L) - self.joint(lower))

    def rotate_about(self, name, axis_world, degrees):
        pb = self.rig.pose.bones[name]
        A = self.rig.matrix_world.inverted().to_3x3()
        ax = (A @ V(axis_world)).normalized()
        head = pb.head.copy()
        R = Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, ax) @ Matrix.Translation(-head)
        pb.matrix = R @ pb.matrix
        self.upd()

    def curl_generic(self, side, angles=(55, 70, 50), fingers=("Index", "Middle", "Ring", "Pinky"), thumb=(20, 25, 20),
                     fmt="{side}Hand{finger}{i}"):
        """Curl fingers toward the palm on a game-style skeleton (e.g. LeftHandIndex1..3). The bend axis is
        derived from the knuckle line; the palm side from the thumb position."""
        hand = f"{side}Hand"
        k_i = self.joint(fmt.format(side=side, finger="Index", i=1))
        k_p = self.joint(fmt.format(side=side, finger="Pinky", i=1))
        knuckle = (k_i - k_p).normalized()
        mid = self.joint(fmt.format(side=side, finger="Middle", i=1))
        f = (self.joint(fmt.format(side=side, finger="Middle", i=2)) - mid).normalized()
        n = f.cross(knuckle).normalized()
        th = self.joint(fmt.format(side=side, finger="Thumb", i=2)) - self.joint(hand)
        palm = n if th.dot(n) > 0 else -n
        for finger in fingers:
            for i, a in enumerate(angles, start=1):
                nm = fmt.format(side=side, finger=finger, i=i)
                if nm not in self.rig.pose.bones:
                    continue
                cdir = (self.joint(fmt.format(side=side, finger=finger, i=i + 1)) - self.joint(nm)).normalized() if fmt.format(side=side, finger=finger, i=i + 1) in self.rig.pose.bones else f
                axis = cdir.cross(palm).normalized()
                self.rotate_about(nm, axis, a)
        for i, a in enumerate(thumb, start=1):
            nm = fmt.format(side=side, finger="Thumb", i=i)
            if nm in self.rig.pose.bones:
                self.rotate_about(nm, knuckle.cross(palm).normalized() * (1 if side == "Left" else -1), a)

    def scale(self, name, s):
        self.rig.pose.bones[name].scale = (s, s, s) if isinstance(s, (int, float)) else s
        self.upd()

    def curl(self, side, finger, angles, spread=0.0, sign=1.0, axis="X", fmt="c_{finger}{i}.{side}"):
        """Bend finger phalanges by `angles` (degrees) about the bone's local `axis`; `spread` (degrees)
        rotates the first phalange about the other perpendicular axis."""
        for i, a in enumerate(angles, start=1):
            pb = self.rig.pose.bones.get(fmt.format(finger=finger, i=i, side=side))
            if not pb:
                continue
            pb.rotation_mode = "XYZ"
            bend = math.radians(a * sign)
            sp = math.radians(spread) if i == 1 else 0.0
            pb.rotation_euler = (bend, 0.0, sp) if axis == "X" else (sp, 0.0, bend)
        self.upd()

    def fist(self, side, amount=1.0, thumb=(-30, -30, -20), thumb_axis="Z"):
        for f in ("index", "middle", "ring", "pinky"):
            self.curl(side, f, (80 * amount, 90 * amount, 70 * amount))
        self.curl(side, "thumb", tuple(t * amount for t in thumb), axis=thumb_axis)

    def fist_centre(self, side, fmt="c_{finger}{i}.{side}"):
        """World-space centre of the space enclosed by a curled fist (between knuckles and middle
        phalanges) — where a held hilt should go."""
        pts1, pts3 = [], []
        for f in ("index", "middle", "ring", "pinky"):
            b1 = self.rig.pose.bones.get(fmt.format(finger=f, i=1, side=side))
            b3 = self.rig.pose.bones.get(fmt.format(finger=f, i=3, side=side))
            if b1 and b3:
                pts1.append(self.rig.matrix_world @ b1.head)
                pts3.append(self.rig.matrix_world @ b3.head)
        if not pts1:
            return None
        k = sum(pts1, V()) / len(pts1)
        t = sum(pts3, V()) / len(pts3)
        return k.lerp(t, 0.5)

    def claw(self, side, amount=1.0, spread=1.0):
        """Open, gently curled hand (Force grip) with the thumb opposed."""
        for f, sp in (("index", -10), ("middle", 0), ("ring", 8), ("pinky", 16)):
            self.curl(side, f, (30 * amount, 40 * amount, 30 * amount), spread=sp * 0.6 * spread)
        self.curl(side, "thumb", (25 * amount, 22 * amount, 18 * amount), axis="Z")

    # ------------------------------------------------------------ props
    def world_verts(self, o):
        dg = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        pts = [o.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        return pts

    def hold(self, names, bone, direction, hilt=None, along=0.55, blades=(), floor_obj=None, floor_margin=0.4,
             offset=(0, 0, 0)):
        """Re-seat a hand-held prop (e.g. lightsaber) in the fist of `bone`, pointing along `direction`.
        hilt: object whose centre is gripped (default: names[0]); axis = hilt centre -> first blade centre.
        Blades that would dip below the floor are shortened about their hilt end."""
        objs = [bpy.data.objects[n] for n in names]
        h = bpy.data.objects[hilt] if hilt else objs[0]
        hp = self.world_verts(h)
        hc = sum(hp, V()) / len(hp)
        bl = [bpy.data.objects[b] for b in blades] or [o for o in objs if o is not h]
        bc = sum((sum(self.world_verts(b), V()) / max(1, len(self.world_verts(b))) for b in bl[:1]), V()) if bl else hc + V((0, 0, 1))
        axis = (bc - hc).normalized()
        if isinstance(bone, str) and bone.startswith("fist:"):
            grip = self.fist_centre(bone.split(":")[1]) + V(offset)
        else:
            pb = self.rig.pose.bones[bone]
            grip = self.rig.matrix_world @ (pb.head.lerp(pb.tail, along)) + V(offset)
        target = V(direction).normalized()
        q = axis.rotation_difference(target)
        T = Matrix.Translation(grip) @ q.to_matrix().to_4x4() @ Matrix.Translation(-hc)
        for o in objs:
            W = T @ o.matrix_world
            o.parent = None
            o.matrix_world = W
            o["held_at"] = tuple(grip)   # so a skeleton binds every piece to the hand holding it (skeleton.py)
        self.upd()
        if floor_obj:
            feet_z = min(p.z for p in self.world_verts(bpy.data.objects[floor_obj]))
            for b in bl:
                pts = self.world_verts(b)
                tip = min(pts, key=lambda p: p.z)
                if tip.z < feet_z + floor_margin:
                    base = min(pts, key=lambda p: (p - grip).length)
                    k = max(0.3, (base.z - (feet_z + floor_margin)) / max(1e-3, base.z - tip.z))
                    d = (tip - base).normalized()
                    S = Matrix.Translation(base) @ Matrix.Scale(k, 4, d) @ Matrix.Translation(-base)
                    b.matrix_world = S @ b.matrix_world
                    self.upd()

    # ------------------------------------------------------------ bake + export
    # ------------------------------------------------------------ pose snapshots (for extra action poses)
    def snapshot(self):
        bones = {pb.name: pb.matrix_basis.copy() for pb in self.rig.pose.bones} if self.rig else {}
        # local transforms (not matrix_world): objects driven by constraints must get their own values back
        objs = {o.name: (o.parent, o.parent_type, o.parent_bone, o.matrix_parent_inverse.copy(), o.matrix_basis.copy())
                for o in bpy.data.objects}
        return bones, objs

    def restore(self, snap):
        bones, objs = snap
        for n, M in bones.items():
            self.rig.pose.bones[n].matrix_basis = M
        self.upd()
        for n, (parent, ptype, pbone, pinv, M) in objs.items():
            o = bpy.data.objects.get(n)
            if not o:
                continue
            if o.parent is not parent:
                o.parent = parent
                o.parent_type = ptype
                o.parent_bone = pbone
            if o.matrix_parent_inverse != pinv:
                o.matrix_parent_inverse = pinv
            if o.matrix_basis != M:
                o.matrix_basis = M
        self.upd()

    def _world_positions(self, keep, deform=None):
        dg = bpy.context.evaluated_depsgraph_get()
        out = []
        for name in keep:
            o = bpy.data.objects.get(name)
            if not o:
                continue
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ev.matrix_world
            wv = [mw @ v.co for v in me.vertices]
            if deform:
                deform(name, wv)
            out.extend(wv)
            ev.to_mesh_clear()
        return out

    def export(self, keep, colours, out, default="#2f3137", tex_gain=None, deform=None, preview=None, poses=None, skeleton=True):
        """Merge `keep` objects (evaluated, posed) into one mesh with game materials and export a GLB.
        skeleton: carry the rig's deform bones along (rested in this pose) with the mesh skinned to them, so the
        game can animate the figure (see skeleton.py).
        colours: {source material name: "#hex" | None (keep its image texture) | "glow:#hex" (emissive)}.
        tex_gain: {image name: multiplier} brightens dark textures before packing.
        deform(name, verts): optional callback to adjust an object's world-space vertices (e.g. cape flare).
        poses: {name: fn(rig)} extra action poses (e.g. windup / strike). Each fn changes the pose from the
        current one; the result is stored as a shape key (glTF morph target) and the pose is then restored."""
        import numpy as np
        tex_gain = tex_gain or {}
        for img in bpy.data.images:
            g = tex_gain.get(img.name)
            if g and img.size[0] > 0:
                px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
                img.pixels.foreach_get(px)
                px = px.reshape(-1, 4)
                px[:, :3] = np.clip(px[:, :3] * g, 0, 1)
                img.pixels.foreach_set(px.ravel())
                img.update()
                img.pack()
        sk = None
        if skeleton and self.rig:
            from skeleton import Skeleton
            sk = Skeleton.from_rig(self.rig)
        dg = bpy.context.evaluated_depsgraph_get()
        mats, mat_list = {}, []
        groups = []

        def spec(src):
            return colours.get(src.name if src else "", default)

        def game_mat(src):
            sp = spec(src)
            if isinstance(sp, str) and sp.startswith("glow"):
                key = "glow"
            elif sp is None:
                key = "tex_" + (src.name if src else "x")
            else:
                key = "skin"
            if key in mats:
                return mats[key]
            m = bpy.data.materials.new("Glow" if key == "glow" else ("Skin" if key == "skin" else key))
            m.use_nodes = True
            nt = m.node_tree
            bsdf = nt.nodes.get("Principled BSDF")
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = "Col"
            img = albedo_image(src) if key.startswith("tex_") else None
            if img:
                if not img.packed_file:
                    img.pack()
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = img
                mixn = nt.nodes.new("ShaderNodeMix")
                mixn.data_type = "RGBA"
                mixn.blend_type = "MULTIPLY"
                mixn.inputs["Factor"].default_value = 1.0
                nt.links.new(tex.outputs["Color"], mixn.inputs["A"])
                nt.links.new(vc.outputs["Color"], mixn.inputs["B"])
                nt.links.new(mixn.outputs["Result"], bsdf.inputs["Base Color"])
            else:
                nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
            mats[key] = m
            return m

        verts, faces, fmat, cols, uvs = [], [], [], [], []
        for name in keep:
            o = bpy.data.objects.get(name)
            if not o:
                print("[arp] missing object", name)
                continue
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ev.matrix_world.copy()
            flip = mw.determinant() < 0
            base = len(verts)
            wv = [mw @ v.co for v in me.vertices]
            if sk:
                groups.extend(sk.weights(o, me))
            if deform:
                deform(name, wv)
            verts.extend(wv)
            uvl = me.uv_layers.active
            for p in me.polygons:
                src = o.material_slots[p.material_index].material if p.material_index < len(o.material_slots) else None
                gm = game_mat(src)
                if gm not in mat_list:
                    mat_list.append(gm)
                sp = spec(src)
                if sp is None:
                    col = [1.0, 1.0, 1.0]
                else:
                    col = srgb_to_lin(sp.split(":")[-1])
                vi = list(p.vertices)
                li = list(p.loop_indices)
                if flip:
                    vi, li = vi[::-1], li[::-1]
                faces.append([base + i for i in vi])
                fmat.append(mat_list.index(gm))
                for l in li:
                    cols.append(col)
                    uvs.append(tuple(uvl.data[l].uv) if uvl else (0.0, 0.0))
            ev.to_mesh_clear()
        pose_verts = {}
        if poses:
            snap = self.snapshot()
            for pname, fn in poses.items():
                fn(self)
                self.upd()
                pv = self._world_positions(keep, deform)
                if len(pv) != len(verts):
                    raise SystemExit(f"[arp] pose {pname}: vertex count changed ({len(pv)} vs {len(verts)})")
                pose_verts[pname] = pv
                self.restore(snap)
        me = bpy.data.meshes.new("figure")
        me.from_pydata([tuple(v) for v in verts], [], faces)
        for m in mat_list:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", fmat)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        ca.data.foreach_set("color", [x for c in cols for x in (c[0], c[1], c[2], 1.0)])
        uvlay = me.uv_layers.new(name="UVMap")
        uvlay.data.foreach_set("uv", [x for u in uvs for x in u])
        me.validate()
        me.shade_smooth()
        me.color_attributes.active_color = me.color_attributes["Col"]
        ob = bpy.data.objects.new("figure", me)
        self.scene.collection.objects.link(ob)
        if sk:
            sk.bind(ob, groups)
        if pose_verts:
            ob.shape_key_add(name="Basis", from_mix=False)
            for pname, pv in pose_verts.items():
                k = ob.shape_key_add(name=pname, from_mix=False)
                k.data.foreach_set("co", [c for v in pv for c in v])
                k.value = 0.0   # rest = the base pose (new keys can come in at full weight)
            me.update()
        for o in list(self.scene.objects):
            if o is not ob and not (sk and o is sk.arm):
                if o.animation_data:
                    o.animation_data.action = None  # e.g. keyed hide_render would un-hide it for the previews
                try:
                    o.hide_set(True)
                except RuntimeError:
                    pass  # not in this view layer
                o.hide_render = True
        os.makedirs(os.path.dirname(out), exist_ok=True)
        for o in self.scene.objects:
            o.select_set(False)
        ob.select_set(True)
        if sk:
            sk.arm.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=not sk,
                                  export_yup=True, export_normals=True, export_texcoords=True, export_materials="EXPORT",
                                  export_vertex_color="ACTIVE", export_animations=False, export_skins=bool(sk),
                                  export_morph=True, export_morph_normal=True,
                                  export_cameras=False, export_lights=False)
        print(f"[arp] exported {out}: {len(faces)} faces, materials {[m.name for m in mat_list]}, poses {list(pose_verts)}"
              + (f", skeleton {len(sk.names)} bones" if sk else ""))
        if preview:
            self._preview(ob, verts, preview)
            for pname in pose_verts:
                kb = me.shape_keys.key_blocks
                for k in kb[1:]:
                    k.value = 1.0 if k.name == pname else 0.0
                self._preview(ob, verts + pose_verts[pname], f"{preview}_{pname}", yaws=(0, 90))
            for k in (me.shape_keys.key_blocks[1:] if me.shape_keys else []):
                k.value = 0.0
        return ob

    def _preview(self, ob, verts, prefix, yaws=(0, -35, 90)):
        sc = self.scene
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "TEXTURE"
        sh.show_cavity = True
        sh.cavity_type = "BOTH"
        sh.background_type = "VIEWPORT"
        sh.background_color = (0.72, 0.74, 0.78)
        zs = [v.z for v in verts]
        xs = [v.x for v in verts]
        ys = [v.y for v in verts]
        ctr = V(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2))
        cam = bpy.data.objects.new("pc", bpy.data.cameras.new("pc"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = max(max(zs) - min(zs), max(xs) - min(xs), max(ys) - min(ys)) * 1.12
        sc.render.resolution_x, sc.render.resolution_y = 640, 800
        sc.render.resolution_percentage = 100
        sc.render.image_settings.media_type = "IMAGE" if hasattr(sc.render.image_settings, "media_type") else None
        sc.render.image_settings.file_format = "PNG"
        far = (max(zs) - min(zs)) * 4
        for i, yaw in enumerate(yaws):
            a = math.radians(yaw)
            cam.location = ctr + V((math.sin(a), -math.cos(a), 0)) * far
            cam.rotation_euler = (math.radians(90), 0, a)
            sc.render.filepath = f"{prefix}_{i}.png"
            bpy.ops.render.render(write_still=True)
