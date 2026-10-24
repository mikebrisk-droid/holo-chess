"""
holo.humanoid -- parametric stylised humanoid figures (Disney Infinity 3.0 vinyl-figure look).

A `Figure` is a posed skeleton (2-bone IK for arms & legs, a bendable spine, a free head) plus
builders that turn it into Parts: torso / neck / arms / hands / legs / boots (`body()`), the
head with a stylised face (`head()`), sculpted hair (`hair()`), and a clothing kit (belt,
robe/skirt/gown, cape, hood, collar, vest/jacket/armour patches, holster, cuffs ...).
Everything is plain `holo.core` Parts, so you can mix in your own geometry freely.

Coordinates (same as core): 1 unit = 1 chess square, feet on z = 0, the figure FACES -Y.
The figure's RIGHT side is -X, its LEFT side is +X ("r" / "l" in every argument name; side
sign s = -1 for right, +1 for left). Angles are degrees.

Quick start
-----------
    from holo.core import *
    from holo import humanoid as H

    META = {"id": "hero", "name": "Hero", "side": "light", "kind": "character", "piece": "p"}

    def build():
        fig = H.Figure("hero")                     # build preset: hero | female | slim | bulky
        fig.pose(crouch=0.04, lean=6, twist=-15, head=(10, 0, 0),
                 foot_r=(-0.13, -0.08), foot_l=(0.12, 0.09),           # ankle ground (x, y)
                 hand_r=(-0.06, -0.20, 0.42), grip_r=(0.25, -0.5, 0.8),  # fist centre + hilt axis
                 hand_l=(0.02, -0.17, 0.40), grip_l=(0.25, -0.5, 0.8),
                 shape_r="fist", shape_l="fist")
        parts = fig.body(skin=H.SKIN["fair"], shirt=hexc("#e9e5dc"), pants=hexc("#d8d0bf"),
                         boots=hexc("#5a3a24"), boot_height=0.1)
        parts += fig.head(eyes="blue")              # head, eyes, brows, nose, mouth, ears
        parts += fig.hair("swept", hexc("#c0955a"))
        parts += H.belt(fig, hexc("#4a3222"), buckle=hexc("#b9bcc2"))
        g = fig.grip("r")                          # Grip(pos, axis, frame) after IK
        parts += lightsaber(g.pos, g.axis, blade_color="#4aa8ff", r=0.013)
        return parts

Pose cheatsheet (all optional, see Figure.pose):
    crouch / pelvis=(dx,dy,dz) / hip_yaw   -- hip centre placement & pelvis yaw
    lean (fwd +), twist (chest turns to figure's left +), bend (lean to figure's left +)
    head=(yaw, pitch, roll) (yaw + = look to figure's left, pitch + = chin up) or look_at=point
    hand_x=point, grip_x=axis | palm_x=normal, elbow_x=pole dir, shape_x="fist|relaxed|open|
           flat|claw|point|grip"   (x = r or l)
    foot_x=(x, y[, lift]), toe_x=outward deg, knee_x=pole dir

Anchors after posing (fig.anchors[name] or helpers):
    fig.grip("r")  -> Grip(pos, axis, frame)   fist centre & held-object axis (thumb side)
    fig.hand("l")  -> Frame at the wrist: x = thumb/grip axis, y = palm normal, z = fingers
    fig.anchors: "head" (Frame at neck pivot, head-local axes), "head_top", "face",
                 "chest", "back", "pelvis", "belt_front", "hip_r", "hip_l", "shoulder_r",
                 "shoulder_l", "foot_r", "foot_l", "neck"
    Surface anchors (chest/back/hips/...) are `Anchor(pos, normal, up)`; `.frame()` gives a Frame.

Custom paint: every body region calls an optional hook `paint(info, colour) -> colour | None`
(`fig.body(paint={"torso": fn, "arm": fn, "leg": fn})`). `info` (a `Where`) carries the
world position p / normal n plus body-relative coordinates:
    torso: info.dz (height above hip joint along the spine), info.x/info.y (chest-local, +x
           = figure's left, +y = back), info.theta (0 front, +90 figure's left, 180 back)
    limbs: info.s (0 root .. 1 wrist/ankle), info.out (+1 = outer side .. -1 inner),
           info.front (+1 = front .. -1 back), info.side (+1 left / -1 right)
Example: Han's trouser stripes  ->  paint={"leg": lambda w, c: RED if w.out > 0.9 else None}

Hair / helmets: fig.hair(style) with styles "swept", "short", "buzz", "messy", "buns",
"long", "ponytail", "bob", "bald"; or build your own geometry in head space with
fig.head_point(theta, h, off) (surface point/normal on the head, h = 0 chin .. 1 crown)
and fig.anchors["head"].place(part) / fig.head_shell(...) for helmets & hoods.
"""
import math
import bisect
from mathutils import Vector, Matrix
from . import core
from .core import hexc, mix, scale_c, smoothstep, from_data, Part

V = Vector
TAU = 2.0 * math.pi

# --------------------------------------------------------------------------------------------
# Palettes
# --------------------------------------------------------------------------------------------
SKIN = {
    "fair": hexc("#f2c9a6"), "light": hexc("#e8b48c"), "tan": hexc("#cf9a6c"),
    "olive": hexc("#b98a5e"), "brown": hexc("#8e5c3c"), "dark": hexc("#62402c"),
}
HAIR = {
    "blond": hexc("#d4ad6a"), "sandy": hexc("#b98b52"), "brown": hexc("#6b4a2e"),
    "dark_brown": hexc("#3f2b1d"), "black": hexc("#2a2624"), "auburn": hexc("#8a4a2c"),
    "grey": hexc("#a8a6a2"), "white": hexc("#e6e4df"),
}
EYES = {"blue": hexc("#3f7fc8"), "brown": hexc("#5a3a22"), "green": hexc("#4f8a4a"),
        "grey": hexc("#7c8a96"), "hazel": hexc("#7a6236"), "yellow": hexc("#d9b030")}
WHITE = hexc("#f4f2ee")
PUPIL = hexc("#26282c")
LIP = hexc("#a5605a")
SILVER = hexc("#b9bdc4")


def _col(c):
    """Accept '#rrggbb' strings or linear tuples / callables."""
    if isinstance(c, str):
        return hexc(c)
    return c


# --------------------------------------------------------------------------------------------
# Small maths
# --------------------------------------------------------------------------------------------
def _clamp(x, a, b):
    return a if x < a else b if x > b else x


def _rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def _perp(v):
    a = V((1, 0, 0)) if abs(v.x) < 0.9 else V((0, 1, 0))
    return v.cross(a).normalized()


def _spow(x, e):
    return math.copysign(abs(x) ** e, x)


def _gauss(x, w):
    return math.exp(-(x / w) ** 2)


def _angdiff(a, b):
    """Smallest signed difference a-b in degrees."""
    return (a - b + 180.0) % 360.0 - 180.0


class Keys:
    """Monotone cubic interpolation of key rows [(x, v0, v1, ...), ...] (x ascending).
    keys(x) -> tuple of values (or a float when each row has a single value)."""

    def __init__(self, rows):
        rows = sorted(rows, key=lambda r: r[0])
        self.x = [r[0] for r in rows]
        self.v = [list(r[1:]) for r in rows]
        self.nc = len(self.v[0])
        n = len(self.x)
        self.m = []
        for k in range(n):
            ms = []
            for c in range(self.nc):
                if k == 0 or k == n - 1:
                    ms.append(0.0)
                    continue
                dl = (self.v[k][c] - self.v[k - 1][c]) / (self.x[k] - self.x[k - 1])
                dr = (self.v[k + 1][c] - self.v[k][c]) / (self.x[k + 1] - self.x[k])
                ms.append(0.0 if dl * dr <= 0 else 2.0 / (1.0 / dl + 1.0 / dr))
            self.m.append(ms)

    def __call__(self, x):
        xs = self.x
        if x <= xs[0]:
            out = self.v[0]
        elif x >= xs[-1]:
            out = self.v[-1]
        else:
            i = bisect.bisect_right(xs, x) - 1
            h = xs[i + 1] - xs[i]
            t = (x - xs[i]) / h
            t2, t3 = t * t, t * t * t
            h00, h10, h01, h11 = 2 * t3 - 3 * t2 + 1, t3 - 2 * t2 + t, -2 * t3 + 3 * t2, t3 - t2
            out = [h00 * self.v[i][c] + h10 * h * self.m[i][c] + h01 * self.v[i + 1][c] + h11 * h * self.m[i + 1][c]
                   for c in range(self.nc)]
        return out[0] if self.nc == 1 else tuple(out)


def periodic(keys_deg):
    """Periodic smooth function of an angle in degrees from [(deg, value), ...] keys in [-180, 180].
    If all keys are >= 0 the function is mirrored (symmetric left/right)."""
    ks = sorted(keys_deg)
    if all(k[0] >= 0 for k in ks):
        ks = [(-a, v) for a, v in reversed(ks) if a > 0] + ks
    ext = [(a - 360.0, v) for a, v in ks] + ks + [(a + 360.0, v) for a, v in ks]
    # dedupe x
    seen, rows = set(), []
    for a, v in ext:
        if round(a, 6) not in seen:
            seen.add(round(a, 6))
            rows.append((a, v))
    k = Keys(rows)
    return lambda deg: k(((deg + 180.0) % 360.0) - 180.0)


def catmull(pts, res=4):
    """Catmull-Rom resample of control points -> list of Vectors (passes through each point)."""
    P = [V(p) for p in pts]
    if len(P) < 3:
        if len(P) == 2:
            return [P[0].lerp(P[1], i / res) for i in range(res + 1)]
        return P
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(res):
            t = k / res
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1].copy())
    return out


# --------------------------------------------------------------------------------------------
# Frames & anchors
# --------------------------------------------------------------------------------------------
class Frame:
    """Position + 3x3 rotation. Columns x, y, z. For body frames: x = figure's left,
    y = back (front is -y), z = up. `place(part)` moves a Part built around the origin into
    this frame; `point(x, y, z)` maps local -> world."""

    def __init__(self, pos=(0, 0, 0), rot=None):
        self.pos = V(pos)
        self.rot = rot.copy() if rot is not None else Matrix.Identity(3)

    @staticmethod
    def from_axes(pos, x, y, z):
        return Frame(pos, Matrix((tuple(x), tuple(y), tuple(z))).transposed())

    @property
    def x(self):
        return self.rot.col[0].copy()

    @property
    def y(self):
        return self.rot.col[1].copy()

    @property
    def z(self):
        return self.rot.col[2].copy()

    def point(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, (tuple, list, Vector)):
            x, y, z = x
        return self.pos + self.rot @ V((x, y, z))

    def vec(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, (tuple, list, Vector)):
            x, y, z = x
        return self.rot @ V((x, y, z))

    def local(self, p):
        return self.rot.transposed() @ (V(p) - self.pos)

    def matrix(self):
        m = self.rot.to_4x4()
        m.translation = self.pos
        return m

    def moved(self, x=0.0, y=0.0, z=0.0):
        return Frame(self.point(x, y, z), self.rot)

    def rotated(self, x=0.0, y=0.0, z=0.0):
        """Rotate about the frame's own axes (Z, then X, then Y order), degrees."""
        return Frame(self.pos, self.rot @ _rot("Z", z) @ _rot("X", x) @ _rot("Y", y))

    def place(self, part):
        """Move a Part (modelled around the origin, facing -Y, up +Z) into this frame."""
        part.obj.matrix_basis = self.matrix() @ part.obj.matrix_basis
        return part


class Anchor:
    """Surface attachment point: pos, outward normal, up (tangent toward the head)."""

    def __init__(self, pos, normal, up):
        self.pos = V(pos)
        self.normal = V(normal).normalized()
        u = V(up)
        u = (u - self.normal * u.dot(self.normal))
        self.up = u.normalized() if u.length > 1e-6 else _perp(self.normal)

    def frame(self):
        """Frame with y = outward normal, z = up, x = y cross z (right-handed)."""
        x = self.normal.cross(self.up)
        return Frame.from_axes(self.pos, x, self.normal, self.up)

    def point(self, along=0.0, up=0.0, side=0.0):
        """Offset: `along` the normal, `up` along up, `side` along normal x up."""
        return self.pos + self.normal * along + self.up * up + self.normal.cross(self.up) * side


class Grip:
    """Result of fig.grip(side): pos = fist centre (where a hilt passes), axis = direction of the
    held object out of the thumb side (pass straight to core.lightsaber / blaster), frame = hand."""

    def __init__(self, pos, axis, frame):
        self.pos, self.axis, self.frame = V(pos), V(axis).normalized(), frame

    def along(self, d):
        return self.pos + self.axis * d


class Where:
    """Info passed to paint hooks (see module docstring)."""
    __slots__ = ("region", "side", "p", "n", "dz", "x", "y", "theta", "s", "out", "front")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k, 0.0))


