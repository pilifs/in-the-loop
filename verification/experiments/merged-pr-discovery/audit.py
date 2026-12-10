"""Reopen the commissioned exports, independent censuses, original reviews and provider replays."""
import argparse
import collections
import contextlib
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/"llm-dlc/tools"))
import merge_discovery as collector
from merge_provider import GitHub, digest, instant, save, utc
import controls
import catalog as catalogs

START = "2026-11-01T00:00:00Z"
DEC = "2026-12-01T00:00:00Z"
EMPTY_END = "2026-11-01T00:01:00Z"
SOURCES = HERE / "sources"


def load(path):
    return json.loads(path.read_bytes())


def provider(name):
    return GitHub(replay=SOURCES/(name+".json"))


def content(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select(doc):
    return {k: doc[k] for k in ("population","ids","rosterDigest","unresolvedPins","branches","updateWatermark",
                                 "lastCompleteFrontier","enrollmentReceipt","intervalCoverage")}


def json_git(rev, path):
    data=subprocess.check_output(["git","show",f"{rev}:{path}"],cwd=ROOT)
    return json.loads(data), hashlib.sha256(data).hexdigest()


def u57(base, original_events):
    cases={}
    for variant in ("confirmed", "provider-failed", "zero-of-one"):
        private=base/("u57-"+variant)
        j=collector.Journal(private/"events.sqlite",True)
        with contextlib.closing(j):
            with j.ledger.transaction():
                for event in original_events:
                    j.ledger.insert_event(event,[])
            p=provider("core-empty")
            key=next(k for k in p.tape["reads"] if k.startswith("/search/"))
            row=p.tape["reads"][key]
            assert row["data"]=={"total":0,"rows":[],"incomplete":False,"next":None}
            if variant=="provider-failed":
                row.pop("data")
                row["failure"]="injected upstream 503 before any search rows were returned"
            elif variant=="zero-of-one":
                row["data"]["total"]=1
            recorded=private/"input.json"
            save(recorded,p.tape)
            command=[sys.executable,str(ROOT/"llm-dlc/tools/merge_discovery.py"),"--state",str(private),"reconcile",
                     "3037907","--start",START,"--end",EMPTY_END,"--replay",str(recorded)]
            cli=subprocess.run(command,capture_output=True,text=True,cwd=ROOT)
            assert cli.returncode==(0 if variant=="confirmed" else 2),cli.stderr
            result=json.loads(cli.stdout)
            v=collector.view(j.events(3037907),START,EMPTY_END,result["finishedAt"])
            ok=variant=="confirmed"
            assert result["complete"]==ok and result.get("confirmed")== (0 if ok else None)
            assert v["lastCompleteFrontier"]==(EMPTY_END if ok else START) and v["pinnedRate"] is None
            assert ok or result["source"]==key
            cases[variant]={"command":"reconcile","exit":cli.returncode,"read":result["id"],"source":key,"sourceObservation":digest(row),"rows":v["population"],
                            "confirmed":result.get("confirmed"),"rate":v["pinnedRate"],"frontier":v["lastCompleteFrontier"],
                            "reason":result.get("reason")}
    return cases


def run_twice(j, p, ident, operation, **params):
    class Stop(Exception): pass
    def stop(point):
        if point==stage:
            raise Stop
    for stage in ("before-cursor","after-cursor"):
        p.refs.clear()
        try:collector.run_read(j,p,ident,operation,interrupt=stop,**params)
        except Stop:pass
        else:raise AssertionError(f"{operation} missed {stage}")
        complete=collector.successful(j.events(ident),operation)
        assert any(e["at"]==p.started for e in complete)==(stage=="after-cursor")
        # Drop all in-process state and reopen the stored journal after each stop.
        path=j.db.execute("PRAGMA database_list").fetchone()[2]
        j.close()
        j=collector.Journal(Path(path),True)
    before=j.events(ident)
    done=collector.run_read(j,p,ident,operation,**params)
    assert done["complete"] and j.events(ident)==before
    return j,done


def audit_repo(base, short, ident, study, activation):
    out=HERE/short
    manifest=load(out/"manifest.json")
    roster=load(out/"roster.json")
    cat=load(out/"catalog.json")
    original=collector.Journal(base/(short+"-restored.sqlite"),True)
    with contextlib.closing(original):
        assert collector.restore(original,out,manifest["snapshotDigest"])["restored"]>0
        assert collector.restore(original,out,manifest["snapshotDigest"])["restored"]==0
        events=original.events(ident)
        v=collector.view(events,START,DEC,roster["asOf"],cat)
        assert v==roster and collector.markdown(v)==(out/"roster.md").read_text()
        assert v["lastCompleteFrontier"]==activation
        all_pilot=collector.within(collector.groups(events),START,activation)
        scan_pins={n:([e["facts"]["pin"]["before"],e["facts"]["pin"]["after"]] if e["facts"]["pin"] else None)
                   for n,e in all_pilot.items()}
        assert catalogs.build(ident,v["currentName"],scan_pins)==cat
        found=collector.within(collector.groups(events),START,DEC)
        census={p["number"]:p["merged_at"] for p in study["november_pr_metadata"]}
        assert {n:e["facts"]["mergedAt"] for n,e in found.items()}==census
        assert v["intervalCoverage"]["confirmed"]==study["counts"]["2026-11"]
        assert v["intervalCoverage"]["missing"]==v["intervalCoverage"]["extra"]==[]
        if short=="core":
            assert v["branches"]=={"3.x":17,"2.x":5,"2.21":5,"3.1":4,"3.3":1,"2.18":1}
            assert not v["unresolvedPins"]
            assert {1846,1847}<=found.keys() and found[1846]["aggregate"]!=found[1847]["aggregate"]
        source_packets={}
        for path in SOURCES.glob(short+"-*.json"):
            for k,r in load(path)["reads"].items():
                source_packets[k,digest(r)]=r
        for ev in events:
            refs=ev.get("source")
            if isinstance(refs,dict):refs=[refs]
            for ref in [*(refs if isinstance(refs,list) else []),*ev.get("sources",[]),*ev.get("pages",[])]:
                response=source_packets[ref["key"],ref["sha256"]]
                assert response["at"]==ref["at"] and len(response["responseSha256"])==64
        imports=set();later=set()
        for r in v["rows"]:
            for review in r["reviews"]:
                doc,sha=json_git(review["sourceRevision"],review["path"])
                assert sha==review["sha256"] and [doc["revisions"][k] for k in ("parent","fix")]==review["pair"]
                assert review["pairMatches"]==(r["comparison"]==review["pair"])
                if review["cohort"]=="selection-study import":
                    assert review["pairMatches"]
                    imports.add(r["number"])
                else:later.add(r["number"])
        assert imports==set(study["november_prs_with_existing_top_level_published_review"])
        assert set(manifest["implementation"]) == {"llm-dlc/tools/" + n for n in
                                                   ("merge_discovery.py","merge_provider.py","project_pr.py","writer_ledger.py")}
        for name,fact in manifest["implementation"].items():
            raw=subprocess.check_output(["git","show",manifest["revision"]+":"+name],cwd=ROOT)
            assert hashlib.sha256(raw).hexdigest()==fact
        assert not subprocess.check_output(["git","diff","--name-only",catalogs.CUTOFF,manifest["revision"],"--","verification/jobs"],cwd=ROOT)
        catch=collector.view(events,DEC,activation,roster["asOf"],cat)
        assert catch["intervalCoverage"]["complete"]
        assert collector.markdown(catch)==(HERE/(short+"-catchup.md")).read_text()
        assert not original.db.execute("SELECT count(*) FROM deliveries").fetchone()[0]
        assert not original.db.execute("SELECT count(*) FROM commands").fetchone()[0]
        actions=[e for e in events if e["kind"]=="MergeOperatorAction"]
        starts=[e for e in events if e["kind"]=="MergeReadStarted" and e.get("afterAction")==actions[-1]["id"]]
        assert starts and actions[-1]["reads"]["reconcile"]
        # A field missing from the observed snapshot must remain visible on a fresh read.
        known=[r["number"] for r in v["rows"] if r["exposure"]["status"]=="known prior review or exposure"]
        replay=collector.Journal(base/(short+"-replay.sqlite"),True)
        p=provider(short+"-enroll")
        collector.enroll(replay,p,roster["enrollment"]["originalName"],START,roster["enrollment"]["mode"],900,300)
        replay,poll=run_twice(replay,provider(short+"-poll"),ident,"poll",size=100)
        try:
            after_poll=replay.events(ident)
            empties=u57(base,after_poll) if short=="core" else None
            if short=="core":
                collector.run_read(replay,provider("core-empty"),ident,"reconcile",start=START,end=EMPTY_END)
            nov=collector.run_read(replay,provider(short+"-november"),ident,"reconcile",start=START,end=DEC)
            replay,dec=run_twice(replay,provider(short+"-catchup"),ident,"reconcile",start=DEC,end=activation)
            for action in actions:
                retained=collector.operator(replay,ident,action["action"],action["at"],action["reason"],action["start"],action["end"])
                assert retained==action
            collector.run_read(replay,provider(short+"-after-action"),ident,"reconcile",start=DEC,end=activation)
            assert replay.events(ident)==events
            projected=collector.view(replay.events(ident),START,DEC,roster["asOf"],cat)
            assert projected==v
            assert projected["lastCompleteFrontier"]==activation and projected["updateWatermark"]==v["updateWatermark"]
            assert nov["complete"] and dec["complete"] and set(poll["observations"])=={str(n) for n in collector.groups(events)}
        finally:
            replay.close()
        summary={"snapshotDigest":manifest["snapshotDigest"],"productRevision":manifest["revision"],"november":select(v),
                 "catchup":select(catch),"selectionStudy":{"observedAt":next(q["retrieved_at"] for q in study["queries"] if q["period"]=="2026-11"),
                 "identityAndTimestampMatches":len(census),"missing":[],"extra":[]},
                 "studyImports":sorted(imports),"laterReviewedPRs":sorted(later),"priorExposureOrReview":known,
                 "remainingColdUnestablished":[n for n in v["ids"] if n not in known],
                 "observedLogicalMerges":len(collector.groups(events)),"primaryPages":len(poll["pages"]),
                 "initialProviderReads":len(provider(short+"-poll").tape["reads"]),
                 "closedRowsSinceOverlap":poll["closedRows"],"listingInversions":len(poll["orderingInversions"]),
                 "unmergedOrOverlappingListingRows":poll["closedRows"]-len(poll["observations"]),
                 "actions":[{"action":e["action"],"id":e["id"],"reads":e["reads"]} for e in actions],
                 "nextReadAfterAction":starts[-1]["cause"],"freshRestoreAndRepeatedRestore":True,
                 "replayedUpdateAndCatchupAtBothCursorBoundaries":True,"paidStarts":0,"proofJobs":0}
        # A bounded continuation is captured separately so the commissioning input stays frozen for 07.
        if (SOURCES/(short+"-continuation-poll.json")).exists():
            resumed=collector.run_read(original,provider(short+"-continuation-poll"),ident,"poll",size=100)
            assert resumed["complete"] and resumed["since"]==utc(instant(v["updateWatermark"])-dt.timedelta(seconds=300))
            next_edge=resumed["watermark"]
            more=collector.run_read(original,provider(short+"-continuation-window"),ident,"reconcile",start=activation,end=next_edge)
            assert more["complete"]
            summary["continuation"]={"from":activation,"updateScanFrom":resumed["since"],"newWatermark":next_edge,
                                     "completeThrough":collector.view(original.events(ident),activation,next_edge,more["finishedAt"])["lastCompleteFrontier"],
                                     "confirmed":more["confirmed"],"read":more["id"],"missing":more["missing"],"extra":more["extra"]}
        return summary,empties


def audit():
    s=load(ROOT/catalogs.STUDY)
    activation=provider("core-poll").started
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        assert controls.exercises(p)==load(HERE/"controls.json")
        sources={path.name:content(path) for path in sorted(SOURCES.glob("*.json"))}
        answer={"schema":"merged-pr-discovery-commission/v1","activation":activation,"sources":sources,
                "controlsSha256":content(HERE/"controls.json"),"studySha256":content(ROOT/catalogs.STUDY),"repositories":{}}
        stop=load(HERE/"first-read.json")
        failed=stop["outcome"]
        packet=load(HERE/stop["source"])["reads"][failed["source"]]
        rows=packet["data"]["rows"]
        inversions=[(a["number"],b["number"]) for a,b in zip(rows,rows[1:]) if a["updated"]<b["updated"]]
        assert inversions and not failed["complete"] and stop["started"]["cause"]==failed["cause"]
        answer["firstRead"]={"outcome":failed["id"],"source":failed["source"],"orderInversions":inversions,
                             "nextAction":stop["nextAction"]}
        for name,ident in (("core",3037907),("databind",3038937)):
            study=next(r for r in s["repositories"] if r["repository"]=="FasterXML/jackson-"+name)
            result,empty=audit_repo(p,name,ident,study,activation)
            answer["repositories"][name]=result
            if empty: answer["emptyWindow"]=empty
    return answer


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--write",action="store_true");a=p.parse_args()
    with patch("merge_provider.subprocess.run", wraps=subprocess.run) as runner:
        result=audit()
        assert not any(c.args and c.args[0][0]=="gh" for c in runner.call_args_list)
    output=HERE/"results.json"
    if a.write:save(output,result)
    elif load(output)!=json.loads(json.dumps(result)):raise SystemExit("retained commissioning receipt differs from replay")
    print("99 November identities and merge times, ten prior review pairs, both exports, both cursor boundaries and U57 verified.")
