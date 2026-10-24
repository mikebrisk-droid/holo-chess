"""
Holochess Blender toolkit — procedural modeling helpers shared by every model script.

Conventions (every model must follow these):
  * 1 Blender unit == 1 chess square. Model stands on z = 0, centred on the origin,
    FACING -Y (the front of the figure looks toward -Y). Footprint radius <= ~0.42.
  * Natural heights: an adult humanoid is ~1.0 tall (top of head), Yoda ~0.6, Chewbacca ~1.15.
    The game normalises each model to its chess slot using META['height'] * META['scale_bias'].
  * A model is a list of Part objects. Each Part has a colour (RGB tuple or a function
    f(position, normal) -> RGB) and may be flagged glow=True (eyes, lightsaber blades,
    lights) -> exported with the "Glow" material that the game renders as emissive.
  * finalize() merges all parts into one mesh, bakes ambient occlusion + curvature into the
    vertex colours, decimates to a triangle budget, exports public/models/<id>.glb and
    writes public/models/<id>.json (metadata) and blender/previews/<id>.png (4-view render).

All geometry is built with bmesh / data API (no bpy.ops modelling) so it runs headless.
"""
import bpy, bmesh, math, os, json, random
from mathutils import Vector, Matrix, Euler, noise
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELS_DIR = os.path.join(ROOT, "public", "models")
PREVIEW_DIR = os.path.join(ROOT, "blender", "previews")

V = Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for d in (bpy.data.meshes, bpy.data.materials, bpy.data.objects):
        for x in list(d):
            d.remove(x)


# ---------------------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------------------
def hexc(h):
    """'#aabbcc' -> linear RGB tuple (Blender/glTF vertex colours are linear)."""
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def scale_c(c, k):
    return tuple(min(1.0, x * k) for x in c)


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0 + 1e-9)))
    return t * t * (3 - 2 * t)


def mottled(base, amount=0.15, scale=8.0, seed=0, dark=None):
    """Colour function: base colour with organic noise mottling (optionally toward `dark`)."""
    dark = dark or scale_c(base, 0.55)
    off = V((seed * 13.1, seed * 7.7, seed * 3.3))

    def f(p, n):
        t = noise.noise(p * scale + off) * 0.5 + 0.5
        t2 = noise.noise(p * scale * 3.1 + off) * 0.5 + 0.5
        return mix(base, dark, (t * 0.7 + t2 * 0.3) * amount * 2.0)
    return f


def bands(z_stops):
    """Colour by height. z_stops = [(z_top, color), ...] ascending; colour applies below z_top."""
    def f(p, n):
        for z, c in z_stops:
            if p.z <= z:
                return c
        return z_stops[-1][1]
    return f


# ---------------------------------------------------------------------------------------
# Part registry
# ---------------------------------------------------------------------------------------
class Part:
    def __init__(self, obj, color=(0.8, 0.8, 0.8), glow=False, displace=None, ao=True):
        self.obj = obj
        self.color = color          # RGB or f(pos, normal)->RGB, pos/normal in world space
        self.glow = glow
        self.displace = displace    # (amplitude, scale, seed) noise displacement along normals
        self.ao = ao

    # fluent transforms (applied to object transform; baked at finalize)
    def at(self, x=0.0, y=0.0, z=0.0):
        self.obj.location = V((x, y, z)) if not isinstance(x, (tuple, list, Vector)) else V(x)
        return self

    def rot(self, x=0.0, y=0.0, z=0.0):
        """Euler rotation in DEGREES (XYZ)."""
        self.obj.rotation_euler = Euler((math.radians(x), math.radians(y), math.radians(z)), "XYZ")
        return self

    def scl(self, x=1.0, y=None, z=None):
        self.obj.scale = (x, x if y is None else y, x if z is None else z)
        return self

    def paint(self, color):
        self.color = color
        return self

    def mirrored(self, axis="X"):
        """Return a mirrored copy (default mirror across X=0 plane, i.e. left/right)."""
        me = self.obj.data.copy()
        ob = bpy.data.objects.new(self.obj.name + "_m", me)
        bpy.context.scene.collection.objects.link(ob)
        for m in self.obj.modifiers:
            nm = ob.modifiers.new(m.name, m.type)
            for attr in ("levels", "render_levels", "branch_smoothing", "use_smooth_shade",
                         "thickness", "offset", "use_even_offset"):
                if hasattr(m, attr):
                    setattr(nm, attr, getattr(m, attr))
        if me.skin_vertices:
            pass  # skin radii are copied with mesh data
        mirror = Matrix.Scale(-1, 4, V((1, 0, 0) if axis == "X" else (0, 1, 0) if axis == "Y" else (0, 0, 1)))
        ob.matrix_basis = mirror @ self.obj.matrix_basis
        p = Part(ob, self.color, self.glow, self.displace, self.ao)
        p._mirror = True
        return p


