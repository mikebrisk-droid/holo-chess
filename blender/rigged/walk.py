"""
Author a walk cycle on a figure's own skeleton (see skeleton.py), from its gait in blender/gaits.json (exported from
src/game/gaits.js by tools/export-gaits.mjs).

The cycle is two steps, on the spot: the left foot swings through the first, the right through the second. Its
phase is the distance walked (the game advances it by how far the figure has gone, so feet don't slide), so the
planted foot slides back under the hips at an even speed. Legs are solved with two-bone IK onto their feet; a foot
out of reach rises onto its toes behind or its heel in front. The hips bob, drop and turn with the swinging leg,
the torso counter-turns, the free arms swing against the legs, and cape or skirt chains follow their thighs.

    from walk import author_walk
    info = author_walk(armature, gait, height)   # -> {"stride": ..., "frames": ...} or None if no legs found
The figure faces -Y with its left at +X and stands on z = 0, `height` tall.
"""
import bpy, math, re
from mathutils import Vector, Matrix, Quaternion

V = Vector
FWD, LEFT, UP = V((0, -1, 0)), V((1, 0, 0)), V((0, 0, 1))
FRAMES = 24  # per cycle (two steps)


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def tokens(name):
    n = re.sub(r"_\d+$", "", name)                       # importer suffixes: "Bip001 L Thigh_6"
    n = re.sub(r"([a-z])([A-Z])", r"\1 \2", n)            # camelCase: "LeftUpLeg"
    return [t for t in re.split(r"[^A-Za-z0-9]+", n.lower()) if t]


def side_of(t):
    if "l" in t or "left" in t:
        return "L"
    if "r" in t or "right" in t:
        return "R"
    return None


ROLE = {
    "thigh": lambda t: "thigh" in t or "upleg" in t or ("up" in t and "leg" in t) or ("upper" in t and "leg" in t),
    "foot": lambda t: "foot" in t or "ankle" in t,
    "upperarm": lambda t: "upperarm" in t or ("upper" in t and "arm" in t) or ("arm" in t and not {"fore", "lower", "forearm"} & set(t)),
    "forearm": lambda t: "forearm" in t or ("fore" in t and "arm" in t) or ("lower" in t and "arm" in t) or "elbow" in t,
    "hand": lambda t: "hand" in t or "wrist" in t,
}
SKIP = {"twist", "roll", "ik", "pole", "target", "finger", "thumb", "index", "middle", "ring", "pinky", "palm", "cape",
        "skirt", "cloth", "helper", "ctrl", "control", "controller", "mch", "org", "prop", "weapon", "segment",
        "compensation", "piston", "cover", "detail"}


