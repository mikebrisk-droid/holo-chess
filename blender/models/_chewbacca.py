"""Chewbacca — shaggy Wookiee with bowcaster held across the body, roaring."""
import math, random
from mathutils import Vector as V
from holo.core import *
from holo import figure_kit as fk

META = {"id": "chewbacca", "name": "Chewbacca", "side": "light", "kind": "character",
        "piece": "n", "scale_bias": 1.1}
FINALIZE = {"budget": 32000, "ao_dist": 0.1}

FUR_ROOT = hexc("#4a2c18")
FUR_MID = hexc("#86542d")
FUR_TIP = hexc("#c99862")
FACE = hexc("#9a6a42")
MUZZLE = hexc("#b48558")
NOSE = hexc("#2e2a29")
MOUTH = hexc("#5a2424")
TEETH = hexc("#efe8d6")
LEATHER = hexc("#33302e")
SILVER = hexc("#c4c8ce")
METAL = hexc("#8b9097")
DARKMETAL = hexc("#4a4d53")
WOOD = hexc("#4d3a2c")

HEAD_C = V((0.0, 0.005, 1.0))

# bowcaster line: butt (rear) -> muzzle (front)
BC_BUTT = V((-0.21, -0.10, 0.47))
BC_MUZZ = V((0.25, -0.27, 0.83))
BC_D = (BC_MUZZ - BC_BUTT).normalized()
BC_LEN = (BC_MUZZ - BC_BUTT).length
BC_UP = fk.basis(BC_D, (0.0, -1.0, 0.35))[2]          # weapon top faces away from the chest
BC_SIDE = BC_D.cross(BC_UP).normalized()                 # bow limbs axis
GRIP_R = BC_BUTT + BC_D * (BC_LEN * 0.30) - BC_UP * 0.035
GRIP_L = BC_BUTT + BC_D * (BC_LEN * 0.74) - BC_UP * 0.02


def body_parts():
    P = []
    # torso
    P.append(chain([(0, 0.015, 0.40), (0, 0.005, 0.50), (0, -0.005, 0.60), (0, 0.0, 0.70),
                    (0, 0.012, 0.79), (0, 0.015, 0.86)],
                   [(0.15, 0.125), (0.165, 0.135), (0.172, 0.14), (0.18, 0.14), (0.18, 0.135), (0.13, 0.11)],
                   subsurf=2, name="torso"))
    # shoulders / traps
    for sx in (-1, 1):
        P.append(sphere(0.095, seg=16, rings=10, sx=1.0, sy=0.9, sz=0.85).at(sx * 0.165, 0.012, 0.825))
    # neck + head
    P.append(chain([(0, 0.02, 0.86), (0, 0.01, 0.93), HEAD_C + V((0, 0.0, -0.02))], [0.1, 0.1, 0.1],
                   subsurf=2, name="neck"))
    P.append(sphere(0.118, seg=24, rings=16, sx=1.0, sy=0.98, sz=1.02).at(HEAD_C))
    # cheeks (fur volume either side of the face)
    for sx in (-1, 1):
        P.append(sphere(0.06, seg=14, rings=10).at(sx * 0.07, -0.05, 0.955))
    # legs
    for sx in (-1, 1):
        fy = -0.05 if sx > 0 else 0.045
        P.append(chain([(sx * 0.085, 0.01, 0.46), (sx * 0.12, -0.01 + fy * 0.3, 0.36),
                        (sx * 0.145, -0.03 + fy * 0.6, 0.26),
                        (sx * 0.16, -0.01 + fy * 0.85, 0.16), (sx * 0.17, fy, 0.08)],
                       [0.1, 0.094, 0.08, 0.074, 0.062], subsurf=2, name="leg"))
        # big feet + toes
        P.append(sphere(1.0, seg=20, rings=12, sx=0.065, sy=0.115, sz=0.045)
                 .at(sx * 0.175, fy - 0.045, 0.04).rot(0, 0, sx * -10))
        for k in (-1, 0, 1):
            P.append(sphere(0.026, seg=10, rings=8).at(sx * 0.175 + k * 0.033 + sx * 0.02, fy - 0.15 + abs(k) * 0.012, 0.026))
    # arms
    P.append(chain([(-0.19, 0.012, 0.83), (-0.235, 0.025, 0.73), (-0.255, 0.03, 0.63),
                    (-0.2, -0.05, 0.585), (GRIP_R.x - 0.03, GRIP_R.y + 0.02, GRIP_R.z)],
                   [0.078, 0.07, 0.064, 0.06, 0.05], subsurf=2, name="armR"))
    P.append(chain([(0.19, 0.012, 0.83), (0.245, -0.01, 0.74), (0.285, -0.06, 0.665),
                    (0.235, -0.15, 0.69), (GRIP_L.x + 0.025, GRIP_L.y + 0.025, GRIP_L.z - 0.01)],
                   [0.078, 0.07, 0.064, 0.058, 0.05], subsurf=2, name="armL"))
    return P


