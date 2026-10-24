from holo.core import *
META = {"id": "_test", "name": "Test", "side": "neutral", "kind": "character", "piece": "p", "face_z": 0.88}
def build():
    # creased loft: a boxy torso with crisp hem + vertical seams, and a flared cloth panel
    rings = []
    for z, w, d in ((0.45, 0.30, 0.18), (0.5, 0.28, 0.17), (0.62, 0.34, 0.2), (0.72, 0.4, 0.22), (0.78, 0.3, 0.18)):
        rings.append(ring((0, 0, z), superellipse(w, d, n=3.2, seg=12, flat_front=0.3)))
    torso = loft(rings, color=hexc('#3a2f28'), crease_rings=(0,), crease_seams=(3, 9), crease=0.9, subsurf=2)
    panel = surface(lambda u, v: (-0.16 + 0.32 * u, -0.1 - 0.02 * math.sin(u * 3.14), 0.47 - 0.2 * v - 0.06 * abs(u - 0.5)), 6, 3)
    solidify(panel, 0.02); subsurf(panel, 2); panel.paint(hexc('#2a221d'))
    head = sphere(0.09, color=hexc('#d9a988')).at(0, 0, 0.88)
    return [torso, panel, head]
