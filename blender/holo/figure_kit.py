"""
figure_kit — helpers shared by the bespoke figure scripts (chewbacca, yoda, emperor, deathstar).

Built on top of holo.core (never modifies it). Key ideas:
  * bake(part)        -> evaluate modifiers/transforms/displace into a plain world-space mesh Part,
                         so it can be sculpted vertex-by-vertex afterwards.
  * remesh(parts)     -> voxel-union several overlapping parts into one clean, dense surface.
  * set_vcols(part)   -> explicit per-vertex colours (stored in a 'Col' attribute + KD lookup), so
                         colours survive decimation and can depend on sculpt data.
  * lock_sculpt(part) -> Voronoi-style sculpted fur clumps (shingled, pointed locks, dark roots,
                         light tips).
  * MeshBuilder       -> accumulate many small pieces (fur locks, tiles...) into one Part with
                         per-vertex colours.
  * bolt()            -> jagged branching Force-lightning tubes.
  * place()           -> put a part at a location with an explicit basis.
"""
import bpy, math, random
from mathutils import Vector, Matrix, noise
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
from . import core
from .core import hexc, mix, scale_c, smoothstep, from_data, tube, Part

V = Vector


# ---------------------------------------------------------------------------------------
# Baking / evaluation
# ---------------------------------------------------------------------------------------
def _dg():
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


def evaluate(part):
    """World-space (verts, faces, cols|None) of a part: modifiers, transform and displace applied.
    cols come from a 'Col' POINT colour attribute if the evaluated mesh carries one."""
    dg = _dg()
    ob = part.obj
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ob.matrix_world.copy()
    flip = mw.determinant() < 0
    verts = [mw @ v.co for v in me.vertices]
    faces = [list(p.vertices)[::-1] if flip else list(p.vertices) for p in me.polygons]
    cols = None
    a = me.attributes.get("Col")
    if a is not None and a.domain == "POINT" and len(a.data) == len(verts):
        cols = [tuple(d.color[:3]) for d in a.data]
    ev.to_mesh_clear()
    if part.displace:
        amp, sc, seed = part.displace
        off = V((seed * 5.3, seed * 1.7, seed * 9.1))
        normals = core._vertex_normals(verts, faces)
        verts = [v + n * (noise.noise(v * sc + off) * amp + noise.noise(v * sc * 2.7 + off) * amp * 0.35)
                 for v, n in zip(verts, normals)]
    return verts, faces, cols


def _kd(verts):
    kd = KDTree(len(verts))
    for i, v in enumerate(verts):
        kd.insert(v, i)
    kd.balance()
    return kd


def set_vcols(part, cols):
    """Give a baked (identity-transform, modifier-free) part explicit per-vertex colours."""
    me = part.obj.data
    cols = [tuple(c[:3]) for c in cols]
    a = me.attributes.get("Col")
    if a is None:
        a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    flat = []
    for c in cols:
        flat.extend((c[0], c[1], c[2], 1.0))
    a.data.foreach_set("color", flat)
    verts = [v.co.copy() for v in me.vertices]
    kd = _kd(verts)

    def f(p, n):
        _, i, _ = kd.find(p)
        return cols[i]
    part.color = f
    part._vcols = cols
    return part


def bake(part, name=None, keep_color=True):
    """Evaluate a part into a plain world-space mesh Part (old object is removed).
    If the source carried explicit vcols they are preserved; otherwise the colour function
    (evaluated later at world positions) is kept."""
    verts, faces, cols = evaluate(part)
    p = from_data(name or part.obj.name + "_bk", verts, faces, part.color, part.glow)
    p.ao = part.ao
    bpy.data.objects.remove(part.obj, do_unlink=True)
    if cols is not None and len(p.obj.data.vertices) == len(cols):
        set_vcols(p, cols)
    elif not keep_color:
        p.color = (0.8, 0.8, 0.8)
    return p


def mesh_lists(part):
    me = part.obj.data
    verts = [v.co.copy() for v in me.vertices]
    faces = [list(p.vertices) for p in me.polygons]
    return verts, faces


