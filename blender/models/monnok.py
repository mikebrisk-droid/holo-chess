"""Monnok — olive-green bulbous lumpy sac-body on many crab-like legs, a cluster of glowing eye-bumps
and a toothy maw with little mandibles (Monnok-inspired alt piece)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "monnok", "name": "Monnok", "side": "neutral", "kind": "monster",
        "piece": "p", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.1}

OLIVE = "#8f9c3e"
DARK = "#4b5a20"
BELLY = "#c4c070"


def skin_col(seed=0):
    return flesh(OLIVE, dark=DARK, belly=BELLY, back="#7d8a32", amount=0.3, scale=10, seed=seed,
                 belly_amt=0.6, back_amt=0.3, spots="#5a6826", spot_amt=0.3, spot_scale=18)


def build():
    c = skin_col(1)
    parts = []

    # ---- body: big lumpy sac, swelling up at the back, plus a cluster of bulges
    body = ellipsoid((0, 0.03, 0.37), (0.195, 0.215, 0.17), pitch=12, color=c, seg=32, rings=22,
                     sculpt_fn=wrinkly(crease=0.006, scale=20, seed=2, lump=0.02, lump_scale=5, warts=0.006, wart_scale=36),
                     name="body")
    parts.append(body)
    lumps = [(0.0, 0.08, 0.5, 0.11), (0.09, 0.0, 0.5, 0.08), (-0.1, 0.02, 0.49, 0.085), (0.06, 0.15, 0.46, 0.09),
             (-0.07, 0.14, 0.47, 0.08), (0.14, 0.08, 0.42, 0.075), (-0.14, 0.09, 0.41, 0.075), (0.0, 0.2, 0.38, 0.08),
             (0.03, -0.06, 0.5, 0.07)]
    for i, (x, y, z, r) in enumerate(lumps):
        parts.append(ellipsoid((x, y, z), (r, r * 1.05, r * 0.85), color=c,
                               sculpt_fn=wrinkly(crease=0.004, scale=30, seed=10 + i, lump=0.008, lump_scale=12),
                               seg=18, rings=12, name="lump"))
    # under-belly
    parts.append(ellipsoid((0, 0.0, 0.25), (0.15, 0.16, 0.09), color=c, sculpt_fn=wrinkly(crease=0.004, scale=30, seed=4),
                           name="belly"))

    # ---- face: low at the front, wide toothy maw + mandibles
    up_c, up_r = (0, -0.175, 0.315), (0.085, 0.06, 0.035)
    lo_c, lo_r = (0, -0.165, 0.255), (0.075, 0.055, 0.03)
    parts.append(ellipsoid(up_c, up_r, pitch=-12, color=mouth_colour(c, upper=True, inner="#9a4a40", thresh=0.3), name="lip"))
    parts.append(ellipsoid(lo_c, lo_r, pitch=22, color=mouth_colour(c, upper=False, inner="#9a4a40", thresh=0.3), name="jaw"))
    parts.append(sphere(0.055, seg=14, rings=9, sx=1.3, sz=0.8, color=hexc("#4a2420"), name="throat").at(0, -0.15, 0.285))
    parts += rim_teeth(up_c, up_r, pitch=-12, n=11, arc=190, upper=True, length=0.026, r=0.006, inset=0.88, zf=0.2,
                       color="#ece6c4", fangs=[(-40, 1.5), (40, 1.5)], seed=3)
    parts += rim_teeth(lo_c, lo_r, pitch=22, n=9, arc=180, upper=False, length=0.02, r=0.0055, inset=0.86, zf=0.3,
                       color="#ece6c4", seed=4)

    side = []
    # mandibles / pedipalps reaching forward
    for (x, z, L) in ((0.06, 0.25, 0.11),):
        d = V((0.25, -1, -0.5)).normalized()
        p, pts = tentacle((x, -0.17, z), d, L, 0.016, 0.006, d.cross(V((-0.4, 0, -1)).normalized()), curl=1.6,
                          power=1.5, n=10, color=c, seg=8)
        side += p
        side.append(spike(pts[-1], pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.02, 0.006, color="#d8d0a0"))

    # eye bumps with glowing eyes (several, asymmetric sizes)
    eyes = [(0.055, -0.185, 0.395, 0.034, 0.014), (0.125, -0.14, 0.43, 0.028, 0.011), (0.03, -0.15, 0.475, 0.026, 0.01)]
    for (x, y, z, r, er) in eyes:
        side.append(sphere(r, seg=14, rings=9, color=c, name="eyebump").at(x, y, z))
        d = V((x * 0.6, -1, (z - 0.38) * 1.5)).normalized()
        side.append(glow_eye(V((x, y, z)) + d * (r * 0.8), er, color="#ffe066"))

    # ---- crab legs: up-out to a high knee, then down to a spiky foot
    for k, ang in enumerate((52, 95, 138)):
        a = math.radians(ang)
        dirv = V((math.sin(a), -math.cos(a), 0))
        base = V((0, 0.02, 0.3)) + dirv * 0.16
        knee = V((0, 0.02, 0.0)) + dirv * 0.255 + V((0, 0, 0.535 - 0.035 * k))
        ankle = V((0, 0.02, 0.0)) + dirv * 0.35 + V((0, 0, 0.2))
        foot = V((0, 0.02, 0.0)) + dirv * 0.39 + V((0, 0, 0.012))
        rr = 0.03 - 0.003 * k
        leg = chain([base, base.lerp(knee, 0.5) + V((0, 0, 0.02)), knee, knee.lerp(ankle, 0.5) + dirv * 0.012, ankle],
                    [rr * 1.2, rr, rr * 0.9, rr * 0.75, rr * 0.6], color=c, subsurf=2, name="leg")
        sculpt(leg, wrinkly(crease=0.003, scale=50, seed=20 + k, lump=0.003))
        side.append(leg)
        side.append(sphere(rr * 1.15, seg=10, rings=7, color=c, name="knee").at(knee))
        side.append(sphere(rr * 0.8, seg=10, rings=7, color=c, name="ankle").at(ankle))
        side.append(spike(ankle, foot, rr * 0.6, color=hexc("#b8ad70"), bend=dirv * 0.012, name="foot"))
        # little spur at the knee
        side.append(spike(knee, knee + V((0, 0, 0.035)) + dirv * 0.02, rr * 0.45, color=c, name="spur"))
    parts += side + [s.mirrored() for s in side]

    # one extra eye off-centre + central brow eye
    parts.append(sphere(0.03, seg=14, rings=9, color=c, name="eyebump").at(-0.02, -0.19, 0.43))
    parts.append(glow_eye((-0.02, -0.215, 0.438), 0.013, color="#ffe066"))
    print("[monnok] raw tris", raw_tris(parts))
    return parts
