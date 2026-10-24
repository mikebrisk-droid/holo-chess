"""Wraith — gaunt lavender skeletal creature with a bulbous cranium, very long clawed arms and a hunched,
menacing stance (Houjix-inspired queen)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "wraith", "name": "Violet Wraith", "side": "neutral", "kind": "monster",
        "piece": "q", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.09}

LAV = "#b98fd6"
DARK = "#683d8a"
BELLY = "#dccaf0"
CLAW = "#e6def2"


def skin_col(seed=0):
    return flesh(LAV, dark=DARK, belly=BELLY, back="#9a72c4", amount=0.28, scale=12, seed=seed,
                 belly_amt=0.55, back_amt=0.35, spots="#7656a8", spot_amt=0.25, spot_scale=20)


def bony(seed, s=1.0):
    return wrinkly(crease=0.004 * s, scale=42, seed=seed, lump=0.005 * s, lump_scale=16, warts=0.003 * s, wart_scale=60)


def limb(pts, radii, c, seed=0, sub=2):
    p = chain(pts, radii, color=c, subsurf=sub, name="limb")
    sculpt(p, bony(seed))
    return p


def claw_hand(wrist, fwd, up, c, n=4, L=0.13, r=0.014, spread=70, curl=1.4):
    fwd, up = V(fwd).normalized(), V(up).normalized()
    up = (up - fwd * up.dot(fwd)).normalized()
    side = fwd.cross(up).normalized()
    w = V(wrist)
    parts = [chain([w, w + fwd * 0.035], [0.022, 0.026], color=c, subsurf=2, name="palm")]
    for i in range(n):
        t = i / (n - 1) - 0.5
        d = (Matrix.Rotation(math.radians(spread * t), 3, up) @ fwd).normalized()
        base = w + fwd * 0.04 + side * t * 0.035
        p, pts = finger(base, d, L * (1 - 0.25 * abs(t) * 2), r, c, curl=curl, curl_axis=-up, n=5, tip=0.6,
                        claw=CLAW, claw_len=0.05)
        parts += p
        parts.append(sphere(r * 1.3, seg=8, rings=6, color=c, name="knuckle").at(pts[2]))
    td = (fwd * 0.3 - side * 1.0 - up * 0.3).normalized()
    p, _ = finger(w + fwd * 0.02 - side * 0.02, td, L * 0.55, r, c, curl=0.8, curl_axis=-up, n=4, tip=0.6,
                  claw=CLAW, claw_len=0.035)
    return parts + p


def build():
    c = skin_col(1)
    parts = []

    # ---- hunched spine / ribcage
    sp = [(0, 0.12, 0.43), (0, 0.095, 0.52), (0, 0.05, 0.6), (0, -0.0, 0.67), (0, -0.06, 0.735), (0, -0.12, 0.77)]
    torso = chain(sp, [0.06, 0.04, 0.07, 0.088, 0.08, 0.05], color=c, subsurf=3, name="torso")
    sculpt(torso, ribs_fn(0.58, 0.74, period=0.032, depth=0.01, slope=0.05, sharp=4))
    sculpt(torso, bony(3))
    parts.append(torso)
    for i in range(7):
        t = i / 6
        p = V(sp[0]).lerp(V(sp[4]), t)
        parts.append(spike(p + V((0, 0.045 + 0.03 * math.sin(t * 3.0), 0.0)),
                           p + V((0, 0.085 + 0.03 * math.sin(t * 3.0), 0.03)), 0.014, color=c, name="vert"))
    # pelvis
    parts.append(chain([(-0.075, 0.13, 0.42), (0, 0.12, 0.44), (0.075, 0.13, 0.42)], [0.035, 0.05, 0.035],
                       color=c, subsurf=2, name="pelvis"))

    # ---- bulbous cranium, small face with an open maw and chin tendrils
    cran = ellipsoid((0, -0.15, 0.885), (0.095, 0.11, 0.135), pitch=-32, color=c,
                     sculpt_fn=wrinkly(crease=0.006, scale=22, seed=6, lump=0.012, lump_scale=7), name="cranium")
    parts.append(cran)
    # vein ridges over the dome
    for sx, a in ((1, 0.3), (-1, 0.5), (0, 0.0)):
        pts = [(0.035 * sx, -0.25, 0.86), (0.05 * sx + 0.01, -0.22, 0.96), (0.04 * sx, -0.12, 1.0), (0.02 * sx, -0.04, 0.95)]
        parts.append(tube(bezier_pts(pts, 10), [0.008, 0.009, 0.009, 0.008, 0.008, 0.007, 0.007, 0.006, 0.005, 0.004],
                          seg=6, color=c, name="vein"))
    face_c = (0, -0.235, 0.79)
    parts.append(ellipsoid(face_c, (0.06, 0.055, 0.07), pitch=10, color=c, sculpt_fn=bony(7), name="face"))
    up_c, up_r = (0, -0.27, 0.79), (0.04, 0.035, 0.022)
    lo_c, lo_r = (0, -0.26, 0.725), (0.036, 0.034, 0.02)
    parts.append(ellipsoid(up_c, up_r, pitch=-15, color=mouth_colour(c, upper=True, inner="#7a3a5e", thresh=0.3), name="lip"))
    parts.append(ellipsoid(lo_c, lo_r, pitch=30, color=mouth_colour(c, upper=False, inner="#7a3a5e", thresh=0.3), name="chin"))
    parts.append(sphere(0.03, seg=12, rings=8, sz=1.3, color=hexc("#3e2440"), name="throat").at(0, -0.255, 0.758))
    parts += rim_teeth(up_c, up_r, pitch=-15, n=7, arc=170, upper=True, length=0.022, r=0.005, inset=0.85, zf=0.2,
                       color="#efe8f2", fangs=[(-40, 1.5), (40, 1.5)], seed=2)
    parts += rim_teeth(lo_c, lo_r, pitch=30, n=5, arc=150, upper=False, length=0.018, r=0.0045, inset=0.82, zf=0.3,
                       color="#efe8f2", seed=3)
    side = []
    side.append(sphere(0.016, seg=10, rings=7, color=hexc("#3e2a50"), name="socket").at(0.032, -0.272, 0.83))
    side.append(glow_eye((0.034, -0.283, 0.83), 0.0095, color="#d070ff"))
    side.append(chain([(0.012, -0.29, 0.848), (0.04, -0.28, 0.85), (0.06, -0.25, 0.84)], [0.01, 0.013, 0.01],
                      color=c, subsurf=2, name="brow"))
    # chin tendrils
    for k, (x, ln, cu) in enumerate(((0.012, 0.09, 2.2), (0.032, 0.075, 2.6))):
        d = V((0.2 * (k + 1), -0.4, -1)).normalized()
        p, _ = tentacle((x, -0.25, 0.715), d, ln, 0.008, 0.003, d.cross(V((0, -1, 0))).normalized() * -1,
                        curl=cu, power=1.8, n=10, color=c, seg=6)
        side += p
    # cheek bones
    side.append(chain([(0.05, -0.21, 0.81), (0.065, -0.235, 0.78)], [0.016, 0.012], color=c, subsurf=2, name="cheek"))
    parts += side + [s.mirrored() for s in side]
    parts.append(tentacle((0, -0.26, 0.71), (0, -0.2, -1), 0.1, 0.009, 0.003, (1, 0, 0), curl=2.4, power=1.8, n=10,
                          color=c, seg=6)[0][0])
    parts.append(limb([(0, -0.1, 0.76), (0, -0.16, 0.77), (0, -0.2, 0.775)], [0.035, 0.035, 0.04], c, seed=8))

    # ---- arms: very long; left reaching down to the floor, right raised forward, claws splayed
    for sx, pts, hand in [
        (-1, [(-0.1, -0.06, 0.74), (-0.18, -0.04, 0.735), (-0.27, -0.01, 0.7), (-0.3, -0.06, 0.6), (-0.28, -0.11, 0.45),
              (-0.25, -0.16, 0.3), (-0.225, -0.2, 0.15)],
         ((-0.222, -0.205, 0.12), (0.12, -1, -0.38), (0, 0.35, 1), 0.55, 0.15)),
        (1, [(0.1, -0.06, 0.74), (0.18, -0.05, 0.76), (0.27, -0.04, 0.75), (0.31, -0.09, 0.68), (0.3, -0.15, 0.63),
             (0.27, -0.2, 0.61), (0.24, -0.24, 0.6)],
         ((0.235, -0.245, 0.6), (-0.3, -1, 0.15), (0.1, 0.1, 1), 1.5, 0.13)),
    ]:
        rad = [0.036, 0.026, 0.03, 0.026, 0.03, 0.024, 0.019]
        parts.append(limb(pts, rad, c, seed=10 + sx))
        parts.append(sphere(0.036, seg=12, rings=8, color=c, name="shoulder").at(pts[0]))
        parts.append(sphere(0.033, seg=12, rings=8, color=c, name="elbow").at(pts[2]))
        parts.append(spike(V(pts[2]), V(pts[2]) + V((0.035 * sx, 0.05, 0.035)), 0.018, color=c, name="elbowspur"))
        parts.append(sphere(0.026, seg=10, rings=7, color=c, name="wristknob").at(pts[-1]))
        parts += claw_hand(hand[0], hand[1], hand[2], c, curl=hand[3], L=hand[4], r=0.016, spread=85)

    # ---- legs: bent, digitigrade, knobbly
    for sx, knee, ankle in ((1, (0.15, 0.0, 0.3), (0.14, 0.18, 0.11)), (-1, (-0.14, 0.04, 0.28), (-0.15, 0.21, 0.1))):
        hip = V((0.07 * sx, 0.13, 0.42))
        k, a = V(knee), V(ankle)
        parts.append(limb([hip, hip.lerp(k, 0.5) + V((0.01 * sx, 0, 0.01)), k, k.lerp(a, 0.5), a],
                          [0.04, 0.034, 0.028, 0.024, 0.02], c, seed=14 + sx))
        parts.append(sphere(0.032, seg=12, rings=8, color=c, name="knee").at(k))
        parts.append(sphere(0.022, seg=10, rings=7, color=c, name="heel").at(a))
        toe0 = a + V((0, -0.01, -0.03))
        for i, ang in enumerate((-30, 0, 30)):
            ra = math.radians(ang + 8 * sx)
            d = V((math.sin(ra), -math.cos(ra), -0.42))
            p, _ = finger(toe0, d, 0.13 if i == 1 else 0.1, 0.013, c, curl=0.5, curl_axis=(0, 0, 1), n=5, tip=0.6,
                          claw=CLAW, claw_len=0.03)
            parts += p

    print("[wraith] raw tris", raw_tris(parts))
    return parts
