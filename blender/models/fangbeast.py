"""Fangbeast — pale blue-grey stalking quadruped with a huge gaping maw (Molator / Ng'ok inspired knight)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "fangbeast", "name": "Fangbeast", "side": "neutral", "kind": "monster",
        "piece": "n", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.1}

BASE = "#a6b9c5"
DARK = "#56697a"
BELLY = "#d0d8d8"


def skin_col(seed=0):
    return flesh(BASE, dark=DARK, belly=BELLY, back="#8296a4", amount=0.26, scale=10, seed=seed,
                 belly_amt=0.65, back_amt=0.45, spots="#66798a", spot_amt=0.28, spot_scale=18)


def paw(wrist, fwd, c, toes=4, spread=70, L=0.06, r=0.016, claw="#ddd2b6"):
    parts = []
    base = math.atan2(fwd[1], fwd[0])
    parts.append(sphere(r * 2.3, seg=14, rings=9, sx=1.1, sy=1.2, sz=0.6, color=c, name="paw").at(V(wrist) + V((0, 0, -0.008))))
    for i in range(toes):
        a = base + math.radians(spread) * (i / (toes - 1) - 0.5)
        d = V((math.cos(a), math.sin(a), -0.25))
        p, _ = finger(V(wrist) + d * 0.01, d, L * (1 - 0.15 * abs(i - (toes - 1) / 2)), r, c, curl=-0.5,
                      curl_axis=(0, 0, 1), n=4, tip=0.75, claw=claw, claw_len=0.03)
        parts += p
    return parts


def build():
    c = skin_col(1)
    parts = []

    # ---- body: high hunched shoulders, back sloping down to the rump
    spine = [(0, 0.30, 0.30), (0, 0.20, 0.335), (0, 0.08, 0.37), (0, -0.03, 0.405), (0, -0.12, 0.43),
             (0, -0.19, 0.45)]
    body = chain(spine, [0.095, 0.115, 0.125, 0.135, 0.12, 0.095], color=c, subsurf=3, name="body")
    sculpt(body, wrinkly(crease=0.006, scale=24, seed=2, lump=0.012, lump_scale=7, warts=0.005, wart_scale=40))
    parts.append(body)
    # sagging belly / chest
    belly = chain([(0, 0.12, 0.30), (0, -0.02, 0.31), (0, -0.12, 0.35)], [0.085, 0.1, 0.085], color=c,
                  subsurf=2, name="belly")
    sculpt(belly, wrinkly(crease=0.004, scale=30, seed=4, lump=0.006))
    parts.append(belly)
    # spinal ridge knobs
    for i, t in enumerate([0.18, 0.34, 0.5, 0.66, 0.82]):
        p = V(spine[0]).lerp(V(spine[-1]), t)
        parts.append(sphere(0.024 - 0.002 * abs(i - 2), seg=10, rings=7, sy=1.5, sz=0.8, color=c, name="ridge")
                     .at(p + V((0, 0, 0.105 + 0.012 * math.sin(t * 3)))))
    # short tail
    tail = chain([(0, 0.30, 0.30), (0.025, 0.37, 0.275), (0.08, 0.41, 0.235), (0.14, 0.415, 0.2),
                  (0.19, 0.39, 0.18), (0.22, 0.355, 0.175)],
                 [0.06, 0.045, 0.034, 0.025, 0.016, 0.008], color=c, subsurf=2, name="tail")
    sculpt(tail, wrinkly(crease=0.003, scale=40, seed=3))
    parts.append(tail)

    # ---- head: cranium + snout raised, lower jaw dropped -> gaping maw
    HEAD_PITCH_UP = -24
    JAW_PITCH = 30
    cran_c, cran_r = (0, -0.235, 0.485), (0.105, 0.1, 0.09)
    snout_c, snout_r = (0, -0.31, 0.505), (0.095, 0.115, 0.055)
    jaw_c, jaw_r = (0, -0.30, 0.335), (0.088, 0.12, 0.038)
    parts.append(ellipsoid(cran_c, cran_r, pitch=-8, color=c, sculpt_fn=wrinkly(crease=0.004, scale=30, seed=6, lump=0.008, lump_scale=9), name="cranium"))
    upper = ellipsoid(snout_c, snout_r, pitch=HEAD_PITCH_UP, color=mouth_colour(c, upper=True, thresh=0.35),
                      sculpt_fn=wrinkly(crease=0.003, scale=34, seed=7, lump=0.006, lump_scale=12), name="snout")
    parts.append(upper)
    lower = ellipsoid(jaw_c, jaw_r, pitch=JAW_PITCH, color=mouth_colour(c, upper=False, thresh=0.35),
                      sculpt_fn=wrinkly(crease=0.003, scale=34, seed=8, lump=0.005, lump_scale=12), name="jaw")
    parts.append(lower)
    # jaw hinge muscles linking skull and lower jaw
    side = []
    side.append(chain([(0.065, -0.2, 0.47), (0.07, -0.222, 0.41), (0.06, -0.25, 0.355)], [0.05, 0.045, 0.034],
                      color=c, subsurf=2, name="cheek"))
    # throat / mouth cavity
    parts.append(sphere(0.07, seg=16, rings=10, sx=1.0, sy=1.1, sz=1.1, color=hexc("#6a2a32"), name="throat")
                 .at(0, -0.24, 0.415))
    tongue = chain([(0, -0.23, 0.385), (0, -0.29, 0.365), (0.0, -0.33, 0.35)], [0.032, 0.028, 0.02],
                   color=hexc("#c0646c"), subsurf=2, name="tongue")
    parts.append(tongue)
    # teeth
    parts += rim_teeth(snout_c, snout_r, pitch=HEAD_PITCH_UP, n=13, arc=210, upper=True, length=0.04, r=0.0085,
                       inset=0.88, zf=0.15, out=0.15, fangs=[(-38, 1.7), (38, 1.7)], seed=1)
    parts += rim_teeth(jaw_c, jaw_r, pitch=JAW_PITCH, n=11, arc=200, upper=False, length=0.034, r=0.008,
                       inset=0.86, zf=0.3, out=0.1, fangs=[(-30, 1.6), (30, 1.6)], seed=2)
    # brow ridges + small glowing eyes
    side.append(chain([(0.035, -0.30, 0.565), (0.07, -0.27, 0.565), (0.09, -0.23, 0.55)], [0.018, 0.022, 0.016],
                      color=c, subsurf=2, name="brow"))
    side.append(glow_eye((0.062, -0.305, 0.548), 0.013, color="#ffcf40"))
    # small horns at the back of the head (two pairs, curling back)
    side.append(horn((0.06, -0.19, 0.555), [(0.08, -0.15, 0.62), (0.13, -0.11, 0.63), (0.15, -0.12, 0.6)], 0.022,
                     color="#d6ccb0", n=9))
    side.append(horn((0.09, -0.17, 0.52), [(0.13, -0.14, 0.55), (0.165, -0.13, 0.53), (0.17, -0.15, 0.5)], 0.016,
                     color="#d6ccb0", n=8))
    # warty cheek bumps
    side.append(sphere(0.014, seg=10, rings=7, color=c, name="wart").at(0.09, -0.26, 0.49))
    side.append(sphere(0.011, seg=10, rings=7, color=c, name="wart").at(0.1, -0.22, 0.45))

    # ---- legs
    # hind legs: hip -> knee forward/out -> hock back -> paw
    hind = chain([(0.07, 0.25, 0.32), (0.14, 0.215, 0.27), (0.19, 0.16, 0.215), (0.205, 0.235, 0.15),
                  (0.205, 0.295, 0.1), (0.2, 0.25, 0.04)],
                 [0.085, 0.072, 0.055, 0.042, 0.036, 0.03], color=c, subsurf=2, name="hind")
    sculpt(hind, wrinkly(crease=0.004, scale=34, seed=9, lump=0.006, lump_scale=12))
    side.append(hind)
    side += paw((0.2, 0.235, 0.025), (0.25, -1, 0), c, toes=4)
    parts += side + [s.mirrored() for s in side]

    # front legs (asymmetric stalking step): shoulder -> elbow out -> wrist -> paw
    for sx, elbow, wrist, lift in [(1, (0.25, -0.13, 0.22), (0.25, -0.265, 0.06), 0.035),
                                   (-1, (-0.25, -0.07, 0.2), (-0.265, -0.15, 0.035), 0.0)]:
        sh = V((0.09 * sx, -0.07, 0.39))
        e, w = V(elbow), V(wrist)
        leg = chain([sh, sh.lerp(e, 0.5) + V((0, 0, 0.03)), e, e.lerp(w, 0.45) + V((0.015 * sx, 0, 0)), w],
                    [0.075, 0.058, 0.044, 0.04, 0.03], color=c, subsurf=2, name="front")
        sculpt(leg, wrinkly(crease=0.004, scale=34, seed=10 + sx, lump=0.006, lump_scale=12))
        parts.append(leg)
        parts += paw(w + V((0, 0, -0.01)), (0.2 * sx, -1, 0 if not lift else 0.0), c, toes=4)

    transform_all(parts, scale=0.97)
    print("[fangbeast] raw tris", raw_tris(parts))
    return parts