def tri_count(part):
    return sum(len(p.vertices) - 2 for p in part.obj.data.polygons)


def bake_colors(part):
    """Freeze a baked part's colour function into explicit vcols (evaluated at current positions)."""
    verts, faces = mesh_lists(part)
    normals = core._vertex_normals(verts, faces)
    c = part.color
    cols = [c(v, n) if callable(c) else c for v, n in zip(verts, normals)]
    return set_vcols(part, cols)


def join(parts, name="joined"):
    """Bake several parts into a single Part with explicit per-vertex colours."""
    allv, allf, allc = [], [], []
    glow = parts[0].glow
    for p in parts:
        v, f, cols = evaluate(p)
        if cols is None:
            n = core._vertex_normals(v, f)
            cols = [p.color(a, b) if callable(p.color) else p.color for a, b in zip(v, n)]
        base = len(allv)
        allv += v
        allc += cols
        allf += [[base + i for i in ff] for ff in f]
        bpy.data.objects.remove(p.obj, do_unlink=True)
    out = from_data(name, allv, allf, (1, 1, 1), glow)
    if len(out.obj.data.vertices) == len(allc):
        set_vcols(out, allc)
    return out


def remesh(parts, voxel=0.01, name="remesh", color=(0.8, 0.8, 0.8), smooth_iters=0):
    """Voxel-union overlapping closed parts into one dense, even surface (colour = `color`)."""
    allv, allf = [], []
    for p in parts:
        v, f, _ = evaluate(p)
        base = len(allv)
        allv += v
        allf += [[base + i for i in ff] for ff in f]
        bpy.data.objects.remove(p.obj, do_unlink=True)
    tmp = from_data(name + "_src", allv, allf)
    m = tmp.obj.modifiers.new("Remesh", "REMESH")
    m.mode = "VOXEL"
    m.voxel_size = voxel
    m.adaptivity = 0.0
    m.use_smooth_shade = True
    if smooth_iters:
        s = tmp.obj.modifiers.new("Smooth", "SMOOTH")
        s.iterations = smooth_iters
        s.factor = 0.5
    out = bake(tmp, name)
    out.color = color
    return out


def decimate(part, target):
    """Collapse-decimate a baked part to ~target triangles, keeping explicit vcols."""
    n = tri_count(part)
    if n <= target:
        return part
    had = hasattr(part, "_vcols")
    m = part.obj.modifiers.new("Dec", "DECIMATE")
    m.ratio = max(0.01, target / n)
    m.use_collapse_triangulate = True
    color = part.color
    out = bake(part)
    if not had:
        out.color = color
    return out


def sculpt(part, fn):
    """Move each vertex of a baked part: fn(index, pos, normal) -> new pos."""
    verts, faces = mesh_lists(part)
    normals = core._vertex_normals(verts, faces)
    me = part.obj.data
    for i, (v, n) in enumerate(zip(verts, normals)):
        me.vertices[i].co = fn(i, v, n)
    me.update()
    return part


# ---------------------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------------------
def basis(fwd, up):
    """Orthonormal (x, y, z) basis where y = fwd (part's local +Y) and z ~ up."""
    y = V(fwd).normalized()
    z = V(up)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z).normalized()
    return x, y, z


def place(part, loc, fwd=(0, 1, 0), up=(0, 0, 1), scale=1.0):
    """Set the part's transform: local +Y -> fwd, local +Z -> up (orthogonalised), at loc."""
    x, y, z = basis(fwd, up)
    s = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
    m = Matrix((
        (x.x * s[0], y.x * s[1], z.x * s[2], loc[0]),
        (x.y * s[0], y.y * s[1], z.y * s[2], loc[1]),
        (x.z * s[0], y.z * s[1], z.z * s[2], loc[2]),
        (0, 0, 0, 1)))
    part.obj.matrix_basis = m
    return part


def bvh_of(parts_or_lists):
    """BVH over baked parts (world space)."""
    allv, allf = [], []
    for p in parts_or_lists:
        v, f = mesh_lists(p) if isinstance(p, Part) else p
        base = len(allv)
        allv += v
        allf += [[base + i for i in ff] for ff in f]
    return BVHTree.FromPolygons(allv, allf)


