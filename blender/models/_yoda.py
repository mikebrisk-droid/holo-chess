"""Yoda (v2, Disney Infinity 3.0 sculpt style) — squat combat crouch, huge head, Force push with
the right hand, green saber raised up and back over the left shoulder.

Built from low-poly cages + edge creases + Subsurf (planar, chiselled forms) and Solidify cloth
panels with crisp thick hems."""
import math, random
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from holo.core import *
from holo import figure_kit as fk

META = {"id": "yoda", "name": "Yoda", "side": "light", "kind": "character",
        "piece": "b", "scale_bias": 0.75, "face_z": 0.48}
FINALIZE = {"budget": 32000, "ao_dist": 0.05, "ao_strength": 0.7, "curvature": 0.35}

SKIN = hexc("#8fa65a")
SKIN_DK = hexc("#66803e")
SKIN_LT = hexc("#a8bd74")
EAR_IN = hexc("#c6a585")
HAIR = hexc("#ecebe4")
ROBE_OUT = hexc("#d8c59d")       # light beige/tan outer robe
ROBE_OUT_IN = hexc("#a89272")    # its shadowed inside
ROBE_IN = hexc("#4e3725")        # dark brown inner robe
BELT = hexc("#7a5636")
CLAW = hexc("#e6dcc2")

LEAN = 0.12                      # forward lean of the upper body
Z0 = 0.14


def lean(p):
    p = V(p)
    if p.z > Z0:
        p.y -= (p.z - Z0) * LEAN
    return p


def skin_col(k=1.0):
    base = mottled(SKIN, 0.08, 30.0, 3, dark=SKIN_DK)

    def f(p, n):
        c = base(p, n)
        c = mix(c, SKIN_LT, max(0.0, n.z) * 0.18)
        return scale_c(c, k)
    return f


# ---------------------------------------------------------------------------------------
# Head
# ---------------------------------------------------------------------------------------
HEAD_RINGS = [  # z, half-width, depth front, depth back, y offset, squareness
    (0.362, 0.030, 0.024, 0.024, -0.072, 2.2),
    (0.372, 0.056, 0.045, 0.045, -0.062, 2.4),
    (0.392, 0.083, 0.07, 0.066, -0.046, 2.7),
    (0.418, 0.099, 0.09, 0.083, -0.033, 2.9),
    (0.448, 0.113, 0.102, 0.097, -0.022, 3.0),
    (0.478, 0.123, 0.106, 0.107, -0.014, 3.1),
    (0.508, 0.13, 0.105, 0.115, -0.008, 3.0),
    (0.534, 0.13, 0.099, 0.118, -0.004, 2.8),
    (0.556, 0.121, 0.09, 0.114, 0.0, 2.5),
    (0.575, 0.104, 0.077, 0.1, 0.003, 2.3),
    (0.59, 0.079, 0.059, 0.078, 0.005, 2.1),
    (0.6, 0.045, 0.034, 0.045, 0.006, 2.0),
]


def head_base():
    rings = []
    for (z, w, df, db, yo, pw) in HEAD_RINGS:
        r = fk.superellipse_ring(0.0, yo, z, w, df, db, n=16, power=pw)
        rings.append([lean(p) for p in r])
    h = fk.loft(rings, closed=True, cap0=True, cap1=True, subsurf=4, name="head",
                crease_rings=(), color=skin_col())
    return fk.bake(h)


def face_q(p):
    """Head-local 2D face coords (x, z) after removing the lean."""
    return V((p.x, 0.0, p.z))


