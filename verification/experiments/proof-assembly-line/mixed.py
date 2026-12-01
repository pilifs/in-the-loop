"""Run the real list intake in an isolated queue and compare schedules against the collected job receipts."""
from __future__ import annotations

import contextlib
from datetime import datetime
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"llm-dlc/tools"))
import brief_queue
import project_pr
import replay


def stamp(raw):
    return datetime.fromisoformat(raw).timestamp()


def receipt(job):
    for checkout in (ROOT, ROOT.parent / "in-the-loop"):
        path=checkout / "verification/results" / job[:4] / job[4:6] / job[6:8] / job / "result.json"
        if path.exists():
            return path,json.loads(path.read_bytes())
    raise ValueError("missing collected receipt "+job)


def duration(r):
    return sum(float(s.get("wallSeconds") or 0) for s in r["steps"] if s["index"] > 0)


def receipt_for_map(path, row=None):
    data=json.loads(path.read_bytes())["rows"]
    key=row or next(iter(data))
    return receipt(data[key]["current"])[1]


def handovers(urls):
    # The live campaign's author supplied the frozen briefs. Use actual PR metadata and the ordinary
    # generation handoff, with a disposable jj repository as publication destination.
    real = project_pr.comparison
    timings={}
    def timed(url, get):
        start=time.monotonic()
        row=real(url,get)
        timings[url]=time.monotonic()-start
        return row
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        env={**os.environ,"JJ_USER":"Proof assembly fixture","JJ_EMAIL":"fixture@example.invalid"}
        def jj(*args):
            return subprocess.run(["jj",*args],cwd=root,env=env,capture_output=True,text=True,check=True)
        jj("git","init","--colocate")
        def commit(where, paths, title, body):
            if where != root:
                raise ValueError("trial admission escaped its isolated checkout")
            jj("commit","-m",title)
        listing=root/"urls.md";listing.write_text("# Mixed acceptance\n\n"+"\n".join(urls)+"\n")
        with patch.object(brief_queue,"commit",commit),patch.object(project_pr,"comparison",timed):
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                status=brief_queue.main(["prove",str(listing),"--json"],root=root)
            if status:
                raise ValueError("the public list intake failed")
            admitted=json.loads(out.getvalue())
            with brief_queue.locked(root) as data:
                entries=list(data["entries"])
                for entry in entries:
                    pair=json.loads((root/entry["project"]/"comparison.json").read_bytes())
                    prod=project_pr.lookup(ROOT,pair["url"])
                    if (prod["before"],prod["after"])!=(pair["before"],pair["after"]):
                        raise ValueError("public PR moved since the pinned submission")
                    start=time.monotonic()
                    doc=(ROOT/entry["project"]/"brief.md").read_text()
                    request = json.loads((root / pair["setup"]["request"]).read_bytes())
                    if request["cases"][0]["revisions"] != {"parent":prod["before"], "fix":prod["after"]}:
                        raise ValueError("freshly generated setup request changed the revision pair")
                    dest=root/entry["brief"]
                    dest.write_text(doc+"\nThis fresh queue placed the same pinned pair in `"+pair["setup"]["request"]+"`.\n")
                    jj("commit","-m","Record the author's pinned questions")
                    brief_queue.written_brief(root,data,entry)
                    timings[pair["url"]]+=time.monotonic()-start
            return admitted,timings


