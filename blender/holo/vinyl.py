"""
holo.vinyl -- building blocks for premium "vinyl figure" characters (Disney Infinity 3.0 look).

Everything is cage-modelled (core.loft + creases + subsurf) so forms stay crisp and planar:
    ik2(a, c, l1, l2, pole)          2-bone IK -> (elbow/knee, end)
    sweep(path, widths, depths, ...)  loft rounded-box sections along a polyline (limbs, torso)
    weld(part, dist)                  merge duplicate vertices (poles of parametric sheets)
    Head(...)                         chiselled stylised head: jaw, cheekbones, brow ridge, sockets;
                                      .parts() adds nose, lips, ears, eyes (sclera/iris/pupil/lid), brows;
                                      .surface(t, th, out) gives points on the face for extra details
    hair_shell(head, hairline, ...)   thick sculpted hair mass with a crisp rim (solidified)
    lock(path, normals, widths, ...)  sculpted hair clump / strand with a sharp tip
    fist(center, axis, palm_dir, ...) chunky fist wrapped around a grip axis (+ thumb, knuckles)
    open_hand(wrist, fingers_dir, palm_normal, ...)  splayed / claw hand
    boot(ankle, knee, toe_dir, ...)   banded boot: shaft, straps, cuff, toe box, thick sole
    flap(top_pts, dirs, lengths, ...) solidified cloth panel with a crisp angular hem
Coordinates follow core: 1 unit = 1 square, z up, figure faces -Y, figure's RIGHT = -X.
"""
import math
import bmesh
from mathutils import Vector, Matrix, Euler
from .core import (V, hexc, mix, scale_c, superellipse, ring, loft, crease, subsurf, solidify,
                   sphere, tube, box, from_data, Part, bezier_pts)

TAU = math.tau


def _spow(x, e):
    return math.copysign(abs(x) ** e, x)


def _interp(table, t):
    """Piecewise-linear lookup in [(t, value), ...] sorted by t."""
    if t <= table[0][0]:
        return table[0][1]
    for (t0, v0), (t1, v1) in zip(table, table[1:]):
        if t <= t1:
            k = (t - t0) / (t1 - t0)
            k = k * k * (3 - 2 * k)
            return v0 + (v1 - v0) * k
    return table[-1][1]


def _bump(x, c, w):
    d = (x - c) / w
    return math.exp(-d * d)


def _abump(th, c, w):
    d = math.atan2(math.sin(th - c), math.cos(th - c)) / w
    return math.exp(-d * d)


# ---------------------------------------------------------------------------------------------
def ik2(a, c, l1, l2, pole):
    """Two-bone IK. a = root, c = target, pole = direction the middle joint bends toward."""
    a, c = V(a), V(c)
    d = c - a
    L = min(max(d.length, 1e-5), (l1 + l2) * 0.999)
    dn = d.normalized()
    x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(0.0, l1 * l1 - x * x))
    pv = V(pole) - dn * V(pole).dot(dn)
    pv = pv.normalized() if pv.length > 1e-6 else V((0, -1, 0))
    return a + dn * x + pv * h, a + dn * L


def sweep(path, widths, depths, n=2.6, seg=12, back=(0, 1, 0), flat_front=0.0, color=(0.8, 0.8, 0.8),
          subsurf_levels=2, crease_rings=(), crease=1.0, caps=(True, True), name="sweep", glow=False):
    """Loft rounded-box sections along `path`. widths/depths/n/back may be scalars or per-point lists.
    The section's y axis points toward `back` (so flat_front flattens the -back side)."""
    pts = [V(p) for p in path]
    m = len(pts)
    def per(x, i):
        return x[i] if isinstance(x, (list, tuple)) and not (len(x) == 3 and isinstance(x[0], (int, float)) and m != 3 and x is back) else x
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == m - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
        t.normalize()
        bk = V(back[i]) if (isinstance(back, list) and len(back) == m and not isinstance(back[0], (int, float))) else V(back)
        Y = bk - t * bk.dot(t)
        if Y.length < 1e-4:
            Y = V((0, 0, 1)) - t * t.z
        Y.normalize()
        X = Y.cross(t).normalized()
        w = widths[i] if isinstance(widths, (list, tuple)) else widths
        d = depths[i] if isinstance(depths, (list, tuple)) else depths
        nn = n[i] if isinstance(n, (list, tuple)) else n
        ff = flat_front[i] if isinstance(flat_front, (list, tuple)) else flat_front
        rings.append(ring(p, superellipse(w, d, nn, seg, flat_front=ff), X, Y))
    return loft(rings, color=color, glow=glow, subsurf=subsurf_levels, cap_start=caps[0], cap_end=caps[1],
                crease_rings=crease_rings, crease=crease, name=name)