def surface_loop(bvh, center, u, v, n=48, offset=0.01, smooth=2, a0=0.0, a1=2 * math.pi, inside=True):
    """Points of a band wrapped around a body: rays from `center` along cos(a)u + sin(a)v,
    hit distance smoothed (biased outward) + offset. Returns [(point, outward_dir)].
    inside=True casts from the centre outward (first surface hit = the body's own skin)."""
    c = V(center)
    u, v = V(u).normalized(), V(v).normalized()
    full = abs((a1 - a0) - 2 * math.pi) < 1e-6
    angs = [a0 + (a1 - a0) * i / (n if full else n - 1) for i in range(n)]
    ds, dirs = [], []
    for a in angs:
        d = (u * math.cos(a) + v * math.sin(a)).normalized()
        if inside:
            loc, nrm, _, dist = bvh.ray_cast(c, d, 1.5)
            ds.append(dist if loc is not None else 0.1)
        else:
            far = c + d * 1.5
            loc, nrm, _, dist = bvh.ray_cast(far, -d, 1.5)
            ds.append((1.5 - dist) if loc is not None else 0.1)
        dirs.append(d)
    for _ in range(smooth):
        new = []
        for i in range(len(ds)):
            w = [ds[(i + k) % len(ds)] if full else ds[min(max(i + k, 0), len(ds) - 1)] for k in (-2, -1, 0, 1, 2)]
            new.append(max(sum(w) / len(w), ds[i] * 0.98 + max(w) * 0.02))
        ds = new
    return [(c + d * (r + offset), d) for d, r in zip(dirs, ds)]


# ---------------------------------------------------------------------------------------
# MeshBuilder: many small pieces -> one Part with per-vertex colours
# ---------------------------------------------------------------------------------------
class MeshBuilder:
    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def add(self, verts, faces, cols):
        b = len(self.v)
        self.v += [V(x) for x in verts]
        self.c += [tuple(x) for x in cols]
        self.f += [[b + i for i in ff] for ff in faces]
        return self

    def add_part(self, part):
        v, f, cols = evaluate(part)
        if cols is None:
            n = core._vertex_normals(v, f)
            cols = [part.color(a, b) if callable(part.color) else part.color for a, b in zip(v, n)]
        bpy.data.objects.remove(part.obj, do_unlink=True)
        return self.add(v, f, cols)

    def part(self, name="mb", glow=False):
        p = from_data(name, self.v, self.f, (1, 1, 1), glow)
        if len(p.obj.data.vertices) == len(self.c):
            set_vcols(p, self.c)
        return p

    def part_subsurf(self, name="mb", glow=False, levels=1):
        """Like part() but subdivides with the colours carried through the modifier."""
        p = from_data(name, self.v, self.f, (1, 1, 1), glow)
        set_vcols(p, self.c)
        m = p.obj.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = levels
        return bake(p)


