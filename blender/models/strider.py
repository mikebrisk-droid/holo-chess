"""Strider — tan hulking ape-thing with a tiny sunken head, a huge chest and shoulders, long arms,
one hand clutching a strapped rock (Kintan Strider-inspired alt piece)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "strider", "name": "Rock Strider", "side": "neutral", "kind": "monster",
        "piece": "r", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.12}

TAN = "#c9b07a"
DARK = "#86703f"
BELLY = "#e0d2a4"


def skin_col(seed=0):
    return flesh(TAN, dark=DARK, belly=BELLY, back="#b49a62", amount=0.22, scale=10, seed=seed,
                 belly_amt=0.55, back_amt=0.35, spots="#9c8450", spot_amt=0.2, spot_scale=18)


def fleshy(seed, s=1.0):
    return wrinkly(crease=0.006 * s, scale=22, seed=seed, lump=0.01 * s, lump_scale=7, warts=0.002 * s, wart_scale=50)


def fingers(wrist, fwd, up, c, n=4, L=0.09, r=0.026, spread=50, curl=1.4, claw="#e8dcc0", palm_r=0.055):
    fwd, up = V(fwd).normalized(), V(up).normalized()
    up = (up - fwd * up.dot(fwd)).normalized()
    side = fwd.cross(up).normalized()
    w = V(wrist)
    palm = chain([w, w + fwd * palm_r * 0.9], [palm_r * 0.85, palm_r], color=c, subsurf=2, name="palm")
    deform(palm, lambda co: co - up * (co - w).dot(up) * 0.3)
    parts = [palm]
    for i in range(n):
        t = i / (n - 1) - 0.5
        d = (Matrix.Rotation(math.radians(spread * t), 3, up) @ fwd).normalized()
        base = w + fwd * palm_r * 1.15 + side * t * palm_r * 1.5
        p, _ = finger(base, d, L * (1 - 0.25 * abs(t) * 2), r, c, curl=curl, curl_axis=-up, n=4, tip=0.75,
                      claw=claw, claw_len=0.025)
        parts += p
    td = (fwd * 0.5 - side * 1.0 - up * 0.5).normalized()
    p, _ = finger(w + fwd * palm_r * 0.4 - side * palm_r * 0.8, td, L * 0.65, r * 1.05, c, curl=1.0,
                  curl_axis=-up, n=3, tip=0.75, claw=claw, claw_len=0.022)
    return parts + p


def build():
    c = skin_col(1)
    parts = []

    # ---- torso: huge chest and rounded shoulder mass, hunched forward
    tor = [(0, 0.09, 0.34), (0, 0.04, 0.46), (0, -0.02, 0.6), (0, 0.0, 0.74), (0, 0.03, 0.8)]
    torso = chain(tor, [0.12, 0.155, 0.2, 0.2, 0.16], color=c, subsurf=3, name="torso")
    sculpt(torso, fleshy(2))
    parts.append(torso)
    # chest / belly skin folds (horizontal bands)
    sculpt(torso, ribs_fn(0.4, 0.58, period=0.06, depth=-0.014, slope=0.02, sharp=8, sternum=0.0))
    # pectoral mass
    for sx in (1, -1):
        parts.append(ellipsoid((0.085 * sx, -0.14, 0.64), (0.1, 0.07, 0.09), roll=10 * sx, color=c,
                               sculpt_fn=fleshy(3 + sx, 0.6), name="pec"))
        parts.append(ellipsoid((0.195 * sx, -0.01, 0.74), (0.115, 0.115, 0.1), roll=-20 * sx, color=c,
                               sculpt_fn=fleshy(5 + sx), name="delt"))

    # ---- tiny head sunk low in the front of the chest
    head_c = V((0, -0.2, 0.71))
    parts.append(ellipsoid(head_c, (0.06, 0.055, 0.058), color=c, sculpt_fn=fleshy(8, 0.4), name="head"))
    parts.append(chain([(-0.06, -0.19, 0.745), (0, -0.25, 0.755), (0.06, -0.19, 0.745)], [0.016, 0.02, 0.016],
                       color=c, subsurf=2, name="brow"))
    # wide grumpy mouth
    up_c, up_r = (0, -0.235, 0.69), (0.05, 0.03, 0.018)
    lo_c, lo_r = (0, -0.23, 0.66), (0.048, 0.03, 0.018)
    parts.append(ellipsoid(up_c, up_r, pitch=-10, color=mouth_colour(c, upper=True, inner="#8c4a44", thresh=0.35), name="lip"))
    parts.append(ellipsoid(lo_c, lo_r, pitch=20, color=mouth_colour(c, upper=False, inner="#8c4a44", thresh=0.35), name="jaw"))
    parts.append(sphere(0.03, seg=12, rings=8, sx=1.5, sz=0.7, color=hexc("#4e2a26"), name="mouth").at(0, -0.22, 0.675))
    parts += rim_teeth(up_c, up_r, pitch=-10, n=7, arc=160, upper=True, length=0.014, r=0.005, inset=0.86, zf=0.2,
                       color="#ece2c6", fangs=[(-45, 1.6), (45, 1.6)], seed=2)
    parts += rim_teeth(lo_c, lo_r, pitch=20, n=5, arc=140, upper=False, length=0.012, r=0.005, inset=0.84, zf=0.3,
                       color="#ece2c6", fangs=[(-35, 1.8), (35, 1.8)], seed=3)
    side = []
    side.append(glow_eye((0.028, -0.247, 0.725), 0.0095, color="#ffb84a"))
    side.append(sphere(0.008, seg=8, rings=6, color=hexc("#6a5634"), name="nostril").at(0.01, -0.258, 0.71))
    # jowl folds around the head
    side.append(chain([(0.05, -0.17, 0.75), (0.075, -0.2, 0.69), (0.055, -0.21, 0.635)], [0.028, 0.03, 0.025],
                      color=c, subsurf=2, name="jowl"))
    parts += side + [s.mirrored() for s in side]

    # ---- legs: short and thick, wide stance
    for sx, kn in ((1, (0.21, -0.02, 0.19)), (-1, (-0.2, 0.04, 0.18))):
        hip = V((0.11 * sx, 0.1, 0.32))
        k = V(kn)
        a = V((0.19 * sx, k.y + 0.07, 0.06))
        leg = chain([hip, hip.lerp(k, 0.5) + V((0.02 * sx, 0, 0.02)), k, k.lerp(a, 0.5), a, a + V((0, -0.02, -0.03))],
                    [0.11, 0.095, 0.075, 0.07, 0.058, 0.05], color=c, subsurf=2, name="leg")
        sculpt(leg, fleshy(10 + sx))
        parts.append(leg)
        parts.append(ellipsoid(a + V((0, -0.04, -0.03)), (0.065, 0.085, 0.032), color=c, name="foot"))
        parts += fingers(a + V((0, -0.08, -0.035)), (0.2 * sx, -1, -0.1), (0, 0, 1), c, n=3, L=0.05, r=0.022,
                         spread=60, curl=0.4, palm_r=0.035)

    # ---- arms: left knuckles down, right clutching a strapped rock
    la = [(-0.21, -0.02, 0.75), (-0.28, -0.04, 0.62), (-0.31, -0.06, 0.47), (-0.305, -0.11, 0.32), (-0.29, -0.16, 0.18),
          (-0.28, -0.18, 0.13), (-0.277, -0.195, 0.075)]
    larm = chain(la, [0.105, 0.085, 0.068, 0.085, 0.066, 0.058, 0.05], color=c, subsurf=2, name="larm")
    sculpt(larm, fleshy(13))
    parts.append(larm)
    parts += fist((-0.275, -0.2, 0.065), (0, -0.35, -1), (0, -1, 0.35), 0.062, c, claw="#e8dcc0")

    ra = [(0.21, -0.02, 0.75), (0.29, -0.05, 0.62), (0.32, -0.09, 0.48), (0.295, -0.15, 0.37), (0.26, -0.2, 0.3),
          (0.24, -0.225, 0.28), (0.225, -0.245, 0.265)]
    rarm = chain(ra, [0.105, 0.085, 0.068, 0.085, 0.066, 0.058, 0.05], color=c, subsurf=2, name="rarm")
    sculpt(rarm, fleshy(14))
    parts.append(rarm)
    rock_c = V((0.19, -0.3, 0.22))
    straps = [(0.3, 0.2, 1), (1, -0.4, 0.2)]
    rock = sphere(0.08, seg=36, rings=24, sx=1.05, sy=0.92, sz=1.12,
                  color=strap_colour(flesh("#b4b0a6", dark="#77746c", amount=0.3, scale=14, seed=4), rock_c, straps,
                                     width=0.012, strap="#3a342c"), name="rock")
    rock.at(rock_c).rot(10, 25, 30)
    sculpt(rock, wrinkly(crease=0.006, scale=16, seed=9, lump=0.014, lump_scale=6))
    sculpt(rock, strap_ridge(rock_c, straps, width=0.013, height=0.008))
    parts.append(rock)
    parts += fingers(ra[6], (-0.35, -0.55, -0.6), (0.6, -0.4, 0.5), c, spread=55, L=0.11, r=0.028, curl=2.0, palm_r=0.058)

    print("[strider] raw tris", raw_tris(parts))
    return parts
