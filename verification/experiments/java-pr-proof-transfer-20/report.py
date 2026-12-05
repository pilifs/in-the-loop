"""Publish the study from original-identity observations and independently graded, frozen questions."""
import json
import os
from pathlib import Path

from collect import hash_bytes, write
from deployment import HERE, ROOT, INPUTS

PAGE = ROOT/"llm-dlc/loops/java-pr-proof-transfer-20-brief-results.md"
NAMES = ["Spring #37234","Spring #37003","Jackson Core #1698","Jackson Core #1693",
         "Commons Collections #731","Commons Collections #742","jsoup #2595","jsoup #2615",
         "Resilience4j #2507","Resilience4j #2510","Commons Imaging #551","Commons Imaging #558",
         "Commons Lang #1875","Commons Collections #716","Commons Lang #1519","Agrona #385",
         "Maven #12237","Reactor Core #4440","H2 #4572","Guava #8850"]
SCOPE = {2,6,12}
GROUPS = ["conventional","stock","ordinary"]


def read(path):
    return json.loads(path.read_bytes())


def relative(path):
    return path.relative_to(ROOT).as_posix()


def link(page,target,label):
    return f"[{label}]({os.path.relpath(target,page.parent)})"


def textline(s):
    return str(s).strip().replace("|","&#124;").replace("\n"," ")


def original_row(n,ordinary,*,after=False):
    r=ordinary[n-1]
    page=ROOT/r["report"]
    review=read(page.with_suffix(".json")) if page.with_suffix(".json").is_file() else {}
    attempts=review.get("attempts",[])
    first=attempts[-1 if after else 0] if attempts else {}
    original_job=first.get("job")
    evidence=[]
    for claim in review.get("claims",[]):
        sides={}
        for side,item in claim.get("sides",{}).items():
            if original_job and original_job in str(item.get("receipt","")):
                sides[side]={k:item.get(k) for k in ("kind","conclusion","receipt")}
        if sides:
            evidence.append({"claim":claim["id"],"role":claim["role"],"control":claim.get("control"),"sides":sides})
    if r["state"]=="removed":
        return {"outcome":"withheld","why":r.get("firstBlocker"),"report":r["report"],"attempts":[],
                "centralReached":False,"independentControl":False,"runtimeEvidence":False}
    if not attempts:
        return {"outcome":"source scope","report":r["report"],"attempts":[],"centralReached":False,
                "independentControl":False,"runtimeEvidence":False}
    accepted=first["status"]=="passed" and (first.get("fulfillment") or {}).get("state")=="fulfilled"
    paired=[e for e in evidence if set(e["sides"])=={"parent","fix"} and all(
        side.get("kind") in {"finite original JVM","configuration check","published test oracle"}
        for side in e["sides"].values())]
    return {"outcome":("paired JVM readbacks" if n not in SCOPE else "deployment observations") if accepted and paired else "first job stopped",
            "centralReached":bool(accepted and paired and n not in SCOPE),
            "independentControl":any(e["role"].lower() in ("control","preservation","nonregression","non-regression") for e in paired),
            "runtimeEvidence":bool(accepted and paired and n not in SCOPE),"report":r["report"],
            "why":first.get("blocker"),"attempts":r.get("attempts",[]),"firstEvidence":evidence,
            "publishedOutcome":review.get("primaryOutcome"),"publishedStrictPairs":review.get("pairedProductProofs",0)}


def latest(rows,n):
    return next((r for r in reversed(rows) if r["position"]==n),{})


def console(raw):
    return [s for s in raw.splitlines() if s.strip() and not s.startswith(("[0.","[1.","WARNING:","SLF4J"))]


def side_values(measure):
    return {side:[console(c.get("stdout","")) for c in row.get("calls",[])] for side,row in measure.get("sides",{}).items()}


def verified_measure(row):
    if not row.get("measurement"):return {}
    path=ROOT/row["measurement"]
    if hash_bytes(path.read_bytes())!=row["measurementSha256"]:
        raise ValueError("measurement changed: "+str(path))
    return read(path)