def find_bones(arm, height=1.0, weighted=None):
    """The skeleton's hips, spine, neck, head and per-side leg and arm chains. Feet and hands are found by name; each
    leg is the chain from its foot up to where the legs meet (the thigh: the bone named so, else the chain's top; the
    knee: the bone that starts nearest half way down); arms likewise, by name or by the joints above the hand. Only
    bones that move skin (`weighted`, or bones above them) count."""
    bones = arm.data.bones
    tok = {b.name: tokens(b.name) for b in bones}
    live = set(weighted) if weighted else None
    carries = lambda b: live is None or b.name in live or any(c.name in live for c in b.children_recursive)
    ok = lambda b: not (SKIP & set(tok[b.name])) and carries(b)
    usable = [b for b in bones if ok(b)]

    def named(pred, side=None, under=None):
        for b in usable:
            t = tok[b.name]
            if pred(t) and (side is None or side_of(t) == side) and (under is None or under in b.parent_recursive):
                return b
        return None
    out = {}
    for s in ("L", "R"):
        out["foot" + s] = named(ROLE["foot"], side=s)
    if not (out["footL"] and out["footR"]):
        return None
    up = {s: list(out["foot" + s].parent_recursive) for s in ("L", "R")}
    common = next((b for b in up["L"] if b in up["R"]), None)
    for s in ("L", "R"):
        chain = []
        for b in up[s]:
            if b == common:
                break
            chain.append(b)
        chain.reverse()                                  # hip first
        chain = [b for b in chain if not (SKIP & set(tok[b.name]))] or chain
        if len(chain) < 2:
            return None
        th = next((b for b in chain if ROLE["thigh"](tok[b.name])), chain[0])
        below = chain[chain.index(th) + 1:] or chain[1:]
        kz = (th.head_local.z + out["foot" + s].head_local.z) / 2
        out["thigh" + s], out["calf" + s] = th, min(below, key=lambda b: abs(b.head_local.z - kz))
    for s in ("L", "R"):
        ua = named(lambda t: ROLE["upperarm"](t) and not ROLE["hand"](t), side=s)
        fa = ua and named(ROLE["forearm"], under=ua, side=s)
        if not fa:
            # by the joints above the hand: the next two that sit apart from it
            hand = named(lambda t: ROLE["hand"](t), side=s)
            ua = fa = None
            if hand:
                gapped = [b for b in hand.parent_recursive if (b.head_local - hand.head_local).length > 0.06 * height]
                fa = gapped[0] if gapped else None
                ua = next((b for b in fa.parent_recursive if (b.head_local - fa.head_local).length > 0.06 * height), None) if fa else None
        out["upperarm" + s], out["forearm" + s] = ua, fa
    # hips: where the legs meet, or the highest bone above that still at the pelvis (a biped's thighs can hang off its
    # spine, under a pelvis bone that carries the waist); never a root down on the ground
    hips = common
    while hips and hips.parent and hips.parent.head_local.z > 0.25 * height:
        hips = hips.parent
    out["hips"] = hips
    plain = lambda w: next((b for b in usable if w in tok[b.name] and side_of(tok[b.name]) is None), None)
    out["neck"], out["head"] = plain("neck"), plain("head")
    # spine: from the hips up toward the neck (or the arms); bones the legs hang from belong to the hips
    top = out["neck"] or (out["upperarmL"] and out["upperarmL"].parent)
    legs_from = set(out["thighL"].parent_recursive) | set(out["thighR"].parent_recursive)
    chain = []
    if top and hips:
        b = top
        while b and b != hips and b not in legs_from:
            chain.append(b)
            b = b.parent
        chain.reverse()
    out["spine"] = chain[0] if chain else None
    out["chest"] = chain[-1] if chain else None
    return out if hips else None


def chains_below(arm, hips_z, roots_under):
    """Cape / skirt / coat chains: bones named so, whose chain hangs below the hips; their topmost bones."""
    cloth = [b for b in arm.data.bones if {"cape", "skirt", "cloth", "coat", "robe", "dress", "tail"} & set(tokens(b.name))]
    roots = [b for b in cloth if not (b.parent and b.parent in cloth)]
    out = []
    for r in roots:
        low = min([(c.tail_local.z) for c in [r] + list(r.children_recursive)])
        if low < hips_z and any(u in r.parent_recursive for u in roots_under):
            out.append(r)
    return out


def rot_about(point, R):
    return Matrix.Translation(point) @ R.to_4x4() @ Matrix.Translation(-point)