def sculpt_face(h):
    hy = lean(V((0, 0, 0.48))).y
    lines = []
    for z0, half in ((0.536, 0.078), (0.551, 0.07), (0.565, 0.056)):
        lines.append(([V((x, 0, z0 + 1.0 * x * x)) for x in [half * (i / 3.0 - 1) for i in range(7)]], 0.0027, 0.0036))
    for sx in (-1, 1):
        lines.append(([V((sx * 0.011, 0, 0.503)), V((sx * 0.016, 0, 0.527))], 0.0022, 0.003))      # frown lines
        lines.append(([V((sx * 0.025, 0, 0.438)), V((sx * 0.034, 0, 0.42)), V((sx * 0.04, 0, 0.398))],
                      0.0028, 0.003))                                                          # nasolabial
        lines.append(([V((sx * 0.022, 0, 0.452)), V((sx * 0.046, 0, 0.444)), V((sx * 0.072, 0, 0.452))],
                      0.0024, 0.0024))                                                         # eye bags
    mouth = [V((x, 0, 0.402 - 9.0 * x * x)) for x in [0.031 * (i / 4.0 - 1) for i in range(9)]]
    lines.append((mouth, 0.0026, 0.0055))

    def fn(i, p, n):
        if n.y > -0.25 or p.y > hy - 0.03:
            return p
        q = face_q(p)
        d = 0.0
        for pts, wdt, dep in lines:
            d = min(d, fk.polyline_groove(q, pts, wdt, dep))
        x, z = p.x, p.z
        # lips: small upper overhang + pouty lower lip (frowning)
        if abs(x) < 0.034:
            d += 0.0026 * math.exp(-((z - (0.41 - 7.0 * x * x)) / 0.0045) ** 2) * (1 - (x / 0.034) ** 2)
            d += 0.0032 * math.exp(-((z - (0.392 - 5.0 * x * x)) / 0.0038) ** 2) * max(0.0, 1 - (x / 0.024) ** 2)
        # cheek pads
        for sx in (-1, 1):
            d += 0.006 * math.exp(-(((x - sx * 0.062) / 0.026) ** 2 + ((z - 0.43) / 0.02) ** 2))
        # heavy brow mass: gradual above, crisp shelf underneath, dipping between the eyes (frown)
        zb = 0.506 - 0.008 * math.exp(-(x / 0.024) ** 2) + 0.006 * (x / 0.1) ** 2
        t = z - zb
        prof = math.exp(-(t / 0.014) ** 2) if t > 0 else math.exp(-(t / 0.0032) ** 2)
        wx = 1.0 - smoothstep(0.085, 0.118, abs(x))
        d += 0.0125 * prof * wx * (0.75 + 0.25 * min(1.0, abs(x) / 0.03))
        # short flat nose with nostril dents
        nz = (z - 0.441) / 0.015
        nx = x / 0.024
        r4 = (nx * nx) ** 2 + (nz * nz) ** 2
        d += 0.012 * math.exp(-r4 * 1.6)
        for sx in (-1, 1):
            d -= 0.0045 * math.exp(-(((x - sx * 0.0095) / 0.0042) ** 2 + ((z - 0.4335) / 0.0034) ** 2))
        return p + n * d
    fk.sculpt(h, fn)
    return h


