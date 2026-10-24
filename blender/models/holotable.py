"""Dejarik-style round hologame table that the chessboard is projected onto.
Board surface is z=0 (the game draws the 8x8 holo grid there); floor is z=-4.2."""
import math, random
from holo.core import *

META = {"id": "holotable", "name": "Hologame Table", "side": "neutral", "kind": "prop", "piece": None}
FINALIZE = {"budget": 60000, "ao_dist": 0.6, "ao_rays": 12, "ao_strength": 0.6, "curvature": 0.2,
            "ground_ao": False, "preview": False}

GUN = hexc("#3b3f47")
DARK = hexc("#24262b")
TRIM = hexc("#5d626c")
STEEL = hexc("#8a9099")


def build():
    rnd = random.Random(4)
    parts = []
    # recessed play surface (slightly below the board plane) + inner lip
    parts.append(lathe([(0.0, -0.06), (6.2, -0.06), (6.32, -0.02), (6.38, 0.06)], seg=96, color=DARK,
                       cap_top=False, name="top"))
    # padded rim bumper
    parts.append(torus(R=6.78, r=0.46, seg=128, ring=20, color=hexc("#2f3238"), name="rim").scl(1, 1, 0.72).at(0, 0, 0.12))
    # outer skirt with a light channel
    skirt = [(7.18, 0.05), (7.24, -0.1), (7.22, -0.32), (7.08, -0.36), (7.08, -0.52), (7.2, -0.56),
             (7.1, -0.9), (6.6, -1.05), (5.6, -1.12)]
    parts.append(lathe(skirt, seg=128, color=GUN, cap_top=False, cap_bottom=False, name="skirt"))
    parts.append(torus(R=7.1, r=0.05, seg=128, ring=8, color=TRIM, name="trim1").at(0, 0, -0.33))
    parts.append(torus(R=7.1, r=0.05, seg=128, ring=8, color=TRIM, name="trim2").at(0, 0, -0.55))
    # ring of console lights inside the channel
    n = 72
    palette = [hexc("#7fc8ff"), hexc("#7fc8ff"), hexc("#bfe6ff"), hexc("#ffd36b"), hexc("#ff5a4a")]
    for i in range(n):
        a = 2 * math.pi * i / n
        c = palette[0] if i % 6 else palette[rnd.randrange(len(palette))]
        lt = box(0.16, 0.05, 0.08, color=c, glow=True, bevel=0.015, name="light")
        lt.at(math.cos(a) * 7.11, math.sin(a) * 7.11, -0.445).rot(0, 0, math.degrees(a) + 90)
        parts.append(lt)
    # side control consoles (at +/-X so they never block the players' views)
    for sgn in (1, -1):
        cx = sgn * 7.25
        base = box(0.7, 2.6, 0.55, color=GUN, bevel=0.08, name="console").at(cx, 0, -0.35)
        parts.append(base)
        panel = box(0.5, 2.2, 0.06, color=DARK, bevel=0.02, name="panel").at(cx + sgn * 0.02, 0, -0.06).rot(0, -sgn * 12, 0)
        parts.append(panel)
        for k in range(10):
            y = -0.9 + k * 0.2
            col = [hexc("#ff4a3a"), hexc("#4aff8a"), hexc("#ffd36b"), hexc("#6ac8ff")][rnd.randrange(4)]
            parts.append(box(0.09, 0.09, 0.03, color=col, glow=True, bevel=0.01, name="btn")
                         .at(cx + sgn * (0.12 if k % 2 else -0.08), y, -0.02).rot(0, -sgn * 12, 0))
    # underside + pedestal
    ped = [(5.6, -1.12), (4.8, -1.22), (2.4, -1.45), (1.7, -1.7), (1.45, -2.0), (1.4, -3.3), (1.6, -3.6),
           (2.6, -3.95), (3.1, -4.1), (3.15, -4.2), (0.0, -4.2)]
    parts.append(lathe(ped, seg=96, color=GUN, cap_top=False, name="pedestal"))
    # ribbed pedestal detail + glowing underside ring
    for z in (-2.2, -2.5, -2.8, -3.1):
        parts.append(torus(R=1.43, r=0.06, seg=64, ring=8, color=TRIM, name="rib").at(0, 0, z))
    parts.append(torus(R=4.4, r=0.05, seg=96, ring=8, color=hexc("#5ab8ff"), glow=True, name="underglow").at(0, 0, -1.27))
    # vertical struts under the skirt
    for i in range(8):
        a = 2 * math.pi * (i + 0.5) / 8
        p0 = V((math.cos(a) * 5.4, math.sin(a) * 5.4, -1.12))
        p1 = V((math.cos(a) * 1.6, math.sin(a) * 1.6, -2.1))
        parts.append(tube([p0, p0.lerp(p1, 0.5) + V((0, 0, -0.15)), p1], 0.09, seg=10, color=STEEL, name="strut"))
    # four holo-emitter nubs just outside the board corners
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        x, y = math.cos(a) * 6.05, math.sin(a) * 6.05
        parts.append(cylinder(0.16, 0.06, seg=24, color=TRIM, name="emitter").at(x, y, -0.06))
        parts.append(cylinder(0.08, 0.03, seg=20, color=hexc("#7fd4ff"), glow=True, name="lens").at(x, y, -0.01))
    return parts
