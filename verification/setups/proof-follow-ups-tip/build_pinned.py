"""Run the numeric tests of the existing setup on the commit the pin job actually locked."""
import json
import runpy
from pathlib import Path

here = Path(__file__).resolve().parent
lock = json.loads((here / "input-lock.json").read_bytes())
pin, = [entry for entry in lock["entries"] if entry["kind"] == "revision"]
if pin["commit"] != "89da16dd1a3eaab702d911b10a949aecac8d78ed":
    raise ValueError("wrong December 13 tip")
setup = runpy.run_path(str(here.parent / "proof-follow-ups" / "step.py"))
setup["jackson_tip"].__globals__["JACKSON_TIP"] = pin["commit"]
raise SystemExit(setup["main"](["step.py", "jackson-2x", "tip"]))