def head():
    h = sculpt_face(head_base())
    verts, faces = fk.mesh_lists(h)
    bvh = BVHTree.FromPolygons(verts, faces)

    def hit(x, z):
        loc, nrm, _, _ = bvh.ray_cast(V((x, -1.0, z)), V((0, 1, 0)), 3.0)
        return loc, nrm
    parts = [fk.decimate(h, 9000)]
    sk = skin_col()
    # --- big eyes with heavy drooping upper lids
    for sx in (-1, 1):
        loc, nrm = hit(sx * 0.047, 0.479)
        r = 0.029
        c = loc - nrm * 0.014
        parts += fk.eye(c, look=(sx * 0.08, -1, -0.1), r=r, sclera=hexc("#ebe4c6"),
                        iris=hexc("#77702a"), iris_frac=0.7, pupil_frac=0.5, iris_flat=0.22, highlight=False)
        lid_n = V((sx * 0.42, -0.12, 1.0))
        th = 0.0045
        parts.append(fk.bisect_shell(r * 1.085 + th, c, lid_n, offset=0.0, seg=14, rings=10, color=skin_col(0.95),
                                     thickness=th, subsurf=1, name="lid"))
        parts.append(fk.bisect_shell(r * 1.06, c, V((sx * -0.1, -0.3, -1.0)), offset=r * 0.62, seg=12, rings=8,
                                     color=skin_col(0.97), thickness=0.004, subsurf=1, name="lowlid"))
    # --- ears
    for sx in (-1, 1):
        parts.append(fk.decimate(fk.bake(ear(sx)), 1300))
    # --- a few wisps of white hair at the sides / back
    rng = random.Random(4)
    for k in range(9):
        side = -1 if k % 2 else 1
        a = math.radians(rng.uniform(25, 150)) * side
        z = rng.uniform(0.515, 0.57)
        base = lean(V((math.sin(a) * 0.118, 0.01 + math.cos(a) * 0.1, z)))
        out = V((math.sin(a), math.cos(a) * 0.6, 0.15)).normalized()
        L = rng.uniform(0.035, 0.06)
        pts = bezier_pts([base, base + out * L * 0.5 + V((0, 0, 0.01)), base + out * L + V((0, 0, -0.006))], 6)
        parts.append(tube(pts, [0.004, 0.0036, 0.003, 0.0024, 0.0016, 0.001], seg=5, color=HAIR, name="hair"))
    return parts


def ear(sx):
    """Wide angular leaf ear, drooping slightly outward, cupped, with a crisp thick rim."""
    root = lean(V((sx * 0.108, 0.014, 0.502)))
    A = V((sx * 1.0, 0.12, -0.15)).normalized()
    B = (V((0, 0, 1)) - A * A.z).normalized()
    N = A.cross(B).normalized() * sx            # front-facing side
    if N.y > 0:
        N = -N
    L = 0.2
    us = [0.0, 0.1, 0.26, 0.44, 0.62, 0.78, 0.9]
    top = [0.04, 0.058, 0.066, 0.06, 0.044, 0.025, 0.008]
    bot = [-0.034, -0.048, -0.056, -0.052, -0.04, -0.026, -0.012]
    nv = 5
    verts, faces = [], []
    for i, u in enumerate(us):
        for k in range(nv):
            t = k / (nv - 1)
            vv = bot[i] + (top[i] - bot[i]) * t
            across = 2 * t - 1
            cup = -0.016 * (1 - across * across) * math.sin(math.pi * min(1.0, u * 1.05)) * (1 - 0.3 * u)
            verts.append(root + A * (u * L) + B * vv + N * cup)
    for i in range(len(us) - 1):
        for k in range(nv - 1):
            a = i * nv + k
            faces.append([a, a + nv, a + nv + 1, a + 1])
    tip = root + A * L + B * (-0.004) + N * (-0.002)
    verts.append(tip)
    ti = len(verts) - 1
    last = (len(us) - 1) * nv
    for k in range(nv - 1):
        faces.append([last + k, ti, last + k + 1])
    # crease the outline so the thick rim stays crisp and angular
    pairs = []
    for i in range(len(us) - 1):
        pairs += [(i * nv, (i + 1) * nv), (i * nv + nv - 1, (i + 1) * nv + nv - 1)]
    pairs += [(last, ti), (last + nv - 1, ti)]
    if sx < 0:
        faces = [f[::-1] for f in faces]
    p = fk.cage(verts, faces, creases=pairs, crease=0.7, subsurf=2, solidify=0.011, name="ear",
                auto_orient=False)
    sk = skin_col()

    def col(pos, n):
        q = pos - root
        u = q.dot(A) / L
        c = sk(pos, n)
        if n.dot(N) > 0.2 and 0.05 < u < 0.86:
            # inner ear, keep a green border near the outline
            ui = max(0, min(len(us) - 2, int(u / 0.9 * (len(us) - 1))))
            vv = q.dot(B)
            t_top, t_bot = top[ui] * 0.72, bot[ui] * 0.72
            if t_bot < vv < t_top:
                c = mix(c, EAR_IN, 0.85)
        return c
    p.color = col
    return p


