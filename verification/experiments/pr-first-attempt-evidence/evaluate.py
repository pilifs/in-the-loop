"""Read the collected jobs once, publish via the standard writer and compare successive generations."""
import argparse
import copy
import json
from pathlib import Path
import sys

from register import HERE, ROOT, KEY, PINS, pin
import project_evidence as evidence
import project_pr
import project_review
import project_first_evidence as qualifiers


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


def controls(scores):
    """Challenge the qualifier after the collector check so a digest failure cannot mask an observer failure."""
    def example(n,profile):
        score = next(r for r in scores if r["position"]==n)
        plan = evidence.load(ROOT/score["plan"]["path"])
        rule = next(r for r in plan["firstEvidence"]["rules"] if r["profile"]==profile)
        item = rule["collector"]
        source = evidence.JobOutput(ROOT,item["job"])
        return rule,json.loads(source.output(item["output"])),source.receipt
    result = {}
    rule,raw,receipt = example(7,"finite-selector/v1")
    for fault in ("missing selector","duplicate selector","missing side","different deployment","empty population"):
        data = copy.deepcopy(raw)
        if fault=="missing side":
            del data["sides"]["parent"]
        elif fault=="different deployment":
            data["sides"]["parent"]["orderedArchives"] = data["sides"]["fix"]["orderedArchives"]
        else:
            call = data["sides"]["parent"]["calls"][0]
            rows = [s for s in call["stdout"].splitlines() if s.startswith("scenario=")]
            call["stdout"] = "\n".join([] if fault=="empty population" else rows[:-1]+([rows[0]] if fault=="duplicate selector" else []))
        sides = qualifiers.finite(ROOT,rule,data,receipt)
        assert sides["parent"]["status"]=="incomplete" and sides["fix"]["status"]=="complete"
        result[fault] = sides["parent"]["firstOperation"]
    unknown = copy.deepcopy(raw)
    del unknown["sides"]["parent"]["native"]["property"]["libTree"]
    held = qualifiers.finite(ROOT,rule,unknown,receipt)["parent"]["strict"]
    recovered = qualifiers.finite(ROOT,{**rule,"nativeRechecks":{"parent":rule["collector"]}},unknown,receipt,
                                   view={"jobs":[{"id":receipt["id"],"result":{"where":"collected"}}]})["parent"]["strict"]
    assert held["soundness"]=="withheld" and recovered["soundness"]=="rechecked"
    result["checker soundness fixture"] = {"original":held["nativeHistorical"]["status"],"withheld":held["reason"],
                                            "recheck":recovered["recheck"]}
    for n,profile,wrong in ((13,"signed-offset/v1","isEmpty(Ljava/lang/CharSequence;)Z"),
                             (20,"nested-search/v1","com/google/common/primitives/Ints.indexOf:([IIII)I")):
        rule,raw,receipt = example(n,profile)
        mutations = {"another method":({**rule,"method":wrong},raw),
                     "swapped revision":({**rule,"revisions":{**rule["revisions"],"fix":rule["revisions"]["parent"]}},raw)}
        if n==20:
            variant = copy.deepcopy(raw)
            variant["originals"]["fix"]["result"] = variant["seeds"][rule["variant"]]["result"]
            mutations["altered last-candidate loop"] = rule,variant
        for what,(changed,data) in mutations.items():
            side = qualifiers.bytecode(ROOT,changed,data,receipt)["fix"]
            assert side["status"]=="incomplete"
            result[f"{profile} {what}"] = side["firstOperation"]
    for row in scores:
        case = (ROOT/row["plan"]["path"]).parent
        if (case/"launch.json").is_file():
            from project_call_path import preflight, Problem
            registered,pair = evidence.load(case/"launch.json"),evidence.load(case/"comparison.json")
            checks = {"positive":preflight(ROOT,registered,pair)["admitted"]}
            for what in ("missing role","wrong provider"):
                wrong = copy.deepcopy(registered)
                if what=="missing role":
                    wrong["roles"]["observation"]["receipt"] = "verification/readiness/receipts/absent-control.json"
                else:
                    next(iter(wrong["providers"]["parent"].values()))["index"]=len(wrong["deployments"]["parent"])
                try:
                    preflight(ROOT,wrong,pair)
                except Problem as exc:
                    checks[what] = str(exc)
                else:
                    raise AssertionError(what)
            result[row["url"]] = checks
        report = evidence.load(case/"review.json")
        if ch := report["firstEvidence"].get("observerChallenge"):
            assert ch["status"]=="distinguished"
            result[ch["profile"]] = {key:ch[key] for key in ("observations","boundary","remainingQuestion")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish",action="store_true")
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    scores = evaluate(evidence.job_setup.queue_view() if args.publish else {},publish=args.publish)
    if args.record:
        evidence.write(HERE/"reviews.json",scores)
        evidence.write(HERE/"controls.json",controls(scores))