def weld(part, dist=1e-5):
    me = part.obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(me)
    bm.free()
    return part


def place(part, origin, mat3):
    """Bake a local-space part into world space using origin + 3x3 rotation."""
    M = mat3.to_4x4()
    M.translation = V(origin)
    part.obj.matrix_basis = M @ part.obj.matrix_basis
    return part


# ---------------------------------------------------------------------------------------------
class Head:
    """Chiselled stylised head. Local frame: origin at head centre (ear level), +z up, -y front,
    +x = figure's LEFT. `t` = normalised height (-1 chin bottom .. +1 crown), `th` = angle around
    the head (0 = front, +90 = figure's left, 180 = back).

    Shape knobs (1.0 = default heroic male): jaw (width of jaw angle), chin (forward/down chin),
    cheek (cheekbone prominence), brow (brow-ridge overhang), width, depth, female (softer, smaller
    jaw, bigger eyes)."""

    def __init__(self, center, yaw=0.0, pitch=0.0, roll=0.0, size=1.0, skin=hexc("#e2a983"),
                 jaw=1.0, chin=1.0, cheek=1.0, brow=1.0, width=1.0, depth=1.0, female=False):
        self.c = V(center)
        self.R = Euler((math.radians(pitch), math.radians(roll), math.radians(yaw)), "XYZ").to_matrix()
        self.s = size
        self.H = 0.088 * size
        self.skin = skin
        self.k = dict(jaw=jaw, chin=chin, cheek=cheek, brow=brow, width=width, depth=depth)
        self.female = female
        fj = 0.82 if female else 1.0
        self.W = [(-1.0, 0.020 * fj), (-0.86, 0.034 * fj), (-0.62, 0.050 * fj * jaw), (-0.38, 0.056), (-0.12, 0.060),
                  (0.12, 0.062), (0.38, 0.061), (0.62, 0.056), (0.84, 0.042), (0.97, 0.018), (1.0, 0.004)]
        self.DF = [(-1.0, 0.040 * chin), (-0.86, 0.056 * chin), (-0.62, 0.058), (-0.38, 0.063), (-0.12, 0.067),
                   (0.12, 0.068), (0.38, 0.068), (0.62, 0.062), (0.84, 0.048), (0.97, 0.022), (1.0, 0.004)]
        self.DB = [(-1.0, -0.004), (-0.86, 0.012), (-0.62, 0.036), (-0.38, 0.060), (-0.12, 0.074),
                   (0.12, 0.080), (0.38, 0.082), (0.62, 0.076), (0.84, 0.060), (0.97, 0.030), (1.0, 0.004)]

    # -- analytic surface (local, unscaled by size except through tables) --
    def local(self, t, th, out=0.0):
        k = self.k
        W = _interp(self.W, t) * k["width"]
        DF = _interp(self.DF, t) * k["depth"]
        DB = _interp(self.DB, t) * k["depth"]
        n = _interp([(-1.0, 2.0), (-0.6, 2.3), (0.0, 2.7), (0.6, 2.5), (1.0, 2.2)], t)
        s, c = math.sin(th), math.cos(th)
        x = W * _spow(s, 2 / n)
        y = -(DF if c > 0 else DB) * _spow(c, 2 / n)
        # chin taper: narrow the front of the lower face into a squared chin
        taper = _interp([(-1.0, 0.45), (-0.8, 0.32), (-0.55, 0.12), (-0.35, 0.0)], t)
        x *= 1 - taper * max(0.0, c) ** 1.5
        r = math.hypot(x, y)
        ux, uy = (x / r, y / r) if r > 1e-9 else (0.0, -1.0)
        push = 0.0
        push += 0.0075 * k["cheek"] * _bump(t, -0.08, 0.17) * (_abump(th, math.radians(52), 0.38) + _abump(th, -math.radians(52), 0.38))
        push -= 0.0065 * _bump(t, 0.10, 0.11) * (_abump(th, math.radians(25), 0.22) + _abump(th, -math.radians(25), 0.22))
        push += 0.0060 * k["jaw"] * _bump(t, -0.56, 0.13) * (_abump(th, math.radians(78), 0.3) + _abump(th, -math.radians(78), 0.3)) * (0.6 if self.female else 1.0)
        push -= 0.0028 * _bump(t, -0.42, 0.09) * _abump(th, 0, 0.45)
        x += ux * (push + out)
        y += uy * (push + out)
        # brow ridge overhang (forward), strongest at the centre-sides
        y -= 0.0068 * k["brow"] * _bump(t, 0.30, 0.085) * max(0.0, c) ** 0.6 * (0.55 if self.female else 1.0)
        return V((x * self.s / 1.0, y * self.s, t * self.H))

    def world(self, p):
        return self.c + self.R @ V(p)

    def surface(self, t, th, out=0.0):
        return self.world(self.local(t, th, out))

    def normal(self, t, th):
        e = 1e-3
        p = self.local(t, th)
        a = self.local(t, th + e) - p
        b = self.local(t + e, th) - p
        n = b.cross(a)
        if n.dot(V((math.sin(th), -math.cos(th), 0.0))) < 0:
            n = -n
        return (self.R @ n).normalized()

    def cage(self):
        T = [-1.0, -0.93, -0.82, -0.68, -0.54, -0.40, -0.26, -0.12, 0.0, 0.12, 0.24, 0.34, 0.46,
             0.60, 0.74, 0.86, 0.95]
        cols = 24
        rings = []
        for t in T:
            rings.append([self.world(self.local(t, TAU * j / cols)) for j in range(cols)])
        part = loft(rings, color=self.skin, subsurf=2, cap_start=True, cap_end=True, name="head")
        # crisp jaw line along the sides + soft brow edge
        hz = self.H
        jz = -0.62 * hz
        c, R = self.c, self.R
        Ri = R.transposed()

        def jaw_edge(a, b):
            la, lb = Ri @ (a - c), Ri @ (b - c)
            return abs(la.z - jz) < 0.03 * hz * 4 and abs(lb.z - jz) < 0.03 * hz * 4 and abs(la.x) > 0.022 and abs(lb.x) > 0.022 and la.y < 0.03
        crease(part, jaw_edge, 0.55)
        return part

    def parts(self, eye_color=hexc("#3e74c4"), brow_color=hexc("#4a2e1c"), lip=hexc("#b06a5a"),
              scowl=1.0, eye_t=0.10, eye_th=25.0, eye_size=1.0, brow_lift=0.0, mouth="stern", ears=True,
              lash=hexc("#2a1a14")):
        P = [self.cage()]
        s = self.s
        # nose: bridge -> tip -> underside
        tn = [(0.22, 0.003, 0.010, 0.007), (0.06, 0.010, 0.012, 0.010), (-0.08, 0.019, 0.016, 0.014),
              (-0.19, 0.026, 0.021, 0.018), (-0.25, 0.013, 0.018, 0.010)]
        path = [self.surface(t, 0.0, -0.002) + self.R @ V((0, -o * s, 0)) for (t, o, w, d) in tn]
        P.append(sweep(path, [w * s for (_, _, w, _) in tn], [d * s for (*_, d) in tn], n=2.4, seg=10,
                       back=self.R @ V((0, 1, 0)), color=scale_c(self.skin, 0.98), name="nose"))
        # nostril wings
        for sg in (-1, 1):
            p = self.surface(-0.21, sg * math.radians(14), 0.004)
            P.append(sphere(0.0075 * s, seg=12, rings=8, color=self.skin, sx=0.9, sy=0.7, sz=0.75).at(p))
        # mouth: lip line + lower lip
        mw = 0.021 if mouth != "smirk" else 0.022
        pts = []
        for i in range(7):
            u = (i / 6) * 2 - 1
            th = u * math.radians(30) * (mw / 0.021)
            dz = 0.0
            if mouth == "stern":
                dz = -abs(u) ** 2 * 0.06
            elif mouth == "smirk":
                dz = (u * 0.08 + abs(u) ** 2 * 0.02) if u > 0 else -abs(u) ** 2 * 0.03
            elif mouth == "snarl":
                dz = abs(u) ** 2 * 0.05
            pts.append(self.surface(-0.47 + dz, th, 0.0025))
        P.append(tube(pts, [0.0012 * s, 0.0017 * s, 0.0019 * s, 0.002 * s, 0.0019 * s, 0.0017 * s, 0.0012 * s], seg=6,
                      color=scale_c(lip, 0.55), name="lipline"))
        P.append(sphere(0.012 * s, seg=14, rings=8, color=lip, sx=1.25, sy=0.42, sz=0.42).at(self.surface(-0.56, 0, 0.001)))
        # ears
        if ears:
            for sg in (-1, 1):
                p = self.surface(0.02, sg * math.radians(92), -0.002)
                e = sphere(0.022 * s, seg=14, rings=10, color=scale_c(self.skin, 0.96), sx=0.34, sy=0.62, sz=1.0)
                e.at(p).rot(0, sg * 12, math.degrees(math.atan2(0, 1)) + sg * 8)
                P.append(e)
        # eyes
        self.eyes = {}
        for sg in (-1, 1):
            th = sg * math.radians(eye_th)
            ctr = self.surface(eye_t, th, -0.0045)
            nrm = self.normal(eye_t, th)
            nrm = (nrm + self.R @ V((0, -1, 0)) * 0.6).normalized()
            yaw = math.atan2(nrm.x, -nrm.y)
            Rz = Matrix.Rotation(yaw, 3, "Z")
            Rx = Matrix.Rotation(math.radians(-6), 3, "X")
            M = self.R @ Rz @ Rx if False else Rz @ Rx
            es = eye_size * (1.15 if self.female else 1.0) * s
            sc = sphere(0.0165 * es, seg=20, rings=12, color=hexc("#f3efe6"), sx=1.0, sy=0.42, sz=0.62)
            sc.obj.matrix_basis = (Matrix.Translation(ctr) @ M.to_4x4()) @ sc.obj.matrix_basis
            P.append(sc)
            front = M @ V((0, -1, 0))
            side = M @ V((1, 0, 0))
            iris_c = ctr + front * 0.0052 * es + side * (-sg * 0.0012 * es)
            ir = sphere(0.0078 * es, seg=16, rings=10, color=eye_color, sx=1.0, sy=0.32, sz=1.0)
            ir.obj.matrix_basis = (Matrix.Translation(iris_c) @ M.to_4x4()) @ ir.obj.matrix_basis
            P.append(ir)
            pu = sphere(0.0039 * es, seg=12, rings=8, color=hexc("#111214"), sx=1.0, sy=0.3, sz=1.0)
            pu.obj.matrix_basis = (Matrix.Translation(iris_c + front * 0.0016 * es) @ M.to_4x4()) @ pu.obj.matrix_basis
            P.append(pu)
            hl = sphere(0.0016 * es, seg=8, rings=6, color=(1, 1, 1))
            hl.at(iris_c + front * 0.0026 * es + side * (0.0028 * es) + V((0, 0, 0.0028 * es)))
            P.append(hl)
            # upper lid / lash line: thick, angled down toward the nose when scowling
            lid = []
            for i in range(7):
                u = i / 6  # 0 inner corner .. 1 outer corner
                xx = (-sg) * (0.5 - u) * 0.036 * es * -1
                xx = sg * (u - 0.5) * 0.036 * es
                zz = (0.0085 * es) * math.sin(math.pi * (0.15 + 0.7 * u)) - scowl * 0.004 * es * (1 - u) + 0.0012 * es
                lid.append(ctr + M @ V((xx, -0.0062 * es * math.sin(math.pi * u) - 0.001, zz)))
            P.append(tube(lid, [0.0016 * s, 0.0026 * s, 0.003 * s, 0.003 * s, 0.0028 * s, 0.0024 * s, 0.0012 * s], seg=6,
                          color=lash, flat=(1.0, 0.7), name="lid"))
            # skin lid fold above the lash line
            fold = [ctr + M @ V((sg * (u - 0.5) * 0.034 * es, -0.004 * es * math.sin(math.pi * u), 0.0115 * es * math.sin(math.pi * (0.1 + 0.8 * u)) - scowl * 0.0035 * es * (1 - u) + 0.004 * es)) for u in [i / 5 for i in range(6)]]
            P.append(tube(fold, [0.001 * s, 0.0028 * s, 0.0032 * s, 0.0032 * s, 0.0026 * s, 0.001 * s], seg=6, color=scale_c(self.skin, 0.95), name="lidfold"))
            # lower lid line (subtle)
            low = [ctr + M @ V((sg * (u - 0.5) * 0.03 * es, -0.004 * es * math.sin(math.pi * u), -0.0075 * es * math.sin(math.pi * u) - 0.001 * es)) for u in [i / 5 for i in range(6)]]
            P.append(tube(low, 0.0009 * s, seg=5, color=scale_c(self.skin, 0.8), name="lowlid"))
            # brow: chunky angled slab
            bpts = []
            for i in range(6):
                u = i / 5
                th_b = sg * math.radians(eye_th * (0.35 + 1.25 * u))
                t_b = 0.30 + brow_lift + (u - 0.3) * 0.14 * (1 if scowl < 0.5 else 0.7) - scowl * 0.07 * (1 - u) ** 1.5
                bpts.append(self.surface(t_b, th_b, 0.0035))
            P.append(tube(bpts, [0.0035 * s, 0.0048 * s, 0.0050 * s, 0.0046 * s, 0.0036 * s, 0.0016 * s], seg=8,
                          color=brow_color, flat=(1.0, 0.55), name="brow"))
            self.eyes[sg] = ctr
        return P


