"""
The figure's own skeleton, carried into the game so it can walk on real bones.

A rigged figure keeps its rig's deform bones, rested as the recipe posed them (so the baked mesh is the bind shape),
each parented to its nearest deform ancestor, and its own skin weights. Parts the recipe carries on a bone (a hilt,
a blade) or leaves loose weigh fully on their bone, or on the deform bone nearest them.

    from skeleton import Skeleton
    sk = Skeleton.from_rig(rig)              # after posing
    groups = sk.weights(ob, evaluated_mesh)  # per vertex [(bone, weight), ...]
    sk.bind(figure_ob, all_groups)
"""
import bpy, re
from mathutils import Vector, Matrix

CLOTH = re.compile(r"dress|cape|robe|skirt|cloak|coat|tunic|tabard", re.I)


def side_of(name):
    """'L' / 'R' for a bone named for one side ("thigh.l", "Bip001 L Thigh", "LeftUpLeg"), else None."""
    n = re.sub(r"([a-z])([A-Z])", r"\1 \2", re.sub(r"_\d+$", "", name))
    t = [x for x in re.split(r"[^A-Za-z0-9]+", n.lower()) if x]
    return "L" if ("l" in t or "left" in t) else "R" if ("r" in t or "right" in t) else None

# Auto-Rig Pro's deform bones have no parents of their own (its controls drive them): the chain they stand for
ARP_PARENT = {"thigh_stretch": "root.x", "thigh_twist": "thigh_stretch", "leg_stretch": "thigh_stretch",
              "leg_twist": "leg_stretch", "foot": "leg_stretch", "toes_01": "foot", "shoulder": "SPINE",
              "arm_stretch": "shoulder", "arm_twist": "arm_stretch", "c_arm_twist_offset": "arm_stretch",
              "forearm_stretch": "arm_stretch", "forearm_twist": "forearm_stretch", "hand": "forearm_stretch",
              "spine_01.x": "root.x", "spine_02.x": "spine_01.x", "spine_03.x": "spine_02.x", "neck.x": "SPINE",
              "head.x": "neck.x"}


def logical_parent(name, names, heads, tails):
    """A parent for a deform bone the rig left without one: Auto-Rig Pro's chain by name, else the bone whose tail
    meets this one's head."""
    m = re.match(r"(.+)\.([lr])$", name)
    base, side = (m.group(1), "." + m.group(2)) if m else (name, "")
    want = ARP_PARENT.get(base) or ARP_PARENT.get(name)
    if want:
        if want == "SPINE":
            spines = sorted(n for n in names if re.match(r"spine_\d+\.x$", n))
            return spines[-1] if spines else None
        for cand in (want + side, want):
            if cand in names and cand != name:
                return cand
    near = [n for n in names if n != name and (tails[n] - heads[name]).length < 0.02 * max(1e-6, (heads[name] - tails[name]).length * 10)]
    return min(near, key=lambda n: (tails[n] - heads[name]).length) if near else None