# --------------------------------------------------------------------------------------------
# Mesh helpers (all generic -- usable for props, armour, hair locks ...)
# --------------------------------------------------------------------------------------------
def grid_mesh(rows, name="grid", color=(0.8, 0.8, 0.8), closed=True, cap0=None, cap1=None,
              glow=False, subsurf=0):
    """Quad mesh from rows of points (all rows same length). Rows advance along the 'length'
    direction t; inside a row points go around so that (around x t) points OUTWARD.
    closed: rows wrap around (tube). cap0/cap1: True (centroid fan) or a point for a pole fan."""
    N = len(rows[0])
    verts, faces = [], []
    for r in rows:
        verts.extend(V(p) for p in r)
    M = len(rows)
    rng = range(N) if closed else range(N - 1)
    for j in range(M - 1):
        for i in rng:
            i2 = (i + 1) % N
            faces.append((j * N + i, j * N + i2, (j + 1) * N + i2, (j + 1) * N + i))
    if cap0 is not None and cap0 is not False and closed:
        c = sum((V(p) for p in rows[0]), V()) / N if cap0 is True else V(cap0)
        verts.append(c)
        ci = len(verts) - 1
        for i in range(N):
            faces.append(((i + 1) % N, i, ci))
    if cap1 is not None and cap1 is not False and closed:
        c = sum((V(p) for p in rows[-1]), V()) / N if cap1 is True else V(cap1)
        verts.append(c)
        ci = len(verts) - 1
        b = (M - 1) * N
        for i in range(N):
            faces.append((b + i, b + (i + 1) % N, ci))
    return from_data(name, verts, faces, color, glow, subsurf)


def superellipse(theta, rx, ryf, ryb=None, nf=2.0, nb=None):
    """Point (x, y) on a superellipse; theta radians, 0 = front (-y), +pi/2 = +x.
    Separate front/back depth (ryf/ryb) and exponents (nf/nb; 2 = ellipse, >2 boxier)."""
    ryb = ryf if ryb is None else ryb
    nb = nf if nb is None else nb
    s, c = math.sin(theta), math.cos(theta)
    front = c > 0
    e = 2.0 / (nf if front else nb)
    return rx * _spow(s, e), -(ryf if front else ryb) * _spow(c, e)


def blob(center, radii, frame=None, n=2.0, nz=None, seg=16, rings=10, color=(0.8, 0.8, 0.8),
         name="blob", glow=False, subsurf=0, taper=0.0, bend=0.0):
    """Superellipsoid at `center`, radii (rx, ry, rz) along frame axes (default world axes).
    n: horizontal squareness (2 = round, 3-4 = rounded box), nz: vertical squareness.
    taper: >0 shrinks the top (+z) end (wedge/egg). bend: shifts rows along +y with z^2.
    `frame` may be a Frame or (x, y, z) axis vectors; handedness is fixed automatically."""
    rx, ry, rz = radii
    nz = n if nz is None else nz
    if frame is None:
        X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
    elif isinstance(frame, Frame):
        X, Y, Z = frame.x, frame.y, frame.z
    else:
        X, Y, Z = (V(a).normalized() for a in frame)
    if X.cross(Y).dot(Z) < 0:      # keep winding outward for left-handed axes
        X = -X
    c = V(center)
    rows = []
    for j in range(1, rings):
        ph = -math.pi / 2 + math.pi * j / rings
        z = _spow(math.sin(ph), 2.0 / nz)
        r = _spow(math.cos(ph), 2.0 / nz)
        k = 1.0 - taper * (z * 0.5 + 0.5)
        row = []
        for i in range(seg):
            a = TAU * i / seg
            x = _spow(math.cos(a), 2.0 / n) * r * k
            y = _spow(math.sin(a), 2.0 / n) * r * k
            row.append(c + X * (x * rx) + Y * (y * ry + bend * z * z) + Z * (z * rz))
        rows.append(row)
    return grid_mesh(rows, name, color, True, c - Z * rz + Y * bend, c + Z * rz + Y * bend, glow, subsurf)


def sausage(points, radii, seg=10, res=4, color=(0.8, 0.8, 0.8), name="sausage", glow=False,
            flat=None, up=None, caps=True, cap_rings=3, subsurf=0, smooth=True):
    """Smooth round-ended tube through control points (Catmull-Rom), radii per control point
    (smoothly interpolated) or a single float. flat=(fx, fy) squashes the cross-section; with
    `up` given, the fy axis is aligned with `up` (e.g. flat brows, belts, straps)."""
    P = [V(p) for p in points]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(P)
    if smooth and len(P) > 2:
        pts = catmull(P, res)
        rk = Keys([(i, r) for i, r in enumerate(radii)])
        rad = [rk(min(len(P) - 1, i / res)) for i in range(len(pts))]
    elif len(P) == 2:
        pts = [P[0].lerp(P[1], i / res) for i in range(res + 1)]
        rad = [radii[0] + (radii[1] - radii[0]) * i / res for i in range(res + 1)]
    else:
        pts, rad = P, list(radii)
    n = len(pts)
    tans = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
        tans.append(t.normalized() if t.length > 1e-9 else V((0, 0, 1)))
    fx, fy = flat if flat else (1.0, 1.0)
    ups = None
    if up is not None and isinstance(up, (list, tuple)) and len(up) and isinstance(up[0], (list, tuple, Vector)):
        U = [V(u) for u in up]
        ups = []
        step = (len(U) - 1) / max(1, n - 1)
        for i in range(n):
            f = i * step
            i0 = min(len(U) - 2, int(f)) if len(U) > 1 else 0
            ups.append(U[i0].lerp(U[min(len(U) - 1, i0 + 1)], f - i0).normalized() if len(U) > 1 else U[0])
    frames = []
    prev = None
    for i, t in enumerate(tans):
        if up is not None:
            uu = ups[i] if ups is not None else V(up)
            o = uu - t * uu.dot(t)
            if o.length < 1e-6:
                o = _perp(t)
            o.normalize()
            s = o.cross(t)
        else:
            if prev is None:
                ref = V((0, 0, 1)) if abs(t.z) < 0.95 else V((1, 0, 0))
                s = t.cross(ref).normalized()
            else:
                s = (prev - t * prev.dot(t)).normalized()
            prev = s
            o = t.cross(s).normalized()
        frames.append((s, o))

    def ring(c, s, o, r):
        return [c + s * (math.cos(TAU * j / seg) * r * fx) + o * (math.sin(TAU * j / seg) * r * fy)
                for j in range(seg)]

    rows = []
    cap0 = cap1 = None
    if caps:
        s, o = frames[0]
        for k in range(cap_rings, 0, -1):
            a = (math.pi / 2) * k / (cap_rings + 1)
            rows.append(ring(pts[0] - tans[0] * rad[0] * math.sin(a), s, o, rad[0] * math.cos(a)))
        cap0 = pts[0] - tans[0] * rad[0]
    for i in range(n):
        s, o = frames[i]
        rows.append(ring(pts[i], s, o, rad[i]))
    if caps:
        s, o = frames[-1]
        for k in range(1, cap_rings + 1):
            a = (math.pi / 2) * k / (cap_rings + 1)
            rows.append(ring(pts[-1] + tans[-1] * rad[-1] * math.sin(a), s, o, rad[-1] * math.cos(a)))
        cap1 = pts[-1] + tans[-1] * rad[-1]
    else:
        cap0 = cap1 = True
    return grid_mesh(rows, name, color, True, cap0, cap1, glow, subsurf)


def ring_band(center, axis, rx, ry=None, width=0.01, thick=0.004, side=None, seg=20, color=(0.8, 0.8, 0.8),
              name="band", flare=0.0):
    """Short closed band (cuff, collar, bracelet) around `axis` at `center`; elliptic rx/ry with the
    rx axis along `side` (default: perpendicular to axis). flare widens the +axis end."""
    a = V(axis).normalized()
    sv = V(side) if side is not None else _perp(a)
    sv = (sv - a * sv.dot(a)).normalized()
    ov = a.cross(sv)
    ry = rx if ry is None else ry
    c = V(center)
    prof = [(-0.5, 0.0), (-0.42, 1.0), (0.42, 1.0), (0.5, 0.0)]
    rows = []
    for (t, k) in prof:
        cc = c + a * (t * width)
        f = 1.0 + flare * (t + 0.5)
        rr = [(cc + sv * (math.cos(TAU * j / seg) * (rx * f + thick * k)) +
               ov * (math.sin(TAU * j / seg) * (ry * f + thick * k))) for j in range(seg)]
        rows.append(rr)
    return grid_mesh(rows, name, color, True, None, None)


# --------------------------------------------------------------------------------------------
# Parametric surfaces (torso / head) used by clothing & hair builders
# --------------------------------------------------------------------------------------------
class Surf:
    """Parametric closed surface p(theta_rad, h) with h in [h0, h1] (bottom -> top).
    point(theta_deg, h, off) / normal(theta_deg, h) in WORLD space."""

    def __init__(self, fn, h0, h1, eps=0.002):
        self.fn, self.h0, self.h1, self.eps = fn, h0, h1, eps

    def raw(self, th, h):
        return self.fn(th, h)

    def normal(self, deg, h):
        th = math.radians(deg)
        e = self.eps
        hh = _clamp(h, self.h0 + e, self.h1 - e)
        dt = self.fn(th + 0.01, hh) - self.fn(th - 0.01, hh)
        dh = self.fn(th, hh + e) - self.fn(th, hh - e)
        n = dt.cross(dh)
        if n.length < 1e-12:
            return V((0, 0, 1))
        return n.normalized()

    def point(self, deg, h, off=0.0):
        p = self.fn(math.radians(deg), h)
        if off:
            p = p + self.normal(deg, h) * off
        return p

    def mesh(self, nth=24, hs=None, nh=16, color=(0.8, 0.8, 0.8), name="surf", off=0.0, cap0=True, cap1=True,
             subsurf=0, glow=False):
        hs = hs or [self.h0 + (self.h1 - self.h0) * j / nh for j in range(nh + 1)]
        rows = [[self.point(360.0 * i / nth, h, off) for i in range(nth)] for h in hs]
        return grid_mesh(rows, name, color, True, cap0, cap1, glow, subsurf)


def surface_patch(surf, h_range, th_range, off=0.006, thick=0.004, nu=16, nv=10, color=(0.8, 0.8, 0.8),
                  name="patch", subsurf=0, bulge=None):
    """Clothing/armour patch hugging a Surf: h from h_range[0]..[1]; theta (deg) from th_range[0]..[1]
    where each bound may be a function of h (e.g. a V-neck edge). Offset `off` above the surface,
    solidified to `thick`. bulge(u, v) -> extra offset (u across, v up, both 0..1)."""
    h0, h1 = h_range
    ta, tb = th_range

    def T(b, h):
        return b(h) if callable(b) else b

    def fn(u, v):
        h = h0 + (h1 - h0) * v
        a, b = T(ta, h), T(tb, h)
        th = a + (b - a) * u
        o = off + (bulge(u, v) if bulge else 0.0)
        return surf.point(th, h, o)
    return core.surface(fn, nu=nu, nv=nv, thickness=thick, color=color, name=name, subsurf=subsurf)


# --------------------------------------------------------------------------------------------
# Body proportions
# --------------------------------------------------------------------------------------------
BUILDS = {
    "hero": dict(shoulders=1.0, chest=1.0, waist=1.0, hips=1.0, limbs=1.0, arms=1.0, legs=1.0,
                 hands=1.0, feet=1.0, head=1.0, neck=1.0, jaw=1.0, bust=0.0, height=1.0),
    "female": dict(shoulders=0.84, chest=0.88, waist=0.82, hips=1.0, limbs=0.8, arms=0.97, legs=1.0,
                   hands=0.85, feet=0.84, head=0.98, neck=0.8, jaw=0.0, bust=1.0, height=0.95),
    "slim": dict(shoulders=0.9, chest=0.9, waist=0.9, hips=0.94, limbs=0.84, hands=0.92, feet=0.95,
                 jaw=0.7, neck=0.9),
    "bulky": dict(shoulders=1.2, chest=1.2, waist=1.18, hips=1.1, limbs=1.3, hands=1.16, feet=1.12,
                  jaw=1.3, neck=1.35, head=0.95),
}

HAND_SHAPES = {
    #           curl per joint (deg)   spread  thumb (dir weights x, z, p), thumb curl
    "relaxed": ((28, 38, 24), 4, (0.55, 0.75, 0.45), 25),
    "open":    ((6, 8, 6), 10, (0.85, 0.55, 0.15), 8),
    "flat":    ((2, 2, 2), 3, (0.6, 0.8, 0.1), 4),
    "claw":    ((38, 55, 42), 15, (0.85, 0.5, 0.45), 30),
    "grip":    ((55, 70, 50), 4, (0.5, 0.6, 0.75), 35),
}