def hair_shell(head, hairline, color, thick=0.008, bulk=None, rows=9, cols=32, out=0.004):
    """Solid sculpted hair mass hugging the skull, with a crisp thick rim at the hairline.
    hairline(th) -> t where the hair starts at angle th (e.g. 0.62 at the forehead, -0.55 at the nape).
    bulk(th, s) -> extra outward volume (s = 0 at hairline .. 1 at crown)."""
    bulk = bulk or (lambda th, s: 0.010 * math.sin(math.pi * min(1.0, s * 1.3)) + 0.004)

    def fn(u, v):
        th = TAU * u
        t0 = hairline(th)
        t = t0 + (0.995 - t0) * (v ** 0.9)
        return head.surface(t, th, out + bulk(th, v) * head.s)
    rings = []
    for i in range(rows + 1):
        v = i / rows
        rings.append([fn(j / cols, v) for j in range(cols)])
    part = loft(rings[:-1] + [rings[-1]], color=color, subsurf=0, cap_start=False, cap_end=True, name="hair")
    weld(part, 1e-6)
    solidify(part, thick * head.s, offset=-1.0)
    subsurf(part, 2)
    return part


def lock(path, normals, widths, color, thick=0.45, seg=8, subsurf_levels=1, name="lock"):
    """Hair clump: flattened section (width x width*thick) whose thin axis follows `normals`
    (usually the skull normal), tapering to a sharp tip at the end of `path`."""
    pts = [V(p) for p in path]
    m = len(pts)
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]).normalized()
        nrm = V(normals[i] if isinstance(normals, list) else normals)
        Y = (nrm - t * nrm.dot(t)).normalized()
        X = Y.cross(t).normalized()
        w = widths[i]
        sec = superellipse(w, w * thick, 2.2, seg)
        rings.append(ring(p, sec, X, Y))
    # sharp tip: final ring collapsed to a point via a cap fan
    part = loft(rings, color=color, subsurf=subsurf_levels, cap_start=True, cap_end=True, name=name)
    return part