def lock_geom(root, along, normal, length=0.1, width=0.04, thick=0.018, curl=0.3,
              rings=5, seg=6, root_col=(0.1, 0.05, 0.02), tip_col=(0.5, 0.3, 0.15), twist=0.0,
              gamma=0.8, full=0.0, bend=None):
    """One sculpted fur lock: flattened, tapered, curved spike lying along `along` on a surface
    with outward `normal`. Returns (verts, faces, cols)."""
    a = V(along).normalized()
    nrm = V(normal)
    nrm = (nrm - a * nrm.dot(a)).normalized()
    side = a.cross(nrm).normalized()
    r0 = V(root)
    verts, faces, cols = [], [], []
    for i in range(rings):
        t = i / (rings - 1)
        # centreline: along the surface, lifting off with curl near the tip
        c = r0 + a * (length * t) + nrm * (thick * 0.6 + curl * length * t * t * 0.5)
        if bend is not None:
            c = c + V(bend) * (length * t * t)
        if full > 0:
            w = width * math.sin(math.pi * (0.18 + 0.82 * t)) ** 0.7 * (1.0 - t) ** (0.35 * (1 - full)) 
        else:
            w = width * (1.0 - t) ** 0.85 * (0.75 + 0.25 * min(1.0, t * 4.0))
        h = thick * (1.0 - t) ** 0.6
        if i == rings - 1:
            w, h = width * 0.04, thick * 0.04
        tw = twist * t
        sd = side * math.cos(tw) + nrm * math.sin(tw)
        nd = nrm * math.cos(tw) - side * math.sin(tw)
        col = mix(root_col, tip_col, t ** gamma)
        for j in range(seg):
            ang = 2 * math.pi * j / seg
            verts.append(c + sd * math.cos(ang) * w + nd * math.sin(ang) * h)
            cols.append(col)
    for i in range(rings - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            faces.append([i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j])
    verts.append(r0 - a * width * 0.2)
    cols.append(root_col)
    c0 = len(verts) - 1
    for j in range(seg):
        faces.append([(j + 1) % seg, j, c0])
    verts.append(c + a * length * 0.02)
    cols.append(tip_col)
    c1 = len(verts) - 1
    for j in range(seg):
        faces.append([(rings - 1) * seg + j, (rings - 1) * seg + (j + 1) % seg, c1])
    return verts, faces, cols


# ---------------------------------------------------------------------------------------
# Surface sampling
# ---------------------------------------------------------------------------------------
def scatter(part, count, seed=0, mask=None, min_dist=0.0):
    """Area-weighted random surface samples [(pos, normal)] on a baked part.
    mask(pos, normal) -> bool filters samples. min_dist does dart-throwing rejection."""
    verts, faces = mesh_lists(part)
    rng = random.Random(seed)
    tris = []
    for f in faces:
        for k in range(1, len(f) - 1):
            tris.append((f[0], f[k], f[k + 1]))
    areas = []
    acc = 0.0
    for (a, b, c) in tris:
        acc += (verts[b] - verts[a]).cross(verts[c] - verts[a]).length * 0.5
        areas.append(acc)
    out = []
    kd_pts = []
    tries = 0
    import bisect
    while len(out) < count and tries < count * 40:
        tries += 1
        x = rng.random() * acc
        ti = bisect.bisect_left(areas, x)
        a, b, c = tris[min(ti, len(tris) - 1)]
        r1, r2 = rng.random(), rng.random()
        if r1 + r2 > 1:
            r1, r2 = 1 - r1, 1 - r2
        p = verts[a] + (verts[b] - verts[a]) * r1 + (verts[c] - verts[a]) * r2
        n = (verts[b] - verts[a]).cross(verts[c] - verts[a])
        if n.length < 1e-12:
            continue
        n.normalize()
        if mask and not mask(p, n):
            continue
        if min_dist > 0 and any((p - q).length < min_dist for q in kd_pts):
            continue
        kd_pts.append(p)
        out.append((p, n))
    return out


def gravity_flow(down=(0, 0, -1), fallback=None):
    """Flow field for fur: `down` projected onto the tangent plane; when the surface faces
    almost straight up/down, use fallback(p, n) (default: radiate outward horizontally)."""
    dn = V(down).normalized()

    def f(p, n):
        t = dn - n * dn.dot(n)
        if t.length > 0.35:
            return t.normalized()
        if fallback:
            t2 = V(fallback(p, n))
        else:
            t2 = V((p.x, p.y, 0.0))
        t2 = t2 - n * t2.dot(n)
        if t2.length < 1e-6:
            t2 = V((0, 1, 0)) - n * n.y
        return (t2.normalized() * (1 - t.length) + (t.normalized() if t.length > 1e-6 else t2.normalized()) * t.length).normalized()
    return f


def lock_sculpt(part, spacing=0.05, length=0.11, width=0.05, amp=0.022, seed=1, flow=None,
                root_col=hexc("#3a2414"), tip_col=hexc("#c08e5a"), mid_col=None, mask=None,
                col_fn=None, var=0.18, groove=0.25, base_sink=0.004, length_fn=None):
    """Sculpt overlapping pointed fur clumps into a dense baked mesh (Voronoi-style shingles).
    Each lock: root at -0.25L .. tip at +0.75L along the flow direction; height rises toward the
    tip so tips overlap the roots of the locks below. Colours: dark roots/creases -> light tips.
    mask(p, n) -> weight 0..1 (0 = leave smooth there). col_fn(p, n, t, h01) -> colour overrides.
    length_fn(p) -> multiplier for lock size at p."""
    flow = flow or gravity_flow()
    verts, faces = mesh_lists(part)
    normals = core._vertex_normals(verts, faces)
    # sample lock centres from vertices with dart throwing on a grid hash
    rng = random.Random(seed)
    order = list(range(len(verts)))
    rng.shuffle(order)
    cells = {}
    centres = []
    for i in order:
        p = verts[i]
        sz = spacing * (length_fn(p) if length_fn else 1.0)
        key = (int(math.floor(p.x / spacing)), int(math.floor(p.y / spacing)), int(math.floor(p.z / spacing)))
        ok = True
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q, qs in cells.get((key[0] + dx, key[1] + dy, key[2] + dz), ()):
                        if (p - q).length < min(sz, qs):
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            cells.setdefault(key, []).append((p, sz))
            centres.append(i)
    locks = []
    for i in centres:
        p, n = verts[i], normals[i]
        k = length_fn(p) if length_fn else 1.0
        d = flow(p, n)
        d = (d - n * d.dot(n)).normalized()
        jit = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.25
        d = (d + jit - n * jit.dot(n)).normalized()
        L = length * k * rng.uniform(0.8, 1.2)
        W = width * k * rng.uniform(0.8, 1.2)
        locks.append((p.copy(), n.copy(), d, d.cross(n).normalized(), L, W,
                      amp * k * rng.uniform(0.75, 1.25), rng.uniform(-1, 1)))
    kd = _kd([l[0] for l in locks])
    reach = length * 1.3 * (max(length_fn(v) for v in verts[::50]) if length_fn else 1.0)
    new_verts, cols = [], []
    for i, (p, n) in enumerate(zip(verts, normals)):
        w = mask(p, n) if mask else 1.0
        best_h, best = 0.0, None
        if w > 0:
            for (c, j, dist) in kd.find_range(p, reach):
                cp, cn, d, sd, L, W, A, rv = locks[j]
                rel = p - cp
                along = rel.dot(d)
                t = (along + 0.25 * L) / L
                if t <= 0.0 or t >= 1.0:
                    continue
                if rel.dot(cn) < -0.08 or n.dot(cn) < 0.2:
                    continue
                lat = rel.dot(sd)
                hw = W * (1.0 - t) ** 0.8 * (0.55 + 0.45 * min(1.0, t * 3.5))
                if abs(lat) >= hw:
                    continue
                q = lat / hw
                h = A * (0.25 + 0.75 * t ** 0.9) * (1.0 - q * q) ** 0.7
                h *= 1.0 - groove * (0.5 + 0.5 * math.cos(q * math.pi * 3.0)) * (1 - q * q)
                if h > best_h:
                    best_h, best = h, (t, rv, q)
        h = best_h * w
        new_verts.append(p + n * (h - base_sink * w))
        h01 = h / (amp + 1e-9)
        if best is None:
            t, rv = 0.0, 0.0
        else:
            t, rv, _ = best
        tt = min(1.0, (0.35 * t + 0.65 * min(1.0, h01)))
        if mid_col is not None:
            c = mix(root_col, mid_col, tt * 2) if tt < 0.5 else mix(mid_col, tip_col, tt * 2 - 1)
        else:
            c = mix(root_col, tip_col, tt)
        c = scale_c(c, 1.0 + rv * var)
        if col_fn:
            c = col_fn(p, n, tt, h01, c)
        cols.append(c)
    me = part.obj.data
    for i, v in enumerate(new_verts):
        me.vertices[i].co = v
    me.update()
    set_vcols(part, cols)
    return part


# ---------------------------------------------------------------------------------------
# Lightning
# ---------------------------------------------------------------------------------------
def _jag(a, b, rng, jag, depth):
    pts = [V(a), V(b)]
    for _ in range(depth):
        new = [pts[0]]
        for i in range(len(pts) - 1):
            p, q = pts[i], pts[i + 1]
            d = q - p
            L = d.length
            perp = d.cross(V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))))
            if perp.length < 1e-6:
                perp = d.orthogonal()
            perp.normalize()
            m = p.lerp(q, 0.5 + rng.uniform(-0.15, 0.15)) + perp * L * jag * rng.uniform(0.3, 1.0)
            new += [m, q]
        pts = new
    return pts


