"""Project the four monitored jobs into the same reader as the small examples."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine/python"))
from itl_inference import Ledger, decode, pin, require

SOURCE = "3d16bab7e4e4f11a178884c471fc8a6cdfc7dc45"
JOBS = {17:"11626fcf", 29:"5e0a6e81", 41:"74e219b5", 53:"61e13950"}


def project(root=ROOT):
    h = Ledger()
    for seed, suffix in JOBS.items():
        job = f"20261218-035700-pelican-dialogue-64-{seed}-{suffix}"
        receipt = Path("verification/results/2026/12/18") / job / "result.json"
        raw = (root / receipt).read_bytes()
        record = decode(raw)
        require(record["status"] == "passed" and record["fulfillment"]["state"] == "fulfilled" and
                record["sourceCommit"] == SOURCE and record["id"] == job, "unexpected job")
        output, = record["outputs"]
        step, = record["steps"]
        path = Path("verification/experiments/pelican-dialogue-64") / str(seed) / "results.json"
        result = (root / path).read_bytes()
        require(output["path"] == f"rehearsal-{seed}/results.json" and
                pin(result) == output["sha256"] and len(result) == output["bytes"], "changed ballots")
        row = decode(result)
        require(row["seed"] == seed and row["source"] == SOURCE and row["schema"] == "pelican-dialogue/v1"
                and row["attempts"] == row["size"] * row["rounds"] and row["calls_to_models"] == 0,
                "changed rehearsal")
        run = h.add(str(seed), "rehearsal", f"{receipt}#{pin(raw)}",
                    facts=dict(job=job, started=record["startedAt"], finished=record["finishedAt"],
                               limit_bytes=record["limits"]["memoryLimitBytes"], peak_bytes=step["peakMemoryBytes"],
                               peak_measure=step["peakMemoryMeasure"], elapsed_seconds=step["wallSeconds"],
                               **{k:v for k,v in row.items() if k not in ("original","alternate","native")}))
        origin = f"{path}#{output['sha256']}"
        a, b = row["original"], row["alternate"]
        for name, view in [("original",a), ("alternate",b)]:
            require(len(view["spreads"]) == 12 and sum(view["counts"].values()) ==
                    (view["stop"]-view["policy"]["first"]) * row["size"] and
                    sum(sum(s["votes"].values()) for s in view["spreads"]) == view["counts"]["selected"],
                    "ballot counts disagree")
            h.add(f"{seed}/{name}", "policy", origin, links=[("from",run,name)], mode="derived",
                  facts={k:v for k,v in view.items() if k != "spreads"})
        changed = []
        for index, (one, two) in enumerate(zip(a["spreads"], b["spreads"]), 1):
            for spread in (one, two):
                votes = spread["votes"]
                require(spread["page"] == index and spread["prop"] == max(votes, key=votes.get, default=None),
                        "wrong winner or page")
                # Canonical JSON sorts object keys. Preserve the insertion
                # order that the tally used to break ties as an explicit list.
                spread["first_seen"] = list(votes)
            change = one["prop"] != two["prop"]
            if change:
                changed.append(index)
            h.add(f"{seed}/page-{index}", "page", origin, mode="derived",
                  facts=dict(page=index, changed=change, original=one, alternate=two),
                  links=[("from", f"{seed}/{name}", "votes") for name in ("original","alternate")])
        require(changed == row["changed"], "page changes disagree")
    return h


def assess(h):
    return h.review(dict(kind="page",field="changed",op="eq",value=True),
                    reviewer="studio analyst", cites=[["17/page-4","alternate"], ["17/page-11","original"]],
                    interpretation="The two ballot rules selected different props on 37 of 48 pages. "
                                   "Check which votes disappeared before choosing a rule.",
                    challenge="The review window, support threshold and peer requirement all changed. "
                              "The rehearsal has no reader ratings.",
                    experiment="Hold the replies fixed and vary each condition separately. "
                               "Compare the same twelve page numbers across seeds.")
