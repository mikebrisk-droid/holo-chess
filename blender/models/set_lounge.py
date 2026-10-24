"""Freighter lounge set: curved hull walls, wrap-around padded bench, ceiling light ring,
consoles and pipework. Room centred on the hologame table; floor at z=-4.2, board at z=0."""
import math, random
from holo.core import *

META = {"id": "set_lounge", "name": "Freighter Lounge", "side": "neutral", "kind": "set", "piece": None}
FINALIZE = {"budget": 90000, "ao_dist": 1.1, "ao_rays": 10, "ao_strength": 0.7, "curvature": 0.15,
            "ground_ao": False, "preview": False}

FLOOR = -4.2
R = 19.5
HULL = hexc("#5a5e66")
HULL_D = hexc("#3c4047")
PANEL = hexc("#787c84")
RIB = hexc("#4a4e55")
BENCH = hexc("#9a917f")
BENCH_D = hexc("#6f6858")
FLOORC = hexc("#3a3c41")


def polar(r, a, z):
    return (math.cos(a) * r, math.sin(a) * r, z)


def facing(part, r, a, z, tilt=0.0):
    """Place a part on a circle of radius r at angle a (radians), facing the centre."""
    x, y, _ = polar(r, a, z)
    return part.at(x, y, z).rot(tilt, 0, math.degrees(a) + 90)


