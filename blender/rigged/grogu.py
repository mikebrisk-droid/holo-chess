"""Grogu ("the child with pendant") from the user's pack: drop the Funko base, thin the dense sculpt, bake colours.

  blender -b -Y "assets/vendor/grogu-src/the child with pendant/The child with pendant.blend" -P blender/rigged/grogu.py -- assets/vendor/grogu/grogu_posed.glb [--preview PREFIX]
"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/grogu/grogu_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

import bmesh


def strip_islands(o, min_faces=300):
    """Delete small disconnected pieces (hair strands / fuzz) that would wreck decimation."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    seen, kill = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, comp = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        if len(comp) < min_faces:
            kill.extend(comp)
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    print(f"[grogu] {o.name}: removed {len(kill)} faces of small islands -> {len(o.data.polygons)} faces")


r = Rig(None)
KEEP = []
for o in bpy.context.scene.objects:
    if o.type != "MESH" or not o.data.polygons or "funko base" in o.name.lower():
        continue
    if len(o.data.polygons) > 50000:
        strip_islands(o)
    n = len(o.data.polygons)
    if n > 12000:   # the sculpt is ~650k faces; bring each piece down to a game budget
        d = o.modifiers.new("Dec", "DECIMATE")
        d.ratio = max(0.02, 26000 / n) if "head" in o.name.lower() else max(0.02, 7000 / n)
    KEEP.append(o.name)
r.upd()
COLOURS = {"grogu jas.002": "#8d6b53", "grogu.002": "#93b878", "skin.002": "#7fae6c", "fur.003": "#b9b2a6",
           "eyes_w.003": "#fffdf3", "eyes_b.003": "#3d2a1a", "pupil.003": "#0d0d0e", "lens.003": "#111114",
           "grogu nagel.002": "#d8cfa8", "nail.003": "#5c7d5a", "oral.003": "#6c5858", "mythosour.002": "#c9ccd2",
           "Material.075": "#e7acc7", "Material.076": "#2a1d14",
           "BY Slot #9.002": "#2a1d14", "BY Slot #10.002": "#2a1d14", "BY Slot #11.002": "#2a1d14", "BY Slot #12.002": "#2a1d14"}
r.export(KEEP, COLOURS, OUT, default="#93b878", preview=PREVIEW)
