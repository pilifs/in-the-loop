"""Render the maintainer handoff and the full cost table from qualified, immutable attempts."""
import csv
import json
import os
from pathlib import Path
from measure import HERE,ROOT,REG,read,save
from review import link

PAGE = ROOT/"llm-dlc/loops/formal-verification-opportunities-brief-results.md"


def write():
    reg, report = read(REG),read(HERE/"comparison.json")
    index=read(HERE/"collected.json")
    catalog={j['job']:j for j in index['jobs']}
    lines=["# Streaming across chunk boundaries and reset",""]
    claims=report['claims']
    if report.get('stoppingPoint',{}).get('status')=='reached':
        lines+=["**Commons Codec 1.14 and 1.15 satisfy the registered two-update and restart properties.** The proof covers arbitrary contents of arrays through eight bytes, every admitted cut and every Java int seed. Both calls to `end()` equal the released one-shot hash. C03 also preserves the entire input. Independent clean jobs reopened the exact setup caller, release classes and formulas.",""]
    lines+=["The original registrations cover example 341, two Commons Codec release bindings and two lz4-java release bindings. Each numbered entry and case review below leads to the actual job, exact inputs, caller and independent control.",""]
    if all(claims[k]['qualified'].startswith('covered') for k in ('history-1-7-1','history-1-8-0')):
        lines+=["Both lz4-java releases completed all **262,144 registered JVM histories per release**. The caller used the generated JavaSafe class. It compared the prefix, post-reset empty digest and both final reads with the independent scalar XXH32 oracle and checked both framed input arrays.",""]
    lines+=["The stream reader and Commons IO repair returned the original UTF-16 units and repeated EOF for all 5,578 registered histories. Splitting é between its two bytes exposed the repository’s per-chunk decoder. It returned `fffdfffd` where the stream reader returned `00e9`. Both returned EOF again. The constructed fixture finding reaches the register as `RC-f9513f7408`.",""]
    for path in reg['comparisons']:
        pair=read(ROOT/path/'comparison.json')
        lines+=["- "+link(PAGE.parent,ROOT/path/'review.md',pair['title'])]
    lines+=["","## Original claims and methods","",
            "| Numbered target and release or fixture | Whole-domain JVM or bounded caller observations | Strict monolith | Additional method and first remaining obligation |",
            "|---|---|---|---|"]
    for c in sorted(reg['claims'],key=lambda r:(int(r['example']),r['task'])):
        r=claims[c['id']]
        methods=r['methods']
        jvm=next((x for x in methods.get('jvm',[]) if x['status']=='observed'),None)
        jtext=(f"{jvm['histories']:,} histories" if jvm else 'Open')
        if jvm and 'incorrectUnits' in jvm:
            jtext+=f", {jvm['incorrectEOF'] if c['id'].startswith('eof') else jvm['incorrectUnits']} disagree"
        native=methods.get('monolith',[])
        n=native[-1] if native else {}
        if n.get('gaps'):
            g=next((g for g in n['gaps'] if g.get('id')),{})
            nt=f"{g.get('call',g.get('id','refusal'))} at {', '.join(g.get('sites') or [])}"
        else:
            nt=n.get('status','awaiting receipt')+((' — '+n.get('first','')[:100]) if n.get('first') and n['status'] in ('open','unverifiable') else '')
        addition=r['qualified']
        ranges=[x for x in methods.get('ranges',[]) if 'covered' in x]
        if ranges:
            a=ranges[-1]
            addition+=f". Native intervals established {a['covered']:,}/{a['selectors']:,} selectors"
            if a['residual']:
                f=a['residual'][0]
                addition+=f". First open [{f['lo']},{f['hi']})"
        if c['example']=='648':
            trans=methods.get('transition',[])
            if trans:
                a=trans[-1]
                addition+=f". {a['status']}"
                if a.get('counts'):
                    addition+=f", {a['counts']['public']} public input shapes with symbolic bytes and seed"
                if a.get('first'):
                    addition+=". "+a['first'][:155]
        lines+=['| '+' | '.join([f"{c['example']} · `{c['task']}`",jtext,nt.replace('|','\\|'),addition.replace('|','\\|')])+' |']
    lines+=["","## Reproduction and cost","",
            "Reopen the original UTF-8 claim with `python3 examples/tools/targets/workflow_handoff.py handoff 341 --claim claims/eof.json --markdown`. Use `handoff 648 --markdown` for MurmurHash3 and `handoff 649 --markdown` for XXH32. Reopen the collector bytes and regenerate the per-comparison reviews with `python3 verification/experiments/formal-verification-opportunities/review.py`.","",
            link(PAGE.parent,HERE/'comparison.json','Every per-arm verdict, exact residual interval and first attempt')+" · "+link(PAGE.parent,HERE/'costs.csv','Measured costs, including retries')+" · "+link(PAGE.parent,HERE/'registration.json','Original frozen registration')+" · "+link(PAGE.parent,HERE/'setup-caller.json','Exact setup-caller rebinding'),"",
            "One CPU, 4 GiB and a 600-second envelope were registered per arm. The cost table reports queue wait, export and setup, JVM or checker invocation, solver calls and seconds when emitted, step CPU and runner-sampled process-tree peak bytes. The whole elapsed column includes pipeline preparation. Runs above 600 whole seconds are marked over budget. The memory measurement column identifies cgroup memory.peak or the fallback RSS measure for each job. OS page-cache temperature and authoring time are unknown. No reusable speed or memory claim is made.",""]
    lines+=["<details><summary>Matched methods on each original release or fixture</summary>","","| Original row | Method and trial | Measured result | Whole seconds |","|---|---|---|---:|"]
    for case in reg['claims']:
        key=case['id'];row=claims[key]
        for method in ('monolith','ranges','transition','pilots','jvm','mapping'):
            attempts=row['methods'].get(method) or []
            if not attempts:continue
            # Whole-envelope repeats are the matched cap measurement when one was needed.
            selected=next((a for a in reversed(attempts) if a['trial'] in ('whole-job','whole-setup')),None)
            selected=selected or next((a for a in reversed(attempts) if a['trial'] in ('setup-class','isolated-map')),None) or attempts[0]
            label={'jvm':'released JVM','monolith':'strict monolith','ranges':'symbolic cut intervals','transition':'released state transitions','pilots':'crossing and restart only','mapping':'compiled coordinate correspondence'}[method]
            result=selected['status']
            if 'covered' in selected:result+=f", {selected['covered']}/{selected['selectors']} selectors"
            if 'counts' in selected:result+=f", {selected['counts']['public']} input shapes"
            if 'histories' in selected:result+=f", {selected['histories']:,} histories"
            if 'mapping' in selected:result+=f", {selected['mapping']['coordinates']:,} triples"
            cost=selected.get('cost',{}).get('wholeElapsedSeconds');amount='unavailable' if cost is None else f"{cost:g}"
            lines.append(f"| `{key}` | {label} ({selected['trial']}) | "+link(PAGE.parent,HERE/selected['receipt'],result)+f" | {amount} |")
    lines+=["","</details>","","## What remains at the UTF-8 guard",""]
    for c in reg['claims']:
        key=c['id'];cell=claims[key].get('firstCell')
        if c['example']!='341' or not cell:continue
        jvm=cell.get('originalJVM',{})
        lines.append(f"- `{key}` first leaves selector {cell['selector']} open, word bytes `{cell['wordOrSeedLength'] or 'empty'}`, mask 0. The interval ends before {cell['exclusiveEnd']}. The original JVM returned units `{jvm.get('units','') or 'empty'}` and second EOF `{str(jvm.get('secondEOF')).lower()}`. See the exact residual intervals and checker output in the linked method row.")
    lines+=["","The archived strict scalar proofs still cover selectors 4 through 11 on their verified original bindings. Including them and all checked leaves from earlier attempts gives a separate cumulative view. Each attempt keeps its own cost and checker identity.",""]
    for k,v in claims.items():
        residual=v.get('firstOpenAcrossReceipts')
        if residual:
            lines.append(f"- `{k}` retains {residual['retainedSelectors']:,}/5,578 strict selector decisions. The first residual is selector {residual['selector']}, word bytes `{residual['wordHex'] or 'empty'}`, mask {residual['mask']}. "+link(PAGE.parent,ROOT/v['historicalScalar']['record'],'Historical scalar proof'))
    lines.append("")
    lines+=["## Controls and first operations",""]
    for side in ("1-14","1-15"):
        rows=claims["chunks-"+side]["methods"].get("controls",[])
        latest=next((r for r in reversed(rows) if "observations" in r),None)
        if latest:
            obs=latest["observations"]
            lines.append(f"- Codec {side.replace('-', '.')} independently loaded the original and each altered archive. Original: `{obs['released']['observed']}`. Stale restart: `{obs['stale-codec']['observed']}`. Corrupted high byte: `{obs['high-bit']['observed']}`. "+link(PAGE.parent,HERE/latest["receipt"],"Original and altered public calls"))
    for side in ("1-7-1","1-8-0"):
        r=claims["history-"+side]
        ctrl=next((q for q in reversed(r['methods'].get('controls',[])) if 'observations' in q),None)
        if ctrl:
            o=ctrl['observations']
            profile=o.get('startup-profile')
            extra=''
            if profile:
                jvm=next((x for x in r['methods'].get('jvm',[]) if x.get('cost',{}).get('measuredCommandSeconds')),None)
                share=100*profile['factoryNanos']/1e9/jvm['cost']['measuredCommandSeconds'] if jvm else None
                extra=f" The cold safe factory took {profile['factoryNanos']/1e6:.3f} ms in the profiling launch, and the subsequent single stripe history took {profile['warmHistoryNanos']/1e6:.3f} ms."
                if share is not None:
                    extra+=f" Factory startup was {share:.2f}% of the separately measured census JVM invocation. This sample supplies no basis for a shared-startup performance claim."
            lines.append(f"- lz4-java {side.replace('-', '.')} detected a stale reset at selector 0 and the missing stripe byte at selector 49,152. The false assertion was reached after a normal return. Flipping the factory's own equality check threw before the receiver was returned."+extra+" "+link(PAGE.parent,HERE/ctrl['receipt'],"Factory and caller controls"))
    eof=next((x for x in claims['eof-stream']['methods'].get('controls',[]) if x['status']=='controls observed'),None)
    if eof:
        lines.append("- The EOF-only control returned correct text on all 5,578 histories and reported another character on all 5,578 subsequent reads. "+link(PAGE.parent,HERE/eof['receipt'],"Second-read control"))
    lines.append("")
    lines+=["## What the receiver proof checks","",
            "The class-file interpreter executes the released mutator and the independent static one-shot implementation, including their transitively called helpers. A receiver prestate binds the 32-bit accumulator, count modulo 2³², ordered live bytes and allocated buffer identity. Dead cells may retain old bytes. The proof checks empty updates, partial buffers, completion across a call, direct blocks, tails, bounds, repeated nonmutating finalization and the caller’s original guard exits. C03 also binds the caller’s explicit whole-array frame. C04 registers restart and two digest reads.","",
            "The finite shape enumeration leaves every payload byte and seed symbolic. JVM allocation and bootstrap classes in the prepared JDK, bounded byte-array clone and checked arraycopy, fixed-width arithmetic, the pinned solver and the Lean kernel are the trusted boundary. The archived SMT input and solver output identify each universal equality. The standalone pilot receipts record crossing and restart independently of the comparison at the public caller.",""]
    kernels=[x for x in report['attempts'].get('chunks-1-15',[]) if x['arm']=='kernel']
    if kernels:
        for k in kernels:
            record=k.get('kernel',{})
            lines.append("- Kernel "+k['trial']+" · "+k['status']+". "+link(PAGE.parent,HERE/k['receipt'],'Original attempt'))
        lines.append("")
    lines+=["## Prior inputs and first attempts","",
            "- UTF-8 reuses the original example 341 source, oracle, JDK 21 classpath and the repair JAR with digest `a9c4200fce16`. Only the BOM subject loads that JAR. The streaming and per-chunk subjects are repository fixtures. The old data already identified 5,448 text mismatches in the per-chunk decoder.",
            "- Codec reuses the 1.14 and 1.15 release JARs, original Incremental source, archived Lean model and kernel receipt. The historical 120-second timeouts belong to 1.15. The first numbered caller class and the setup class differed. The release-pair target also keeps the first single-side packets in each collector’s numbered-replay archive, with their actual oracle and JVM diagnostics. Separate registrations retain the two first attempts. The exact setup-class arm requires class digest `2b190de09b60`.",
            "- XXH32 builds on the setup’s digest-checked release JARs and its published empty vector. No prior partition proof was supplied. The authored family has two seeds, 18 lengths and one deterministic payload per length. Arbitrary payloads and seeds are outside it.",
            "- The four offline readiness receipts were ready. The first UTF-8 and XXH32 task jobs nevertheless failed on test-count promises attached to preparation-only steps. The published checker intake uses the offline receipt and release digests. The original task failures and earlier Codec setup attempts remain recorded. The Codec JAR signatures were verified. The Git commits and lz4 tags have the signature statuses in the lock and are identified here by their exact IDs.",
            "",link(PAGE.parent,ROOT/reg['setup'],'Setup record')+" · "+link(PAGE.parent,ROOT/reg['inputLock']['path'],'Input lock')+" · "+link(PAGE.parent,HERE/'collected.json','Collector commits and full archived outputs'),""]
    lines+=["",link(PAGE.parent,ROOT/'examples/341-utf8-chunk-boundaries/records/partitions.json','Original UTF-8 classpaths and census')+" · "+link(PAGE.parent,ROOT/'verification/beyond-jbmc/qualified/C03-C04/results.json.gz','Earlier Codec 1.15 checker rows')+" · "+link(PAGE.parent,ROOT/'verification/beyond-jbmc/assurance/codec-sequence/receipt.json','Original Lean kernel receipt'),""]
    failed_jobs=[]
    for receipt in sorted((HERE/'receipts').glob('*/result.json')):
        result=read(receipt)
        if result['status'] not in ('passed',):
            failure=next((step for step in result['steps'] if step['status']=='failed'),{})
            failed_jobs.append((result['id'],failure.get('name','pipeline'),receipt))
    if failed_jobs:
        lines+=["## Retained failed jobs","",
                "Each first attempt has its original collector packet. The repaired range observer disabled JVM performance counters. The final public replay validates both releases through one structured oracle. The first clean audit withheld the open kernel bridge; the next started before the collector committed the corrected kernel result. The successful audit instead takes 27 committed input packets by digest.",""]
        for job,step,receipt in failed_jobs:
            lines.append("- "+link(PAGE.parent,receipt,job)+" · "+step)
        lines.append("")
    lines+=["## Stopping point",""]
    audit_path=HERE/'clean-audit.json'
    strong=[k for k,v in claims.items() if v['qualified'].startswith('bounded caller established')]
    if report.get('stoppingPoint',{}).get('status')=='reached':
        lines+=["**Product outcome reached for the bounded caller.** A fresh proof of the exact setup caller agrees with its independently reproduced release transition proof on "+", ".join(f"`{k}`" for k in strong)+". The independent controls, stale-evidence challenges and fresh XXH32 comparison are linked above."]
    else:
        lines+=["**Product outcome open.** The phase records finite JVM coverage, checked transition evidence where available, and strict cold-entry results separately. The conditions for promoting an original-scope proof or a matched performance improvement have not all been established."]
    if audit_path.exists():
        audit=read(audit_path)
        lines+=["",link(PAGE.parent,audit_path,"Independent clean reopen, source and wrong-implementation challenges")
                +" · "+link(PAGE.parent,HERE/'clean-audit-source.json',"Collector for the clean audit"),
                "",f"The clean audit verified {len(audit['refusals'])} refusals, checked the original boot class bytes in the JDK module image, and read the generated receiver, its superclasses and utility class origins on both XXH32 releases."]
    pending=len(index['waiting'])
    if pending:
        lines+=["",f"{pending} registered job receipts await collection in this snapshot."]
    lines+=["","The first cold XXH32 operation still requiring semantics is `ClassLoader.loadClass(String)` at `XXHashFactory.classInstance`, line 164 on 1.7.1 and line 166 on 1.8.0. Cold preservation additionally needs the randomized factory self-checks, their throws and the actual per-release selection. The per-claim table retains the first outstanding cut or transition for each attempt. [Product finding](../../verification/findings.md#vf-new-stream-safe-factory-loader-strict-cold-execution-stops-at-the-safe-xxh-factorys-class-lookup)"]
    PAGE.write_text('\n'.join(lines)+'\n')
    with (HERE/'costs.csv').open('w',newline='') as out:
        fields=['task','trial','arm','job','status','queueSeconds','wholeElapsedSeconds','exportAndSetupSeconds',
                'targetPreparationSeconds','stepSeconds','stepCPUSeconds','processTreePeakBytes','measuredCommandSeconds',
                'commandCPUSeconds','host','memoryMeasure','checkerCommandsSeconds','enumerationJvmSeconds','leavesWithoutSolverMetrics','solverCalls','solverSeconds','withinWholeEnvelope','OSPageCache']
        w=csv.DictWriter(out,fields,extrasaction='ignore',lineterminator='\n')
        w.writeheader()
        for task,rows in sorted(report['attempts'].items()):
            for row in rows:
                w.writerow({**row,**row.get('cost',{}),'task':task})


if __name__=='__main__':
    write()