def run():
    folder=Path(__file__).parent
    urls=[line for line in (folder/"urls.md").read_text().splitlines() if line.startswith("https://")]
    saved=json.loads((folder/"handover.json").read_bytes())
    admitted,generation=saved["comparisons"],saved["generationSeconds"]
    cases, first, last, measured = [], [], [], {}
    cold_seconds = 0
    superseded_seconds = 0
    lag = {}
    occupied = set()
    publications = json.loads((folder/"publication.json").read_bytes())
    def measure_job(r):
        nonlocal cold_seconds
        if r["id"] not in occupied:
            cold_seconds += sum(s.get("wallSeconds", 0) for s in r["steps"] if s["index"] == 0)
            occupied.add(r["id"])
        if (r.get("collected") or {}).get("at"):
            lag[r["id"]] = stamp(r["collected"]["at"]) - stamp(r["finishedAt"])
        return duration(r)
    for row in admitted:
        url=row["url"];pair=project_pr.lookup(ROOT,url)
        directory=ROOT/project_pr.folder(pair)
        review=json.loads((directory/"review.json").read_bytes())
        request=json.loads((ROOT/pair["setup"]["request"]).read_bytes());name=request["batch"]
        pin=receipt_for_map(ROOT/"verification/batches"/(name+"-pin.json"))
        stages={"generate":generation[url],"setup":measure_job(pin),"domain":0}
        pin_map = json.loads((ROOT/"verification/batches"/(name+"-pin.json")).read_bytes())
        early = []
        for attempt in pin_map["rows"]["pin"]["history"][:-1]:
            prior = receipt(attempt["job"])[1]
            extra = measure_job(prior)
            stages["setup"] += extra
            superseded_seconds += extra
            early.append(prior["id"])
        ids=early+[pin["id"]]; attempts=review["attempts"]
        if (directory/"handoff.json").is_file():
            h=json.loads((directory/"handoff.json").read_bytes())
            for t in h["tasks"]:
                built=receipt(t["job"])[1]; ids.append(built["id"]); stages["setup"]+=measure_job(built)
                matches=sorted((ROOT.parent/"in-the-loop/verification/results/2026/12/01").glob("*resolve-"+t["receiptKey"][:12]+"*/result.json"))
                if not matches: raise ValueError("missing mixed resolution "+t["receiptKey"])
                resolution=json.loads(matches[-1].read_bytes());ids.append(resolution["id"]);stages["setup"]+=measure_job(resolution)
        for a in attempts:
            if a.get("status"):
                job=receipt(a["job"])[1];ids.append(job["id"]);stages["domain"]+=measure_job(job)
                if a is not attempts[-1]: superseded_seconds+=duration(job)
        counts=review["metrics"]["sideConclusions"]
        formal=counts.get("formal proof",0)+counts.get("qualified counterexample",0)
        qualified=bool(formal or counts.get("finite original JVM",0))
        evidence=__import__("hashlib").sha256((directory/"review.json").read_bytes()).hexdigest()
        case={"case":str(project_pr.folder(pair)),"name":url,"times":list(stages.values()),"formal":formal,"evidence":evidence,
              "resources":{"setup":{"cpus":1,"memoryGiB":1,"downloads":int(name.endswith("1434")),"spoolGiB":1},
                           "domain":{"cpus":3,"memoryGiB":6,"spoolGiB":1}}}
        case["collectionLag"] = lag.get(ids[-1], 0)
        case["renderSeconds"] = publications[url]["renderSeconds"]
        if not qualified: case["stop"]="setup"
        cases.append(case)
        finished=max(stamp(receipt(j)[1]["finishedAt"]) for j in ids)
        submitted=stamp(pair["submittedAt"]);first.append(submitted);last.append(finished)
        measured[url]={"elapsedSubmissionToLastReceiptSeconds":finished-submitted,"stagesSeconds":stages,
                       "elapsedSubmissionToReportSeconds":publications[url]["observedReportUnix"]-submitted,
                       "observedJobPeakMiB":max((receipt(i)[1].get("usage",{}).get("peakMemoryBytes") or 0) for i in ids)/2**20,
                       "sideConclusions":counts,"receiptIds":ids,"reportSha256":evidence}
    policy = replay.proof_line.configured({"cpus":12})
    settings = {"serial": {**policy,"mode":"serial"}, "pipeline": policy}
    for lane in replay.proof_line.STAGES:
        settings["two-"+lane] = {**policy, lane:2}
    schedules = {name: replay.run(cases, config, "seconds") for name,config in settings.items()}
    elapsed = max(last)-min(first)
    wall_reports = max(r["observedReportUnix"] for r in publications.values()) - min(first)
    count = schedules["pipeline"]["qualifiedReports"]
    formal = schedules["pipeline"]["formalClaims"]
    return {"policy":policy, "cache":"Identical PR-local input histories and captured original JARs in all policies. The shared checker is warm at the start of every replay.",
            "measurement":"Generation measures actual public metadata, the frozen author's brief handoff and local jj commits. Setup and proof use collected declared step wall times. The author worked in the implementing session.",
            "realElapsedToLastReceiptSeconds":elapsed,"wallTimeIncludesImplementationAndQueueWait":True,
            "realElapsedToLastReportSeconds":wall_reports, "actualQualifiedReportsPerHour":3600*count/wall_reports,
            "actualFormalSideConclusionsPerHour":3600*formal/wall_reports,
            "firstUsefulRealSeconds":min(stamp(receipt(j)[1]["finishedAt"]) for v in measured.values()
                        for j in v["receiptIds"][-1:] if v["sideConclusions"].get("formal proof"))-min(first),
            "firstQualifiedReportRealSeconds":min(publications[url]["observedReportUnix"] for url,r in measured.items()
                        if r["sideConclusions"].get("formal proof"))-min(first),
            "sharedColdCheckerBuildSeconds":cold_seconds,"supersededDeclaredStepSeconds":superseded_seconds,
            "collectionLagSeconds":lag,"proofRerunsFromProjectionConflicts":0,
            "real":measured,"schedules":schedules}


