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
        r=claims[c['id']]; methods=r['methods']
        jvm=next((x for x in methods.get('jvm',[]) if x['status']=='observed'),None)
        jtext=(f"{jvm['histories']:,} histories" if jvm else 'Open')
        if jvm and 'incorrectUnits' in jvm:jtext+=f", {jvm['incorrectEOF'] if c['id'].startswith('eof') else jvm['incorrectUnits']} disagree"
        native=methods.get('monolith',[]);n=native[-1] if native else {}
        if n.get('gaps'):
            g=next((g for g in n['gaps'] if g.get('id')),{}); nt=f"{g.get('call',g.get('id','refusal'))} at {', '.join(g.get('sites') or [])}"
        else:nt=n.get('status','awaiting receipt')+((' — '+n.get('first','')[:100]) if n.get('first') and n['status'] in ('open','unverifiable') else '')
        addition=r['qualified']
        ranges=[x for x in methods.get('ranges',[]) if 'covered' in x]
        if ranges:
            a=ranges[-1];addition+=f". Native intervals established {a['covered']:,}/{a['selectors']:,} selectors"
            if a['residual']:
                f=a['residual'][0];addition+=f". First open [{f['lo']},{f['hi']})"
        if c['example']=='648':
            trans=methods.get('transition',[])
            if trans:
                a=trans[-1];addition+=f". {a['status']}"
                if a.get('counts'):addition+=f", {a['counts']['public']} public input shapes with symbolic bytes and seed"
                if a.get('first'):addition+=". "+a['first'][:155]
        lines+=['| '+' | '.join([f"{c['example']} · `{c['task']}`",jtext,nt.replace('|','\\|'),addition.replace('|','\\|')])+' |']
    lines+=["","## Reproduction and cost","",
            "Reopen the original UTF-8 claim with `python3 examples/tools/targets/workflow_handoff.py handoff 341 --claim claims/eof.json --markdown`. Use `handoff 648 --markdown` for MurmurHash3 and `handoff 649 --markdown` for XXH32. Reopen the collector bytes and regenerate the per-comparison reviews with `python3 verification/experiments/formal-verification-opportunities/review.py`.","",
            link(PAGE.parent,HERE/'comparison.json','Every per-arm verdict, exact residual interval and first attempt')+" · "+link(PAGE.parent,HERE/'costs.csv','Measured costs, including retries')+" · "+link(PAGE.parent,HERE/'registration.json','Original frozen registration')+" · "+link(PAGE.parent,HERE/'setup-caller.json','Exact setup-caller rebinding'),"",
            "One CPU, 4 GiB and a 600-second envelope were registered per arm. The cost table reports queue wait, export and setup, JVM or checker invocation, solver calls and seconds when emitted, step CPU and runner-sampled process-tree peak bytes. The whole elapsed column includes pipeline preparation. Runs above 600 whole seconds are marked over budget. OS page-cache temperature and authoring time are unknown. No reusable speed or memory claim is made.",""]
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
            o=ctrl['observations']; profile=o.get('startup-profile');extra=''
            if profile:
                jvm=next((x for x in r['methods'].get('jvm',[]) if x.get('cost',{}).get('measuredCommandSeconds')),None)
                share=100*profile['factoryNanos']/1e9/jvm['cost']['measuredCommandSeconds'] if jvm else None
                extra=f" The cold safe factory took {profile['factoryNanos']/1e6:.3f} ms in the profiling launch, and the subsequent single stripe history took {profile['warmHistoryNanos']/1e6:.3f} ms."
                if share is not None:extra+=f" Factory startup was {share:.2f}% of the separately measured census JVM invocation. This sample supplies no basis for a shared-startup performance claim."
            lines.append(f"- lz4-java {side.replace('-', '.')} detected a stale reset at selector 0 and the missing stripe byte at selector 49,152. The false assertion was reached after a normal return. Flipping the factory's own equality check threw before the receiver was returned."+extra+" "+link(PAGE.parent,HERE/ctrl['receipt'],"Factory and caller controls"))
    eof=next((x for x in claims['eof-stream']['methods'].get('controls',[]) if x['status']=='controls observed'),None)
    if eof:lines.append("- The EOF-only control returned correct text on all 5,578 histories and reported another character on all 5,578 subsequent reads. "+link(PAGE.parent,HERE/eof['receipt'],"Second-read control"))
    lines.append("")
    lines+=["## Prior inputs and first attempts","",
            "- UTF-8 reuses the original example 341 source, oracle, JDK 21 classpath and the repair JAR with digest `a9c4200fce16`. Only the BOM subject loads that JAR. The streaming and per-chunk subjects are repository fixtures. The old data already identified 5,448 text mismatches in the per-chunk decoder.",
            "- Codec reuses the 1.14 and 1.15 release JARs, original Incremental source, archived Lean model and kernel receipt. The historical 120-second timeouts belong to 1.15. The first numbered caller class and the setup class differed. Separate registrations retain the two first attempts. The exact setup-class arm requires class digest `2b190de09b60`.",
            "- XXH32 builds on the setup’s digest-checked release JARs and its published empty vector. No prior partition proof was supplied. The authored family has two seeds, 18 lengths and one deterministic payload per length. Arbitrary payloads and seeds are outside it.",
            "- The four offline readiness receipts were ready. The first UTF-8 and XXH32 task jobs nevertheless failed on test-count promises attached to preparation-only steps. The published checker intake uses the offline receipt and release digests. Their original task failures and the earlier Codec setup attempts remain recorded.",
            "",link(PAGE.parent,ROOT/reg['setup'],'Setup record')+" · "+link(PAGE.parent,ROOT/reg['inputLock']['path'],'Input lock')+" · "+link(PAGE.parent,HERE/'collected.json','Collector commits and full archived outputs'),""]
    lines+=["## Stopping point",""]
    audit_path=HERE/'clean-audit.json'
    strong=[k for k,v in claims.items() if v['qualified'].startswith('bounded caller established')]
    if strong and audit_path.exists() and read(audit_path).get('status')=='passed':
        lines+=["**Product outcome reached for the bounded caller.** A fresh proof of the exact setup caller agrees with its independently reproduced release transition proof on "+", ".join(f"`{k}`" for k in strong)+". The independent controls, stale-evidence challenges and fresh XXH32 comparison are linked above."]
    else:
        lines+=["**Product outcome open.** The phase records finite JVM coverage, checked transition evidence where available, and strict cold-entry results separately. The conditions for promoting an original-scope proof or a matched performance improvement have not all been established."]
    pending=len(index['waiting'])
    if pending:lines+=["",f"{pending} registered job receipts await collection in this snapshot."]
    lines+=["","The first cold XXH32 operation still requiring semantics is `ClassLoader.loadClass(String)` at `XXHashFactory.classInstance`, line 164 on 1.7.1 and line 166 on 1.8.0. Cold preservation additionally needs the randomized factory self-checks, their throws and the actual per-release selection. The per-claim table retains the first outstanding cut or transition for each attempt. [Product finding](../../verification/findings.md#vf-new-stream-safe-factory-loader-strict-cold-execution-stops-at-the-safe-xxh-factorys-class-lookup)"]
    PAGE.write_text('\n'.join(lines)+'\n')
    with (HERE/'costs.csv').open('w',newline='') as out:
        fields=['task','trial','arm','job','status','queueSeconds','wholeElapsedSeconds','exportAndSetupSeconds',
                'targetPreparationSeconds','stepSeconds','stepCPUSeconds','processTreePeakBytes','measuredCommandSeconds',
                'commandCPUSeconds','solverCalls','solverSeconds','withinWholeEnvelope','OSPageCache']
        w=csv.DictWriter(out,fields,extrasaction='ignore',lineterminator='\n');w.writeheader()
        for task,rows in sorted(report['attempts'].items()):
            for row in rows:w.writerow({**row,**row.get('cost',{}),'task':task})


if __name__=='__main__':write()
