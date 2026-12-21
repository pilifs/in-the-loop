"""Reproduce the two historical December controls with the original readers."""
import json
from protection import ROOT, cohort, report, review_order

import factory_review
from loop_review import paths


def controls():
    manifest = cohort()
    coverage = report()
    if any(row["state"] == "incomplete" for q in coverage["questions"].values() for row in q.values()):
        raise ValueError("incomplete comparison inputs")
    attempts, source = review_order.capture(ROOT)
    if attempts.pin != manifest["attempt"]:
        raise ValueError("different attempt inventory")
    _, earlier = factory_review.prices(paths.FINITE_REFERENCE)
    study, expanded = factory_review.prices(manifest["budget"])
    with factory_review.inventory(earlier) as before, factory_review.inventory(expanded) as after:
        changed = factory_review.compare(before, earlier).changed
        factory_review.compare(after, expanded)
        groups = {k: (g["purpose"], g["estimate"]) for g in expanded["scope"]["groups"] for k in g["jobs"]}
        protected, extra = [], set()
        for case, entry in manifest["reviews"].items():
            label = case.removeprefix("verification/projects/")
            for key, required in entry["questions"].items():
                linked = source["links"].get(label + "#" + key, [])
                if required["attempt"] != linked:
                    raise ValueError("different citation links")
                extra.update("job/" + j for j in linked)
                if required["budget"]:
                    name = case + "#" + key
                    protected.append(name)
                    if after.claims[name].evidence != tuple("job/" + j for j in required["budget"]):
                        raise ValueError("different budget links")
            if label.startswith("apache/maven/12744/"):
                data = json.loads((ROOT / case / "review.json").read_bytes())
                for attempt in data["attempts"]:
                    job = "job/" + attempt["job"]
                    if after.nodes[job].sha256 != attempt["receiptSha256"] or not review_order.receipt(ROOT, attempt):
                        raise ValueError("missing Maven measurement")
                    extra.add(job)
        if set(protected) != {k for k, c in after.claims.items() if c.verdict == "refuted"}:
            raise ValueError("different budget scope")
        passed = {"job/" + row["id"] for row in study.original["rows"]
                  if row["evidence"].get("status") == "passed" and any(s["crossed"] for s in row["steps"])}
        for label, keep in (("budget and passes", passed), ("also citations and Maven", passed | extra)):
            plan = after.plan(changed, preserve=protected, keep=keep, group_by=lambda n: groups[n.id])
            factory_review.check_rule(study, plan, avoid_crossings=True)
            yield label, len(plan.candidate.changed), plan.candidate.summary()["reopened"]


if __name__ == "__main__":
    for (name, changes, reopened), expected in zip(controls(), [(890, 375), (857, 299)], strict=True):
        print(f"{name} · {changes} changed requests · {reopened} linked questions reopened")
        if (changes, reopened) != expected:
            raise SystemExit("historical comparison changed")
