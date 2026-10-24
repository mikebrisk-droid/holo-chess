"""Death Star — grey battle station with equatorial trench and superlaser dish, on a display stand."""
import math, random
from mathutils import Vector as V, noise
from holo.core import *
from holo import figure_kit as fk

META = {"id": "deathstar", "name": "Death Star", "side": "dark", "kind": "prop",
        "piece": "r", "scale_bias": 1.0}
FINALIZE = {"budget": 16000, "ao_dist": 0.05, "ao_strength": 0.6, "curvature": 0.25}

R = 0.3                       # station radius (0.6 diameter)
C = V((0.0, 0.0, 0.95 - R))   # centre (top of the sphere at 0.95)
R_CORE = R - 0.013            # trench floor / panel-gap depth
TRENCH = 2.4                  # equatorial trench half-width (deg)
DISH_LAT, DISH_AZ = 32.0, 28.0
DISH_HALF = 15.5              # dish angular radius (deg)
_la, _az = math.radians(DISH_LAT), math.radians(DISH_AZ)
DISH_D = V((math.sin(_az) * math.cos(_la), -math.cos(_az) * math.cos(_la), math.sin(_la))).normalized()

CORE = hexc("#4a4d54")
TILE_LT = hexc("#c0c4ca")
TILE_MD = hexc("#a8acb3")
TILE_DK = hexc("#8b8f96")
SURROUND = 11.0               # flush plating ring around the dish (deg beyond the dish edge)
DISH = hexc("#a4a8af")
DISH_DK = hexc("#6e7279")
GREEN = hexc("#4dff6a")
STAND = hexc("#3c4047")
STAND_LT = hexc("#686d76")


def sph(lat, lon, r):
    la, lo = math.radians(lat), math.radians(lon)
    return C + V((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))) * r


def dish_angle(p):
    d = (p - C).normalized()
    return math.degrees(math.acos(max(-1.0, min(1.0, d.dot(DISH_D)))))


def core():
    """Core sphere built as a lathe around the dish axis: concave dish + raised rim + sphere."""
    td = math.radians(DISH_HALF)
    prof = []
    n_sph = 40
    # sphere part from the far pole up to the rim (theta from pi down to rim)
    t_sur = td + math.radians(SURROUND + 1.5)
    for i in range(n_sph + 1):
        th = math.pi - (math.pi - t_sur) * i / n_sph
        prof.append((R_CORE * math.sin(th) + 1e-5, R_CORE * math.cos(th)))
    # flush plating ring around the dish (just under the tile tops)
    rs = R - 0.0065
    n_s = 14
    for i in range(n_s + 1):
        th_deg = DISH_HALF + SURROUND - (SURROUND - 3.2) * i / n_s
        th = math.radians(th_deg)
        prof.append((rs * math.sin(th), rs * math.cos(th)))
    # raised rim ring around the dish
    for th_deg, r in ((DISH_HALF + 3.0, R + 0.002), (DISH_HALF + 1.2, R + 0.004), (DISH_HALF + 0.2, R + 0.002)):
        th = math.radians(th_deg)
        prof.append((r * math.sin(th), r * math.cos(th)))
    # concave dish (spherical cap pushed inward)
    rho_d = R * math.sin(td)
    h_rim = R * math.cos(td)
    depth = 0.032
    for i in range(1, 11):
        f = 1 - i / 10.0
        rho = rho_d * f
        h = h_rim - depth * (1 - f * f) + 0.0
        prof.append((max(rho, 1e-4), h))
    p = lathe(prof, seg=56, color=core_color, name="core", cap_bottom=False, cap_top=True)
    fk.place(p, C, fwd=DISH_D.orthogonal(), up=DISH_D)
    return p