def _new_obj(name, me):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def from_bmesh(name, bm, color=(0.8, 0.8, 0.8), glow=False, subsurf=0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = _new_obj(name, me)
    if subsurf:
        m = ob.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = subsurf
    return Part(ob, color, glow)


def from_data(name, verts, faces, color=(0.8, 0.8, 0.8), glow=False, subsurf=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    ob = _new_obj(name, me)
    if subsurf:
        m = ob.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = subsurf
    return Part(ob, color, glow)


# ---------------------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------------------
def sphere(r=0.1, seg=24, rings=16, color=(0.8, 0.8, 0.8), glow=False, sx=1, sy=1, sz=1, name="sphere"):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return from_bmesh(name, bm, color, glow)


def box(sx=0.1, sy=0.1, sz=0.1, color=(0.8, 0.8, 0.8), glow=False, bevel=0.0, name="box", subsurf=0):
    """Box with full dimensions sx, sy, sz centred on origin. bevel>0 rounds the edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=2,
                        affect="EDGES", profile=0.5)
    return from_bmesh(name, bm, color, glow, subsurf)


def cylinder(r=0.05, h=0.2, seg=20, color=(0.8, 0.8, 0.8), glow=False, r2=None, name="cyl", cap=True):
    """Cylinder/cone along +Z from z=0 to z=h. r2 = top radius (cone if different)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    return from_bmesh(name, bm, color, glow)


def torus(R=0.2, r=0.03, seg=32, ring=10, color=(0.8, 0.8, 0.8), glow=False, arc=360.0, name="torus"):
    """Torus in the XY plane around Z. arc<360 makes an open ring segment (centred on -Y)."""
    verts, faces = [], []
    full = arc >= 359.9
    nseg = seg if full else seg + 1
    a0 = -math.pi / 2 - math.radians(arc) / 2
    for i in range(nseg):
        a = a0 + math.radians(arc) * i / (seg if not full else seg)
        c = V((math.cos(a) * R, math.sin(a) * R, 0))
        out = V((math.cos(a), math.sin(a), 0))
        for j in range(ring):
            b = 2 * math.pi * j / ring
            verts.append(c + out * (math.cos(b) * r) + V((0, 0, math.sin(b) * r)))
    for i in range(seg if full else seg):
        i2 = (i + 1) % nseg
        for j in range(ring):
            j2 = (j + 1) % ring
            faces.append((i * ring + j, i2 * ring + j, i2 * ring + j2, i * ring + j2))
    return from_data(name, verts, faces, color, glow)


def lathe(profile, seg=32, color=(0.8, 0.8, 0.8), glow=False, sx=1.0, sy=1.0, name="lathe",
          subsurf=0, cap_bottom=True, cap_top=True, arc=360.0, radial_fn=None):
    """Surface of revolution around Z. profile = [(radius, z), ...] bottom->top.
    radial_fn(angle, z) -> radius multiplier lets you make non-round shapes (e.g. a flared cape)."""
    verts, faces = [], []
    full = arc >= 359.9
    n = len(profile)
    cols = seg if full else seg + 1
    a0 = -math.pi / 2 - math.radians(arc) / 2 if not full else -math.pi / 2
    for i in range(cols):
        a = a0 + math.radians(arc) * i / seg
        for (r, z) in profile:
            k = radial_fn(a, z) if radial_fn else 1.0
            verts.append(V((math.cos(a) * r * sx * k, math.sin(a) * r * sy * k, z)))
    for i in range(seg):
        i2 = (i + 1) % cols
        for j in range(n - 1):
            faces.append((i * n + j, i2 * n + j, i2 * n + j + 1, i * n + j + 1))
    if full:
        if cap_bottom and profile[0][0] > 1e-5:
            verts.append(V((0, 0, profile[0][1])))
            c = len(verts) - 1
            for i in range(seg):
                faces.append((((i + 1) % cols) * n, i * n, c))
        if cap_top and profile[-1][0] > 1e-5:
            verts.append(V((0, 0, profile[-1][1])))
            c = len(verts) - 1
            for i in range(seg):
                faces.append((i * n + n - 1, ((i + 1) % cols) * n + n - 1, c))
    return from_data(name, verts, faces, color, glow, subsurf)


def tube(points, radii, seg=12, color=(0.8, 0.8, 0.8), glow=False, name="tube", cap=True, subsurf=0,
         flat=None):
    """Sweep a circle along a polyline. radii: float or list per point. flat: (sx, sy) ellipse."""
    pts = [V(p) for p in points]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(pts)
    verts, faces = [], []
    up = V((0, 0, 1))
    prev_side = None
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()).normalized()
        if prev_side is None:
            ref = up if abs(t.dot(up)) < 0.95 else V((1, 0, 0))
            side = t.cross(ref).normalized()
        else:  # parallel transport to avoid twisting
            side = (prev_side - t * prev_side.dot(t)).normalized()
        prev_side = side
        other = t.cross(side).normalized()
        fx, fy = flat if flat else (1.0, 1.0)
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(p + side * math.cos(a) * radii[i] * fx + other * math.sin(a) * radii[i] * fy)
    n = len(pts)
    for i in range(n - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            faces.append((i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j))
    if cap:
        verts.append(pts[0]); c0 = len(verts) - 1
        verts.append(pts[-1]); c1 = len(verts) - 1
        for j in range(seg):
            j2 = (j + 1) % seg
            faces.append((j2, j, c0))
            faces.append(((n - 1) * seg + j, (n - 1) * seg + j2, c1))
    return from_data(name, verts, faces, color, glow, subsurf)


def surface(fn, nu=16, nv=16, thickness=0.0, color=(0.8, 0.8, 0.8), glow=False, name="surf",
            subsurf=0, wrap_u=False):
    """Parametric sheet: fn(u, v) -> (x, y, z) for u, v in [0, 1]. thickness>0 adds Solidify."""
    verts, faces = [], []
    cu = nu if wrap_u else nu + 1
    for i in range(cu):
        for j in range(nv + 1):
            verts.append(V(fn(i / nu, j / nv)))
    for i in range(nu):
        i2 = (i + 1) % cu
        for j in range(nv):
            faces.append((i * (nv + 1) + j, i2 * (nv + 1) + j, i2 * (nv + 1) + j + 1, i * (nv + 1) + j + 1))
    p = from_data(name, verts, faces, color, glow, 0)
    if thickness:
        m = p.obj.modifiers.new("Solid", "SOLIDIFY")
        m.thickness = thickness
        m.offset = 0.0
        m.use_even_offset = True
    if subsurf:
        m = p.obj.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = subsurf
    return p


def skin(nodes, edges, radii, color=(0.8, 0.8, 0.8), glow=False, subsurf=2, name="skin",
         branch_smoothing=0.3, root=0):
    """Organic body from a skeleton graph via Skin + Subdivision modifiers.
    nodes: [(x,y,z)], edges: [(i,j)], radii: [r or (rx, ry)] per node (rx across, ry depth-ish).
    Tip: put nodes ~0.03-0.06 apart along limbs to control the silhouette precisely."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(n) for n in nodes], edges, [])
    ob = _new_obj(name, me)
    sk = ob.modifiers.new("Skin", "SKIN")
    sk.branch_smoothing = branch_smoothing
    sk.use_smooth_shade = True
    data = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        data[i].radius = (r, r) if not isinstance(r, (tuple, list)) else tuple(r)
        data[i].use_root = (i == root)
    if subsurf:
        m = ob.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = subsurf
    return Part(ob, color, glow)


def chain(points, radii, **kw):
    """Convenience: a single skin chain through points (list) with radii per point."""
    pts = [tuple(p) for p in points]
    edges = [(i, i + 1) for i in range(len(pts) - 1)]
    if not isinstance(radii, (list, tuple)) or (len(radii) == 2 and len(pts) != 2 and not isinstance(radii[0], (list, tuple))):
        radii = [radii] * len(pts)
    return skin(pts, edges, radii, **kw)


# ---------------------------------------------------------------------------------------
# Sculpt-style cage modelling: lofts of cross-sections + edge creases + subdivision.
# This is the preferred way to get crisp, planar "vinyl figure" forms (jaws, armour,
# cloth hems, boots) instead of inflated blobs.
# ---------------------------------------------------------------------------------------
def superellipse(w, d, n=2.5, seg=16, flat_front=0.0, flat_back=0.0, shift=(0.0, 0.0)):
    """Closed 2D cross-section, list of (x, y). w = full width (x), d = full depth (y).
    n=2 ellipse; n=3..5 boxier with rounded corners; n<2 diamond-ish.
    flat_front/back in [0,1] squash the -y / +y side flatter (front of a figure is -Y)."""
    pts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s_ = math.cos(a), math.sin(a)
        x = (w / 2) * math.copysign(abs(c) ** (2 / n), c)
        y = (d / 2) * math.copysign(abs(s_) ** (2 / n), s_)
        if y < 0:
            y *= 1 - flat_front * 0.5
        else:
            y *= 1 - flat_back * 0.5
        pts.append((x + shift[0], y + shift[1]))
    return pts


def ring(center, section, xaxis=(1, 0, 0), yaxis=(0, 1, 0), scale=1.0):
    """Map a 2D section [(x, y)] into 3D around `center` using the given axes."""
    c, X, Y = V(center), V(xaxis).normalized(), V(yaxis).normalized()
    return [c + X * (p[0] * scale) + Y * (p[1] * scale) for p in section]


def loft(rings, color=(0.8, 0.8, 0.8), glow=False, subsurf=2, cap_start=True, cap_end=True,
         crease_rings=(), crease_seams=(), crease=1.0, closed=True, name="loft"):
    """Skin a list of 3D rings (each the same vertex count) into a quad cage, optionally creased.
    crease_rings: ring indices whose loop edges get `crease` (crisp horizontal edges: hems, cuffs,
    jaw line). crease_seams: section vertex indices whose longitudinal edges get creased (vertical
    ridges: armour plates, helmet facets). Caps are fan-free n-gons (subsurf rounds them).
    Returns a Part with a Subsurf modifier (levels=subsurf)."""
    n = len(rings[0])
    verts, faces = [], []
    for r in rings:
        assert len(r) == n, "all rings need the same vertex count"
        verts.extend(V(p) for p in r)
    m = len(rings)
    span = n if closed else n - 1
    for i in range(m - 1):
        for j in range(span):
            j2 = (j + 1) % n
            faces.append((i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j))
    if closed and cap_start:
        faces.append(tuple(reversed(range(n))))
    if closed and cap_end:
        faces.append(tuple((m - 1) * n + j for j in range(n)))
    part = from_data(name, verts, faces, color, glow, 0)
    me = part.obj.data
    cr = {}
    for ri in crease_rings:
        ri = ri % m
        for j in range(span):
            cr[frozenset((ri * n + j, ri * n + (j + 1) % n))] = crease
    for sj in crease_seams:
        for i in range(m - 1):
            cr[frozenset((i * n + sj, (i + 1) * n + sj))] = crease
    if cr:
        _apply_creases(me, cr)
    if subsurf:
        mod = part.obj.modifiers.new("Sub", "SUBSURF")
        mod.levels = mod.render_levels = subsurf
        mod.use_creases = True
    return part


def _apply_creases(me, edge_map):
    vals = [0.0] * len(me.edges)
    for e in me.edges:
        k = frozenset((e.vertices[0], e.vertices[1]))
        if k in edge_map:
            vals[e.index] = edge_map[k]
    if "crease_edge" not in me.attributes:
        me.attributes.new("crease_edge", "FLOAT", "EDGE")
    me.attributes["crease_edge"].data.foreach_set("value", vals)


def crease(part, fn, value=1.0):
    """Crease edges of a part's base mesh where fn(co_a, co_b) is True (local coordinates).
    Add a Subsurf to the part (or use subsurf= on the primitive) for it to matter."""
    me = part.obj.data
    cur = [0.0] * len(me.edges)
    if "crease_edge" in me.attributes:
        me.attributes["crease_edge"].data.foreach_get("value", cur)
    for e in me.edges:
        a, b = me.vertices[e.vertices[0]].co, me.vertices[e.vertices[1]].co
        if fn(a, b):
            cur[e.index] = value
    if "crease_edge" not in me.attributes:
        me.attributes.new("crease_edge", "FLOAT", "EDGE")
    me.attributes["crease_edge"].data.foreach_set("value", cur)
    for m in part.obj.modifiers:
        if m.type == "SUBSURF":
            m.use_creases = True
    return part


def subsurf(part, levels=2):
    """Add (or update) a Subdivision Surface modifier on a part."""
    for m in part.obj.modifiers:
        if m.type == "SUBSURF":
            m.levels = m.render_levels = levels
            return part
    m = part.obj.modifiers.new("Sub", "SUBSURF")
    m.levels = m.render_levels = levels
    m.use_creases = True
    return part


def solidify(part, thickness=0.02, offset=-1.0, rim_crease=True):
    """Give a sheet (cloth panel, cape, flap) real thickness with a crisp rim. Add it BEFORE
    subsurf in the stack: call on a part created with subsurf=0, then subsurf(part, n)."""
    m = part.obj.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = True
    m.use_rim = True
    if rim_crease:
        m.edge_crease_rim = 1.0
        m.edge_crease_inner = 0.6
        m.edge_crease_outer = 0.6
    return part


def lerp_pts(a, b, n):
    a, b = V(a), V(b)
    return [a.lerp(b, i / (n - 1)) for i in range(n)]


def bezier_pts(pts, n=12):
    """Sample a quadratic/cubic Bezier given 3 or 4 control points."""
    P = [V(p) for p in pts]
    out = []
    for i in range(n):
        t = i / (n - 1)
        if len(P) == 3:
            out.append(P[0] * (1 - t) ** 2 + P[1] * 2 * (1 - t) * t + P[2] * t * t)
        else:
            out.append(P[0] * (1 - t) ** 3 + P[1] * 3 * (1 - t) ** 2 * t + P[2] * 3 * (1 - t) * t * t + P[3] * t ** 3)
    return out


def deform(part, fn):
    """Apply fn(Vector local_co) -> Vector to the part's base mesh vertices (before modifiers)."""
    for v in part.obj.data.vertices:
        v.co = fn(v.co.copy())
    part.obj.data.update()
    return part


# ---------------------------------------------------------------------------------------
# Common accessories
# ---------------------------------------------------------------------------------------
def lightsaber(base, direction, blade_len=0.42, blade_color="#4aa8ff", hilt_len=0.1, r=0.016, double=False):
    """Lightsaber: hilt centred at `base` (the hand), blade pointing along `direction`.
    Returns list of Parts (hilt + glowing blade). double=True gives a saberstaff (Maul)."""
    d = V(direction).normalized()
    b = V(base)
    parts = []
    h0, h1 = b - d * hilt_len * 0.5, b + d * hilt_len * 0.5
    if double:
        h0 = b - d * hilt_len
        h1 = b + d * hilt_len
    parts.append(tube([h0, h0.lerp(h1, 0.15), h0.lerp(h1, 0.85), h1], [r * 1.1, r, r, r * 1.15],
                      seg=10, color=hexc("#9a9ea6"), name="hilt"))
    parts.append(tube([h0.lerp(h1, 0.3), h0.lerp(h1, 0.6)], r * 1.25, seg=10, color=hexc("#2a2a2e"), name="grip"))
    bc = hexc(blade_color)
    core = mix(bc, (1, 1, 1), 0.45)
    ends = [(h1, d)] + ([(h0, -d)] if double else [])
    for (s, dd) in ends:
        pts = [s, s + dd * blade_len * 0.5, s + dd * blade_len * 0.97, s + dd * blade_len]
        parts.append(tube(pts, [r * 0.85, r * 0.85, r * 0.8, r * 0.3], seg=10, color=core, glow=True, name="blade"))
    return parts


def blaster(grip, direction, length=0.16, color="#2b2b2f", style="pistol"):
    """Simple blaster. grip: hand position, direction: barrel direction (pointing forward)."""
    d = V(direction).normalized()
    up = V((0, 0, 1))
    side = d.cross(up)
    if side.length < 1e-3:
        side = V((1, 0, 0))
    side.normalize()
    upv = side.cross(d).normalized()
    g = V(grip)
    c = hexc(color)
    parts = []
    body0 = g + upv * 0.03 - d * 0.03
    body1 = body0 + d * length * 0.6
    parts.append(tube([body0, body1], 0.022, seg=8, color=c, flat=(1.0, 1.25), name="blaster_body"))
    parts.append(tube([body1, body1 + d * length * 0.45], [0.012, 0.010], seg=8, color=scale_c(c, 0.7), name="barrel"))
    parts.append(tube([g - upv * 0.03, g + upv * 0.03], 0.014, seg=8, color=scale_c(c, 0.85), flat=(0.7, 1.0), name="grip"))
    if style in ("pistol", "dl44"):
        parts.append(tube([body0 + upv * 0.025, body0 + upv * 0.025 + d * 0.06], 0.008, seg=6,
                          color=hexc("#444448"), name="scope"))
    if style == "rifle":
        parts.append(tube([body0 - d * 0.1, body0], [0.02, 0.022], seg=8, color=c, name="stock"))
    return parts


# ---------------------------------------------------------------------------------------
# Finalize: merge, colour, AO, decimate, export, preview
# ---------------------------------------------------------------------------------------
def _part_world_mesh(part, dg):
    ob = part.obj
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ob.matrix_world.copy()
    flip = mw.determinant() < 0
    nmat = mw.to_3x3().inverted_safe().transposed()
    verts = [mw @ v.co for v in me.vertices]
    normals = [(nmat @ v.normal).normalized() for v in me.vertices]
    faces = [list(p.vertices)[::-1] if flip else list(p.vertices) for p in me.polygons]
    if flip:
        normals = [n for n in normals]
    ev.to_mesh_clear()
    return verts, normals, faces


def _vertex_normals(verts, faces):
    acc = [V((0, 0, 0)) for _ in verts]
    for f in faces:
        if len(f) < 3:
            continue
        a, b, c = verts[f[0]], verts[f[1]], verts[f[2]]
        n = (b - a).cross(c - a)
        for i in f:
            acc[i] += n
    return [n.normalized() if n.length > 1e-12 else V((0, 0, 1)) for n in acc]


def finalize(parts, meta, budget=16000, ao_rays=14, ao_dist=0.12, ao_strength=0.75,
             curvature=0.5, ground_ao=True, preview=True, export=True):
    """Merge parts -> one mesh object, bake colours, export GLB + JSON + preview PNG.
    meta: dict with at least id, name. Recommended keys: side ('light'|'dark'|'neutral'),
    kind ('character'|'monster'|'prop'), piece ('k','q','r','b','n','p' — designed slot),
    scale_bias (float, default 1). 'height' is measured automatically if omitted."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    all_v, all_c, all_f, all_mat, all_ao = [], [], [], [], []
    for part in parts:
        verts, _, faces = _part_world_mesh(part, dg)
        if not verts:
            continue
        normals = _vertex_normals(verts, faces)
        if part.displace:
            amp, sc, seed = part.displace
            off = V((seed * 5.3, seed * 1.7, seed * 9.1))
            verts = [v + n * (noise.noise(v * sc + off) * amp + noise.noise(v * sc * 2.7 + off) * amp * 0.35)
                     for v, n in zip(verts, normals)]
            normals = _vertex_normals(verts, faces)
        base = len(all_v)
        for v, n in zip(verts, normals):
            c = part.color(v, n) if callable(part.color) else part.color
            all_c.append(tuple(c))
            all_ao.append(part.ao and not part.glow)
        all_v.extend(verts)
        for f in faces:
            all_f.append([base + i for i in f])
            all_mat.append(1 if part.glow else 0)

    # build merged mesh
    me = bpy.data.meshes.new(meta["id"])
    me.from_pydata([tuple(v) for v in all_v], [], all_f)
    me.polygons.foreach_set("material_index", all_mat)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    flat = []
    for c in all_c:
        flat.extend((c[0], c[1], c[2], 1.0))
    attr.data.foreach_set("color", flat)
    aoflag = me.attributes.new("aoflag", "FLOAT", "POINT")
    aoflag.data.foreach_set("value", [1.0 if a else 0.0 for a in all_ao])
    me.validate()
    ob = _new_obj(meta["id"], me)
    for p in parts:
        bpy.data.objects.remove(p.obj, do_unlink=True)

    # weld coincident verts per shell is not needed; decimate
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    if tris > budget:
        dm = ob.modifiers.new("Dec", "DECIMATE")
        dm.ratio = budget / tris
        dm.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        newme = bpy.data.meshes.new_from_object(ev)
        ob.modifiers.clear()
        old = ob.data
        ob.data = newme
        bpy.data.meshes.remove(old)
        me = newme
        me.name = meta["id"]

    # ---- bake AO + curvature into vertex colours
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    col_layer = bm.verts.layers.float_color.get("Col")
    ao_layer = bm.verts.layers.float.get("aoflag")
    rng = random.Random(7)
    dirs = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(ao_rays):  # hemisphere directions (z-up), cosine-ish spread
        z = 1 - (i + 0.5) / ao_rays
        rr = math.sqrt(max(0.0, 1 - z * z))
        a = golden * i
        dirs.append(V((math.cos(a) * rr, math.sin(a) * rr, z)))
    zmin = min(v.co.z for v in bm.verts) if bm.verts else 0
    for v in bm.verts:
        if ao_layer is not None and v[ao_layer] < 0.5:
            continue
        n = v.normal
        if n.length < 1e-6:
            continue
        rot = n.to_track_quat("Z", "Y")
        hits = 0.0
        origin = v.co + n * 0.002
        for d in dirs:
            wd = rot @ d
            loc, _, _, dist = bvh.ray_cast(origin, wd, ao_dist)
            if loc is not None:
                hits += 1.0 - dist / ao_dist
        occl = hits / len(dirs)
        # curvature: concave vertices darker, convex slightly lighter
        cv = 0.0
        if v.link_edges:
            avg = V((0, 0, 0))
            for e in v.link_edges:
                avg += e.other_vert(v).co
            avg /= len(v.link_edges)
            el = sum(e.calc_length() for e in v.link_edges) / len(v.link_edges)
            cv = (avg - v.co).dot(n) / (el + 1e-6)  # >0 concave
        shade = 1.0 - occl * ao_strength
        shade *= 1.0 - max(-0.25, min(0.4, cv * curvature))
        if ground_ao:
            shade *= 0.72 + 0.28 * smoothstep(zmin, zmin + 0.12, v.co.z)
        c = v[col_layer]
        v[col_layer] = (c[0] * shade, c[1] * shade, c[2] * shade, 1.0)
    # sharp edges for hard-surface bits (angle > 50deg)
    bm.to_mesh(me)
    bm.free()
    if "aoflag" in me.attributes:
        me.attributes.remove(me.attributes["aoflag"])
    me.shade_smooth()
    _mark_sharp(me, math.radians(50))
    me.color_attributes.active_color = me.color_attributes["Col"]

    # materials
    ob.data.materials.clear()
    ob.data.materials.append(_material("Skin", glow=False))
    ob.data.materials.append(_material("Glow", glow=True))

    # metadata
    zs = [v.co.z for v in me.vertices]
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    meta = dict(meta)
    meta.setdefault("height", round(max(zs), 4))
    meta.setdefault("scale_bias", 1.0)
    meta["bounds"] = [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4),
                      round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)]
    meta["triangles"] = sum(len(p.vertices) - 2 for p in me.polygons)
    os.makedirs(MODELS_DIR, exist_ok=True)
    if export:
        _export(ob, os.path.join(MODELS_DIR, meta["id"] + ".glb"))
        with open(os.path.join(MODELS_DIR, meta["id"] + ".json"), "w") as fh:
            json.dump(meta, fh, indent=2)
    if preview:
        render_preview(ob, os.path.join(PREVIEW_DIR, meta["id"] + ".png"))
        if meta.get("kind") == "character" or meta.get("hero"):
            render_hero(ob, os.path.join(PREVIEW_DIR, meta["id"] + "_hero.png"), meta)
    print(f"[holo] {meta['id']}: {meta['triangles']} tris, height {meta['height']}, bounds {meta['bounds']}")
    return ob, meta


def _mark_sharp(me, angle):
    bm = bmesh.new()
    bm.from_mesh(me)
    sharp = [False] * len(bm.edges)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            try:
                if e.calc_face_angle() > angle:
                    sharp[e.index] = True
            except ValueError:
                pass
    bm.free()
    if "sharp_edge" not in me.attributes:
        me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    me.attributes["sharp_edge"].data.foreach_set("value", sharp)


def _material(name, glow):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    if glow:
        nt.links.new(vc.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 3.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _export(ob, path):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_normals=True,
                              export_texcoords=False, export_materials="EXPORT",
                              export_vertex_color="ACTIVE", export_animations=False,
                              export_cameras=False, export_lights=False)


def render_hero(ob, path, meta, size=900, color_type="VERTEX"):
    """Large 3/4 clay render (cavity + shadows + outline) next to a face close-up. For judging
    sculpt quality. META['face_z'] (eye height) controls the close-up; default 0.86 * height."""
    import numpy as np
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = color_type
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.cavity_ridge_factor = 1.0
    sh.cavity_valley_factor = 1.0
    sh.show_shadows = True
    sh.shadow_intensity = 0.35
    sh.show_object_outline = True
    sh.object_outline_color = (0.02, 0.02, 0.03)
    try:
        sh.background_type = "VIEWPORT"
        sh.background_color = (0.10, 0.11, 0.13)
    except Exception:
        pass
    scene.display.light_direction = (0.45, -0.55, 0.7)
    zs = [v.co.z for v in ob.data.vertices]
    top = meta.get("height") or max(zs)
    face_z = meta.get("face_z", top * 0.86)
    ob.rotation_euler = (0, 0, math.radians(-28))
    bpy.context.view_layer.update()
    cam_data = bpy.data.cameras.new("hc")
    cam_data.type = "ORTHO"
    cam = bpy.data.objects.new("hc", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    shots = []
    for tag, w, h, cz, oscale in (("body", int(size * 0.8), size, top * 0.5, max(top, 0.9) * 1.12),
                                  ("face", int(size * 0.8), size, face_z, 0.34 * max(top, 0.9))):
        cam_data.ortho_scale = oscale
        cam_data.sensor_fit = "VERTICAL"
        cam.location = (0, -10, cz)
        cam.rotation_euler = (math.radians(90), 0, 0)
        scene.render.resolution_x, scene.render.resolution_y = w, h
        fp = path.replace(".png", f"_{tag}.png")
        scene.render.filepath = fp
        scene.render.image_settings.file_format = "PNG"
        bpy.ops.render.render(write_still=True)
        shots.append(fp)
    # side-by-side composite
    imgs = [bpy.data.images.load(fp) for fp in shots]
    W = sum(i.size[0] for i in imgs)
    H = max(i.size[1] for i in imgs)
    out = np.zeros((H, W, 4), dtype=np.float32)
    x = 0
    for im in imgs:
        a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(im.size[1], im.size[0], 4)
        out[:im.size[1], x:x + im.size[0]] = a
        x += im.size[0]
    comp = bpy.data.images.new("hero", W, H, alpha=True)
    comp.pixels.foreach_set(out.ravel())
    comp.filepath_raw = path
    comp.file_format = "PNG"
    comp.save()
    for fp in shots:
        try:
            os.remove(fp)
        except OSError:
            pass
    bpy.data.objects.remove(cam, do_unlink=True)
    ob.rotation_euler = (0, 0, 0)
    sh.show_cavity = False
    sh.show_shadows = False
    sh.show_object_outline = False


def render_preview(ob, path, size=360, color_type="VERTEX"):
    """Render front / 3-4 / side / back views side-by-side with Workbench (vertex colours)."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = color_type
    sh.show_cavity = False
    sh.show_shadows = False
    scene.display.shading.background_type = "VIEWPORT" if hasattr(sh, "background_type") else None
    scene.world = scene.world or bpy.data.worlds.new("W")
    scene.render.film_transparent = False
    try:
        sh.background_type = "VIEWPORT"
        sh.background_color = (0.06, 0.07, 0.09)
    except Exception:
        pass
    mx = max(v.co.z for v in ob.data.vertices)
    w = max(max(abs(v.co.x) for v in ob.data.vertices), max(abs(v.co.y) for v in ob.data.vertices))
    span = max(mx, w * 2.0, 1.0) * 1.12
    gap = span * 1.0
    copies = []
    for i, yaw in enumerate((0, -40, -90, 180)):
        o = ob if i == 0 else bpy.data.objects.new(ob.name + f"_pv{i}", ob.data)
        if i:
            bpy.context.scene.collection.objects.link(o)
            copies.append(o)
        o.location = (i * gap, 0, 0)
        o.rotation_euler = (0, 0, math.radians(yaw))
    # scale guides: ground line (z=0) and 1.0 reference line, plus a 0.84-wide footprint marker
    guides = []
    for gz, gc in ((0.0, (0.25, 0.8, 1.0)), (1.0, (0.9, 0.5, 0.2))):
        gb = bmesh.new()
        bmesh.ops.create_cube(gb, size=1.0)
        bmesh.ops.scale(gb, vec=(gap * 4, 0.002, 0.004), verts=gb.verts)
        gm = bpy.data.meshes.new("guide")
        gb.to_mesh(gm); gb.free()
        ca = gm.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", list(gc) + [1.0] * 0 + [1.0] if False else [x for _ in gm.vertices for x in (*gc, 1.0)])
        go = bpy.data.objects.new("guide", gm)
        bpy.context.scene.collection.objects.link(go)
        go.location = (gap * 1.5, 0.6, gz)
        guides.append(go)
    for i in range(4):
        for sx in (-0.42, 0.42):
            gb = bmesh.new()
            bmesh.ops.create_cube(gb, size=1.0)
            bmesh.ops.scale(gb, vec=(0.006, 0.002, 0.05), verts=gb.verts)
            gm = bpy.data.meshes.new("guide")
            gb.to_mesh(gm); gb.free()
            ca = gm.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            ca.data.foreach_set("color", [x for _ in gm.vertices for x in (0.25, 0.8, 1.0, 1.0)])
            go = bpy.data.objects.new("guide", gm)
            bpy.context.scene.collection.objects.link(go)
            go.location = (i * gap + sx, 0.6, 0.025)
            guides.append(go)
    cam_data = bpy.data.cameras.new("pc")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = gap * 4
    cam = bpy.data.objects.new("pc", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (gap * 1.5, -10, span * 0.5 - 0.06)
    cam.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = cam
    scene.render.resolution_x = size * 4
    scene.render.resolution_y = int(size * 4 * (span / (gap * 4)) * 1.0) + 8
    scene.render.resolution_y = max(scene.render.resolution_y, size)
    cam_data.sensor_fit = "HORIZONTAL"
    scene.render.filepath = path
    scene.render.image_settings.file_format = "PNG"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    for o in copies + guides:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    ob.location = (0, 0, 0)
    ob.rotation_euler = (0, 0, 0)
