"""
Helpers for game-ripped figures on a 3ds Max "Bip001" biped skeleton (the Obi-Wan and Kylo Ren GLBs): load the
GLB squared up to face -Y, find bones by name (the exporter appends numeric suffixes), aim arms, and aim a
lightsaber blade by turning the hand that holds it.

    b = Biped.load("model.glb", root_scale=100, yaw=30)
    b.arm("R", upper=(-0.2, -0.4, -0.9), fore=(0.2, -0.9, 0.3))
    b.aim_blade("R", (0.1, -0.45, 0.89))
"""
import bpy, math, os
from mathutils import Vector, Matrix
from arp import Rig

V = Vector


class Biped(Rig):
    @classmethod
    def load(cls, src, root_scale=1.0, yaw=0.0, skip=("Icosphere",), reset=False):
        """reset=False keeps the pack's own default pose (game rigs' rest poses can scatter prop bones)."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
        for o in [o for o in bpy.context.scene.objects if o.name in skip]:
            bpy.data.objects.remove(o, do_unlink=True)
        root = next(o for o in bpy.context.scene.objects if o.parent is None and o.type == "EMPTY")
        root.scale = (root_scale,) * 3
        root.rotation_mode = "XYZ"
        root.rotation_euler.z += math.radians(yaw)
        bpy.context.view_layer.update()
        rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        b = cls(rig)
        if reset:
            b.reset()
        b.blades = {}
        return b

    def rigid_copy(self, ob, bone, name):
        """Bake a skinned prop (e.g. a hilt weighted to a weapon bone) into a plain mesh carried by `bone`."""
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(ev.matrix_world)
        new = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(new)
        self.carry(new, bone)
        return new

    def bone(self, prefix):
        """'R UpperArm' -> 'Bip001 R UpperArm_051' (exact word match before the numeric suffix)."""
        want = prefix if prefix.startswith(("Bip001", "Bone")) else "Bip001 " + prefix
        want = want.replace("_", " ")
        for pb in self.rig.pose.bones:
            base = pb.name.rsplit("_", 1)[0] if pb.name.rsplit("_", 1)[-1].isdigit() else pb.name
            if base.replace("_", " ") == want:   # packs differ: "Bip001 R Hand_53" / "Bip001_R_Hand_017"
                return pb.name
        raise KeyError(prefix)

    def arm(self, side, upper, fore):
        self.aim_child(self.bone(f"{side} UpperArm"), self.bone(f"{side} Forearm"), upper)
        self.aim_child(self.bone(f"{side} Forearm"), self.bone(f"{side} Hand"), fore)

    def turn(self, name, axis, degrees):
        self.rotate_about(self.bone(name), axis, degrees)

    # ---------------------------------------------------------------- blades
    def add_blade(self, side, emitter, direction, length, radius, bone, material, sides=10):
        """Build a blade mesh from `emitter` along `direction`, carried by `bone` (vertex 0 = emitter, 1 = tip)."""
        d = V(direction).normalized()
        e = V(emitter)
        u = d.orthogonal().normalized()
        w = d.cross(u)
        verts = [e, e + d * length]
        for k, (z, r) in enumerate(((0.0, radius), (length - radius * 2.2, radius), (length - radius * 0.6, radius * 0.55))):
            for i in range(sides):
                a = 2 * math.pi * i / sides
                verts.append(e + d * z + (u * math.cos(a) + w * math.sin(a)) * r)
        faces = []
        ring = lambda k, i: 2 + k * sides + (i % sides)  # noqa: E731
        for i in range(sides):
            faces.append((0, ring(0, i + 1), ring(0, i)))
            for k in range(2):
                faces.append((ring(k, i), ring(k, i + 1), ring(k + 1, i + 1), ring(k + 1, i)))
            faces.append((ring(2, i), ring(2, i + 1), 1))
        me = bpy.data.meshes.new(f"blade_{side}")
        me.from_pydata([tuple(v) for v in verts], [], faces)
        me.materials.append(bpy.data.materials.get(material) or bpy.data.materials.new(material))
        ob = bpy.data.objects.new(f"blade_{side}", me)
        bpy.context.scene.collection.objects.link(ob)
        self.carry(ob, bone)
        self.register_blade(side, ob, d)
        return ob

    def register_blade(self, side, ob, world_axis):
        """Remember which way (emitter -> tip) a carried blade object points, in its own local frame."""
        self.blades[side] = (ob, (ob.matrix_world.to_3x3().inverted() @ V(world_axis)).normalized())

    def carry(self, ob, bone):
        """Parent an object to a bone, keeping where it is."""
        W = ob.matrix_world.copy()
        ob.parent = self.rig
        ob.parent_type = "BONE"
        ob.parent_bone = bone if bone in self.rig.pose.bones else self.bone(bone)
        self.upd()
        ob.matrix_world = W
        self.upd()

    def blade_dir(self, side):
        ob, local = self.blades[side]
        return (ob.matrix_world.to_3x3() @ local).normalized()

    def aim_blade(self, side, direction):
        """Turn the hand holding the blade so the blade points along `direction`."""
        q = self.blade_dir(side).rotation_difference(V(direction).normalized())
        axis, angle = q.to_axis_angle()
        if angle > 1e-4:
            self.rotate_about(self.bone(f"{side} Hand"), axis, math.degrees(angle))


def principal_axis(points):
    c = sum(points, V()) / len(points)
    M = Matrix(((0, 0, 0), (0, 0, 0), (0, 0, 0)))
    for p in points:
        d = p - c
        for i in range(3):
            for j in range(3):
                M[i][j] += d[i] * d[j]
    v = V((1, 0.3, 0.2))
    for _ in range(60):
        v = (M @ v).normalized()
    proj = [(p - c).dot(v) for p in points]
    return c, v, min(proj), max(proj)


def world_points(ob, material=None, group=None):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    gi = ob.vertex_groups[group].index if group else None
    pts = []
    for v in me.vertices:
        if gi is not None and not any(g.group == gi and g.weight > 0.5 for g in ob.data.vertices[v.index].groups):
            continue
        pts.append(ev.matrix_world @ v.co)
    ev.to_mesh_clear()
    return pts
