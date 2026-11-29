"""Compare the two original observations to the frozen predictions, keeping partial trials visible."""
import json
from pathlib import Path
from replay import HERE, ROOT, SETUP, read, registration_sha


def assess(case, result):
    registration = HERE / "claims.json"
    spec = read(registration)[case]
    setup = next(r["override"] for r in read(SETUP / "tasks.manifest.json")["rows"] if r["override"]["case"] == case)
    key = setup["needs"][0]["readiness"]
    pins = read(ROOT / "verification/readiness" / (key + ".json"))["describes"]["revisions"]
    if (result["case"], result["pins"], result["readiness"], result["registrationSha256"]) != (
            case, pins, key, registration_sha(spec)):
        raise ValueError("Original revision, readiness or registration changed for " + case)
    sides = result["sides"]
    if set(sides) == {"parent", "fix"}:
        original, merged = sides["parent"], sides["fix"]
        if case != "T10" and original["callerClasses"] != merged["callerClasses"]:
            raise ValueError("The common compiled caller changed between revisions")
        if case == "T10" and (not original["oldClasses"] or original["oldClasses"] != merged["oldClasses"]):
            raise ValueError("The parent-compiled compatibility caller has different bytes")
    rows = []
    for claim in spec["claims"]:
        row = {"id": claim["id"], "role": claim["role"], "outcomes": {}}
        for side, pin in pins.items():
            recorded = sides.get(side)
            if recorded is not None and recorded["revision"] != pin:
                raise ValueError("Mismatched observation revision for " + side)
            trial = (recorded or {}).get("trials", {}).get(claim["id"], {})
            observed = trial.get("fields")
            if observed is None or "expected" not in claim:
                outcome = {"status": "open", "reason": trial.get("open", claim.get("limit", "No completed trial"))}
                if observed is not None and "supporting" in claim:
                    expected = claim["supporting"][side]
                    if spec["binding"] not in recorded["bindings"] or not expected.keys() <= observed.keys():
                        raise ValueError("Incomplete supporting observation for " + claim["id"])
                    outcome["supportingControl"] = "matched" if all(observed[k] == v for k, v in expected.items()) else "refuted"
                row["outcomes"][side] = outcome
                continue
            expected = claim["expected"][side]
            if spec["binding"] not in recorded["bindings"] or not expected.keys() <= observed.keys():
                raise ValueError("Incomplete original observation for " + claim["id"])
            differences = {k: {"expected": v, "actual": observed[k]} for k, v in expected.items() if observed[k] != v}
            row["outcomes"][side] = {"status": "refuted" if differences else "matched", "differences": differences}
        rows.append(row)
    return rows


if __name__ == "__main__":
    import sys
    for arg in sys.argv[1:]:
        path = Path(arg)
        data = read(path)
        print(json.dumps(assess(data["case"], data), indent=2))
