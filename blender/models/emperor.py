"""Emperor Palpatine — hunched in a floor-length hooded robe, casting blue Force lightning."""
import math, random
from mathutils import Vector as V, noise
from holo.core import *
from holo import figure_kit as fk

META = {"id": "emperor", "name": "Emperor Palpatine", "side": "dark", "kind": "character",
        "piece": "q", "scale_bias": 1.0, "face_z": 0.86}
FINALIZE = {"budget": 32000, "ao_dist": 0.1}

ROBE = hexc("#2a2c31")
ROBE_LT = hexc("#3a3d44")
ROBE_IN = hexc("#24262b")
FACE = hexc("#d9cdbf")
FACE_DK = hexc("#9a8984")
SOCKET = hexc("#4a3c3c")
EYE = hexc("#ffc928")
HAND = hexc("#d2c5b6")
BOLT = hexc("#b0dcff")

HUNCH = 0.08
HOOD_C = V((0.0, -0.1, 0.85))


def hunch(p):
    p = V(p)
    k = smoothstep(0.42, 0.9, p.z)
    p.y -= HUNCH * k * k
    return p


def fold_wave(a):
    return 0.6 * math.sin(a * 9 + 0.7) + 0.4 * math.sin(a * 17 + 2.1)


def robe_color(folded=False):
    def f(p, n):
        # fold highlights: lighter on up-facing forms and on the fold crests
        c = mix(ROBE, ROBE_LT, max(0.0, n.z) * 0.4 + max(0.0, -n.y) * 0.12)
        if folded:
            k = smoothstep(0.62, 0.05, p.z)
            w = fold_wave(math.atan2(p.y, p.x))
            c = mix(c, ROBE_LT, max(0.0, w) * 0.55 * k)
            c = mix(c, ROBE_IN, max(0.0, -w) * 0.6 * k)
        t = noise.noise(p * 9.0) * 0.5 + 0.5
        return mix(c, ROBE_IN, 0.2 * t)
    return f


def robe():
    P = []

    def folds(a, z):
        k = smoothstep(0.62, 0.0, z)
        return 1.0 + 0.075 * fold_wave(a) * k

    prof = [(0.255, 0.0), (0.255, 0.018), (0.235, 0.07), (0.205, 0.2), (0.18, 0.34), (0.165, 0.46),
            (0.165, 0.56), (0.172, 0.63), (0.172, 0.69), (0.15, 0.74), (0.1, 0.77), (0.05, 0.78)]
    body = lathe(prof, seg=48, color=robe_color(True), sx=1.12, sy=0.92, radial_fn=folds, name="robe", subsurf=1)

    def bend(c):
        c = hunch(c)
        # rounded back hump + robe trailing slightly behind
        back = max(0.0, c.y) / 0.2
        c.y += 0.05 * back * math.exp(-((c.z - 0.68) / 0.1) ** 2)
        # flatter chest so the face isn't hidden behind it
        front = max(0.0, -c.y) / 0.2
        c.y += 0.03 * front * smoothstep(0.6, 0.76, c.z)
        c.y += 0.03 * smoothstep(0.2, 0.0, c.z) * max(0.0, c.y / 0.25)
        return c
    deform(body, bend)
    P.append(fk.decimate(fk.bake(body), 6000))
    # outer cloak layer, open at the front (lathe arc centred at the back)
    prof2 = [(0.295, 0.004), (0.272, 0.08), (0.228, 0.22), (0.19, 0.36), (0.18, 0.5), (0.185, 0.62),
             (0.188, 0.69), (0.165, 0.745), (0.115, 0.78)]

    def folds2(a, z):
        return 1.0 + 0.06 * math.sin(a * 7 + 0.2) * smoothstep(0.65, 0.05, z)
    cl = lathe(prof2, seg=26, arc=280, color=robe_color(), sx=1.12, sy=0.94, radial_fn=folds2,
               cap_bottom=False, cap_top=False, name="cloak", subsurf=1)
    m = cl.obj.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = 0.012
    cl.obj.modifiers.move(len(cl.obj.modifiers) - 1, 0)
    deform(cl, lambda c: bend(V((-c.x, -c.y, c.z))))
    P.append(fk.decimate(fk.bake(cl), 4200))
    return P


def hood():
    Hc = HOOD_C
    F = V((0, -1, -0.32)).normalized()                 # opening axis (forward, a bit down)
    e1 = V((1, 0, 0))
    e2 = F.cross(e1).normalized()                       # roughly up
    if e2.z < 0:
        e2 = -e2
    phi0 = math.radians(58)

    def fn(u, v):
        th = 2 * math.pi * u
        phi = phi0 + (math.pi - phi0) * v
        d = F * math.cos(phi) + (e1 * math.cos(th) + e2 * math.sin(th)) * math.sin(phi)
        r = 0.128
        # taller than wide, peaked toward the back-top
        rx = r * 0.95
        p = V((d.x * rx, d.y * r, d.z * r * 1.08))
        up = max(0.0, d.z)
        back = max(0.0, d.y)
        p += V((0, 0.03, 0.03)) * (up * back) ** 2 * 1.6
        # rim: flared forward a little
        rim = 1.0 - v
        p += F * 0.025 * rim ** 3
        # hood drapes down onto the shoulders at the bottom
        if d.z < -0.2:
            p.z -= 0.05 * (-d.z - 0.2)
            p.x *= 1.0 + 0.4 * (-d.z - 0.2)
        return tuple(Hc + p)
    h = surface(fn, nu=30, nv=10, thickness=0.014, subsurf=1, wrap_u=True, name="hood")
    fk.weld(h, 1e-5)
    rc = robe_color()

    def col(p, n):
        inward = (p - Hc).dot(n) < 0
        if inward:
            return ROBE_IN
        return rc(p, n)
    h.color = col
    return [fk.decimate(fk.bake(h), 5000)]


