"""
Build Holochess models.

  blender -b --factory-startup -P blender/build.py -- [model_id ...] [--no-preview]

Each model lives in blender/models/<id>.py and defines:
  META = {"id": ..., "name": ..., "side": "light"|"dark"|"neutral", "kind": "character"|"monster"|"prop",
          "piece": "k"|"q"|"r"|"b"|"n"|"p", "scale_bias": 1.0}
  def build(): -> list[Part]
  FINALIZE = {...}   # optional kwargs for holo.finalize (budget, ao_dist, ...)
With no ids, every model is built.
"""
import sys, os, importlib, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import holo  # noqa
from holo import core

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
preview = "--no-preview" not in argv
ids = [a for a in argv if not a.startswith("--")]
if not ids:
    ids = sorted(f[:-3] for f in os.listdir(os.path.join(HERE, "models"))
                 if f.endswith(".py") and not f.startswith("_"))
failed = []
for mid in ids:
    try:
        core.reset()
        mod = importlib.import_module("models." + mid)
        importlib.reload(mod)
        parts = mod.build()
        kw = {"preview": preview}
        kw.update(getattr(mod, "FINALIZE", {}))
        if not preview:
            kw["preview"] = False
        core.finalize(parts, mod.META, **kw)
    except Exception:
        traceback.print_exc()
        failed.append(mid)
# regenerate the model index the game reads at startup
import json
index = []
for f in sorted(os.listdir(core.MODELS_DIR)):
    if f.endswith(".json") and f != "index.json" and not f.startswith("_"):
        try:
            with open(os.path.join(core.MODELS_DIR, f)) as fh:
                m = json.load(fh)
            if os.path.exists(os.path.join(core.MODELS_DIR, m["id"] + ".glb")):
                index.append(m)
        except Exception:
            pass
with open(os.path.join(core.MODELS_DIR, "index.json"), "w") as fh:
    json.dump(index, fh, indent=1)
print("[holo] built:", [i for i in ids if i not in failed], "failed:", failed)
