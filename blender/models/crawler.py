"""Crawler — spindly orange stick-creature with curly head stalks, rearing up (dejarik-inspired pawn)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "crawler", "name": "Curlstalk Crawler", "side": "neutral", "kind": "monster",
        "piece": "p", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.07}

ORANGE = "#f08a3c"
DARK = "#a1461e"
BELLY = "#f2b070"
Z = V((0, 0, 1))


def col(seed=0):
    return flesh(ORANGE, dark=DARK, belly=BELLY, back="#c8662a", amount=0.24, scale=14, seed=seed,
                 belly_amt=0.6, back_amt=0.3)


def curl_axis(d, toward):
    a = V(d).normalized().cross(V(toward).normalized())
    return a if a.length > 1e-4 else V((1, 0, 0))


def curly_digits(wrist, dirs, length, r, c, curl=4.0, toward=None):
    """Curly tentacle fingers/toes from a wrist; each curls toward `toward` (or up)."""
    parts = []
    for d in dirs:
        d = V(d).normalized()
        ax = curl_axis(d, toward if toward is not None else Z)
        p, _ = tentacle(V(wrist), d, length, r, r * 0.35, ax, curl=curl, power=2.2, n=12, color=c, seg=7)
        parts += p
    return parts


def limb(pts, radii, c, knob_at=None, knob_r=None):
    lp = chain(pts, radii, color=c, subsurf=2, name="limb")
    sculpt(lp, rings_along(pts, period=0.026, depth=0.0013, sharp=4))
    sculpt(lp, wrinkly(crease=0.002, scale=60, seed=len(pts), lump=0.003, lump_scale=25))
    parts = [lp]
    if knob_at is not None:
        parts.append(sphere(knob_r, seg=12, rings=8, color=c, name="joint").at(pts[knob_at]))
    return parts


def build():
    c = col(1)
    parts = []

    # ---- torso: thin segmented column leaning back (rearing up)
    tpts = [(0, 0.035, 0.235), (0, 0.03, 0.27), (0, 0.02, 0.305), (0, 0.005, 0.34), (0, -0.005, 0.375),
            (0, -0.012, 0.405)]
    torso = chain(tpts, [0.05, 0.062, 0.055, 0.048, 0.054, 0.04], color=c, subsurf=2, name="torso")
    sculpt(torso, rings_along(tpts, period=0.03, depth=0.0045, sharp=5))
    sculpt(torso, wrinkly(crease=0.003, scale=50, seed=3, lump=0.005, lump_scale=18))
    parts.append(torso)
    # short curling tail
    p, _ = tentacle((0, 0.05, 0.245), (0, 1, -0.12), 0.16, 0.03, 0.008, (1, 0, 0), curl=4.2, power=2.0,
                    n=14, color=c, seg=9)
    parts += p

    # ---- head: small knobbly skull on a thin neck, snout open with teeth
    parts.append(chain([(0, -0.012, 0.405), (0, -0.025, 0.44)], [0.032, 0.03], color=c, subsurf=2, name="neck"))
    head = chain([(0, -0.012, 0.452), (0, -0.04, 0.468), (0, -0.078, 0.47)], [0.042, 0.044, 0.026],
                 color=c, subsurf=2, name="head")
    sculpt(head, wrinkly(crease=0.003, scale=45, seed=8, lump=0.004, lump_scale=20))
    parts.append(head)
    dome = chain([(0, -0.03, 0.47), (0, -0.008, 0.497)], [0.036, 0.03], color=c, subsurf=2, name="dome")
    parts.append(dome)
    jaw = chain([(0, -0.03, 0.44), (0, -0.065, 0.42), (0, -0.088, 0.415)], [0.026, 0.02, 0.014],
                color=c, subsurf=2, name="jaw")
    parts.append(jaw)
    parts.append(sphere(0.026, seg=14, rings=9, sx=0.9, sy=1.1, sz=0.7, color=hexc("#5c2026"),
                        name="mouth").at(0, -0.055, 0.443))
    parts += teeth_row([(-0.018, -0.07, 0.457), (0, -0.098, 0.46), (0.018, -0.07, 0.457)], 5, (0, -0.2, -1),
                       0.016, 0.0045, color="#f0e6c8", seed=2)
    parts += teeth_row([(-0.014, -0.065, 0.425), (0, -0.09, 0.42), (0.014, -0.065, 0.425)], 3, (0, -0.2, 1),
                       0.012, 0.004, color="#f0e6c8", seed=5)

    side = []
    # small glowing eyes on the brow
    side.append(glow_eye((0.022, -0.07, 0.485), 0.009, color="#ffe070"))
    side.append(sphere(0.014, seg=10, rings=7, color=c, name="brow").at(0.024, -0.062, 0.494))

    # ---- curly head stalks: two big scrolls up/out, two small ones back
    d = V((0.55, 0.1, 1.0)).normalized()
    p, _ = tentacle((0.018, -0.01, 0.5), d, 0.26, 0.022, 0.007, curl_axis(d, (1, 0.2, 0)), curl=5.2,
                    power=2.6, n=22, color=c, seg=9)
    side += p
    d2 = V((1.0, 0.25, 0.35)).normalized()
    p, _ = tentacle((0.03, -0.02, 0.475), d2, 0.15, 0.014, 0.005, curl_axis(d2, (0, 0, -1)), curl=4.8,
                    power=2.4, n=16, color=c, seg=8)
    side += p

    # ---- arms: upper pair raised, curly fingers splayed
    side += limb([(0.03, -0.012, 0.385), (0.08, -0.02, 0.395), (0.125, -0.035, 0.405), (0.15, -0.06, 0.45),
                  (0.165, -0.08, 0.49)], [0.025, 0.021, 0.02, 0.018, 0.015], c, knob_at=2, knob_r=0.024)
    side += curly_digits((0.168, -0.085, 0.495), [(0.4, -0.3, 1), (0.9, -0.4, 0.5), (0.1, -1, 0.6)],
                         0.075, 0.0105, c, curl=4.2, toward=(0, 0.4, -1))
    # lower pair reaching forward
    side += limb([(0.03, 0.0, 0.315), (0.075, -0.02, 0.3), (0.115, -0.05, 0.28), (0.13, -0.1, 0.25),
                  (0.135, -0.14, 0.23)], [0.023, 0.019, 0.018, 0.016, 0.014], c, knob_at=2, knob_r=0.022)
    side += curly_digits((0.135, -0.145, 0.228), [(0.5, -1, -0.2), (0, -1, -0.4), (-0.4, -1, 0.1)],
                         0.065, 0.0095, c, curl=4.0, toward=(0, 0, -1))
    parts += side + [s.mirrored() for s in side]

    # ---- gangly legs (asymmetric stride): right leg forward, left leg back
    for sx, knee, ankle, fwd in [(1, (0.16, -0.05, 0.215), (0.165, -0.085, 0.035), -1),
                                 (-1, (-0.155, 0.06, 0.2), (-0.15, 0.115, 0.035), 1)]:
        hip = V((0.035 * sx, 0.035, 0.245))
        k, a = V(knee), V(ankle)
        parts += limb([hip, hip.lerp(k, 0.5) + V((0, 0, 0.012)), k, k.lerp(a, 0.5) + V((0.01 * sx, 0, 0)), a],
                      [0.032, 0.027, 0.024, 0.021, 0.02], c, knob_at=2, knob_r=0.03)
        # ankle knob and curly toes
        parts.append(sphere(0.02, seg=10, rings=7, color=c, name="heel").at(a + V((0, 0.01 * fwd * -1, -0.008))))
        ang0 = math.atan2(-1, 0.25 * sx) if fwd < 0 else math.atan2(-1, 0.4 * sx)
        dirs = [(math.cos(ang0 + t), math.sin(ang0 + t), -0.15) for t in (-0.7, 0.0, 0.7)]
        dirs.append((-math.cos(ang0) * 0.5, -math.sin(ang0), -0.15))  # back spur toe
        parts += curly_digits(a + V((0, 0, -0.012)), dirs, 0.09, 0.011, c, curl=3.6)

    print("[crawler] raw tris", raw_tris(parts))
    return parts
