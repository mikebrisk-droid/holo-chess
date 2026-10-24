"""Shaman — skinny bone-pale biped with a big screaming skull and backswept horns, a twisted spiral
spear raised overhead (Ghhhk-inspired bishop)."""
import math
from holo.core import *
from holo.monster_kit import *

META = {"id": "shaman", "name": "Bone Shaman", "side": "neutral", "kind": "monster",
        "piece": "b", "scale_bias": 1.0}
FINALIZE = {"ao_dist": 0.08}

BONE = "#ead3ad"
DARK = "#a07c5a"
BELLY = "#f5e8cf"


def skin_col(seed=0):
    return flesh(BONE, dark=DARK, belly=BELLY, back="#d0bb98", amount=0.2, scale=12, seed=seed,
                 belly_amt=0.5, back_amt=0.25, spots="#b89c78", spot_amt=0.2, spot_scale=22)


def limb(pts, radii, c, seed=0, sub=2):
    p = chain(pts, radii, color=c, subsurf=sub, name="limb")
    sculpt(p, wrinkly(crease=0.0025, scale=55, seed=seed, lump=0.003, lump_scale=22))
    return p


def ribs(c, center, rx, ry, zs, gap=25, back=120, r=0.0075):
    """Rib arcs wrapping the front of the chest (gap at the sternum)."""
    parts = []
    cx, cy = center[0], center[1]
    for k, (z, s) in enumerate(zs):
        for sgn in (1, -1):
            pts = []
            for i in range(9):
                a = math.radians(gap + (back - gap) * i / 8)  # angle from front (-Y)
                pts.append((cx + sgn * math.sin(a) * rx * s, cy - math.cos(a) * ry * s, z + 0.012 * (i / 8) ** 1.5 + 0.01))
            parts.append(tube(pts, [r * 0.8] + [r] * 7 + [r * 0.8], seg=7, color=c, name="rib"))
    return parts


def spiral_spear(butt, tip, c_shaft, c_tip):
    """Twisted corkscrew spear: a twisted ribbon rod wound with a loose spiral, bone blade tip."""
    b, t = V(butt), V(tip)
    ax = (t - b)
    L = ax.length
    d = ax.normalized()
    side = d.cross(V((0, 0, 1))).normalized()
    up = side.cross(d).normalized()
    parts = []
    h0 = b + d * L * 0.86
    parts.append(twisted_rod(b - d * 0.01, h0, 0.017, 0.0065, turns=9, n=110, seg=8, color=c_shaft,
                             taper=lambda u: 0.75 + 0.35 * u, name="twist"))
    n, turns = 90, 6
    pts, rad = [], []
    for i in range(n):
        u = i / (n - 1)
        a = 2 * math.pi * turns * u
        R = 0.026 + 0.012 * math.sin(u * math.pi)
        pts.append(b + d * (L * (0.12 + 0.7 * u)) + (side * math.cos(a) + up * math.sin(a)) * R)
        rad.append(0.0045 + 0.0015 * math.sin(u * math.pi))
    parts.append(tube(pts, rad, seg=6, color=c_shaft, name="spiral"))
    parts.append(spike(h0 - d * 0.01, t, 0.024, color=c_tip, seg=6, n=6, name="blade", power=0.8))
    for k in (0.0, 0.03):
        parts.append(sphere(0.016, seg=10, rings=7, color=c_tip, name="bead").at(h0 - d * k))
    return parts


def hand_grip(center, axis, c, flip=1):
    """Bony fist wrapped around a spear shaft: palm blob + 4 curled knuckles + thumb."""
    cc, ax = V(center), V(axis).normalized()
    parts = [sphere(0.026, seg=12, rings=8, sx=1.0, sy=1.0, sz=1.2, color=c, name="palm").at(cc)]
    side = ax.cross(V((0, 0, 1))).normalized()
    up = side.cross(ax).normalized()
    for i in range(4):
        p = cc + ax * (0.018 * (i - 1.5)) + (side * flip * 0.022 + up * 0.012)
        parts.append(sphere(0.011, seg=8, rings=6, color=c, name="knuckle").at(p))
    return parts