def bolt(start, end, seed=0, jag=0.28, depth=4, r=0.006, branches=3, branch_len=0.45,
         color=hexc("#a8d4ff"), glow=True, sub_branches=1, seg=6):
    """Jagged glowing lightning from start to end with random side branches. -> [Part]."""
    rng = random.Random(seed)
    parts = []

    def make(a, b, rad, nb, level):
        pts = _jag(a, b, rng, jag, depth if level == 0 else max(2, depth - 1))
        n = len(pts)
        radii = [rad * (1.0 - 0.6 * i / (n - 1)) for i in range(n)]
        parts.append(tube(pts, radii, seg=seg, color=color, glow=glow, name="bolt"))
        for _ in range(nb):
            k = rng.randint(1, n - 2)
            p0 = pts[k]
            main = (V(b) - V(a))
            dev = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            dirv = (main.normalized() + dev * 0.9).normalized()
            L = main.length * branch_len * rng.uniform(0.5, 1.0)
            make(p0, p0 + dirv * L, rad * 0.6, sub_branches if level == 0 else 0, level + 1)
    make(start, end, r, branches, 0)
    return parts


# ---------------------------------------------------------------------------------------
# Small anatomy helpers
# ---------------------------------------------------------------------------------------
def eye(center, look=(0, -1, 0), r=0.02, sclera=hexc("#f2efe6"), iris=hexc("#5a3a1e"),
        pupil=hexc("#24262b"), iris_frac=0.62, glow_iris=False, highlight=True, pupil_frac=0.5,
        iris_flat=0.45):
    """Stylised eyeball: white sphere + iris cap + pupil + tiny highlight. -> [Part]."""
    from .core import sphere
    look = V(look).normalized()
    c = V(center)
    parts = [sphere(r, seg=14, rings=9, color=sclera, name="eyeball").at(c)]
    ir = sphere(r * iris_frac, seg=12, rings=7, color=iris, glow=glow_iris, sz=iris_flat, name="iris")
    place(ir, c + look * r * 0.9, fwd=(0, 0, 1) if abs(look.z) < 0.9 else (1, 0, 0), up=look)
    parts.append(ir)
    iris_front = r * 0.9 + r * iris_frac * iris_flat
    pu = sphere(r * iris_frac * pupil_frac, seg=10, rings=5, color=pupil, sz=0.35, name="pupil")
    place(pu, c + look * (iris_front - r * iris_frac * pupil_frac * 0.2), fwd=(0, 0, 1) if abs(look.z) < 0.9 else (1, 0, 0), up=look)
    parts.append(pu)
    if highlight:
        side = look.cross(V((0, 0, 1)))
        if side.length < 1e-3:
            side = V((1, 0, 0))
        hp = c + (look * 0.92 + V((0, 0, 0.32)) - side.normalized() * 0.28).normalized() * (iris_front + r * 0.02)
        parts.append(sphere(r * 0.16, seg=6, rings=4, color=(1, 1, 1), name="hilite").at(hp))
    return parts


