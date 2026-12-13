"""Run the existing numeric setup on the successor pin without rewriting the dated request."""
from pathlib import Path
import json
import importlib.util
import sys

root = Path(__file__).resolve().parent
request = json.loads((root / "request.json").read_bytes())
spec = importlib.util.spec_from_file_location("numeric_setup", root.parent / "proof-follow-ups" / "step.py")
step = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = step
spec.loader.exec_module(step)
step.JACKSON_TIP = request["cases"][0]["revisions"]["tip"]
raise SystemExit(step.main(["step.py", "jackson-2x", "tip"]))