def face_mask(p, n):
    """0 on the face (keep it short-furred & smooth), 1 elsewhere."""
    d = V(((p.x) / 0.07, (p.y + 0.13) / 0.11, (p.z - 0.96) / 0.1))
    k = d.length
    w = smoothstep(0.85, 1.25, k)
    # soles of the feet stay smooth
    if p.z < 0.015:
        w = 0.0
    return w


def fur_flow(p, n):
    # head hair sweeps back/down from the face; everywhere else falls down
    if p.z > 0.9:
        g = V((p.x * 0.25, 0.75 + (p.y + 0.1) * 0.5, -0.7))
    else:
        g = V((0, 0, -1))
    t = g - n * g.dot(n)
    if t.length < 0.3:
        t2 = V((p.x, p.y + 0.05, 0.0))
        t = t + (t2 - n * t2.dot(n)) * 0.8
    return t.normalized()


def fur_col(p, n, tt, h01, c):
    # lighter on the head/shoulders, darker lower legs and feet
    k = 1.0
    if p.z > 0.82:
        k *= 1.12
    if p.z < 0.3:
        k *= 0.85 + 0.15 * p.z / 0.3
    return scale_c(c, k)


def build():
    # ---- fur body: union, sculpt locks, decimate
    body = fk.remesh(body_parts(), voxel=0.0075, name="fur")
    fk.lock_sculpt(body, spacing=0.036, length=0.13, width=0.048, amp=0.028, seed=3,
                   flow=fur_flow, root_col=FUR_ROOT, mid_col=FUR_MID, tip_col=FUR_TIP,
                   mask=face_mask, col_fn=fur_col, var=0.16, groove=0.3,
                   length_fn=lambda p: 1.25 if p.z > 0.8 else (0.8 if p.z < 0.2 else 1.0))
    body = fk.decimate(body, 11000)
    parts = [body]

    # ---- face (coordinates relative to the design head height 1.015)
    def H(x, y, z):
        return V((x, y, z + HEAD_C.z - 1.015))
    parts.append(sphere(1.0, seg=20, rings=14, sx=0.068, sy=0.045, sz=0.085, color=FACE)
                 .at(H(0, -0.093, 0.98)).rot(-8, 0, 0))
    parts[-1].displace = (0.003, 60.0, 4)
    # heavy furrowed brows (sculpted fur ridges)
    for sx in (-1, 1):
        parts.append(chain([H(sx * 0.008, -0.137, 1.043), H(sx * 0.035, -0.135, 1.052), H(sx * 0.066, -0.115, 1.05)],
                           [(0.014, 0.012), (0.017, 0.014), (0.011, 0.01)],
                           color=mottled(scale_c(FUR_MID, 1.15), 0.2, 50, 2 + sx, dark=FUR_MID), subsurf=2,
                           name="brow"))
    # eyes (deep-set, blue)
    for sx in (-1, 1):
        parts += fk.eye(H(sx * 0.038, -0.126, 1.028), look=(sx * 0.15, -1, 0.1), r=0.0125,
                        sclera=hexc("#d8d2c4"), iris=hexc("#3f5f86"), iris_frac=0.78)
    # muzzle / upper lip
    parts.append(sphere(1.0, seg=18, rings=12, sx=0.05, sy=0.042, sz=0.032, color=MUZZLE)
                 .at(H(0, -0.15, 0.968)).rot(-10, 0, 0))
    # nose
    parts.append(sphere(1.0, seg=14, rings=10, sx=0.024, sy=0.016, sz=0.015, color=NOSE)
                 .at(H(0, -0.188, 0.985)).rot(-15, 0, 0))
    # open mouth cavity + tongue + lower jaw
    parts.append(sphere(1.0, seg=16, rings=10, sx=0.042, sy=0.03, sz=0.03, color=MOUTH).at(H(0, -0.15, 0.918)))
    parts.append(sphere(1.0, seg=12, rings=8, sx=0.026, sy=0.02, sz=0.01, color=hexc("#b05a5a")).at(H(0, -0.158, 0.9)))
    parts.append(sphere(1.0, seg=18, rings=12, sx=0.05, sy=0.045, sz=0.026, color=MUZZLE)
                 .at(H(0, -0.133, 0.882)).rot(12, 0, 0))
    # teeth: upper + lower fangs and small incisors
    for sx in (-1, 1):
        parts.append(cylinder(0.0075, 0.024, seg=8, r2=0.0005, color=TEETH)
                     .at(H(sx * 0.03, -0.17, 0.948)).rot(180 - 8, 0, 0))
        parts.append(cylinder(0.0065, 0.02, seg=8, r2=0.0005, color=TEETH)
                     .at(H(sx * 0.03, -0.16, 0.888)).rot(10, 0, 0))
        parts.append(cylinder(0.005, 0.01, seg=6, r2=0.002, color=TEETH)
                     .at(H(sx * 0.012, -0.176, 0.946)).rot(180, 0, 0))

    # ---- bandolier: left shoulder -> right hip
    bvh = fk.bvh_of([body])
    c = V((0.0, 0.01, 0.66))
    u = V((0.5, 0, 0.86)).normalized()
    loop = fk.surface_loop(bvh, c, u, V((0, 1, 0)), n=64, offset=0.012, smooth=3)
    mb = fk.MeshBuilder()
    nrm_plane = u.cross(V((0, 1, 0))).normalized()
    hw = 0.03
    th = 0.007
    ring = []
    for (p, d) in loop:
        a = nrm_plane
        ring.append((p, d, a))
    vv, ff, cc = [], [], []
    N = len(ring)
    for i, (p, d, a) in enumerate(ring):
        for (sa, sd) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vv.append(p + a * hw * sa + d * th * sd)
            cc.append(LEATHER)
    for i in range(N):
        i2 = (i + 1) % N
        for k in range(4):
            k2 = (k + 1) % 4
            ff.append([i * 4 + k, i * 4 + k2, i2 * 4 + k2, i2 * 4 + k])
    mb.add(vv, ff, cc)
    parts.append(mb.part("bandolier"))
    # ammo boxes on the front half of the strap
    for i, (p, d, a) in enumerate(ring):
        if d.y < -0.2 and i % 2 == 0:
            bx = box(0.044, 0.026, 0.032, color=SILVER, bevel=0.005, name="ammo")
            fk.place(bx, p + d * 0.016, fwd=d, up=a)
            parts.append(bx)

    # ---- bowcaster
    parts += bowcaster()

    # ---- hands (fists around the weapon)
    for g, k in ((GRIP_R, 1), (GRIP_L, -1)):
        h = sphere(1.0, seg=14, rings=10, sx=0.045, sy=0.05, sz=0.04,
                   color=mottled(FUR_MID, 0.3, 30, 7, dark=FUR_ROOT))
        fk.place(h, g + BC_UP * 0.005, fwd=BC_D, up=BC_UP)
        parts.append(h)
        th_ = sphere(1.0, seg=10, rings=8, sx=0.018, sy=0.03, sz=0.016, color=hexc("#5a3a24"))
        fk.place(th_, g + BC_UP * 0.03 + BC_D * 0.025 * k, fwd=BC_D, up=BC_UP)
        parts.append(th_)
        # knuckles wrapping over the weapon (outer side)
        for j in range(4):
            kn = sphere(0.0135, seg=10, rings=6, color=hexc("#6a4428"))
            kn.at(g + BC_D * (-0.027 + j * 0.018) - BC_SIDE * 0.04 * k + BC_UP * 0.012)
            parts.append(kn)

    # ---- free shaggy locks on top: mane, shoulders, arms, chest edge
    parts.append(free_locks(body, loop, nrm_plane, c))
    return parts


