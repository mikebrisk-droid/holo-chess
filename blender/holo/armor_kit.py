"""
holo.armor_kit -- sculpted vinyl-figure building blocks for armoured / cloaked humanoids
(Boba Fett, Kylo Ren ...). Built on holo.core's cage-modelling tools; never modifies core.

Coordinates (same as core): feet on z = 0, figure FACES -Y. The figure's RIGHT side is -X,
its LEFT side is +X (side sign s = -1 right, +1 left).

Contents
  maths    : rot(axis, deg), rot4(), ik2(), interp(keys, x), basis()
  Rig      : posed skeleton -- spine with tilt/lean/twist/bend, 2-bone IK arms & legs, head frame
  cage()   : generic quad cage from rings (optionally closed along the path) + creases + subsurf
  sweep()  : loft 2D sections along a 3D path (limbs, fingers, straps, gun parts)
  limb()   : one continuous loft through root -> joint -> end with a width/depth profile
  hand()   : big vinyl hands: palm cage + separate finger lofts + thumb (grip / fist / claw / open)
  boot()   : single-surface boot cage (welt, toe box, instep, shaft, cuff) + separate sole slab
  sheet()  : parametric cloth / armour sheet -> solidify (crisp rim) -> subsurf
  Proj     : BVH "shrinkwrap" projector: conform plates, belts, straps onto already-built parts
  strip()  : bevelled rectangular-section band along a (closed) path: belts, straps, trims
  band()   : strap ring around a limb axis
  bake()/dent()/place(): evaluate a part to a world mesh / push dents / transform part groups
  saber()  : unstable (jagged) glowing blade + crossguard helpers
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Quaternion, noise
from mathutils.bvhtree import BVHTree
from . import core
from .core import hexc, mix, scale_c, smoothstep, from_data, Part

V = Vector
TAU = 2.0 * math.pi
UP = V((0, 0, 1))


# --------------------------------------------------------------------------------------------
# maths
# --------------------------------------------------------------------------------------------
def rot(axis, deg):
    """3x3 rotation about `axis` (vector or 'X'/'Y'/'Z') by degrees."""
    if isinstance(axis, str):
        return Matrix.Rotation(math.radians(deg), 3, axis)
    return Matrix.Rotation(math.radians(deg), 3, V(axis).normalized())


def rot4(axis, deg):
    if isinstance(axis, str):
        return Matrix.Rotation(math.radians(deg), 4, axis)
    return Matrix.Rotation(math.radians(deg), 4, V(axis).normalized())


def clamp(x, a, b):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    return a + (b - a) * t


def interp(keys, x):
    """Piecewise-linear interpolation of rows [(x, v0, v1, ...)] (x ascending).
    Returns a float for single-value rows, else a tuple."""
    if x <= keys[0][0]:
        r = keys[0][1:]
    elif x >= keys[-1][0]:
        r = keys[-1][1:]
    else:
        r = keys[-1][1:]
        for i in range(len(keys) - 1):
            x0, x1 = keys[i][0], keys[i + 1][0]
            if x0 <= x <= x1:
                t = (x - x0) / (x1 - x0 + 1e-12)
                r = tuple(a + (b - a) * t for a, b in zip(keys[i][1:], keys[i + 1][1:]))
                break
    return r[0] if len(r) == 1 else tuple(r)


def perp(v):
    a = V((1, 0, 0)) if abs(v.x) < 0.9 else V((0, 1, 0))
    return v.cross(a).normalized()


def ik2(root, target, l1, l2, pole):
    """Two-bone IK: returns the middle joint position. pole = direction the joint bends toward."""
    root, target, pole = V(root), V(target), V(pole)
    d = target - root
    L = clamp(d.length, abs(l1 - l2) + 1e-4, l1 + l2 - 1e-4)
    dn = d.normalized()
    a = (l1 * l1 + L * L - l2 * l2) / (2 * L)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    p = pole - dn * pole.dot(dn)
    if p.length < 1e-6:
        p = perp(dn)
    p.normalize()
    return root + dn * a + p * h


def bez(p0, p1, p2, t):
    return p0 * (1 - t) ** 2 + p1 * (2 * (1 - t) * t) + p2 * (t * t)


def catmull(pts, res=4, closed=False):
    """Catmull-Rom resample through control points."""
    P = [V(p) for p in pts]
    n = len(P)
    if n < 3:
        return P
    out = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = P[(i - 1) % n] if (closed or i > 0) else P[0] * 2 - P[1]
        p1 = P[i]
        p2 = P[(i + 1) % n]
        p3 = P[(i + 2) % n] if (closed or i + 2 < n) else P[-1] * 2 - P[-2]
        for k in range(res):
            t = k / res
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(P[-1])
    return out


def section(w, d, n=2.5, seg=12, flat_front=0.0, flat_back=0.0, shift=(0.0, 0.0), taper_front=0.0):
    """core.superellipse plus `taper_front` (narrows the front half: wedge / keel shapes)."""
    pts = core.superellipse(w, d, n=n, seg=seg, flat_front=flat_front, flat_back=flat_back, shift=(0, 0))
    out = []
    for x, y in pts:
        if taper_front and y < 0:
            x *= 1.0 - taper_front * (-y / (d / 2 + 1e-9))
        out.append((x + shift[0], y + shift[1]))
    return out


# --------------------------------------------------------------------------------------------
# generic cage
# --------------------------------------------------------------------------------------------
def cage(rings, color=(0.8, 0.8, 0.8), glow=False, subsurf=2, closed=True, closed_path=False,
         cap_start=True, cap_end=True, crease_rings=(), crease_seams=(), crease=1.0, name="cage"):
    """core.loft generalised: `closed_path` joins the last ring back to the first (torus-like
    loops: belts, collars, bands). Rings must share a vertex count and wind so that
    (ring direction) x (path direction) points outward."""
    n = len(rings[0])
    m = len(rings)
    verts, faces = [], []
    for r in rings:
        assert len(r) == n, "all rings need the same vertex count"
        verts.extend(V(p) for p in r)
    span = n if closed else n - 1
    mm = m if closed_path else m - 1
    for i in range(mm):
        i2 = (i + 1) % m
        for j in range(span):
            j2 = (j + 1) % n
            faces.append((i * n + j, i * n + j2, i2 * n + j2, i2 * n + j))
    if closed and not closed_path:
        if cap_start:
            faces.append(tuple(reversed(range(n))))
        if cap_end:
            faces.append(tuple((m - 1) * n + j for j in range(n)))
    part = from_data(name, verts, faces, color, glow, 0)
    me = part.obj.data
    cr = {}
    for ri in crease_rings:
        ri = ri % m
        for j in range(span):
            cr[frozenset((ri * n + j, ri * n + (j + 1) % n))] = crease
    for sj in crease_seams:
        for i in range(mm):
            cr[frozenset((i * n + sj, ((i + 1) % m) * n + sj))] = crease
    if cr:
        core._apply_creases(me, cr)
    if subsurf:
        mod = part.obj.modifiers.new("Sub", "SUBSURF")
        mod.levels = mod.render_levels = subsurf
        mod.use_creases = True
    return part


def _tangents(path, closed=False):
    n = len(path)
    out = []
    for i in range(n):
        if closed:
            t = path[(i + 1) % n] - path[(i - 1) % n]
        elif i == 0:
            t = path[1] - path[0]
        elif i == n - 1:
            t = path[-1] - path[-2]
        else:
            t = (path[i + 1] - path[i]).normalized() + (path[i] - path[i - 1]).normalized()
        out.append(t.normalized() if t.length > 1e-9 else V((0, 0, 1)))
    return out


def frames_along(path, back, closed=False):
    """Per-point (X, Y, T) frames: T tangent, Y = `back` projected off T, X = Y x T."""
    path = [V(p) for p in path]
    T = _tangents(path, closed)
    if isinstance(back, (list, tuple)) and len(back) == len(path) and not isinstance(back[0], (int, float)):
        backs = [V(b) for b in back]
    else:
        backs = [V(back)] * len(path)
    out, prev = [], None
    for i, t in enumerate(T):
        b = backs[i] - t * backs[i].dot(t)
        if b.length < 1e-6:
            b = prev if prev is not None else perp(t)
        b.normalize()
        prev = b
        out.append((b.cross(t).normalized(), b, t))
    return out


def sweep(path, sections, back=(0, 1, 0), closed_path=False, **kw):
    """Loft 2D sections along `path`. sections: one section for all points, a list (one per
    point) or a callable(i, t) -> section. Section +y maps to `back` (projected perpendicular to
    the path), so the superellipse 'front' (-y) faces away from `back`. kw -> cage()."""
    path = [V(p) for p in path]
    m = len(path)
    if callable(sections):
        secs = [sections(i, i / max(1, m - 1)) for i in range(m)]
    elif isinstance(sections[0][0], (int, float)):
        secs = [sections] * m
    else:
        secs = sections
    fr = frames_along(path, back, closed_path)
    rings = []
    for i, p in enumerate(path):
        X, Y, T = fr[i]
        rings.append([p + X * sx + Y * sy for (sx, sy) in secs[i]])
    return cage(rings, closed_path=closed_path, **kw)


def joint_path(a, b, c, ts, bend=0.35):
    """Points at params ts (0..1 by arc length) on the polyline a->b->c with the joint at b
    rounded by a quadratic Bezier (half-width bend * shorter segment)."""
    a, b, c = V(a), V(b), V(c)
    L1, L2 = (b - a).length, (c - b).length
    d1, d2 = (b - a).normalized(), (c - b).normalized()
    rb = bend * min(L1, L2)
    out = []
    for t in ts:
        u = t * (L1 + L2)
        if u <= L1 - rb:
            out.append(a + d1 * u)
        elif u >= L1 + rb:
            out.append(b + d2 * (u - L1))
        else:
            tau = (u - (L1 - rb)) / (2 * rb)
            out.append(bez(b - d1 * rb, b, b + d2 * rb, tau))
    return out


def limb(a, b, c, profile, back1, back2=None, seg=12, extra=(), bend=0.35, crease_at=(), **kw):
    """Continuous limb loft a->b->c. profile rows: (t, w, d[, n[, flat_front[, shift_y]]]) with t
    along the limb (t_joint = |ab| / (|ab|+|bc|)). back1/back2 = 'back' direction of the upper /
    lower segment (elbow points back, knee front -> pass the right vector). crease_at: t values
    whose nearest station ring gets creased. extra: additional t samples."""
    a, b, c = V(a), V(b), V(c)
    L1, L2 = (b - a).length, (c - b).length
    tj = L1 / (L1 + L2)
    ts = sorted(set([round(r[0], 5) for r in profile] + [round(t, 5) for t in extra]))
    pts = joint_path(a, b, c, ts, bend)
    back2 = back1 if back2 is None else back2
    backs = []
    for t in ts:
        k = smoothstep(tj - 0.12, tj + 0.12, t)
        backs.append(V(back1).lerp(V(back2), k))
    secs = []
    for t in ts:
        row = interp(profile, t)
        w, d = row[0], row[1]
        n = row[2] if len(row) > 2 else 2.4
        ff = row[3] if len(row) > 3 else 0.0
        sy = row[4] if len(row) > 4 else 0.0
        secs.append(section(w, d, n=n, seg=seg, flat_front=ff, shift=(0.0, sy)))
    cr = [min(range(len(ts)), key=lambda i: abs(ts[i] - t)) for t in crease_at]
    return sweep(pts, secs, back=backs, crease_rings=cr, **kw)


# --------------------------------------------------------------------------------------------
# evaluation / projection
# --------------------------------------------------------------------------------------------
def evaluate(part):
    """World-space (verts, faces) of a part with modifiers and object transform applied."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ob = part.obj
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ob.matrix_world.copy()
    flip = mw.determinant() < 0
    verts = [mw @ v.co for v in me.vertices]
    faces = [list(p.vertices)[::-1] if flip else list(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return verts, faces


def bake(part, name=None):
    """Replace a part by a plain world-space mesh (modifiers applied) so it can be sculpted."""
    verts, faces = evaluate(part)
    p = from_data(name or part.obj.name + "_b", verts, faces, part.color, part.glow, 0)
    p.displace, p.ao = part.displace, part.ao
    bpy.data.objects.remove(part.obj, do_unlink=True)
    return p


def dent(part, center, radius, depth, direction=None):
    """Push a smooth dent into a baked part (vertices within radius move along -normal or
    along `direction`)."""
    me = part.obj.data
    me.update()
    c = V(center)
    for v in me.vertices:
        d = (v.co - c).length
        if d < radius:
            k = 0.5 + 0.5 * math.cos(math.pi * d / radius)
            dirv = V(direction).normalized() if direction is not None else -v.normal
            v.co = v.co + dirv * (depth * k)
    me.update()
    return part


class Proj:
    """BVH over the evaluated (subdivided, transformed) surfaces of some parts."""

    def __init__(self, parts):
        verts, faces = [], []
        for p in (parts if isinstance(parts, (list, tuple)) else [parts]):
            v, f = evaluate(p)
            base = len(verts)
            verts.extend(v)
            faces.extend([[base + i for i in ff] for ff in f])
        self.bvh = BVHTree.FromPolygons(verts, faces)

    def ray(self, origin, direction, maxd=2.0):
        d = V(direction).normalized()
        loc, n, i, dist = self.bvh.ray_cast(V(origin), d, maxd)
        if loc is None:
            return None, None
        if n.dot(d) < 0:
            n = -n
        return loc, n

    def out(self, origin, direction, off=0.0, maxd=2.0):
        """Cast from inside outward; returns the hit offset by `off` along the outward normal
        (falls back to origin + direction * small if nothing is hit)."""
        loc, n = self.ray(origin, direction, maxd)
        if loc is None:
            return V(origin) + V(direction).normalized() * 0.05
        return loc + n * off

    def inward(self, origin, direction, off=0.0, maxd=2.0):
        """Cast from outside toward the body (direction points inward)."""
        loc, n = self.ray(origin, direction, maxd)
        if loc is None:
            return V(origin)
        return loc - n * off   # n aligned with ray (inward) -> -n is outward

    def nearest(self, p, off=0.0):
        loc, n, i, dist = self.bvh.find_nearest(V(p))
        if loc is None:
            return V(p), V((0, 0, 1))
        # orient normal away from... (unknown inside); use vector p-loc if p outside
        dv = V(p) - loc
        if dv.length > 1e-6 and n.dot(dv) < 0:
            n = -n
        return loc + n * off, n


def place(parts, M):
    """Pre-multiply each part's object transform by 4x4 matrix M (local -> world groups)."""
    for p in parts:
        p.obj.matrix_basis = M @ p.obj.matrix_basis
    return parts


def frame4(origin, X, Y, Z):
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = X[i], Y[i], Z[i], origin[i]
    return m


# --------------------------------------------------------------------------------------------
# sheets (cloth / plates)
# --------------------------------------------------------------------------------------------
def border_params(n, b=0.06, lo=True, hi=True):
    """n+1 params in [0,1] with tight support loops near the ends (crisp but bevelled edges)."""
    inner = n - (1 if lo else 0) - (1 if hi else 0)
    a0 = b if lo else 0.0
    a1 = 1 - b if hi else 1.0
    ps = ([0.0] if lo else []) + [a0 + (a1 - a0) * i / inner for i in range(inner + 1)] + ([1.0] if hi else [])
    return ps


def sheet(fn, us, vs, color=(0.8, 0.8, 0.8), thickness=0.01, offset=0.0, subsurf=2, flip=False,
          rim=1.0, outer=0.0, inner=0.0, name="sheet", seam_crease=(), wrap_u=False):
    """Parametric panel: fn(u, v) -> point. us / vs: int (uniform count) or explicit param lists.
    Solidify gives it thickness (`offset` -1 inward .. +1 outward of the sheet normal du x dv;
    flip reverses that normal). rim / outer / inner = solidify crease values (outer/inner > 0
    make the outline polygonal-sharp; use border_params() support loops for a soft bevel).
    seam_crease: list of (axis 'u'|'v', index) grid lines to crease (fold ridges)."""
    if isinstance(us, int):
        us = [i / us for i in range(us + 1)]
    if isinstance(vs, int):
        vs = [j / vs for j in range(vs + 1)]
    nu, nv = len(us), len(vs)
    verts = []
    cu = nu - 1 if wrap_u else nu
    for i in range(cu):
        for j in range(nv):
            verts.append(V(fn(us[i], vs[j])))
    faces = []
    for i in range(nu - 1):
        i2 = (i + 1) % cu
        for j in range(nv - 1):
            f = (i * nv + j, i2 * nv + j, i2 * nv + j + 1, i * nv + j + 1)
            faces.append(f[::-1] if flip else f)
    p = from_data(name, verts, faces, color, False, 0)
    if seam_crease:
        cr = {}
        for ax, k in seam_crease:
            if ax == "u":      # line of constant u index k (runs along v)
                for j in range(nv - 1):
                    cr[frozenset((k * nv + j, k * nv + j + 1))] = 1.0
            else:
                for i in range(nu - 1):
                    i2 = (i + 1) % cu
                    cr[frozenset((i * nv + k, i2 * nv + k))] = 1.0
        core._apply_creases(p.obj.data, cr)
    if thickness:
        m = p.obj.modifiers.new("Solid", "SOLIDIFY")
        m.thickness = thickness
        m.offset = offset
        m.use_even_offset = True
        m.use_rim = True
        m.edge_crease_rim = rim
        m.edge_crease_outer = outer
        m.edge_crease_inner = inner
    if subsurf:
        s = p.obj.modifiers.new("Sub", "SUBSURF")
        s.levels = s.render_levels = subsurf
        s.use_creases = True
    return p


def strip(path, outs, width, thick, color=(0.8, 0.8, 0.8), closed=False, bevel=0.25, subsurf=2,
          name="strip", cap=True, widths=None, thicks=None):
    """Bevelled rectangular-section strip along `path`, lying on a surface whose outward normals
    are `outs` (per point or one vector). The strip grows outward from the path by `thick`."""
    path = [V(p) for p in path]
    m = len(path)
    if not (isinstance(outs, (list, tuple)) and len(outs) == m and not isinstance(outs[0], (int, float))):
        outs = [V(outs)] * m
    T = _tangents(path, closed)
    rings = []
    for i, p in enumerate(path):
        t = T[i]
        n = V(outs[i]) - t * V(outs[i]).dot(t)
        n = n.normalized() if n.length > 1e-6 else perp(t)
        u = t.cross(n).normalized()       # across the strip
        w = (widths[i] if widths else width) / 2
        th = thicks[i] if thicks else thick
        c = min(th, w) * bevel
        # section: (n, u) pairs, CCW when viewed along +t, i.e. n x u = t... ensure outward wind
        sec = [(0.0, -w + c), (c, -w), (th - c, -w), (th, -w + c), (th, w - c), (th - c, w), (c, w), (0.0, w - c)]
        rings.append([p + n * a + u * b for a, b in sec])
    # winding check: (ring dir) x (path dir) must point outward (along +n at the outer face)
    r0 = rings[0]
    rd = (r0[4] - r0[3])
    pd = T[0]
    nrm = rd.cross(pd)
    if nrm.dot(V(outs[0])) < 0:
        rings = [list(reversed(r)) for r in rings]
    return cage(rings, color=color, subsurf=subsurf, closed=True, closed_path=closed,
                cap_start=cap, cap_end=cap, name=name)


def band(center, axis, rx, ry=None, width=0.012, thick=0.006, color=(0.8, 0.8, 0.8), xdir=None,
         seg=16, bevel=0.3, subsurf=2, name="band"):
    """Closed strap around an axis (cuffs, boot bands, wrist straps). rx/ry = inner radii."""
    c, a = V(center), V(axis).normalized()
    ry = rx if ry is None else ry
    X = V(xdir) - a * V(xdir).dot(a) if xdir is not None else perp(a)
    X.normalize()
    Y = a.cross(X)
    pts, outs = [], []
    for i in range(seg):
        t = TAU * i / seg
        pts.append(c + X * (math.cos(t) * rx) + Y * (math.sin(t) * ry))
        outs.append((X * (math.cos(t) / rx) + Y * (math.sin(t) / ry)).normalized())
    return strip(pts, outs, width, thick, color=color, closed=True, bevel=bevel, subsurf=subsurf, name=name)


# --------------------------------------------------------------------------------------------
# Rig
# --------------------------------------------------------------------------------------------
class Rig:
    """Posed skeleton. Spine stations are measured as s (metres) above the hip-joint level along
    the (bent) spine. Pelvis rotation = yaw/tilt; the chest adds lean (forward +), twist (chest
    turns to the figure's LEFT +) and bend (side bend toward the figure's LEFT +), blended in
    over s in [0.04, 0.30]."""

    def __init__(self, hip=(0.0, 0.0, 0.45), yaw=0.0, tilt=0.0, lean=0.0, twist=0.0, bend=0.0,
                 shoulder=(0.135, 0.008, 0.265), hip_w=0.075, neck_s=0.335,
                 thigh=0.205, shin=0.185, upper=0.14, fore=0.135):
        self.H = V(hip)
        self.yaw, self.tilt, self.lean, self.twist, self.bend = yaw, tilt, lean, twist, bend
        self.sh = shoulder
        self.hip_w = hip_w
        self.neck_s = neck_s
        self.thigh, self.shin, self.upper, self.fore = thigh, shin, upper, fore
        self.legs, self.arms = {}, {}

    def R(self, s):
        w = smoothstep(0.04, 0.30, s)
        return (rot("Z", self.yaw + self.twist * w) @ rot("X", self.tilt + self.lean * w) @
                rot("Y", -self.bend * w))

    def p(self, s):
        if s <= 0:
            return self.H + self.R(0) @ V((0, 0, s))
        n = max(2, int(s / 0.01))
        ds = s / n
        p = self.H.copy()
        for k in range(n):
            p = p + self.R((k + 0.5) * ds) @ V((0, 0, ds))
        return p

    def world(self, s, x=0.0, y=0.0, z=0.0):
        return self.p(s) + self.R(s) @ V((x, y, z))

    def axes(self, s):
        R = self.R(s)
        return R @ V((1, 0, 0)), R @ V((0, 1, 0)), R @ V((0, 0, 1))

    def shoulder(self, side):
        x, y, s = self.sh
        return self.world(s, side * x, y)

    def hip(self, side):
        return self.world(0.0, side * self.hip_w, 0.0)

    def leg(self, side, ankle, pole=None):
        H = self.hip(side)
        A = V(ankle)
        if pole is None:
            pole = V((side * 0.25, -1.0, 0.0))
        K = ik2(H, A, self.thigh, self.shin, pole)
        self.legs[side] = (H, K, A)
        return H, K, A

    def arm(self, side, wrist, pole=None):
        S = self.shoulder(side)
        W = V(wrist)
        if pole is None:
            pole = V((side * 0.6, 0.6, -0.3))
        E = ik2(S, W, self.upper, self.fore, pole)
        self.arms[side] = (S, E, W)
        return S, E, W

    def head_matrix(self, yaw=0.0, pitch=0.0, roll=0.0, lift=0.03):
        """4x4 head frame: origin at the neck top (s = neck_s + lift), axes = chest axes rotated by
        yaw (+ looks to the figure's left), pitch (+ chin up), roll."""
        s = self.neck_s
        R = self.R(s) @ rot("Z", yaw) @ rot("X", pitch) @ rot("Y", -roll)
        o = self.p(s) + self.R(s) @ V((0, 0, lift))
        M = R.to_4x4()
        M.translation = o
        return M


# --------------------------------------------------------------------------------------------
# hands
# --------------------------------------------------------------------------------------------
HAND_POSES = {
    #          finger curls (deg) per joint,  spread (deg), thumb dir (F,T,N weights), thumb curl
    "fist":    ((80, 95, 65), 1.0, (0.45, 0.05, 0.95), 55),
    "claw":    ((28, 55, 45), 9.0, (0.55, 0.85, 0.35), 25),
    "open":    ((6, 10, 6), 7.0, (0.6, 0.85, 0.2), 6),
    "relaxed": ((24, 34, 22), 3.0, (0.6, 0.6, 0.45), 18),
    "point":   ((6, 8, 4), 2.0, (0.6, 0.5, 0.6), 30),
}
FINGER_LAT = [0.0195, 0.0066, -0.0066, -0.0192]          # along T (index nearest thumb)
FINGER_LEN = [(0.021, 0.015, 0.013), (0.023, 0.016, 0.014), (0.022, 0.015, 0.013), (0.018, 0.012, 0.011)]
FINGER_RAD = [0.0088, 0.0092, 0.0088, 0.0079]
KNUCKLE_F = 0.050
GRIP_A0 = -80.0


def hand_frame(side, fwd, palm):
    """Orthonormal (F, N, T): F fingers direction, N palm normal, T thumb side."""
    F = V(fwd).normalized()
    N = V(palm) - F * V(palm).dot(F)
    N.normalize()
    T = F.cross(N) if side < 0 else N.cross(F)
    return F, N, T


def grip_frame(side, axis, fwd_hint):
    """Frame for a fist closed around a rod along `axis` (thumb side toward +axis)."""
    T = V(axis).normalized()
    F = V(fwd_hint) - T * V(fwd_hint).dot(T)
    F.normalize()
    N = T.cross(F) if side < 0 else F.cross(T)
    return F, N, T


def grip_centre(rod_r=0.011, size=1.0):
    """(along F, along N) of the rod centre in a 'grip' fist, relative to the wrist."""
    R = rod_r + FINGER_RAD[1] * size
    a0 = math.radians(GRIP_A0)
    return KNUCKLE_F * size - R * math.cos(a0), 0.0015 * size - R * math.sin(a0)


def fist_wrist(side, grip_point, axis, fwd_hint, size=1.0, rod_r=0.011):
    """Wrist position + frame so that a 'grip' fist closes around grip_point / axis."""
    F, N, T = grip_frame(side, axis, fwd_hint)
    gf, gn = grip_centre(rod_r, size)
    W = V(grip_point) - F * gf - N * gn
    return W, F, N, T


def _finger_rings(pts, angs, d, ax, rads, seg):
    secs, backs = [], []
    for k, p in enumerate(pts):
        r = rads[k]
        secs.append(section(r * 2.1, r * 1.9, n=2.7, seg=seg, flat_front=0.3, flat_back=0.05))
        backs.append((Matrix.Rotation(math.radians(angs[k] - 90.0), 3, ax) @ d).normalized())
    return secs, backs


def finger(base, d, N, lens, curls, r, color, seg=8, sub=2, name="finger"):
    """One finger: straight phalanges bending toward +N by `curls` (deg) at each joint."""
    ax = d.cross(N).normalized()
    pts, angs = [base - d * (r * 0.9), base], [0.0, curls[0] * 0.5]
    p, ang = base, 0.0
    for j in range(3):
        ang += curls[j]
        cur = (Matrix.Rotation(math.radians(ang), 3, ax) @ d).normalized()
        pts.append(p + cur * (lens[j] * 0.5))
        angs.append(ang)
        p = p + cur * lens[j]
        pts.append(p)
        angs.append(ang + (curls[j + 1] * 0.5 if j < 2 else 0.0))
    rads = [r, r * 1.07, r * 0.97, r * 1.0, r * 0.93, r * 0.94, r * 0.9, r * 0.78]
    secs, backs = _finger_rings(pts, angs, d, ax, rads, seg)
    return sweep(pts, secs, back=backs, color=color, subsurf=sub, name=name), p


def hand(side, wrist, F, N, T, pose="grip", size=1.0, color=(0.3, 0.3, 0.3), seg=8, sub=2,
         rod_r=0.011, curls=None, spread=None, thumb=None, name="hand", palm_scale=(1.0, 1.0)):
    """Big vinyl hand. Returns list of Parts (palm + 4 fingers + thumb).
    side -1 right / +1 left; frame (F fingers, N palm normal, T thumb side) from hand_frame() or
    grip_frame(). pose 'grip' wraps the fingers around a rod of radius rod_r along T through
    grip_centre(); other poses use HAND_POSES (override with curls/spread/thumb)."""
    W = V(wrist)
    h = size
    parts = []
    # ---- palm: loft along F, back of hand = -N side, palm side flatter
    palm_keys = [(0.0, 0.040, 0.027), (0.012, 0.049, 0.030), (0.030, 0.057, 0.030),
                 (0.044, 0.059, 0.027), (0.054, 0.054, 0.022)]
    path, secs = [], []
    for t, w, d in palm_keys:
        path.append(W + F * (t * h))
        secs.append(section(w * h * palm_scale[0], d * h * palm_scale[1], n=3.2, seg=12,
                            flat_front=0.4, flat_back=0.15))
    parts.append(sweep(path, secs, back=-N, color=color, subsurf=2, name=name + "_palm"))
    # ---- fingers
    if pose == "grip":
        R = rod_r + FINGER_RAD[1] * h
        gf, gn = grip_centre(rod_r, h)
        G = W + F * gf + N * gn
    else:
        cp, sp, tdir, tcurl = HAND_POSES[pose]
        if curls is not None:
            cp = curls
        if spread is not None:
            sp = spread
        if thumb is not None:
            tdir, tcurl = thumb
    for i in range(4):
        lens = [l * h for l in FINGER_LEN[i]]
        r = FINGER_RAD[i] * h
        if pose == "grip":
            d = F
            Ri = rod_r + r
            # knuckle on the circle at GRIP_A0; joints = chords of the circle
            cps, a, prev = [], math.radians(GRIP_A0), 0.0
            for j in range(3):
                da = 2 * math.asin(min(0.99, lens[j] / (2 * Ri)))
                dirang = a + da * 0.5 + math.pi / 2      # chord direction angle (from F toward N)
                cps.append(math.degrees(dirang) - prev)
                prev = math.degrees(dirang)
                a += da
            # stagger: pinky / ring sit slightly lower on the rod
            base = W + F * (KNUCKLE_F * h - (0.003 * h if i == 3 else 0)) + T * (FINGER_LAT[i] * h) + N * (0.0015 * h)
            fp, tip = finger(base, d, N, lens, cps, r, color, seg, sub, name + "_finger")
        else:
            spr = math.radians(sp * (i - 1.4))
            d = (F * math.cos(spr) - T * math.sin(spr)).normalized()
            base = W + F * (KNUCKLE_F * h) + T * (FINGER_LAT[i] * h) + N * (0.0015 * h)
            cc = cp[i] if isinstance(cp[0], (list, tuple)) else cp
            fp, tip = finger(base, d, N, lens, cc, r, color, seg, sub, name + "_finger")
        parts.append(fp)
    # ---- thumb
    tb = W + F * (0.014 * h) + T * (0.020 * h) + N * (0.006 * h)
    rt = 0.0108 * h
    if pose == "grip":
        # over the rod, tip resting on the index finger's middle phalanx
        tip = G + N * (R * 0.95) + T * (0.012 * h) - F * (0.002 * h)
        mid = W + F * (0.034 * h) + T * (0.026 * h) + N * (0.030 * h)
        pts = [tb - (mid - tb).normalized() * 0.006 * h] + [bez(tb, mid, tip, t) for t in (0, 0.22, 0.45, 0.65, 0.82, 1.0)]
    else:
        td = (F * tdir[0] + T * tdir[1] + N * tdir[2]).normalized()
        ax = td.cross(N).normalized()
        t1 = tb + td * (0.022 * h)
        td2 = (Matrix.Rotation(math.radians(tcurl), 3, ax) @ td).normalized()
        t2 = t1 + td2 * (0.017 * h)
        td3 = (Matrix.Rotation(math.radians(tcurl * 0.7), 3, ax) @ td2).normalized()
        t3 = t2 + td3 * (0.013 * h)
        pts = [tb - td * 0.006 * h, tb, (tb + t1) * 0.5, t1, (t1 + t2) * 0.5, t2, (t2 + t3) * 0.5, t3]
    n = len(pts)
    rr = [rt * (1.18 - 0.4 * (k / (n - 1)) ** 1.5) for k in range(n)]
    secs = [section(rr[k] * 2.1, rr[k] * 1.85, n=2.6, seg=seg, flat_front=0.25) for k in range(n)]
    # thumb nail side faces away from the palm/fingers
    tback = []
    for k in range(n):
        tg = (pts[min(k + 1, n - 1)] - pts[max(k - 1, 0)]).normalized()
        bk = T.cross(tg) if side < 0 else tg.cross(T)
        bk = (bk * 0.6 + T * 0.4 - N * 0.3)
        tback.append(bk)
    parts.append(sweep(pts, secs, back=tback, color=color, subsurf=sub, name=name + "_thumb"))
    return parts


# --------------------------------------------------------------------------------------------
# boots
# --------------------------------------------------------------------------------------------
def boot(ankle, knee, toe_dir, color, sole_color, top=0.17, size=1.0, seg=16, cuff=0.0,
         shaft_r=(0.043, 0.046), top_flare=0.006, sole_h=0.024, crease_top=True, name="boot",
         extra_rings=None):
    """Single-surface boot cage. ankle = ankle joint (z ~ 0.07); knee gives the shin direction;
    toe_dir = horizontal foot forward. top = shaft height above ground (along the shin).
    shaft_r = (half-width, half-depth) of the shaft. Returns (upper, sole) Parts + info dict."""
    A, K = V(ankle), V(knee)
    F = V((toe_dir[0], toe_dir[1], 0)).normalized()
    Yb = -F                                  # plan 'back' axis (heel side)
    X = Yb.cross(UP).normalized()            # so that X x Yb = UP
    D = (K - A).normalized()                 # shin axis
    G = V((A.x, A.y, 0.0))
    k = size
    rings = []
    ring_ids = {}

    def plan_ring(w, d, shift, zf, zb, zfn=None):
        sec = section(w * k, d * k, n=2.3, seg=seg)
        r = []
        ys = [p[1] for p in sec]
        y0, y1 = min(ys), max(ys)
        for x, y in sec:
            yy = y + shift * k
            tt = (y - y0) / (y1 - y0 + 1e-9)     # 0 front .. 1 back
            z = zf + (zb - zf) * smoothstep(0.0, 1.0, tt) if zfn is None else zfn(tt)
            r.append(G + X * x + Yb * yy + UP * (z * k if zfn is None else z))
        return r

    # foot rings (plan: w, d, centre shift toward heel (+) / toe (-), z front, z back)
    rings.append(plan_ring(0.100, 0.180, -0.035, sole_h * 0.75 / k, sole_h * 0.75 / k)); ring_ids["welt"] = 0
    rings.append(plan_ring(0.102, 0.182, -0.035, 0.040, 0.040))
    rings.append(plan_ring(0.097, 0.172, -0.034, 0.060, 0.066))
    rings.append(plan_ring(0.090, 0.140, -0.022, 0.080, 0.082))
    rings.append(plan_ring(0.084, 0.104, -0.006, 0.102, 0.094))
    # shaft rings perpendicular to the shin
    Xs = X - D * X.dot(D)
    Xs.normalize()
    Ys = D.cross(Xs).normalized()            # Xs x Ys = D
    if Ys.dot(Yb) < 0:
        Ys = -Ys
        Xs = Ys.cross(D).normalized()
    h_ank = 0.115 * k
    zs = [h_ank, h_ank + (top * k - h_ank) * 0.35, h_ank + (top * k - h_ank) * 0.7, top * k]
    if extra_rings:
        zs = sorted(set(zs + list(extra_rings)))
    for zi, z in enumerate(zs):
        t = (z - A.z) / max(0.25, D.z)
        c = A + D * t
        fl = top_flare * k if zi == len(zs) - 1 else 0.0
        sec = section(2 * (shaft_r[0] * k + fl), 2 * (shaft_r[1] * k + fl), n=2.2, seg=seg)
        rings.append([c + Xs * x + Ys * y for x, y in sec])
    crs = [0]
    if crease_top:
        crs.append(len(rings) - 1)
    upper = cage(rings, color=color, subsurf=2, cap_start=True, cap_end=True, crease_rings=crs, name=name)
    # sole slab
    sec = section(0.106 * k, 0.188 * k, n=2.3, seg=seg)
    r0 = [G + X * x + Yb * (y - 0.035 * k) + UP * 0.0 for x, y in sec]
    r1 = [G + X * x + Yb * (y - 0.035 * k) + UP * (sole_h * k) for x, y in sec]
    sole = cage([r0, r1], color=sole_color, subsurf=2, crease_rings=(0, 1), name=name + "_sole")
    info = {"top": A + D * ((top * k - A.z) / max(0.25, D.z)), "D": D, "X": Xs, "Y": Ys, "F": F,
            "toe": G + F * (0.125 * k) + UP * (0.04 * k), "ground": G}
    return [upper, sole], info


# --------------------------------------------------------------------------------------------
# lightsaber with jagged unstable blade
# --------------------------------------------------------------------------------------------
def unstable_blade(start, direction, length, r=0.014, color="#ff2a1a", seed=1, n=24, jag=0.35,
                   core_mix=0.5, seg=8, tip=0.3, name="blade"):
    """Glowing blade tube whose radius flickers (crackling Kylo blade)."""
    d = V(direction).normalized()
    s = V(start)
    rnd = random.Random(seed)
    side = perp(d)
    oth = d.cross(side)
    pts, radii = [], []
    for i in range(n + 1):
        t = i / n
        p = s + d * (length * t)
        if 0 < i < n:
            p = p + side * (rnd.uniform(-1, 1) * r * 0.25) + oth * (rnd.uniform(-1, 1) * r * 0.25)
        pts.append(p)
        rr = r * (1.0 + jag * (rnd.random() * 2 - 1) * (0.6 if i % 2 else 1.0))
        if t > 0.92:
            rr *= 1 - (t - 0.92) / 0.08 * (1 - tip)
        radii.append(max(r * 0.3, rr))
    c = mix(hexc(color), (1, 1, 1), core_mix)
    return core.tube(pts, radii, seg=seg, color=c, glow=True, name=name)
