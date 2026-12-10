"""Reopen both original ThreeTen helpers through the registered kernel and correspondence checks."""
import json
from pathlib import Path
import sys
import tempfile

from plan_run import HERE, ROOT, OUTPUT
sys.path.insert(0, str(ROOT / "lib/python"))
import lean_application
import lean_kernel


def run():
    base = HERE / "threeten"
    recipe = lean_kernel.load(base / "floor-mod.lean-recipe.json")
    plan, = (ROOT / "verification/projects/threeten/threetenbp/releases").glob("*/assessments/lean-threeten-first-use/plan.json")
    reg = lean_kernel.load(plan)["route"]["lean"]
    with tempfile.TemporaryDirectory(prefix="threeten-floor-mod-") as tmp:
        dest = Path(tmp)
        model = lean_kernel.check(recipe, dest)
        sides = {}
        for side in reg["sides"].values():
            application = lean_application.apply(ROOT, recipe, model, side)
            if application["status"] != "qualified":
                raise ValueError(application["firstBlocker"])
            evidence = application["evidence"]
            sides[side["original"]] = evidence["original"]
        # Historical readers consume the original formatter and compiler stdout.
        original = {"theoremSha256": recipe["modules"][0]["sha256"], "lean": model["inputs"]["tool"]["version"],
                    "kernel": (dest / "compile-FloorMod.stdout").read_text().strip(), "sides": sides,
                    "domain": evidence["domain"], "frame": evidence["frame"], "oracle": evidence["semantics"]}
    out = ROOT / OUTPUT / "threeten/all-long-remainder.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(original, indent=2) + "\n")


if __name__ == "__main__":
    run()
