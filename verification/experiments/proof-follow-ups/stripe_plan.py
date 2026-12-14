"""Write a family's release comparison and its Lean plan from the registration and the collected arm records.

    python3 verification/experiments/proof-follow-ups/stripe_plan.py codec
    python3 verification/experiments/proof-follow-ups/stripe_plan.py lz4 [--reuse]

Each side names the collected record of every registered arm by job, collector digest and record digest.
`--reuse` binds the model the Codec review validated, so the lz4 job runs no kernel again. The plan is
written once: a plan that is there is compared, not replaced.
"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "lib/python")]
from project_evidence import JobOutput, digest  # noqa: E402
import project_pr  # noqa: E402

BATCH = "proof-follow-ups-3-stripe"
TRANSITION_VIEW = "06e8d8264ad72f64485a2042c5668f0f1a594df6cf4a2708a251c2a779be71a4"
# When each family's plan was written. The arms' batch of the same day carries 09:00 in its ids, a time
# written before its submission at about 00:50 UTC: an id is a name, and each job records when it ran.
REGISTERED = {"codec": "2026-12-14T01:30:00Z", "lz4": None}
FAMILIES = {
    "codec": {
        "repository": "apache/commons-codec", "sides": {"parent": "codec-1.13", "fix": "codec-1.14"},
        "assessment": "stripe-boundary-codec", "title": "XXH32 stripe-boundary equivalence on Commons Codec",
        "summary": "XXH32 stream reads on Commons Codec 1.13 and 1.14 against the stripe model",
        "roles": {"signed-length-read": "Variation", "stripe-boundary-equivalence": "Formal obligation"},
        "basis": "examples/652-codec-streaming-xxh32/receipts/replay/20261213T125948Z-50bf2757/result.json",
    },
    "lz4": {
        "repository": "lz4/lz4-java", "sides": {"parent": "lz4-1.7.1", "fix": "lz4-1.8.0"},
        "assessment": "stripe-boundary-lz4-warm",
        "title": "XXH32 stripe-boundary equivalence on lz4-java after the safe factory has returned",
        "summary": "XXH32 stream reads on lz4-java 1.7.1 and 1.8.0 against the stripe model, under the warm premise",
        "roles": {"stripe-boundary-equivalence": "Formal obligation"},
        "basis": "examples/653-lz4-warm-streaming-xxh32/receipts/replay/20261214T002032Z-b8e32dc5/result.json",
    },
}
# The 16-byte selectors of the landed JVM witness, with the one-shot value and the value the 1.13 read returned.
BOUNDARY = {"32768": ["f4379fd5", "7e130e81"], "49152": ["f4379fd5", "7e130e81"]}


def sha(path):
    return digest(Path(path).read_bytes())


def collected(binding, arm, rows):
    """The job of a batch row, its collector and its record, by digest."""
    job = rows[f"{arm}-{binding}".replace(".", "-")]["history"][-1]["job"]
    reader = JobOutput(ROOT, job)
    if reader.receipt["status"] != "passed":
        raise SystemExit(f"{job}: the {arm} arm of {binding} did not pass: {reader.receipt['summary']}")
    record = reader.output(str((HERE / "attempts" / binding / arm / "attempt.json").relative_to(ROOT)))
    return {"job": job, "receiptSha256": digest(reader.raw), "attemptSha256": digest(record)}


def plan(family, reuse):
    spec = FAMILIES[family]
    reg = json.loads((HERE / "stripe.json").read_bytes())
    rows = json.loads((ROOT / "verification/batches" / (BATCH + ".json")).read_bytes())["rows"]
    recipe_path = reg["relation"]["recipe"]
    recipe = json.loads((ROOT / recipe_path).read_bytes())
    bindings = {side: reg["bindings"][name] for side, name in spec["sides"].items()}
    before, after = bindings["parent"]["revision"], bindings["fix"]["revision"]
    url = f"https://github.com/{spec['repository']}/compare/{before}...{after}"
    pair = {"schema": "project-release-comparison/v1", "kind": "release", "title": spec["title"], "url": url,
            "before": before, "after": after, "assessment": spec["assessment"], "entry": spec["assessment"],
            "submittedAt": REGISTERED[family]}
    claims = []
    for side, binding in bindings.items():
        if binding["claim"] not in [c["id"] for c in claims]:
            claims.append({"id": binding["claim"], "role": spec["roles"][binding["claim"]],
                           "statement": reg["claims"][binding["claim"]], "basis": spec["basis"],
                           "domain": binding["domain"], "falsifier": recipe["control"]["proposition"]})
    sides = {}
    for side, name in spec["sides"].items():
        binding = bindings[side]
        arms = ["transition", "controls"] + (["prologue"] if family == "lz4" else [])
        receipts = {arm: collected(name, arm, rows) for arm in arms}
        attempt = json.loads(JobOutput(ROOT, receipts["transition"]["job"]).output(
            str((HERE / "attempts" / name / "transition" / "attempt.json").relative_to(ROOT))))
        row = {"side": side, "revision": binding["revision"], "algorithm": recipe["algorithm"],
               "claim": binding["claim"], "domain": binding["domain"],
               "required": [d["name"] for d in recipe["declarations"]],
               "binding": name, "release": binding["release"], "member": binding["member"],
               "read": binding["read"], "premise": binding["premise"], "jarSha256": attempt["bound"]["jarSha256"],
               "registrationSha256": sha(HERE / "stripe.json"), "workerSha256": attempt["armSha256"],
               "receipts": receipts}
        if family == "codec":
            witness = HERE / "stripe/witness.json"
            row["witness"] = {"path": str(witness.relative_to(ROOT)), "sha256": sha(witness)}
            if binding["read"] == "lengthValue":
                row["boundary"] = BOUNDARY
        sides[side] = row
    lean = {"recipe": recipe_path, "recipeId": recipe["id"], "recipeSha256": sha(ROOT / recipe_path),
            "algorithm": recipe["algorithm"], "readiness": TRANSITION_VIEW, "registeredAt": REGISTERED[family], "sides": sides}
    if reuse:
        codec = FAMILIES["codec"]
        first = {s: reg["bindings"][n]["revision"] for s, n in codec["sides"].items()}
        case = project_pr.folder({"kind": "release", "assessment": codec["assessment"], "before": first["parent"],
                                  "after": first["fix"], "url": f"https://github.com/{codec['repository']}/compare/"
                                                               f"{first['parent']}...{first['fix']}"})
        review = json.loads((ROOT / case / "review.json").read_bytes())
        last = review["attempts"][-1]
        if review["primaryOutcome"] != "covered" or "receipts" not in last:
            raise SystemExit("the Codec review holds no validated model to reuse")
        lean["reuseModel"] = {"case": str(case), "reviewSha256": sha(ROOT / case / "review.json"), "job": last["job"],
                              "collectorSha256": last["collectorSha256"],
                              "modelReceiptSha256": last["receipts"]["model"]["sha256"]}
    if family == "lz4":
        earlier = Path("verification/projects/lz4/lz4-java/releases") / f"{before}-{after}" / \
            "assessments/h5-lz4-wrong-consumer/review.json"
        lean["previous"] = {"path": str(earlier), "sha256": sha(ROOT / earlier)}
    document = {"schema": "project-review-plan/v1", "summary": spec["summary"], "assessment": spec["assessment"],
                "entry": spec["assessment"], "url": url, "revisions": {"parent": before, "fix": after},
                "verificationBatch": {"name": spec["assessment"], "row": "first"}, "claims": claims,
                "route": {"kind": "lean-kernel", "lean": lean}}
    return pair, document


def main(argv):
    family, reuse = argv[0], "--reuse" in argv[1:]
    pair, document = plan(family, reuse)
    directory = ROOT / project_pr.folder(pair)
    for name, doc in (("comparison.json", pair), ("plan.json", document)):
        path, text = directory / name, json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
        if path.is_file() and path.read_text() != text:
            raise SystemExit(f"{path.relative_to(ROOT)} is registered with other content: a changed plan is another assessment")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    print(directory.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