# ---------------------------------------------------------------------------------------
# Robes
# ---------------------------------------------------------------------------------------
def ring_at(z, w, df, db, yo, thetas, radial=None):
    out = []
    for j, th in enumerate(thetas):
        s, c = math.sin(th), math.cos(th)
        e = 2.0 / 2.4
        x = w * math.copysign(abs(s) ** e, s)
        y = yo - (df if c > 0 else db) * math.copysign(abs(c) ** e, c)
        k = radial(j) if radial else 1.0
        out.append(V((x * k, yo + (y - yo) * k, z)))
    return out


def robe_out_col():
    def f(p, n):
        axis = V((0.0, lean(V((0, 0, p.z))).y, p.z))
        r = p - axis
        r.z = 0
        inside = r.length > 1e-6 and n.dot(r.normalized()) < -0.2
        c = ROBE_OUT_IN if inside else mix(ROBE_OUT, ROBE_OUT_IN, max(0.0, -n.z) * 0.35)
        return c
    return f


def inner_robe():
    P = []
    # torso
    rings = []
    for (z, w, df, db, yo) in ((0.13, 0.095, 0.08, 0.08, 0.0), (0.2, 0.102, 0.085, 0.08, -0.008),
                               (0.27, 0.112, 0.088, 0.08, -0.016), (0.32, 0.12, 0.082, 0.076, -0.024),
                               (0.355, 0.1, 0.066, 0.066, -0.03), (0.375, 0.06, 0.045, 0.045, -0.036)):
        rings.append([lean(p) for p in fk.superellipse_ring(0, yo, z, w, df, db, n=12, power=2.6)])
    P.append(fk.decimate(fk.bake(fk.loft(rings, closed=True, cap0=True, cap1=True, subsurf=2, color=ROBE_IN,
                                         name="torso")), 1000))
    # crossed chest flap (layered panel with a thick edge): from the left shoulder down to the right hip
    flap = []
    for t in range(6):
        f = t / 5
        z = 0.355 - 0.15 * f
        xa = 0.075 - 0.13 * f
        xb = xa + 0.06
        row = []
        for xx in (xa, (xa + xb) / 2, xb):
            # sit on the torso front
            w = 0.112
            yy = -0.088 * math.sqrt(max(0.05, 1 - (xx / w) ** 2)) - 0.016 - 0.006
            row.append(lean(V((xx, yy, z))))
        flap.append(row)
    P.append(fk.loft(flap, closed=False, subsurf=2, solidify=0.006, color=scale_c(ROBE_IN, 1.12), name="flap",
                     flip=True))
    # belt / sash
    b0 = [lean(p) for p in fk.superellipse_ring(0, -0.008, 0.188, 0.108, 0.091, 0.086, n=16, power=2.6)]
    b1 = [lean(p) for p in fk.superellipse_ring(0, -0.009, 0.214, 0.11, 0.093, 0.088, n=16, power=2.6)]
    P.append(fk.loft([b0, b1], closed=True, cap0=True, cap1=True, subsurf=2, color=BELT,
                     crease_rings=(0, 1), crease=0.8, name="belt"))
    # skirt with angular hem points
    n = 14
    thetas = [2 * math.pi * j / n for j in range(n)]
    rows = []
    spec = [(0.205, 0.106, 0.09, 0.086, -0.008), (0.16, 0.138, 0.112, 0.1, -0.01), (0.11, 0.168, 0.13, 0.115, -0.008)]
    for (z, w, df, db, yo) in spec:
        rows.append([lean(p) for p in ring_at(z, w, df, db, yo, thetas,
                                              radial=lambda j, z=z: 1.0 + (0.05 if j % 2 else -0.02) * smoothstep(0.2, 0.1, z))])
    hem = ring_at(0.0, 0.185, 0.14, 0.125, -0.006, thetas, radial=lambda j: 1.07 if j % 2 else 0.98)
    hem = [lean(V((p.x, p.y, 0.05 if j % 2 else 0.08))) for j, p in enumerate(hem)]
    rows.append(hem)
    ridge = [j for j in range(n) if j % 2]
    P.append(fk.decimate(fk.bake(fk.loft(rows, closed=True, subsurf=2, solidify=0.008, color=ROBE_IN,
                                         crease_cols=ridge, crease=0.75, name="skirt", flip=True)), 2200))
    return P


