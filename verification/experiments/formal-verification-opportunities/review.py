"""Reopen the original comparisons and publish their per-method scope from collected receipts."""
import argparse
import collections
import json
import os
import re
from pathlib import Path
import sys
import tarfile

from measure import HERE, ROOT, REG, read, save, sha
from methods import expected_cells
from targets import native_selectors, recipes, route, sidecar, stream_evidence, workflow
import checker_output
sys.path.insert(0,str(ROOT/'llm-dlc/tools'))
import review_findings


def link(start,path,text):
    return f"[{text}]({os.path.relpath(path,start)})"


def elapsed(value,key):
    item=value.get('timing',{}).get(key,{})
    return item.get('seconds') if isinstance(item,dict) else None


def cost(result,attempt):
    step=(result.get('steps') or [{}])[0]
    obs=attempt.get('observation',{})
    exe=attempt.get('execution',{})
    return dict(wholeElapsedSeconds=elapsed(result,'elapsed') or result.get('wallSeconds'),
                queueSeconds=elapsed(result,'queueWait'),exportAndSetupSeconds=elapsed(result,'preparation'),
                stepSeconds=step.get('wallSeconds'),stepCPUSeconds=step.get('cpuSeconds'),
                processTreePeakBytes=step.get('peakMemoryBytes'),memoryMeasure=step.get('peakMemoryMeasure'),targetPreparationSeconds=attempt.get('targetPreparationSeconds'),
                measuredCommandSeconds=exe.get('wallSeconds'),commandCPUSeconds=exe.get('cpuSeconds'),
                solverCalls=attempt.get('distinctUniversalEqualities'),solverSeconds=exe.get('wallSeconds') if attempt.get('arm')=='transition' else None,
                host=result.get('runner',{}).get('host'),OSPageCache='unknown',unknown='Authoring time and OS cache temperature were not measured. Empty stage metrics mean unavailable.',
                capSeconds=result.get('limits',{}).get('timeoutSeconds'),
                withinWholeEnvelope=(elapsed(result,'elapsed') or result.get('wallSeconds',0))<=600)


def verify_transition(row,registration,a,files):
    """Every independently measured transition case and non-identical identity must be present."""
    want=495 if row['id'].startswith('chunks') else 165
    if (set(a['counts'])!={'restart','zeroLength','buffer','crossing','directBlock','tail','end','oneShot','public'} or
            a['counts']['public']!=want or not all(a['counts'].values()) or
            a['formulaSha256']!=stream_evidence.digest(files['transition.smt2']) or a['execution']['exit']!=0 or
            files['z3.stdout'].decode().splitlines()!=['unsat']*a['distinctUniversalEqualities'] or
            a['distinctUniversalEqualities']<1 or a['modelSha256']!=registration['sources']['lib/benchmark/beyond-jbmc/extended/StreamHash.lean']):
        raise ValueError('partial transition certificate, lost class binding or incomplete solver result')


