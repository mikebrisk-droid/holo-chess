"""Towerworm — brown segmented worm rearing straight up like a tower, tail coiled on the ground,
little spiky legs along its body and a gaping toothed maw on top (K'lor'slug-inspired rook)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "towerworm", "name": "Tower Worm", "side": "neutral", "kind": "monster",
        "piece": "r", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.1}

BROWN = "#a8693a"
DARK = "#5a341a"
BELLY = "#cf9a66"


def body_col(seed=0):
    base = flesh(BROWN, dark=DARK, back="#8a5530", amount=0.24, scale=11, seed=seed, back_amt=0.35,
                 spots="#6e4222", spot_amt=0.25, spot_scale=20)
    bc = hexc(BELLY)

    def f(p, n):
        c = base(p, n)
        # ventral stripe: front of the rising column, underside of the coil
        k = smoothstep(0.35, 0.85, -n.y) * smoothstep(0.12, 0.25, p.z) + smoothstep(-0.2, -0.7, n.z) * 0.8
        return mix(c, bc, min(1.0, k) * 0.6)
    return f


def build():
    c = body_col(1)
    parts = []

    # ---- body path: head end (top) -> column -> bend to ground -> coil -> tail tip
    ctrl = [(0, -0.075, 0.80), (0, -0.03, 0.735), (0.018, 0.0, 0.63), (0.0, 0.025, 0.5), (-0.022, 0.045, 0.36),
            (-0.005, 0.06, 0.23), (0.04, 0.1, 0.12), (0.13, 0.17, 0.075),
            (0.255, 0.06, 0.07), (0.235, -0.15, 0.065), (0.06, -0.27, 0.06), (-0.16, -0.22, 0.055),
            (-0.265, -0.03, 0.045), (-0.2, 0.17, 0.04), (-0.06, 0.25, 0.035), (0.03, 0.24, 0.03)]
    path, L = resample(spline(ctrl, 400), 230)

    def prof(s):
        keys = [(0.0, 0.082), (0.08, 0.09), (0.25, 0.097), (0.33, 0.096), (0.42, 0.078), (0.6, 0.058),
                (0.82, 0.04), (1.0, 0.014)]
        for (s0, r0), (s1, r1) in zip(keys, keys[1:]):
            if s <= s1:
                t = (s - s0) / (s1 - s0)
                return r0 + (r1 - r0) * (t * t * (3 - 2 * t))
        return keys[-1][1]
    period = 0.052
    radii = []
    for i in range(len(path)):
        s = i / (len(path) - 1)
        g = 0.5 + 0.5 * math.cos(2 * math.pi * (s * L) / period)
        radii.append(prof(s) * (0.95 + 0.075 * g ** 0.6))
    # keep the coil resting on (not sinking into) the ground, with a gentle undulation
    for i, p in enumerate(path):
        s = i / (len(path) - 1)
        if s > 0.3:
            p.z = max(p.z, radii[i] * 1.02 + 0.004 + 0.004 * math.sin(s * 40))
    body = tube(path, radii, seg=16, color=c, name="body")
    sculpt(body, wrinkly(crease=0.004, scale=30, seed=4, lump=0.007, lump_scale=9, warts=0.004, wart_scale=50))
    parts.append(body)

    # ---- spiky twig-legs along the column and coil
    rng_s = [0.1, 0.17, 0.24, 0.31, 0.5, 0.6, 0.7, 0.8]
    for k, s in enumerate(rng_s):
        i = int(s * (len(path) - 1))
        p = path[i]
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        r = radii[i]
        for sgn in (1, -1):
            if s < 0.4:
                # column: legs stick out sideways, slightly forward, angled down
                out = V((sgn, -0.25, 0.0))
                out = (out - t * out.dot(t)).normalized()
                base = p + out * r * 0.8
                knee = base + out * 0.06 + V((0, -0.01, 0.03 if k % 2 else 0.015))
                foot = knee + out * 0.035 + V((0, -0.02, -0.045))
                rr = 0.02 * (1.15 - s)
            else:
                # coil: outward side only touches the ground
                side = t.cross(V((0, 0, 1))).normalized() * sgn
                base = p + side * r * 0.8
                knee = base + side * 0.045 + V((0, 0, 0.03))
                foot = knee + side * 0.03 + V((0, 0, -0.06))
                foot.z = max(foot.z, 0.022)
                rr = 0.012 + 0.006 * (1 - s)
            parts.append(chain([base, knee, foot], [rr, rr * 0.8, rr * 0.55], color=c, subsurf=1, name="leg"))
            parts.append(spike(foot, foot + (foot - knee).normalized() * 0.022, rr * 0.55, color="#d8c4a0", name="clawtip"))
            parts.append(spike(knee, knee + (knee - base).normalized() * 0.02 + V((0, 0, 0.015)), rr * 0.5,
                               color=c, name="spur"))

    # ---- head: bent forward on top of the tower with a gaping maw
    n_before = len(parts)
    cran_c, cran_r = (0, -0.115, 0.845), (0.088, 0.085, 0.078)
    parts.append(ellipsoid(cran_c, cran_r, pitch=-20, color=c,
                           sculpt_fn=wrinkly(crease=0.004, scale=30, seed=6, lump=0.008, lump_scale=10), name="cranium"))
    up_c, up_r = (0, -0.185, 0.88), (0.078, 0.09, 0.04)
    UP_P = -32
    parts.append(ellipsoid(up_c, up_r, pitch=UP_P, color=mouth_colour(c, upper=True, inner="#b05860", thresh=0.25),
                           sculpt_fn=wrinkly(crease=0.003, scale=36, seed=7, lump=0.005, lump_scale=14), name="upper"))
    lo_c, lo_r = (0, -0.175, 0.765), (0.072, 0.085, 0.034)
    LO_P = 26
    parts.append(ellipsoid(lo_c, lo_r, pitch=LO_P, color=mouth_colour(c, upper=False, inner="#b05860", thresh=0.25),
                           sculpt_fn=wrinkly(crease=0.003, scale=36, seed=8, lump=0.005, lump_scale=14), name="lower"))
    parts.append(sphere(0.062, seg=16, rings=10, sz=1.2, color=hexc("#5a2228"), name="throat").at(0, -0.135, 0.82))
    parts += rim_teeth(up_c, up_r, pitch=UP_P, n=13, arc=220, upper=True, length=0.034, r=0.0075, inset=0.88,
                       zf=0.2, out=0.12, fangs=[(-35, 1.6), (35, 1.6), (0, 1.3)], seed=5)
    parts += rim_teeth(lo_c, lo_r, pitch=LO_P, n=11, arc=210, upper=False, length=0.03, r=0.007, inset=0.86,
                       zf=0.3, out=0.1, fangs=[(-30, 1.5), (30, 1.5)], seed=6)
    tongue = chain([(0, -0.13, 0.79), (0, -0.19, 0.775), (0.01, -0.225, 0.77)], [0.03, 0.026, 0.016],
                   color=hexc("#c4646a"), subsurf=2, name="tongue")
    parts.append(tongue)
    side = []
    side.append(chain([(0.06, -0.12, 0.84), (0.065, -0.155, 0.8), (0.055, -0.185, 0.765)], [0.04, 0.034, 0.024],
                      color=c, subsurf=2, name="cheek"))
    side.append(chain([(0.03, -0.2, 0.935), (0.06, -0.17, 0.93), (0.075, -0.13, 0.91)], [0.016, 0.02, 0.014],
                      color=c, subsurf=2, name="brow"))
    side.append(glow_eye((0.05, -0.2, 0.918), 0.012, color="#ffb030"))
    # head spikes (a little crown of horny nubs)
    for (x, y, z, dx, dy, dz, r) in [(0.035, -0.08, 0.91, 0.2, 0.5, 1, 0.014), (0.07, -0.1, 0.88, 0.8, 0.3, 0.6, 0.012),
                                     (0.02, -0.03, 0.88, 0.2, 1, 0.5, 0.012)]:
        b = V((x, y, z))
        side.append(spike(b, b + V((dx, dy, dz)).normalized() * 0.04, r, color="#c8b088", name="nub"))
    parts += side + [s.mirrored() for s in side]
    transform_all(parts[n_before:], scale=1.15, pivot=(0, -0.09, 0.8))

    print("[towerworm] raw tris", raw_tris(parts))
    return parts