def outer_robe():
    """Light beige open-front coat: flaring creased panels, angular hem points, thick edges."""
    n = 17
    th0, th1 = math.radians(42), math.radians(318)
    thetas = [th0 + (th1 - th0) * j / (n - 1) for j in range(n)]
    spec = [(0.372, 0.108, 0.078, 0.08, -0.022), (0.338, 0.14, 0.095, 0.097, -0.02),
            (0.27, 0.152, 0.1, 0.104, -0.012), (0.2, 0.168, 0.11, 0.118, -0.002),
            (0.13, 0.188, 0.124, 0.138, 0.01)]
    rows = []
    for (z, w, df, db, yo) in spec:
        k = smoothstep(0.34, 0.1, z)
        rows.append([lean(p) for p in ring_at(z, w, df, db, yo, thetas,
                                              radial=lambda j, k=k: 1.0 + (0.07 * k if j % 2 else -0.02 * k))])
    hem = ring_at(0.0, 0.22, 0.142, 0.17, 0.022, thetas, radial=lambda j: 1.12 if j % 2 else 0.97)
    hem_z = []
    for j in range(n):
        if j in (0, n - 1):
            hem_z.append(0.085)
        else:
            hem_z.append(0.045 if j % 2 else 0.098)
    hem = [lean(V((p.x, p.y, hem_z[j]))) for j, p in enumerate(hem)]
    rows.append(hem)
    ridge = [j for j in range(n) if j % 2]
    p = fk.loft(rows, closed=False, subsurf=2, solidify=0.011, color=robe_out_col(), crease_cols=ridge,
                crease=0.85, name="coat", flip=True)
    return fk.decimate(fk.bake(p), 3600)


def collar():
    """Thick folded hood/collar of the outer robe around the neck, open in a V at the front."""
    n = 18
    secs = [(0.0, 0.072, 0.06, 0.37), (0.0, 0.108, 0.094, 0.394), (0.0, 0.158, 0.126, 0.362),
            (0.0, 0.138, 0.11, 0.342)]
    verts = []
    for (_, w, d, z) in secs:
        for j in range(n):
            th = 2 * math.pi * j / n
            s, c = math.sin(th), math.cos(th)
            x = w * s
            y = -d * c - 0.024
            front = max(0.0, c) ** 3
            zz = z - 0.045 * front
            verts.append(lean(V((x, y * (1 - 0.18 * front), zz))))
    faces = []
    m = len(secs)
    for i in range(m):
        i2 = (i + 1) % m
        for j in range(n):
            j2 = (j + 1) % n
            faces.append([i * n + j, i * n + j2, i2 * n + j2, i2 * n + j])
    pairs = []
    for i in (1, 2):
        for j in range(n):
            pairs.append((i * n + j, i * n + (j + 1) % n))
    return fk.decimate(fk.bake(fk.cage(verts, faces, creases=pairs, crease=0.8, subsurf=2, color=robe_out_col(),
                                       name="collar")), 1500)