def reopened(entry, row, registration):
    result,a,files=stream_evidence.read_attempt(ROOT,HERE,entry,row,registration)
    measured=cost(result,a)
    out={'job':entry['job'],'arm':entry['arm'],'trial':entry['trial'],'cost':measured,
         'receipt':f"receipts/{entry['job']}/result.json",'collector':entry['collector']}
    if a.get('error') or result['status']!='passed':
        return {**out,'status':'open','first':a.get('firstFailedOperation','pipeline execution')+' — '+str(a.get('error') or result['summary'])}
    out['binding']=a['binding']
    o=a['observation']
    arm=entry['arm']
    if arm=='ranges':
        summary=stream_evidence.ranges(a,row,files,expected_cells(row['example']))
        native_stats=[]
        incomplete=0
        for leaf in a['leaves']:
            execution=leaf['execution']
            decoded, ended=checker_output.wire.read(files[execution['stdout']].decode(errors='replace'),'prove',execution['exit'],rows=1)
            if ended.ok:
                stats=(decoded.outcomes[0].get('search') or {}).get('native') or {}
                if stats.get('solver_calls') is not None:
                    native_stats.append(stats)
                else:
                    incomplete+=1
            else:
                incomplete+=1
        measured.update(solverCalls=sum(v.get('solver_calls',0) for v in native_stats) if native_stats else None,
                        solverSeconds=sum(v.get('solving_seconds',0) for v in native_stats) if native_stats else None,
                        leavesWithoutSolverMetrics=incomplete,enumerationJvmSeconds=(a.get('selectorObservation') or {}).get('wallSeconds'),
                        checkerCommandsSeconds=sum(l['execution']['wallSeconds'] for l in a['leaves']))
        tail=summary['residual']
        return {**out,'status':summary['status'],'selectors':summary['admitted'],'covered':summary['provedSelectors'],
                'residual':tail,'first':(f"selector {tail[0]['lo']}, {tail[0]['reason']}" if tail else None)}
    if arm=='jvm':
        lines=files['jvm.stdout'].decode().splitlines()
        if row['example']=='341':
            cells=expected_cells('341')
            word_starts={}
            i=bad=bad_eof=0
            for cell in cells:
                expected=bytes.fromhex(cell['label']).decode().encode('utf-16-be').hex()
                for code in range(cell['lo'],cell['hi']):
                    got=json.loads(lines[i])
                    if code==cell['lo']:
                        word_starts[str(code)]={'units':got['units'],'secondEOF':got['eof']}
                    if got['id']!=code:
                        raise ValueError('a JVM selector was lost or duplicated')
                    bad+=expected!=got['units']
                    bad_eof+=got['eof'] is not True
                    i+=1
            if len(lines)!=i or (bad,bad_eof)!=(o['incorrectUnits'],o['incorrectEOF']):
                raise ValueError('raw census disagrees')
            cut=json.loads(lines[3])
            if cut['eof'] is not True or cut['units']!=('fffdfffd' if row['side']=='separate' else '00e9'):
                raise ValueError('cut-é or its independent EOF differs')
            return {**out,'status':'observed','histories':i,'incorrectUnits':bad,'incorrectEOF':bad_eof,'cutE':cut,'wordStarts':word_starts}
        n=262144 if row['example']=='649' else 990
        if lines[-1]!=f'histories {n} failures 0' or o['histories']!=n or o['failures']!=0:
            raise ValueError("released JVM caller did not complete the declared domain")
        if row['example']=='649' and not lines[0].startswith('selection net.jpountz.xxhash.StreamingXXHash32JavaSafe '):
            raise ValueError('wrong generated safe receiver')
        return {**out,'status':'observed','histories':n,'failures':0}
    if arm=='controls':
        if row['example']=='341':
            if (o['released']['secondEOF'],o['character-after-eof']['secondEOF'])!=(5578,0):
                raise ValueError('missing independent EOF control')
        else:
            required=(['stale-codec','high-bit'] if row['example']=='648' else ['stale-xxh','crossing','failed-factory','post-call-false'])
            if not all(k in o for k in required) or o['released']['archiveSha256'] not in [x['sha256'] for x in a['binding']['classpath']]:
                raise ValueError('absent original sibling or mutation check')
            if any(v.get('archiveSha256')==o['released']['archiveSha256'] for k,v in o.items() if k!='released'):
                raise ValueError('mutant has the original archive identity')
        return {**out,'status':'controls observed','observations':{k:{j:v for j,v in d.items() if j!='execution'} for k,d in o.items()}}
    if arm=='transition':
        if o['status']!='established':
            return {**out,'status':'open','first':o.get('firstBlocker')}
        verify_transition(row,registration,a,files)
        return {**out,'status':'checked transitions and caller','counts':a['counts'],'obligations':a['distinctUniversalEqualities'],
                'classes':a['classes'],'methodDigests':a['methods'],'formulaSha256':a['formulaSha256'],'trusted':a['trusted']}
    if arm=='mapping':
        from targets import runtime_jar
        original=files['original.jvm-bytecode']
        projected=files['projected.jvm-bytecode']
        prefix=o['unchangedPrefixBytes']
        body=lambda data:runtime_jar._declarations(data,with_code=True)[1]['history','(I)I'][1]
        if (stream_evidence.digest(original)!=a['binding']['entry']['classSha256'] or
                stream_evidence.digest(projected)!=o['projectedClassSha256'] or not prefix or
                body(original)[:prefix]!=body(projected)[:prefix] or stream_evidence.digest(body(original)[:prefix])!=o['prefixSha256']
                or o['coordinates']!=262144 or a['execution']['exit']!=0):
            raise ValueError('altered compiled selector prefix or incomplete coordinate census')
        return {**out,'status':o['status'],'mapping':o}
    if arm=='pilots':
        if o['status']=='established' and (len(o['shapes'])!=24 or
                files['z3.stdout'].decode().splitlines()!=['unsat']*a['distinctUniversalEqualities'] or
                stream_evidence.digest(files['transition.smt2'])!=a['formulaSha256']):
            raise ValueError('incomplete crossing/reset pilot')
        return {**out,'status':o['status'],'first':o.get('firstBlocker'),'transitions':o['shapes'],
                'formulaSha256':a['formulaSha256'],'premise':o['premise']}
    if arm=='kernel':
        console=files.get('kernel-bridge.stdout',b'').decode(errors='replace')
        if o['status']=='established' and (o['generatedSha256']!=stream_evidence.digest(files['Bridge.lean'])
                or 'StreamHash.arbitrary_stream' not in console or 'StreamHash.reset_stream' not in console
                or any(x['exit'] != 0 for x in o['executions'].values())):
            raise ValueError('missing original model theorem or incomplete kernel receipt')
        return {**out,'status':o['status'],'first':o.get('first'),'kernel':o,
                'printedAxioms':{name:[a.strip() for a in axioms.split(',')] for name,axioms in
                                     re.findall(r"'(ReleasedStream\.[^']+)' depends on axioms: \[([^\]]*)\]",console,re.S)}}
    if arm in ('replay','pair-replay'):
        packet=HERE/'receipts'/entry['job']/'numbered-replay.tar.gz'
        stream_evidence.contents(packet,entry['numberedPackSha256'])
        if arm=='pair-replay':
            number=next((ROOT/'examples').glob(row['example']+'-*'))
            rel=(number.relative_to(ROOT)/o['path']).as_posix()
            with tarfile.open(packet) as tar:
                validated=json.loads(tar.extractfile(rel).read())
            if (validated['attempt']['execution']['status']!='completed' or validated['conclusion']['expectation']!='yes'
                    or len(validated['claim']['target']['revisions'])!=2 or o.get('expectation')!='yes'):
                raise ValueError('paired target did not validate both releases')
        return {**out,'status':str(o.get('status') or o.get('execution')),'targetReceipt':o['path'],
                'expectation':o.get('expectation'),'originalPacket':str(packet.relative_to(HERE))}
    if arm=='monolith':
        decoded,ended=checker_output.wire.read(files.get('checker.stdout',b'').decode(errors='replace'),'prove',a['execution']['exit'],rows=1)
        if not ended.ok:
            return {**out,'status':'open','first':o.get('firstBlocker') or ended.reason}
        answer,=decoded.outcomes
        stated=answer.get('stated') or {}
        search=answer.get('search') or {}
        gaps=search.get('gaps') or stated.get('gaps') or []
        if not gaps and isinstance(search.get('statement'),dict):
            gaps=search['statement'].get('gaps') or []
        gap=next((g for g in gaps if isinstance(g,dict) and g.get('id')),None)
        first=(f"{gap.get('call',gap['id'])} at {', '.join(gap.get('sites') or [])}" if gap else o.get('reason') or o.get('firstBlocker'))
        stats=search.get('native') or {}
        measured.update(solverCalls=stats.get('solver_calls'),solverSeconds=stats.get('solving_seconds'),checkerPhases=search.get('phases'))
        return {**out,'status':str(answer.get('verdict','open')),'first':first,
                'gaps':gaps,'checkerTarget':answer.get('target')}
    raise ValueError('unrecognized arm')