class Skeleton:
    def __init__(self, arm):
        self.arm = arm
        self.names = [b.name for b in arm.data.bones]
        self.heads = {b.name: arm.matrix_world @ b.head_local for b in arm.data.bones}
        self.tails = {b.name: arm.matrix_world @ b.tail_local for b in arm.data.bones}

    @classmethod
    def from_rig(cls, rig, name="skeleton"):
        """A new armature whose rest pose is `rig`'s current deform pose (world space)."""
        bpy.context.view_layer.update()
        deform = [b for b in rig.data.bones if b.use_deform]
        keep = {b.name for b in deform}

        def ancestor(b):
            p = b.parent
            while p and p.name not in keep:
                p = p.parent
            return p
        data = bpy.data.armatures.new(name)
        arm = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(arm)
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        bpy.context.view_layer.objects.active = arm
        arm.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        for b in deform:
            loc, rot, sca = (rig.matrix_world @ rig.pose.bones[b.name].matrix).decompose()
            e = data.edit_bones.new(b.name)
            e.head = (0, 0, 0)
            e.tail = (0, max(b.length * sca.y, 1e-4), 0)
            e.matrix = Matrix.LocRotScale(loc, rot, None)
        names = [b.name for b in deform]
        heads = {n: data.edit_bones[n].head.copy() for n in names}
        tails = {n: data.edit_bones[n].tail.copy() for n in names}
        eb = data.edit_bones
        for b in deform:
            p = ancestor(b)
            pn = p.name if p else logical_parent(b.name, names, heads, tails)
            if pn and eb[b.name] not in eb[pn].parent_recursive:
                eb[b.name].parent = eb[pn]
        # one tree: the other roots (a rig whose controls drive its deform bones loose) join the spine's tree (else
        # the biggest), nearest first, each at the bone that passes nearest its head
        def gap(n, p):
            h, d = heads[n], tails[n] - heads[n]
            t = max(0.0, min(1.0, (p - h).dot(d) / max(d.length_squared, 1e-12)))
            return (h + d * t - p).length
        par = {e.name: (e.parent.name if e.parent else None) for e in eb}

        def root(n):
            while par[n]:
                n = par[n]
            return n
        members = {}
        for n in par:
            members.setdefault(root(n), []).append(n)
        if len(members) > 1:
            spineish = lambda n: bool({"spine", "hips", "pelvis", "root", "body", "torso"} & set(re.split(r"[^a-z]+", n.lower())))
            main = next((r for r, ms in members.items() if any(spineish(m) for m in ms)), None)
            main = main or max(members, key=lambda r: len(members[r]))
            tree = list(members.pop(main))
            near = {r: min(((gap(t, heads[r]), t) for t in tree), key=lambda x: x[0]) for r in members}
            while members:
                r = min(near, key=lambda k: near[k][0])
                eb[r].parent = eb[near.pop(r)[1]]
                added = members.pop(r)
                tree += added
                for k in near:   # only the bones just added can be nearer
                    near[k] = min([near[k]] + [(gap(t, heads[k]), t) for t in added], key=lambda x: x[0])
        bpy.ops.object.mode_set(mode="OBJECT")
        return cls(arm)

    def nearest(self, point):
        point = Vector(point)
        return min(self.names, key=lambda n: (self.heads[n] - point).length)

    def gap(self, n, p):
        """How far bone `n` passes from point p."""
        h, d = self.heads[n], self.tails[n] - self.heads[n]
        t = max(0.0, min(1.0, (p - h).dot(d) / max(d.length_squared, 1e-12)))
        return (h + d * t - p).length

    def passing(self, point):
        """The bone whose length passes nearest `point` (the hand through a fist, say)."""
        p = Vector(point)
        return min(self.names, key=lambda n: self.gap(n, p))

    def weights(self, o, me):
        """Per-vertex skin weights for evaluated mesh `me` of object `o`, restricted to the skeleton's bones."""
        have = set(self.names)
        # a rig that skins some vertices to its IK / FK duplicates ("foot.ik.L") moves them with the plain bone
        def plain(n):
            m = re.match(r"^(.*)\.(?:ik|fk)\.([LR])(?:\.\d+)?$", n)
            return f"{m.group(1)}.{m.group(2)}" if m and f"{m.group(1)}.{m.group(2)}" in have else n
        names = [plain(g.name) for g in o.vertex_groups]
        rigid = None
        if o.parent_type == "BONE" and o.parent_bone:
            rigid = o.parent_bone if o.parent_bone in have else None
            if not rigid:
                pb = o.parent.pose.bones.get(o.parent_bone)
                rigid = self.nearest(o.parent.matrix_world @ pb.head) if pb else None
        if not rigid and "held_at" in o:   # a prop seated in a fist (Rig.hold): every piece goes with that hand
            rigid = self.passing(o["held_at"])
        out = []
        loose = []
        for v in me.vertices:
            acc = {}
            for g in v.groups:
                if g.group < len(names) and g.weight > 1e-3 and names[g.group] in have:
                    acc[names[g.group]] = acc.get(names[g.group], 0.0) + g.weight
            gs = list(acc.items())
            if not gs:
                loose.append(len(out))
            out.append(gs)
        if loose and CLOTH.search(o.name):
            # an unweighted cape, dress or robe: each vertex blends the three bones passing nearest it on its own side
            # (by inverse distance), so the cloth follows the legs instead of riding stiffly on the hips
            mw = o.matrix_world
            for i in loose:
                p = mw @ me.vertices[i].co
                cand = [n for n in self.names if not (side_of(n) == "R" and p.x > 0.01) and not (side_of(n) == "L" and p.x < -0.01)]
                near = sorted((self.gap(n, p), n) for n in cand)[:3]
                ws = [(n, 1.0 / (d + 1e-3) ** 4) for d, n in near]
                tot = sum(w for _, w in ws)
                out[i] = [(n, w / tot) for n, w in ws]
            print(f"[skeleton] {o.name}: {len(loose)} unweighted cloth vertices blended from their nearest bones")
            loose = []
        if loose:
            # unweighted parts move rigidly with their bone, or the deform bone nearest their middle
            mw = o.matrix_world
            if not rigid:
                c = sum((mw @ me.vertices[i].co for i in loose), Vector()) / len(loose)
                rigid = self.nearest(c)
            print(f"[skeleton] {o.name}: {len(loose)} unweighted vertices ride on {rigid}")
            for i in loose:
                out[i] = [(rigid, 1.0)]
        return out

    def bind(self, ob, groups):
        """Give `ob` (vertices in world space, in the same order as `groups`) these weights and an armature."""
        vgs = {}
        for vi, gs in enumerate(groups):
            tot = sum(w for _, w in gs) or 1.0
            for n, w in gs:
                g = vgs.get(n) or vgs.setdefault(n, ob.vertex_groups.new(name=n))
                g.add([vi], w / tot, "REPLACE")
        ob.parent = self.arm
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = self.arm
        return ob


