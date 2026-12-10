"""Legacy stream-arm interface for the shared kernel check, preserving its original trust profile."""
from pathlib import Path
import shutil
import sys

from codec_lean_source import statements
from measure import ROOT

sys.path.insert(0, str(ROOT / "lib/python"))
import lean_kernel


def prove_model(work, dest, home, deadline):
    recipe = lean_kernel.load(ROOT / "lib/benchmark/beyond-jbmc/extended/murmur-stream.lean-recipe.json")
    directory = Path(work) / "registered-kernel"
    result = lean_kernel.check(recipe, directory)
    records = {}
    for name, old in (("StreamHash", "kernel-model"), ("Bridge", "kernel-bridge")):
        if not (step := result["logs"].get("compile-" + name)):
            continue
        row = {"exit": step["exit"], "status": "exited"}
        for stream in ("stdout", "stderr"):
            filename = old + "." + stream
            shutil.copyfile(directory / step[stream]["file"], dest / filename)
            row[stream] = filename
            row[stream + "Sha256"] = step[stream]["sha256"]
        records[old] = row
    if (directory / "Bridge.lean").is_file():
        shutil.copyfile(directory / "Bridge.lean", dest / "Bridge.lean")
    accepted = (result["control"]["status"] == "false proposition rejected" and
                all(r["status"] == "checked" or (r["status"] == "additional dependency" and
                    set(r["dependencies"].values()) <= {"native evaluation", "foundational"})
                    for r in result["declarations"]))
    if not accepted:
        return {"status": "open", "first": result["firstBlocker"], "executions": records}
    return {"status": "established", "proverSha256": result["inputs"]["tool"]["executableSha256"],
            "modelSha256": recipe["modules"][0]["sha256"], "generatedSha256": recipe["modules"][1]["sha256"],
            "executions": records}