def measured_row(arm,n,jobs):
    if arm=="conventional" and n in (2,6):
        return {"outcome":"source scope","runtimeEvidence":False,"centralReached":False,"independentControl":False,
                "report":relative(HERE/"first/conventional/source-dispositions.json")}
    j=latest(jobs[arm],n)
    data=verified_measure(j)
    if not data:
        return {"outcome":j.get("status","missing registration"),"job":j,"runtimeEvidence":False,"centralReached":False,"independentControl":False}
    sides=data["sides"]
    values=side_values(data)
    both=(set(sides)=={"parent","fix"} and all(r["stage"]=="measured" for r in sides.values())
          and j["status"]=="passed" and j["fulfillment"]=="fulfilled")
    # The source reviewer specifically classified these ordinary callers as narrower.
    # A successful valid JSON parse or a small allocation does not test the error/limit path.
    narrow=n in (3,4,11)
    outcome="source scope" if n in (2,6) else "deployment observations" if n==12 else "ordinary control" if narrow else "paired JVM readbacks"
    validation=read(HERE/"readback-audit.json").get(arm,{}).get(str(n),{})
    confirmed=both and validation.get("controlChecked",False)
    change=both and validation.get("centralPathReached",False)
    return {"outcome":outcome if both else "first job stopped","job":j,"outputs":values,
            "centralReached":bool(change and n not in SCOPE),"independentControl":confirmed,
            "runtimeEvidence":bool(both and change and confirmed and not narrow and n not in SCOPE),
            "scope":validation.get("why"),"stops":j.get("stops",{}),"checker":engine_rows(data)}


def engine_rows(data):
    rows={}
    for side,r in data.get("sides",{}).items():
        if not any(k in r for k in ("native","stock")):continue
        summary={}
        for engine in ("stock","native"):
            tests=r.get(engine,{})
            if not tests:continue
            readbacks={}
            for kind,raw in tests.items():
                if engine=="stock":
                    name=raw["argv"][raw["argv"].index("--function")+1]
                    target=[p for p in raw.get("properties",[]) if name in p.get("property","") and
                            (".assertion." in p.get("property","") or p.get("description","").startswith("assertion"))]
                    other=[p for p in raw.get("properties",[]) if p.get("status")=="FAILURE" and p not in target]
                    readbacks[kind]={"return":raw["exit"],"timeout":raw["killed"],"target":[(p["property"],p["status"]) for p in target],
                                     "otherFailures":[p["property"] for p in other],"problem":raw.get("diagnostic") or raw.get("messages")}
                else:
                    readbacks[kind]={"return":raw["exit"],"timeout":raw["killed"],"outcomes":[
                        {"verdict":o.get("verdict"),"detail":o.get("reason") or o.get("problem") or o.get("why")}
                        for o in raw.get("outcomes",[])],"problem":raw.get("diagnostic") or raw.get("stderr")}
            summary[engine]=readbacks
        rows[side]=summary
    return rows


def populate(jobs):
    oracle=read(HERE/"first/evaluator.json")
    grades={(r["position"],r["arm"]):r for r in read(HERE/"first/grades.json")["rows"]}
    ordinary=read(HERE/"first/ordinary.json")["rows"]
    docs=[]
    for n in range(1,13):
        row={"position":n,"name":NAMES[n-1],"population":"metadata/source" if n in SCOPE else "runtime",
             "pins":INPUTS[n-1],"centralRequirement":oracle[n-1]["central_requirement"],"arms":{}}
        for arm in GROUPS:
            item=original_row(n,ordinary) if arm=="ordinary" else measured_row(arm,n,jobs)
            g=grades[n,arm]
            item.update(grade=g["grade"],gradeReason=g["reason"])
            item["usefulRuntime"]=bool(g["grade"]=="covers" and item["runtimeEvidence"] and item["independentControl"] and n not in SCOPE)
            row["arms"][arm]=item
        j=latest(jobs["matched"],n);measure=verified_measure(j); mr=read(HERE/"matched/matched.json")[n-1]
        row["matched"]={"registration":mr,"job":j,"sides":engine_rows(measure) if measure else {}}
        docs.append(row)
    return docs