def face():
    Hc = HOOD_C
    c = Hc + V((0, -0.012, -0.012))
    P = [sphere(1.0, seg=24, rings=16, sx=0.062, sy=0.066, sz=0.074).at(c),
         sphere(1.0, seg=18, rings=12, sx=0.046, sy=0.05, sz=0.04).at(c + V((0, -0.022, -0.048))),       # jaw
         sphere(1.0, seg=12, rings=8, sx=0.012, sy=0.02, sz=0.026).at(c + V((0, -0.064, -0.006)))]       # hooked nose
    for sx in (-1, 1):
        P.append(sphere(1.0, seg=12, rings=8, sx=0.015, sy=0.016, sz=0.013).at(c + V((sx * 0.03, -0.044, -0.014))))  # cheekbones
    f = fk.remesh(P, voxel=0.003, name="face")
    base = mottled(FACE, 0.1, 40, 9, dark=FACE_DK)
    # a few strong creases (face-local x, z)
    lines = []
    for z0, half in ((0.042, 0.036), (0.054, 0.03)):
        lines.append(([V((x, 0, z0 + 6.0 * x * x)) for x in [half * (i / 3.0 - 1) for i in range(7)]], 0.0024, 0.0032))
    for sx in (-1, 1):
        lines.append(([V((sx * 0.006, 0, 0.024)), V((sx * 0.009, 0, 0.04))], 0.002, 0.003))            # frown
        lines.append(([V((sx * 0.012, 0, -0.016)), V((sx * 0.024, 0, -0.034)), V((sx * 0.03, 0, -0.054))],
                      0.0028, 0.0045))                                                            # nasolabial
        lines.append(([V((sx * 0.012, 0, -0.001)), V((sx * 0.026, 0, -0.007)), V((sx * 0.04, 0, -0.001))],
                      0.0022, 0.003))                                                             # eye bags
        for k in range(3):
            a0 = math.radians(-25 + 25 * k)
            p0 = V((sx * 0.039, 0, 0.012))
            lines.append(([p0, p0 + V((sx * math.cos(a0), 0, math.sin(a0))) * 0.016], 0.0018, 0.0025))  # crow's feet
    lines.append(([V((x, 0, -0.045 - 6.0 * x * x)) for x in [0.021 * (i / 3.0 - 1) for i in range(7)]], 0.0024, 0.005))
    lines.append(([V((x, 0, -0.064 + 4.0 * x * x)) for x in [0.016 * (i / 2.0 - 1) for i in range(5)]], 0.0022, 0.0025))

    def crease_depth(p):
        q = p - c
        if q.y > -0.02:
            return 0.0
        qq = V((q.x, 0, q.z))
        d = 0.0
        for pts, w, dep in lines:
            d = min(d, fk.polyline_groove(qq, pts, w, dep))
        return d

    def wr(i, p, n):
        q = p - c
        d = crease_depth(p) if n.y < -0.15 else 0.0
        # sunken eye sockets + hollow cheeks
        for sx in (-1, 1):
            e = q - V((sx * 0.024, -0.05, 0.012))
            d -= 0.01 * math.exp(-(e.length / 0.014) ** 2)
            h = q - V((sx * 0.03, -0.045, -0.034))
            d -= 0.004 * math.exp(-(h.length / 0.012) ** 2)
        # heavy brow shelf (crisp underside), furrowed in the middle
        if q.y < -0.02:
            zb = 0.026 - 0.006 * math.exp(-(q.x / 0.012) ** 2)
            t = q.z - zb
            prof = math.exp(-(t / 0.01) ** 2) if t > 0 else math.exp(-(t / 0.0028) ** 2)
            d += 0.006 * prof * (1 - smoothstep(0.035, 0.05, abs(q.x)))
        return p + n * d
    fk.sculpt(f, wr)

    def fcol(p, n):
        q = p - c
        col = base(p, n)
        col = scale_c(col, 1.0 + crease_depth(p) * 90.0)     # creases read darker (face has no AO)
        # hood shadow on the upper face
        col = scale_c(col, 1.0 - 0.35 * smoothstep(0.0, 0.06, q.z))
        for sx in (-1, 1):
            e = q - V((sx * 0.024, -0.05, 0.012))
            col = mix(col, SOCKET, math.exp(-(e.length / 0.013) ** 2) * 0.9)
        return col
    f.color = fcol
    f = fk.decimate(f, 5000)
    f.ao = False
    out = [f]
    # glowing yellow eyes
    for sx in (-1, 1):
        out.append(sphere(1.0, seg=12, rings=8, sx=0.0085, sy=0.006, sz=0.0062, color=EYE, glow=True)
                   .at(c + V((sx * 0.024, -0.055, 0.011))))
    return out


