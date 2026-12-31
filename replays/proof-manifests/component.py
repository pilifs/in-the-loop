"""Repeat the label substitution that produced an output outside its promised directory."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

code: Path  # the revision selected by replay.components
spec = spec_from_file_location("measurement_commands", code / "verification/measurement_commands.py")  # noqa: F821  The replay runner sets it.
commands = module_from_spec(spec)
spec.loader.exec_module(commands)
WATCH = [commands]
ROOT = Path(__file__).resolve().parents[2]
FIRST = "20261226-155039-ask-merged-months-a5-months-57ccda79"


def history():
    manifest = json.loads((ROOT / commands.AR / "months.manifest.json").read_bytes())
    original, = manifest["rows"]
    step, = original["override"]["steps"]
    job = json.loads((ROOT / "verification/jobs/2026/12/26" / (FIRST + ".json")).read_bytes())
    yield FIRST, {"command": step["run"], "previous": "months", "label": "merged"}, job["steps"][0]["run"]


def answer(given):
    return commands.relabel_table(**given)
