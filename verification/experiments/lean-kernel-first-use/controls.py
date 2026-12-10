"""Exercise fail-closed obligations on private copies of the registered ThreeTen theorem."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib/python"))
import lean_kernel as k

HERE = Path(__file__).resolve().parent
RECIPE = ROOT / "lib/benchmark/organic-composition/threeten/floor-mod.lean-recipe.json"


def run():
    recipe = k.load(RECIPE)
    install = k.resolve()
    results = {}
    with tempfile.TemporaryDirectory(prefix="private-floor-mod-") as temp:
        base = Path(temp)
        for case in ("original", "missing-export", "weakened", "imported-hole", "custom-axiom",
                     "changed-import", "stale-olean", "malformed-control"):
            directory = base / case
            directory.mkdir()
            spec = deepcopy(recipe)
            module = spec["modules"][0]
            target = directory / "FloorMod.lean"
            target.write_bytes((ROOT / module["source"]).read_bytes())
            module["source"] = target.name
            expected = spec["declarations"][0]["type"]
            if case == "missing-export":
                target.write_text("import Std\nnamespace ThreeTen\ntheorem other : True := True.intro\nend ThreeTen\n")
            if case == "weakened":
                target.write_text("import Std\nnamespace ThreeTen\ntheorem floorMod86400 : True := True.intro\nend ThreeTen\n")
            if case in {"imported-hole", "custom-axiom", "changed-import"}:
                dep = directory / "Premise.lean"
                body = f"theorem carry : ({expected}) := by sorry" if case != "custom-axiom" else f"axiom carry : ({expected})"
                dep.write_text("import Std\nnamespace Premise\n" + body + "\nend Premise\n")
                spec["modules"].insert(0, {"name": "Premise", "source": dep.name, "sha256": k.sha(dep), "imports": []})
                module["imports"] = ["Premise"]
                target.write_text(f"import Premise\nnamespace ThreeTen\ntheorem floorMod86400 : ({expected}) := Premise.carry\nend ThreeTen\n")
                if case == "changed-import":
                    dep.write_text(dep.read_text() + "-- different source, same filename\n")
            if case == "stale-olean":
                stale = directory / "FloorMod.olean"
                stale.write_bytes(b"old compiled content")
                module["olean"] = {"file": stale.name, "sha256": k.sha(stale)}
            if case == "malformed-control":
                spec["control"]["proposition"] = "((missing"
            module["sha256"] = k.sha(target)
            dest = HERE / "controls" / case
            record = k.check(spec, dest, root=directory, installation=install)
            row, = record["declarations"]
            results[case] = {"modelId": record.get("modelId"), "run": record["run"], "statement": row["status"],
                             "dependencies": row["dependencies"], "control": record["control"]["status"],
                             "firstBlocker": record["firstBlocker"], "receiptSha256": k.sha(dest / "model.json")}
    wanted = {"original":"checked", "missing-export":"missing statement", "weakened":"mismatched statement",
              "imported-hole":"additional dependency", "custom-axiom":"additional dependency",
              "changed-import":"unresolved proof", "stale-olean":"unresolved proof", "malformed-control":"unresolved proof"}
    if ({n: r["statement"] for n, r in results.items()} != wanted
            or results["imported-hole"]["dependencies"].get("sorryAx") != "proof hole"
            or results["custom-axiom"]["dependencies"].get("Premise.carry") != "unregistered axiom"
            or results["malformed-control"]["control"] != "unresolved"):
        raise ValueError("a control produced an unexpected classification")
    output = {"job": os.environ["VERIFY_JOB_ID"], "attempt": os.environ["VERIFY_ATTEMPT_ID"], "cases": results}
    (HERE / "controls/summary.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    run()