# ---------------------------------------------------------------- figures with no rig of their own
AUTO_BONES = [  # name, head joint, tail joint, parent
    ("hips", "pelvis", "waist", None), ("spine", "waist", "chest", "hips"), ("chest", "chest", "neck", "spine"),
    ("neck", "neck", "skull", "chest"), ("head", "skull", "top", "neck"),
    ("thigh.L", "hip.L", "knee.L", "hips"), ("shin.L", "knee.L", "ankle.L", "thigh.L"), ("foot.L", "ankle.L", "toe.L", "shin.L"),
    ("thigh.R", "hip.R", "knee.R", "hips"), ("shin.R", "knee.R", "ankle.R", "thigh.R"), ("foot.R", "ankle.R", "toe.R", "shin.R"),
    ("upperarm.L", "shoulder.L", "elbow.L", "chest"), ("forearm.L", "elbow.L", "wrist.L", "upperarm.L"),
    ("hand.L", "wrist.L", "fingers.L", "forearm.L"),
    ("upperarm.R", "shoulder.R", "elbow.R", "chest"), ("forearm.R", "elbow.R", "wrist.R", "upperarm.R"),
    ("hand.R", "wrist.R", "fingers.R", "forearm.R"),
]


def measure_joints(ob, hip, ankle, leg_x, arms=None):
    """Joints for a figure standing at z = 0 facing -Y (left = +X), from its own mesh: the legs from the middle of
    each upper thigh and lower shin (hip, ankle: heights, leg_x: the thighs' outer edge, all fractions of its height),
    the spine up to the shoulders; arms: {side: (shoulder, elbow, wrist)} where known."""
    co = [ob.matrix_world @ v.co for v in ob.data.vertices]
    z0 = min(c.z for c in co)
    co = [c - Vector((0, 0, z0)) for c in co]   # measured from its feet
    H = max(c.z for c in co)
    j = {"top": None}
    for s, sg in (("L", 1), ("R", -1)):
        thigh = [c for c in co if (hip - 0.12) * H < c.z < (hip - 0.04) * H and 0.01 * H < c.x * sg < leg_x * H]
        shin = [c for c in co if (ankle + 0.02) * H < c.z < (ankle + 0.07) * H and c.x * sg > 0.01 * H]
        foot = [c for c in co if c.z < ankle * H and c.x * sg > 0.01 * H]
        mid = lambda pts, d: sum((p for p in pts), Vector()) / len(pts) if pts else d
        hj = mid(thigh, Vector((0.08 * H * sg, 0, 0)))
        aj = mid(shin, Vector((hj.x, hj.y, 0)))
        j["hip." + s] = Vector((hj.x, hj.y, hip * H))
        j["ankle." + s] = Vector((aj.x, aj.y, ankle * H))
        knee = (j["hip." + s] + j["ankle." + s]) / 2
        j["knee." + s] = knee + Vector((0, -0.015 * H, 0))   # a touch forward: knees bend that way
        toe = min(foot, key=lambda c: c.y) if foot else aj + Vector((0, -0.1 * H, 0))
        j["toe." + s] = Vector((aj.x, toe.y, 0.02 * H))
        given = (arms or {}).get(s)
        sh, el, wr = ([Vector(p) - Vector((0, 0, z0)) for p in given] if given else
                      (Vector((0.12 * H * sg, 0, 0.8 * H)), Vector((0.2 * H * sg, 0, 0.62 * H)), Vector((0.24 * H * sg, -0.02 * H, 0.46 * H))))
        j["shoulder." + s], j["elbow." + s], j["wrist." + s] = sh, el, wr
        j["fingers." + s] = j["wrist." + s] + (j["wrist." + s] - j["elbow." + s]).normalized() * 0.06 * H
    pel = (j["hip.L"] + j["hip.R"]) / 2 + Vector((0, 0, 0.02 * H))
    sho = (j["shoulder.L"] + j["shoulder.R"]) / 2
    j["pelvis"] = pel
    j["waist"] = pel.lerp(sho, 0.35)
    j["chest"] = pel.lerp(sho, 0.75)
    j["neck"] = sho + Vector((0, 0, 0.02 * H))
    j["skull"] = j["neck"] + Vector((0, 0, 0.06 * H))
    j["top"] = Vector((sho.x, sho.y, H))
    return {k: p + Vector((0, 0, z0)) for k, p in j.items()}