def validated(study):
    d=read(REG)
    found=collections.defaultdict(list)
    blocked=[]
    for item in study['jobs']:
        row=next((r for r in d['claims'] if r['id']==item['task']),None)
        if not row:
            blocked.append({'job':item['job'],'first':'pipeline stopped before the measurement record','row':item['row']})
            continue
        try:
            record=reopened(item,row,d)
        except (KeyError, IndexError, OSError, ValueError, TypeError, StopIteration, tarfile.TarError) as exc:
            record={'job':item['job'],'arm':item['arm'],'trial':item['trial'],'status':'open',
                    'first':f'qualification: {exc}','receipt':f"receipts/{item['job']}/result.json"}
        found[row['id']].append(record)
    for rows in found.values():
        rows.sort(key=lambda row: row['job'])
    return d,found,blocked


def counts(d):
    return {k:len(v) if isinstance(v,list) else v for k,v in d.items()}


def audit_record():
    pointer=HERE/"clean-audit-source.json"
    if not pointer.is_file():
        return {}
    ref=read(pointer)
    directory=HERE/"receipts"/ref["job"]
    result=json.loads(stream_evidence.contents(directory/"result.json",ref["resultSha256"]))
    stream_evidence.contents(directory/"evidence.tar.gz",ref["packSha256"])
    audit=json.loads(stream_evidence.contents(HERE/"clean-audit.json",ref["outputSha256"]))
    if (result["id"]!=ref["job"] or result["status"]!="passed" or audit["registrationSha256"]!=sha(REG)
            or not any(o["path"].endswith("/audit-output/audit.json") and o["sha256"]==ref["outputSha256"] for o in result["outputs"])):
        raise ValueError("unqualified independent audit result")
    return audit


