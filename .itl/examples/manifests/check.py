"""Rebuild two projections from the original Cargo manifests in a trusted full checkout."""
from pathlib import Path
import subprocess
import sys
import tomllib

HERE = Path(__file__).resolve().parent
EARLY = "172ccaa9460b6cdc63fd1dd21cbc3a43a3585a32"
LATE = "970785e0e054bdafb9366d28efcc34f7bc2bc0d7"
MANIFESTS = {"core": "engine/Cargo.toml", "bridge": "engine/bridge/Cargo.toml"}
ROSTER = ["itl-engine", "serde", "serde_json"]


def check(root, modules):
    sys.path.insert(0, str(modules))
    from itl_inference import Ledger, decode, pin, require
    from itl_questions import compare_patterns, crossed, evaluate

    pins = decode((HERE / "source-pins.json").read_bytes())
    project = HERE / "projects/crates"
    config = tomllib.loads((HERE / "project.toml").read_text())["projects"]["crates"]
    spec = decode((project / "questions/dependencies.json").read_bytes())
    require(spec["roster"] == ROSTER, "dependency roster changed")

    def read(rev, arm):
        source = f"{rev}:{MANIFESTS[arm]}"
        raw = subprocess.check_output(["git", "-C", root, "cat-file", "blob", source])
        require(pin(raw) == pins[source], f"source digest differs at {source}")
        deps = tomllib.loads(raw.decode())["dependencies"]
        require(deps.keys() <= set(ROSTER), f"new dependency in {source}")
        return deps

    def inventory(rev, withheld=None):
        h = Ledger()
        for arm, path in MANIFESTS.items():
            if arm == withheld:
                continue
            table = read(rev, arm)
            for key in ROSTER:
                item = table.get(key)
                opts = item if isinstance(item, dict) else {}
                requirement = features = "not-declared"
                if item is not None:
                    requirement = "optional" if opts.get("optional", False) else "required"
                    features = {"default-features": opts.get("default-features", True),
                                "features": sorted(opts.get("features", []))}
                h.add(f"{arm}/{key}", "cargo-declaration", f"{rev}:{path}",
                      facts=dict(dependency=key, manifest=arm, requirement=requirement, features=features))
        return h

    # Check the four original tables independently of the projection and comparison.
    a, b = read(EARLY, "core"), read(EARLY, "bridge")
    c, d = read(LATE, "core"), read(LATE, "bridge")
    require("itl-engine" not in a and "itl-engine" not in c and b["itl-engine"] == {"path": ".."}
            and d["itl-engine"] == {"path": "..", "default-features": False,
                                    "features": ["factory", "series", "delivery"]}, "check bridge dependency")
    require(a["serde"] == b["serde"] == d["serde"] and c["serde"] == {**a["serde"], "optional": True},
            "check serde requirements")
    require(a["serde_json"] == {"version": "1", "features": ["float_roundtrip"]} and b["serde_json"] == "1"
            and c["serde_json"] == {**a["serde_json"], "optional": True}
            and d["serde_json"] == {"version": "1", "features": ["raw_value"]}, "check serde_json features")

    def compare(x, y):
        delta = compare_patterns(x, y, left_spec=spec, right_spec=spec)
        pair, = delta["pairs"]
        require((pair["left"], pair["right"]) == ("core", "bridge"), "different comparison")
        return pair, delta["details"]

    def checked(rev, slot, different):
        h = inventory(rev)
        require(h.revision == slot["sha256"] and h.export() == (project / "fixtures" / slot["fixture"]).read_bytes(),
                f"different projection at {rev}")
        print(rev, h.revision)
        results = []
        for measure, changed in (("requirement", different), ("features", ["itl-engine", "serde_json"])):
            answer = evaluate(h, spec, {"measure": measure})
            pair, = answer["pairs"]
            require(pair["changed_ids"] == changed and pair["same_ids"] == [k for k in ROSTER if k not in changed]
                    and not pair["unresolved_ids"], f"wrong membership for {measure}")
            results.append(answer)
        return results

    early, early_features = checked(EARLY, config["inputs"]["early"], ["itl-engine"])
    late, late_features = checked(LATE, config, ROSTER)
    require(compare(early, late)[0]["became_different"] == ["serde", "serde_json"], "wrong requirement changes")
    pair, details = compare(early_features, late_features)
    require(not pair["became_different"] and not pair["became_equal"] and set(details) == {"itl-engine", "serde_json"},
            "stable agreement hid changed features")
    for name, value in (("before", []), ("after", ["raw_value"])):
        require(details["serde_json"][name]["bridge"][0]["value"]["features"] == value, "wrong bridge feature")
    study = crossed((inventory(EARLY), spec, {}), (inventory(LATE), spec, {"measure": "features"}), case="serde")
    table, = study["tables"]
    require(table["masked"] == ["serde"] and table["by_question"] == [["serde_json"], ["serde"]]
            and table["by_evidence"] == [["serde", "serde_json"], []], "wrong agreement changes")
    require(study["value_changes"] == [["serde", "serde_json"], ["itl-engine", "serde_json"]],
            "unchanged disagreement hid a changed declaration")
    for cell, answer in zip(study["cells"], (early, early_features, late, late_features), strict=True):
        require(cell["case"] == answer["cases"]["serde"], "wrong serde declarations")
    missing = evaluate(inventory(LATE, withheld="bridge"), spec, {})
    require(compare(late, missing)[0]["lost"] == ROSTER and compare(missing, late)[0]["gained"] == ROSTER,
            "an unavailable manifest is different from a dependency omitted from an available manifest")
    require(evaluate(inventory(LATE), spec, {}) == late, "restoring the bridge changed the answer")
    print("Two new requirement disagreements · two revised feature declarations · three gaps without the bridge")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