def finger(points, r0, r1, color, seg=8, name="finger"):
    """Tapered finger tube through points (knuckle chain)."""
    n = len(points)
    radii = [r0 + (r1 - r0) * i / (n - 1) for i in range(n)]
    return tube(points, radii, seg=seg, color=color, name=name)


def frame_pts(origin, x, y, z, pts):
    """Map local (a, b, c) points into a frame (origin + a*x + b*y + c*z)."""
    o = V(origin)
    x, y, z = V(x), V(y), V(z)
    return [o + x * p[0] + y * p[1] + z * p[2] for p in pts]


def weld(part, dist=1e-4):
    """Merge coincident vertices of a part's base mesh (e.g. parametric surface poles)."""
    import bmesh
    me = part.obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=dist)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return part


# ---------------------------------------------------------------------------------------
# Cage modelling: low-poly cages + edge creases + Subsurf (+ Solidify for cloth panels)
# (core.py may grow its own loft()/crease(); these are self-contained equivalents.)
# ---------------------------------------------------------------------------------------
def set_crease(part, pairs, value=1.0):
    """Crease base-mesh edges given as vertex-index pairs (Subsurf honours 'crease_edge')."""
    me = part.obj.data
    lut = {frozenset(e.vertices): e.index for e in me.edges}
    a = me.attributes.get("crease_edge")
    if a is None:
        a = me.attributes.new("crease_edge", "FLOAT", "EDGE")
    vals = [0.0] * len(me.edges)
    a.data.foreach_get("value", vals)
    for (i, j) in pairs:
        k = lut.get(frozenset((i, j)))
        if k is not None:
            vals[k] = value
    a.data.foreach_set("value", vals)
    me.update()
    return part