def fist(center, axis, palm_dir, size=1.0, color=hexc("#e2a983"), glove=None, thumb_over=True):
    """Chunky fist wrapped around a grip along `axis` (e.g. a saber hilt). palm_dir points from the
    grip toward the back of the hand (knuckles face the opposite way of the palm)."""
    c = V(center)
    a = V(axis).normalized()
    b = V(palm_dir) - a * V(palm_dir).dot(a)
    b.normalize()
    side = a.cross(b).normalized()
    col = glove or color
    s = size
    # main block wraps the grip: rings along the grip axis
    rings = []
    for k, (off, w, d) in enumerate([(-0.034, 0.042, 0.050), (-0.026, 0.054, 0.060), (0.0, 0.058, 0.064),
                                      (0.024, 0.056, 0.062), (0.031, 0.046, 0.052)]):
        sec = superellipse(w * s, d * s, 3.2, 12)
        rings.append(ring(c + a * off * s + b * 0.008 * s, sec, side, b))
    blk = loft(rings, color=col, subsurf=2, crease_rings=(1, 3), crease=0.35, name="fist")
    parts = [blk]
    # knuckle ridge (four bumps across the front)
    for i in range(4):
        u = (i - 1.5) / 1.5
        p = c + a * (u * 0.019 * s) - b * 0.026 * s + side * 0.024 * s
        parts.append(sphere(0.0105 * s, seg=10, rings=8, color=col, sx=1.0, sy=1.0, sz=0.8).at(p))
    # thumb over the top of the fingers
    if thumb_over:
        t0 = c + a * 0.03 * s + b * 0.022 * s - side * 0.01 * s
        t1 = c + a * 0.04 * s - b * 0.006 * s - side * 0.026 * s
        t2 = c + a * 0.038 * s - b * 0.022 * s - side * 0.018 * s
        parts.append(sweep([t0, t1, t2], [0.022 * s, 0.019 * s, 0.016 * s], [0.018 * s, 0.016 * s, 0.014 * s], n=2.4, seg=10,
                           back=b, color=col, name="thumb"))
    return parts


