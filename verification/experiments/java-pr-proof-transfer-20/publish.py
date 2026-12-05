"""Render all twenty comparisons, keep research evidence distinct from the standard publisher."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from collect import collect, write
from deployment import INPUTS
from guided_checks import check as check_guided
from report import HERE, ROOT, PAGE, NAMES, SCOPE, GROUPS, read, relative, link, populate, write_cold, latest, verified_measure, textline, original_row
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
                13:"Strict native used bundled CaDiCaL 1.9.5 and records completed bounds and a non-vacuous proof on the merge. The independent checker separately followed the compiled overload and its helpers. Across all 2,147,483,649 nonpositive signed offsets the merge returns `abcdefg...`. The parent returns `...jklmnop` at exactly the lowest 17 offsets and the prefix everywhere else. The independent derivation assumes its stated JVM and JDK string semantics. The study has no independently checked SAT certificate for this run. The original bytecode, boundary replays and deliberately negated post-call control have separate records.",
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
    parser.add_argument("--refresh",action="store_true",help="recheck collector digests and recompute the observations and costs")
    parser.add_argument("--collector",type=Path,help="checkout holding receipts collected on a separate head")
    parser.add_argument("--audit",action="store_true",help="verify the completed study and its local links")
    args=parser.parse_args()
    if args.refresh:
        from adaptive_report import comparison
        from checker_readbacks import evaluate
        from readbacks import inspect
        from resources import build as resource_costs
        from setup_costs import report as setup_costs
        collector=(args.collector or ROOT).resolve()
        fresh=collect([ROOT,collector])
        unresolved=[r["job"] for rows in fresh.values() for r in rows if r["status"]=="awaiting collector"]
        if args.require_settled and unresolved:raise SystemExit("awaiting "+", ".join(unresolved))
        write(HERE/"jobs.json",fresh)
        write(HERE/"readback-audit.json",{g:inspect(g,g.removeprefix("adaptive-"),fresh[g]) for g in
              ("conventional","stock","adaptive-conventional","adaptive-stock") if g in fresh})
        write(HERE/"engine-grades.json",evaluate(fresh))
        write(HERE/"resources.json",resource_costs())
        write(HERE/"setup-costs.json",setup_costs(collector))
        if (HERE/"first/measured.json").is_file() and "adaptive-conventional" in fresh:
            write(HERE/"adaptations.json",comparison(fresh))
    jobs=read(HERE/"jobs.json");cold=populate(jobs);write_cold(cold)
    write(HERE/"cold-results.json",{"denominator":12,"runtimeDenominator":9,"positions":cold})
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
    if record["adaptive"]:
        eligible={g:{r["position"] for r in cold if r["arms"][g]["usefulRuntime"]} for g in GROUPS}
        for a in record["adaptive"]["studiedAdaptiveAttempts"]:
            n=a["position"];g=a["arm"]
            if n not in SCOPE and a["countedAfterAdaptation"] and cold[n-1]["arms"][g]["grade"]=="covers":
                eligible[g].add(n)
        history=read(HERE/"first/ordinary.json")["rows"]
        for r in cold:
            n=r["position"];late=original_row(n,history,after=True)
            if n not in SCOPE and r["arms"]["ordinary"]["grade"]=="covers" and late["runtimeEvidence"] and late["independentControl"]:
                eligible["ordinary"].add(n)
        record["runtimePositionsAfterAdaptation"]={g:sorted(ids) for g,ids in eligible.items()}
    within=[(n,s,g) for n,row in eng["matched"].items() for s,g in row.items()
            if g.get("budgetSensitivity",{}).get("bothInsideDeclaredLimits")]
    record["matchedWithinRecordedResourceEnvelope"]={"ofExecutedSides":sum(len(row) for row in eng["matched"].values()),
        "positionsAndSides":[[int(n),s] for n,s,_ in within],
        "decisions":{e:dict(Counter(g[e]["status"] for _,_,g in within)) for e in ("stock","native")}}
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
    limits=record["matchedWithinRecordedResourceEnvelope"]
    lines+=["",f"On a retrospective budget check, {len(limits['positionsAndSides'])} of {limits['ofExecutedSides']} executed sides fit 120 seconds per engine for the target, false control and common JVM replay, and a 4 GiB whole-job peak. The recorded subset and its verdicts are in the study index. The live runner used the limits reported below."]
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
            "","Six ordinary per-PR publications link the study's revision-bound evidence. Their generic primary qualifier remains open. The native result and independent bytecode conclusions above come from the registered study collectors.",
            "","The two intake refusals remain part of the result. For Commons Lang #1519 all three files had the same added and removed lines, and the resulting ArrayUtils blob differed. For Reactor #4440 the two production classes, the stress fixture and the grace test matched. The FluxRefCountTest patch differed. The exact first-parent experiments and the submitted PR aggregates have separate identities. "+
            link(PAGE,HERE/"directed-patch-attribution.json","GitHub file and edit digests")]
    lines+=["","## Cost and reproducibility","",
            f"The sampled cohort's neutral setup history lists {setup['jobs']} distinct jobs. The {setup['meteredJobs']} collected attempts total {setup['wallSeconds']:.1f} wall-seconds and {setup['cpuSeconds']:.1f} CPU-seconds. This standalone price includes {setup['sharedWithDirected']['jobs']} joint setup jobs once. The directed-only increment is {setup['directedOnly']['wallSeconds']:.1f} wall-seconds. Both added arms used the prepared inputs warm. Withheld consumers and failed preparation remain in the ledger.","",
            "| Arm | First execution wall-seconds | Warm wall-seconds per useful report | Including shared setup |","|---|---:|---:|---:|"]
    for a in GROUPS:
        c=counts[a];lines.append(f"| {a} | {c['allSubmittedFirstExecution']['wallSeconds']:.1f} | {c['warmStepSecondsPerUseful'] or '—'} | {c['withSharedSetupSecondsPerUseful'] or '—'} |")
    lines+=["","Rates use every submitted position. Step time omits authoring, queue waiting and parallel overlap. Repository setup jobs are charged once per arm when it is priced as a standalone workflow. The public records also identify model versions, worker revisions, prompt digests, available token counters, job timing, memory and prior examples.","",
            "Arms A and B each had one clean conversation across twelve PRs. Their published session meters recorded 21,745 and 24,208 output tokens against a requested ceiling of 20,000. The watcher recorded 30 historical C phases and $274.40 in phase charges. The three arms used different session and budget arrangements. An equal-budget causal comparison remains open.","",
            link(PAGE,HERE/"first/author-costs.json","A/B session meters")+" · "+link(PAGE,HERE/"first/ordinary-costs.json","C phases, versions and spending")+" · "+link(PAGE,HERE/"first/interventions.json","Recorded interventions")+" · "+link(PAGE,HERE/"first/prompts.json","Independent worker prompts")+" · "+link(PAGE,HERE/"setup-costs.json","Shared setup and unsuccessful attempts")+" · "+link(PAGE,HERE/"jobs.json","Collected jobs"),
            "","The independent in-project operator used separate drivers and cold job checkouts for positions 13, 17, 19 and 20. The study used a shared host and authenticated artifact pool. External replication and an independently selected larger population remain open.","",
            link(PAGE,HERE/"reproduction/reproduction.json","Reproduction preregistration")+" · "+link(PAGE,HERE/"results.json","Machine-readable study and case bounds")]
    for g in ("conventional","stock"):
        v=res["arms"][g];num=counts[g]["usefulRuntime"]
        if v["throughLatestCollectedSeconds"] is not None:
            lines+=["",f"{g.title()} first-attempt execution used {v['cpuSeconds']:.1f} CPU-seconds and peaked at {v['maxPeakBytes']/1024**2:.1f} MiB. The elapsed span from authoring to the last collected job was {v['throughLatestCollectedSeconds']:.0f} seconds."+
                    (f" Per useful runtime report, this gives {v['throughLatestCollectedSeconds']/num:.1f} elapsed seconds and {v['cpuSeconds']/num:.1f} CPU-seconds." if num else "")]
    lines+=["",f"The original C wave's eight first review jobs used {res['arms']['ordinary']['firstJobCPUSeconds']:.1f} CPU-seconds. Across all thirteen review jobs, including prior repairs, it used {res['arms']['ordinary']['allJobCPUSeconds']:.1f} CPU-seconds. The original worker legs spanned {res['arms']['ordinary']['campaignElapsedAcrossWorkerLegs']:.0f} elapsed seconds. Model spending spans whole sessions and includes retries.","",
            f"The runner enforced 120 seconds per invocation. The sum of invocations on a side exceeded the stated 120-second per-revision authoring envelope for {res['arms']['stock']['over120sCumulativeSides']} stock-arm sides and {res['arms']['matched']['over120sCumulativeSides']} common-task sides. The resource record identifies every affected side. "+
            link(PAGE,HERE/"resources.json","Time, model meters and memory")]
    over_stock=len(res['arms']['stock']['peaksAboveFourGiB'])
    over_matched=len(res['arms']['matched']['peaksAboveFourGiB'])
    lines+=["","The declared 4 GiB measurement allowance was a scheduler estimate. The collected first-arm jobs record a 6 GiB hard limit. "+
            f"Measured peaks exceeded 4 GiB in {over_stock} of the twelve stock-arm jobs and {over_matched} of the eight common-task jobs."]
    if (HERE/"reproduction/review.json").is_file():
        lines+=["","All four preselected reproductions passed across sixteen JVM invocations. The operator verified the seven-offset boundary replay, all six cold provider deployments, the ordinary durable H2 readback and the complete bounded Guava enumeration. The H2 and Maven builds required new readiness receipts at the same pinned revisions. "+
                link(PAGE,HERE/"reproduction/review.json","Independent reproduction judgment")]
    if record["adaptive"]:
        after=record["adaptive"]["studiedAdaptiveAttempts"]
        lines+=["","## After the first ledger","",
                "The first scores and engine grades were sealed at `aa97b69824db`. Only the five failed A/B attempts were selected for repair. The first receipts and claims are retained. "+
                link(PAGE,HERE/"first/measured.json","Frozen first attempt ledger"),"",
                "| Position | Arm | Repair | Subsequent evidence | Step seconds |","|---|---|---|---|---:|"]
        for a in after:
            j=a["job"];e=link(PAGE,ROOT/j["measurement"],a["scope"]) if j.get("measurement") else j["status"]
            lines.append(f"| {a['position']}. {NAMES[a['position']-1]} | {a['arm']} | {a['change']} | {e} | {j.get('wallSeconds') or '—'} |")
        post=record["runtimePositionsAfterAdaptation"]
        lines+=["",f"Across the nine runtime positions, the first results plus the separately recorded repairs cover {len(post['conventional'])}/9 for A and {len(post['stock'])}/9 for B. The historical C publications after their own retries cover {len(post['ordinary'])}/9. Both recovered Imaging deployments are counted separately as dependency evidence."]
        lines+=["","Spring reused byte-identical repacks from another setup. This recovery transferred to both independent callers. Imaging reused the original unoverridden consumer recipe. The registry source repair was exercised on one PR. The earlier ordinary workflow's retry history remains separate, and its three held entries would require the operator to release them before another ordinary end-to-end attempt.","",
                link(PAGE,HERE/"adaptations.json","First stops, repair identities, costs and observations")]
    lines+=["","## Remaining gaps","",
            "- Agrona's rejection-state guarantee needs evidence for all source overloads and the receiver state at the rejection boundary. "+link(PAGE,HERE/"reviews/16.md","Agrona #385"),
            "- Reactor's early cancellation and concurrent schedules need a transition-to-bytecode account and a qualified schedule model. H2's pre-force extent ordering needs an observed physical sequence and a storage model for any crash claim. "+link(PAGE,HERE/"reviews/18.md","Reactor #4440")+" · "+link(PAGE,HERE/"reviews/19.md","H2 #4572"),
            "- Spring's neutral common driver stopped at timing and transport observation. Jackson's two safe common controls and Imaging's ordinary allocator control keep their broader obligations open. "+link(PAGE,HERE/"reviews/01.md","Spring timeout")+" · "+link(PAGE,HERE/"reviews/03.md","Jackson parser")+" · "+link(PAGE,HERE/"reviews/04.md","Jackson ownership")+" · "+link(PAGE,HERE/"reviews/11.md","Imaging allocation"),
            "- The signed abbreviation fixes a string and width. The concat theorem trusts the general JDK copy contract. The Guava theorem uses the matched JRE method, valid bounds and sequential array semantics. "+link(PAGE,HERE/"reviews/13.md","Abbreviation")+" · "+link(PAGE,HERE/"reviews/15.md","Concat")+" · "+link(PAGE,HERE/"reviews/20.md","Ranged search"),
            "- The evidence supports an in-project pilot. An external evaluator, fresh per-case conversations for every arm and enforced equal model and machine budgets would be needed for a broader performance estimate."]
    lines+=["","Reopen the existing study with `python3 verification/experiments/java-pr-proof-transfer-20/audit.py`. To regenerate from collected receipts run `python3 verification/experiments/java-pr-proof-transfer-20/publish.py --refresh --require-settled --official --audit`. If the receipts are on another local head, pass its checkout with `--collector`."]
    PAGE.write_text("\n".join(lines)+"\n")
    if args.audit:
        subprocess.run([sys.executable,HERE/"audit.py"],check=True)
    print("reports",len(cold),len(guided),"pending",len(pending))


if __name__=="__main__":
    main()