def bowcaster():
    d, up, s = BC_D, BC_UP, BC_SIDE
    P = []
    b = BC_BUTT

    def seg_box(t0, t1, w, h, col, off_up=0.0, bevel=0.006, name="bc"):
        L = BC_LEN * (t1 - t0)
        bx = box(w, L, h, color=col, bevel=bevel, name=name)
        fk.place(bx, b + d * (BC_LEN * (t0 + t1) * 0.5) + up * off_up, fwd=d, up=up)
        return bx
    P.append(seg_box(0.0, 0.26, 0.03, 0.065, WOOD, off_up=-0.012, name="stock"))
    P.append(seg_box(0.24, 0.62, 0.04, 0.05, METAL, name="receiver"))
    P.append(seg_box(0.30, 0.42, 0.03, 0.03, DARKMETAL, off_up=0.036, name="mag"))
    # barrel + lower rail
    P.append(tube([b + d * BC_LEN * 0.6, b + d * BC_LEN * 1.0], 0.012, seg=10, color=DARKMETAL, name="barrel"))
    P.append(tube([b + d * BC_LEN * 0.6 - up * 0.018, b + d * BC_LEN * 0.9 - up * 0.018], 0.009, seg=8,
                  color=METAL, name="rail"))
    # scope
    P.append(tube([b + d * BC_LEN * 0.34 + up * 0.04, b + d * BC_LEN * 0.56 + up * 0.04], 0.011, seg=10,
                  color=DARKMETAL, name="scope"))
    # bow at the muzzle: centre block + two curved limbs + polarizing spheres
    mz = b + d * BC_LEN * 0.93
    P.append(box(0.05, 0.03, 0.028, color=METAL, bevel=0.005, name="bowblock"))
    fk.place(P[-1], mz, fwd=d, up=up)
    for k in (-1, 1):
        pts = [mz + s * k * 0.02, mz + s * k * 0.07 - d * 0.012, mz + s * k * 0.115 - d * 0.04]
        P.append(tube(pts, [0.009, 0.0075, 0.006], seg=8, color=DARKMETAL, name="limb"))
        P.append(sphere(0.019, seg=14, rings=10, color=SILVER, name="bowball").at(pts[-1] - d * 0.006))
    # string
    P.append(tube([mz + s * 0.112 - d * 0.04, mz - d * 0.03, mz - s * 0.112 - d * 0.04], 0.0025, seg=4,
                  color=hexc("#9a9a9a"), name="string"))
    return P


