"""
holo.sculpt -- cage-modelling toolkit for crisp stylised "vinyl figure" forms.

The idea (how Disney-Infinity-style figures are actually modelled): author LOW-POLY quad cages,
crease the edge loops that must stay crisp (hems, jaw line, brow ridge, armour facets, soles),
then let Subdivision Surface (level 1-3) round everything else. Everything here returns plain
holo.core Parts, so it mixes freely with the rest of the toolkit.

    cage(rows, ...)            quad cage from rows/rings of points + creases + subsurf
    sweep(points, sections)    rows for a cage swept along a polyline (custom 2D sections)
    sheet(rows, ...)           open cloth panel: solidify (crisp creased rim) + subsurf
    lock(points, widths, ...)  sculpted hair clump with a sharp pointed tip
    band(...)                  crisp rectangular-profile ring (cuffs, belts, straps, boot tops)
    slab(outline, ...)         extruded creased plate (soles, buckles, armour plates, boxes)
    Surface(parts)             BVH over evaluated parts: project points onto a sculpted surface
    sections: se(), lens(), poly()

Orientation rule for closed cages: inside each ring the points must run counter-clockwise when
looking down the direction the rings advance (right-hand rule) so faces point outward.
`sweep` and the section helpers already follow it.
"""
import math
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from . import core
from .core import from_data, Part

V = Vector
TAU = 2.0 * math.pi


def _spow(x, e):
    return math.copysign(abs(x) ** e, x)


# ---------------------------------------------------------------------------------------------
# Cage builder
# ---------------------------------------------------------------------------------------------
def _norm_spec(spec):
    """crease spec item -> (index, value, subset|None)."""
    if isinstance(spec, (tuple, list)):
        idx = spec[0]
        val = spec[1] if len(spec) > 1 else 1.0
        sub = spec[2] if len(spec) > 2 else None
        return idx, val, sub
    return spec, 1.0, None


def cage(rows, color=(0.8, 0.8, 0.8), closed=True, cap0=None, cap1=None, subsurf=2,
         crease_rows=(), crease_cols=(), crease_edges=(), wrap_rows=False, name="cage", glow=False):
    """Quad cage from `rows` (lists of points, all the same length).

    closed: each row is a loop (tube / ring). wrap_rows: also connect the last row back to the
    first (torus: bands, rolled cuffs). cap0 / cap1: None | "ngon" (one n-gon, subsurf makes a
    smooth pole) | "fan" (triangle fan to the centroid) | a point (fan to that point: cones, tips).
    crease_rows: row indices (or (row, value[, cols])) whose loop edges get creased.
    crease_cols: column indices (or (col, value[, (row0, row1)])) whose row-to-row edges get creased.
    crease_edges: explicit ((r0, c0), (r1, c1), value) vertex pairs.
    subsurf: Subdivision Surface levels (creases honoured)."""
    R = [[V(p) for p in r] for r in rows]
    n, m = len(R[0]), len(R)
    verts = [p for r in R for p in r]
    faces = []
    span = n if closed else n - 1
    mm = m if wrap_rows else m - 1
    for i in range(mm):
        i2 = (i + 1) % m
        for j in range(span):
            j2 = (j + 1) % n
            faces.append((i * n + j, i * n + j2, i2 * n + j2, i2 * n + j))

    def add_cap(ri, kind, first):
        idx = [ri * n + j for j in range(n)]
        if isinstance(kind, str) and kind == "ngon":
            faces.append(tuple(reversed(idx)) if first else tuple(idx))
            return
        c = sum(R[ri], V()) / n if isinstance(kind, str) else V(kind)
        verts.append(c)
        ci = len(verts) - 1
        for j in range(n):
            j2 = (j + 1) % n
            faces.append((idx[j2], idx[j], ci) if first else (idx[j], idx[j2], ci))
    if closed and cap0 is not None:
        add_cap(0, cap0, True)
    if closed and cap1 is not None:
        add_cap(m - 1, cap1, False)
    part = from_data(name, verts, faces, color, glow, 0)
    cr = {}
    for spec in crease_rows:
        ri, val, sub = _norm_spec(spec)
        ri %= m
        cols = sub if sub is not None else range(span)
        for j in cols:
            cr[frozenset((ri * n + j % n, ri * n + (j + 1) % n))] = val
    for spec in crease_cols:
        cj, val, sub = _norm_spec(spec)
        cj %= n
        r0, r1 = sub if sub is not None else (0, mm)
        for i in range(r0, r1):
            cr[frozenset((i * n + cj, ((i + 1) % m) * n + cj))] = val
    for (a, b, val) in crease_edges:
        cr[frozenset((a[0] * n + a[1], b[0] * n + b[1]))] = val
    if cr:
        set_creases(part, cr)
    if subsurf:
        core.subsurf(part, subsurf)
    return part