def check_original_publication():
    import hashlib
    import assembly_records
    import immutable
    receipts = []
    for url in (Path(__file__).parent/"urls.md").read_text().splitlines():
        if not url.startswith("https://"):
            continue
        pair = project_pr.lookup(ROOT, url)
        report = json.loads((ROOT / project_pr.folder(pair) / "review.json").read_bytes())
        for attempt in report["attempts"]:
            published, result = receipt(attempt["job"])
            if hashlib.sha256(published.read_bytes()).hexdigest() != attempt["receiptSha256"]:
                raise ValueError("collected receipt differs from its qualified report")
            original = Path(result["attempt"]["folder"]) / "result.json"
            if hashlib.sha256(original.read_bytes()).hexdigest() != result["collected"]["staged"]:
                raise ValueError("staged public receipt differs from the collector's commitment")
            receipts.append((original, result))
    manifests = []
    for order in (receipts, list(reversed(receipts))):
        with tempfile.TemporaryDirectory() as scratch:
            temp = Path(scratch)
            for original, collected in order:
                raw = json.loads(original.read_bytes())
                staged = temp / "spool" / raw["id"]
                staged.mkdir(parents=True)
                shutil.copyfile(original, staged / "result.json")
                for output in raw["outputs"]:
                    dest = staged / "outputs" / output["path"]
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / output["path"], dest)
                def base(rev, path):
                    r = subprocess.run(["git", "show", rev + ":" + path], cwd=ROOT, capture_output=True)
                    return r.stdout if r.returncode == 0 else None
                record = assembly_records.seal(temp, staged, raw, base)
                assembly_records.notify(temp, record, collected)
            manifests.append({path.relative_to(temp).as_posix(): immutable.digest(path.read_bytes())
                              for path in sorted((temp / assembly_records.ROOT).rglob("*.json"))
                              if path.name == "manifest.json" or "notifications" in path.parts})
    if manifests[0] != manifests[1]:
        raise ValueError("publication order changed original evidence")
    return {"verifiedReceipts": len(receipts), "verifiedOutputs": sum(len(r["outputs"]) for _, r in receipts),
            "orders": 2, "proofReruns": 0, "manifestAndNotificationDigests": manifests[0]}


if __name__=="__main__":
    if sys.argv[1:] == ["--check-originals"]:
        print(json.dumps(check_original_publication(), indent=2))
    elif sys.argv[1:] == ["--admission"]:
        urls = [s for s in (Path(__file__).parent / "urls.md").read_text().splitlines() if s.startswith("https://")]
        rows, times = handovers(urls)
        print(json.dumps({"comparisons":[{k:r[k] for k in ("url","before","after","kind")} for r in rows],
                          "generationSeconds":times},indent=2))
    else:
        print(json.dumps(run(),indent=2))