def write_cold(rows):
    grades=read(HERE/"engine-grades.json")
    registered={g:read(HERE/"first"/g/"first.json") for g in ("conventional","stock")}
    original_plans=read(HERE/"first/ordinary-proposals.json")
    for r in rows:
        n=r["position"]; page=HERE/"reviews"/f"{n:02}.md"
        lines=[f"# {r['name']}","",r["centralRequirement"],"",
               f"Parent `{r['pins']['parent']}` and merge `{r['pins']['merge']}`. [Upstream PR]({r['pins']['url']})",
               "", "## First attempts","", "| Arm | Question choice | First evidence | Central path reached | Useful runtime report |",
               "|---|---|---|---|---|"]
        for arm,v in r["arms"].items():
            target=v.get("report") or v.get("job",{}).get("measurement")
            cell=link(page,ROOT/target,v["outcome"]) if target else v["outcome"]
            lines.append(f"| {arm} | {v['grade']} | {cell} | {'yes' if v['centralReached'] else 'unestablished'} | {'yes' if v['usefulRuntime'] else '—'} |")
        for arm,v in r["arms"].items():
            lines+=["",f"### {arm.title()}","",v["gradeReason"]]
            if arm in registered:
                proposal=registered[arm][n-1]
                lines+=["","Registered question — "+proposal["question"]]
                if n not in (3,4,11):
                    parent=proposal.get("predicted_parent") or proposal.get("parent")
                    merge=proposal.get("predicted_merge") or proposal.get("merge")
                    lines+=["","Parent prediction — "+str(parent),"","Merge prediction — "+str(merge)]
                lines+=["",link(page,HERE/"first"/arm/"first.json","Sealed arm questions, boundaries and controls")]
            else:
                plan=original_plans[n-1]
                if plan.get("summary"):lines+=["","Registered scope — "+str(plan["summary"])]
                if plan.get("plan"):lines+=["",link(page,ROOT/plan["plan"],"Ordinary workflow registration")]
            if v.get("scope"):lines+=["",v["scope"]]
            for side,reasons in (v.get("stops") or {}).items():lines+=["",f"{side.capitalize()} stopped at `{textline(reasons)[:300]}`."]
            if v.get("why"):lines+=["","First recorded blocker — "+textline(v["why"])[:420]]
            if v.get("attempts"):
                lines+=["","Original workflow attempts, in order."]+["",*[f"- `{a['job']}` — {a['status']} at `{a['sourceCommit'][:12]}`." for a in v["attempts"]]]
            if arm=="stock":
                local=grades.get("stock",{}).get(str(n),{})
                for side,engines in local.items():
                    checked=engines["stock"]
                    lines+=["",f"Packaged JBMC on {side} — {checked['status']}. "+textline(checked.get("reason",""))[:260]]
        m=r["matched"];status=m["job"].get("status","inapplicable or withheld at registration")
        lines+=["","## Common checker statement","",textline(m["registration"].get("comparability") or m["registration"].get("task_status")),"",
                f"Measurement status — {status}. Numerical outcomes, control IDs and remaining gaps are in the "+
                link(page,HERE/"results.json","study record")+".","",link(page,HERE/"first/evaluator.json","Sealed source review")+" · "+
                link(page,HERE/"first/grades.json","Independent question grades")+" · "+link(page,HERE/"matched/matched.json","Matched task registration")]
        comparable=grades.get("matched",{}).get(str(n),{})
        if comparable:
            lines+=["","| Original side | Checker | Qualified outcome | First reason or input |","|---|---|---|---|"]
            for side,engines in comparable.items():
                for engine in ("stock","native"):
                    checked=engines[engine]
                    detail=checked.get("input") if "input" in checked else checked.get("reason","")
                    lines.append(f"| {side} | {engine} | {checked['status']} | {textline(detail)[:260]} |")
            if m["job"].get("measurement"):
                lines+=["",link(page,ROOT/m["job"]["measurement"],"Exact target, post-call control and original JVM readbacks")]
        adaptations=HERE/"adaptations.json"
        if adaptations.is_file():
            after=[a for a in read(adaptations)["studiedAdaptiveAttempts"] if a["position"]==n]
            if after:
                lines+=["","## After the first ledger"]
                for a in after:
                    j=a["job"]; evidence=link(page,ROOT/j["measurement"],"Adaptive receipt") if j.get("measurement") else j["status"]
                    lines+=["",f"**{a['arm'].title()}** — {a['change']} Earlier job `{a['firstJob']}`. {evidence}.",
                            "",f"Original statement retained. Outcome — {a['scope']}. "+a["transfer"]]
        page.parent.mkdir(parents=True,exist_ok=True);page.write_text("\n".join(lines)+"\n")


if __name__=="__main__":
    jobs=read(HERE/"jobs.json")
    rows=populate(jobs);write_cold(rows)
    write(HERE/"cold-results.json",{"denominator":12,"runtimeDenominator":9,"positions":rows})
    print({arm:sum(r["arms"][arm]["usefulRuntime"] for r in rows) for arm in GROUPS})
