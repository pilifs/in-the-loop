"""Read the collected jobs once, publish via the standard writer and compare successive generations."""
import argparse
import json
from pathlib import Path
import sys

from register import HERE, ROOT, KEY, PINS, pin
import project_evidence as evidence
import project_pr
import project_review


def evaluate(view, *, publish):
    scores = []
    for n in (1,3,4,5,7,8,9,10,11,13,19,20):
        pair = project_pr.lookup(ROOT,PINS[n-1]["url"],PINS[n-1]["merge"],KEY)
        case = ROOT/project_pr.folder(pair)
        owner = (ROOT/pair["setup"]["record"]).parent
        family = {name:pin(owner/name)["sha256"] for name in ("input-lock.json","setup-record.json","setup-record.md")}
        if publish:
            handoff = evidence.write_handoff(ROOT,pair,view)
            if Path(handoff).name != "handoff.json":
                raise ValueError(evidence.load(ROOT/handoff)["firstBlocker"])
            first = project_review.publish(ROOT,pair,view)
            hashes = {name:pin(case/name)["sha256"] for name in ("review.json","review.md")}
            review = project_review.publish(ROOT,pair,view)
            if first != review or any(pin(case/name)["sha256"] != value for name,value in hashes.items()):
                raise ValueError(f"{pair['url']}: identical receipts produced different reviews")
        else:
            review = evidence.load(case/"review.json")
        if {name:pin(owner/name)["sha256"] for name in family} != family:
            raise ValueError(f"{pair['url']}: member publication changed family setup evidence")
        scores.append({"position":n,"url":pair["url"],"review":pin(case/"review.json"),"markdown":pin(case/"review.md"),
                       "plan":pin(case/"plan.json"),"family":family,"primary":review["primaryOutcome"],
                       "results":[{"claim":r["claim"],"profile":r["profile"],"job":r.get("job"),"firstOperation":r.get("firstOperation"),
                                   "sides":{s:v.get("status") for s,v in r.get("sides",{}).items()}}
                                  for r in review["firstEvidence"]["results"]]})
        print(n, scores[-1]["primary"], scores[-1]["results"],flush=True)
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish",action="store_true")
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    scores = evaluate(evidence.job_setup.queue_view() if args.publish else {},publish=args.publish)
    if args.record:
        evidence.write(HERE/"reviews.json",scores)