def historical_scalar(claim, registration):
    """Reuse only the archived four-byte subclaim on the original guard, entry and classpath."""
    if claim['example']!='341' or claim['id']=='units-separate':
        return None
    folder=ROOT/'examples/341-utf8-chunk-boundaries'
    example=read(folder/'example.json')
    target=sidecar.load(folder,example)
    task='four-byte-'+claim['task']
    plan=route.resolve(folder,example,target,task)
    if (plan.claim['assume']!='code >= 4 && code < 12' or plan.claim['bounds']!=claim['bounds']
            or plan.claim['assert']!='result == 1' or recipes.translate(plan).entry!=claim['entry']):
        raise ValueError('historical scalar registration changed')
    rows=native_selectors.evidence(folder,plan)
    accepted=next((r for r in rows if r['status']=='established' and r['checked']==r['admitted']==8),None)
    if accepted is None:
        return None
    path=folder/accepted['record']
    raw=read(path)
    original=read(folder/'records/partitions.json')[claim['side']]['classpath']
    if (raw['admitted']!=list(range(4,12)) or raw['JDK']['JAVA_RUNTIME_VERSION']!='21.0.13+9-LTS'
            or [(a['role'],a['sha256']) for a in raw['classpath']]!=[(a['role'],a['sha256']) for a in original if a['role']!='driver']):
        raise ValueError('four-byte proof is bound to a different JVM deployment')
    return {'task':task,'selectors':raw['admitted'],'record':str(path.relative_to(ROOT)),'sha256':sha(path),
            'checker':raw['checker'],'JDK':raw['JDK'],'historicalCost':raw['cost']}


