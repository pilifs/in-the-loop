"""Render all twenty comparisons, keep research evidence distinct from the standard publisher."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys

from collect import write
from deployment import INPUTS
from guided_checks import check as check_guided
from report import HERE, ROOT, PAGE, NAMES, SCOPE, GROUPS, read, relative, link, populate, write_cold, latest, verified_measure, textline
sys.path.insert(0,str(ROOT/"llm-dlc/tools"))
import project_review

SUMMARY = {
    13:"The public abbreviation returns the expected prefix for every registered nonpositive signed offset on the merge. The parent returns a suffix near the signed minimum.",
    14:"On the parent a rejected add or remove invalidates the iterator. On the merge the same iterator returns its first element. A valid structural edit invalidates it on both revisions.",
    15:"The parent lacks the int-array overload. The merge returned fresh, correctly ordered arrays in 240 histories and preserved both sources, including aliasing.",
    16:"An ordinary expanding copy preserved the prefix, copied the three source bytes and left the source unchanged on both original Java buffers with bounds checks enabled.",
    17:"Each deployment starts a fresh JVM. An API-visible provider is selected on the merge and fails at XmlService.read on the parent. Both revisions select the context-only provider and both fail with neither provider.",
    18:"Two ordinary refCount(1) subscription and disposal cycles recorded upstream counters (1,0), (1,1), (2,1) and (2,2) on both revisions.",
    19:"A new read-only JVM reopened the private MVStore after two committed versions and read the final value and unchanged sentinel on both revisions.",
    20:"Both revisions matched the independent legacy oracle for 480 calls. On the merge all 5,376 legal bounded slices matched, including overlap, aliasing, an empty needle and a match ending at the upper bound."
}
LIMITS = {
    13:"The property fixes the ASCII input, marker and width. Other strings, widths, positive offsets and string models have separate obligations.",
    14:"The retained iterator and these short histories are covered. Arbitrary TreeList edits, traversal states and concurrent modification schedules remain open.",
    15:"The family rule relies on allocation succeeding and standard reflective length, checked arithmetic and native arraycopy contracts. The concrete JDK check covers its enumerated helper domain. The ordinary intake could not bind the submitted aggregate patch.",
    16:"The failure-without-mutation obligation, other source overloads and native buffer behavior remain open. The setup repeat differed in UnsafeApi.class. This measurement used the exact archives from the resolution inventory.",
    17:"The receipt applies to the selected trusted provider, caller, descriptor, loader graph and cold startup. Other providers and arbitrary plugin or module-layer deployments remain open.",
    18:"Early reentry, the real two-actor stress fixture, transition correspondence and all schedules remain open. The standard setup ran the ordinary JUnit suites. Its repeated build differed in the manifest. The submitted aggregate patch also remains unresolved.",
    19:"The original file-channel order and overlap with a particular retired extent remain open. A synthetic force-order check and a clean reopen cannot certify arbitrary power loss, an OS or a storage device.",
    20:"The independent rule assumes sequential JVM int and array semantics, valid bounds and stable input arrays. It covers the matched JRE class and descriptor. Other primitive classes, Android code, concurrent mutation and resource failures remain open."
}


def quantities(rows):
    return {"jobs":len(rows),"meteredJobs":sum(r.get("wallSeconds") is not None for r in rows),
            "wallSeconds":round(sum(r.get("wallSeconds") or 0 for r in rows),2),
            "cpuSeconds":round(sum(r.get("cpuSeconds") or 0 for r in rows),2),
            "maxPeakMiB":round(max((r.get("peakMemoryBytes") or 0 for r in rows),default=0)/(1024**2),1)}


def summary_counts(cold,jobs):
    costs=read(HERE/"setup-costs.json"); setup_ids={i for n in range(1,13) for i in costs["positions"][str(n)]}
    engineering_ids={i for n in range(13,21) for i in costs["positions"][str(n)]}
    joint=setup_ids & engineering_ids
    setup=quantities([costs["jobs"][k] for k in setup_ids])
    setup["sharedWithDirected"]=quantities([costs["jobs"][k] for k in joint])
    setup["directedOnly"]=quantities([costs["jobs"][k] for k in engineering_ids-setup_ids])
    setup["caseCostPolicy"]="The sampled standalone price includes the full cost of its joint pin operations once. The directed-only increment excludes those operations."
    totals={}
    for g in GROUPS:
        selected=[r["arms"][g] for r in cold]
        runtime=[r["arms"][g] for r in cold if r["position"] not in SCOPE]
        count=sum(v["usefulRuntime"] for v in selected)
        attempts=(jobs[g] if g in jobs else [v["attempts"][0] for v in read(HERE/"first/ordinary-executions.json") if v["attempts"]])
        use=quantities(attempts)
        totals[g]={"choicesOf12":dict(Counter(v["grade"] for v in selected)),
                   "choicesOnRuntime9":dict(Counter(v["grade"] for v in runtime)),
                   "reachedOnRuntime9":sum(v["centralReached"] for v in runtime),
                   "usefulRuntime":count,"zeroRuntimeDispositions":[r["position"] for r in cold if r["position"] in SCOPE and r["arms"][g]["outcome"]=="source scope"],
                   "allSubmittedFirstExecution":use,"warmStepSecondsPerUseful":round(use["wallSeconds"]/count,2) if count else None,
                   "withSharedSetupSecondsPerUseful":round((use["wallSeconds"]+setup["wallSeconds"])/count,2) if count else None}
    return totals,setup


def directed_rows(jobs,engines):
    intake=read(HERE/"directed-intake.json")["positions"]
    registrations=read(HERE/"guided/claims.json")
    rows=[]
    for position in range(13,21):
        idx=position-13
        item=latest(jobs["guided"],position)
        proof=latest(jobs["assurance"],position)
        reproduction=latest(jobs["reproduction"],position)
        m,p,r=map(verified_measure,(item,proof,reproduction))
        checked=check_guided(position,m)
        complete=item.get("status")=="passed" and checked["expected"]
        outcome=("partial" if position in (16,18,19) else "covered") if complete else "open"
        summary=SUMMARY[position] if complete else "Awaiting a qualified measurement on the original deployments."
        worker=[s for s in (m or {}).get("sides",{}).values()]
        if position==13 and complete and engines.get("guided",{}).get("13",{}).get("fix",{}).get("native",{}).get("status")!="qualified bounded proof":
            summary="The two original JVMs give different text near the minimum offset. The family result awaits separate qualification."
        same_deployment=None
        if m and r:
            same_deployment=all(m["sides"][s].get("orderedArchives")==r["sides"][s].get("orderedArchives")
                                for s in ("parent","fix")) and m["jdk"]==r.get("jdk")
        rows.append({"position":position,"name":NAMES[position-1],"pins":INPUTS[position-1],
                     "intake":intake[idx],"registration":registrations[idx],"outcome":outcome,"summary":summary,
                     "remaining":LIMITS[position],"readbackAudit":checked,"job":item,"assurance":proof,"reproduction":reproduction,
                     "sameReproductionDeployment":same_deployment,"engines":engines.get("guided",{}).get(str(position),{}),
                     "assuranceSides":{s:v["result"].get("status") for s,v in p.get("originals",{}).items()},
                     "seeds":list(p.get("seeds",{})),"reproductionStages":{s:v.get("stage") for s,v in r.get("sides",{}).items()},
                     "deploymentRefusals":{s:sum(not v['accepted'] for v in h.get('receiptTransfer',[])) for s,h in m.get("sides",{}).items()} if position==17 else {}})
    return rows


def evidence_lines(page,r):
    lines=[]
    for key,label in (("job","Original JVM receipt"),("assurance","Independent bytecode and control receipt"),("reproduction","Independent reproduction receipt")):
        j=r[key]
        if j:
            if j.get("measurement"):lines.append("- "+link(page,ROOT/j["measurement"],label)+f" — {j['status']}.")
            else:lines.append(f"- {label} — `{j['job']}`, {j['status']}.")
    return lines


def render_directed(r,official=False):
    n=r["position"];p=HERE/"reviews"/f"{n:02}.md"
    def page_body(page):
        claim=r["registration"]
        parts=[f"# {r['name']}","",f"**{r['outcome'].capitalize()}.** {r['summary']}","",
               f"Parent `{r['pins']['parent']}` and merge `{r['pins']['merge']}`. [Upstream PR]({r['pins']['url']})",
               "","## Registered question","",claim["requirement"]+".","",f"Domain — {claim['domain']}.","",
               f"Preservation control — {claim['control']}.","",f"Falsifier — {claim['falsifier']}.","",
               "## Evidence","",*evidence_lines(page,r)]
        if r["assuranceSides"]:
            parts+=["","| Original side | Independent check |","|---|---|",
                    *[f"| {s} | {textline(v)} |" for s,v in r["assuranceSides"].items()]]
            explanation={
                13:"The checker followed the compiled abbreviation overload and its helpers. Across all 2,147,483,649 nonpositive signed offsets the merge returns `abcdefg...`. The parent returns `...jklmnop` at exactly the lowest 17 offsets and the prefix everywhere else. The proof assumes the named JDK string semantics. The original bytecode, boundary replays and deliberately negated post-call control have separate records.",
                14:"The checker identifies the position of the modification-count update relative to the guard and the saved iterator check. The seeded early update preserves the exception and contents but changes the next element observation into ConcurrentModificationException.",
                15:"The helper reads the source slice in its pre-state and writes only the specified destination slice. The caller allocates a fresh result, bounds the running sum and advances the destination offset by exactly the copied length. Those obligations cover aliased sources and arbitrary representable totals through 2,147,483,639 when allocation succeeds. On the actual JDK, 4,021 distinct-array and 307 shared-array helper calls checked every resulting cell, including overlap. The general result continues to assume the native copy contract.",
                20:"A specialized induction rule matches the nested original bytecode, the bounds helpers and both loop branches. A mismatch advances the candidate, a match advances the needle index, and neither input is written. The checker validates signed bounds and decreasing measures. A scalar-search certificate and an altered last-candidate bound are both refused. The family result rests on the reviewed induction rule and sequential JVM semantics."
            }
            proof_doc=(HERE/"assurance13/README.md") if n==13 else HERE/"assurance/README.md"
            parts+=["",explanation[n]+" "+link(page,proof_doc,"Rules and assurance assumptions")]
        if r["seeds"]: parts+=["","The separately compiled evaluator variants rejected by the checks are "+", ".join(f"`{s}`" for s in r["seeds"])+"."]
        if r["deploymentRefusals"]:
            parts+=["","The changed topology refused "+str(sum(r["deploymentRefusals"].values()))+
                    " receipt transfers across the two revisions. A receipt for the same topology matched its own deployment."]
        if r["engines"]:
            parts+=["","| Side | Stock JBMC | Strict native |","|---|---|---|",*[
                f"| {s} | {textline(v['stock']['status'])} | {textline(v['native']['status'])} |" for s,v in r["engines"].items()]]
        if r["intake"]["intake"]!="pinned":parts+=["","The ordinary intake stopped at “"+r["intake"]["intake"]+"”. The scoped experiment uses the two locked Git objects."]
        if r["sameReproductionDeployment"] is not None:
            parts+=["","Independent execution used "+("the same ordered original archives and JDK." if r["sameReproductionDeployment"] else "a different or incomplete deployment."),
                    "The driving code has its own source and class identities."]
            if (HERE/"reproduction/review.json").is_file():
                parts+=["",link(page,HERE/"reproduction/review.json","Independent operator's scope judgment")]
        parts+=["","## Remaining obligation","",r["remaining"],"",link(page,HERE/"results.json","Study index")+" · "+link(page,ROOT/r["pins"]["setup"],"Original setup record")]
        return "\n".join(parts)+"\n"
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(page_body(p))
    if "registration" in r["intake"]:
        folder=(ROOT/r["intake"]["registration"]).parent
        notes=folder/"evidence-notes.md";notes.write_text(page_body(notes))
        if official:
            pair=read(folder/"comparison.json")
            return pair


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--official",action="store_true")
    parser.add_argument("--require-settled",action="store_true")
    args=parser.parse_args()
    jobs=read(HERE/"jobs.json");cold=populate(jobs);write_cold(cold)
    eng=read(HERE/"engine-grades.json"); guided=directed_rows(jobs,eng)
    pending=[r["job"] for group in jobs.values() for r in group if r['status']=="awaiting collector"]
    if args.require_settled and pending:raise SystemExit("awaiting "+", ".join(pending))
    counts,setup=summary_counts(cold,jobs)
    res=read(HERE/"resources.json")
    # Source-only scope belongs in the twelve-row accounting, outside the nine runtime questions.
    record={"schema":"java-proof-transfer-study/v1","cohorts":{"sampled":12,"runtime":9,"directed":8,"reproductions":4},
            "criteria":relative(HERE/"protocol.md"),"first":cold,"counts":counts,"guided":guided,"sharedSetup":setup,
            "jobs":{g:{"states":dict(Counter(r['status'] for r in rows)),**quantities(rows)} for g,rows in jobs.items()},
            "pending":pending,"engineGrades":relative(HERE/"engine-grades.json"),"authorCosts":relative(HERE/"first/author-costs.json"),
            "firstWorkerCosts":relative(HERE/"first/ordinary-costs.json"),"resources":relative(HERE/"resources.json"),
            "adaptive":read(HERE/"adaptations.json") if (HERE/"adaptations.json").exists() else []}
    record["interpretation"]={
        "documentedChanges":[{"position":n,"evidence":r["name"]} for n,r in enumerate(cold,1)
                             if any(v["runtimeEvidence"] for v in r["arms"].values())],
        "originalWitnesses":[{"position":int(n),"engine":e,"side":s,"input":v.get("input")}
                            for n,row in eng["matched"].items() for s,engines in row.items() for e,v in engines.items()
                            if e in ("stock","native") and v["status"]=="original JVM refutation"],
        "rejectedModelPredictions":[{"position":int(n),"engine":e,"side":s,"input":v.get("input")}
                            for n,row in eng["matched"].items() for s,engines in row.items() for e,v in engines.items()
                            if e in ("stock","native") and v["status"]=="refutation rejected on original JVM"],
        "seededControls":[{"position":r["position"],"variant":v} for r in guided for v in r["seeds"]],
        "candidateUpstreamDefects":[],
        "scope":"A refuted uniform expectation can document an intended parent-to-merge change. An engine witness contradicted by the original JVM is an incorrect model prediction. A mismatch on a separately identified variant calibrates the observer. No new upstream defect was independently established here."}
    write(HERE/"results.json",record)
    pairs=[pair for r in guided if (pair:=render_directed(r,args.official))]
    if args.official and pairs:
        view=json.loads(subprocess.check_output([sys.executable,str(ROOT/"jobs/pipeline.py"),"view"],cwd=ROOT))
        for pair in pairs:
            result=project_review.publish(ROOT,pair,view)
            assert result["state"]=="reported" and result.get("evidenceNotes")
    lines=["# Java PR proof transfer","",
           "The pilot compares twelve sampled PRs across conventional JVM review (A), conventional review with packaged stock JBMC (B), and the previously run URL workflow (C). Eight additional PRs are directed engineering exercises. The independent reviewer classified nine of the twelve as behavior-changing and three as source or dependency dispositions.","",
           "## Question choice and first evidence","",
           "| Arm | Covers / partial / misses / justified scope (of 12) | Central path reached (of 9) | Useful runtime reports (of 12 and of 9) |",
           "|---|---|---:|---:|"]
    for label,arm in zip("ABC",GROUPS):
        c=counts[arm];g=c["choicesOf12"];t=c["usefulRuntime"]
        lines.append(f"| {label} · {arm} | "+" / ".join(str(g.get(k,0)) for k in ("covers","partial","misses","justified scope"))+
                     f" | {c['reachedOnRuntime9']}/9 | {t}/12 · {t}/9 |")
    lines+=["","| Position and review | A first evidence | B first evidence | C first evidence |","|---|---|---|---|"]
    for r in cold:
        lines.append("| "+link(PAGE,HERE/"reviews"/f"{r['position']:02}.md",f"{r['position']}. {r['name']}")+" | "+
                     " | ".join(textline(r["arms"][g]["outcome"])+(" ✓" if r["arms"][g]["usefulRuntime"] else "") for g in GROUPS)+" |")
    lines+=["","A check mark means the first attempt addressed the independently accepted requirement, reached the changed public behavior on the original revisions, and passed an independent control. Of the original URL reviews, five first jobs passed, three stopped before later successful attempts, three were withdrawn at the readiness gate and one closed from source. The held entries were left with their original assessments. The current arms did not see the evaluator's key. Earlier scouting had named Collections #731 and jsoup #2615, and the original reports record reuse of prior callers and setup work.","",
            link(PAGE,HERE/"first/evaluator.json","Sealed source judgments")+" · "+link(PAGE,HERE/"first/grades.json","All 36 question-choice grades")+" · "+link(PAGE,HERE/"first/ordinary.json","Frozen ordinary workflow")+" · "+link(PAGE,HERE/"engine-grades.json","Matched targets, false controls and original replays"),
            "","## Matched checker tasks","",
            "Each pair uses the same compiled driver, guard, ordered classpath, unwind bound and JVM inputs. A counterexample must reproduce on the indicated original revision. Eight drivers ran, including three confined to preservation. Three positions had a source or dependency disposition. Spring's timing and transport observation stopped at driver construction.","",
            "| Comparison | Common scope | Stock JBMC, parent → merge | Native, parent → merge |","|---|---|---|---|"]
    for r in cold:
        n=r["position"]; results=eng.get("matched",{}).get(str(n),{})
        scope="source/dependency" if n in SCOPE else "driver withheld" if n==1 else "preservation" if n in (3,4,11) else "central"
        cells=[" → ".join(results[s][e]["status"] for s in ("parent","fix")) if set(results)=={"parent","fix"} else "—" for e in ("stock","native")]
        lines.append("| "+r["name"]+" | "+scope+" | "+" | ".join(cells)+" |")
    lines+=["","The stock refutation for the merged Resilience4j copy at input 1 was rejected by the original JVM. The same input refuted the parent. These verdicts and the unsupported operations on other rows are preserved separately."]
    calibration=latest(jobs.get("calibration",[]),0)
    if calibration.get("measurement"):
        profiles=verified_measure(calibration).get("profiles",{})
        if all(profiles.get(level,{}).get("stock",{}).get("check",{}).get("exit")==0 and
               profiles[level]["stock"]["falseControl"]["exit"]==10 for level in ("8","17")):
            lines+=["","Outside the cohort, the same stock package accepted a positive arithmetic assertion and reported its false post-call control at both Java 8 and Java 17 classfile targets. On the actual Commons Lang abbreviation driver the false assertion passed, leaving that stock result open. "+
                    link(PAGE,ROOT/calibration["measurement"],"Independent stock control")]
    lines+=["",
            "## Directed engineering","", "| Comparison | Outcome | Evidence on the original revisions |","|---|---|---|"]
    for r in guided:
        lines.append("| "+link(PAGE,HERE/"reviews"/f"{r['position']:02}.md",f"{r['position']}. {r['name']}")+" | "+r["outcome"]+" | "+textline(r["summary"])+" |")
    lines+=["","The independent Commons Lang checker bound the abbreviation to the original bytecode on all 2,147,483,649 nonpositive offsets. Only the lowest 17 differ on the parent. The concat family conclusion assumes successful allocation, checked arithmetic and the native array-copy contract. Guava's reviewed nested-loop rule checks termination, the earliest candidate and both input frames on legal JRE array ranges. All four deliberately altered classes failed the stronger observations.","",
            link(PAGE,HERE/"assurance13/README.md","Signed arithmetic rule")+" · "+link(PAGE,HERE/"assurance/README.md","Helper contracts, loop rules and evaluator variants"),
            "","The two intake refusals remain part of the result. For Commons Lang #1519 all three files had the same added and removed lines, and the resulting ArrayUtils blob differed. For Reactor #4440 the two production classes, the stress fixture and the grace test matched. The FluxRefCountTest patch differed. The exact first-parent experiments and the submitted PR aggregates have separate identities. "+
            link(PAGE,HERE/"directed-patch-attribution.json","GitHub file and edit digests")]
    lines+=["","## Cost and reproducibility","",
            f"The sampled cohort's neutral setup history lists {setup['jobs']} distinct jobs. The {setup['meteredJobs']} collected attempts total {setup['wallSeconds']:.1f} wall-seconds and {setup['cpuSeconds']:.1f} CPU-seconds. This standalone price includes {setup['sharedWithDirected']['jobs']} joint setup jobs once. The directed-only increment is {setup['directedOnly']['wallSeconds']:.1f} wall-seconds. Both added arms used the prepared inputs warm. Withheld consumers and failed preparation remain in the ledger.","",
            "| Arm | First execution wall-seconds | Warm wall-seconds per useful report | Including shared setup |","|---|---:|---:|---:|"]
    for a in GROUPS:
        c=counts[a];lines.append(f"| {a} | {c['allSubmittedFirstExecution']['wallSeconds']:.1f} | {c['warmStepSecondsPerUseful'] or '—'} | {c['withSharedSetupSecondsPerUseful'] or '—'} |")
    lines+=["","Rates use every submitted position. Step time omits authoring, queue waiting and parallel overlap. Repository setup jobs are charged once per arm when it is priced as a standalone workflow. The public records also identify model versions, worker revisions, prompt digests, available token counters, job timing, memory and prior examples.","",
            "Arms A and B each had one clean conversation across twelve PRs. Their published session meters recorded 21,745 and 24,208 output tokens against a requested ceiling of 20,000. The watcher recorded 30 historical C phases and $274.40 in phase charges. The three arms used different session and budget arrangements. An equal-budget causal comparison remains open.","",
            link(PAGE,HERE/"first/author-costs.json","A/B session meters")+" · "+link(PAGE,HERE/"first/ordinary-costs.json","C phases, versions and spending")+" · "+link(PAGE,HERE/"setup-costs.json","Shared setup and unsuccessful attempts")+" · "+link(PAGE,HERE/"jobs.json","Collected jobs"),
            "","The independent in-project operator used separate drivers and cold job checkouts for positions 13, 17, 19 and 20. The study used a shared host and authenticated artifact pool. External replication and an independently selected larger population remain open.","",
            link(PAGE,HERE/"reproduction/reproduction.json","Reproduction preregistration")+" · "+link(PAGE,HERE/"results.json","Machine-readable study and case bounds")]
    for g in ("conventional","stock"):
        v=res["arms"][g];num=counts[g]["usefulRuntime"]
        if v["throughLatestCollectedSeconds"] is not None:
            lines+=["",f"{g.title()} first-attempt execution used {v['cpuSeconds']:.1f} CPU-seconds and peaked at {v['maxPeakBytes']/1024**2:.1f} MiB. The elapsed span from authoring to the last collected job was {v['throughLatestCollectedSeconds']:.0f} seconds."+
                    (f" Dividing the complete arm span and job CPU by its {num} useful runtime reports gives {v['throughLatestCollectedSeconds']/num:.1f} elapsed seconds and {v['cpuSeconds']/num:.1f} CPU-seconds per report." if num else "")]
    lines+=["",f"The original C wave's eight first review jobs used {res['arms']['ordinary']['firstJobCPUSeconds']:.1f} CPU-seconds. Across all thirteen review jobs, including prior repairs, it used {res['arms']['ordinary']['allJobCPUSeconds']:.1f} CPU-seconds. The original worker legs spanned {res['arms']['ordinary']['campaignElapsedAcrossWorkerLegs']:.0f} elapsed seconds. Model spending spans whole sessions and includes retries.","",
            f"The runner enforced 120 seconds per invocation. The sum of invocations on a side exceeded the stated 120-second per-revision authoring envelope for {res['arms']['stock']['over120sCumulativeSides']} stock-arm sides and {res['arms']['matched']['over120sCumulativeSides']} common-task sides. The resource record identifies every affected side. "+
            link(PAGE,HERE/"resources.json","Time, model meters and memory")]
    if (HERE/"reproduction/review.json").is_file():
        lines+=["",link(PAGE,HERE/"reproduction/review.json","Independent reproduction judgment")]
    PAGE.write_text("\n".join(lines)+"\n")
    print("reports",len(cold),len(guided),"pending",len(pending))


if __name__=="__main__":
    main()
