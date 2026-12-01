"""Matched event replay through the policy used by brief_queue.next. Stage times are never inferred from CPU time."""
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
    peak_resources = {"cpus": 0, "memoryGiB": 0, "downloads": 0, "spoolGiB": 0}
    def charge(row):
        base = {"cpus": policy["sessionCPUs"], "memoryGiB": policy["sessionGiB"], "downloads": 0,
                "spoolGiB": policy["sessionSpoolGiB"]}
        nested = row["spec"].get("resources", {}).get(row["stage"], {})
        return {k: v + nested.get(k, 0) for k, v in base.items()}
    while any("result" not in r for r in rows):
        for row in rows:
            if not row["active"] or row["end"] != time:
                continue
            stage = row["stage"]
            row["active"] = False
            events.append([time, row["name"], stage, "finish"])
            if stage == "publication":
                row.update(result=row["outcome"], latency=time)
            elif row["spec"].get("stop") == stage or stage == "domain":
                outcome = "blocked" if row["spec"].get("stop") == stage else "reported"
                pickup = row["spec"].get("collectionLag", 0)
                render = row["spec"].get("renderSeconds", 0)
                if pickup or render:
                    row.update(stage="publication", readyAt=time + pickup, proofFinished=time, outcome=outcome)
                else:
                    row.update(result=outcome, latency=time)
            else:
                row.update(stage=stages[stages.index(stage)+1], at=time)
        open_rows = [row for row in rows if "result" not in row]
        if not open_rows:
            break
        publishing = [row for row in open_rows if row["stage"] == "publication"]
        if not any(row["active"] for row in publishing):
            ready = [row for row in publishing if row["readyAt"] <= time]
            if ready:
                row = min(ready, key=lambda r: (r["readyAt"], r["age"]))
                render = row["spec"]["renderSeconds"]
                row.update(active=True, end=time+render, publicationQueue=time-row["readyAt"])
                events.append([time,row["name"],"publication","start"])
                work += render
        available = [row for row in open_rows if row["stage"] != "publication"]
        for row in available:
            row.pop("why", None)
        serial_wait = policy["mode"] == "serial" and open_rows[0]["stage"] == "publication"
        while available and not serial_wait:
            choice, _ = proof_line.choose(available, policy, ledger)
            max_ready = max(max_ready, ledger["ready"])
            if not choice:
                break
            occupants = [row for row in available if row["active"]] + [choice]
            total = {k: sum(charge(row)[k] for row in occupants) for k in peak_resources}
            excess = [k for k in total if total[k] > policy[k]]
            if excess:
                choice["why"] = "host capacity " + ", ".join(excess)
                continue
            for k, value in total.items():
                peak_resources[k] = max(peak_resources[k], value)
            duration = choice["spec"]["times"][stages.index(choice["stage"])]
            choice.update(active=True, end=time+duration)
            proof_line.charge_admission(ledger, policy, choice["name"] + "-" + choice["stage"], None)
            work += duration
            events.append([time, choice["name"], choice["stage"], "start"])
        live = [row for row in available if row["active"]]
        peak = max(peak, len(live))
        next_times = [row["end"] for row in open_rows if row["active"]]
        next_times += [row["readyAt"] for row in publishing if not row["active"] and row["readyAt"] > time]
        if not next_times:
            for row in open_rows:
                row.update(result="never-started", latency=time)
            break
        step = min(next_times) - time
        if not any(row["stage"] == "domain" and not row["active"] for row in available):
            idle += (policy["domain"] - sum(row["stage"] == "domain" for row in live)) * step
        for row in available:
            if not row["active"]:
                row["wait"][row["stage"]] += step
                if row.get("why") or len(live) >= policy["sessions"]:
                    row["resourceWait"] += step
        time += step
    reports = [r for r in rows if r["result"]=="reported"]
    formal = sum(r["spec"].get("formal",0) for r in reports)
    return {"unit":unit,"elapsed":time,"summedService":work,"submitted":len(cases),"qualifiedReports":len(reports),
            "formalClaims":formal,"reportsPerHour":3600*len(reports)/time if unit=="seconds" and time else None,
            "formalClaimsPerHour":3600*formal/time if unit=="seconds" and time else None,
            "firstReport": min((r["latency"] for r in reports),default=None),"idleDomainNoInput":idle,
            "peakReady":max_ready,"peakControllers":peak,"peakCPU":peak_resources["cpus"],
            "peakReservedGiB":peak_resources["memoryGiB"],"peakResources":peak_resources, "events":events,
            "modelAdmissions":ledger.get("starts", 0), "reservedModelCents":sum(ledger.get("charges", {}).values()),
            "cases":[{"case":r["name"],"disposition":r["result"],"latency":r["latency"],"stageWait":r["wait"],
                      "sessionWait":r["resourceWait"],"publicationLag":r["latency"]-r.get("proofFinished",r["latency"]),
                      "writerWait":r.get("publicationQueue",0),"evidence":r["spec"].get("evidence")} for r in rows]}


def compare(cases, unit):
    policy = proof_line.configured({})
    return {mode:run(cases,{**policy,"mode":mode},unit) for mode in ("serial","pipeline")}


def fixture():
    return [{"case":f"verification/projects/project-{c}/fixture/1/pair","name":c,"times":[2,3,5],
             "evidence":"fixture-"+c,"formal":1} for c in "ABC"]


if __name__ == "__main__":
    docs = compare(fixture(), "ticks") if len(sys.argv)==1 else compare(json.loads(Path(sys.argv[1]).read_text()),"seconds")
    print(json.dumps(docs,indent=2))