def free_locks(body, loop, nrm_plane, band_c):
    rng = random.Random(11)
    mb = fk.MeshBuilder()

    def ok(p, n):
        if face_mask(p, n) < 0.9:
            return False
        # keep clear of the bandolier strap
        if abs((p - band_c).dot(nrm_plane)) < 0.05:
            return False
        if p.z < 0.12:
            return False
        return True
    dz = HEAD_C.z - 1.015
    # mane framing the face
    for i in range(30):
        a = -math.pi * 0.97 + 1.94 * math.pi * i / 29
        fx, fz = math.sin(a), math.cos(a)
        root = V((fx * 0.085, -0.09 + abs(fx) * 0.035, 0.975 + dz + fz * 0.105))
        out = V((fx, -0.2, fz)).normalized()
        along = (out * 0.8 + V((0, 0.4, -0.9))).normalized()
        L = rng.uniform(0.08, 0.11) * (1.3 if fz < -0.2 else 1.0)
        v, f, c = fk.lock_geom(root, along, out, length=L, width=rng.uniform(0.026, 0.032),
                               thick=0.014, curl=0.1, root_col=FUR_MID, rings=6,
                               tip_col=scale_c(FUR_TIP, rng.uniform(0.95, 1.1)))
        mb.add(v, f, c)
    # scattered shaggy locks over shoulders, head top, arms, chest: lying flat, layered
    def silhouette(p, n):
        # favour outward-facing sides (arms, shoulders, head) where locks shape the outline
        side = abs(n.x) > 0.45 or n.z < -0.3 or (p.z > 0.82 and n.y > -0.3)
        crown = p.z > 0.95 and n.z > 0.45
        return ok(p, n) and side and p.z > 0.45 and not crown
    samples = fk.scatter(body, 140, seed=5, mask=silhouette, min_dist=0.034)
    for p, n in samples:
        g = fur_flow(p, n)
        lift = 0.06 if p.z > 0.9 else (0.2 if n.y < 0.3 else 0.08)
        along = (g * 0.92 + n * lift).normalized()
        L = rng.uniform(0.1, 0.15) * (0.75 if p.z > 0.93 else (1.1 if p.z > 0.8 else 1.0))
        v, f, c = fk.lock_geom(p - n * 0.01, along, n, length=L, width=rng.uniform(0.022, 0.03),
                               thick=0.013, curl=0.05, root_col=FUR_MID, rings=6,
                               tip_col=scale_c(FUR_TIP, rng.uniform(0.92, 1.1)), bend=(0, 0, -0.35))
        mb.add(v, f, c)
    return fk.decimate(mb.part("locks"), 10000)