def set_creases(part, edge_map):
    """edge_map: {frozenset((vi, vj)): crease} on the part's base mesh (merged with existing)."""
    me = part.obj.data
    vals = [0.0] * len(me.edges)
    if "crease_edge" in me.attributes:
        me.attributes["crease_edge"].data.foreach_get("value", vals)
    for e in me.edges:
        key = frozenset((e.vertices[0], e.vertices[1]))
        if key in edge_map:
            vals[e.index] = edge_map[key]
    if "crease_edge" not in me.attributes:
        me.attributes.new("crease_edge", "FLOAT", "EDGE")
    me.attributes["crease_edge"].data.foreach_set("value", vals)
    for m in part.obj.modifiers:
        if m.type == "SUBSURF":
            m.use_creases = True
    return part


# ---------------------------------------------------------------------------------------------
# 2D sections (counter-clockwise, x across, y "up" of the section frame)
# ---------------------------------------------------------------------------------------------
def se(w, h, n=2.0, seg=8, start=0.0, ny=None):
    """Superellipse section, HALF sizes w (x) and h (y). n=2 ellipse, 3-5 boxy. start: first angle
    (deg) so a vertex can sit exactly on a crease line. ny: separate exponent for |y|."""
    pts = []
    ny = n if ny is None else ny
    for i in range(seg):
        a = math.radians(start) + TAU * i / seg
        c, s = math.cos(a), math.sin(a)
        pts.append((w * _spow(c, 2.0 / n), h * _spow(s, 2.0 / ny)))
    return pts


def lens(w, h, seg=6, belly=0.35, ridge=0.0):
    """Hair-lock / blade section: sharp side edges at vertex 0 (+x) and seg/2 (-x).
    h: top thickness; belly: bottom thickness as a fraction of h; ridge: lifts the top centre."""
    pts = []
    for i in range(seg):
        a = TAU * i / seg
        c, s = math.cos(a), math.sin(a)
        y = s * h * (1.0 + ridge * (1 - abs(c))) if s > 0 else s * h * belly
        pts.append((c * w, y))
    return pts


def poly(pts, mirror=False):
    """Section from explicit (x, y) points (counter-clockwise). mirror=True: pts are the +x half from
    top (x=0, y>0) clockwise down to bottom (x=0, y<0); the -x half is mirrored."""
    if not mirror:
        return list(pts)
    half = list(pts)
    full = half + [(-x, y) for (x, y) in reversed(half[1:-1])]
    # half runs top -> right side -> bottom (clockwise); reverse for counter-clockwise
    return list(reversed(full))


def scale_section(sec, sx, sy=None, dx=0.0, dy=0.0):
    sy = sx if sy is None else sy
    return [(x * sx + dx, y * sy + dy) for (x, y) in sec]


def lerp_section(a, b, t):
    return [(xa + (xb - xa) * t, ya + (yb - ya) * t) for (xa, ya), (xb, yb) in zip(a, b)]