def sleeve(path, radii):
    def shape(i, j, a):
        return 1.0 + (0.12 if (i == len(path) - 1 and j % 2 == 0) else 0.0)
    rings = fk.path_rings(path, radii, seg=10, shape=shape)
    # bell droop: lower half of the cuff ring hangs further out along the arm
    d = (V(path[-1]) - V(path[-2])).normalized()
    cuff = rings[-1]
    cen = V(path[-1])
    for j, q in enumerate(cuff):
        if (q - cen).z < 0:
            cuff[j] = q + d * 0.02 * (-(q - cen).z / (radii[-1] + 1e-6)) + V((0, 0, -0.006))
    return fk.decimate(fk.bake(fk.loft(rings, closed=True, subsurf=2, solidify=0.008, color=robe_out_col(),
                                       crease_rings=(len(rings) - 1,), crease=0.6, name="sleeve")), 1600)


# ---------------------------------------------------------------------------------------
# Arms, hands, saber
# ---------------------------------------------------------------------------------------
def push_hand(wrist, palm_c, palm_n, finger_up, medial):
    """Big three-fingered hand, palm out (Force push)."""
    sk = skin_col()
    P = []
    pn = V(palm_n).normalized()
    up = (V(finger_up) - pn * V(finger_up).dot(pn)).normalized()
    side = up.cross(pn).normalized()
    if side.dot(V(medial)) < 0:
        side = -side
    palm = box(0.058, 0.022, 0.052, color=sk, bevel=0.009, name="palm", subsurf=1)
    fk.place(palm, palm_c, fwd=pn, up=up)
    P.append(palm)
    P.append(tube([wrist, wrist.lerp(palm_c, 0.5), palm_c - up * 0.015], [0.02, 0.018, 0.02], seg=10, color=sk,
                  name="wrist", subsurf=1))
    for k, (ang, L) in enumerate(((-17, 0.044), (0, 0.049), (17, 0.044))):
        a = math.radians(ang)
        fd = (up * math.cos(a) + side * math.sin(a)).normalized()
        b = palm_c + up * 0.018 + side * (-0.0185 + 0.0185 * k)
        k1 = b + fd * L * 0.5 + pn * 0.002
        k2 = k1 + (fd * 0.92 + pn * 0.2).normalized() * L * 0.5
        P.append(tube([b, k1, k2], [0.0165, 0.0155, 0.0135], seg=10, color=sk, name="finger", subsurf=1))
        P.append(sphere(0.0135, seg=10, rings=7, color=sk).at(k2))
    tb = palm_c - up * 0.01 + side * 0.03
    tt = tb + (up * 0.75 + side * 0.6 + pn * 0.15).normalized() * 0.034
    P.append(tube([tb, tb.lerp(tt, 0.5), tt], [0.013, 0.012, 0.0105], seg=8, color=sk, name="thumb", subsurf=1))
    P.append(sphere(0.0105, seg=8, rings=6, color=sk).at(tt))
    return P


def fist(center, axis, out):
    sk = skin_col()
    D = V(axis).normalized()
    o = (V(out) - D * V(out).dot(D)).normalized()
    P = []
    f = box(0.044, 0.046, 0.038, color=sk, bevel=0.01, name="fist", subsurf=1)
    fk.place(f, center, fwd=D, up=o)
    P.append(f)
    side = D.cross(o).normalized()
    for k in range(3):
        P.append(sphere(0.0105, seg=8, rings=6, color=sk).at(center + D * (-0.014 + 0.014 * k) + o * 0.019 + side * 0.01))
    P.append(tube([center - side * 0.02 - D * 0.012, center - side * 0.022 + D * 0.016 + o * 0.006],
                  [0.011, 0.009], seg=8, color=sk, name="thumb", subsurf=1))
    return P


