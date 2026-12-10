"""Deterministic provider faults through the supported collector, its actual resolver and writer ledger."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/"llm-dlc/tools"))
import merge_discovery as discovery
from merge_provider import GitHub, compact_files, digest, save

START = "2026-11-01T00:00:00Z"
END = "2026-12-01T00:00:00Z"
T1,T2,T3,T4,T5 = [f"2026-12-02T0{i}:00:00Z" for i in range(1,6)]
TIME = "2026-11-20T10:00:00Z"
NAME = "collector-fixture/old-name"
RENAMED = "collector-fixture/new-name"
ID = 7
A,B,C,D = [c*40 for c in "abcd"]


def tape(at, name=NAME):
    p = GitHub()
    p.replay = True
    p.started = p.tape["startedAt"] = at
    for k in ("/repos/" + name, f"/repositories/{ID}"):
        put(p,k,{"id":ID,"name":name})
    return p


def put(p, key, data):
    p.tape["reads"][key] = {"endpoint":key,"at":p.started,"data":data}


def detail(n, name=NAME, landing=B, updated=TIME, merged=TIME, count=1):
    c = {"oid":landing,"parents":{"totalCount":1,"nodes":[{"oid":A}]}, "history":{"nodes":[]}}
    return {"number":n,"title":f"Change {n}","state":"MERGED","merged":True,"mergedAt":merged,"updatedAt":updated,
            "url":f"https://github.com/{name}/pull/{n}","baseRefName":"maintenance" if n==2 else "main",
            "baseRefOid":A,"headRefOid":C,"changedFiles":1,"commits":{"totalCount":count},"mergeCommit":c}


def page(p, i, rows, following, details, size=2, name=NAME):
    k=f"/repositories/{ID}/pulls?state=closed&sort=updated&direction=desc&per_page={size}&page={i}"
    put(p,k,{"rows":[{"number":n, "updated":u, "merged":m,"repository":ID} for n,u,m in rows],"next":following})
    if details:
        ids=",".join(str(r["number"]) for r in details)
        put(p,f"details/{ID}/"+ids,{"name":name,"rows":details})
    return k


def search(p,start,end,items,incomplete=False,total=None):
    from datetime import timedelta
    from urllib.parse import quote
    from merge_provider import instant,utc
    last=utc(instant(end)-timedelta(seconds=1))
    name=p.tape["reads"][f"/repositories/{ID}"]["data"]["name"]
    q=quote(f"repo:{name} is:pr is:merged merged:{start}..{last}",safe="")
    k=f"/search/issues?q={q}&per_page=100&page=1"
    put(p,k,{"rows":[{"number":n,"merged":m,"url":f"https://github.com/{name}/pull/{n}"} for n,m in items],
             "total":len(items) if total is None else total,"next":None,"incomplete":incomplete})
    return k


def exercises(directory):
    db=directory/"events.sqlite"
    def connect(): return discovery.Journal(db,True)
    def read(j,at,start,end):
        return discovery.view(j.events(ID),start,end,at)
    j=connect()
    discovery.enroll(j,tape(T1),NAME,START,"execution",600,60)
    discovery.operator(j,ID,"pause-admission",T1,"unavailable runner and exhausted commissioning allowance")
    first=tape(T1)
    old="2026-10-05T00:00:00Z"
    lower="2026-10-01T00:00:00Z"
    page(first,1,[(1,TIME,TIME),(99,TIME,None)],2,[detail(1)])
    page(first,2,[(2,TIME,TIME),(3,TIME,old)],3,[detail(2),detail(3,merged=old)])
    page(first,3,[(4,lower,None)],None,[])
    class Interruption(Exception): pass
    def stop(which):
        def at(stage):
            if stage==which:raise Interruption
        return at
    for fault in ("before-cursor","after-cursor"):
        try: discovery.run_read(j,first,ID,"poll",size=2,interrupt=stop(fault))
        except Interruption: pass
        else:raise AssertionError("stop was not reached")
        j.close(); j=connect()
        current=read(j,T1,START,END)
        assert current["updateWatermark"]==(None if fault=="before-cursor" else T1)
        assert current["ids"]==[1,2] and len(discovery.groups(j.events(ID)))==3
    event=discovery.run_read(j,first,ID,"poll",size=2)
    assert event["closedRows"]==4 and set(event["observations"])=={"1","2","3"}
    assert not j.db.execute("SELECT count(*) FROM deliveries").fetchone()[0]
    controls={"restart":{"pass":event["id"],"distinctMergeReceipts":3,"novemberIds":[1,2],"equalTimestampPages":[1,2],
                         "closedUnmerged":99,"olderMergeEditedLater":3,"beforeSaveWatermark":None,"afterSaveWatermark":T1}}
    # Correct totals, wrong identities. No advancement until the late row is actually observed.
    enum=tape(T2)
    search(enum,START,END,[(1,TIME),(5,TIME)])
    gap=discovery.run_read(j,enum,ID,"reconcile",start=START,end=END)
    assert gap["missing"]==[5] and gap["extra"]==[2] and not gap["complete"]
    controls["sameTotalDifferentIds"]={k:gap[k] for k in ("id","missing","extra","complete")}
    # A partial page and a rate-limit response retain both clocks. A retry respects the provider deadline.
    broken=tape("2026-12-02T02:10:00Z"); k=page(broken,1,[(1,T2,TIME)],2,[])
    err=discovery.run_read(j,broken,ID,"poll",size=2)
    assert not err["complete"] and err["source"]==k
    wait=tape("2026-12-02T02:15:00Z")
    k=page(wait,1,[],None,[])
    wait.tape["reads"][k]={"at":wait.started,"failure":"GitHub read failed (HTTP 429)","retryAt":"2026-12-02T02:30:00Z"}
    rate=discovery.run_read(j,wait,ID,"poll",size=2)
    early=tape("2026-12-02T02:20:00Z")
    withheld=discovery.run_read(j,early,ID,"poll",size=2)
    assert withheld["retryAt"]==rate["retryAt"] and not early.refs
    controls["truncationAndThrottle"]={"truncated":err["id"],"throttled":rate["id"],"nextRead":withheld["retryAt"],
        "requestsBeforeBackoffExpired":len(early.refs),"watermark":read(j,T2,START,END)["updateWatermark"]}
    # A renamed repository returns new evidence under the old numeric key, including an ambiguous aggregate.
    newer=tape(T3,RENAMED)
    page(newer,1,[(1,T2,TIME),(5,T2,TIME)],2,[detail(1,RENAMED,D,T2),detail(5,RENAMED,B,T2,count=2)],name=RENAMED)
    page(newer,2,[(2,TIME,TIME)],None,[],name=RENAMED)
    resource="/repos/"+RENAMED
    file=compact_files([{"filename":"sample","status":"modified","sha":A,"patch":"+a","additions":1,"deletions":0}])
    put(newer,resource+"/pulls/5/files?per_page=100&page=1",file)
    put(newer,resource+"/commits/"+A,{"sha":A,"parents":[{"sha":D}]})
    for base in (A,D):
        put(newer,resource+f"/compare/{base}...{B}",{"merge_base_commit":{"sha":base},"files":file})
    upd=discovery.run_read(j,newer,ID,"poll",size=2)
    assert upd["complete"]
    v=read(j,T3,START,END)
    assert v["ids"]==[1,2,5] and v["unresolvedPins"]==[5] and "ambiguous" in v["rows"][-1]["blocker"]["reason"]
    r=v["rows"][0]
    assert r["originalLocator"].endswith("old-name/pull/1") and r["locator"].endswith("new-name/pull/1")
    assert r["supersedes"]==event["observations"]["1"] and len(discovery.groups(j.events(ID))[1])==2
    old_review={"entries":{"1":{"reviews":[{"pair":[A,B],"cohort":"import","url":"test","path":"prior"}]}}}
    assert not discovery.view(j.events(ID),START,END,T3,old_review)["rows"][0]["reviews"][0]["pairMatches"]
    controls["renameAndCorrection"]={"identity":r["identity"],"first":r["supersedes"],"superseding":r["receipt"],
                                     "originalPair":[A,B],"currentPair":r["comparison"],"oldImportMatches":False,
                                     "ambiguous":v["rows"][-1]["blocker"],"lateIdentity":5}
    verified=tape(T4,RENAMED); search(verified,START,END,[(n,TIME) for n in (1,2,5)])
    reset=discovery.run_read(j,verified,ID,"reconcile",start=START,end=END)
    assert reset["complete"] and read(j,T4,START,END)["lastCompleteFrontier"]==END
    fixed=tape(T5,RENAMED)
    page(fixed,1,[(5,T5,TIME)],None,[detail(5,RENAMED,B,T5)],name=RENAMED)
    discovery.run_read(j,fixed,ID,"poll",size=2)
    assert read(j,T5,START,END)["lastCompleteFrontier"]==START
    check=tape("2026-12-02T05:10:00Z",RENAMED);search(check,START,END,[(n,TIME) for n in (1,2,5)])
    recovered=discovery.run_read(j,check,ID,"reconcile",start=START,end=END)
    assert recovered["complete"] and not read(j,check.started,START,END)["unresolvedPins"]
    discovery.operator(j,ID,"reserve",check.started,"independent prospective assessment",START,END)
    discovery.operator(j,ID,"resume",check.started,"operator reopened admissions")
    latest=read(j,check.started,START,END)
    assert all(r["consumerDisposition"]=="reserved" for r in latest["rows"])
    assert all(r["consumerDisposition"]=="paused" for r in read(j,T3,START,END)["rows"])
    controls["lateRecovery"]={"reconciled":recovered["id"],"frontier":latest["lastCompleteFrontier"],
                              "observationGenerations":{str(n):len(es) for n,es in discovery.groups(j.events(ID)).items()},
                              "reservedAfterResume":latest["ids"],"consumerDeliveries":j.db.execute("SELECT count(*) FROM deliveries").fetchone()[0]}
    j.close()
    return controls


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path);a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp: answer=exercises(Path(tmp))
    if a.out: save(a.out,answer)
    else: print(json.dumps(answer,indent=2))