class Figure:
    """A posed stylised humanoid. Construct with a build preset and optional overrides:

        Figure("hero" | "female" | "slim" | "bulky", height=None, **overrides)

    Overrides (multipliers, 1.0 = hero): shoulders, chest, waist, hips, limbs (thickness),
    arms / legs (length), hands, feet, head (size), neck (thickness), jaw (0 soft .. 1.3 square),
    bust (0..1), height (overall scale; hero ~1.0 to the top of the hair).
    Then call .pose(...) and the builders (.body, .head, .hair + module clothing helpers)."""

    def __init__(self, build="hero", height=None, **overrides):
        p = dict(BUILDS["hero"])
        p.update(BUILDS.get(build, {}))
        p.update(overrides)
        if height is not None:
            p["height"] = height
        self.p = p
        self.build = build
        self.k = p["height"]
        self.female = p["bust"] > 0.3 or build == "female"
        self.outfit = {}
        self.capsules = []
        k = self.k
        L = p["legs"]
        self.ankle_h = 0.06 * k * p["feet"] ** 0.3
        self.thigh = 0.188 * k * L
        self.shin = 0.178 * k * L
        self.hip_half = 0.055 * k * p["hips"]
        self.upper_arm = 0.138 * k * p["arms"]
        self.forearm = 0.122 * k * p["arms"]
        self.sh_dz = 0.226 * k
        self.sh_x = 0.121 * k * p["shoulders"]
        self.neck_dz = 0.292 * k
        self.neck_len = 0.034 * k
        self.hs = 0.235 * k * p["head"]         # head height (chin -> crown, no hair)
        self.hand_s = 1.3 * k * p["hands"]      # hand scale (chunky mitts)
        self.pose()

    # ---------------------------------------------------------------------------------- pose
    def pose(self, crouch=0.0, pelvis=(0.0, 0.0, 0.0), hip_yaw=0.0, lean=0.0, twist=0.0, bend=0.0,
             head=(0.0, 0.0, 0.0), look_at=None,
             hand_r=None, hand_l=None, grip_r=None, grip_l=None, palm_r=None, palm_l=None,
             elbow_r=None, elbow_l=None, shape_r="relaxed", shape_l="relaxed", wrist_r=0.0, wrist_l=0.0,
             foot_r=None, foot_l=None, toe_r=12.0, toe_l=12.0, knee_r=None, knee_l=None, grip_radius=0.013):
        """Pose the skeleton (re-solves everything; call before building geometry).

        crouch: lower the hips (units). pelvis: extra (dx, dy, dz) hip-centre offset. hip_yaw: pelvis yaw.
        lean: forward bend of the spine (deg), twist: chest yaw relative to pelvis (+ = toward the
        figure's left / +X), bend: sideways lean (+ = toward +X).
        head: (yaw, pitch, roll) relative to the chest; yaw + looks to the figure's left, pitch + = chin up.
        look_at: world point the head turns toward (overrides head yaw/pitch).
        hand_r/hand_l: world target of the GRIP POINT (fist centre / palm centre).
        grip_r/grip_l: axis of the held object leaving the thumb side (lightsaber blade direction).
        palm_r/palm_l: alternative to grip: direction the palm faces (open hands, Force grip...).
        elbow_r/elbow_l: pole direction the elbow points to (default back/out/down).
        shape_r/shape_l: fist | relaxed | open | flat | claw | point | grip.
        wrist_r/wrist_l: extra wrist bend (deg) about the thumb axis.
        foot_r/foot_l: ankle ground position (x, y) or (x, y, lift). toe_r/toe_l: outward toe turn (deg).
        knee_r/knee_l: knee pole direction (default forward along the foot, slightly out).
        grip_radius: radius of the held handle (fist hole)."""
        k = self.k
        self._pose = dict(locals())
        self._pose.pop("self")
        self.grip_r = grip_radius
        hip_z = self.ankle_h + (self.thigh + self.shin) * 0.985
        P = V((pelvis[0], pelvis[1], hip_z - crouch + pelvis[2]))
        self.pelvis = P
        Rp = _rot("Z", hip_yaw)
        self.R_pelvis = Rp
        self.lean, self.twist, self.bend = lean, twist, bend

        # ---- spine samples (dz relative to hip joint); rigid pelvis below the hip joint
        self._spine_dz, self._spine_c, self._spine_R = [], [], []
        dz0, dz1 = -0.07 * k, 0.32 * k
        steps = 90
        cur, last = P.copy(), 0.0
        for i in range(steps + 1):
            dz = dz0 + (dz1 - dz0) * i / steps
            if dz <= 0:
                c, R = P + Rp @ V((0, 0, dz)), Rp.copy()
            else:
                sub = 4
                for j in range(sub):
                    a = last + (dz - last) * (j + 0.5) / sub
                    cur = cur + self._spine_rot(a) @ V((0, 0, (dz - last) / sub))
                last = dz
                c, R = cur.copy(), self._spine_rot(dz)
            self._spine_dz.append(dz)
            self._spine_c.append(c)
            self._spine_R.append(R)
        self.torso = Surf(self._torso_fn, dz0 + 0.02 * k, 0.298 * k)
        self._build_torso_keys()

        Rch = self._spine_rot(self.sh_dz)
        self.R_chest = Rch
        chest_c = self.spine_point(self.sh_dz)
        self.shoulder = {}
        for side in "rl":
            s = -1 if side == "r" else 1
            self.shoulder[side] = chest_c + Rch @ V((s * self.sh_x, 0.006 * k, 0.0))

        # ---- neck & head
        nb = self.spine_point(self.neck_dz - 0.02 * k)
        self.neck_base = nb
        Rn = self._spine_rot(self.neck_dz)
        self.head_pivot = self.spine_point(self.neck_dz) + Rn @ V((0, 0.004 * k, self.neck_len))
        yaw, pitch, roll = head
        if look_at is not None:
            d = Rn.transposed() @ (V(look_at) - self.head_pivot)
            yaw = math.degrees(math.atan2(d.x, -d.y))
            pitch = math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
            pitch = _clamp(pitch, -40, 40)
        self.R_head = Rn @ _rot("Z", yaw) @ _rot("X", -pitch) @ _rot("Y", roll)
        self.head_frame = Frame(self.head_pivot, self.R_head)

        # ---- legs
        self.legs = {}
        feet = {"r": foot_r, "l": foot_l}
        toes = {"r": toe_r, "l": toe_l}
        knees = {"r": knee_r, "l": knee_l}
        self.foot_frames = {}
        for side in "rl":
            s = -1 if side == "r" else 1
            H = P + Rp @ V((s * self.hip_half, 0.004 * k, 0.012 * k))
            f = feet[side]
            if f is None:
                f = (P.x + s * (self.hip_half + 0.022 * k), P.y + 0.0)
            lift = f[2] if len(f) > 2 else 0.0
            A = V((f[0], f[1], self.ankle_h + lift))
            F = _rot("Z", s * toes[side]) @ V((0, -1, 0))     # toe direction, turned outward
            F.z = 0
            F.normalize()
            pole = V(knees[side]) if knees[side] is not None else (F + V((s * 0.25, 0, 0)))
            Kn, A2 = _ik2(H, A, self.thigh, self.shin, pole)
            self.legs[side] = Limb("leg", side, H, Kn, A2, self._leg_keys())
            Zu = V((0, 0, 1))
            self.foot_frames[side] = Frame.from_axes(V((A2.x, A2.y, 0.0)), (-F).cross(Zu), -F, Zu)

        # ---- arms (iterate IK <-> hand frame)
        self.arms, self.hands = {}, {}
        tgt = {"r": hand_r, "l": hand_l}
        grips = {"r": grip_r, "l": grip_l}
        palms = {"r": palm_r, "l": palm_l}
        elbows = {"r": elbow_r, "l": elbow_l}
        shapes = {"r": shape_r, "l": shape_l}
        wrists = {"r": wrist_r, "l": wrist_l}
        for side in "rl":
            s = -1 if side == "r" else 1
            S = self.shoulder[side]
            shape = shapes[side]
            T = tgt[side]
            if T is None:
                T = S + V((s * 0.045 * k, 0.012 * k, -(self.upper_arm + self.forearm + 0.035 * k) * 0.96))
            T = V(T)
            pole = V(elbows[side]) if elbows[side] is not None else V((s * 0.5, 0.8, -0.3))
            W = T - (T - S).normalized() * 0.04 * self.hand_s
            for it in range(4):
                E, W2 = _ik2(S, W, self.upper_arm, self.forearm, pole)
                fr = self._hand_frame(side, E, W2, grips[side], palms[side], shape, wrists[side])
                off = self._grip_offset(shape)
                Wn = T - fr.x * 0.0 - fr.y * off[1] - fr.z * off[2]
                if (Wn - W).length < 1e-5:
                    break
                W = Wn
            E, W2 = _ik2(S, W, self.upper_arm, self.forearm, pole)
            fr = self._hand_frame(side, E, W2, grips[side], palms[side], shape, wrists[side])
            self.arms[side] = Limb("arm", side, S, E, W2, self._arm_keys())
            self.hands[side] = (fr, shape)
        self._anchors()
        return self

    def _spine_rot(self, dz):
        k = self.k
        w = smoothstep(0.0, 0.2 * k, dz)
        wt = smoothstep(0.0, 0.24 * k, dz)
        return self.R_pelvis @ _rot("Z", self.twist * wt) @ _rot("X", self.lean * w) @ _rot("Y", self.bend * w)

    def spine_point(self, dz):
        dzs = self._spine_dz
        i = _clamp(bisect.bisect_right(dzs, dz) - 1, 0, len(dzs) - 2)
        t = _clamp((dz - dzs[i]) / (dzs[i + 1] - dzs[i]), 0.0, 1.0)
        return self._spine_c[i].lerp(self._spine_c[i + 1], t)

    def spine_frame(self, dz):
        """Frame on the spine at height dz above the hip joint (x = figure's left, y = back)."""
        return Frame(self.spine_point(dz), self._spine_rot(dz))

    # ------------------------------------------------------------------------------- torso
    def _build_torso_keys(self):
        p, k = self.p, self.k
        sh, ch, wa, hi, bu, ne = p["shoulders"], p["chest"], p["waist"], p["hips"], p["bust"], p["neck"]
        mw = (wa + hi) * 0.5
        mc = (wa + ch) * 0.5
        fem = bu
        rows = [
            # dz      rx               ryf                       ryb             nf    nb
            (-0.040, 0.030 * hi,      0.028,                    0.030,          2.0, 2.0),
            (-0.030, 0.058 * hi,      0.044,                    0.048,          2.2, 2.2),
            (-0.012, 0.084 * hi,      0.055,                    0.060,          2.4, 2.4),
            (0.012,  0.099 * hi,      0.062,                    0.068,          2.6, 2.5),
            (0.045,  0.089 * mw,      0.057 * mw,               0.059 * mw,     2.6, 2.5),
            (0.080,  0.085 * wa,      0.056 * wa,               0.055 * wa,     2.6, 2.5),
            (0.125,  0.100 * mc,      0.062 * mc + fem * 0.004,  0.057 * mc,     2.7, 2.5),
            (0.168,  0.118 * ch,      0.071 * ch + fem * 0.016,  0.062 * ch,     2.8, 2.6),
            (0.205,  0.130 * sh,      0.072 * ch + fem * 0.006,  0.064 * ch,     3.0, 2.8),
            (0.232,  0.133 * sh,      0.062 * ch,               0.060 * ch,     3.2, 3.0),
            (0.256,  0.112 * sh,      0.052 * ch,               0.054 * ch,     2.8, 2.6),
            (0.276,  0.072 * (sh + ne) / 2, 0.042,              0.044,          2.2, 2.2),
            (0.298,  0.038 * ne,      0.031 * ne,               0.033 * ne,     2.0, 2.0),
        ]
        self._tk = Keys([(r[0] * k,) + tuple(x * k if i < 3 else x for i, x in enumerate(r[1:])) for r in rows])

    def _torso_fn(self, th, dz):
        rx, ryf, ryb, nf, nb = self._tk(dz)
        x, y = superellipse(th, rx, ryf, ryb, nf, nb)
        c = self.spine_point(dz)
        R = self._spine_rot(dz)
        return c + R @ V((x, y, 0.0))

    def _torso_nearest(self, p):
        p = V(p)
        best = None
        for dz, c, R in zip(self._spine_dz, self._spine_c, self._spine_R):
            l = R.transposed() @ (p - c)
            if best is None or abs(l.z) < abs(best[3].z):
                best = (dz, c, R, l)
        return best

    def torso_local(self, p):
        """World point -> (dz, x, y, theta_deg) relative to the spine (for paint hooks)."""
        dz, c, R, l = self._torso_nearest(p)
        th = math.degrees(math.atan2(l.x, -l.y))
        return dz + l.z, l.x, l.y, th

    def torso_push(self, p, margin=0.01):
        """Push a world point out of the torso volume + margin (cloth collision helper)."""
        dz, c, R, l = self._torso_nearest(p)
        if dz < self.torso.h0 or dz > self.torso.h1:
            return V(p)
        th = math.degrees(math.atan2(l.x, -l.y))
        ls = R.transposed() @ (self.torso.point(th, dz, margin) - c)
        rs, rp = math.hypot(ls.x, ls.y), math.hypot(l.x, l.y)
        if 1e-6 < rp < rs:
            f = rs / rp
            return c + R @ V((l.x * f, l.y * f, l.z))
        return V(p)

    # -------------------------------------------------------------------------------- limbs
    def _arm_keys(self):
        r = self.k * self.p["limbs"]
        return ([(0.0, 0.044 * r), (0.22, 0.043 * r), (0.6, 0.040 * r), (1.0, 0.034 * r)],
                [(0.0, 0.034 * r), (0.3, 0.038 * r), (0.7, 0.034 * r), (1.0, 0.029 * r)])

    def _leg_keys(self):
        r = self.k * self.p["limbs"] ** 0.8
        return ([(0.0, 0.062 * r), (0.3, 0.06 * r), (0.7, 0.053 * r), (1.0, 0.046 * r)],
                [(0.0, 0.046 * r), (0.32, 0.049 * r), (0.72, 0.04 * r), (1.0, 0.034 * r)])

    # -------------------------------------------------------------------------------- hands
    def _hand_frame(self, side, E, W, grip, palm, shape, wrist_bend):
        s = -1 if side == "r" else 1
        f = (W - E).normalized()
        if grip is not None:
            X = V(grip).normalized()
            Z = f - X * f.dot(X)
            Z = Z.normalized() if Z.length > 1e-4 else _perp(X)
        elif palm is not None:
            Pn = V(palm).normalized()
            Z = f - Pn * f.dot(Pn)
            Z = Z.normalized() if Z.length > 1e-4 else _perp(Pn)
            # palm normal Pn = -s (X x Z)  ->  X = -s (Z x Pn)
            X = (Z.cross(Pn) * (-s)).normalized()
        else:
            # relaxed default: thumb forward-ish
            g = V((s * 0.15, -1.0, 0.0)).normalized()
            if shape in ("open", "claw", "flat"):
                g = V((0, -1, 0.3)).normalized()
            X = g - f * g.dot(f)
            X = X.normalized() if X.length > 1e-4 else _perp(f)
            Z = f
        if wrist_bend:
            Z = (Matrix.Rotation(math.radians(wrist_bend), 3, X) @ Z).normalized()
        Pn = (X.cross(Z) * (-s)).normalized()
        return Frame.from_axes(W, X, Pn, Z)     # NB: left-handed for the right hand

    def _grip_offset(self, shape):
        h = self.hand_s
        if shape in ("fist", "point"):
            return (0.0, 0.016 * h + self.grip_r, 0.038 * h)
        return (0.0, 0.012 * h, 0.032 * h)

    def hand(self, side):
        """Hand Frame at the wrist: x = thumb/grip axis, y = palm normal, z = finger direction."""
        return self.hands[side][0]

    def grip(self, side):
        fr, shape = self.hands[side]
        off = self._grip_offset(shape)
        return Grip(fr.pos + fr.y * off[1] + fr.z * off[2], fr.x, fr)

    # ------------------------------------------------------------------------------ anchors
    def _anchors(self):
        k = self.k
        A = {}
        A["head"] = self.head_frame
        A["neck"] = Frame(self.neck_base, self._spine_rot(self.neck_dz))
        A["pelvis"] = Frame(self.pelvis, self.R_pelvis)

        def surf_anchor(th, dz, off=0.0):
            return Anchor(self.torso.point(th, dz, off), self.torso.normal(th, dz),
                          self._spine_rot(dz) @ V((0, 0, 1)))
        self._surf_anchor = surf_anchor
        A["chest"] = surf_anchor(0, 0.18 * k)
        A["back"] = surf_anchor(180, 0.19 * k)
        A["belt_front"] = surf_anchor(0, 0.075 * k)
        A["hip_r"] = surf_anchor(-90, 0.04 * k)
        A["hip_l"] = surf_anchor(90, 0.04 * k)
        for side in "rl":
            s = -1 if side == "r" else 1
            A["shoulder_" + side] = Anchor(self.shoulder[side] + self.R_chest @ V((0, 0, 0.04 * k)),
                                            self.R_chest @ V((s * 0.3, 0, 1)), self.R_chest @ V((0, -1, 0)))
            A["foot_" + side] = self.foot_frames[side]
        self.anchors = A

    def head_point(self, theta, h, off=0.0):
        """World point on the head surface: theta deg (0 = face front, +90 = figure's left ear),
        h = 0 (chin) .. 1 (crown), off = distance along the normal. Returns (point, normal)."""
        z = h * self.hs
        p = self.head_surf.point(theta, z, off)
        return p, self.head_surf.normal(theta, z)

    def anchor(self, name):
        return self.anchors[name]

    # =========================================================================== builders
    def body(self, skin=None, shirt=None, pants=None, boots=None, sleeves="long", sleeve_color=None,
             gloves=None, glove_len=0.0, cuffs=True, boot_height=0.17, boot_style="plain", boot_cuff=True,
             sole=None, shoe_color=None, belt_dz=0.075, legs=True, arms=True, neck=True, torso=True,
             paint=None, neck_color=None, pants_fit=1.0, wrap_color=None):
        """Build torso, neck, arms, hands, legs and boots. Returns a list of Parts.

        skin/shirt/pants/boots: colours (linear tuples or '#hex'). sleeves: "long" | "short" | "none"
        | fraction 0..1 of the arm covered. sleeve_color: defaults to shirt. gloves: colour or None;
        glove_len: fraction of the whole arm (from the wrist) the glove covers (0.2 ~ wrist gauntlet).
        boot_height: boot top height above the ground. boot_style: "plain" | "wraps" (strap wraps
        on the shin in wrap_color, over plain shoes) | "none" (shoes only). sole: sole colour (default darker boot).
        shoe_color: colour of the foot part if different from the shaft. belt_dz: shirt/pants split.
        legs/arms/neck/torso=False skip parts (e.g. legs=False under a floor-length gown).
        paint: {"torso"|"arm"|"leg"|"neck": fn(info, colour) -> colour | None} custom paint hooks."""
        skin = _col(skin) if skin is not None else SKIN["fair"]
        shirt = _col(shirt) if shirt is not None else hexc("#d8d8d8")
        pants = _col(pants) if pants is not None else scale_c(shirt, 0.7)
        boots = _col(boots) if boots is not None else hexc("#4a3a30")
        sleeve_color = _col(sleeve_color) if sleeve_color is not None else shirt
        gloves = _col(gloves) if gloves is not None else None
        paint = paint or {}
        self.outfit = dict(skin=skin, shirt=shirt, pants=pants, boots=boots, sleeves=sleeves,
                           sleeve_color=sleeve_color, gloves=gloves, belt_dz=belt_dz * self.k)
        k = self.k
        parts = []
        bdz = belt_dz * k

        if torso:
            def tcol(p, n):
                dz, x, y, th = self.torso_local(p)
                c = pants if dz < bdz else shirt
                fn = paint.get("torso")
                if fn:
                    r = fn(Where(region="torso", p=p, n=n, dz=dz, x=x, y=y, theta=th), c)
                    if r is not None:
                        c = r
                return c
            hs = [self.torso.h0 + (self.torso.h1 - self.torso.h0) * j / 19 for j in range(20)]
            parts.append(self.torso.mesh(nth=26, hs=hs, color=tcol, name="torso"))

        if neck:
            nc = _col(neck_color) if neck_color is not None else skin
            ncol = nc
            if paint.get("neck"):
                fnn = paint["neck"]

                def ncol(p, n, nc=nc):
                    r = fnn(Where(region="neck", p=p, n=n), nc)
                    return nc if r is None else r
            top = self.head_frame.point(0, 0.0, 0.012 * k)
            parts.append(sausage([self.neck_base, self.neck_base.lerp(top, 0.5), top],
                                 [0.033 * k * self.p["neck"], 0.031 * k * self.p["neck"], 0.031 * k * self.p["neck"]],
                                 seg=14, res=3, color=ncol, name="neck"))

        # capsules for cloth collision
        self.capsules = []
        if arms:
            cov = {"long": 1.0, "short": 0.3, "none": 0.0, "three_quarter": 0.8}.get(sleeves, sleeves)
            for side in "rl":
                limb = self.arms[side]
                s = -1 if side == "r" else 1
                fn = paint.get("arm")

                def acol(p, n, limb=limb, s=s, fn=fn):
                    sp, out, front = limb.param(p, *self._latfwd(s, limb))
                    c = sleeve_color if sp < cov else skin
                    if gloves is not None and sp > 1.0 - glove_len:
                        c = gloves
                    if fn:
                        r = fn(Where(region="arm", side=s, p=p, n=n, s=sp, out=out, front=front), c)
                        if r is not None:
                            c = r
                    return c
                bag = 1.06 if cov >= 0.99 else 1.0
                parts.append(limb.mesh(acol, bag=bag, name="arm_" + side))
                if cuffs and 0.05 < cov < 0.99:
                    parts.append(limb.band(cov, 0.016 * k, 0.003 * k, sleeve_color))
                if cuffs and cov >= 0.99 and gloves is None:
                    parts.append(limb.band(0.965, 0.018 * k, 0.0035 * k, sleeve_color))
                if gloves is not None and glove_len > 0.02:
                    parts.append(limb.band(1.0 - glove_len, 0.02 * k, 0.004 * k, gloves, flare=0.25))
                hc = gloves if gloves is not None else skin
                parts += self._hand_parts(side, hc)
                self.capsules += limb.capsules()

        if legs:
            for side in "rl":
                limb = self.legs[side]
                s = -1 if side == "r" else 1
                fn = paint.get("leg")

                def lcol(p, n, limb=limb, s=s, fn=fn):
                    sp, out, front = limb.param(p, *self._latfwd(s, limb))
                    c = pants
                    if fn:
                        r = fn(Where(region="leg", side=s, p=p, n=n, s=sp, out=out, front=front), c)
                        if r is not None:
                            c = r
                    return c
                parts.append(limb.mesh(lcol, bag=pants_fit, name="leg_" + side))
                self.capsules += limb.capsules()
                parts += self._boot(side, boots, boot_height * k, sole, boot_style, boot_cuff,
                                    _col(shoe_color) if shoe_color is not None else None, wrap_color)
        return parts

    def _lat(self, s, limb):
        """Lateral (outward) direction for a limb."""
        return self._latfwd(s, limb)[0]

    def _latfwd(self, s, limb):
        R = self.R_chest if limb.kind == "arm" else self.R_pelvis
        return R @ V((s, 0, 0)), R @ V((0, -1, 0))

    # ------------------------------------------------------------------------------- hands
    def _hand_parts(self, side, color):
        fr, shape = self.hands[side]
        h = self.hand_s
        X, Pn, Z, W = fr.x, fr.y, fr.z, fr.pos
        parts = []
        if shape in ("fist", "point"):
            # palm / back-of-hand block
            parts.append(blob(W + Z * (0.024 * h) + Pn * (0.002 * h), (0.025 * h, 0.0145 * h, 0.027 * h),
                              (X, Pn, Z), n=2.6, seg=14, rings=10, color=color, name="palm"))
            G = W + Pn * (0.016 * h + self.grip_r) + Z * (0.038 * h)
            rc = self.grip_r + 0.0088 * h
            xs = [0.0165, 0.0055, -0.0055, -0.0158]
            for i, x in enumerate(xs):
                fr_r = 0.0088 * h * (0.92 if i == 3 else 1.0)
                if shape == "point" and i == 0:
                    mcp = W + X * (x * h) + Z * (0.047 * h) + Pn * (0.002 * h)
                    pts = [mcp, mcp + Z * (0.02 * h), mcp + Z * (0.038 * h), mcp + Z * (0.052 * h) + Pn * (0.002 * h)]
                    parts.append(sausage(pts, [0.0085 * h, 0.008 * h, 0.0075 * h, 0.007 * h], seg=8, res=2,
                                         color=color, name="finger"))
                    continue
                pts = []
                a0, a1 = -72.0, 118.0
                for j in range(6):
                    a = math.radians(a0 + (a1 - a0) * j / 5)
                    rr = rc * (1.0 - 0.18 * j / 5)
                    pts.append(G + X * (x * h) + Z * (math.cos(a) * rr) + Pn * (math.sin(a) * rr))
                parts.append(sausage(pts, fr_r, seg=6, res=1, color=color, name="finger", cap_rings=2))
            # thumb wraps over the front of the fingers
            tb = W + X * (0.021 * h) + Z * (0.012 * h) + Pn * (0.008 * h)
            tm = G + X * (0.021 * h) + Pn * (rc * 0.75) + Z * (-0.006 * h)
            tt = G + X * (0.006 * h) + Pn * (rc + 0.006 * h) + Z * (0.002 * h)
            parts.append(sausage([tb, tm, tt], [0.0105 * h, 0.0095 * h, 0.0085 * h], seg=8, res=3, color=color,
                                 name="thumb"))
            return parts
        curl, spread, tdir, tcurl = HAND_SHAPES.get(shape, HAND_SHAPES["relaxed"])
        parts.append(blob(W + Z * (0.024 * h) + Pn * (0.001 * h), (0.025 * h, 0.012 * h, 0.026 * h),
                          (X, Pn, Z), n=2.5, seg=14, rings=10, color=color, name="palm"))
        xs = [0.0165, 0.0055, -0.0055, -0.0158]
        lens = [1.0, 1.07, 1.0, 0.82]
        for i, x in enumerate(xs):
            sp = math.radians(spread * (1.5 - i))
            d = (Z * math.cos(sp) + X * math.sin(sp)).normalized()
            lat = d.cross(Pn).normalized()     # bend axis
            p = W + X * (x * h) + Z * (0.046 * h) + Pn * (-0.001 * h)
            pts = [p - d * 0.006 * h, p]
            seglen = [0.021, 0.015, 0.012]
            ang = 0.0
            for j in range(3):
                ang += curl[j]
                # rotate d toward the palm (+Pn) by ang
                dd = (d * math.cos(math.radians(ang)) + Pn * math.sin(math.radians(ang))).normalized()
                p = p + dd * (seglen[j] * h * lens[i])
                pts.append(p)
            r0 = 0.0085 * h * (0.9 if i == 3 else 1.0)
            parts.append(sausage(pts, [r0, r0, r0 * 0.96, r0 * 0.9, r0 * 0.82], seg=7, res=2, color=color,
                                 name="finger", cap_rings=2))
        tb = W + X * (0.02 * h) + Z * (0.012 * h) + Pn * (0.006 * h)
        td = (X * tdir[0] + Z * tdir[1] + Pn * tdir[2]).normalized()
        t1 = tb + td * 0.02 * h
        td2 = (td * math.cos(math.radians(tcurl)) + Pn * math.sin(math.radians(tcurl)) - X * 0.2 * math.sin(math.radians(tcurl))).normalized()
        t2 = t1 + td2 * 0.018 * h
        parts.append(sausage([tb, t1, t2], [0.0105 * h, 0.0095 * h, 0.0085 * h], seg=8, res=3, color=color,
                             name="thumb"))
        return parts

    # ------------------------------------------------------------------------------- boots
    def _boot(self, side, color, top_h, sole, style, cuff, shoe_color, wrap_color=None):
        k = self.k
        s = -1 if side == "r" else 1
        leg = self.legs[side]
        A, Kn = leg.pts[2], leg.pts[1]
        fr = self.foot_frames[side]
        F = -fr.y                       # toe direction (horizontal)
        Zu = V((0, 0, 1))
        side_v = Zu.cross(F)            # side x up = F  -> rings wind outward
        fs = self.p["feet"] * k * 1.15
        parts = []
        shoe = shoe_color or color
        sole = _col(sole) if sole is not None else scale_c(color, 0.55)
        # ---- foot / shoe: rings along F from heel to toe (flat bottom, rounded toe)
        base = V((A.x, A.y, 0.0))
        heel, toe = -0.036 * fs, 0.112 * fs
        prof = Keys([(0.0, 0.020, 0.030), (0.06, 0.028, 0.060), (0.25, 0.031, 0.066), (0.5, 0.033, 0.054),
                     (0.72, 0.035, 0.044), (0.88, 0.033, 0.038), (0.97, 0.026, 0.031), (1.0, 0.012, 0.022)])
        nseg = 14
        tsamp = [0.0, 0.03, 0.09, 0.2, 0.35, 0.5, 0.64, 0.76, 0.86, 0.93, 0.975, 1.0]
        rows = []
        for t in tsamp:
            w, hgt = prof(t)
            w, hgt = w * fs, hgt * fs
            c = base + F * (heel + (toe - heel) * t)
            row = []
            for i in range(nseg):
                a = TAU * i / nseg
                ca, sa = math.cos(a), math.sin(a)
                zz = 0.5 + 0.5 * sa if sa > 0 else 0.5 + 0.5 * _spow(sa, 0.35)
                ww = w * (1.0 + 0.06 * (1.0 - smoothstep(0.0, 0.25, zz)))      # welt: sole slightly wider
                row.append(c + side_v * (_spow(ca, 0.7) * ww) + Zu * (zz * hgt))
            rows.append(row)
        sole_h = 0.012 * fs

        def shoe_col(p, n, shoe=shoe, sole=sole):
            return sole if p.z < sole_h else shoe
        parts.append(grid_mesh(rows, "shoe", shoe_col, True, True, True))
        if style == "none" or top_h <= 0.06 * k:
            return parts
        # ---- shaft around the shin from inside the shoe up to top_h
        u = (Kn - A).normalized()
        lat, fwd = self._latfwd(s, leg)
        lat = (lat - u * lat.dot(u)).normalized()
        other = u.cross(lat)
        z0, z1 = 0.03 * k, top_h
        n = 6
        rows = []
        for j in range(n + 1):
            z = z0 + (z1 - z0) * j / n
            c = A + u * ((z - A.z) / max(0.3, u.z))
            r = leg.radius(leg.s_at(c)) + (0.006 if style == "wraps" else 0.008) * k
            if j == n and style != "wraps":
                r += 0.003 * k
            rows.append([c + lat * (math.cos(TAU * i / 16) * r) + other * (math.sin(TAU * i / 16) * r * 1.08)
                         for i in range(16)])
        wc = _col(wrap_color) if wrap_color is not None else color
        if style == "wraps":
            # strap wraps: banded colour with raised spiral ridges
            def wcol(p, n, A=A, u=u):
                return wc
            parts.append(grid_mesh(rows, "wraps", wcol, True, False, False))
            ctop = A + u * ((z1 - A.z) / max(0.3, u.z))
            nwr = max(3, int((z1 - z0) / (0.024 * k)))
            for i in range(nwr):
                zc = z0 + 0.02 * k + (z1 - z0 - 0.03 * k) * (i + 0.5) / nwr
                c = A + u * ((zc - A.z) / max(0.3, u.z))
                r = leg.radius(leg.s_at(c)) + 0.0065 * k
                rr = ring_band(c, (u + lat * 0.18 * (1 if i % 2 else -1)).normalized(), r, r * 1.08, 0.012 * k,
                               0.0026 * k, side=lat, color=scale_c(wc, 0.9 if i % 2 else 1.0), name="wrap", seg=14)
                parts.append(rr)
        else:
            parts.append(grid_mesh(rows, "boot_shaft", color, True, False, False))
            if cuff:
                ctop = A + u * ((z1 - A.z) / max(0.3, u.z))
                parts.append(ring_band(ctop, u, leg.radius(leg.s_at(ctop)) + 0.010 * k, None, 0.016 * k, 0.003 * k,
                                       side=lat, color=scale_c(color, 0.9), name="boot_cuff"))
        return parts

    # --------------------------------------------------------------------------------- head
    def _head_keys(self):
        j = _clamp(self.p["jaw"], 0.0, 1.5)
        male = [
            # z      rx      cy      ryf     ryb     nf    nb
            (0.000, 0.018, -0.044, 0.010, 0.010, 2.0, 2.0),
            (0.010, 0.036, -0.036, 0.030, 0.026, 2.5, 2.0),
            (0.028, 0.053, -0.020, 0.054, 0.046, 2.9, 2.2),
            (0.052, 0.064, -0.009, 0.069, 0.062, 2.7, 2.2),
            (0.082, 0.070, -0.003, 0.077, 0.074, 2.5, 2.1),
            (0.112, 0.074, 0.000, 0.080, 0.082, 2.3, 2.0),
            (0.142, 0.076, 0.002, 0.079, 0.087, 2.2, 2.0),
            (0.166, 0.073, 0.004, 0.072, 0.084, 2.1, 2.0),
            (0.185, 0.062, 0.006, 0.058, 0.072, 2.0, 2.0),
            (0.198, 0.042, 0.008, 0.038, 0.050, 2.0, 2.0),
            (0.205, 0.016, 0.008, 0.014, 0.018, 2.0, 2.0),
        ]
        fem = [
            (0.000, 0.012, -0.044, 0.010, 0.010, 2.0, 2.0),
            (0.010, 0.026, -0.038, 0.026, 0.024, 2.1, 2.0),
            (0.028, 0.043, -0.024, 0.050, 0.044, 2.2, 2.1),
            (0.052, 0.057, -0.011, 0.066, 0.060, 2.3, 2.1),
            (0.082, 0.067, -0.004, 0.076, 0.073, 2.3, 2.1),
            (0.112, 0.072, 0.000, 0.079, 0.081, 2.2, 2.0),
            (0.142, 0.074, 0.002, 0.078, 0.086, 2.1, 2.0),
            (0.166, 0.071, 0.004, 0.071, 0.083, 2.05, 2.0),
            (0.185, 0.060, 0.006, 0.057, 0.071, 2.0, 2.0),
            (0.198, 0.041, 0.008, 0.037, 0.049, 2.0, 2.0),
            (0.205, 0.016, 0.008, 0.014, 0.018, 2.0, 2.0),
        ]
        sc = self.hs / 0.2
        rows = []
        for a, b in zip(male, fem):
            t = j
            r = [b[i] + (a[i] - b[i]) * t for i in range(7)]
            r = [r[0] * sc, r[1] * sc, r[2] * sc, r[3] * sc, r[4] * sc, r[5], r[6]]
            rows.append(tuple(r))
        return Keys(rows)

    def head(self, eyes="blue", skin=None, brows=None, lips=None, iris=None, brow_angle=4.0, brow_thick=1.0,
             mouth="neutral", lashes=None, ears=True, nose=1.0, eye_size=1.0, eye_gap=1.0, face=True):
        """Build head + face. Returns Parts. Sets fig.head_surf (Surf) for hair/helmets.

        eyes: EYES key or colour (iris). brows: brow colour (defaults to hair colour later / dark brown).
        brow_angle: + = determined/angry (inner ends low). mouth: "neutral" | "smile" | "smirk" | "grim"
        | "open". lashes: draw dark upper lid line + flick (default: female builds). face=False
        builds only the bare head (for masks/helmets)."""
        k = self.k
        skin = _col(skin) if skin is not None else self.outfit.get("skin", SKIN["fair"])
        self.skin = skin
        hk = self._head_keys()
        self._hk = hk
        hsc = self.hs / 0.2
        piv = V((0, 0.012 * hsc, 0.030 * hsc))
        M = self.head_frame

        def hf(th, z):
            rx, cy, ryf, ryb, nf, nb = hk(z)
            x, y = superellipse(th, rx, ryf, ryb, nf, nb)
            return M.point(V((x, y + cy, z)) - piv)
        self.head_surf = Surf(hf, 0.0, 0.205 * hsc, eps=0.0015 * hsc)
        zs = [0.0, 0.004, 0.01, 0.018, 0.028, 0.04, 0.052, 0.066, 0.082, 0.097, 0.112, 0.127, 0.142,
              0.155, 0.166, 0.176, 0.185, 0.192, 0.198, 0.202, 0.205]
        zs = [z * hsc for z in zs]
        parts = [self.head_surf.mesh(nth=28, hs=zs, color=skin, name="head")]
        A = self.anchors
        A["head_top"] = self.head_surf.point(0, 0.205 * hsc)
        fp, fn = self.head_point(0, 0.56)
        A["face"] = Anchor(fp, fn, M.z)
        if not face:
            return parts
        h = hsc
        iris = _col(iris) if iris is not None else (EYES[eyes] if isinstance(eyes, str) and eyes in EYES else _col(eyes))
        lashes = self.female if lashes is None else lashes
        brows = _col(brows) if brows is not None else hexc("#4a3424")
        self._brow_color = brows
        ez = 0.104 / 0.205
        eth = 27.0 * eye_gap
        es = eye_size
        for s in (-1, 1):
            th = s * eth
            p, n = self.head_point(th, ez)
            up = M.z - n * M.z.dot(n)
            up.normalize()
            side = up.cross(n) * 1.0
            ew, eh, ed = 0.0165 * h * es, 0.0125 * h * es, 0.0075 * h
            # tilt eye corners slightly (outer corner up)
            tilt = math.radians(-s * 6.0)
            sx = side * math.cos(tilt) + up * math.sin(tilt)
            uy = up * math.cos(tilt) - side * math.sin(tilt)
            parts.append(blob(p - n * (0.0025 * h), (ew, eh, ed), (sx, uy, n), n=2.2, seg=14, rings=7,
                              color=WHITE, name="eye_white"))
            # iris looks forward: shift toward the nose
            fwd = M.vec(0, -1, 0)
            look = (fwd - n * fwd.dot(n))
            ip = p + n * (0.0052 * h) + look * (0.02 * h) * 0.25 + up * (-0.0005 * h)
            parts.append(blob(ip, (0.0085 * h * es, 0.0092 * h * es, 0.0016 * h), (side, up, n), n=2.0, seg=12,
                              rings=5, color=iris, name="iris"))
            parts.append(blob(ip + n * (0.0012 * h), (0.0045 * h * es, 0.005 * h * es, 0.0012 * h), (side, up, n),
                              seg=10, rings=4, color=PUPIL, name="pupil"))
            parts.append(blob(ip + n * (0.0022 * h) + up * (0.0035 * h) + side * (s * 0.002 * h),
                              (0.0017 * h, 0.0017 * h, 0.0008 * h), (side, up, n), seg=6, rings=3,
                              color=WHITE, name="glint"))
            # upper lid line
            lid = []
            for t in range(5):
                a = math.pi * (0.1 + 0.8 * t / 4)
                q = p + n * (0.0042 * h) + sx * (-math.cos(a) * ew * 1.02) + uy * (math.sin(a) * eh * 0.92)
                lid.append(q)
            lw = 1.6 if lashes else 1.0
            parts.append(sausage(lid, [0.0010 * h * lw, 0.0016 * h * lw, 0.0018 * h * lw, 0.0016 * h * lw, 0.0010 * h * lw],
                                 seg=5, res=2, color=PUPIL if lashes else scale_c(skin, 0.5), name="lid"))
            if lashes:
                # outer-corner flick
                oc = lid[0] if s < 0 else lid[-1]
                oc = p + n * (0.0038 * h) + sx * (s * ew * 1.0) + uy * (eh * 0.35)
                parts.append(sausage([oc, oc + sx * (s * 0.004 * h) + uy * (0.0025 * h)], [0.0013 * h, 0.0006 * h],
                                     seg=6, res=2, color=PUPIL, name="lash"))
            # brow
            bz = ez + 0.026 / 0.205 * (1.0 if not self.female else 1.05)
            bp = []
            for t in range(4):
                tt = t / 3
                thb = s * (eth - 13 + 27 * tt)
                arch = math.sin(math.pi * tt) * 0.004 + (1 - tt) * (-brow_angle * 0.0006) + tt * brow_angle * 0.0002
                q, qn = self.head_point(thb, bz + arch / 0.205)
                bp.append(q + qn * (0.003 * h))
            bt = (0.0032 if not self.female else 0.0022) * h * brow_thick
            parts.append(sausage(bp, [bt * 0.9, bt * 1.15, bt, bt * 0.7], seg=6, res=2, color=brows,
                                 flat=(1.0, 0.55), name="brow"))
        # nose
        p, n = self.head_point(0, 0.078 / 0.205)
        parts.append(blob(p - n * (0.002 * h) + M.vec(0, 0, -0.003 * h), (0.0095 * h * nose, 0.0082 * h * nose, 0.0105 * h * nose),
                          (M.x, n, (M.z - n * M.z.dot(n)).normalized()), n=2.0, seg=12, rings=8, color=skin, name="nose",
                          taper=0.3))
        # mouth
        mz = 0.048 / 0.205
        mp = []
        widths = 13.0 if not self.female else 11.0
        for t in range(5):
            tt = t / 4 - 0.5
            curve = {"neutral": 0.0, "smile": 0.004, "smirk": 0.0, "grim": -0.003, "open": 0.002}[mouth if mouth in
                    ("neutral", "smile", "smirk", "grim", "open") else "neutral"]
            dzm = curve * (tt * tt * 4)
            if mouth == "smirk":
                dzm = 0.004 * max(0.0, -tt * 2) ** 1.5    # right corner raised
            q, qn = self.head_point(tt * 2 * widths, mz + dzm / 0.205)
            mp.append(q + qn * (0.0008 * h))
        lc = _col(lips) if lips is not None else (LIP if self.female else scale_c(skin, 0.55))
        parts.append(sausage(mp, [0.0016 * h, 0.0026 * h, 0.003 * h, 0.0026 * h, 0.0016 * h], seg=6, res=3,
                             color=lc, name="mouth"))
        if self.female:
            q, qn = self.head_point(0, (mz - 0.008) / 0.205)
            parts.append(blob(q - qn * 0.0005 * h, (0.009 * h, 0.0035 * h, 0.0032 * h), (M.x, qn, M.z), seg=10, rings=6,
                              color=LIP, name="lip"))
        if ears:
            for s in (-1, 1):
                q, qn = self.head_point(s * 93, 0.098 / 0.205)
                parts.append(blob(q + qn * (0.001 * h) + M.vec(0, 0.006 * h, 0), (0.0055 * h, 0.012 * h, 0.019 * h),
                                  (qn, M.y, M.z), seg=12, rings=8, color=skin, name="ear", taper=-0.2))
        return parts

    # --------------------------------------------------------------------------------- hair
    def hair(self, style="swept", color=None, length=1.0, volume=1.0, part_side=1, grooves=1.0, custom=None):
        """Sculpted hair. style: "swept" | "short" | "buzz" | "messy" | "buns" | "long" | "ponytail" |
        "bob" | "bald". part_side: +1 / -1 which side the sweep goes. volume / length scale the mass.
        Returns Parts (call after head())."""
        color = _col(color) if color is not None else HAIR["brown"]
        self.hair_color = color
        if style == "bald":
            return []
        h = self.hs / 0.2
        parts = []
        st = style
        if st in ("swept", "messy"):
            ps = part_side
            hl = periodic([(-180, 0.055), (-150, 0.062), (-120, 0.09), (-95, 0.112), (-75, 0.128), (-50, 0.15),
                           (-25, 0.163), (0, 0.168), (25, 0.171), (50, 0.152), (75, 0.128), (95, 0.112),
                           (120, 0.09), (150, 0.062)] if ps > 0 else
                          [(-180, 0.055), (-150, 0.062), (-120, 0.09), (-95, 0.112), (-75, 0.128), (-50, 0.152),
                           (-25, 0.171), (0, 0.168), (25, 0.163), (50, 0.15), (75, 0.128), (95, 0.112),
                           (120, 0.09), (150, 0.062)])

            def thick(th, z):
                top = smoothstep(0.13, 0.195, z)
                front = _gauss(_angdiff(th, -ps * 5), 50) * smoothstep(0.15, 0.185, z)
                back = 0.5 + 0.5 * math.cos(math.radians(th))      # 1 front .. 0 back
                return 0.005 + (0.006 + 0.006 * back) * top * volume + 0.008 * front * volume
            parts.append(self._hair_cap(hl, thick, color, grooves=(0.0032 * grooves, 12, -40 * ps),
                                        scallop=(0.007, 9) if st == "messy" else (0.004, 13)))
            # sculpted swept locks: from the parting across the forehead
            locks = [  # (path [(theta, h, off)], radius)
                ([(ps * 40, 0.95, 0.004), (ps * 12, 0.96, 0.012), (-ps * 16, 0.90, 0.012), (-ps * 36, 0.81, 0.008),
                  (-ps * 50, 0.75, 0.003)], 0.026),
                ([(ps * 22, 0.87, 0.004), (ps * 2, 0.87, 0.010), (-ps * 20, 0.82, 0.008), (-ps * 32, 0.77, 0.003)], 0.018),
            ]
            for path, r in locks:
                path = [(a, b, c * volume) for a, b, c in path]
                parts.append(self.hair_lock(path, [r * 0.6] + [r] * (len(path) - 2) + [r * 0.4], color, thick=0.42))
        elif st == "short":
            hl = periodic([(0, 0.172), (30, 0.168), (55, 0.15), (80, 0.125), (95, 0.115), (130, 0.09), (160, 0.07),
                           (180, 0.066)])
            parts.append(self._hair_cap(hl, lambda th, z: 0.007 + 0.008 * smoothstep(0.1, 0.19, z) * volume, color,
                                        grooves=(0.002 * grooves, 16, 0)))
        elif st == "buzz":
            hl = periodic([(0, 0.17), (40, 0.16), (80, 0.13), (100, 0.12), (140, 0.08), (180, 0.07)])
            parts.append(self._hair_cap(hl, lambda th, z: 0.003, color, grooves=(0, 1, 0)))
        elif st in ("buns", "long", "ponytail", "bob"):
            hl = periodic([(0, 0.168), (20, 0.166), (45, 0.152), (70, 0.13), (88, 0.112), (105, 0.105),
                           (135, 0.075), (165, 0.05), (180, 0.045)])

            def thick(th, z):
                part = 1.0 - 0.6 * _gauss(_angdiff(th, 0), 5) * smoothstep(0.15, 0.2, z)
                return (0.006 + 0.006 * smoothstep(0.12, 0.2, z) * volume) * part
            parts.append(self._hair_cap(hl, thick, color, grooves=(0.0018 * grooves, 22, 0)))
            if st == "buns":
                parts += self.side_buns(color)
            if st == "long":
                parts += self._long_hair(color, length)
            if st == "ponytail":
                parts += self._ponytail(color, length)
            if st == "bob":
                parts += self._long_hair(color, 0.35 * length)
        if custom:
            parts += custom(self, color)
        return parts

    def hair_lock(self, path, radius, color=None, thick=0.5, seg=8, res=3):
        """Sculpted hair lock / strand lying on the head: path = [(theta_deg, h, off), ...] with
        h = 0 chin .. 1 crown and off = height above the scalp (units for a hero head, scaled with the
        head). radius: float or per-point list (lock half-width); thick = flattening along the normal.
        Use for fringes, swoops, spikes, curls (Poe, Ezra, Kylo...)."""
        hsc = self.hs / 0.2
        color = color if color is not None else getattr(self, "hair_color", HAIR["brown"])
        pts, ups = [], []
        for th, hh, off in path:
            p, n = self.head_point(th, min(hh, 0.999), off * hsc)
            pts.append(p)
            ups.append(n)
        if not isinstance(radius, (list, tuple)):
            radius = [radius] * len(pts)
        return sausage(pts, [r * hsc for r in radius], seg=seg, res=res, color=color, name="hair_lock",
                       flat=(1.0, thick), up=ups)

    def _hair_cap(self, hairline, thick, color, grooves=(0.003, 12, 0.0), scallop=(0.0, 1), nth=40, name="hair"):
        """Hair shell over the head: above hairline(theta_deg) (in head z units for a 0.2 head),
        thickness(theta_deg, z) (same units). Grooves = (depth, count around, sweep deg over the cap)."""
        h = self.hs / 0.2
        S = self.head_surf
        zt = 0.205
        g_amp, g_n, g_sweep = grooves
        sc_amp, sc_n = scallop
        vs = [0.0, 0.06, 0.13, 0.22, 0.33, 0.45, 0.57, 0.68, 0.78, 0.86, 0.92, 0.96, 0.985]
        rows = []
        for vi, v in enumerate(vs):
            row = []
            for i in range(nth):
                th = 360.0 * i / nth
                thd = ((th + 180) % 360) - 180
                hl = hairline(thd) - sc_amp * abs(math.sin(math.radians(thd) * sc_n * 0.5)) ** 0.7
                z0 = hl - 0.006
                z = z0 + (zt - z0) * v
                t = thick(thd, z)
                if vi == 0:
                    off = -0.004
                elif vi == 1:
                    off = t * 0.55
                else:
                    off = t
                if g_amp and vi >= 1:
                    ph = math.radians(thd * g_n + g_sweep * g_n * (z / zt))
                    g = (0.5 + 0.5 * math.cos(ph)) ** 2.5
                    off -= g_amp * g * smoothstep(0.0, 0.25, v) * (1.0 - 0.7 * smoothstep(0.85, 1.0, v))
                row.append(S.point(thd, z * h, off * h))
            rows.append(row)
        top = S.point(0, zt * h, thick(0, zt) * h)
        return grid_mesh(rows, name, color, True, None, top)

    def side_buns(self, color, size=1.0, z=0.098, back=0.012, turns=2.6):
        """Leia-style spiral 'cinnamon roll' buns over each ear."""
        h = self.hs / 0.2
        M = self.head_frame
        parts = []
        for s in (-1, 1):
            p, n = self.head_point(s * 92, z / 0.205, 0.0)
            ax = (M.vec(s, 0.0, 0.0) * 0.85 + n * 0.15).normalized()
            u = M.z - ax * M.z.dot(ax)
            u.normalize()
            w = ax.cross(u)
            R0 = 0.047 * h * size
            depth = 0.022 * h * size
            c = p + ax * (0.004 * h) + M.vec(0, back * h, 0)
            parts.append(blob(c + ax * (depth * 0.45), (R0 * 0.98, R0 * 0.98, depth * 0.55), (u, w, ax), n=2.0, seg=20,
                              rings=8, color=scale_c(color, 0.9), name="bun_core"))
            pts, rad = [], []
            nsamp = int(turns * 18)
            tr = R0 / (turns + 0.6) * 0.62
            for i in range(nsamp + 1):
                t = i / nsamp
                a = TAU * turns * t * (-s)
                r = R0 - tr * 0.9 - (R0 - tr * 1.2) * t
                hh = depth * (0.55 + 0.55 * t ** 0.7)
                pts.append(c + u * (math.cos(a) * r) + w * (math.sin(a) * r) + ax * hh)
                rad.append(tr * (1.0 - 0.25 * t))
            parts.append(sausage(pts, rad, seg=8, res=1, color=color, name="bun_coil", smooth=False))
        return parts

    def _long_hair(self, color, length, spread=1.0):
        """Hair curtain over the back half of the head falling `length` (x0.1 units) below the jaw."""
        h = self.hs / 0.2
        M = self.head_frame
        S = self.head_surf
        nth, nv = 22, 10
        zl = 0.06
        rows = []
        for j in range(nv + 1):
            v = j / nv
            z = 0.16 - (0.16 - zl + 0.10 * length) * v
            row = []
            for i in range(nth + 1):
                th = 70 + 220 * i / nth
                zz = max(zl, z)
                p = S.point(th, zz * h, 0.009 * h)
                if z < zl:
                    drop = (zl - z) * h
                    radial = M.vec(math.sin(math.radians(th)), -math.cos(math.radians(th)), 0)
                    p = p - M.z * drop + radial * (drop * 0.25 * spread)
                row.append(p)
            rows.append(row)

        def fn(u, v):
            i, j = u * nth, v * nv
            i0, j0 = int(min(nth - 1, i)), int(min(nv - 1, j))
            a, b = i - i0, j - j0
            p00, p10 = rows[j0][i0], rows[j0][i0 + 1]
            p01, p11 = rows[j0 + 1][i0], rows[j0 + 1][i0 + 1]
            return (p00 * (1 - a) + p10 * a) * (1 - b) + (p01 * (1 - a) + p11 * a) * b
        return [core.surface(fn, nu=nth, nv=nv, thickness=0.014 * h, color=color, name="hair_long")]

    def _ponytail(self, color, length):
        h = self.hs / 0.2
        M = self.head_frame
        p, n = self.head_point(180, 0.11 / 0.205, 0.006 * h)
        pts = [p, p + n * 0.02 * h + M.vec(0, 0, -0.02 * h), p + n * 0.03 * h + M.vec(0, 0, -0.07 * h * length),
               p + n * 0.025 * h + M.vec(0, 0, -0.12 * h * length)]
        return [sausage(pts, [0.018 * h, 0.02 * h, 0.016 * h, 0.006 * h], seg=10, res=4, color=color, name="ponytail"),
                ring_band(p + n * 0.008 * h, n, 0.014 * h, None, 0.01 * h, 0.003 * h, color=scale_c(color, 0.7))]

    def head_shell(self, h_range=(0.3, 1.0), off=0.01, color=(0.2, 0.2, 0.2), nth=32, flare=None, name="shell",
                   th_range=None, thick=0.004):
        """Helmet / hood / cap shell hugging the head (h fractions 0 chin .. 1 crown, off = distance).
        flare(h) -> extra offset (e.g. Vader's flared helmet skirt). th_range=(a, b) makes an open
        patch (e.g. a hood with an open face: th_range=(40, 320))."""
        hsc = self.hs / 0.2
        S = self.head_surf
        zt = 0.205 * hsc
        h0, h1 = h_range
        if th_range is None:
            nv = 14
            rows = []
            for j in range(nv + 1):
                hh = h0 + (h1 - h0) * j / nv
                hh = min(hh, 0.995)
                o = off + (flare(hh) if flare else 0.0)
                rows.append([S.point(360.0 * i / nth, hh * zt, o) for i in range(nth)])
            top = S.point(0, zt, off) if h1 >= 0.99 else True
            return grid_mesh(rows, name, color, True, None, top)
        return surface_patch(S, (h0 * zt, min(h1, 0.995) * zt), th_range, off=off, thick=thick, nu=nth, nv=14,
                             color=color, name=name)


