"""Chewbacca from the user's rigged GLB (A-pose, bandolier and satchel, no bowcaster): arms brought down into a
loose Wookiee stance, with action poses for a brawl — rearing up with both arms raised in a roar, then a
two-fisted hammer blow.

  blender -b --factory-startup -P blender/rigged/chewbacca.py -- assets/vendor/chewie-glb/chewbacca_posed.glb [--preview PREFIX]
then
  blender -b --factory-startup -P blender/import_figure.py -- assets/vendor/chewie-glb/chewbacca_posed.glb --id chewbacca ...
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from biped import Biped  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("assets/vendor/chewie-glb/chewbacca_posed.glb")
PREVIEW = argv[argv.index("--preview") + 1] if "--preview" in argv else None

b = Biped.load("assets/vendor/chewie-glb/chewbacca.glb")


def mirror(d):
    return (-d[0], d[1], d[2])


def arms(upper, fore):   # given for his left arm (+X); the right mirrors it
    b.arm("L", upper, fore)
    b.arm("R", mirror(upper), mirror(fore))


arms((0.24, -0.06, -0.97), (0.10, -0.38, -0.92))   # big arms hanging loose, elbows soft


def windup(r):
    b.turn("Spine1", (1, 0, 0), -6)
    arms((0.62, 0.05, 0.78), (0.30, -0.20, 0.93))   # rears up, both arms raised - the roar


def strike(r):
    b.turn("Spine1", (1, 0, 0), 8)
    arms((0.10, -0.90, -0.42), (-0.12, -0.70, -0.70))   # both fists hammered down in front


KEEP = ["Object_91"]
COLOURS = {"chewbacca_mat": None}
b.export(KEEP, COLOURS, OUT, preview=PREVIEW, poses={"windup": windup, "strike": strike})