def open_hand(wrist, fingers_dir, palm_normal, size=1.0, color=hexc("#e2a983"), curl=0.5, spread=0.35, claw=0.0):
    """Big stylised open hand. fingers_dir: from wrist toward fingertips; palm_normal: out of the palm."""
    w = V(wrist)
    f = V(fingers_dir).normalized()
    n = V(palm_normal) - f * V(palm_normal).dot(f)
    n.normalize()
    side = f.cross(n).normalized()
    s = size
    parts = []
    palm_c = w + f * 0.03 * s
    parts.append(sweep([w + f * 0.0, palm_c, w + f * 0.055 * s], [0.046 * s, 0.058 * s, 0.056 * s],
                       [0.024 * s, 0.026 * s, 0.022 * s], n=3.0, seg=12, back=-n, color=color, name="palm"))
    for i in range(4):
        u = (i - 1.5) / 1.5
        base = w + f * 0.058 * s + side * (u * 0.02 * s)
        d = (f + side * u * spread * 0.5).normalized()
        lens = [0.024, 0.02, 0.016]
        lens = [l * s * (1.0 - abs(u) * 0.12) for l in lens]
        pts = [base]
        dd = d
        for j, L in enumerate(lens):
            ang = (curl * 0.6 + claw * 0.5) * (1 + j * 0.3)
            dd = (dd * math.cos(ang) - n * math.sin(ang) * 0.9).normalized()
            pts.append(pts[-1] + dd * L)
        parts.append(sweep(pts, [0.0135 * s, 0.0125 * s, 0.0115 * s, 0.0095 * s],
                           [0.012 * s, 0.011 * s, 0.010 * s, 0.008 * s], n=2.3, seg=8, back=-n, color=color, name="finger"))
    tb = w + f * 0.022 * s - side * 0.026 * s
    td = (f * 0.6 - side * 0.8 + n * 0.2).normalized()
    t1 = tb + td * 0.022 * s
    t2 = t1 + (td + f * 0.4 - n * curl * 0.5).normalized() * 0.018 * s
    parts.append(sweep([tb, t1, t2], [0.017 * s, 0.015 * s, 0.012 * s], [0.014 * s, 0.013 * s, 0.010 * s], n=2.3, seg=8,
                       back=-n, color=color, name="thumb"))
    return parts