def add_mods(part, subsurf=2, solidify=0.0, offset=0.0, rim_crease=1.0, even=True):
    """Append Solidify (cloth thickness, creased rims -> crisp hems) then Subsurf."""
    ob = part.obj
    if solidify:
        m = ob.modifiers.new("Solid", "SOLIDIFY")
        m.thickness = solidify
        m.offset = offset
        m.use_even_offset = even
        m.edge_crease_rim = rim_crease
        m.use_rim = True
    if subsurf:
        m = ob.modifiers.new("Sub", "SUBSURF")
        m.levels = m.render_levels = subsurf
        if hasattr(m, "use_creases"):
            m.use_creases = True
        if hasattr(m, "boundary_smooth"):
            m.boundary_smooth = "PRESERVE_CORNERS"
    return part


def cage(verts, faces, color=(0.8, 0.8, 0.8), creases=(), crease=1.0, subsurf=2, solidify=0.0,
         offset=0.0, name="cage", glow=False, auto_orient=True):
    """Low-poly cage mesh -> Part with creased edges, optional Solidify, Subsurf."""
    verts = [V(v) for v in verts]
    faces = [list(f) for f in faces]
    if auto_orient:
        # closed meshes: make normals point outward (positive signed volume)
        vol = 0.0
        for f in faces:
            for k in range(1, len(f) - 1):
                vol += verts[f[0]].dot(verts[f[k]].cross(verts[f[k + 1]]))
        edges = {}
        for f in faces:
            for k in range(len(f)):
                e = frozenset((f[k], f[(k + 1) % len(f)]))
                edges[e] = edges.get(e, 0) + 1
        closed = all(c == 2 for c in edges.values())
        if closed and vol < 0:
            faces = [f[::-1] for f in faces]
    p = from_data(name, verts, faces, color, glow)
    if creases:
        set_crease(p, creases, crease)
    add_mods(p, subsurf=subsurf, solidify=solidify, offset=offset)
    return p


def loft(rings, closed=True, cap0=False, cap1=False, color=(0.8, 0.8, 0.8), subsurf=2,
         crease_rings=(), crease_cols=(), crease=1.0, solidify=0.0, offset=0.0, flip=False,
         name="loft", glow=False, extra_creases=()):
    """Skin a list of rings (each a list of points, same count) into a quad cage.
    closed: rings wrap around. cap0/cap1: n-gon caps on the first/last ring.
    crease_rings: ring indices whose loop edges are creased; crease_cols: column indices whose
    lengthwise edges are creased. Returns a Part with Subsurf (and Solidify for sheets)."""
    m = len(rings)
    n = len(rings[0])
    verts = [V(p) for r in rings for p in r]
    faces = []
    cols = n if closed else n - 1
    for i in range(m - 1):
        for j in range(cols):
            j2 = (j + 1) % n
            faces.append([i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j])
    if cap0:
        faces.append(list(range(n))[::-1])
    if cap1:
        faces.append([(m - 1) * n + j for j in range(n)])
    if flip:
        faces = [f[::-1] for f in faces]
    pairs = list(extra_creases)
    for i in crease_rings:
        for j in range(cols):
            pairs.append((i * n + j, i * n + (j + 1) % n))
    for j in crease_cols:
        for i in range(m - 1):
            pairs.append((i * n + j, (i + 1) * n + j))
    return cage(verts, faces, color=color, creases=pairs, crease=crease, subsurf=subsurf,
                solidify=solidify, offset=offset, name=name, glow=glow, auto_orient=not flip)