def _inside_caps(p, caps, margin):
    for (pa, pb, cr) in caps:
        ab = pb - pa
        t = _clamp((p - pa).dot(ab) / max(1e-12, ab.length_squared), 0.0, 1.0)
        if (p - (pa + ab * t)).length < cr + margin:
            return True
    return False


def _radial_clear(c, dirv, r, caps, margin, step=0.003, max_steps=60):
    """Smallest radius >= r along c + dirv * r that is outside all capsules (+margin)."""
    for _ in range(max_steps):
        if not _inside_caps(c + dirv * r, caps, margin):
            return r
        r += step
    return r


def _ik2(root, target, l1, l2, pole):
    """2-bone IK: returns (mid joint, end) positions. pole = direction the mid joint bends toward."""
    d = target - root
    dist = d.length
    dn = d.normalized() if dist > 1e-7 else V((0, 0, -1))
    dist = _clamp(dist, abs(l1 - l2) + 1e-4, (l1 + l2) * 0.9995)
    ca = _clamp((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1.0, 1.0)
    sa = math.sqrt(max(0.0, 1 - ca * ca))
    pv = V(pole) - dn * V(pole).dot(dn)
    if pv.length < 1e-6:
        pv = _perp(dn)
    pv.normalize()
    mid = root + dn * (ca * l1) + pv * (sa * l1)
    return mid, root + dn * dist


class Limb:
    """Solved 2-bone limb (arm or leg): pts = [root, mid, end]; radius profile; mesh builder."""

    def __init__(self, kind, side, a, b, c, keys):
        self.kind, self.side = kind, side
        self.pts = [V(a), V(b), V(c)]
        self.L1 = (b - a).length
        self.L2 = (c - b).length
        self.L = self.L1 + self.L2
        self.se = self.L1 / self.L
        up, lo = keys
        rows = [(t * self.se, r) for t, r in up] + [(self.se + t * (1 - self.se), r) for t, r in lo[1:]]
        # the mid key (joint) blends both segment definitions
        self.rk = Keys(rows)

    def radius(self, s):
        return self.rk(_clamp(s, 0.0, 1.0))

    def at(self, s):
        d = _clamp(s, 0.0, 1.0) * self.L
        if d <= self.L1:
            return self.pts[0].lerp(self.pts[1], d / max(1e-9, self.L1))
        return self.pts[1].lerp(self.pts[2], (d - self.L1) / max(1e-9, self.L2))

    def axis(self, s):
        return ((self.pts[1] - self.pts[0]) if s * self.L <= self.L1 else (self.pts[2] - self.pts[1])).normalized()

    def s_at(self, p):
        return self.param(p)[0]

    def param(self, p, lat=None, fwd=None):
        """(s, out, front) for a world point: s = 0..1 along the limb; out / front = unit radial
        direction dotted with the lateral (outward) / forward axes (projected off the limb axis)."""
        p = V(p)
        best = None
        acc = 0.0
        for a, b, L in ((self.pts[0], self.pts[1], self.L1), (self.pts[1], self.pts[2], self.L2)):
            ab = b - a
            t = _clamp((p - a).dot(ab) / max(1e-12, ab.length_squared), 0.0, 1.0)
            q = a + ab * t
            d = (p - q).length
            if best is None or d < best[0]:
                best = (d, (acc + t * L) / self.L, q, ab.normalized())
            acc += L
        d, s, q, ax = best
        out = front = 0.0
        if d > 1e-9:
            r = (p - q) / d
            if lat is not None:
                la = V(lat) - ax * V(lat).dot(ax)
                if la.length > 1e-6:
                    out = r.dot(la.normalized())
            fw = V(fwd) if fwd is not None else V((0, -1, 0))
            fw = fw - ax * fw.dot(ax)
            if fw.length > 1e-6:
                front = r.dot(fw.normalized())
        return s, out, front

    def mesh(self, color, bag=1.0, name="limb", seg=14):
        a, b, c = self.pts
        # control points: straight segments with a filleted joint
        cps = [a, a.lerp(b, 0.4), a.lerp(b, 0.82), b, b.lerp(c, 0.18), b.lerp(c, 0.6), c]
        ss = [0.0, 0.4 * self.se, 0.82 * self.se, self.se, self.se + 0.18 * (1 - self.se),
              self.se + 0.6 * (1 - self.se), 1.0]
        rad = [self.radius(s) * bag for s in ss]
        return sausage(cps, rad, seg=seg, res=3, color=color, name=name)

    def band(self, s, width, thick, color, flare=0.0):
        c = self.at(s)
        return ring_band(c, self.axis(s), self.radius(s) * 1.04 + 0.001, None, width, thick, color=color,
                         name="cuff", flare=flare)

    def capsules(self, margin=1.0):
        out = []
        n = 6
        for i in range(n):
            s0, s1 = i / n, (i + 1) / n
            out.append((self.at(s0), self.at(s1), max(self.radius(s0), self.radius(s1)) * margin))
        return out


# ============================================================================================
# Clothing kit (module functions; each takes the posed Figure)
# ============================================================================================
def belt(fig, color, dz=None, width=0.024, thick=0.007, buckle=None, buckle_size=(0.026, 0.02),
         pouches=(), pouch_color=None, nth=36, tilt=0.0, hang=None):
    """Belt hugging the torso at height dz above the hip joint (default: the outfit's belt line).
    buckle: colour (or None). pouches: list of theta angles (deg; 0 front, +90 figure's left) or
    (theta, (w, d, h)) tuples (half sizes) for boxy pouches / capsules. tilt: drop toward the
    front (x0.001 units). hang=("r"|"l", drop): gun-belt style, lower on one hip."""
    k = fig.k
    dz = fig.outfit.get("belt_dz", 0.075 * k) if dz is None else dz * k
    w = width * k
    S = fig.torso
    hs, hd = (-1 if hang[0] == "r" else 1, hang[1]) if hang else (0, 0.0)

    def drop(th):
        a = math.radians(th)
        return tilt * 0.001 * k * (0.5 + 0.5 * math.cos(a)) + hd * k * max(0.0, hs * math.sin(a)) ** 1.5
    fig._belt_drop = drop
    prof = [(-0.5, 0.25), (-0.4, 1.0), (0.4, 1.0), (0.5, 0.25)]
    rows = []
    for t, o in prof:
        row = []
        for i in range(nth):
            th = 360.0 * i / nth
            row.append(S.point(th, dz + t * w - drop(th), thick * k * o))
        rows.append(row)
    parts = [grid_mesh(rows, "belt", _col(color), True, None, None)]
    if buckle is not None:
        a = fig._surf_anchor(0, dz - drop(0), thick * k)
        bw, bh = buckle_size
        bx = core.box(bw * k, 0.008 * k, bh * k, color=_col(buckle), bevel=0.002 * k, name="buckle")
        bx.obj.matrix_basis = a.frame().matrix() @ Matrix.Translation(V((0, 0.002 * k, 0)))
        parts.append(bx)
    pc = _col(pouch_color) if pouch_color is not None else scale_c(_col(color), 1.15)
    for pz in pouches:
        if isinstance(pz, (tuple, list)):
            th, size = pz
        else:
            th, size = pz, (0.014, 0.010, 0.016)
        dd = dz - 0.004 * k - drop(th)
        fr = fig._surf_anchor(th, dd, thick * k).frame()
        sw, sd, sh = size
        parts.append(blob(fr.point(0, sd * k * 0.7, 0), (sw * k, sd * k, sh * k), fr, n=3.4, nz=3.0, seg=10, rings=6,
                          color=pc, name="pouch"))
    return parts


def collar(fig, color, height=0.03, thick=0.006, open_front=0.0, flare=0.25, nth=28, radius=1.0, drop=0.0):
    """Stand-up collar around the neck base (Han's high collar, uniforms, Jedi tunic neck).
    open_front: gap at the front (deg). flare: widening toward the top. drop: lower the front (V)."""
    k = fig.k
    nb = fig.neck_base
    R = fig._spine_rot(fig.neck_dz)
    r0 = 0.037 * k * fig.p["neck"] * radius
    closed = not open_front
    n = nth if closed else nth + 1
    a0 = math.radians(open_front / 2)
    rows = []
    for (hz, o) in [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)]:
        row = []
        for i in range(n):
            th = TAU * i / nth if closed else a0 + (TAU - 2 * a0) * i / nth
            r = r0 * (1 + flare * hz) + thick * k * o
            fz = -drop * k * max(0.0, math.cos(th)) ** 2
            row.append(nb + R @ V((math.sin(th) * r, -math.cos(th) * r * 1.05 + 0.004 * k,
                                   hz * height * k - 0.006 * k + fz)))
        rows.append(row)
    return [grid_mesh(rows, "collar", _col(color), closed, None, None)]


