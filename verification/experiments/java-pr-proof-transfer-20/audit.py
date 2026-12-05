"""Reopen the frozen inputs, first decisions, controls, receipts and local report links."""
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

from deployment import HERE, ROOT, INPUTS, sha
from checker_readbacks import evaluate
from readbacks import inspect
from report import GROUPS, PAGE, SCOPE
from guided_checks import check as check_guided

def require(condition, message):
    if not condition:raise ValueError(message)

def read(path):
    return json.loads(path.read_bytes())

def linked(page):
    for raw in re.findall(r"\[[^\]]+\]\(([^)]+)\)",page.read_text()):
        dest=unquote(raw.split("#",1)[0]).strip("<>")
        if not dest or "://" in dest or dest.startswith("mailto:"):continue
        path=(page.parent/dest).resolve()
        require(path.is_relative_to(ROOT) and path.exists(),f"{page.relative_to(ROOT)} has missing local link {dest}")
        yield path

def validate():
    source=ROOT/"llm-dlc/loops/java-pr-proof-transfer-20-brief.md"
    urls=(source.parent/"java-pr-proof-transfer-20-urls.txt").read_text().splitlines()
    require(len(INPUTS)==20 and urls==[r["url"] for r in INPUTS],"URL roster differs")
    order=[];eligible=0
    for repo,ids in re.findall(r"^- \*\*([\w/-]+)\*\* — ([\d, ]+)\.",source.read_text(),re.M):
        items=[int(n) for n in ids.split(",")];eligible+=len(items)
        ordered=sorted(items,key=lambda n:hashlib.sha256(f"56f70f8f|{repo.lower()}#{n}".encode()).hexdigest())
        order.extend(ordered[:2])
    require(eligible==90 and order==[int(u.split("/")[-1]) for u in urls[:12]],"selection differs from the sealed draw")
    for r in INPUTS:
        actual=subprocess.check_output(["git","--git-dir",str(Path(r["mirror"]).expanduser()),"rev-parse",r["merge"]+"^1"],text=True).strip()
        require(actual==r["parent"],"input pair changed")
    keys=read(HERE/"first/evaluator.json")
    basis_count=0
    for case,pin in zip(keys,INPUTS[:12],strict=True):
        for basis in case["independent_basis"]:
            for side in ("parent","merge"):
                wanted=basis.get(side+"_blob")
                got=subprocess.run(["git","--git-dir",str(Path(pin["mirror"]).expanduser()),"rev-parse","--verify",pin[side]+":"+basis["path"]],
                                   text=True,capture_output=True)
                if wanted and re.fullmatch(r"[0-9a-f]{40}",wanted):
                    require(got.returncode==0 and got.stdout.strip()==wanted,"review cites a different upstream blob")
                else:
                    require(got.returncode!=0,"expected missing upstream path")
            basis_count+=1
    winners=read(HERE/"first/grades.json")
    require(len(keys)==12 and len({(v["position"],v["arm"]) for v in winners["rows"]})==36,"key or grading incomplete")
    require(sha(HERE/"first/evaluator.json")=="15d32183a7da585539128e35aac3952e70f93371b220947745bfed172889fadb","reviewer key changed")
    for name,expected in {"conventional":"b3005c39b4bbc99a7256489ac1ddc654f4dfdc136344c6026bb4d1ddae21270a","stock":"a2064561b6df1b19a903331755ba773b908f265c9f69fda758d9636bb8d03640"}.items():
        require(sha(HERE/"first"/name/"first.json")==expected,"first arm registration changed")
    jobs=read(HERE/"jobs.json");receipts=0
    for group,rows in jobs.items():
        for r in rows:
            if not r.get("measurement"):continue
            f=ROOT/r["measurement"];require(sha(f)==r["measurementSha256"],"measured output changed")
            d=read(f);require(d.get("job")==r["job"] and d["position"]==r["position"],"wrong case receipt")
            if group not in ("assurance","calibration") and "callerClasses" in d:
                require(d["sourceSha256"] and d["callerClasses"] and d["jdk"]["release"],"missing deployed identity")
            receipts+=1
    comparisons=json.loads(json.dumps(evaluate(jobs)))
    require(comparisons==read(HERE/"engine-grades.json"),"checker qualification differs")
    for g in GROUPS[:2]:
        require(inspect(g,g,jobs[g])==read(HERE/"readback-audit.json")[g],"JVM control validation differs")
    assembled=read(HERE/"results.json");cold=assembled["first"]
    require(len(cold)==12 and len(assembled["guided"])==8 and len([r for r in cold if r["position"] not in SCOPE])==9,"cohorts changed")
    require(read(HERE/"cold-results.json")["positions"]==cold,"paired comparison table and study disagree")
    require(sha(HERE/"first/engine-grades.json")==read(HERE/"first/measured.json")["comparatorFileSha256"],"first engine ledger changed")
    for g in GROUPS:
        require(sum(r["arms"][g]["usefulRuntime"] for r in cold)==assembled["counts"][g]["usefulRuntime"],"incorrect yield")
    alterations={13:("abcdefg...","incorrect"),14:("first,second|first","first,second|lost"),15:("mismatches=0","mismatches=1"),
                 16:("boundsChecks=true","boundsChecks=false"),17:("loader=api","loader=context"),18:("disposed0=1,1","disposed0=1,0"),
                 19:("keep=sentinel","keep=lost"),20:("slices=5376","slices=0")}
    rejected=0
    for r in assembled["guided"]:
        n=r["position"]; j=r["job"]
        if not j.get("measurement"):continue
        original=read(ROOT/j["measurement"])
        require(check_guided(n,original)==r["readbackAudit"],"guided readback changed")
        if not r["readbackAudit"]["expected"]:continue
        altered=copy.deepcopy(original); before,after=alterations[n]
        for c in altered["sides"]["fix"]["calls"]:c["stdout"]=c["stdout"].replace(before,after)
        require(not check_guided(n,altered)["expected"],f"position {n} accepted its altered output")
        rejected+=1
    require(sha(HERE/"reproduction/reproduction.json")=="4f7dc634785b7ccd14321b0e0b91dccabd4c940324ddf8b5a8ea16974e3bba7a","independent registration changed")
    reproduction=read(HERE/"reproduction/review.json")
    require(reproduction["completed_row_specific_scopes"]==4 and reproduction["readiness_crosswalk_sha256"]==sha(HERE/"reproduction/readiness.json"),"reproduction crosswalk changed")
    pages=[PAGE,*sorted((HERE/"reviews").glob("*.md"))]
    for r in read(HERE/"directed-intake.json")["positions"]:
        if "registration" in r:
            p=(ROOT/r["registration"]).parent
            require(read(p/"review.json")["evidenceNotes"]["sha256"]==sha(p/"evidence-notes.md"),"official report has stale case evidence")
            pages.extend([p/"review.md",p/"evidence-notes.md"])
    link_count=sum(1 for page in pages for obj in linked(page))
    return {"positions":len(INPUTS),"eligibleDraw":eligible,"sourceBasisPaths":basis_count,"choiceGrades":36,"caseMeasurements":receipts,
            "reportPages":len(pages),"localLinks":link_count,"alteredGuidedOutputsRejected":rejected}

if __name__=="__main__":
    print(json.dumps(validate(),indent=2))