def superellipse_ring(cx, cy, z, w, d_front, d_back, n=16, power=2.6, front=-1):
    """Ring of n points (starting at the front, going counter-clockwise seen from above).
    w: half width (x), d_front/d_back: half depth toward -Y / +Y. power>2 gives boxier,
    more planar forms."""
    pts = []
    e = 2.0 / power
    for j in range(n):
        th = 2 * math.pi * j / n
        s, c = math.sin(th), math.cos(th)
        x = w * math.copysign(abs(s) ** e, s)
        dy = (d_front if c > 0 else d_back) * math.copysign(abs(c) ** e, c)
        pts.append(V((cx + x, cy - dy, z)))
    return pts


def bisect_shell(radius, center, keep_normal, offset=0.0, seg=24, rings=16, color=(0.8, 0.8, 0.8),
                 thickness=0.004, subsurf=2, name="shell", scale=(1, 1, 1)):
    """Part of a sphere kept on the +keep_normal side of a plane (offset from the centre along the
    normal), as a thick creased-rim shell — eyelids, caps, visors."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=radius)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    nrm = V(keep_normal).normalized()
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=nrm * offset, plane_no=nrm, clear_inner=True)
    bmesh.ops.translate(bm, vec=V(center), verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    p = Part(ob, color)
    add_mods(p, subsurf=subsurf, solidify=thickness, offset=-1.0)
    return p


def groove(p, a, b, width, depth):
    """Depth of a crease groove at p along segment a-b (gaussian profile). Helper for sculpt fns."""
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / (ab.length_squared + 1e-12)))
    d = (p - (a + ab * t)).length
    taper = math.sin(math.pi * (0.08 + 0.84 * t)) ** 0.5
    return -depth * taper * math.exp(-(d / width) ** 2)


def polyline_groove(p, pts, width, depth, taper=True):
    """Gaussian crease groove along a polyline (tapered at both ends). Returns a negative depth."""
    pts = [V(q) for q in pts]
    lens = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    total = sum(lens) + 1e-12
    best_d, best_t = 1e9, 0.0
    acc = 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / (ab.length_squared + 1e-12)))
        d = (p - (a + ab * t)).length
        if d < best_d:
            best_d, best_t = d, (acc + t * lens[i]) / total
        acc += lens[i]
    k = math.sin(math.pi * (0.05 + 0.9 * best_t)) ** 0.6 if taper else 1.0
    return -depth * k * math.exp(-(best_d / width) ** 2)


def path_rings(points, radii, seg=10, flat=(1.0, 1.0), shape=None, up=(0, 0, 1)):
    """Rings swept along a polyline (parallel-transport frames) for loft().
    radii: float or per-point list. shape(i, j, angle) -> radial multiplier (angular cuffs etc.)."""
    pts = [V(p) for p in points]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(pts)
    rings = []
    prev = None
    upv = V(up)
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()).normalized()
        if prev is None:
            ref = upv if abs(t.dot(upv)) < 0.95 else V((1, 0, 0))
            side = t.cross(ref).normalized()
        else:
            side = (prev - t * prev.dot(t)).normalized()
        prev = side
        other = t.cross(side).normalized()
        ring = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            k = shape(i, j, a) if shape else 1.0
            ring.append(p + (side * math.cos(a) * flat[0] + other * math.sin(a) * flat[1]) * radii[i] * k)
        rings.append(ring)
    return rings
