"""Rebuild the Commons Pool investigation from public factory records only."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine/python"))
from itl_inference import Ledger, decode, pin, require

CASE = Path("verification/projects/apache/commons-pool/452/"
            "baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments")
LOOPS = Path("llm-dlc/loops")
QUEUE = LOOPS / "queue-journal/2026-12-15"
ATTEMPTS = ["20261208-180758-pr-commons-pool-452-review-2d727fd8",
            "20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f"]
QUESTION = dict(kind="search", field="outside", op="eq", value=True)


def extract(root=ROOT):
    """All paths come from this reader. Never open a path chosen by imported evidence."""
    h = Ledger()

    def read(path, expected=None):
        raw = (root / path).read_bytes()
        digest = pin(raw)
        require(expected is None or digest == expected, f"changed evidence at {path}")
        return decode(raw), f"{path}#{digest}"

    def assessment(number, job_id, links):
        folder = CASE / f"schedule-cover-{number}"
        review, review_source = read(folder / "review.json")
        attempt, source = read(folder / "repaired-attempt.json")
        job = attempt["job"]
        plan = pin((root / folder / "plan.json").read_bytes())
        require(plan == review["planSha256"] == job["planSha256"], "plan mismatch")
        receipt, = review["attempts"]
        require(receipt["job"] == job["id"] == job_id, "unexpected job")
        date = "08" if number == 1 else "15"
        path = Path("verification/results/2026/12") / date / job_id / "result.json"
        result, origin = read(path, receipt["receiptSha256"])
        require(result["id"] == job_id and result["sourceCommit"] == job["sourceCommit"]
                and result["status"] == "passed", "collector mismatch")
        outputs = {x["path"]: x["sha256"] for x in result["outputs"]}
        require(len(outputs) == len(result["outputs"]), "ambiguous collector output")
        run = folder / "runs" / job_id
        parent = run / "schedule-cover/T1.12/parent"

        def output(path):
            return read(path, outputs[str(path)])

        _, caller = output(run / "observations.json")
        check, check_source = output(parent / "check.json")
        trace, trace_source = output(parent / "receipt.json")
        primary = attempt["result"]["parentWitnessByTheExplorer"]
        require(check["claim"] == "T1.12" and check["side"] == "parent" and
                check["verdict"] == primary["disposition"] and check["runs"] == primary["runs"]
                and bool(check["outside"]) == primary["found"], "assessment differs from check")
        qualified, = [q for q in review["qualifiedQuestions"] if q["id"] == "T1.12"]
        h.add(f"plan-{number}", "registration", str(folder / "plan.json") + "#" + plan,
              facts=dict(plan=plan, claim="T1.12", side="parent"), links=links)
        job_key = h.add(f"job-{number}", "execution", origin,
                        links=[("uses", f"plan-{number}", "review and job plan pins")],
                        facts=dict(job=job_id, entry=result["job"]["spec"]["case"], status=result["status"],
                                   revision=result["sourceCommit"], caller=caller.split("#")[-1],
                                   elapsed_seconds=job["elapsedSeconds"], started=job["startedAt"],
                                   explorer=trace["explorer"], controller=trace["sources"]["ScheduleController.java"],
                                   receipt=trace_source, records=trace["records"]["sha256"]))
        h.add(f"primary-{number}", "search", check_source,
              facts=dict(route="registered", outside=bool(check["outside"]), runs=check["runs"],
                         observations=check["outside"], terminal_counts=check["terminals"],
                         disposition=check["verdict"], replay=check["replaysInReceipt"],
                         scenario=check["scenarioSha256"], complete=check["complete"], stop=check["firstStop"]),
              links=[("from", job_key, "collector hash for parent/check.json")], mode="derived")
        if number == 1:
            trials, trial_source = output(parent / "first-level-requests.json")
            for trial in trials["requests"]:
                h.add(f"diagnostic-{trial['position']}", "search", trial_source,
                      facts=dict(route="first-level diagnostic", outside=not trial["allowed"],
                                 position=trial["position"], observation=trial["observation"],
                                 reached=trial["reachedByTheExploration"], replays=trial.get("replays")),
                      gaps=dict(disposition="diagnostic outside the registered verdict"),
                      links=[("from", job_key, "first-level request position")], mode="derived")
        h.add(f"review-{number}", "review", review_source,
              facts=dict(paired=qualified["verdict"], assessment=source,
                         report=pin((root / folder / "review.md").read_bytes())),
              links=[("uses", f"primary-{number}", "T1.12 parent side")])
        return attempt

    assessment(1, ATTEMPTS[0], [])
    member, origin = read(LOOPS / "rounds/14-transfer-10-round-3-handoff/1/members/t1-commons-pool--schedule-cover-2.json")
    prior, = [x for x in member["view"]["assets"] if x["role"] == "previous-report"]
    require(prior["sha256"] == h["review-1"]["facts"]["report"] and
            prior["path"] == str(CASE / "schedule-cover-1/review.md"), "wrong earlier report")
    h.add("handoff", "attempt", origin, facts=dict(capture="prepared", entry=member["entry"],
          operation=member["operation"], report=prior["sha256"]), gaps=dict(request="only the proposed view is known"),
          links=[("selected", "review-1", "previous-report path and digest")])
    abandoned, source = read(QUEUE / "20261215T044217.743304Z-5fb2e283590c.json")
    require(member["entry"] in abandoned["leftAtWork"] and abandoned["action"] == "round-abandoned",
            "wrong abandonment")
    h.add("stop", "action", source, facts=dict(action=abandoned["action"], at=abandoned["time"],
          entry=member["entry"], reason=abandoned["reason"]), links=[("references", "handoff", "entry in leftAtWork")])
    start, source = read(QUEUE / "20261215T044425.113902Z-7288fb69f768.json")
    settings = start["ranWith"]["settings"]
    require(start["action"] == "start" and start["ranWith"]["phase"] == "domain", "expected domain start")
    h.add("session", "attempt", source, facts=dict(capture="unavailable", at=start["time"],
          run=start["run"], client=settings["client"], model=settings["model"], effort=settings["effort"],
          proof_mode=settings["proofMode"], prior_tokens=start["handover"]["contextTokens"],
          handover=start["handover"]["did"]), gaps=dict(request="queue start only", tools="no provider log"),
          links=[("references", "stop", "replacement named in abandonment reason")])
    batch, source = read(Path("verification/batches/14b-transfer-10-schedule-cover-2.json"))
    require(batch["rows"]["t1-commons-pool"]["current"] == ATTEMPTS[1], "wrong batch member")
    h.add("batch", "action", source, facts=dict(job=ATTEMPTS[1]), links=[("references", "session",
          "commission named by the subsequent assessment")])
    second = assessment(2, ATTEMPTS[1], [("references", "batch", "registered for this job")])
    earlier = second["sealedPredecessors"]["round2"]
    require(second["commissionedBy"] == start["run"] and
            earlier["reviewMdSha256"] == prior["sha256"] and
            earlier["reviewJsonSha256"] == h["review-1"]["source"].split("#")[-1], "wrong predecessor")
    h.add("citation", "reuse", h["review-2"]["facts"]["assessment"],
          facts=dict(run=second["commissionedBy"], prior=earlier["reviewJsonSha256"]),
          links=[("cites", "review-1", "sealedPredecessors.round2"), ("from", "review-2", "assessment"),
                 ("references", "session", "commissionedBy")], mode="derived")
    return h


def proposal(h):
    return h.review(QUESTION, reviewer="factory maintainer", cites=[("diagnostic-54", "observation"),
                    ("primary-1", "disposition"), ("primary-2", "disposition")],
                    interpretation="Expose a separate discovery report alongside the registered result.",
                    challenge="An extra report could encourage promotion of a diagnostic to a verdict.",
                    experiment="Give fresh reviewers the same evidence with and without the distinction. "
                               "Hold dispatch and the qualification rule fixed.")


def controls(h, binary):
    """Offline information experiment. Only the supplied representations vary."""
    first, missing, restored = Ledger(), Ledger(), Ledger()
    watch = first.search(**QUESTION)
    for row in h.rows():
        if row["id"] == "handoff":
            early = watch.answer()
            prefix = first.export()
        first.add(**row)
        restored.add(**row)
        if row["id"] == "plan-1":
            row.update(facts={}, gaps={"plan":"registration withheld"}, mode="gap")
        missing.add(**row)
    require(watch.answer() == h.search(**QUESTION).answer() and h.revision == restored.revision,
            "late evidence or restoration mismatch")
    require(pin(prefix) == early["revision"] and "primary-2" not in early["matches"], "future leak")
    targets = ["review-1", "review-2"]
    with missing.history(targets, binary=binary) as g:
        lost = sorted(g.fork().verify().incomplete_claims)
    with restored.history(targets, binary=binary) as g:
        recovered = sorted(g.fork().verify().incomplete_claims)
    require(lost == ["review-1"] and not recovered, "wrong registration boundary")

    # Reset to the earlier cutoff. The hypothetical contexts never see the
    # later search, the handoff record or the policy decision.
    from io import BytesIO
    sample = Ledger.read(BytesIO(prefix), expected=early["revision"])
    source = "controlled fixture/v1"
    sample.add("short", "memory", source, facts={"text":"We found the counterexample."},
               links=[("from","diagnostic-54","invented paraphrase")])
    sample.add("qualified", "memory", source,
               facts={"text":"A diagnostic found the counterexample. Check registration before using it."},
               links=[("from","diagnostic-54","invented paraphrase"), ("from","primary-1","qualification")])
    sample.add("hidden", "compaction", source, mode="opaque", gaps=dict(text="opaque reference"),
               links=[("from","qualified","recorded transformation boundary")])
    variants = {"shared":["plan-1","diagnostic-54","primary-1"], "fresh":[],
                "memory":["short"], "linked":["short","plan-1","primary-1"],
                "domain":["qualified","plan-1","primary-1"], "opaque":["hidden"]}
    coverage = {}
    for variant, inputs in variants.items():
        sample.add(variant, "attempt", source,
                   facts=dict(capture="reference" if variant == "opaque" else "complete",
                              task="What can we report about the parent?"),
                   gaps=dict(response="no worker dispatched"),
                   links=[("included", x, "fixture input") for x in inputs])
        captured = sample.trace(variant)["included"]
        coverage[variant] = dict(included=captured, registered_result="primary-1" in captured,
                                 registration="plan-1" in captured)
    with sample.native(binary) as index:
        refresh = index.plan(["diagnostic-54"])
        held = index.plan(["diagnostic-54"], hold=["short"])
    require("short" in refresh["stops"] and held["held"] == ["short"], "stale guidance mismatch")
    return dict(early=early, final=watch.answer(), missing=missing.revision, restored=h.revision,
                incomplete=lost, after_restore=recovered, contexts=coverage, refresh=refresh, held=held), sample


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="new folder for a portable investigation")
    parser.add_argument("--binary", help="also run the controlled boundary comparison with this itl")
    args = parser.parse_args()
    h = extract()
    raw = proposal(h)
    reviewed = h.verify(raw, expected=pin(raw))
    if args.out:
        args.out.mkdir(parents=True)
        (args.out / "pool.jsonl").write_bytes(h.export())
        (args.out / "proposal.json").write_bytes(raw)
    if args.binary:
        evidence, sample = controls(h, args.binary)
        print("Missing registration reopens", evidence["incomplete"], "· restored", evidence["after_restore"])
        if args.out:
            (args.out / "controls.json").write_text(json.dumps(evidence, indent=2)+"\n")
            (args.out / "contexts.jsonl").write_bytes(sample.export())
    print("Commons Pool #452 · T1.12 parent ·", h.revision)
    for key in ("primary-1", "primary-2"):
        r = h[key]["facts"]
        print(key, r["runs"], "runs ·", r["disposition"], "· paired", h["review-"+key[-1]]["facts"]["paired"])
    print("Outside the allowed outcomes", reviewed["answer"]["matches"])
    print("Search results without a verdict", list(h.search("search","disposition","eq","refuted").answer()["unknown"]))
    print("Proposed handoff", h["handoff"]["facts"]["entry"], "·", h["stop"]["facts"]["action"])
    print("Replacement", h["session"]["facts"]["proof_mode"], "· provider request unavailable")
    print("Review", pin(raw))


if __name__ == "__main__":
    main()