def core_color(p, n):
    a = dish_angle(p)
    if a < DISH_HALF + 0.1:
        # dish: concentric rings + radial spokes
        q = (p - C)
        x = q - DISH_D * q.dot(DISH_D)
        rr = a / DISH_HALF
        ref = DISH_D.orthogonal().normalized()
        ang = math.atan2(x.dot(DISH_D.cross(ref)), x.dot(ref))
        c = mix(DISH, DISH_DK, 0.55 * (1 if (int(rr * 6.0) % 2 == 0) else 0) * (1 - smoothstep(0.85, 1.0, rr)))
        if abs(math.sin(ang * 4)) < 0.08 and rr > 0.2:
            c = scale_c(c, 0.75)
        if rr < 0.18:
            c = scale_c(DISH_DK, 0.8)
        return c
    if a < DISH_HALF + SURROUND + 0.5:
        k = (a - DISH_HALF) / 2.6
        c = TILE_MD if a < DISH_HALF + 3.5 else TILE_LT
        if (k % 1.0) < 0.22 and a > DISH_HALF + 3.5:
            c = scale_c(TILE_MD, 0.8)
        return c
    return CORE


def tiles():
    rng = random.Random(42)
    mb = fk.MeshBuilder()
    edges = [TRENCH]
    lat = TRENCH
    step = 7.4
    while lat < 84:
        lat += step
        edges.append(min(lat, 86.0))
    gap = 0.3
    for hemi in (1, -1):
        for ri in range(len(edges) - 1):
            l0, l1 = edges[ri], edges[ri + 1]
            # a few wider latitude gaps read as secondary trenches
            g0 = gap * (2.6 if ri in (3, 7) else 1.0)
            lm = (l0 + l1) * 0.5
            n_lon = max(6, int(round(360 * math.cos(math.radians(lm)) / 8.5)))
            off = rng.uniform(0, 360.0 / n_lon)
            k = 0
            while k < n_lon:
                span = 1
                rr = rng.random()
                if rr < 0.22 and k < n_lon - 1:
                    span = 2
                elif rr < 0.3 and k < n_lon - 2:
                    span = 3
                lo0 = off + 360.0 * k / n_lon + gap
                lo1 = off + 360.0 * (k + span) / n_lon - gap
                k += span
                a0, a1 = (l0 + g0, l1 - gap) if hemi > 0 else (-(l1 - gap), -(l0 + g0))
                corners_t = [(a0, lo0), (a0, lo1), (a1, lo1), (a1, lo0)]
                # skip tiles touching the superlaser dish
                if any(dish_angle(sph(la, lo, R)) < DISH_HALF + 4.0 for la, lo in corners_t) or \
                        dish_angle(sph((a0 + a1) / 2, (lo0 + lo1) / 2, R)) < DISH_HALF + SURROUND - 3.5:
                    continue
                h = R - 0.004 + rng.choice((0.0, 0.0, 0.003, 0.006))
                r = rng.random()
                col = TILE_MD if r < 0.55 else (TILE_LT if r < 0.85 else TILE_DK)
                # low-frequency "districts" of lighter / darker plating
                cp = sph((a0 + a1) / 2, (lo0 + lo1) / 2, 1.0) - C
                dist = noise.noise(cp * 3.2 + V((3.1, 1.7, 0.4)))
                col = scale_c(col, rng.uniform(0.96, 1.04) * (1.0 + 0.12 * dist))
                nsub = span
                add_tile(mb, a0, a1, lo0, lo1, h, col, nsub)
                # occasional raised greeble block on a tile
                if rng.random() < 0.07:
                    la = (a0 + a1) / 2
                    lo = (lo0 + lo1) / 2
                    dl = (lo1 - lo0) * 0.25
                    add_tile(mb, la - 1.6, la + 1.6, lo - dl, lo + dl, h + 0.008, scale_c(col, 0.85), 1, base=h)
    # polar caps
    for hemi in (1, -1):
        la = edges[-1] + gap
        ring = [sph(hemi * la, 360.0 * i / 12, R - 0.003) for i in range(12)]
        top = sph(hemi * 90.0, 0, R - 0.002)
        vv = ring + [top]
        ff = [[i, (i + 1) % 12, 12] if hemi > 0 else [(i + 1) % 12, i, 12] for i in range(12)]
        mb.add(vv, ff, [TILE_MD] * len(vv))
    p = mb.part("tiles")
    p.ao = False          # keep crisp plate colours; the core between them gets the AO
    return p