def author_walk(arm, gait, height=1.0, frames=FRAMES, weighted=None):
    B = find_bones(arm, height, weighted)
    if not B:
        print("[walk] no legs found: no walk cycle")
        return None
    g = gait
    h = height
    rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
    head = lambda b: rest[b.name].translation.copy()
    hipC = head(B["hips"])
    # leg geometry at rest (armature space = world: the skeleton sits at the origin)
    legs = {}
    for s in ("L", "R"):
        H, K, A = head(B["thigh" + s]), head(B["calf" + s]), head(B["foot" + s])
        lt, ls = (K - H).length, (A - K).length
        bend = (K - H) - (A - H).normalized() * (K - H).dot((A - H).normalized())
        pole = bend.normalized() if bend.length > 0.02 * (lt + ls) else FWD.copy()
        if pole.dot(FWD) < 0:
            pole = FWD.copy()   # knees bend forward
        legs[s] = dict(H=H, K=K, A=A, lt=lt, ls=ls, pole=pole)
    leg = min(legs["L"]["lt"] + legs["L"]["ls"], legs["R"]["lt"] + legs["R"]["ls"])
    s_len = min(g["stride"] * h, 0.8 * leg)   # body advance per step
    cloth = chains_below(arm, hipC.z, [B["hips"]] + ([B["spine"]] if B["spine"] else []))
    swing = g.get("swing", [0.3, 0.3])
    pb = arm.pose.bones
    for p in pb:
        p.rotation_mode = "QUATERNION"
    act = bpy.data.actions.new("walk")
    arm.animation_data_create()
    arm.animation_data.action = act
    keyed = [B[k] for k in B if B[k] is not None and k not in ("chest",)] + cloth
    names = []
    for b in keyed:
        if b.name not in names:
            names.append(b.name)

    def upd():
        bpy.context.view_layer.update()

    for f in range(frames + 1):
        phase = f / frames
        tau = 2 * phase
        i = min(1, int(tau))
        u = tau - i
        lead = 1                                   # the left foot swings first
        wave = math.sin(math.pi * tau) * lead      # + over the right foot while the left swings
        reach = math.sin(math.pi * (tau - 0.5)) * lead   # + as the left foot lands in front
        for p in pb:
            p.location = (0, 0, 0)
            p.rotation_quaternion = (1, 0, 0, 0)
            p.scale = (1, 1, 1)
        upd()
        # hips: bob, slide over the standing foot, drop and turn with the swinging leg
        body = LEFT * (-wave * g["shift"] * h) + UP * (g["bob"] * h * math.sin(math.pi * u) ** 2 - g["crouch"] * h)
        Rp = Matrix.Rotation(-reach * g["hipTwist"], 3, UP) @ Matrix.Rotation(-wave * g["hipDrop"], 3, FWD)
        pb[B["hips"].name].matrix = Matrix.Translation(body) @ rot_about(hipC, Rp) @ rest[B["hips"].name]
        upd()
        # torso: counter-turn, sway over the standing foot, lean
        if B["spine"]:
            sp = pb[B["spine"].name]
            c = sp.head.copy()
            Rt = (Matrix.Rotation(reach * (g["twist"] + g["hipTwist"]), 3, UP)
                  @ Matrix.Rotation(wave * (g["sway"] + g["hipDrop"]), 3, FWD)
                  @ Matrix.Rotation(g["lean"], 3, LEFT))
            sp.matrix = rot_about(c, Rt) @ sp.matrix
            upd()
        # legs: plant the standing foot, swing the other, solve knees
        for s in ("L", "R"):
            Lg = legs[s]
            swinging = (i == 0) == (s == "L")
            if swinging:
                rel = s_len * (-0.5 + 2 * smooth(u) - u)
                lift = g["lift"] * h * math.sin(math.pi * u ** 0.7)
                toe = 0.3 * math.sin(math.pi * u)
            else:
                rel = s_len * (0.5 - u)
                lift, toe = 0.0, 0.0
            Hn = pb[B["thigh" + s].name].head.copy()
            At = Lg["A"] + FWD * rel + UP * lift
            d = At - Hn
            reachL = (Lg["lt"] + Lg["ls"]) * 0.995
            if d.length > reachL:
                # out of reach: up onto the toes (behind) or the heel (in front)
                along = d.dot(FWD)
                side = d - FWD * along - UP * d.dot(UP)
                along = max(-0.97 * reachL, min(0.97 * reachL, along))
                vert = -math.sqrt(max(0.0, reachL * reachL - along * along - side.length_squared))
                lifted = (Hn.z + vert) - At.z
                toe += math.asin(min(0.85, lifted / (0.12 * h))) if along < 0 else -min(0.4, lifted / (0.06 * h))
                At = Hn + FWD * along + side + UP * vert
                d = At - Hn
            D = min(d.length, (Lg["lt"] + Lg["ls"]) * 0.999)
            dn = d.normalized()
            a = (Lg["lt"] ** 2 - Lg["ls"] ** 2 + D * D) / (2 * D)
            hk = math.sqrt(max(0.0, Lg["lt"] ** 2 - a * a))
            pole = Lg["pole"] - dn * Lg["pole"].dot(dn)
            pole = pole.normalized() if pole.length > 1e-6 else FWD.copy()
            Kn = Hn + dn * a + pole * hk
            Rt = (Lg["K"] - Lg["H"]).rotation_difference(Kn - Hn)
            th = B["thigh" + s].name
            pb[th].matrix = Matrix.Translation(Hn) @ Rt.to_matrix().to_4x4() @ Matrix.Translation(-Lg["H"]) @ rest[th]
            upd()
            Rc = (Rt @ (Lg["A"] - Lg["K"])).rotation_difference(At - Kn) @ Rt
            ca = B["calf" + s].name
            pb[ca].matrix = Matrix.Translation(Kn) @ Rc.to_matrix().to_4x4() @ Matrix.Translation(-Lg["K"]) @ rest[ca]
            upd()
            fo = B["foot" + s].name
            Rf = Matrix.Rotation(toe, 3, LEFT)    # sole flat, then toes down (+) / up (-)
            pb[fo].matrix = Matrix.Translation(At) @ Rf.to_4x4() @ Matrix.Translation(-Lg["A"]) @ rest[fo]
            upd()
            fwd_angle = lambda d: math.atan2(d.dot(FWD), -d.dot(UP))   # the thigh's swing, + forward
            Lg["pitch"] = fwd_angle(Kn - Hn) - fwd_angle(Lg["K"] - Lg["H"])
        # arms swing against the legs; a forward swing bends the elbow a little
        for s, amp in (("L", swing[0]), ("R", swing[1])):
            ua, fa = B["upperarm" + s], B["forearm" + s]
            if not ua or not amp:
                continue
            ang = (-reach if s == "L" else reach) * amp    # + = forward
            p = pb[ua.name]
            p.matrix = rot_about(p.head.copy(), Matrix.Rotation(-ang, 3, LEFT)) @ p.matrix
            upd()
            if fa and ang > 0:
                q = pb[fa.name]
                q.matrix = rot_about(q.head.copy(), Matrix.Rotation(-0.6 * ang, 3, LEFT)) @ q.matrix
                upd()
        # the head bobs forward a little each step
        if B["head"] and g.get("headNod"):
            p = pb[B["head"].name]
            p.matrix = rot_about(p.head.copy(), Matrix.Rotation(g["headNod"] * math.sin(math.pi * u) ** 2, 3, LEFT)) @ p.matrix
            upd()
        # cape / skirt chains follow their thighs (the middle one, both)
        for c in cloth:
            x = rest[c.name].translation.x
            pitch = legs["L"]["pitch"] if x > 0.02 * h else legs["R"]["pitch"] if x < -0.02 * h else (legs["L"]["pitch"] + legs["R"]["pitch"]) / 2
            p = pb[c.name]
            p.matrix = rot_about(p.head.copy(), Matrix.Rotation(-0.6 * pitch, 3, LEFT)) @ p.matrix
            upd()
        for n in names:
            pb[n].keyframe_insert("location", frame=f + 1)
            pb[n].keyframe_insert("rotation_quaternion", frame=f + 1)
    for fc in act.fcurves if hasattr(act, "fcurves") else []:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, frames + 1
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_quaternion = (1, 0, 0, 0)
    found = {k: (v.name if v else None) for k, v in B.items()}
    print(f"[walk] cycle of {frames} frames, stride {s_len / h:.3f}, bones {found}, cloth {[c.name for c in cloth]}")
    return {"stride": round(s_len / h, 4), "frames": frames}
