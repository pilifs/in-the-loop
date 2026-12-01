"""Matched event replay through the policy used by brief_queue.next. Stage times are never inferred from CPU time."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "llm-dlc/tools"))
import proof_line


def run(cases, policy, unit):
    rows = [dict(name=c["name"], case=c["case"], index=i, age=i, stage="generate", active=False, at=0,
                 wait={s: 0 for s in proof_line.STAGES}, resourceWait=0, spec=c) for i,c in enumerate(cases)]
    stages = proof_line.STAGES
    time = idle = work = max_ready = peak = 0
    ledger, events = {}, []
    while any("result" not in r for r in rows):
        for r in rows:
            if not r["active"] or r["end"] != time:
                continue
            stage = r["stage"]
            r["active"] = False
            events.append([time, r["name"], stage, "finish"])
            if r["spec"].get("stop") == stage:
                r.update(result="blocked", latency=time)
            elif stage == "domain":
                r.update(result="reported", latency=time)
            else:
                r.update(stage=stages[stages.index(stage)+1], at=time)
        available = [r for r in rows if "result" not in r]
        while available:
            choice, why = proof_line.choose(available, policy, ledger)
            max_ready = max(max_ready, ledger["ready"])
            if not choice:
                break
            duration = choice["spec"]["times"][stages.index(choice["stage"])]
            choice.update(active=True, end=time+duration)
            work += duration
            events.append([time, choice["name"], choice["stage"], "start"])
        live = [r for r in available if r["active"]]
        peak = max(peak, len(live))
        if not live:
            for r in available:
                r.update(result="never-started", latency=time)
            break
        step = min(r["end"] for r in live) - time
        domain = sum(r["stage"] == "domain" for r in live)
        if not any(r["stage"] == "domain" and not r["active"] for r in available):
            idle += (policy["domain"] - domain) * step
        for r in available:
            if not r["active"]:
                r["wait"][r["stage"]] += step
                if len(live) >= policy["sessions"]:
                    r["resourceWait"] += step
        time += step
    reports = [r for r in rows if r["result"]=="reported"]
    formal = sum(r["spec"].get("formal",0) for r in reports)
    return {"unit":unit,"elapsed":time,"summedService":work,"submitted":len(cases),"qualifiedReports":len(reports),
            "formalClaims":formal,"reportsPerHour":3600*len(reports)/time if unit=="seconds" and time else None,
            "formalClaimsPerHour":3600*formal/time if unit=="seconds" and time else None,
            "firstReport": min((r["latency"] for r in reports),default=None),"idleDomainNoInput":idle,
            "peakReady":max_ready,"peakControllers":peak,"peakCPU":peak*policy["sessionCPUs"],
            "peakReservedGiB":peak*policy["sessionGiB"], "events":events,
            "cases":[{"case":r["name"],"disposition":r["result"],"latency":r["latency"],"stageWait":r["wait"],
                      "sessionWait":r["resourceWait"],"evidence":r["spec"].get("evidence")} for r in rows]}


def compare(cases, unit):
    policy = proof_line.configured({})
    return {mode:run(cases,{**policy,"mode":mode},unit) for mode in ("serial","pipeline")}


def fixture():
    return [{"case":f"verification/projects/project-{c}/fixture/1/pair","name":c,"times":[2,3,5],
             "evidence":"fixture-"+c,"formal":1} for c in "ABC"]


if __name__ == "__main__":
    docs = compare(fixture(), "ticks") if len(sys.argv)==1 else compare(json.loads(Path(sys.argv[1]).read_text()),"seconds")
    print(json.dumps(docs,indent=2))