def add_tile(mb, a0, a1, lo0, lo1, h, col, nsub=1, base=None):
    """Raised spherical panel between latitudes a0..a1 and longitudes lo0..lo1 with skirts."""
    base = R_CORE if base is None else base
    nu = nsub + 1
    top, bot = [], []
    # boundary loop (counter-clockwise seen from outside): a0 edge, lo1 edge, a1 edge, lo0 edge
    loop = []
    for i in range(nu):
        loop.append((a0, lo0 + (lo1 - lo0) * i / nsub))
    loop.append((a1, lo1))
    for i in range(nsub - 1, -1, -1):
        loop.append((a1, lo0 + (lo1 - lo0) * i / nsub))
    # vertices: top grid (2 rows x nu), then skirt bottoms along the loop
    grid = [[sph(a, lo0 + (lo1 - lo0) * i / nsub, h) for i in range(nu)] for a in (a0, a1)]
    verts = grid[0] + grid[1]
    faces = []
    for i in range(nsub):
        faces.append([i, i + 1, nu + i + 1, nu + i])
    # loop indices into the top grid
    loop_idx = list(range(nu)) + [nu + nu - 1] + [nu + i for i in range(nsub - 1, -1, -1)]
    nb = len(verts)
    for (la, lo) in loop:
        verts.append(sph(la, lo, base))
    L = len(loop_idx)
    for j in range(L):
        j2 = (j + 1) % L
        faces.append([nb + j, nb + j2, loop_idx[j2], loop_idx[j]])
    # orientation check: top face normal should point outward
    v0, v1, v2 = verts[faces[0][0]], verts[faces[0][1]], verts[faces[0][2]]
    nrm = (v1 - v0).cross(v2 - v0)
    if nrm.dot(v0 - C) < 0:
        faces = [f[::-1] for f in faces]
    cols = [col] * nb + [mix(col, CORE, 0.6)] * (len(verts) - nb)
    mb.add(verts, faces, cols)


def superlaser():
    P = []
    # focus lens at the dish centre + 8 tributary emitters
    td = math.radians(DISH_HALF)
    h_c = R * math.cos(td) - 0.032
    centre = C + DISH_D * h_c
    P.append(sphere(0.013, seg=14, rings=10, color=GREEN, glow=True, name="focus").at(centre + DISH_D * 0.006))
    ref = DISH_D.orthogonal().normalized()
    ref2 = DISH_D.cross(ref).normalized()
    rho = R * math.sin(td) * 0.62
    f = 0.62
    h = R * math.cos(td) - 0.032 * (1 - f * f)
    for i in range(8):
        a = 2 * math.pi * i / 8 + 0.2
        pos = C + DISH_D * h + (ref * math.cos(a) + ref2 * math.sin(a)) * rho
        P.append(sphere(0.0055, seg=8, rings=6, color=GREEN, glow=True, name="emitter").at(pos + DISH_D * 0.002))
    return P


def stand():
    P = []

    def base_col(p, n):
        if n.z > 0.7 and p.z > 0.03:
            # Imperial crest on the top face: ring + 6 spokes
            r = math.hypot(p.x, p.y)
            a = math.atan2(p.y, p.x)
            if 0.105 < r < 0.125 or (r < 0.105 and abs(math.sin(3 * a)) < 0.22 and r > 0.035) or r < 0.025:
                return STAND_LT
            return STAND
        return STAND_LT if p.z > 0.02 else STAND
    P.append(lathe([(0.21, 0.0), (0.215, 0.006), (0.215, 0.026), (0.205, 0.036), (0.185, 0.042), (0.0, 0.042)],
                   seg=48, color=base_col, name="base", cap_top=False))
    # post
    P.append(lathe([(0.045, 0.04), (0.04, 0.06), (0.028, 0.085), (0.026, 0.3), (0.032, 0.32), (0.034, 0.335)],
                   seg=20, color=STAND_LT, name="post", cap_bottom=False))
    # cradle cup under the south pole
    zb = C.z - R
    cup = [(0.024, zb - 0.02), (0.05, zb - 0.012), (0.075, zb + 0.008), (0.082, zb + 0.016),
           (0.077, zb + 0.018), (0.068, zb + 0.009)]
    P.append(lathe(cup, seg=36, color=STAND_LT, name="cup", cap_bottom=True, cap_top=False))
    return P


def build():
    parts = [core(), tiles()]
    parts += superlaser()
    parts += stand()
    return parts
