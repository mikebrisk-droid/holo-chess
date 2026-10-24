"""Darth Maul from the user's rigged DARTH MAUL pack, posed like the Disney Infinity figure.

  blender -b -Y "assets/vendor/maul-src/DARTH MAUL/FIGHTER.blend" -P blender/rigged/maul.py -- assets/vendor/maul/maul_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/maul/maul_posed.glb --id maul --name "Darth Maul" --side dark --piece b
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arp import Rig  # noqa: E402
from mathutils import Vector as V  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/maul/maul_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

r = Rig(texture_dir=os.path.abspath("assets/vendor/maul-src/DARTH MAUL"))
r.reset()

# vinyl-figure proportions
r.scale("c_spine_01.x", 1.10)
r.scale("c_head.x", 1.08)
for s in "lr":
    r.scale(f"c_thigh_fk.{s}", (1.06, 0.93, 1.06))
    r.scale(f"c_leg_fk.{s}", (1.05, 0.95, 1.05))

# figure faces -Y; its LEFT is +X. Low, wide combat crouch, leaning in, torso turned to his right.
r.aim("c_spine_01.x", (-0.10, -0.26, 1.0))
r.aim("c_neck.x", (-0.02, -0.22, 1.0))
r.aim("c_head.x", (0.06, -0.40, 1.0))
r.aim("c_thigh_fk.r", (-0.55, -0.58, -0.60))
r.aim("c_leg_fk.r", (-0.20, 0.30, -0.93))
r.aim("c_foot_fk.r", (-0.30, -1.0, -0.06))
r.aim("c_thigh_fk.l", (0.62, -0.30, -0.73))
r.aim("c_leg_fk.l", (0.26, 0.38, -0.89))
r.aim("c_foot_fk.l", (0.40, -1.0, -0.06))
# right hand low and behind the right hip holding the saberstaff; left hand raised in front, clawed
r.aim("c_arm_fk.r", (-0.45, 0.30, -0.84))
r.aim("c_forearm_fk.r", (-0.25, 0.55, -0.80))
r.aim("c_hand_fk.r", (-0.10, 0.75, -0.65))
r.aim("c_arm_fk.l", (0.50, -0.45, -0.74))
r.aim("c_forearm_fk.l", (-0.38, -0.82, 0.42))
r.aim("c_hand_fk.l", (-0.30, -0.55, 0.78), roll=25)
r.scale("c_hand_fk.l", 1.4)
r.scale("c_hand_fk.r", 1.3)
r.fist("r")
r.claw("l", 1.0, 1.2)

# saberstaff: hilt in the right fist, diagonal behind the body from lower-right up to upper-left
r.hold(["WEAPON", "WEPON polySurface8", "WEPON polySurface8.001"], "fist:r", direction=(-0.58, 0.40, 0.71),
       hilt="WEAPON", blades=["WEPON polySurface8", "WEPON polySurface8.001"], floor_obj="BELT.002", floor_margin=0.25)

# --- battle poses (morph targets). Maul fights Juyo with the saberstaff: whirling it overhead, sweeping it
# across his body, then driving the lower blade at the foe while the game spins him through the attack.
# Units: ~15.7 tall, shoulders z ~12, reach ~5. The staff is symmetric, so each aim keeps whichever end
# is closest to the previous pose (blade turns stay small and the morph blend doesn't shrink it).
STAFF = ["WEAPON", "WEPON polySurface8", "WEPON polySurface8.001"]
_last = [V((-0.58, 0.40, 0.71))]


def staff(wrist, direction, pole=(-1, 0.4, -0.2)):
    d = V(direction).normalized()
    if d.dot(_last[0]) < 0:
        d = -d
    r.ik("c_arm_fk.r", "c_forearm_fk.r", "c_hand_fk.r", V(wrist), pole=pole)
    r.hold(STAFF, "fist:r", direction=d, hilt="WEAPON", blades=STAFF[1:])
    _last[0] = d


def windup(r_):
    _last[0] = V((-0.58, 0.40, 0.71))
    staff((-1.0, -1.0, 16.0), (1.0, 0.15, 0.05))       # staff whirled up level above his horns


def swing(r_):
    _last[0] = V((-1.0, -0.15, -0.05))
    staff((-1.0, -3.0, 10.5), (0.7, 0.7, 0.0))         # swept across in front at chest height


def strike(r_):
    _last[0] = V((-0.7, -0.7, 0.0))
    staff((-1.2, -3.5, 9.0), (0.10, -0.75, -0.65), pole=(-1, 0, -0.4))   # lower blade driven at the foe


KEEP = ["BELT", "BELT.002", "DRESS DARTH_MAUL", "EYE2", "EYE2.001", "HORNES", "WEAPON",
        "WEPON polySurface8", "WEPON polySurface8.001"]
COLOURS = {
    "CLOTH.001": None,               # robes / boots / horns: keep texture1
    "HEAD": None,                    # tattooed face: keep texture0
    "aiStandardSurface6SG": None,    # eyes
    "aiStandardSurface4SG": "#a7abb3",   # saberstaff hilt
    "aiStandardSurface7SG": "glow:#ff0a08",  # blades
}
r.export(KEEP, COLOURS, OUT, tex_gain={"texture1.PNG": 1.8, "texture0.PNG": 1.6}, preview=PREVIEW,
         poses={"windup": windup, "swing": swing, "strike": strike})