def arm(sx):
    """Sleeve + gnarled claw hand reaching forward; returns (parts, fingertips)."""
    sh = hunch(V((sx * 0.16, 0.0, 0.73)))
    el = V((sx * 0.225, -0.15, 0.63))
    cuff = V((sx * 0.215, -0.27, 0.62))
    rc = robe_color()
    d = (cuff - el).normalized()

    def scol(p, n):
        # inside of the bell sleeve opening is shadowed
        if (p - cuff).dot(d) > -0.012 and n.dot(d) > 0.3:
            return ROBE_IN
        return rc(p, n)
    sl = tube([sh, sh.lerp(el, 0.5), el, el.lerp(cuff, 0.6), cuff + d * 0.015], [0.058, 0.056, 0.058, 0.074, 0.09],
              seg=14, color=scol, name="sleeve", cap=False)
    m = sl.obj.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = 0.012
    m = sl.obj.modifiers.new("Sub", "SUBSURF")
    m.levels = m.render_levels = 1
    # inner arm filling the sleeve so it doesn't look hollow from the side
    P_in = tube([sh, el, cuff - d * 0.03], [0.045, 0.045, 0.04], seg=10, color=ROBE_IN, name="arm_in")
    P = [sl, P_in]
    # hand
    wrist = cuff - d * 0.02
    palm = wrist + d * 0.045
    up = V((0, 0, 1))
    side = d.cross(up).normalized() * sx
    hcol = mottled(HAND, 0.22, 60, 3 + sx, dark=hexc("#9c8c84"))
    P.append(chain([wrist, wrist + d * 0.03, palm], [0.02, 0.022, 0.024], color=hcol, subsurf=2, name="wrist"))
    P.append(sphere(1.0, seg=14, rings=10, sx=0.03, sy=0.032, sz=0.014, color=hcol).at(palm)
             .rot(-20, sx * 10, math.degrees(math.atan2(d.y, d.x)) - 90))
    tips = []
    rng = random.Random(7 + sx)
    for k, spread in enumerate((-0.55, -0.18, 0.18, 0.55)):
        base = palm + d * 0.022 + side * (spread * 0.04) + up * 0.004
        fd = (d + side * spread * 0.55 + up * 0.12).normalized()
        L = 0.05 + (0.008 if abs(spread) < 0.3 else 0.0)
        k1 = base + fd * L * 0.4
        k2 = k1 + (fd - up * 0.4).normalized() * L * 0.35
        k3 = k2 + (fd - up * 1.1).normalized() * L * 0.28
        P.append(tube([base, k1, k2, k3], [0.0072, 0.0068, 0.0058, 0.0035], seg=8, color=hcol, name="finger"))
        for kn in (k1, k2):
            P.append(sphere(0.0074, seg=6, rings=4, color=hcol).at(kn))
        tips.append(k3)
    # thumb
    tb = palm - side * 0.028 + d * 0.0
    tt = tb - side * 0.02 + d * 0.03 + up * 0.012
    P.append(tube([tb, tb.lerp(tt, 0.5) - side * 0.006, tt], [0.008, 0.007, 0.004], seg=8, color=hcol, name="thumb"))
    tips.append(tt)
    return P, tips, palm


def lightning(tips, palm, sx, seed):
    P = []
    rng = random.Random(seed)
    targets = [V((sx * 0.13, -0.49, 0.5)), V((sx * 0.3, -0.47, 0.6)), V((sx * 0.06, -0.48, 0.64)),
               V((sx * 0.22, -0.49, 0.42))]
    for i, t in enumerate(targets):
        s = tips[i % len(tips)]
        P += fk.bolt(s, t + V((rng.uniform(-0.03, 0.03), 0, rng.uniform(-0.03, 0.03))), seed=seed * 10 + i,
                     jag=0.32, depth=3, r=0.0095, branches=2, branch_len=0.3, sub_branches=0, color=BOLT)
    # crackle arcs between the fingertips / around the hand
    for i in range(len(tips) - 1):
        a, b = tips[i], tips[i + 1]
        mid = a.lerp(b, 0.5) + V((0, -0.02, 0.012))
        if i % 2 == 0:
            P += fk.bolt(a, mid, seed=seed * 31 + i, jag=0.35, depth=2, r=0.004, branches=0, color=BOLT)
            P += fk.bolt(mid, b, seed=seed * 37 + i, jag=0.35, depth=2, r=0.004, branches=0, color=BOLT)
    return P


def build():
    parts = []
    parts += robe()
    parts += hood()
    parts += face()
    for sx, seed in ((-1, 3), (1, 5)):
        ap, tips, palm = arm(sx)
        parts += ap
        parts += lightning(tips, palm, sx, seed)
    return parts
