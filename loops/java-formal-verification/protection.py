"""Compare pinned protection scopes without scheduling or changing a job."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# Compatibility adapter for the existing factory's checked citation reader.
sys.path.insert(0, str(ROOT / "engine/python"))
import review_order

VIEWS = ("budget", "attempt")
CASE = re.compile(r"(?:loops/java-(?:formal-)?verification/)?verification/projects/"
                  r"([\w.-]+/[\w.-]+)/(\d+)/([0-9a-f]{40})-([0-9a-f]{40})(?:/assessments/([\w.-]+))?")


def identity(case, key):
    match = CASE.fullmatch(case)
    if not match or any(s in (".", "..") for s in case.split("/")) or not key or "#" in key:
        raise ValueError("expected a pinned comparison and question")
    project, pr, parent, fix, assessment = match.groups()
    # The base review has no assessment path. Never conflate it with a named 'base'.
    suffix = "/assessments/" + assessment if assessment else ""
    return f"{project}/pull/{pr}@{parent}..{fix}{suffix}#{key}"


def cohort():
    return json.loads((HERE / "cohort.json").read_bytes())


def _check(root, case, key, pin, view, jobs, receipts):
    raw = (root / case / "review.json").read_bytes()
    if sha256(raw).hexdigest() != pin:
        return "review digest changed"
    doc = json.loads(raw)
    _, _, parent, fix, _ = CASE.fullmatch(case).groups()
    if doc["revisions"] != dict(parent=parent, fix=fix) or not any(
            q["id"] == key and q["verdict"] == "refuted" for q in doc["qualifiedQuestions"]):
        return "different question or revision pair"
    if view == "budget":
        for job in jobs:
            record = review_order.receipt(root, dict(job=job, receiptSha256=receipts[job], status="passed"))
            if not record or record["fulfillment"]["state"] != "fulfilled":
                return f"missing or unfulfilled worker receipt {job}"
    else:
        records = {a["job"]: review_order.receipt(root, a) for a in doc["attempts"] if a["job"] in jobs}
        for name, refs, count in review_order.citations(root, root / case, doc, records, case):
            if name == case + "#" + key:
                if len(refs) != count or list(dict.fromkeys(job for job, _, _ in refs)) != jobs:
                    return "missing cited attempt, output or control"
                return None
        return "missing qualified citation"
    return None


def report(root=ROOT, scope="all"):
    manifest = cohort()
    rows = {}
    for case, entry in manifest["reviews"].items():
        for key, required in entry["questions"].items():
            name = identity(case, key)
            if name in rows:
                raise ValueError("duplicate question")
            row = rows[name] = {}
            for view in VIEWS:
                jobs = required[view]
                if not jobs:
                    reason = ("no linked budget registration" if view == "budget"
                              else "outside the multi-attempt review")
                else:
                    try:
                        reason = _check(root, case, key, entry["sha256"], view, jobs, manifest["jobs"])
                    except (OSError, ValueError, KeyError) as error:
                        reason = str(error)
                row[view] = dict(jobs=jobs, state="covered" if not reason else "incomplete" if jobs else "excluded",
                                 reason=reason)
    requested = sorted(name for name, row in rows.items() if scope == "all" or row[scope]["jobs"])
    covered = {v: {k for k in requested if rows[k][v]["state"] == "covered"} for v in VIEWS}
    old, new = (covered[v] for v in VIEWS)
    return dict(schema="java-protection/v1", source=manifest["commit"], scope=scope, requested=requested,
                requirements={"budget": "linked setup and measurement receipts",
                              "attempt": "cited outputs, controls and target receipts"},
                complete={k: len(v) == len(requested) for k, v in covered.items()},
                questions={k: rows[k] for k in requested},
                shared=sorted(old & new), lost=sorted(old - new), added=sorted(new - old),
                neither=sorted(set(requested) - old - new))


def render(result):
    yield f"Scope {result['scope']} · {len(result['requested'])} refutations · {result['source']}"
    for view in VIEWS:
        state = "complete" if result["complete"][view] else "partial"
        yield f"{view} · {state} · requires {result['requirements'][view]}"
    yield "Switch from budget to attempt order"
    for group in ("shared", "lost", "added", "neither"):
        yield f"{group} ({len(result[group])})"
        for key in result[group]:
            yield "  " + key
            for view, evidence in result["questions"][key].items():
                details = evidence["reason"] or ", ".join(evidence["jobs"])
                yield f"    {view} {evidence['state']} · {details}"


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=("all", *VIEWS), default="all")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = report(scope=args.scope)
    print(json.dumps(result, indent=2) if args.json else "\n".join(render(result)))