# ---------------------------------------------------------------------------------------------
# Sweeps
# ---------------------------------------------------------------------------------------------
def path_frames(points, up=(0, 0, 1)):
    """Per point (tangent, X, Y) with Y = `up` projected off the tangent (vector or list per point),
    X = Y x t, so (X, Y, t) is right-handed and CCW sections wind outward."""
    P = [V(p) for p in points]
    n = len(P)
    out = []
    ups = [V(u) for u in up] if (isinstance(up, (list, tuple)) and len(up) == n and
                                  isinstance(up[0], (list, tuple, Vector))) else [V(up)] * n
    for i in range(n):
        if i == 0:
            t = P[1] - P[0]
        elif i == n - 1:
            t = P[-1] - P[-2]
        else:
            t = (P[i + 1] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()
        t = t.normalized() if t.length > 1e-9 else V((0, 0, 1))
        y = ups[i] - t * ups[i].dot(t)
        if y.length < 1e-6:
            y = t.orthogonal()
        y.normalize()
        x = y.cross(t)
        out.append((t, x, y))
    return out


def sweep(points, sections, up=(0, 0, 1), scales=None):
    """Rows for cage(): `sections` is one 2D section, a list (one per point) or fn(i) -> section.
    up: section +y reference (vector or per-point list). scales: optional per-point (sx, sy)."""
    P = [V(p) for p in points]
    fr = path_frames(P, up)
    rows = []
    for i, (p, (t, X, Y)) in enumerate(zip(P, fr)):
        sec = sections(i) if callable(sections) else (sections[i] if isinstance(sections[0][0], (tuple, list))
                                                       else sections)
        sx, sy = scales[i] if scales else (1.0, 1.0)
        rows.append([p + X * (x * sx) + Y * (y * sy) for (x, y) in sec])
    return rows


def resample(points, n):
    """Catmull-Rom resample of control points to n points (passes through the ends)."""
    P = [V(p) for p in points]
    if len(P) == 2:
        return [P[0].lerp(P[1], i / (n - 1)) for i in range(n)]
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    # arc-length-ish parameter by segment
    segs = len(P) - 1
    out = []
    for k in range(n):
        u = k / (n - 1) * segs
        i = min(segs - 1, int(u))
        t = u - i
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        t2, t3 = t * t, t * t * t
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                          (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out


def tube(points, radii, seg=8, n=2.0, up=(0, 0, 1), color=(0.8, 0.8, 0.8), subsurf=1, cap0="ngon", cap1="ngon",
         flat=1.0, name="tube", crease_rows=()):
    """Simple swept cage tube (fingers, straps, cords). radii per point or float; flat squashes y."""
    P = [V(p) for p in points]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(P)
    secs = [se(r, r * flat, n, seg) for r in radii]
    return cage(sweep(P, secs, up), color, True, cap0, cap1, subsurf, crease_rows=crease_rows, name=name)


# ---------------------------------------------------------------------------------------------
# Cloth, hair, bands, plates
# ---------------------------------------------------------------------------------------------
def sheet(rows, color=(0.8, 0.8, 0.8), thickness=0.006, subsurf=2, offset=-1.0, closed=False,
          crease_rows=(), crease_cols=(), name="sheet", rim=1.0):
    """Cloth / armour panel from an open grid of points (rows x cols). Solidify gives it real
    thickness with a creased (crisp) rim, then subsurf. offset=-1 grows inward (under the rows),
    +1 outward. closed=True wraps the columns (skirts, sleeves)."""
    p = cage(rows, color, closed, None, None, 0, crease_rows, crease_cols, name=name)
    m = p.obj.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = True
    m.use_rim = True
    m.edge_crease_rim = rim
    m.edge_crease_inner = rim
    m.edge_crease_outer = rim
    if subsurf:
        core.subsurf(p, subsurf)
    return p


def lock(points, widths, thick=0.45, color=(0.4, 0.3, 0.2), up=(0, 0, 1), seg=6, subsurf=1, belly=0.4,
         ridge=0.3, tip=True, name="lock", res=None, twist=None, sharp=1.0):
    """Sculpted hair clump: lens section swept along `points` (root -> tip), sharp creased side
    edges and a pointed tip. widths: half-widths per point (float or list); thick: height/width
    ratio. up: surface normal(s) (vector or per-point list) so the lock lies flat on the scalp.
    res: resample the path to this many rows (smooth curves)."""
    P = [V(p) for p in points]
    if not isinstance(widths, (list, tuple)):
        widths = [widths] * len(P)
    ups = up
    if res and res != len(P):
        Wk = list(widths)
        P2 = resample(P, res)
        W2 = []
        for k in range(res):
            u = k / (res - 1) * (len(Wk) - 1)
            i = min(len(Wk) - 2, int(u))
            W2.append(Wk[i] + (Wk[i + 1] - Wk[i]) * (u - i))
        if isinstance(up, (list, tuple)) and len(up) == len(P) and isinstance(up[0], (list, tuple, Vector)):
            U = [V(u) for u in up]
            ups = []
            for k in range(res):
                u = k / (res - 1) * (len(U) - 1)
                i = min(len(U) - 2, int(u))
                ups.append(U[i].lerp(U[i + 1], u - i).normalized())
        P, widths = P2, W2
    secs = []
    for i, w in enumerate(widths):
        s = lens(w, w * thick, seg, belly, ridge)
        if twist:
            a = math.radians(twist * i / max(1, len(widths) - 1))
            ca, sa = math.cos(a), math.sin(a)
            s = [(x * ca - y * sa, x * sa + y * ca) for (x, y) in s]
        secs.append(s)
    rows = sweep(P, secs, ups)
    tip_pt = None
    if tip:
        fr = path_frames(P, ups)
        t = fr[-1][0]
        tip_pt = P[-1] + t * (widths[-1] * 1.6 + 1e-4)
    half = seg // 2
    cc = [(0, sharp), (half, sharp)]
    return cage(rows, color, True, "ngon", tip_pt if tip else "ngon", subsurf, crease_cols=cc, name=name)


def band(center, axis, rx, ry=None, width=0.012, thick=0.004, side=None, seg=12, color=(0.8, 0.8, 0.8),
         subsurf=2, flare=0.0, name="band", crease=1.0, tilt=None):
    """Crisp ring band with a rectangular profile (cuffs, belts, straps, boot tops).
    rx/ry: inner radii (ry along axis x side). flare widens the +axis edge. tilt: optional
    (direction, slope) to slant the band (e.g. a belt dipping to one side)."""
    a = V(axis).normalized()
    sv = V(side) if side is not None else a.orthogonal()
    sv = (sv - a * sv.dot(a)).normalized()
    ov = a.cross(sv)
    ry = rx if ry is None else ry
    c = V(center)
    prof = [(-0.5, 0.0), (-0.5, 1.0), (0.5, 1.0), (0.5, 0.0)]
    rows = []
    for (t, o) in prof:
        row = []
        for j in range(seg):
            ang = TAU * j / seg
            f = 1.0 + flare * (t + 0.5)
            off = a * (t * width)
            if tilt is not None:
                dv, sl = tilt
                off = off + a * (V(dv).dot(sv * math.cos(ang) + ov * math.sin(ang)) * sl)
            row.append(c + off + sv * (math.cos(ang) * (rx * f + thick * o)) + ov * (math.sin(ang) * (ry * f + thick * o)))
        rows.append(row)
    return cage(rows, color, True, None, None, subsurf, crease_rows=[(0, crease), (1, crease), (2, crease), (3, crease)],
                wrap_rows=True, name=name)


def slab(outline, thick, frame=None, color=(0.8, 0.8, 0.8), subsurf=2, crease=1.0, bevel=0.25, name="slab",
         taper=0.0, dome=0.0):
    """Extrude a 2D outline (CCW, frame x/y) along the frame z by `thick` -> crisp plate/box.
    bevel: fraction of thick used for a softened shoulder ring on the top (0 = hard box).
    taper: shrinks the top face; dome: bulges the top centre (+z) by dome*thick.
    frame: holo.humanoid.Frame-like (pos, x, y, z) or None (world XY at origin)."""
    if frame is None:
        o, X, Y, Z = V((0, 0, 0)), V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
    else:
        o, X, Y, Z = frame.pos, frame.x, frame.y, frame.z
    if X.cross(Y).dot(Z) < 0:
        X = -X
        outline = [(-x, y) for (x, y) in reversed(outline)]
    cx = sum(p[0] for p in outline) / len(outline)
    cy = sum(p[1] for p in outline) / len(outline)

    def ring(z, k):
        return [o + X * (cx + (x - cx) * k) + Y * (cy + (y - cy) * k) + Z * z for (x, y) in outline]
    rows = [ring(0.0, 1.0)]
    if bevel > 0:
        rows.append(ring(thick * (1 - bevel), 1.0 - taper * 0.5))
    rows.append(ring(thick, 1.0 - taper))
    cap1 = "ngon"
    if dome:
        cap1 = o + X * cx + Y * cy + Z * (thick * (1 + dome))
    cr = [(0, crease), (len(rows) - 1, crease * (0.6 if bevel > 0 else 1.0))]
    return cage(rows, color, True, "ngon", cap1, subsurf, crease_rows=cr, name=name)


# ---------------------------------------------------------------------------------------------
# Surface projection
# ---------------------------------------------------------------------------------------------
class Surface:
    """BVH over the evaluated (subdivided, world-space) meshes of some parts. Use to snap hair roots,
    straps, stripes, eyes ... onto the real sculpted surface."""

    def __init__(self, parts):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        verts, polys = [], []
        for p in parts:
            ob = p.obj
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ob.matrix_world
            base = len(verts)
            verts.extend(mw @ v.co for v in me.vertices)
            flip = mw.determinant() < 0
            for f in me.polygons:
                idx = [base + i for i in f.vertices]
                polys.append(idx[::-1] if flip else idx)
            ev.to_mesh_clear()
        self.bvh = BVHTree.FromPolygons(verts, polys)

    def ray(self, origin, direction, dist=10.0):
        """First hit (pos, normal) along a ray, or None."""
        loc, nor, _, _ = self.bvh.ray_cast(V(origin), V(direction).normalized(), dist)
        return (loc, nor) if loc is not None else None

    def nearest(self, p):
        loc, nor, _, _ = self.bvh.find_nearest(V(p))
        return loc, nor

    def shoot(self, center, direction, off=0.0):
        """Cast from inside (`center`) outward; returns the LAST hit's (pos + n*off, n) -- i.e. the
        outer surface even if inner shells exist -- or None."""
        d = V(direction).normalized()
        far = V(center) + d * 2.0
        h = self.ray(far, -d, 4.0)
        if h is None:
            return None
        loc, nor = h
        if nor.dot(d) < 0:
            nor = -nor
        return loc + nor * off, nor
