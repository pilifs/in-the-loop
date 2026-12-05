"""Compute actual durations separately from allocation, warm reuse and model-token accounting."""
from datetime import datetime
import json
from collect import write
from deployment import HERE, ROOT


def time(s):
    return datetime.fromisoformat(s.replace("Z","+00:00").replace(" UTC","+00:00"))


def elapsed(start,end):
    return round((time(end)-time(start)).total_seconds(),1)


def account(group,jobs,start):
    records=[j for j in jobs if j.get("finishedAt")]
    complete=[j for j in records if j.get("cpuSeconds") is not None]
    waits=[max(0,elapsed(j["sourceCommittedAt"],j["startedAt"])) for j in records if j.get("sourceCommittedAt")]
    times=[]
    for j in records:
        if not j.get("measurement"):continue
        r=json.loads((ROOT/j["measurement"]).read_bytes())
        for side,s in r.get("sides",{}).items():
            original=sum(c["seconds"] for c in s.get("calls",[]))
            repeats=sum(c["seconds"] for c in s.get("jvmReplays",[]))
            checkers=sum(c["seconds"] for e in ("stock","native") for c in s.get(e,{}).values())
            times.append({"position":j["position"],"side":side,"originalJVMSeconds":round(original,3),
                          "replaySeconds":round(repeats,3),"checkerSeconds":round(checkers,3),
                          "exceeded120sCumulative":original+repeats+checkers>120})
    return {"rows":len(jobs),"collected":len(records),"sourceStart":start,
            "throughLatestCollectedSeconds":elapsed(start,max((r["finishedAt"] for r in records),key=time)) if records and start else None,
            "wallSeconds":round(sum(r['wallSeconds'] or 0 for r in records),2),"cpuSeconds":round(sum(r['cpuSeconds'] for r in complete),2),
            "maxPeakBytes":max((r.get('peakMemoryBytes') or 0 for r in records),default=0),
            "enforcedMemoryLimitsBytes":sorted({r["runnerLimits"]["memoryLimitBytes"] for r in records if r.get("runnerLimits") and r["runnerLimits"].get("memoryLimitBytes") is not None}),
            "peaksAboveFourGiB":[r["job"] for r in records if (r.get("peakMemoryBytes") or 0)>4*1024**3],
            "maxQueueSecondsFromCommit":max(waits,default=None),"sumQueueSecondsFromCommit":round(sum(waits),1),
            "invocations":times,"over120sCumulativeSides":sum(t['exceeded120sCumulative'] for t in times)}


def build():
    jobs=json.loads((HERE/"jobs.json").read_bytes()); sources=json.loads((HERE/"first/ordinary-costs.json").read_bytes())["positions"]
    out={"method":"Queue waiting runs from the commit making a job available to the runner's start. Parallel queue and step times are summed only where labeled. Model CPU, per-PR A/B tokens and original cold OS page-cache state were not metered.",
         "arms":{}}
    for key,start in (("conventional","2026-12-05T01:45:55Z"),("stock","2026-12-05T01:46:08Z")):
        out["arms"][key]=account(key,jobs[key],start)
    for group in ("guided","matched","reproduction","assurance","calibration","adaptive-conventional","adaptive-stock"):
        if group in jobs:out["arms"][group]=account(group,jobs[group],None)
    historical=json.loads((HERE/"first/ordinary-executions.json").read_bytes())
    whole=[a for r in historical for a in r["attempts"]]
    first=[r["attempts"][0] for r in historical if r["attempts"]]
    out["arms"]["ordinary"]={"firstVerificationJobs":len(first),"firstJobWallSeconds":round(sum(a['wallSeconds'] for a in first),2),
                            "firstJobCPUSeconds":round(sum(a['cpuSeconds'] for a in first),2),
                            "allVerificationJobs":len(whole),"allJobWallSeconds":round(sum(a['wallSeconds'] for a in whole),2),
                            "allJobCPUSeconds":round(sum(a['cpuSeconds'] for a in whole),2)}
    phases=[p for row in sources for p in row["phases"]]
    legs=[leg for p in phases for leg in p["legs"] if leg.get("started") and leg.get("ended")]
    meters={p["meter"]["session"]:p["meter"]["usage"] for p in phases if p.get("meter")}
    out["arms"]["ordinary"].update(phaseCount=len(phases),meteredSessions=len(meters),wholePhaseCents=sum(p["reportedCents"] or 0 for p in phases),
        wholeSessionTokens={k:sum((m or {}).get(k,0) for m in meters.values()) for k in ("input_tokens","output_tokens","cache_read_input_tokens","cache_creation_input_tokens")},
        phaseActiveWallSeconds=round(sum(elapsed(l["started"],l["ended"]) for l in legs),1),
        campaignElapsedAcrossWorkerLegs=elapsed(min((l["started"] for l in legs),key=time),max((l["ended"] for l in legs),key=time)))
    return out


if __name__=="__main__":write(HERE/"resources.json",build())