def boot(ankle, knee, toe_dir, color=hexc("#262427"), height=0.2, straps=(0.35, 0.7), size=1.0,
         sole=hexc("#1b1a1c"), strap_color=None, cuff=True):
    """Chunky boot: shaft from the ankle up toward the knee, banded straps, cuff, toe box, thick sole."""
    a, k = V(ankle), V(knee)
    up = (k - a).normalized()
    s = size
    td = V(toe_dir)
    td = (td - up * td.dot(up)).normalized() if abs(td.dot(up)) < 0.99 else V((0, -1, 0))
    top = a + up * height * s
    parts = []
    path = [a + up * (-0.02 * s), a + up * 0.05 * s, a + up * (height * 0.55) * s, top]
    parts.append(sweep(path, [0.072 * s, 0.07 * s, 0.075 * s, 0.084 * s], [0.08 * s, 0.075 * s, 0.078 * s, 0.088 * s],
                       n=3.0, seg=14, back=-td, color=color, crease_rings=(3,), crease=0.8, name="bootshaft"))
    sc = strap_color or scale_c(color, 0.8)
    for f in straps:
        c = a + up * (height * f) * s
        rings = [ring(c + up * dz * s, superellipse(0.082 * s, 0.09 * s, 3.4, 14), td.cross(up).normalized() * -1 if False else up.cross(-td).normalized(), -td) for dz in (-0.012, -0.008, 0.008, 0.012)]
        rings[0] = ring(c - up * 0.012 * s, superellipse(0.074 * s, 0.082 * s, 3.4, 14), up.cross(-td).normalized(), -td)
        rings[3] = ring(c + up * 0.012 * s, superellipse(0.074 * s, 0.082 * s, 3.4, 14), up.cross(-td).normalized(), -td)
        parts.append(loft(rings, color=sc, subsurf=2, crease_rings=(1, 2), crease=0.9, name="strap"))
    if cuff:
        c = top
        rr = [ring(c + up * dz * s, superellipse(w * s, d * s, 3.0, 14), up.cross(-td).normalized(), -td)
              for dz, w, d in ((-0.02, 0.08, 0.086), (-0.012, 0.092, 0.1), (0.008, 0.094, 0.102), (0.012, 0.086, 0.094))]
        parts.append(loft(rr, color=scale_c(color, 1.08), subsurf=2, crease_rings=(1, 2), crease=0.8, name="cuff"))
    # foot / toe box
    heel = a - td * 0.03 * s + V((0, 0, -a.z + 0.03 * s))
    toe = a + td * 0.095 * s + V((0, 0, -a.z + 0.028 * s))
    mid = a + td * 0.035 * s + V((0, 0, -a.z + 0.045 * s))
    parts.append(sweep([heel, a + V((0, 0, -a.z + 0.05 * s)), mid, toe], [0.07 * s, 0.074 * s, 0.078 * s, 0.07 * s],
                       [0.05 * s, 0.07 * s, 0.056 * s, 0.04 * s], n=3.2, seg=14, back=V((0, 0, 1)), color=color, name="foot"))
    # thick sole
    sole_pts = [heel - td * 0.012 * s, toe + td * 0.016 * s]
    sp = [V((p.x, p.y, 0.012 * s)) for p in sole_pts]
    sp = [sp[0], sp[0].lerp(sp[1], 0.5), sp[1]]
    parts.append(sweep(sp, [0.08 * s, 0.084 * s, 0.076 * s], [0.026 * s, 0.026 * s, 0.026 * s], n=3.6, seg=14,
                       back=V((0, 0, 1)), color=sole, crease_rings=(0, 2), crease=0.6, name="sole"))
    return parts


def flap(tops, dirs, lengths, color, thick=0.012, flare=None, rows=4, name="flap", hem_crease=True):
    """Cloth panel hanging from a top edge. tops: points along the top edge (left->right);
    dirs: hang direction per top point; lengths: panel length per top point (shape the hem);
    flare: outward offset per top point at the hem. Solidified with crisp rims + subsurf 2."""
    n = len(tops)
    flare = flare or [V((0, 0, 0))] * n
    rows_pts = []
    for i in range(rows + 1):
        v = i / rows
        rows_pts.append([V(tops[j]) + V(dirs[j]).normalized() * lengths[j] * v + V(flare[j]) * (v ** 1.4) for j in range(n)])
    verts, faces = [], []
    for r in rows_pts:
        verts.extend(r)
    for i in range(rows):
        for j in range(n - 1):
            faces.append((i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1))
    p = from_data(name, verts, faces, color)
    solidify(p, thick, offset=0.0)
    subsurf(p, 2)
    return p