def summarize(reg,found):
    claims={}
    audit=audit_record()
    for row in reg['claims']:
        key=row['id']
        num=row['example']
        side=row['side']
        own=found.get(key,[])
        control={'341':'units-stream','648':'chunks-'+side.replace('.','-'),'649':key}[num]
        census={'341':'units-'+side,'648':control,'649':key}[num]
        linked=list(own)
        if num in ('648','649'):
            pair_task='chunks-1-15' if num=='648' else 'history-1-8-0'
            for paired in found.get(pair_task,[]):
                if paired['arm']=='pair-replay' and paired not in linked:linked.append(paired)
        for name,arm in [(control,'controls'),(census,'jvm')]:
            for r in found.get(name,[]):
                if r['arm']==arm and r not in linked:
                    linked.append(r)
        sources=[]
        for r in linked:
            p=HERE/r['receipt']
            sources.append({'path':str(p.relative_to(ROOT)),'sha256':sha(p)})
            pack=p.parent/'evidence.tar.gz'
            if pack.is_file():
                sources.append({'path':str(pack.relative_to(ROOT)),'sha256':sha(pack)})
            numbered=p.parent/'numbered-replay.tar.gz'
            if numbered.is_file():
                sources.append({'path':str(numbered.relative_to(ROOT)),'sha256':sha(numbered)})
        trials={arm:[r for r in linked if r['arm']==arm] for arm in ('monolith','ranges','transition','jvm','controls','replay','kernel','pilots','mapping','pair-replay')}
        good=[r for r in trials['transition'] if r['status']=='checked transitions and caller']
        jvm=[r for r in trials['jvm'] if r['status']=='observed']
        controls=[r for r in trials['controls'] if r['status']=='controls observed']
        methods_in_cap=lambda r: 0 < (r.get('cost',{}).get('wholeElapsedSeconds') or float('inf')) <= 600
        baselines=[r for r in trials['monolith'] if r.get('gaps') or r.get('first')]
        baseline=next((r for r in baselines if r['trial'] in ('whole-job','whole-setup')),None)
        baseline=baseline or next((r for r in baselines if r['trial']=='setup-class'),None) or next(iter(baselines),None)
        first=(baseline or {}).get('first') or 'Strict baseline receipt outstanding.'
        if baseline and baseline.get('gaps'):
            gap=next((g for g in baseline['gaps'] if g.get('id')), {})
            if gap:
                first=f"{gap.get('call',gap['id'])} at {', '.join(gap.get('sites') or [])}"
        restricted=[r for r in trials['ranges'] if r.get('residual')]
        active=next((r for r in restricted if r['trial']=='whole-job'),None) or next(iter(reversed(restricted)),None)
        if active:
            cell=active['residual'][0]
            first=f"selector {cell['lo']} (word/seed-length {cell['label']!r}, first mask 0, interval [{cell['lo']},{cell['hi']})): "+str(cell['reason'])
            if cells_gap:=next((v for v in (baseline or {}).get('gaps',[]) if v.get('call')),None):
                if 'checker met' in str(cell['reason']):
                    first=f"selector {cell['lo']} (mask 0), {cells_gap['call']} at {', '.join(cells_gap.get('sites') or [])}"
        if key=='units-separate' and jvm:
            first='The original universal units question is refuted at selector 3. The independent second EOF still holds on the complete finite JVM domain.'
        if num=='649' and baseline and baseline.get('gaps'):
            first=baseline['first']
        first_cell=None
        if active:
            cell=active['residual'][0]
            first_cell={'selector':cell['lo'],'exclusiveEnd':cell['hi'],'wordOrSeedLength':cell['label'],'mask':0,
                        'firstOperation':cell['reason']}
            if jvm and num=='341':
                first_cell['originalJVM']=jvm[-1]['wordStarts'][str(cell['lo'])]
            elif jvm and num=='649':
                first_cell['originalJVM']={'normalReturn':1,'coversFullRegisteredHistory':True}
        qualified='open'
        if jvm and num in ('341','649'):
            if num=='341' and key=='units-separate':
                qualified='refuted on original JVM at selector 3'
            else:
                qualified='covered on the finite original JVM domain'
        if num=='648':
            goodtrials={r['trial'] for r in good}
            exact=[r for r in good if r['trial'] in ('setup-class','confirm-setup') and methods_in_cap(r)]
            agree=(len(exact)==2 and exact[0]['binding']==exact[1]['binding'] and
                   exact[0]['formulaSha256']==exact[1]['formulaSha256'] and exact[0]['counts']==exact[1]['counts'])
            exact_controls={r['trial'] for r in controls if r['trial'] in ('setup-class','confirm-setup')}
            audited=next((r for r in audit.get('evidence',[]) if r['task']==key and 'formula' in r),None)
            if (agree and exact_controls=={'setup-class','confirm-setup'} and audited
                    and audited['formula']==exact[0]['formulaSha256'] and {audited['source'],audited['independent']}=={r['job'] for r in exact}):
                qualified='bounded caller established by released bytecode transitions'
                first='Cold JVM bootstrap and arrays beyond eight lie outside this proof.'
            elif good:
                qualified='transition certificate recorded; independent exact-class check open'
            failed=next((r for r in reversed(trials['transition']) if r['status']=='open'),None)
            if failed:
                first=failed['first']
        if audit and qualified.startswith('bounded caller established'):
            for file in [HERE/'clean-audit.json', HERE/'clean-audit-source.json']:
                sources.append({'path':str(file.relative_to(ROOT)),'sha256':sha(file)})
        # Across attempts, retain reusable positive leaves only on the identical binding.
        # This inventory never counts the combined search as a single 600-second arm.
        unions={}
        if restricted:
            cells=expected_cells(num)
            for attempt in restricted:
                identity=workflow.canonical_digest(attempt['binding'])
                group=unions.setdefault(identity,{'intervals':set(),'jobs':[],'summedWholeSeconds':0})
                open_keys={(c['lo'],c['hi']) for c in attempt['residual']}
                group['intervals'].update((c['lo'],c['hi']) for c in cells if (c['lo'],c['hi']) not in open_keys)
                group['jobs'].append(attempt['job'])
                group['summedWholeSeconds']+=attempt.get('cost',{}).get('wholeElapsedSeconds') or 0
            for group in unions.values():
                group['intervals']=sorted(group['intervals'])
                group['provedSelectors']=sum(hi-lo for lo,hi in group['intervals'])
        historical=historical_scalar(row,reg)
        original_residual=None
        if historical is not None:
            sources.append({'path':historical['record'],'sha256':historical['sha256']})
            covered=set(historical['selectors'])
            for union in unions.values():
                for low,high in union['intervals']:covered.update(range(low,high))
            missing=next((c for c in expected_cells(num) if any(code not in covered for code in range(c['lo'],c['hi']))),None)
            if missing:
                selector=next(code for code in range(missing['lo'],missing['hi']) if code not in covered)
                original_residual={'selector':selector,'wordHex':missing['label'],'mask':selector-missing['lo'],
                                   'interval':[missing['lo'],missing['hi']],'retainedSelectors':len(covered)}
                if jvm and selector==missing['lo']:
                    original_residual['originalJVM']=jvm[-1]['wordStarts'][str(selector)]
        refs=collections.defaultdict(list)
        for r in linked:
            refs[r['arm']].append({k:v for k,v in r.items() if k not in ('binding','methodDigests','classes','trusted')})
        claims[key]={'example':num,'task':key,'qualified':qualified,'firstOpen':first,'firstCell':first_cell,'historicalScalar':historical,'firstOpenAcrossReceipts':original_residual,'retainedIntervalUnions':unions,'methods':dict(refs),'sources':sources}
    return claims


