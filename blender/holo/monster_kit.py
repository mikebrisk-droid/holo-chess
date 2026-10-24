"""
Shared helpers for the dejarik-style monster models (hopper, crawler, fangbeast, shaman, ...).

Built on top of holo.core. Everything works in WORLD coordinates (front faces -Y, z up).

  flesh(...)        colour fn: mottled base + lighter belly (down-facing normals) + darker back
  bake(part)        apply the part's modifiers (skin/subsurf) into real mesh data
  sculpt(part, fn)  bake, then push every vertex along its normal by fn(pos, normal) (world space)
  wrinkly(...)      ready-made sculpt fn: ridged-noise creases + low-frequency lumps
  spike/horn        tapered (optionally curved) cones for teeth, claws, horns, spines
  teeth_row(...)    a row of teeth along a bezier, all pointing roughly along `down`
  eye(...)          eyeball + iris + pupil, looking along a direction (iris may glow)
  finger(...)       a curling digit polyline -> skin chain, with optional toe pad
  web(...)          thin membrane between two digit polylines
  tentacle(...)     tapered planar-curling tube (curly stalks, tails, ram horns)
  ellipsoid / rim_teeth / mouth_colour   jaw pieces for gaping maws (pink palate via normals)
  ribs_fn           sculpt fn for rib ridges / belly folds on a torso
  twisted_rod       corkscrew rod (spiral spears);  sleeve: spirally wrapped cloth on a limb
  fist / strap_colour / strap_ridge      clenched fists; painted + raised straps on rocks
  trim / solidify / band / wraps         open shells (garments), rings around limbs
  spline / resample                      smooth paths (worm bodies)
  transform_all     yaw / move / scale / pitch every part of a creature together (after mirroring etc.)

Gotcha: skin chains contract at their END nodes by about the end radius after subdivision, so
extend a limb chain one node INTO the hand/foot it attaches to, or the hand will float.
"""
import math
import random
import bpy
from mathutils import Vector, Matrix, noise
from .core import (hexc, mix, scale_c, smoothstep, sphere, tube, chain, skin, surface, lathe, torus,
                   bezier_pts, lerp_pts, Part)

V = Vector


def C(h):
    """'#hex' -> linear RGB; tuples pass through; colour functions pass through unchanged."""
    if callable(h):
        return h
    return hexc(h) if isinstance(h, str) else tuple(h)


# ---------------------------------------------------------------------------------------
# colour
# ---------------------------------------------------------------------------------------
def flesh(base, dark=None, belly=None, back=None, amount=0.18, scale=9.0, seed=0,
          belly_amt=0.6, back_amt=0.35, spots=None, spot_amt=0.0, spot_scale=None,
          zgrad=None):
    """Creature skin colour function.
    base/dark: mottling between the two; belly: colour toward down-facing normals; back: toward
    up-facing normals; spots: colour of sparse blotches (spot_amt 0..1 coverage);
    zgrad: (z0, z1, colour) blend toward colour as height goes z0 -> z1."""
    b = C(base)
    d = C(dark) if dark is not None else scale_c(b, 0.55)
    be = C(belly) if belly is not None else None
    bk = C(back) if back is not None else None
    sp = C(spots) if spots is not None else None
    ssc = spot_scale or scale * 1.7
    off = V((seed * 13.1, seed * 7.7, seed * 3.3))
    zg = (zgrad[0], zgrad[1], C(zgrad[2])) if zgrad else None

    def f(p, n):
        t = noise.noise(p * scale + off) * 0.5 + 0.5
        t2 = noise.noise(p * scale * 3.1 + off) * 0.5 + 0.5
        c = mix(b, d, (t * 0.7 + t2 * 0.3) * amount * 2.0)
        if zg:
            c = mix(c, zg[2], smoothstep(zg[0], zg[1], p.z))
        if be:
            c = mix(c, be, smoothstep(-0.05, -0.8, n.z) * belly_amt)
        if bk:
            c = mix(c, bk, smoothstep(0.3, 0.95, n.z) * back_amt)
        if sp and spot_amt > 0:
            s = noise.noise(p * ssc + off * 2.1) * 0.5 + 0.5
            c = mix(c, sp, smoothstep(1.0 - spot_amt, 1.0 - spot_amt * 0.5, s))
        return c
    return f