def auto_rig(ob, joints, name="skeleton"):
    """A plain biped skeleton on `joints`, and `ob` skinned to it. Sculpts and scans are rarely watertight, which
    Blender's automatic (heat) weights need, so the weights are worked out on a voxel-remeshed copy and copied onto
    the figure from its nearest surface; any vertex still unweighted takes the nearest bone."""
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(arm)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for n, a, b, p in AUTO_BONES:
        e = data.edit_bones.new(n)
        e.head, e.tail = joints[a], joints[b]
        if (e.tail - e.head).length < 1e-4:
            e.tail = e.head + Vector((0, 0, 0.01))
        if p:
            e.parent = data.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    H = max(joints["top"].z, 1e-3)
    proxy = bpy.data.objects.new("proxy", ob.data.copy())
    proxy.matrix_world = ob.matrix_world
    bpy.context.scene.collection.objects.link(proxy)
    if proxy.data.shape_keys:
        proxy.shape_key_clear()
    rm = proxy.modifiers.new("Remesh", "REMESH")
    rm.mode, rm.voxel_size = "VOXEL", H / 110
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier=rm.name)
    dec = proxy.modifiers.new("Dec", "DECIMATE")
    dec.ratio = min(1.0, 40000 / max(1, len(proxy.data.polygons)))
    bpy.ops.object.modifier_apply(modifier=dec.name)
    proxy.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for g in proxy.vertex_groups:
        if g.name not in ob.vertex_groups:
            ob.vertex_groups.new(name=g.name)
    dt = ob.modifiers.new("Weights", "DATA_TRANSFER")
    dt.object = proxy
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = "ALL", "NAME"
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    keys = None
    if ob.data.shape_keys:   # a modifier can't be applied over shape keys: set them aside
        keys = [(k.name, [c for d in k.data for c in d.co]) for k in ob.data.shape_keys.key_blocks]
        ob.shape_key_clear()
    bpy.ops.object.modifier_apply(modifier=dt.name)
    for kn, kco in keys or []:
        k = ob.shape_key_add(name=kn, from_mix=False)
        k.data.foreach_set("co", kco)
        k.value = 0.0
    bpy.data.objects.remove(proxy, do_unlink=True)
    ob.parent = arm
    ob.modifiers.new("Armature", "ARMATURE").object = arm
    # unweighted leftovers (heat weighting can miss loose parts): the nearest bone
    segs = [(b.name, arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in data.bones]

    def gap(p, h, t):
        d = t - h
        k = max(0.0, min(1.0, (p - h).dot(d) / max(d.length_squared, 1e-12)))
        return (h + d * k - p).length
    # what heat weighting leaves (it gives up on some robes): blended from the three nearest bones on its own side,
    # by inverse distance, so a robe still bends smoothly at hip and knee
    groups = {g.name: g for g in ob.vertex_groups}
    side_band = 0.02 * H
    missed = 0
    for v in ob.data.vertices:
        if any(g.weight > 1e-3 for g in v.groups):
            continue
        p = ob.matrix_world @ v.co
        cand = [s for s in segs if not (s[0].endswith(".R") and p.x > side_band) and not (s[0].endswith(".L") and p.x < -side_band)]
        near = sorted(((gap(p, s[1], s[2]), s[0]) for s in cand))[:3]
        ws = [(n, 1.0 / (d + 0.01 * H) ** 4) for d, n in near]
        tot = sum(w for _, w in ws)
        for n, w in ws:
            g = groups.get(n) or groups.setdefault(n, ob.vertex_groups.new(name=n))
            g.add([v.index], w / tot, "REPLACE")
        missed += 1
    print(f"[skeleton] auto-rigged {ob.name}: {len(data.bones)} bones, {missed} vertices by their nearest bones")
    return Skeleton(arm)