def torso_patch(fig, color, dz=(0.08, 0.27), theta=(-60, 60), off=0.006, thick=0.004, nu=20, nv=12, bulge=None,
                name="patch"):
    """Overlay on the torso (vest panels, jackets, armour plates, tabards, tunic flaps).
    dz=(lo, hi) heights above the hip joint (x figure height); theta=(a, b) degrees (0 front, +90 left,
    180 back); each bound may be fn(dz_unscaled) -> deg for shaped edges (V-necks, wraps)."""
    k = fig.k
    ta, tb = theta
    fa = (lambda h: ta(h / k)) if callable(ta) else ta
    fb = (lambda h: tb(h / k)) if callable(tb) else tb
    return [surface_patch(fig.torso, (dz[0] * k, dz[1] * k), (fa, fb), off * k, thick * k, nu, nv, _col(color),
                          name, bulge=bulge)]


def vest(fig, color, open_angle=18.0, dz=(0.06, 0.27), off=0.007, thick=0.005, back=True):
    """Open-front vest/waistcoat: covers the torso from dz[0] to dz[1] except a front opening that
    widens toward the neck (open_angle deg at the bottom; doubles at the top)."""
    def lo(h):
        return open_angle * (0.7 + 0.9 * smoothstep(0.12, 0.27, h))
    return torso_patch(fig, color, dz, (lambda h: lo(h), lambda h: 360 - lo(h)), off, thick, nu=36, nv=12,
                       name="vest")