def build():
    rnd = random.Random(11)
    parts = []

    # ---- floor: concentric deck plates with radial seams
    def floor_col(p, n):
        r = math.hypot(p.x, p.y)
        a = math.atan2(p.y, p.x)
        seam = abs(((a / (2 * math.pi)) * 24) % 1 - 0.5) < 0.012 and r > 8
        ring = min(abs(r - 8.0), abs(r - 11.0)) < 0.06
        c = FLOORC
        if seam or ring:
            c = scale_c(c, 0.55)
        return c
    floor = [(0.0, FLOOR), (7.9, FLOOR), (8.0, FLOOR - 0.02), (8.1, FLOOR), (R + 0.2, FLOOR)]
    prof = []
    for i in range(0, 41):
        prof.append((R * i / 40, FLOOR))
    parts.append(lathe(prof, seg=144, color=floor_col, cap_top=False, cap_bottom=False, name="floor"))
    parts.append(torus(R=8.0, r=0.05, seg=128, ring=6, color=hexc("#62666e"), name="floortrim").at(0, 0, FLOOR))
    parts.append(torus(R=8.0, r=0.03, seg=128, ring=6, color=hexc("#58b4ff"), glow=True, name="floorglow").at(0, 0, FLOOR + 0.03))

    # ---- curved hull wall + ceiling
    wall = [(R, FLOOR - 0.1), (R + 0.15, FLOOR + 1.0), (R + 0.2, FLOOR + 4.0), (R, FLOOR + 7.5), (R - 0.8, FLOOR + 10.5),
            (R - 2.6, FLOOR + 13.2), (R - 5.5, FLOOR + 14.8), (6.0, FLOOR + 15.4), (5.2, FLOOR + 15.4)]
    parts.append(lathe([(r, z) for r, z in reversed(wall)], seg=160, color=HULL, cap_top=False, cap_bottom=False, name="wall"))
    # ceiling centre recess with light ring
    parts.append(lathe([(5.2, FLOOR + 15.4), (4.8, FLOOR + 16.0), (0.0, FLOOR + 16.1)], seg=96, color=HULL_D, cap_top=False, cap_bottom=False, name="ceilrecess"))
    parts.append(torus(R=4.9, r=0.1, seg=96, ring=8, color=hexc("#c9b89a"), glow=True, name="ceilring").at(0, 0, FLOOR + 15.65))
    parts.append(torus(R=2.2, r=0.05, seg=64, ring=6, color=hexc("#5aa8d8"), glow=True, name="ceilring2").at(0, 0, FLOOR + 16.02))

    n = 36
    door_a = 0.0  # doorway at +X
    for i in range(n):
        a = 2 * math.pi * i / n
        da = abs(math.atan2(math.sin(a - door_a), math.cos(a - door_a)))
        # vertical ribs following the wall curve
        pts = [polar(r - 0.2, a, z) for (r, z) in wall[:7]]
        parts.append(tube(pts, 0.16, seg=6, color=RIB, flat=(1.6, 0.8), name="rib"))
        if da < 0.25:
            continue
        am = a + math.pi / n
        # inset wall panels (two tiers)
        for (z, hgt) in ((FLOOR + 2.0, 2.4), (FLOOR + 5.0, 2.6)):
            w = 2 * math.pi * R / n * 0.78
            p = box(w, 0.12, hgt, color=PANEL if (i + int(z)) % 3 else scale_c(PANEL, 0.85), bevel=0.06, name="panel")
            parts.append(facing(p, R - 0.05 + (0.18 if z > FLOOR + 3 else 0.0), am, z))
            # greebles on some panels
            if rnd.random() < 0.6:
                for k in range(rnd.randint(1, 3)):
                    g = box(rnd.uniform(0.2, 0.9), 0.18, rnd.uniform(0.15, 0.6), color=scale_c(PANEL, rnd.uniform(0.6, 1.1)), bevel=0.03, name="greeble")
                    parts.append(facing(g, R - 0.15, am + rnd.uniform(-0.06, 0.06), z + rnd.uniform(-0.7, 0.7)))
            # little status lights
            if rnd.random() < 0.55:
                col = [hexc("#ff5a3a"), hexc("#ffd36b"), hexc("#6ae0ff"), hexc("#7aff9a")][rnd.randrange(4)]
                for k in range(rnd.randint(2, 5)):
                    lt = box(0.12, 0.1, 0.08, color=col, glow=True, name="lamp")
                    parts.append(facing(lt, R - 0.12, am - 0.05 + k * 0.022, z + hgt / 2 - 0.25))
        # vents near the floor
        if i % 2 == 0:
            for k in range(5):
                v = box(1.4, 0.14, 0.06, color=HULL_D, name="vent")
                parts.append(facing(v, R + 0.05, am, FLOOR + 0.35 + k * 0.14))

    # horizontal conduits around the room (broken at the doorway)
    for (z, rr, col) in ((FLOOR + 0.85, 0.12, hexc("#6b6f77")), (FLOOR + 3.55, 0.09, hexc("#8a6a4a")), (FLOOR + 3.8, 0.07, hexc("#6b6f77"))):
        arc_pts = [polar(R - 0.32, door_a + 0.3 + (2 * math.pi - 0.6) * k / 120, z) for k in range(121)]
        parts.append(tube(arc_pts, rr, seg=8, color=col, cap=True, name="conduit"))

    # doorway: dark recessed opening with frame and light strips
    dx = R - 0.1
    parts.append(box(0.3, 3.4, 5.6, color=hexc("#141619"), name="doorvoid").at(dx + 0.25, 0, FLOOR + 2.8))
    for sy in (-1, 1):
        parts.append(box(0.6, 0.5, 6.0, color=RIB, bevel=0.08, name="doorpost").at(dx - 0.1, sy * 1.95, FLOOR + 3.0))
        parts.append(box(0.1, 0.08, 5.0, color=hexc("#8fd8ff"), glow=True, name="doorlight").at(dx - 0.42, sy * 1.72, FLOOR + 2.8))
    parts.append(box(0.7, 4.4, 0.7, color=RIB, bevel=0.08, name="doorlintel").at(dx - 0.1, 0, FLOOR + 6.0))

    # ---- the wrap-around padded bench (open toward the light side, i.e. Blender -Y)
    bench_prof = [(9.0, FLOOR), (9.0, FLOOR + 1.35), (9.15, FLOOR + 1.55), (10.2, FLOOR + 1.6), (10.35, FLOOR + 1.75),
                  (10.45, FLOOR + 3.9), (10.75, FLOOR + 4.15), (11.05, FLOOR + 3.9), (11.1, FLOOR)]

    def bench_col(p, n):
        a = math.atan2(p.y, p.x)
        tuft = abs(((a / (2 * math.pi)) * 46) % 1 - 0.5) < 0.04
        z = p.z - FLOOR
        if z < 1.3:
            return BENCH_D
        c = BENCH
        if tuft:
            c = scale_c(c, 0.72)
        if 1.5 < z < 1.65:
            c = scale_c(c, 0.85)
        return mottled(c, 0.06, 2.0, seed=3)(p, n)
    bench = lathe(bench_prof, seg=120, color=bench_col, arc=235, cap_top=False, cap_bottom=False, name="bench")
    bench.rot(0, 0, 180)
    parts.append(bench)
    # rounded end caps for the bench
    half = math.radians(235) / 2
    for sgn in (-1, 1):
        a = math.pi / 2 + sgn * half
        cap = lathe([(0.0, 0.0), (1.05, 0.0), (1.05, 1.45), (0.95, 1.6), (0.0, 1.6)], seg=24, color=BENCH_D, name="benchcap")
        cap.scl(1, 1, 1)
        x, y, _ = polar(10.05, a, 0)
        parts.append(cap.at(x, y, FLOOR))
    # bench footlight strip
    parts.append(torus(R=8.95, r=0.035, seg=96, ring=6, color=hexc("#ffcf8a"), glow=True, arc=230, name="benchglow").rot(0, 0, 180).at(0, 0, FLOOR + 0.12))

    # ---- wall consoles with screens (behind the light side, Blender -Y)
    for a_deg, col in ((-115, hexc("#7aff9a")), (-65, hexc("#ffcf6a"))):
        a = math.radians(a_deg)
        parts.append(facing(box(2.2, 0.9, 1.2, color=HULL_D, bevel=0.1, name="console"), R - 0.6, a, FLOOR + 1.6))
        parts.append(facing(box(1.6, 0.08, 1.0, color=col, glow=True, name="screen"), R - 0.98, a, FLOOR + 2.9, tilt=-12))
        parts.append(facing(box(2.0, 0.6, 0.18, color=hexc("#2c2f34"), bevel=0.04, name="desk"), R - 1.0, a, FLOOR + 2.25))
        for k in range(8):
            c2 = [hexc("#ff5a3a"), hexc("#6ae0ff"), hexc("#ffd36b")][k % 3]
            parts.append(facing(box(0.1, 0.1, 0.05, color=c2, glow=True, name="key"), R - 1.18, a - 0.05 + k * 0.014, FLOOR + 2.36))

    # ---- vertical pipes
    for a_deg in (35, 145, 215, 325):
        a = math.radians(a_deg)
        for off in (-0.05, 0.05):
            pts = [polar(R - 0.55, a + off, FLOOR), polar(R - 0.55, a + off, FLOOR + 6.3), polar(R - 1.1, a + off, FLOOR + 8.0)]
            parts.append(tube(pts, 0.09, seg=8, color=hexc("#7b7f87"), name="pipe"))
    return parts
