"""Luke Skywalker (A New Hope) -- white wrap tunic, blue lightsaber in a two-handed low ready stance."""
from holo.core import *
from holo import humanoid as H
from mathutils import Vector

META = {"id": "luke", "name": "Luke Skywalker", "side": "light", "kind": "character",
        "piece": "k", "scale_bias": 1.0}

TUNIC = hexc("#f0ede6")
PANTS = hexc("#d9ceb6")
BELT = hexc("#3b2a1e")
WRAPS = hexc("#b89a72")
BOOTS = hexc("#4e3322")
HAIR = hexc("#c29a5e")


def build():
    fig = H.Figure("hero")
    # saber: hilt centre, blade axis (forward / up / out to his right)
    d = Vector((-0.40, -0.55, 0.73)).normalized()
    base = Vector((-0.04, -0.17, 0.42))
    fig.pose(crouch=0.04, hip_yaw=-14, twist=10, lean=7, look_at=(-0.05, -1.0, 0.75),
             foot_r=(-0.11, -0.11), toe_r=12, foot_l=(0.12, 0.09), toe_l=38, knee_l=(0.5, -1, 0),
             hand_r=base + d * 0.024, grip_r=d, shape_r="fist", elbow_r=(-0.6, 0.6, -0.4),
             hand_l=base - d * 0.030, grip_l=d, shape_l="fist", elbow_l=(0.7, 0.4, -0.5),
             grip_radius=0.0125)
    parts = fig.body(skin=H.SKIN["fair"], shirt=TUNIC, pants=PANTS, boots=BOOTS, boot_height=0.17,
                     boot_style="wraps", wrap_color=WRAPS, sleeves="long", belt_dz=0.075)
    parts += fig.head(eyes="blue", brows=hexc("#8a6a42"))
    parts += fig.hair("swept", HAIR, part_side=1)
    # wrap tunic: left panel crossing over to the right side, short skirt below the belt
    edge = lambda h: 20 - 70 * H.smoothstep(0.27, 0.06, h)          # deg, neck -> right hip
    parts += H.torso_patch(fig, TUNIC, dz=(0.05, 0.275), theta=(edge, 120), off=0.005, thick=0.004, nu=14, nv=9)
    lap = [fig.torso.point(edge(h) + 2, h * fig.k, 0.008) for h in (0.272, 0.24, 0.2, 0.16, 0.12, 0.09)]
    parts.append(H.sausage(lap, [0.006, 0.0065, 0.0065, 0.006, 0.0055, 0.005], seg=8, res=2, color=TUNIC,
                           name="lapel", flat=(1.0, 0.6)))
    hem_z = (fig.pelvis.z - 0.045) / fig.k
    parts += H.robe(fig, TUNIC, top=0.072, bottom=hem_z, flare=0.58, folds=0.003, nfolds=7, shape=1.0, nv=4, nth=30,
                    fuller_back=0.05)
    parts += H.collar(fig, TUNIC, height=0.022, thick=0.006, flare=0.15, drop=0.012)
    parts += H.belt(fig, BELT, width=0.026, thick=0.008, buckle=hexc("#c0c3c8"), buckle_size=(0.03, 0.022),
                    pouches=[(-55, (0.011, 0.008, 0.014)), (55, (0.011, 0.008, 0.014)),
                             (-100, (0.008, 0.008, 0.016)), (150, (0.012, 0.008, 0.013))])
    parts += lightsaber(base, d, blade_len=0.44, blade_color="#58b4ff", hilt_len=0.105, r=0.0125)
    return parts