def robe(fig, color, top=0.07, bottom=0.0, flare=1.0, folds=0.006, nfolds=9, th_range=None,
         margin=0.012, nth=36, nv=12, back_trail=0.0, front_cut=0.0, sway=(0.0, 0.0), thick=0.005,
         shape=1.0, fuller_back=0.12, loose=0.006, hip_dz=0.0):
    """Skirt / tunic skirt / robe / gown from the torso at height `top` (above the hip joint) down to
    world z = `bottom` (x figure scale). Above `hip_dz` the cloth hugs the torso (offset `loose`);
    below it eases out to the hem ring of radius ~0.17*flare (never tighter than the hips).
    folds / nfolds: hem fold ripples. th_range=(a, b): open robe (deg, e.g. (35, 325) = open front).
    back_trail: hem reaches further back; front_cut: hem raised at the front; sway=(dx, dy): hem
    shift (motion). shape: >1 stays narrow longer (column), <1 flares sooner (A-line).
    The cloth is pushed out of the leg capsules so wide stances drape over the knees."""
    k = fig.k
    S = fig.torso
    P = fig.pelvis
    dz_top, dz_hip = top * k, min(top, hip_dz) * k
    z_hip = S.point(0, dz_hip).z
    z_bot = bottom * k
    hem_r = 0.17 * flare * k
    a0, a1 = th_range if th_range else (0.0, 360.0)
    closed = th_range is None
    cols = nth if closed else nth + 1
    legs = []
    for side in "rl":
        legs += fig.legs[side].capsules(1.0)
    # rows: hugging part (torso dz_top -> dz_hip) then the skirt (z_hip -> z_bot).
    # Each row = centre + per-column (radial dir, radius) so we can clear the legs and slope-limit.
    n_hug = max(2, int(round((dz_top - dz_hip) / (0.018 * k))) + 1) if dz_top > dz_hip else 1
    R = []          # list of (centre, [dir], [r], z)
    ths = [a0 + (a1 - a0) * i / nth for i in range(cols)]
    for j in range(n_hug):
        dz = dz_top + (dz_hip - dz_top) * (j / (n_hug - 1) if n_hug > 1 else 1.0)
        c = fig.spine_point(dz)
        dirs, rs = [], []
        for th in ths:
            p = S.point(th, dz, loose * k)
            d = V((p.x - c.x, p.y - c.y, 0.0))
            dirs.append(d.normalized() if d.length > 1e-6 else V((0, -1, 0)))
            rs.append(d.length)
        R.append((V((c.x, c.y, S.point(0, dz).z)), dirs, rs))
    c_hip, hip_dirs, hip_rs = R[-1]
    for j in range(1, nv + 1):
        v = j / nv
        z = c_hip.z + (z_bot - c_hip.z) * v
        c = V((c_hip.x + (P.x - c_hip.x) * v, c_hip.y + (P.y - c_hip.y) * v, z))
        c += V((sway[0] * k, sway[1] * k, 0.0)) * v
        rs = []
        for i, th in enumerate(ths):
            tr = math.radians(th)
            r_hip = hip_rs[i]
            rr = max(r_hip * 1.02, hem_r * (1.0 + fuller_back * (-math.cos(tr))))
            e = 1.0 - (1.0 - v) ** 2
            r = r_hip + (rr - r_hip) * (v ** shape * 0.6 + e * 0.4)
            r += folds * k * math.sin(nfolds * tr + 0.6) * v
            r += back_trail * k * max(0.0, -math.cos(tr)) ** 2 * v
            rs.append(r)
        R.append((c, hip_dirs, rs))
    # clear the legs (all rows) ...
    for j, (c, dirs, rs) in enumerate(R):
        for i in range(cols):
            rs[i] = _radial_clear(c, dirs[i], rs[i], legs, margin * k)
    # ... then slope-limit upward so steps become smooth cones (no shelves)
    for _ in range(2):
        for j in range(len(R) - 2, -1, -1):
            c, dirs, rs = R[j]
            cn, _, rn = R[j + 1]
            dzv = abs(c.z - cn.z)
            for i in range(cols):
                rs[i] = max(rs[i], rn[i] - 1.1 * dzv)
    rows = []
    for j, (c, dirs, rs) in enumerate(R):
        row = []
        for i, th in enumerate(ths):
            hz = c.z
            if j >= n_hug:
                hz += front_cut * k * max(0.0, math.cos(math.radians(th))) ** 2 * ((j - n_hug + 1) / nv)
            p = c + dirs[i] * rs[i]
            row.append(V((p.x, p.y, hz)))
        rows.append(row)
    rows.reverse()                       # bottom -> top so normals face outward
    part = grid_mesh(rows, "robe", _col(color), closed, None, None)
    m = part.obj.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = thick * k
    m.offset = -1.0
    m.use_even_offset = True
    return [part]