def build():
    c = skin_col(1)
    parts = []
    claw = "#cbb894"

    # ---- spear: butt low behind the right shoulder, tip high front-left
    B, T = V((0.32, 0.17, 0.60)), V((-0.2, -0.17, 1.25))
    sp_c, sp_t = hexc("#cbbfa6"), hexc("#e8e2d2")
    parts += spiral_spear(B, T, sp_c, sp_t)
    ax = (T - B).normalized()
    g_right = B + (T - B) * 0.3
    g_left = B + (T - B) * 0.71

    # ---- torso: thin waist, flaring ribcage, slight forward lean
    tor = [(0, 0.025, 0.435), (0, 0.012, 0.495), (0, -0.005, 0.565), (0, -0.018, 0.625), (0, -0.028, 0.685),
           (0, -0.03, 0.725)]
    torso = chain(tor, [0.062, 0.05, 0.07, 0.08, 0.072, 0.05], color=c, subsurf=3, name="torso")
    sculpt(torso, ribs_fn(0.55, 0.69, period=0.033, depth=0.009, slope=0.04, sharp=4))
    sculpt(torso, wrinkly(crease=0.0025, scale=45, seed=3, lump=0.004, lump_scale=14))
    parts.append(torso)
    parts.append(sphere(0.042, seg=14, rings=9, sx=1.05, sy=0.75, sz=0.85, color=c, name="belly").at(0, -0.02, 0.49))
    # spine knobs
    for i in range(6):
        z = 0.5 + i * 0.042
        y = 0.045 + 0.02 * math.sin(min(1.0, (z - 0.47) / 0.2) * 1.5) - 0.02 * (z - 0.5) / 0.21
        parts.append(sphere(0.011, seg=8, rings=6, sz=0.8, color=c, name="vert").at(0, y, z))
    # collarbones + shoulder knobs
    for sx in (1, -1):
        parts.append(chain([(0.0, -0.05, 0.72), (0.06 * sx, -0.045, 0.73), (0.1 * sx, -0.02, 0.735)],
                           [0.01, 0.011, 0.014], color=c, subsurf=1, name="clavicle"))
        parts.append(sphere(0.028, seg=12, rings=8, color=c, name="shoulder").at(0.098 * sx, -0.012, 0.722))

    # ---- arms (both raised, gripping the spear)
    rs = V((0.105, -0.01, 0.725))
    re = V((0.24, 0.04, 0.72))
    parts.append(limb([rs, rs.lerp(re, 0.5) + V((0, 0, -0.01)), re, re.lerp(g_right, 0.5), g_right + V((0, 0.0, -0.02))],
                      [0.032, 0.024, 0.02, 0.022, 0.016], c, seed=4))
    parts.append(sphere(0.021, seg=10, rings=7, color=c, name="elbow").at(re))
    parts += hand_grip(g_right, ax, c, flip=-1)
    ls = V((-0.105, -0.01, 0.725))
    le = V((-0.2, -0.07, 0.92))
    parts.append(limb([ls, ls.lerp(le, 0.5) + V((-0.012, 0, 0)), le, le.lerp(g_left, 0.5), g_left + V((0, 0, -0.02))],
                      [0.032, 0.024, 0.02, 0.022, 0.016], c, seed=5))
    parts.append(sphere(0.021, seg=10, rings=7, color=c, name="elbow").at(le))
    parts += hand_grip(g_left, ax, c, flip=1)

    # ---- neck + big skull, screaming mouth, backswept horns
    parts.append(limb([(0, -0.02, 0.72), (0, -0.04, 0.77), (0, -0.055, 0.8)], [0.032, 0.028, 0.03], c, seed=6))
    cran_c, cran_r = (0, -0.03, 0.89), (0.093, 0.1, 0.092)
    parts.append(ellipsoid(cran_c, cran_r, pitch=-15, color=c,
                           sculpt_fn=wrinkly(crease=0.003, scale=35, seed=7, lump=0.007, lump_scale=10), name="cranium"))
    up_c, up_r = (0, -0.1, 0.865), (0.062, 0.06, 0.042)
    parts.append(ellipsoid(up_c, up_r, pitch=-20, color=mouth_colour(c, upper=True, inner="#9a4a4e", thresh=0.3),
                           sculpt_fn=wrinkly(crease=0.003, scale=40, seed=8, lump=0.004, lump_scale=14), name="face"))
    jw_c, jw_r = (0, -0.1, 0.775), (0.05, 0.055, 0.026)
    parts.append(ellipsoid(jw_c, jw_r, pitch=38, color=mouth_colour(c, upper=False, inner="#9a4a4e", thresh=0.3), name="jaw"))
    parts.append(sphere(0.045, seg=14, rings=9, sz=1.3, color=hexc("#5e2830"), name="throat").at(0, -0.08, 0.815))
    for sx in (1, -1):
        parts.append(chain([(0.05 * sx, -0.06, 0.86), (0.052 * sx, -0.075, 0.81), (0.045 * sx, -0.095, 0.775)],
                           [0.022, 0.02, 0.016], color=c, subsurf=2, name="cheek"))
    parts += rim_teeth(up_c, up_r, pitch=-20, n=9, arc=170, upper=True, length=0.026, r=0.006, inset=0.86,
                       zf=0.2, fangs=[(-35, 1.5), (35, 1.5)], color="#f4ecd8", seed=3)
    parts += rim_teeth(jw_c, jw_r, pitch=38, n=7, arc=160, upper=False, length=0.022, r=0.0055, inset=0.84,
                       zf=0.3, color="#f4ecd8", seed=4)
    side = []
    # deep-set glowing eyes under a heavy brow
    side.append(chain([(0.012, -0.135, 0.915), (0.045, -0.125, 0.92), (0.07, -0.1, 0.91)], [0.014, 0.016, 0.012],
                      color=c, subsurf=2, name="brow"))
    side.append(sphere(0.017, seg=10, rings=7, color=hexc("#4a3a34"), name="socket").at(0.04, -0.118, 0.895))
    side.append(glow_eye((0.04, -0.128, 0.895), 0.009, color="#ff8a3a"))
    # backswept ram-like horns curling down behind the head
    hd = V((0.45, 0.55, 0.7)).normalized()
    hp, _ = tentacle((0.06, -0.03, 0.935), hd, 0.3, 0.034, 0.006, hd.cross(V((0.25, 0.2, -1)).normalized()),
                     curl=4.6, power=1.3, n=20, color="#dcc8a0", seg=12)
    side += hp
    hd2 = V((0.8, 0.5, 0.1)).normalized()
    hp, _ = tentacle((0.075, -0.0, 0.88), hd2, 0.13, 0.017, 0.004, hd2.cross(V((0, 0.3, -1)).normalized()),
                     curl=3.0, power=1.5, n=12, color="#dcc8a0", seg=8)
    side += hp
    parts += side + [s.mirrored() for s in side]
    # central crest ridge sweeping back off the skull
    parts.append(horn((0, -0.06, 0.965), [(0, 0.04, 0.99), (0, 0.11, 0.96), (0, 0.15, 0.9)], 0.022,
                      color=c, n=10))

    # hunch the whole upper body forward over the hips
    transform_all(parts, pitch=11, pivot=(0, 0.02, 0.44))
    legs = []
    pelvis = chain([(-0.065, 0.03, 0.435), (0, 0.02, 0.445), (0.065, 0.005, 0.435)], [0.045, 0.055, 0.045],
                   color=c, subsurf=2, name="pelvis")
    legs.append(pelvis)

    # ---- legs: striding, knobbly knees, long clawed toes
    for sx, hip, knee, ankle, heel_up in [(1, (0.06, 0.0, 0.43), (0.105, -0.15, 0.27), (0.095, -0.13, 0.06), 0.0),
                                          (-1, (-0.06, 0.035, 0.43), (-0.085, 0.09, 0.235), (-0.095, 0.21, 0.075), 1.0)]:
        h, k, a = V(hip), V(knee), V(ankle)
        legs.append(limb([h, h.lerp(k, 0.45) + V((0.012 * sx, -0.01, 0)), k, k.lerp(a, 0.4) + V((0, 0.016, 0)), a],
                          [0.048, 0.037, 0.026, 0.028, 0.018], c, seed=7 + sx))
        legs.append(sphere(0.029, seg=12, rings=8, color=c, name="knee").at(k + V((0, -0.008, 0.0))))
        legs.append(sphere(0.022, seg=10, rings=7, color=c, name="ankle").at(a))
        # foot: toes forward; back foot standing on its toes
        for i, ang in enumerate((-28, 0, 28)):
            ra = math.radians(ang + (-6 * sx))
            d = V((math.sin(ra), -math.cos(ra), -0.55 * heel_up - 0.08))
            p0 = a + V((0, -0.01, -0.02))
            L = 0.085 if i == 1 else 0.07
            p, pts = finger(p0, d, L, 0.012, c, curl=-0.6 if heel_up else -0.3, curl_axis=(0, 0, 1), n=4, tip=0.7,
                            claw=claw, claw_len=0.025)
            legs += p
        # heel spur
        legs.append(spike(a + V((0, 0.01, -0.01)), a + V((0, 0.05, -0.04 + 0.03 * heel_up)), 0.012, color=c, name="spur"))

    parts += legs
    print("[shaman] raw tris", raw_tris(parts))
    return parts
