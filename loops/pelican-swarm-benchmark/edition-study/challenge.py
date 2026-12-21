"""Compare observed writing and review paths on the same pitch and writer model."""
from itertools import product


ARMS = ("carry", "plain", "named", "push", "fresh")
STAGES = ("draft", "reviewed")
MODELS = ("Haiku", "Luna")
PAIRS = (("carry.reviewed", "push.draft"), ("carry.reviewed", "push.reviewed"),
         ("carry.draft", "fresh.draft"), ("push.draft", "fresh.draft"))


def replay(cases, *, changed="fresh", stable="carry", stop="reviewed"):
    """Select a complete recorded path per writer. Stop before supervisor selection."""
    if changed not in ARMS or stable not in ARMS or stop not in STAGES:
        raise ValueError("unsupported writing or stopping policy")
    result = []
    for c in cases:
        if not c["selected"]:
            continue
        arm = changed if c["changed"] else stable
        for model in MODELS:
            vote = c["votes"][model][arm]
            reviewed = stop == "reviewed"
            result.append(dict(case=c["id"], model=model, source=vote["id"], arm=arm,
                               passed=vote["final" if reviewed else "initial"],
                               calls=vote["calls" if reviewed else "draft_calls"],
                               repairs=int(reviewed and vote["repair"])))
    return result


def policy(cases, changed, stable, stop):
    rows = replay(cases, changed=changed, stable=stable, stop=stop)
    return dict(changed=changed, stable=stable, stop=stop, lines=len(rows),
                passed=sum(r["passed"] is True for r in rows),
                missing=sum(r["passed"] is None for r in rows),
                calls=sum(r["calls"] for r in rows), repairs=sum(r["repairs"] for r in rows))


def contingency(rows, left, right):
    def passed(votes, label):
        arm, stage = label.split(".")
        return votes[arm]["initial" if stage == "draft" else "final"]

    counts = dict(both=0, neither=0, left_only=0, right_only=0, missing=0)
    first = {}
    for case, model, votes in rows:
        a, b = passed(votes, left), passed(votes, right)
        group = ("missing" if a is None or b is None else
                 "both" if a and b else "left_only" if a else "right_only" if b else "neither")
        counts[group] += 1
        if group in ("left_only", "right_only", "missing"):
            first.setdefault(group, [case, model])
    return dict(left=left, right=right, counts=counts, first=first)


def repairs(rows, arm):
    counts = dict(returned=0, fixed=0, failed=0, unnecessary=0, regressed=0,
                  accepted_violation=0, invalid=0, missing=0)
    first = {}
    for case, model, votes in rows:
        v = votes[arm]
        a, b = v["initial"], v["final"]
        events = dict(returned=v["repair"], fixed=a is False and b is True,
                      failed=v["repair"] and a is False and b is False,
                      unnecessary=v["repair"] and a is True, regressed=a is True and b is False,
                      accepted_violation=v["review"] == "accept" and a is False,
                      invalid=v["review"] == "invalid", missing=a is None or b is None)
        for key, happened in events.items():
            if happened:
                counts[key] += 1
                first.setdefault(key, [case, model])
    return dict(arm=arm, counts=counts, first=first)


def report(data, changed="fresh", stable="carry", stop="reviewed"):
    cases = sorted(data["cases"], key=lambda c: c["id"])
    result = dict(revision=data["revision"], seed=data["seed"],
                  outside=[c["id"] for c in cases if not c["selected"]],
                  selected_policy=policy(cases, changed, stable, stop),
                  selected_rows=replay(cases, changed=changed, stable=stable, stop=stop),
                  policies=[policy(cases, *settings) for settings in product(ARMS, ARMS, STAGES)])
    for label, flag in (("changed", True), ("stable", False)):
        rows = [(c["id"], m, c["votes"][m]) for c in cases if c["selected"] and c["changed"] == flag
                for m in MODELS]
        result[label] = dict(lines=len(rows), comparisons=[contingency(rows, *p) for p in PAIRS],
                             reviews=[repairs(rows, arm) for arm in ARMS])
    return result


def display(result):
    print("Inventory", result["revision"], "· pitches outside sample", len(result["outside"]))
    print("Whole-word checks · calls include retries through the indicated stop")
    print("Changed     Stable       Stop         Passed    Missing   Calls   Repairs")
    def show(p):
        print(f'{p["changed"]:12}{p["stable"]:13}{p["stop"]:12}{p["passed"]:3}/{p["lines"]:<5}'
              f'{p["missing"]:6}{p["calls"]:9}{p["repairs"]:9}')
    for p in result["policies"]:
        if p["changed"] == p["stable"]:
            show(p)
    print("Selected combination")
    show(result["selected_policy"])
    for label in ("changed", "stable"):
        group = result[label]
        print(label.capitalize(), "rule ·", group["lines"], "pitch and writer pairs")
        for row in group["comparisons"] + group["reviews"]:
            title = row["arm"] if "arm" in row else row["left"] + " vs " + row["right"]
            print(title, " ".join(f"{k}={n}" for k, n in row["counts"].items()))
            if row["first"]:
                print("  First", ", ".join(f"{k} {c} {m}" for k, (c, m) in row["first"].items()))


def main():
    import argparse
    import hashlib
    import json
    from pathlib import Path
    import sys
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root.parent))
    from edition_review import decode_rows
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--changed", choices=ARMS, default="fresh", help="writer handoff if the rule changed")
    parser.add_argument("--stable", choices=ARMS, default="carry", help="writer handoff if the rule stayed fixed")
    parser.add_argument("--stop", choices=STAGES, default="reviewed", help="last stage to count")
    parser.add_argument("--json", action="store_true", help="include all 50 variants and chosen source rows")
    args = parser.parse_args()

    raw = (root / "lines.csv").read_bytes()
    scores = (root.parent / "roundtable-study/scores.csv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "c6f7f8f2eefbbe2f45c0b52a23cb0c39aabd0e1d989eb3adcdf0e117a5e9e9dd":
        raise SystemExit("Changed edition table")
    h, data = decode_rows(raw, scores)
    if h.revision != "6b2d2dbebd35f6c07fa555cd15aa08e11615f20fb5f876ae317d7328de0a610f" or data["revision"] != h.revision:
        raise SystemExit("Changed edition inventory")
    result = report(data, args.changed, args.stable, args.stop)
    if args.json:
        print(json.dumps(result, separators=(",", ":")))
    else:
        display(result)


if __name__ == "__main__":
    main()