def cape(fig, color, top_dz=0.262, bottom=0.02, width=110.0, flare=1.0, folds=0.01, nfolds=7, thick=0.006,
         lift=0.0, margin=0.015, nu=30, nv=18, inner=None):
    """Cape hanging from the shoulders to z=`bottom`, covering theta in [180-width, 180+width] (deg,
    180 = back; width 110 wraps to the front of the shoulders). flare: hem spread. folds: depth.
    Collides with the torso and limbs so arms/legs push it out. inner: lining colour (unused for vertex
    colours -- both sides share `color`)."""
    k = fig.k
    S = fig.torso
    a0, a1 = 180 - width, 180 + width
    P = fig.pelvis
    caps = []
    for side in "rl":
        caps += fig.legs[side].capsules(1.0)
        caps += fig.arms[side].capsules(1.0)
    top_pts = [S.point(a0 + (a1 - a0) * i / nu, top_dz * k, 0.01 * k) for i in range(nu + 1)]
    zt = sum(p.z for p in top_pts) / len(top_pts)
    rows = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = i / nu
            th = a0 + (a1 - a0) * u
            tr = math.radians(th)
            tp = top_pts[i]
            # hem curve: wider, behind
            spread = (0.16 + 0.1 * flare) * k
            hr = spread * (1.0 + 0.2 * math.cos((u - 0.5) * math.pi))
            fold = folds * k * math.sin(nfolds * math.pi * u * 2 + 0.3) * v ** 0.8
            hx = P.x + math.sin(tr) * (hr + fold) * 1.05
            hy = P.y - math.cos(tr) * (hr + fold) + 0.05 * k * flare
            hz = bottom * k + lift * k * abs(u - 0.5) * 2
            hem = V((hx, hy, hz))
            e = v ** 0.9
            p = tp.lerp(hem, e)
            p.z = tp.z + (hem.z - tp.z) * v
            # bulge outward over the back/buttocks
            p = fig.torso_push(p, margin * k)
            for (a, b, r) in caps:
                ab = b - a
                t = _clamp((p - a).dot(ab) / max(1e-12, ab.length_squared), 0, 1)
                q = a + ab * t
                d = p - q
                rr2 = r + margin * k
                if 1e-6 < d.length < rr2:
                    p = q + d.normalized() * rr2
            row.append(p)
        rows.append(row)

    def fn(u, v):
        i = u * nu
        j = v * nv
        i0, j0 = int(min(nu - 1, i)), int(min(nv - 1, j))
        a, b = i - i0, j - j0
        p00, p10 = rows[j0][i0], rows[j0][i0 + 1]
        p01, p11 = rows[j0 + 1][i0], rows[j0 + 1][i0 + 1]
        return (p00 * (1 - a) + p10 * a) * (1 - b) + (p01 * (1 - a) + p11 * a) * b
    return [core.surface(fn, nu=nu, nv=nv, thickness=thick * k, color=_col(color), name="cape")]


