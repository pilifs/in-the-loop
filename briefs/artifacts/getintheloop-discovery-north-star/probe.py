"""Worked example only. The checks concern evidence, never a reviewer's verdict."""
from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def examine(data, window="initial", minimum=12):
    """Inspect an explicit population. Return nonmatches and gaps alongside matches."""
    by_id = {row["id"]: row for row in data["cases"]}
    ids = data["windows"][window]
    require(len(by_id) == len(data["cases"]) and len(set(ids)) == len(ids), "duplicate case")
    rows = [by_id[i] for i in ids]
    rules = {"version": "example/1", "reply_equals": "unsupported_layout",
             "calls_at_least": minimum}
    fields = (("reply", lambda x: x == rules["reply_equals"]),
              ("observed_calls", lambda x: x >= minimum))
    result = {}
    for field, match in fields:
        groups = {"matches": [], "others": [], "unknown": {}}
        for row in rows:
            value = row.get(field)
            if value is None:
                groups["unknown"][row["id"]] = row.get(field + "_gap", "unavailable")
            else:
                groups["matches" if match(value) else "others"].append(row["id"])
        result[field] = groups
    uses = [{"source": a["id"], "artifact": a["artifact"], "consumer": b["id"]}
            for a in rows for b in rows if a["artifact"] and a["artifact"] in b.get("uses", [])]
    return {"scope": ids, "case_digest": digest(rows), "rules": rules,
            "selections": result, "declared_uses_in_scope": uses}


def trace(data, context):
    """Directly included representations and transitive ancestry are separate."""
    parents = {item["output"]: item for item in data["transformations"]}
    require(len(parents) == len(data["transformations"]), "duplicate transformation output")
    included = context["included"]
    if included is None:
        return {"included": None, "ancestry": None, "opaque": None}
    pending, ancestry, opaque, visited = list(included), set(), set(), set()
    while pending:
        value = pending.pop()
        if value in visited or value not in parents:
            continue
        visited.add(value)
        transform = parents[value]
        if transform["text"] is None:
            opaque.add(value)
        ancestry.update(transform["inputs"])
        pending.extend(transform["inputs"])
    return {"included": included, "ancestry": sorted(ancestry), "opaque": sorted(opaque)}


def exercise(data):
    base = examine(data)
    later = examine(data, "later")
    x = base["selections"]
    require(x["reply"]["matches"] == ["A", "D"], "literal reply selection")
    require(x["reply"]["others"] == ["B"], "known different response")
    require(list(x["reply"]["unknown"]) == ["C"], "missing reply treated as known")
    require(x["observed_calls"]["matches"] == ["A", "B", "C"], "call selection")
    require(not base["declared_uses_in_scope"], "future evidence leaked into the earlier window")
    require(later["declared_uses_in_scope"] == [
        {"source": "B", "artifact": "variant-B@1", "consumer": "E"}], "later reference")

    hidden = deepcopy(data)
    a = next(row for row in hidden["cases"] if row["id"] == "A")
    a.update(reply=None, reply_gap="withheld")
    redacted = examine(hidden)
    y = redacted["selections"]
    require(y["reply"]["matches"] == ["D"] and set(y["reply"]["unknown"]) == {"A", "C"},
            "withheld response must become unknown")
    require(y["observed_calls"] == x["observed_calls"], "unrelated observation changed")
    require(redacted["case_digest"] != base["case_digest"], "changed case bytes went unnoticed")

    alternate = deepcopy(data)
    alternate["assessments"][0]["interpretation"] = "Seek another observation first."
    require(examine(alternate) == base and digest(data["assessments"]) != digest(alternate["assessments"]),
            "review and recorded evidence must be independently versionable")
    for assessment in data["assessments"]:
        rows = {r["id"]: r for r in data["cases"] if r["id"] in data["windows"][assessment["history"]]}
        for citation in assessment["cites"]:
            case, field = citation.split(".")
            require(case in rows and rows[case].get(field) is not None, "missing citation " + citation)

    paths = {c["id"]: {**c, **trace(data, c)} for c in data["contexts"]}
    require(paths["K1"]["selected"] == [] and paths["K2"]["selected"] == ["memory@1"]
            and paths["K1"]["included"] == paths["K2"]["included"] == [], "selection vs inclusion")
    require(paths["K3"]["included"] == ["memory@1"] and "A.artifact" in paths["K3"]["ancestry"],
            "source reference confused with direct inclusion")
    require(paths["K4"]["opaque"] == ["opaque@1"] and paths["K4"]["included"] == ["opaque@1"]
            and "A.check" in paths["K4"]["ancestry"], "opaque lineage")
    require(paths["K5"]["included"] is None, "unavailable request treated as empty")
    return {"initial": base, "later": later, "withheld": redacted, "contexts": paths,
            "assessments": data["assessments"], "assessment_digest": digest(data["assessments"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = exercise(json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8")))
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
        return
    for version in ("initial", "withheld", "later"):
        print(version.upper())
        for field, groups in result[version]["selections"].items():
            print(" ", field, "matches", groups["matches"], "others", groups["others"],
                  "unknown", groups["unknown"])
        print("  Declared reuse", result[version]["declared_uses_in_scope"])
    for key, path in result["contexts"].items():
        print(key, "selected", path["selected"], "included", path["included"],
              "ancestry", path["ancestry"], "opaque", path["opaque"])
    for view in result["assessments"]:
        print(view["reviewer"], "—", view["interpretation"])
    print("Fixture checks passed. The product decision remains open.")


if __name__ == "__main__":
    main()