def by_part_z(stops):
    """Colour by world z: stops=[(z, colour_or_fn), ...] ascending (applies below z)."""
    cs = [(z, c if callable(c) else C(c)) for z, c in stops]

    def f(p, n):
        for z, c in cs:
            if p.z <= z:
                return c(p, n) if callable(c) else c
        c = cs[-1][1]
        return c(p, n) if callable(c) else c
    return f


# ---------------------------------------------------------------------------------------
# mesh baking / sculpting
# ---------------------------------------------------------------------------------------
def bake(part):
    """Apply the part's modifier stack into its mesh (so it can be sculpted / mirrored cheaply)."""
    ob = part.obj
    if not ob.modifiers:
        return part
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return part


def sculpt(part, fn):
    """Bake modifiers, then offset each vertex along its (world) normal by fn(pos, normal).
    fn may return a float (distance along normal) or a Vector (world offset)."""
    bake(part)
    bpy.context.view_layer.update()
    ob = part.obj
    me = ob.data
    mw = ob.matrix_world.copy()
    mwi = mw.inverted_safe()
    nm = mw.to_3x3().inverted_safe().transposed()
    me.update()
    new = []
    for v in me.vertices:
        wp = mw @ v.co
        wn = (nm @ v.normal).normalized()
        d = fn(wp, wn)
        if isinstance(d, Vector):
            new.append(mwi @ (wp + d))
        else:
            new.append(mwi @ (wp + wn * d))
    for v, c in zip(me.vertices, new):
        v.co = c
    me.update()
    return part


def wrinkly(crease=0.006, scale=38.0, seed=0, lump=0.0, lump_scale=7.0, sharp=6, warts=0.0,
            wart_scale=55.0):
    """Sculpt fn: thin ridged-noise creases (crease depth) + broad lumps + optional warts."""
    off = V((seed * 3.7 + 1.3, seed * 9.1 + 0.7, seed * 5.9 + 2.1))

    def f(p, n):
        d = 0.0
        if crease:
            r = 1.0 - abs(noise.noise(p * scale + off))
            d -= crease * r ** sharp
        if lump:
            d += lump * noise.noise(p * lump_scale + off * 1.7)
        if warts:
            w = noise.noise(p * wart_scale + off * 2.3)
            d += warts * max(0.0, w - 0.35) * 2.5
        return d
    return f


def rings_along(axis_pts, period=0.05, depth=0.008, sharp=3):
    """Sculpt fn: ring grooves around a polyline axis (segmented worms, ribbed limbs).
    Arc length along the nearest axis point drives a cosine groove pattern."""
    pts = [V(p) for p in axis_pts]
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + (pts[i] - pts[i - 1]).length)

    def f(p, n):
        best, bs = 1e9, 0.0
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            ab = b - a
            L2 = ab.length_squared or 1e-9
            t = max(0.0, min(1.0, (p - a).dot(ab) / L2))
            q = a + ab * t
            dd = (p - q).length_squared
            if dd < best:
                best, bs = dd, acc[i] + t * math.sqrt(L2)
        ph = (bs / period) % 1.0
        g = abs(math.cos(ph * math.pi))  # 1 at segment boundary
        return -depth * g ** sharp
    return f


def ribs_fn(z0, z1, period=0.034, depth=0.006, slope=0.035, sharp=3, sternum=0.012, cx=0.0):
    """Sculpt fn: rib ridges on the front/sides of a torso between heights z0..z1.
    Ribs drop toward the front by `slope`; a smooth gap is left at the sternum (|x-cx| < sternum)."""
    def f(p, n):
        if p.z < z0 - 0.03 or p.z > z1 + 0.03:
            return 0.0
        w = smoothstep(0.45, -0.25, n.y) * smoothstep(z0 - 0.03, z0 + 0.01, p.z) * smoothstep(z1 + 0.03, z1 - 0.01, p.z)
        w *= smoothstep(sternum * 0.5, sternum * 1.6, abs(p.x - cx))
        q = (p.z + slope * max(0.0, -n.y)) / period
        ridge = (0.5 + 0.5 * math.cos(2 * math.pi * q)) ** sharp
        return depth * (ridge - 0.35) * w
    return f