def holster(fig, side="r", color="#4a3020", gun="#2c2d31", dz=0.02, drop=0.07, with_gun=True):
    """Hip holster hanging from the belt on side 'r' or 'l' (gun butt sticking out)."""
    k = fig.k
    s = -1 if side == "r" else 1
    an = fig._surf_anchor(s * 95, dz * k, 0.012 * k)
    top = an.pos
    out = an.normal
    down = V((0, 0, -1))
    fw = V((0, -1, 0))
    parts = []
    c = top + down * (drop * 0.5 * k) + out * 0.012 * k
    parts.append(blob(c, (0.016 * k, 0.012 * k, drop * 0.55 * k), (fw, out, V((0, 0, 1))), n=3.0, seg=12, rings=8,
                      color=_col(color), name="holster"))
    parts.append(sausage([top + out * 0.006 * k + fw * 0.01 * k, c + fw * 0.012 * k + out * 0.01 * k],
                         0.004 * k, seg=6, color=_col(color), name="strap"))
    if with_gun:
        g0 = top + out * 0.016 * k + V((0, 0.005 * k, 0.002 * k))
        parts.append(sausage([g0, g0 + V((0, 0.018 * k, 0.026 * k))], [0.009 * k, 0.008 * k], seg=8,
                             color=_col(gun), name="gun_butt"))
    # leg tie
    leg = fig.legs[side]
    lp = leg.at(0.3)
    parts.append(ring_band(lp, leg.axis(0.3), leg.radius(0.3) * fig.p["limbs"] ** 0 + 0.002 * k, None, 0.008 * k,
                           0.002 * k, color=_col(color), name="leg_tie"))
    return parts


def hood_down(fig, color, size=1.0):
    """Hood pushed back: a thick rolled cowl around the back of the neck/shoulders."""
    k = fig.k
    pts = []
    for i in range(9):
        th = 110 + 140 * i / 8
        p = fig.torso.point(th, 0.278 * k, 0.012 * k)
        pts.append(p + V((0, 0, 0.006 * k)) + (fig._spine_rot(0.28 * k) @ V((0, 0.012 * k, 0))) * math.sin(math.pi * i / 8))
    return [sausage(pts, [0.016 * k * size, 0.022 * k * size, 0.028 * k * size, 0.032 * k * size, 0.034 * k * size,
                          0.032 * k * size, 0.028 * k * size, 0.022 * k * size, 0.016 * k * size],
                    seg=12, res=3, color=_col(color), name="hood")]


def sleeve_bell(fig, side, color, start=0.75, flare=1.8, length=0.12):
    """Flared bell sleeve opening around the forearm from s=start (e.g. Leia's gown, Jedi robes)."""
    k = fig.k
    arm = fig.arms[side]
    a = arm.at(start)
    ax = arm.axis(start)
    b = a + ax * (length * k)
    r0 = arm.radius(start) * 1.1
    rows = []
    seg = 18
    side_v = _perp(ax)
    o = ax.cross(side_v)
    nv = 5
    for j in range(nv + 1):
        t = j / nv
        c = a.lerp(b, t)
        r = r0 * (1 + (flare - 1) * t ** 1.4)
        droop = V((0, 0, -0.012 * k * t * t))
        rows.append([c + droop + side_v * (math.cos(TAU * i / seg) * r) + o * (math.sin(TAU * i / seg) * r) for i in range(seg)])
    p = grid_mesh(rows, "sleeve", _col(color), True, None, None)
    m = p.obj.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = 0.004 * k
    return [p]


def pistol(fig, side="r", style="dl44", color="#2b2c31", accent="#55585f", scale=1.0):
    """Blaster pistol held in fig's `side` fist (pose that hand with shape "fist"). The handle runs
    through the fist along the hand's thumb axis, the barrel points along the hand's finger axis
    (with a straight wrist that is the forearm direction -> aim by placing the hand / wrist_x).
    style: "dl44" (Han: long barrel, flash hider, top scope) | "defender" (Leia: compact sporting
    blaster) | "plain". Returns (parts, muzzle_point)."""
    k = fig.k * scale
    g = fig.grip(side)
    fr = g.frame
    X, Pn, Z = fr.x, fr.y, fr.z
    G = g.pos
    c, ac = _col(color), _col(accent)
    parts = []
    hx = (X - Z * 0.25).normalized()                 # handle raked back a little
    parts.append(sausage([G - hx * 0.024 * k, G + hx * 0.026 * k], [0.0105 * k, 0.0115 * k], seg=8, res=2,
                         color=scale_c(c, 1.15), flat=(1.0, 0.75), up=Z, name="pistol_grip"))
    top = G + X * 0.036 * k
    if style == "dl44":
        L = 0.15
        parts.append(blob(top + Z * 0.012 * k, (0.012 * k, 0.014 * k, 0.04 * k), (X, Pn, Z), n=2.6, seg=12, rings=8,
                          color=c, name="pistol_body"))
        b0 = top + Z * 0.04 * k - X * 0.002 * k
        b1 = top + Z * (L * 0.82) * k - X * 0.002 * k
        parts.append(sausage([b0, b1], 0.0068 * k, seg=10, res=2, color=c, name="barrel", caps=False))
        parts.append(core.cylinder(0.0095 * k, 0.03 * k, seg=12, color=scale_c(c, 0.9), r2=0.0115 * k,
                                   name="flash_hider"))
        # orient the flash hider along Z at the muzzle
        fz, fx = Z, X
        fy = fz.cross(fx)
        parts[-1].obj.matrix_basis = Frame.from_axes(b1 - Z * 0.004 * k, fx, fy, fz).matrix()
        sc0 = top + X * 0.016 * k - Z * 0.012 * k + Pn * 0.004 * k
        parts.append(sausage([sc0, sc0 + Z * 0.06 * k], [0.0062 * k, 0.0068 * k], seg=8, res=2, color=ac,
                             name="scope"))
        parts.append(blob(top - Z * 0.022 * k + X * 0.002 * k, (0.008 * k, 0.010 * k, 0.012 * k), (X, Pn, Z), n=2.4,
                          seg=8, rings=6, color=ac, name="hammer"))
        muzzle = b1 + Z * 0.03 * k
    elif style == "defender":
        parts.append(blob(top + Z * 0.016 * k, (0.010 * k, 0.012 * k, 0.034 * k), (X, Pn, Z), n=2.4, seg=12, rings=8,
                          color=c, name="pistol_body"))
        b0 = top + Z * 0.04 * k - X * 0.003 * k
        b1 = b0 + Z * 0.035 * k
        parts.append(sausage([b0, b1], [0.0075 * k, 0.0055 * k], seg=10, res=2, color=ac, name="barrel"))
        parts.append(blob(top - Z * 0.012 * k + X * 0.006 * k, (0.006 * k, 0.008 * k, 0.012 * k), (X, Pn, Z), seg=8,
                          rings=6, color=ac, name="sight"))
        muzzle = b1 + Z * 0.006 * k
    else:
        parts.append(blob(top + Z * 0.02 * k, (0.011 * k, 0.013 * k, 0.045 * k), (X, Pn, Z), n=2.8, seg=12, rings=8,
                          color=c, name="pistol_body"))
        muzzle = top + Z * 0.07 * k
        parts.append(sausage([top + Z * 0.05 * k, muzzle], 0.007 * k, seg=8, res=2, color=ac, name="barrel"))
    return parts, muzzle