def public_sides(folder, registration, summaries):
    """Expose the actual observable and release receipt beside each registered question."""
    number=registration["example"]
    key=registration["id"]
    if number=="648":
        family=key.split("-",1)[0]
        ids={"parent":family+"-1-14","fix":family+"-1-15"}
    elif number=="649":
        ids={"parent":"history-1-7-1","fix":"history-1-8-0"}
    elif registration["subject"]=="bom":
        ids={"fix":key}
    else:
        family=key.split("-",1)[0]
        ids={"parent":family+"-stream","fix":family+"-separate"}
    sides={}
    for side,task in ids.items():
        if task not in summaries:
            continue
        summary=summaries[task]
        methods=summary["methods"]
        jvm=next((r for r in reversed(methods.get("jvm",[])) if r["status"]=="observed"),None)
        if not jvm:
            sides[side]={"conclusion":"open","firstOpen":summary["firstOpen"]}
            continue
        if number=="341":
            disagreements=jvm["incorrectUnits"] if task.startswith("units") else jvm["incorrectEOF"]
            value={"histories":jvm["histories"],"disagreements":disagreements,
                   "splitE":jvm["cutE"]["units"] if task.startswith("units") else jvm["cutE"]["eof"]}
        elif number=="649":
            value={"histories":jvm["histories"],"disagreements":jvm["failures"],
                   "receiver":"net.jpountz.xxhash.StreamingXXHash32JavaSafe","seeds":[0,-1],"lengths":[0,17]}
        else:
            value={"combinedControlChecks":jvm["histories"],"checksForThisCaller":jvm["histories"]//2,"controlDisagreements":jvm["failures"]}
        sides[side]={"conclusion":"matched" if number!="648" or summary["qualified"].startswith("bounded caller") else "observed only",
                     "observation":value,"qualified":summary["qualified"],"firstOpen":summary["firstOpen"],
                     "receipt":os.path.relpath(HERE/jvm["receipt"],folder)}
        if number=="341" and key=="units-stream" and task=="units-separate":
            sides[side]["conclusion"]="observed only"
            sides[side]["scope"]="separately registered per-chunk defect control"
        if number=="648":
            proof=next((r for r in methods.get("transition",[]) if r["trial"]=="confirm-setup" and "counts" in r),None)
            if proof:
                sides[side]["boundedProof"]={"shapes":proof["counts"]["public"],"symbolic":"all bytes and all 32-bit seeds",
                    "formula":proof["formulaSha256"],"receipt":os.path.relpath(HERE/proof["receipt"],folder)}
    if number=="341" and registration["subject"]=="bom":
        sides["parent"]={"conclusion":"outside registered deployment","reason":"Only the repair JAR is admitted by the BOM wrapper."}
    return sides


def dump_page(directory,text):
    (directory/'review.md').write_text(text.rstrip()+'\n')


def publish():
    index=read(HERE/'collected.json')
    reg,found,failed=validated(index)
    claims=summarize(reg,found)
    clean=audit_record()
    core=[k for k,v in claims.items() if v['qualified'].startswith('bounded caller established')]
    mapped=[k for k,v in claims.items() if any(x['status']=='checked selector mapping' for x in v['methods'].get('mapping',[]))]
    paired={v['example'] for v in claims.values() if any(x.get('expectation')=='yes' for x in v['methods'].get('pair-replay',[]))}
    reached=bool(core and clean.get('status')=='passed' and set(mapped)=={'history-1-7-1','history-1-8-0'} and paired=={'648','649'})
    stopping={'status':'reached' if reached else 'open','boundedPublicDecisions':core,
              'checkedFreshCoordinates':mapped,'validatedReleasePairs':sorted(paired),
              'independentAudit':clean.get('status','awaiting passed collected audit'),'performanceClaim':None}
    out=HERE/'comparison.json'
    save(out,dict(schema='registered-stream-comparison/v1',registrationSha256=sha(REG),
              claims=claims,attempts=found,pipelineStops=failed,waiting=index['waiting'],stoppingPoint=stopping))
    evidence_digest=sha(out)
    for name in reg['comparisons']:
        folder=ROOT/name
        pair=read(folder/'comparison.json')
        plan=read(folder/'plan.json')
        registrations=plan['claims']
        r={k:claims[k] for k in [c['id'] for c in registrations]}
        review=dict(schema='stream-project-review/v1',state='reported',url=pair['url'],kind=pair['kind'],assessment='stream-partitions',
                    revisions={'parent':pair['before'],'fix':pair['after']},claims=[],maintainerQuestions=[],summary=pair['title'])
        for row in registrations:
            c=claims[row['id']]
            if row['role']=='Remaining defect':
                sides={}
                for label,key in [('parent','units-stream'),('fix','units-separate')]:
                    measured=next((a for a in found.get(key,[]) if a['arm']=='jvm' and 'cutE' in a),None)
                    sides[label]=({'observation':measured['cutE']['units'],'conclusion':'matched',
                                  'receipt':os.path.relpath(HERE/measured['receipt'],folder)} if measured else {'conclusion':'open'})
                review['claims'].append(dict(id=row['id'],role=row['role'],statement=row['prediction'],
                    domain=row['domain'],expected={'parent':'00e9','fix':'fffdfffd'},sides=sides))
            else:
                review['claims'].append(dict(id=row['id'],role=row['role'],statement=row['domain'],subject=row['subject'],
                                              boundSide=row['side'],qualified=c['qualified'],firstOpen=c['firstOpen'],
                    independentControl=row['control'],falsifier=row['falsifier'],methods=row['methods'],toolchains=row['roleToolchains'],
                    sides=public_sides(folder,row,claims)))
        if registrations[0]['example']=='648':
            review['primaryOutcome']='covered' if all(v['qualified'].startswith('bounded caller established') for v in r.values()) else 'open'
            review['assurance']='bounded released bytecode transitions and original caller under prepared JDK bootstrap'
            review['broaderObligation']='Arrays longer than eight and unbounded Java receiver composition remain open.'
        elif registrations[0]['example']=='649':
            review['primaryOutcome']='covered' if all(v['qualified']=='covered on the finite original JVM domain' for v in r.values()) else 'open'
            review['assurance']='exhaustive original JVM on the two registered finite deployments'
            review['broaderObligation']='Cold factory selection, randomized self-tests, exceptional startup and arbitrary inputs remain open.'
        elif pair['kind']=='fixture':
            review['primaryOutcome']='refuted' if claims['units-separate']['qualified'].startswith('refuted') else 'open'
            review['changeOutcome']='covered' if review['primaryOutcome']=='refuted' else 'open'
            review['assurance']='original two-fixture JVM observations'
            review['broaderObligation']='The unresolved native mask intervals and the separate EOF constructor remain independently scoped.'
        else:
            review['primaryOutcome']='covered' if all(v['qualified']=='covered on the finite original JVM domain' for v in r.values()) else 'open'
            review['assurance']='exhaustive original JVM on the registered repair JAR and BOM transformation'
            review['broaderObligation']='The whole-domain strict proof on the repaired BOM deployment remains open.'
        review['firstAttempts']={key:{arm:[{'job':entry['job'],'trial':entry['trial'],'status':entry['status'],
                              'receipt':os.path.relpath(HERE/entry['receipt'],folder)} for entry in rows]
                         for arm,rows in rec['methods'].items()} for key,rec in r.items()}
        review['setupRecord']=os.path.relpath(ROOT/reg['setup'],folder)
        review['inputLock']={**reg['inputLock'],'path':os.path.relpath(ROOT/reg['inputLock']['path'],folder)}
        review['readiness']={key:os.path.relpath(ROOT/'verification/readiness/receipts'/(key+'.json'),folder)
                             for key in {row['readiness'] for row in registrations}}
        review['findings']=review_findings.findings(review)
        save(folder/'review.json',review)
        head=review_findings.headline(review,anchors=False)
        if isinstance(head,list):
            head='\n'.join(head)
        if pair['kind']=='fixture':
            head='**Remaining defect.** The per-chunk decoder loses a split multibyte character. Its two-fixture JVM observations and receipts are registered as `RC-f9513f7408`.'
        lead={'fixture':'At the split inside é, the streaming reader returns <code>00e9</code> and the deliberately wrong per-chunk decoder returns <code>fffdfffd</code>. Each reads EOF again.','release':''}.get(pair['kind'],'')
        if any(c['subject']=='xxh32-stream' for c in registrations) and all('covered on the finite' in c['qualified'] for c in r.values()):
            lead='All 262,144 fixed histories on each release returned the scalar prefix, empty and final digests, with both framed inputs intact. The strict cold factory still needs its class-loading and startup semantics.'
        if any(c['subject']=='bom' for c in registrations) and all('covered on the finite' in c['qualified'] for c in r.values()):
            lead='The repaired Commons IO JAR preserved all UTF-16 units and the second EOF across 5,578 framed inputs. The parent JAR is outside this registered BOM deployment.'
        if any(c['subject']=='codec-stream' for c in registrations):
            lead=('Both releases satisfy the two-update and restart callers for every byte array through eight and every Java int seed in the registered domain. The two-update caller preserves every input byte. Both final reads agree with the released one-shot operation.'
                  if all(rec['qualified'].startswith('bounded caller established') for rec in r.values()) else
                  'The original JVM passed 990 sample checks on each release. The checked transition proofs below cover symbolic bytes and seeds; the per-release rows give their independent qualification status.')
        page=['# '+pair['title'],'',lead, '',head or '', '',f"Comparison `{pair['before']}` → `{pair['after']}`.",'',
              '| Original question | Evidence | First broader obligation or stop | Open the receipt |','|---|---|---|---|']
        for k,rec in r.items():
            first=str(rec['firstOpen']).replace('|','\\|')
            methods=rec['methods']
            ref=next((r for r in reversed(methods.get('transition',[])) if r.get('counts')),None) or next(iter(methods.get('jvm',[])),None)
            receipt=link(folder,HERE/ref['receipt'],ref['arm']) if ref else 'awaiting collector'
            page.append(f"| `{k}` | {rec['qualified']} | {first[:440]} | {receipt} |")
        if pair['kind']=='fixture':
            first=next((q for q in found.get('eof-separate',[]) if q['arm']=='monolith'),None)
            if first:
                page+=['','Shared product limitation **VF-NEW-stream-eof-symbolic-slice**. Strict execution stops at `chunks.Decoder.decode:9` constructing a String from a symbolic byte slice, before it observes the second EOF. '+link(folder,HERE/first['receipt'],'First failed operation and receipt')]
        if any(c['subject']=='xxh32-stream' for c in registrations):
            page+=['','Shared product limitation **VF-NEW-stream-safe-factory-loader**. The cold checker first stops at `XXHashFactory.classInstance` (line 164 on 1.7.1, line 166 on 1.8.0), calling `ClassLoader.loadClass(String)`. The JVM selected the generated JavaSafe class. A proof from cold entry still needs to account for loader selection, both randomized self-checks and failure propagation.']
            for c in registrations:
                baseline=next((x for x in found.get(c['id'],[]) if x['arm']=='monolith'),None)
                if baseline:
                    page+=['',link(folder,HERE/baseline['receipt'],c['side']+' cold first attempt')]
        page+=['',link(folder,folder/'plan.json','Frozen claims, controls and falsifiers')+' · '+link(folder,out,'Every arm, receipt and cost')]
        dump_page(folder,'\n'.join(page))
    for num in ('341','648','649'):
        folder=next((ROOT/'examples').glob(num+'-*'))
        ex=read(folder/'example.json')
        target=sidecar.load(folder,ex)
        records={}
        mappings = expected_cells(num) if num in ("341","649") else None
        if mappings:
            save(folder/"records/stream-intervals.json",{"cells":mappings,"registration":sha(REG)})
        for row in reg['claims']:
            if row['example']!=num:
                continue
            plan=route.resolve(folder,ex,target,row['task'])
            records[row['task']]={'claimDigest':workflow.canonical_digest(plan.claim),'inputsKey':workflow.inputs_key(plan),'comparison':str(out.relative_to(ROOT)),
                                  'comparisonSha256':evidence_digest,'collectorIndexSha256':sha(HERE/'collected.json'),**({'intervalSha256':sha(folder/'records/stream-intervals.json')} if mappings else {}),'targetSha256':sha(folder/'target.json'),'review':os.path.relpath(ROOT/row['comparison']/'review.md',folder)}
        save(folder/'records/stream-evidence.json',dict(schema='numbered-stream-evidence/v1',tasks=records))
    return claims


if __name__=='__main__':
    publish()