def twisted_rod(base, tip, ra, rb, turns=6.0, n=90, seg=8, color=(0.9, 0.9, 0.85), taper=None, name="twist"):
    """Rod with an elliptical (ra x rb) cross-section twisting `turns` times: a corkscrew/twisted horn.
    taper: fn(u)->radius multiplier along the rod (u 0..1)."""
    from .core import from_data
    b, t = V(base), V(tip)
    d = (t - b).normalized()
    L = (t - b).length
    ref = V((0, 0, 1)) if abs(d.z) < 0.95 else V((1, 0, 0))
    side = d.cross(ref).normalized()
    up = side.cross(d).normalized()
    verts, faces = [], []
    for i in range(n):
        u = i / (n - 1)
        phi = 2 * math.pi * turns * u
        k = taper(u) if taper else 1.0
        c = b + d * L * u
        for j in range(seg):
            th = 2 * math.pi * j / seg
            x, y = math.cos(th) * ra * k, math.sin(th) * rb * k
            xr = x * math.cos(phi) - y * math.sin(phi)
            yr = x * math.sin(phi) + y * math.cos(phi)
            verts.append(c + side * xr + up * yr)
    for i in range(n - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            faces.append((i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j))
    verts.append(b); c0 = len(verts) - 1
    verts.append(t); c1 = len(verts) - 1
    for j in range(seg):
        j2 = (j + 1) % seg
        faces.append((j2, j, c0))
        faces.append(((n - 1) * seg + j, (n - 1) * seg + j2, c1))
    return from_data(name, verts, faces, C(color))


def trim(part, keep):
    """Bake, then delete faces whose (world) centre fails keep(pos, normal) -> open shells (vests...)."""
    import bmesh
    bake(part)
    bpy.context.view_layer.update()
    ob = part.obj
    mw = ob.matrix_world.copy()
    nm = mw.to_3x3().inverted_safe().transposed()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    dead = [f for f in bm.faces if not keep(mw @ f.calc_center_median(), (nm @ f.normal).normalized())]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return part


def solidify(part, thickness=0.01, offset=-1.0):
    m = part.obj.modifiers.new("Solid", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = True
    return part


def band(center, axis, R, r=0.012, color="#9a5a32", seg=20, ring=6, sx=1.0, sy=1.0):
    """Ring/wrap around a limb: torus centred at `center` whose axis is `axis`."""
    p = torus(R=R, r=r, seg=seg, ring=ring, color=C(color), name="band")
    if sx != 1.0 or sy != 1.0:
        for v in p.obj.data.vertices:
            v.co.x *= sx
            v.co.y *= sy
    p.at(V(center))
    return _orient(p, axis)


def wraps(a, b, R0, R1, n=4, r=0.011, color="#9a5a32", seed=0, tilt=12.0):
    """Several slightly tilted cloth wraps spaced between limb points a -> b (radii R0 -> R1)."""
    rng = random.Random(seed)
    a, b = V(a), V(b)
    ax = (b - a).normalized()
    side = ax.cross(V((0, 0, 1)))
    if side.length < 1e-4:
        side = V((1, 0, 0))
    side.normalize()
    out = []
    for i in range(n):
        t = (i + 0.5) / n
        tilt_ax = (Matrix.Rotation(math.radians(rng.uniform(-tilt, tilt)), 3, side) @ ax).normalized()
        out.append(band(a.lerp(b, t), tilt_ax, R0 + (R1 - R0) * t, r=r * rng.uniform(0.85, 1.15), color=color))
    return out


def sleeve(a, b, R0, R1, color="#9c5a30", turns=3.5, depth=0.18, n=28, seg=16, name="wrap"):
    """Cloth wrapped spirally around a limb segment a->b: a tube with helical ridges (radius R0->R1)."""
    from .core import from_data
    a, b = V(a), V(b)
    d = (b - a).normalized()
    L = (b - a).length
    ref = V((0, 0, 1)) if abs(d.z) < 0.9 else V((1, 0, 0))
    s1 = d.cross(ref).normalized()
    s2 = s1.cross(d).normalized()
    verts, faces = [], []
    for i in range(n):
        u = i / (n - 1)
        R = R0 + (R1 - R0) * u
        for j in range(seg):
            th = 2 * math.pi * j / seg
            ph = (u * turns - th / (2 * math.pi)) % 1.0
            k = 1.0 + depth * (abs(math.sin(math.pi * ph)) ** 0.5 - 0.6)
            edge = smoothstep(0.0, 0.08, u) * smoothstep(1.0, 0.92, u)
            rr = R * (0.88 + 0.12 * edge) * (1.0 + (k - 1.0) * edge)
            verts.append(a + d * L * u + (s1 * math.cos(th) + s2 * math.sin(th)) * rr)
    for i in range(n - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            faces.append((i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j))
    return from_data(name, verts, faces, C(color))


# ---------------------------------------------------------------------------------------
# spikes, teeth, horns
# ---------------------------------------------------------------------------------------
def spike(base, tip, r, color=(0.9, 0.88, 0.8), bend=None, seg=7, n=5, tip_r=0.0012, glow=False,
          name="spike", power=1.0):
    """Tapered cone from base to tip. bend: world offset of the mid control point (curved claw)."""
    a, b = V(base), V(tip)
    if bend is not None:
        pts = bezier_pts([a, (a + b) * 0.5 + V(bend), b], n)
    else:
        pts = lerp_pts(a, b, n)
    radii = [max(tip_r, r * (1.0 - i / (n - 1)) ** power) for i in range(n)]
    return tube(pts, radii, seg=seg, color=C(color), glow=glow, name=name)


def teeth_row(ctrl, n, down, length, r, color="#e8e0c8", jitter=0.25, seed=0, bend=None,
              lengths=None, inward=None):
    """n teeth along bezier ctrl (3-4 points). down: tooth direction (Vector or fn(t)->Vector).
    lengths: optional fn(t)->length multiplier (fangs at the ends etc.)."""
    rng = random.Random(seed)
    pts = bezier_pts(ctrl, max(n, 2)) if n > 1 else [V(ctrl[0])]
    parts = []
    for i, p in enumerate(pts):
        t = i / max(1, n - 1)
        d = V(down(t) if callable(down) else down).normalized()
        L = length * (lengths(t) if lengths else 1.0) * (1.0 + rng.uniform(-jitter, jitter))
        bd = None
        if bend is not None:
            bd = V(bend(t) if callable(bend) else bend) * L
        parts.append(spike(p - d * L * 0.15, p + d * L, r * (0.85 + rng.uniform(0, 0.3)),
                           color=color, bend=bd, seg=6, n=4, name="tooth"))
    return parts


def horn(base, ctrl, r, color="#d8cdb0", n=9, seg=10, tip_r=0.002, power=0.9, name="horn"):
    """Curved horn along bezier [base, *ctrl] with taper."""
    pts = bezier_pts([V(base)] + [V(c) for c in ctrl], n)
    radii = [max(tip_r, r * (1.0 - i / (n - 1)) ** power) for i in range(n)]
    return tube(pts, radii, seg=seg, color=C(color), name=name)


# ---------------------------------------------------------------------------------------
# eyes
# ---------------------------------------------------------------------------------------
def _orient(part, direction):
    q = V(direction).normalized().to_track_quat("Z", "Y")
    part.obj.rotation_mode = "QUATERNION"
    part.obj.rotation_quaternion = q
    return part


orient = _orient  # public alias: point a part's local +Z along a direction


def eye(pos, r, look=(0, -1, 0), white="#eeeadc", iris="#e8c040", pupil="#26282d",
        iris_r=0.62, pupil_r=0.34, glow_iris=True, lid=None, lid_angle=0.0, seg=16):
    """Eyeball at pos with an iris disc (optionally glowing) and dark pupil facing `look`.
    lid: colour for an upper eyelid shell (a slightly larger half-sphere), lid_angle tilts it."""
    look = V(look).normalized()
    pos = V(pos)
    parts = [sphere(r, seg=seg, rings=max(8, seg * 2 // 3), color=C(white), name="eyeball").at(pos)]
    if iris:
        ir = sphere(r * iris_r, seg=16, rings=10, sz=0.35, color=C(iris), glow=glow_iris, name="iris")
        ir.at(pos + look * (r * 0.9))
        parts.append(_orient(ir, look))
    if pupil:
        pu = sphere(r * pupil_r, seg=14, rings=9, sz=0.4, color=C(pupil), name="pupil")
        pu.at(pos + look * (r * (1.0 if iris else 0.93)))
        parts.append(_orient(pu, look))
    if lid:
        cap = lathe([(r * 1.12, 0.0), (r * 1.1, r * 0.35), (r * 0.85, r * 0.8), (r * 0.3, r * 1.08),
                     (0.0, r * 1.12)], seg=16, color=C(lid), cap_bottom=False, name="lid")
        cap.at(pos)
        up = V((0, 0, 1))
        d = (up * math.cos(math.radians(lid_angle)) + look * math.sin(math.radians(lid_angle))).normalized()
        parts.append(_orient(cap, d))
    return parts


def glow_eye(pos, r, color="#ffd040", seg=10):
    return sphere(r, seg=seg, rings=max(6, seg * 2 // 3), color=C(color), glow=True, name="geye").at(V(pos))


# ---------------------------------------------------------------------------------------
# digits / limbs
# ---------------------------------------------------------------------------------------
def curve_pts(base, direction, length, curl=0.0, curl_axis=(0, 0, -1), n=5, twist=None):
    """Polyline from base along direction that curls toward curl_axis (radians total)."""
    d = V(direction).normalized()
    ax = V(curl_axis)
    pts = [V(base)]
    step = length / (n - 1)
    for i in range(1, n):
        p = pts[-1] + d * step
        pts.append(p)
        if curl:
            side = d.cross(ax)
            if side.length < 1e-6:
                continue
            side.normalize()
            rot = Matrix.Rotation(curl / (n - 1), 3, side)
            d = (rot @ d).normalized()
    return pts


def finger(base, direction, length, r, color, curl=0.0, curl_axis=(0, 0, -1), n=4, pad=0.0,
           tip=0.6, subsurf=1, claw=None, claw_len=None):
    """Skin-chain digit. pad>0 adds a toe pad sphere (radius pad) at the tip.
    claw: colour of a claw spike at the tip. Returns (parts, points)."""
    pts = curve_pts(base, direction, length, curl, curl_axis, n)
    radii = [r * (1.0 - (1.0 - tip) * i / (n - 1)) for i in range(n)]
    parts = [chain(pts, radii, color=color, subsurf=subsurf, name="finger")]
    if pad:
        parts.append(sphere(pad, seg=10, rings=7, sz=0.7, color=color, name="pad").at(pts[-1]))
    if claw:
        d = (pts[-1] - pts[-2]).normalized()
        L = claw_len or length * 0.35
        down = V(curl_axis).normalized()
        parts.append(spike(pts[-1] - d * r * 0.3, pts[-1] + d * L * 0.7 + down * L * 0.5,
                           r * tip * 0.95, color=claw, bend=down * L * 0.1, name="claw"))
    return parts, pts


def fist(center, fwd, up, size, color, claw=None, n=4, name="fist"):
    """Clenched fist: palm block (ellipsoid) + a row of knuckle bumps + curled finger rolls + thumb.
    fwd: direction the knuckles face, up: back-of-hand direction. size ~ half-width of the fist."""
    fwd, up = V(fwd).normalized(), V(up).normalized()
    up = (up - fwd * up.dot(fwd)).normalized()
    side = fwd.cross(up).normalized()
    c0 = V(center)
    parts = []
    palm = sphere(size, seg=16, rings=10, sx=1.0, sy=0.85, sz=0.8, color=color, name=name)
    palm.at(c0)
    palm.obj.rotation_mode = "QUATERNION"
    palm.obj.rotation_quaternion = Matrix((side, fwd, up)).transposed().to_quaternion()
    parts.append(palm)
    for i in range(n):
        t = i / (n - 1) - 0.5
        k = c0 + side * t * size * 1.5 + fwd * size * 0.72 + up * size * 0.32
        parts.append(sphere(size * 0.34, seg=10, rings=7, color=color, name="knuckle").at(k))
        roll = [k + fwd * size * 0.12, k + fwd * size * 0.3 - up * size * 0.45, k + fwd * size * 0.12 - up * size * 0.85]
        parts.append(chain(roll, [size * 0.3, size * 0.3, size * 0.27], color=color, subsurf=1, name="fingerroll"))
        if claw:
            tip = roll[-1]
            parts.append(spike(tip, tip - fwd * size * 0.25 - up * size * 0.2, size * 0.14, color=claw, name="claw"))
    th = [c0 - side * size * 0.75 + fwd * size * 0.2, c0 - side * size * 0.75 + fwd * size * 0.6 - up * size * 0.35,
          c0 - side * size * 0.35 + fwd * size * 0.85 - up * size * 0.5]
    parts.append(chain(th, [size * 0.33, size * 0.3, size * 0.26], color=color, subsurf=1, name="thumb"))
    return parts


def strap_colour(base_fn, center, axes, width=0.012, strap="#3e3830"):
    """Colour fn: paint straps (great-circle bands) around `center` perpendicular to each axis."""
    cc = V(center)
    ax = [V(a).normalized() for a in axes]
    sc = C(strap)

    def f(p, n):
        b = base_fn(p, n) if callable(base_fn) else C(base_fn)
        for a in ax:
            if abs((p - cc).dot(a)) < width:
                return sc
        return b
    return f


def strap_ridge(center, axes, width=0.012, height=0.006):
    cc = V(center)
    ax = [V(a).normalized() for a in axes]

    def f(p, n):
        d = 0.0
        for a in ax:
            t = abs((p - cc).dot(a)) / width
            if t < 1.3:
                d = max(d, height * smoothstep(1.3, 0.8, t))
        return d
    return f


def web(a_pts, b_pts, root, color, reach=0.8, sag=0.35, thickness=0.004, nu=4, nv=4):
    """Membrane between two digit polylines starting at `root`."""
    def along(pts, t):
        t = max(0.0, min(1.0, t)) * (len(pts) - 1)
        i = min(int(t), len(pts) - 2)
        return pts[i].lerp(pts[i + 1], t - i)
    r = V(root)
    A, B = along(a_pts, reach), along(b_pts, reach)

    def fn(u, v):
        edge = A.lerp(B, u)
        edge = edge.lerp(r, sag * math.sin(math.pi * u))
        return tuple(r.lerp(edge, v))
    return surface(fn, nu=nu, nv=nv, thickness=thickness, color=color, name="web")


def tentacle_pts(base, direction, length, axis, curl=0.0, power=2.0, n=16, curl0=0.0):
    """Planar curling polyline: bends around `axis` with curvature growing toward the tip
    (total extra bend = curl radians, distributed ~ (s/L)^power; curl0 = uniform bend)."""
    d = V(direction).normalized()
    ax = V(axis).normalized()
    pts = [V(base)]
    step = length / (n - 1)
    w = [((i + 0.5) / (n - 1)) ** power for i in range(n - 1)]
    sw = sum(w) or 1.0
    for i in range(n - 1):
        pts.append(pts[-1] + d * step)
        ang = curl * w[i] / sw + curl0 / (n - 1)
        d = (Matrix.Rotation(ang, 3, ax) @ d).normalized()
    return pts


def tentacle(base, direction, length, r0, r1, axis, curl=0.0, power=2.0, n=16, curl0=0.0, color=(0.8, 0.5, 0.3),
             seg=8, knob=0.0, name="tentacle"):
    """Tapered curling tube (curly stalks, tails, tendrils). knob>0 adds a ball at the tip."""
    pts = tentacle_pts(base, direction, length, axis, curl, power, n, curl0)
    radii = [r0 + (r1 - r0) * (i / (n - 1)) for i in range(n)]
    parts = [tube(pts, radii, seg=seg, color=C(color) if not callable(color) else color, name=name)]
    if knob:
        parts.append(sphere(knob, seg=10, rings=7, color=C(color) if not callable(color) else color,
                            name="knob").at(pts[-1]))
    return parts, pts


# ---------------------------------------------------------------------------------------
# jaws / maws
# ---------------------------------------------------------------------------------------
def ellipsoid(center, radii, pitch=0.0, yaw=0.0, roll=0.0, color=(0.8, 0.8, 0.8), seg=24, rings=16,
              name="ellip", sculpt_fn=None):
    """Ellipsoid with radii (rx, ry, rz), rotated pitch (about X), roll (Y), yaw (Z), in degrees."""
    p = sphere(1.0, seg=seg, rings=rings, sx=radii[0], sy=radii[1], sz=radii[2], color=color, name=name)
    if sculpt_fn:
        sculpt(p, sculpt_fn)
    return p.at(V(center)).rot(pitch, roll, yaw)


def jaw_frame(center, pitch=0.0, yaw=0.0):
    R = (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(pitch), 3, "X"))
    return V(center), R


def rim_teeth(center, radii, pitch=0.0, yaw=0.0, n=10, arc=200.0, upper=True, length=0.04, r=0.008,
              inset=0.9, zf=0.25, out=0.25, fangs=None, color="#eee2c0", seed=0, jitter=0.2, bend=0.15):
    """Teeth around the rim of an ellipsoidal jaw (same center/radii/pitch as ellipsoid()).
    upper=True: teeth hang down from the jaw's underside rim; False: point up from the lower jaw.
    fangs: list of (angle_deg, length_mult) for bigger fangs; arc measured around the front (-Y)."""
    rng = random.Random(seed)
    c, R = jaw_frame(center, pitch, yaw)
    sgn = -1.0 if upper else 1.0
    parts = []
    for i in range(n):
        a = math.radians(-arc / 2 + arc * i / max(1, n - 1))
        lp = V((radii[0] * math.sin(a) * inset, -radii[1] * math.cos(a) * inset, radii[2] * zf * sgn))
        outward = V((math.sin(a), -math.cos(a), 0.0))
        ld = (V((0, 0, sgn)) + outward * out).normalized()
        L = length * (1.0 + rng.uniform(-jitter, jitter))
        if fangs:
            for fa, fm in fangs:
                da = abs(math.degrees(a) - fa)
                if da < 18:
                    L *= 1.0 + (fm - 1.0) * (1.0 - da / 18.0)
        p = c + R @ lp
        d = (R @ ld).normalized()
        bd = (R @ (-outward)) * L * bend
        parts.append(spike(p - d * L * 0.2, p + d * L, r * (0.9 + rng.uniform(0, 0.25)) * (L / length) ** 0.5,
                           color=color, bend=bd, seg=6, n=4, name="tooth"))
    return parts


def mouth_colour(base_fn, inner="#b85a62", gum="#8e3c46", upper=True, thresh=0.25, width=0.35):
    """Colour fn for a jaw ellipsoid: outer skin from base_fn, inner (palate / tongue side) pink."""
    ic, gc = C(inner), C(gum)

    def f(p, n):
        b = base_fn(p, n) if callable(base_fn) else C(base_fn)
        k = -n.z if upper else n.z
        t = smoothstep(thresh, thresh + width, k)
        g = smoothstep(thresh - 0.15, thresh + 0.05, k) * (1 - t)
        return mix(mix(b, gc, g), ic, t)
    return f


# ---------------------------------------------------------------------------------------
# paths
# ---------------------------------------------------------------------------------------
def spline(points, n=60):
    """Centripetal-ish Catmull-Rom through points -> n evenly-parameterised samples."""
    P = [V(p) for p in points]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    segs = len(P) - 3
    out = []
    for k in range(n):
        u = k / (n - 1) * segs
        i = min(int(u), segs - 1)
        t = u - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        t2, t3 = t * t, t * t * t
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out


def resample(pts, n):
    """Resample a polyline to n points evenly spaced by arc length."""
    pts = [V(p) for p in pts]
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + (pts[i] - pts[i - 1]).length)
    L = acc[-1]
    out, j = [], 0
    for k in range(n):
        s = L * k / (n - 1)
        while j < len(acc) - 2 and acc[j + 1] < s:
            j += 1
        seg = acc[j + 1] - acc[j] or 1e-9
        out.append(pts[j].lerp(pts[j + 1], (s - acc[j]) / seg))
    return out, L


# ---------------------------------------------------------------------------------------
# whole-creature transforms
# ---------------------------------------------------------------------------------------
def transform_all(parts, yaw=0.0, move=(0, 0, 0), scale=1.0, pitch=0.0, roll=0.0, pivot=(0, 0, 0)):
    """Rotate (degrees, about `pivot`) / scale / translate every part together."""
    pv = V(pivot)
    M = (Matrix.Translation(V(move) + pv) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
         @ Matrix.Rotation(math.radians(pitch), 4, "X") @ Matrix.Rotation(math.radians(roll), 4, "Y")
         @ Matrix.Scale(scale, 4) @ Matrix.Translation(-pv))
    bpy.context.view_layer.update()
    for p in parts:
        ob = p.obj
        ob.rotation_mode = "XYZ"
        ob.matrix_basis = M @ ob.matrix_world
    return parts


def mirror_all(parts):
    """Return parts + mirrored copies (X) of every part."""
    return parts + [p.mirrored() for p in parts]


def raw_tris(parts):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    t = 0
    for p in parts:
        ev = p.obj.evaluated_get(dg)
        me = ev.to_mesh()
        t += sum(len(f.vertices) - 2 for f in me.polygons)
        ev.to_mesh_clear()
    return t