def arms():
    P = []
    # RIGHT (-X): Force push, palm out in front of the chest
    shR = lean(V((-0.118, 0.0, 0.335)))
    elR = V((-0.195, -0.07, 0.262))
    cfR = V((-0.15, -0.165, 0.285))
    P.append(sleeve([shR, shR.lerp(elR, 0.5), elR, elR.lerp(cfR, 0.55), cfR], [0.045, 0.046, 0.048, 0.054, 0.066]))
    P.append(tube([elR, cfR - (cfR - elR).normalized() * 0.02], 0.024, seg=10, color=skin_col(), name="forearm"))
    wR = cfR - (cfR - elR).normalized() * 0.025
    P += push_hand(wR, V((-0.122, -0.205, 0.322)), palm_n=(-0.12, -1.0, 0.08), finger_up=(0.08, -0.15, 1.0),
                   medial=(1, 0, 0))
    # LEFT (+X): saber raised up and back over the left shoulder
    shL = lean(V((0.118, 0.0, 0.335)))
    elL = V((0.208, -0.01, 0.272))
    cfL = V((0.205, 0.012, 0.345))
    P.append(sleeve([shL, shL.lerp(elL, 0.5), elL, elL.lerp(cfL, 0.55), cfL], [0.045, 0.046, 0.048, 0.054, 0.064]))
    P.append(tube([elL, cfL], 0.025, seg=10, color=skin_col(), name="forearm"))
    grip = V((0.207, 0.024, 0.382))
    d = V((0.5, 0.5, 0.71)).normalized()
    P += fist(grip, d, out=(1.0, -0.4, 0.0))
    P += lightsaber(grip, d, blade_len=0.25, blade_color="#2cff44", hilt_len=0.058, r=0.0125)
    return P


# ---------------------------------------------------------------------------------------
# Legs + big three-toed clawed feet
# ---------------------------------------------------------------------------------------
def legs_feet():
    P = []
    sk = skin_col()
    for sx, fy, yaw in ((1, -0.072, 22), (-1, -0.03, -22)):
        a = math.radians(yaw)
        fwd = V((math.sin(a), -math.cos(a), 0)).normalized()
        sd = fwd.cross(V((0, 0, 1))).normalized()
        c = V((sx * 0.162, fy, 0.02))
        pad = box(0.086, 0.1, 0.042, color=sk, bevel=0.014, name="foot", subsurf=1)
        fk.place(pad, c, fwd=-fwd, up=(0, 0, 1))
        P.append(pad)
        for k in (-1, 0, 1):
            t0 = c + fwd * 0.034 + sd * k * 0.027 + V((0, 0, -0.002))
            td = (fwd + sd * k * 0.42).normalized()
            t1 = t0 + td * 0.03 + V((0, 0, 0.005))
            t2 = t1 + td * 0.026 - V((0, 0, 0.01))
            P.append(tube([t0, t1, t2], [0.02, 0.0185, 0.0155], seg=8, color=sk, name="toe", subsurf=1))
            cl = cylinder(0.0105, 0.03, seg=8, r2=0.0008, color=CLAW, name="claw")
            fk.place(cl, t2 + td * 0.006, fwd=V((0, 0, 1)), up=(td - V((0, 0, 0.45))).normalized())
            P.append(cl)
        heel = cylinder(0.008, 0.02, seg=8, r2=0.0008, color=CLAW, name="claw")
        fk.place(heel, c - fwd * 0.045 + V((0, 0, -0.004)), fwd=V((0, 0, 1)), up=(-fwd - V((0, 0, 0.3))).normalized())
        P.append(heel)
        # stubby bent leg: hip -> knee (out wide) -> ankle
        hip = lean(V((sx * 0.055, 0.0, 0.16)))
        knee = V((sx * 0.122, -0.075, 0.128))
        ankle = c + V((0, 0.01, 0.022))
        P.append(chain([hip, hip.lerp(knee, 0.5), knee, knee.lerp(ankle, 0.5), ankle],
                       [0.04, 0.037, 0.034, 0.03, 0.028], color=sk, subsurf=2, name="leg"))
    return P


def build():
    parts = []
    parts += head()
    parts += inner_robe()
    parts.append(outer_robe())
    parts.append(collar())
    parts += arms()
    parts += legs_feet()
    return parts
