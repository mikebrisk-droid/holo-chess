"""Hopper — lime-green bulb-headed cyclops frog, crouched to pounce (dejarik-inspired pawn)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "hopper", "name": "Bulb Hopper", "side": "neutral", "kind": "monster",
        "piece": "p", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.09}

GREEN = "#9fcb3a"
DARK = "#5c8820"
BELLY = "#dfe08e"


def skin_col(seed=0):
    return flesh(GREEN, dark=DARK, belly=BELLY, back="#86b22e", amount=0.26, scale=11, seed=seed,
                 belly_amt=0.75, back_amt=0.3, spots="#5a7f1e", spot_amt=0.25, spot_scale=16)


def hand(wrist, fwd, spread, n, length, r, col, curl=-0.2):
    parts, digits = [], []
    base = math.atan2(fwd[1], fwd[0])
    for i in range(n):
        a = base + math.radians(spread) * ((i / (n - 1)) - 0.5) * 2
        d = V((math.cos(a), math.sin(a), -0.05))
        L = length * (1.0 - 0.2 * abs(i - (n - 1) / 2) / ((n - 1) / 2))
        p, pts = finger(V(wrist) + d * 0.008, d, L, r, col, curl=curl, curl_axis=(0, 0, 1), n=4,
                        pad=r * 1.35, tip=0.75)
        parts += p
        digits.append(pts)
    for i in range(n - 1):
        parts.append(web(digits[i], digits[i + 1], wrist, col, reach=0.88, sag=0.16, thickness=0.006, nu=5))
    return parts


def build():
    col = skin_col(1)
    parts = []

    # ---- torso: low-slung, leaning forward like a frog about to spring
    torso = skin([(0, 0.12, 0.15), (0, 0.05, 0.18), (0, -0.03, 0.205), (0, -0.08, 0.245), (0, -0.095, 0.29)],
                 [(0, 1), (1, 2), (2, 3), (3, 4)],
                 [0.095, 0.11, 0.10, 0.08, 0.07], color=col, subsurf=3, name="torso")
    sculpt(torso, wrinkly(crease=0.004, scale=34, seed=2, lump=0.008, lump_scale=9, warts=0.006, wart_scale=40))
    parts.append(torso)

    # ---- bulbous head: a big balloon swelling up and back from a short neck
    head = skin([(0, -0.10, 0.30), (0, -0.095, 0.35), (0, -0.065, 0.405), (0, -0.02, 0.445),
                 (0, 0.03, 0.47), (0, 0.075, 0.47)],
                [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)],
                [0.068, 0.085, 0.118, 0.135, 0.12, 0.07], color=col, subsurf=3, name="head")
    sculpt(head, wrinkly(crease=0.004, scale=26, seed=5, lump=0.014, lump_scale=6, warts=0.008, wart_scale=34))
    parts.append(head)

    # ---- the one huge eye, bulging from the front of the face (slightly off-centre)
    ex, ey, ez = 0.018, -0.175, 0.39
    parts += eye((ex, ey, ez), 0.066, look=(0.12, -1, -0.12), iris="#f2b324",
                 iris_r=0.58, pupil_r=0.34, seg=20, lid=GREEN, lid_angle=-38)
    sock = skin([(ex - 0.01, ey + 0.05, ez - 0.01), (ex, ey + 0.02, ez)], [(0, 1)], [0.07, 0.066],
                color=col, subsurf=2, name="socket")
    parts.append(sock)
    brow = chain([(ex - 0.07, ey + 0.02, ez + 0.035), (ex, ey - 0.005, ez + 0.065), (ex + 0.07, ey + 0.02, ez + 0.035)],
                 [0.02, 0.026, 0.02], color=col, subsurf=2, name="brow")
    parts.append(brow)

    # ---- wide frog mouth under the eye: broad jowls, dark gape, dropped jaw
    jowl = chain([(-0.085, -0.075, 0.30), (-0.04, -0.105, 0.305), (0.04, -0.105, 0.305), (0.085, -0.075, 0.30)],
                 [0.045, 0.05, 0.05, 0.045], color=col, subsurf=2, name="jowl")
    parts.append(jowl)
    mouth = sphere(0.07, seg=20, rings=10, sx=1.05, sy=0.55, sz=0.55, color=hexc("#5a2226"), name="mouth")
    parts.append(mouth.at(0, -0.108, 0.283))
    lip = chain([(-0.085, -0.10, 0.305), (-0.045, -0.15, 0.318), (0.045, -0.15, 0.318), (0.085, -0.10, 0.305)],
                [0.014, 0.017, 0.017, 0.014], color=col, subsurf=2, name="lip")
    parts.append(lip)
    jaw = skin([(-0.08, -0.09, 0.27), (-0.04, -0.14, 0.247), (0.04, -0.14, 0.247), (0.08, -0.09, 0.27),
                (0, -0.085, 0.25)],
               [(0, 1), (1, 2), (2, 3), (1, 4), (2, 4)],
               [0.02, 0.024, 0.024, 0.02, 0.035], color=col, subsurf=2, name="jaw")
    parts.append(jaw)
    parts += teeth_row([(-0.07, -0.125, 0.305), (0, -0.168, 0.315), (0.07, -0.125, 0.305)], 7,
                       (0, -0.25, -1), 0.032, 0.0095, color="#efe7cf", seed=3)
    parts += teeth_row([(-0.06, -0.12, 0.262), (0, -0.155, 0.255), (0.06, -0.12, 0.262)], 5,
                       (0, -0.3, 1), 0.024, 0.008, color="#efe7cf", seed=4)
    tongue = chain([(0, -0.09, 0.268), (0.0, -0.135, 0.266)], [0.022, 0.017], color=hexc("#b8505a"), subsurf=2, name="tongue")
    parts.append(tongue)

    # ---- one side (+X), mirrored
    side = []
    # arm: shoulder -> elbow (out, back) -> wrist planted forward
    arm = chain([(0.06, -0.09, 0.23), (0.12, -0.085, 0.195), (0.175, -0.07, 0.135), (0.183, -0.125, 0.085),
                 (0.175, -0.18, 0.045), (0.168, -0.215, 0.03)],
                [0.05, 0.042, 0.034, 0.036, 0.028, 0.024], color=col, subsurf=2, name="arm")
    sculpt(arm, wrinkly(crease=0.003, scale=45, seed=7))
    side.append(arm)
    side += hand((0.168, -0.225, 0.022), (0.3, -1, 0), 80, 4, 0.095, 0.0125, col)

    # frog leg: big thigh folded at the side, knee forward, heel up, long foot on ground
    leg = chain([(0.05, 0.11, 0.16), (0.12, 0.08, 0.17), (0.19, 0.02, 0.17), (0.215, 0.07, 0.12),
                 (0.205, 0.135, 0.07), (0.19, 0.16, 0.035)],
                [0.085, 0.08, 0.055, 0.042, 0.034, 0.028], color=col, subsurf=2, name="leg")
    sculpt(leg, wrinkly(crease=0.003, scale=40, seed=9, lump=0.004))
    side.append(leg)
    side += hand((0.19, 0.15, 0.022), (0.5, -1, 0), 84, 4, 0.12, 0.0125, col)

    parts += side + [p.mirrored() for p in side]

    for x, y, z, r in [(0.0, 0.07, 0.515, 0.026), (0.035, 0.10, 0.495, 0.019), (-0.03, 0.035, 0.55, 0.018)]:
        parts.append(sphere(r, seg=10, rings=7, color=col, name="knob").at(x, y, z))
    print("[hopper] raw tris", raw_tris(parts))
    return parts
