"""Savrip — hulking olive-green reptile brute with massive shoulders and long arms, a small crocodile
head, leather vest, studded belt, loincloth and rusty wrist wraps (Mantellian Savrip-inspired king)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "savrip", "name": "Savrip Brute", "side": "neutral", "kind": "monster",
        "piece": "k", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.12}

SKIN = "#6f7b4e"
DARK = "#3b452c"
BELLY = "#a6a87c"
LEATHER = "#7b4e2c"
LEATHER_D = "#4c2f1a"
WRAP = "#9c5a30"


def skin_col(seed=0):
    return flesh(SKIN, dark=DARK, belly=BELLY, back="#5a6840", amount=0.24, scale=12, seed=seed,
                 belly_amt=0.6, back_amt=0.4, spots="#4a5636", spot_amt=0.25, spot_scale=24)


def leather(seed=0, base=LEATHER):
    return flesh(base, dark=LEATHER_D, amount=0.25, scale=16, seed=seed, back="#8a5c36", back_amt=0.3)


def scaly(seed, s=1.0):
    return wrinkly(crease=0.006 * s, scale=26, seed=seed, lump=0.011 * s, lump_scale=8, warts=0.009 * s, wart_scale=30)


def clawed_hand(wrist, fwd, up, c, spread=70, n=4, L=0.085, r=0.024, curl=1.6, claw="#d8ccaa", palm_r=0.055):
    """Big hand: flattened palm + thick knuckled fingers curling toward the palm side (-up), with claws."""
    fwd, up = V(fwd).normalized(), V(up).normalized()
    up = (up - fwd * up.dot(fwd)).normalized()
    side = fwd.cross(up).normalized()
    w = V(wrist)
    palm = chain([w, w + fwd * palm_r * 0.9], [(palm_r * 0.8), (palm_r * 0.95)], color=c, subsurf=2, name="palm")
    deform(palm, lambda co: co - up * (co - w).dot(up) * 0.35)  # flatten across the back of the hand
    parts = [palm]
    for i in range(n):
        t = i / (n - 1) - 0.5
        d = (Matrix.Rotation(math.radians(spread * t), 3, up) @ fwd).normalized()
        base = w + fwd * palm_r * 1.2 + side * t * palm_r * 1.5
        ln = L * (1.0 - 0.3 * abs(t) * 2)
        p, pts = finger(base, d, ln, r, c, curl=curl, curl_axis=-up, n=4, tip=0.72, claw=claw, claw_len=0.05)
        parts += p
        parts.append(sphere(r * 1.15, seg=10, rings=7, color=c, name="knuckle").at(base + up * r * 0.25))
    # thumb
    td = (fwd * 0.5 - side * 1.0 - up * 0.4).normalized()
    p, _ = finger(w + fwd * palm_r * 0.5 - side * palm_r * 0.8, td, L * 0.65, r * 1.05, c, curl=1.0,
                  curl_axis=-up, n=3, tip=0.75, claw=claw, claw_len=0.04)
    return parts + p


def foot(ankle, fwd, c, claw="#d8ccaa"):
    parts = [sphere(0.07, seg=16, rings=10, sx=1.0, sy=1.25, sz=0.55, color=c, name="foot")
             .at(V(ankle) + V((0, -0.035, -0.03)))]
    base = math.atan2(fwd[1], fwd[0])
    for i, a in enumerate((-30, 0, 30)):
        aa = base + math.radians(a)
        d = V((math.cos(aa), math.sin(aa), -0.2))
        p, _ = finger(V(ankle) + V((0, -0.05, -0.035)) + d * 0.03, d, 0.075 if i == 1 else 0.062, 0.024, c,
                      curl=-0.4, curl_axis=(0, 0, 1), n=4, tip=0.75, claw=claw, claw_len=0.04)
        parts += p
    return parts


def build():
    c = skin_col(1)
    lc = leather(2)
    parts = []

    # ---- torso: massive hunched barrel with a shoulder hump
    tor = [(0, 0.05, 0.42), (0, 0.0, 0.53), (0, -0.04, 0.66), (0, -0.02, 0.79), (0, -0.1, 0.84)]
    tor_r = [0.13, 0.16, 0.19, 0.18, 0.11]
    torso = chain(tor, tor_r, color=c, subsurf=3, name="torso")
    sculpt(torso, scaly(3))
    parts.append(torso)
    # pot belly front
    parts.append(ellipsoid((0, -0.1, 0.55), (0.13, 0.09, 0.11), color=c, sculpt_fn=scaly(4, 0.7), name="belly"))

    # ---- vest: leather shell wrapped round the back/sides, open V at the front, clean edges
    nodes = [(0.05, 0.42, 0.13), (0.0, 0.53, 0.16), (-0.04, 0.66, 0.19), (-0.02, 0.79, 0.18)]

    def slice_at(z):
        best = None
        for (y0, z0, r0), (y1, z1, r1) in zip(nodes, nodes[1:]):
            if z0 <= z <= z1:
                t = (z - z0) / (z1 - z0)
                best = (y0 + (y1 - y0) * t, r0 + (r1 - r0) * t)
        y3, z3, r3 = nodes[-1]
        if z > z3:
            best = (y3 - 0.25 * (z - z3), math.sqrt(max(1e-6, r3 * r3 - (z - z3) ** 2)))
        return best

    VZ0, VZ1 = 0.49, 0.9

    def vest_pt(u, v, off=0.024):
        top = VZ1 - 0.13 * abs(2 * u - 1) ** 1.6          # back panel rises over the hump, fronts lower
        z = VZ0 + (top - VZ0) * v + (0.016 * math.sin(u * 23.0) * (1 - v) if 0.02 < u < 0.98 else 0.0)
        yc, r = slice_at(z)
        g = 0.42 + 0.75 * smoothstep(0.0, 1.0, v)          # half-width of the front opening (radians)
        a = -(math.pi - g) + 2 * (math.pi - g) * u
        rr = r + off - 0.05 * smoothstep(0.55, 1.0, v)
        return (math.sin(a) * rr, yc + math.cos(a) * rr, z)
    vest = surface(lambda u, v: vest_pt(u, v), nu=40, nv=14, color=lc, name="vest")
    sculpt(vest, wrinkly(crease=0.004, scale=22, seed=5, lump=0.005, lump_scale=9))
    solidify(vest, 0.013, offset=-1.0)
    parts.append(vest)
    for u in (0.0, 1.0):
        edge = [vest_pt(u, k / 12, off=0.02) for k in range(13)]
        parts.append(tube(edge, 0.009, seg=8, color=hexc(LEATHER_D), name="vest_edge"))
    hem = [vest_pt(k / 40, 0.0, off=0.02) for k in range(41)]
    parts.append(tube(hem, 0.007, seg=6, color=hexc(LEATHER_D), name="vest_hem"))
    collar = [vest_pt(k / 40, 1.0, off=0.018) for k in range(41)]
    parts.append(tube(collar, 0.011, seg=8, color=hexc(LEATHER_D), name="vest_collar"))

    # ---- belt with studs + buckle, loincloth flaps
    belt_c = V((0, 0.03, 0.465))
    belt = band(belt_c, (0, 0.12, 1), 0.165, r=0.03, color=hexc("#3f2a1a"), seg=32, ring=8, sx=1.0, sy=0.92)
    parts.append(belt)
    for i in range(14):
        a = 2 * math.pi * i / 14
        p = belt_c + V((math.cos(a) * 0.19, math.sin(a) * 0.175, -0.012 * math.sin(a)))
        parts.append(sphere(0.012, seg=8, rings=6, color=hexc("#a3a29a"), name="stud").at(p))
    parts.append(box(0.07, 0.025, 0.06, color=hexc("#8f8a7c"), bevel=0.008, name="buckle").at(0, -0.155, 0.47))

    def flap(y0, sgn, w, L, seed):
        def fn(u, v):
            x = (u - 0.5) * w * (1 - 0.22 * v)
            y = y0 + sgn * (0.035 * v * v + 0.025 * math.sin(math.pi * u) * (1 - 0.5 * v))
            z = 0.455 - L * v - (0.018 * math.sin(u * 19 + seed) if v > 0.9 else 0.0)
            return (x, y, z)
        f = surface(fn, nu=8, nv=7, thickness=0.01, color=leather(7 + seed, "#6a4022"), name="flap")
        return f
    parts.append(flap(-0.155, -1, 0.2, 0.24, 1))
    parts.append(flap(0.2, 1, 0.24, 0.26, 4))

    # ---- shoulders (deltoids) + leather shoulder caps
    for sx in (1, -1):
        parts.append(ellipsoid((0.2 * sx, -0.04, 0.8), (0.11, 0.11, 0.1), color=c, sculpt_fn=scaly(6 + sx), name="delt"))

    # ---- tiny crocodile head, low and forward, jaws open
    cran_c, cran_r = (0, -0.195, 0.80), (0.075, 0.08, 0.066)
    parts.append(ellipsoid(cran_c, cran_r, color=c, sculpt_fn=scaly(8, 0.6), name="cranium"))
    up_c, up_r = (0, -0.305, 0.785), (0.056, 0.11, 0.034)
    UP_P = -12
    parts.append(ellipsoid(up_c, up_r, pitch=UP_P, color=mouth_colour(c, upper=True, inner="#b0686a", thresh=0.4),
                           sculpt_fn=scaly(9, 0.5), name="snout"))
    lo_c, lo_r = (0, -0.29, 0.722), (0.05, 0.1, 0.026)
    LO_P = 16
    parts.append(ellipsoid(lo_c, lo_r, pitch=LO_P, color=mouth_colour(c, upper=False, inner="#b0686a", thresh=0.4),
                           sculpt_fn=scaly(10, 0.4), name="jaw"))
    parts.append(sphere(0.05, seg=14, rings=9, color=hexc("#5a2a2c"), name="throat").at(0, -0.24, 0.757))
    parts += rim_teeth(up_c, up_r, pitch=UP_P, n=14, arc=230, upper=True, length=0.026, r=0.0065, inset=0.92,
                       zf=0.1, out=0.25, fangs=[(-45, 1.5), (45, 1.5)], color="#ece2c4", seed=3)
    parts += rim_teeth(lo_c, lo_r, pitch=LO_P, n=12, arc=220, upper=False, length=0.022, r=0.006, inset=0.9,
                       zf=0.2, out=0.25, fangs=[(-30, 1.4), (30, 1.4)], color="#ece2c4", seed=4)
    side = []
    side.append(sphere(0.024, seg=12, rings=8, color=c, name="eyebump").at(0.042, -0.235, 0.845))
    side.append(glow_eye((0.05, -0.252, 0.85), 0.011, color="#ffc23a"))
    side.append(sphere(0.012, seg=8, rings=6, color=c, name="nostril").at(0.022, -0.405, 0.81))
    side.append(chain([(0.06, -0.17, 0.85), (0.075, -0.2, 0.8), (0.06, -0.235, 0.75)], [0.03, 0.03, 0.022],
                      color=c, subsurf=2, name="jowl"))
    # ---- legs: short, thick, bowed
    legs = []
    for sx, kn_y in ((1, -0.06), (-1, -0.02)):
        hip = V((0.11 * sx, 0.05, 0.4))
        knee = V((0.21 * sx, kn_y, 0.22))
        ankle = V((0.205 * sx, kn_y + 0.06, 0.07))
        leg = chain([hip, hip.lerp(knee, 0.5) + V((0.02 * sx, 0, 0.02)), knee, knee.lerp(ankle, 0.5), ankle],
                    [0.115, 0.1, 0.078, 0.075, 0.06], color=c, subsurf=2, name="leg")
        sculpt(leg, scaly(11 + sx))
        legs.append(leg)
        legs += foot(ankle, (0.25 * sx, -1, 0), c)
        legs.append(sleeve(ankle + V((0, 0, -0.005)), ankle.lerp(knee, 0.45), 0.066, 0.078, color=WRAP, turns=2.5))
    parts += side + [s.mirrored() for s in side] + legs

    # ---- arms: left knuckle-walks on the ground, right raised with an open clawed hand
    la = [(-0.22, -0.04, 0.79), (-0.29, -0.06, 0.66), (-0.325, -0.07, 0.52), (-0.325, -0.13, 0.36),
          (-0.3, -0.2, 0.21), (-0.285, -0.235, 0.16)]
    larm = chain(la, [0.095, 0.085, 0.07, 0.088, 0.065, 0.058], color=c, subsurf=2, name="larm")
    sculpt(larm, scaly(13))
    parts.append(larm)
    parts.append(sleeve(la[5], V(la[3]).lerp(V(la[4]), 0.35), 0.064, 0.086, color=WRAP, turns=3.0))
    parts += clawed_hand(la[5], (0.1, -0.5, -1), (0.0, -1, 0.4), c, spread=50, L=0.12, r=0.03, curl=2.2,
                         palm_r=0.062)

    ra = [(0.22, -0.04, 0.79), (0.29, -0.05, 0.81), (0.345, -0.07, 0.82), (0.35, -0.11, 0.9), (0.315, -0.15, 0.96),
          (0.29, -0.17, 0.99)]
    rarm = chain(ra, [0.095, 0.085, 0.07, 0.085, 0.065, 0.058], color=c, subsurf=2, name="rarm")
    sculpt(rarm, scaly(14))
    parts.append(rarm)
    parts.append(sleeve(ra[5], V(ra[3]).lerp(V(ra[4]), 0.3), 0.064, 0.084, color=WRAP, turns=3.0))
    parts += clawed_hand(ra[5], (-0.3, -0.25, 1), (0.1, 1, 0.25), c, spread=75, L=0.13, r=0.028, curl=1.2,
                         palm_r=0.06)

    transform_all(parts, scale=0.955)
    print("[savrip] raw tris", raw_tris(parts))
    return parts
