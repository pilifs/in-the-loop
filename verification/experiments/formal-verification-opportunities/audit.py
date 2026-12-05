"""An independent job opens the sealed collector packets, challenges them, and replays both implementations."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import zipfile
from urllib.parse import unquote, urlparse

from measure import HERE,ROOT,REG,checked,launch,prepared,read,save,sha
from methods import expected_cells
from controls import run_controls
from review import reopened,verify_transition
from targets import interval_cover,runtime,stream_evidence,workflow


def main():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    started=time.monotonic()
    deadline=started+570
    reg=read(REG)
    snapshot=read(HERE/'audit-inputs.json')
    if snapshot["registrationSha256"]!=sha(REG):
        raise ValueError("clean audit input snapshot belongs to another registration")
    jobs=snapshot["jobs"]
    if not jobs or len({j["job"] for j in jobs})!=len(jobs):
        raise ValueError("missing or repeated committed input packet")
    claims={c['id']:c for c in reg['claims']}
    dest=HERE/'audit-output'
    dest.mkdir(parents=True,exist_ok=True)
    evidence=[]
    refusals={}
    kernel_classes={}
    factory_origins={}
    def get(task,arm,trial):
        j=next((x for x in jobs if (x.get('task'),x.get('arm'),x.get('trial'))==(task,arm,trial)),None)
        if j is None:
            raise ValueError(f'missing collector {task}/{arm}/{trial}')
        r,a,files=stream_evidence.read_attempt(ROOT,HERE,j,claims[task],reg)
        if r['status']!='passed' or a.get('error'):
            raise ValueError(f"failed source {j['job']}")
        return j,a,files
    def refuse(name,fn):
        try:
            fn()
        except (ValueError,KeyError) as e:
            refusals[name]=str(e)
        else:
            raise ValueError('accepted mutation: '+name)
    kernel_job,kernel,kernel_files=get('chunks-1-15','kernel','kernel-congruence')
    model=kernel['observation']
    if (model.get('status') != 'established' or model['modelSha256'] != reg['sources']['lib/benchmark/beyond-jbmc/extended/StreamHash.lean']
            or any(v['exit']!=0 for v in model['executions'].values()) or hashlib.sha256(kernel_files['Bridge.lean']).hexdigest()!=model['generatedSha256']):
        raise ValueError('the Lean kernel did not establish the executable-reference bridge')
    for task in ('history-1-7-1','history-1-8-0'):
        mapping,_,_=get(task,'mapping','selector-prefix')
        mapped=reopened(mapping,claims[task],reg)
        if mapped['status']!='checked selector mapping' or mapped['mapping']['coordinates']!=262144:
            raise ValueError('incomplete compiled-coordinate check')
    for task in ('chunks-1-15','history-1-8-0'):
        paired,_,_=get(task,'pair-replay','paired-replay')
        if reopened(paired,claims[task],reg)['expectation']!='yes':
            raise ValueError('numbered target did not validate both release controls')
    with tempfile.TemporaryDirectory(prefix='reopen-stream-') as temp:
        work=Path(temp)
        # The last interval contains all masks of the three-astral-scalar word.
        expected=expected_cells('341')
        guard=claims['units-stream']['guard']
        short=copy.deepcopy(expected)
        short[-1]['hi']-=1
        refuse('final mask missing',lambda:interval_cover.check_cover(guard,short,expected))
        short[0]['hi']+=1
        refuse('same total with an overlapping different mask',lambda:interval_cover.check_cover(guard,short,expected))
        # An actual leaf for the same registered input interval on the other decoder
        # must not be interchangeable with the leaf from the intended implementation.
        _,bom,bom_files=get('units-bom','ranges','first')
        _,reader,reader_files=get('units-stream','ranges','first')
        if not reader['leaves'] or not bom['leaves']:
            raise ValueError('missing two actual decoder leaves')
        swapped=copy.deepcopy(reader)
        swapped['leaves'][0]=bom['leaves'][0]
        refuse('actual BOM leaf substituted for streaming decoder',
               lambda:stream_evidence.ranges(swapped,claims['units-stream'],reader_files,expected))
        item,raw,files=get('history-1-7-1','ranges','first')
        stream_evidence.ranges(raw,claims['history-1-7-1'],files,expected_cells('649'))
        other,_,_=get('units-stream','jvm','first')
        refuse('foreign public caller receipt',lambda:stream_evidence.read_attempt(ROOT,HERE,other,claims['units-bom'],reg))
        wrong=copy.deepcopy(raw)
        wrong['leaves'][0]['binding']='different released receiver'
        refuse('foreign range leaf',lambda:stream_evidence.ranges(wrong,claims['history-1-7-1'],files,expected_cells('649')))
        gap=copy.deepcopy(raw)
        gap['leaves']=[]
        # Removing a leaf from this already open cold arm must still leave the parent open.
        missing=interval_cover.qualify(raw['binding']['guard'],raw['cells'],expected_cells('649'),workflow.canonical_digest(raw['binding']),[],lambda *_:('established',None))
        if missing['status']!='open' or missing['provedSelectors']!=0:
            raise ValueError('accepted missing leaf')
        refusals['missing native leaf']=missing['residual'][0]['reason']
        for ver in ('1-15','1-14'):
            task='chunks-'+ver
            row=claims[task]
            wd=work/ver
            wd.mkdir()
            data=prepared(row,reg,wd,'confirm-setup')
            home,cp=data[1],data[3]
            if not kernel_classes:
                extract_dir=wd/'image'
                jimage=launch([home/'bin/jimage','extract','--dir',extract_dir,'--include',
                               'glob:**/java/lang/Integer.class,glob:**/java/lang/Object.class',home/'lib/modules'],
                              wd,dest,'module-image',50,runtime._verifier_env({'home':str(home)}))
                if jimage['exit']!=0:
                    raise ValueError('cannot read boot classes from pinned module image')
                kernel_classes={k:sha(extract_dir/'java.base'/(k+'.class')) for k in ['java/lang/Integer','java/lang/Object']}
            for key in [task,'resetthree-'+ver]:
                qualification_start=time.monotonic()
                first,a,files=get(key,'transition','setup-class')
                clean,b,otherfiles=get(key,'transition','confirm-setup')
                for certificate,retained in [(a,files),(b,otherfiles)]:
                    verify_transition(claims[key],reg,certificate,retained)
                if (a['binding']!=b['binding'] or a['formulaSha256']!=b['formulaSha256'] or a['methods']!=b['methods']
                        or any(b['classes'].get(k)!=v for k,v in kernel_classes.items())):
                    raise ValueError('changed caller, callee, JDK or repeated transition proof')
                for name,digest in b['classes'].items():
                    if name.startswith('java/'):
                        continue
                    body=next((raw for jar in cp if (raw:=runtime_jar_class(jar,name)) is not None),None)
                    if body is None or hashlib.sha256(body).hexdigest()!=digest:
                        raise ValueError('current released class differs: '+name)
                source=wd/(key+'.smt2')
                source.write_bytes(files['transition.smt2'])
                solver=checked(Path.home()/'tools/z3/z3-5.3.3-x64-glibc-2.39/bin/z3','fcd0ca765d1c0b4eac776f442ec0f10294b9a6416be91fad4e52fa19012c8d01')
                ran=launch([solver,'-smt2',source],wd,dest,'recheck-'+key,60,runtime._verifier_env({'home':str(home)}))
                if ran['exit']!=0 or (dest/ran['stdout']).read_bytes()!=files['z3.stdout']:
                    raise ValueError('countersolver replay differs: '+key)
                miss=copy.deepcopy(a)
                del miss['counts']['crossing']
                refuse(key+' absent crossing premise',lambda:verify_transition(claims[key],reg,miss,files))
                evidence.append(dict(task=key,status='bounded classfile proof reproduced',source=first['job'],independent=clean['job'],equalities=a['distinctUniversalEqualities'],
                                     formula=a['formulaSha256'],publicShapes=a['counts']['public'],solverSeconds=ran['wallSeconds'], qualificationSeconds=time.monotonic()-qualification_start))
            ctrl_dir=dest/('controls-'+ver)
            ctrl_dir.mkdir(exist_ok=True)
            ctrl=run_controls(row,data,wd,ctrl_dir,deadline)
            if ctrl['observation']['released']['observed']==ctrl['observation']['stale-codec']['observed']:
                raise ValueError('original and stale receiver were indistinguishable')
            changed=copy.deepcopy(a['binding'])
            for slot in changed['classpath']:
                if slot['role']=='original':
                    slot['sha256']=ctrl['observation']['stale-codec']['archiveSha256']
            refuse(task+' identical caller, changed receiver',lambda:stream_evidence.check_binding(ROOT,HERE,reg,claims[key],first,changed))
        for version in ('1-7-1','1-8-0'):
            name='history-'+version
            row=claims[name]
            wd=work/('lz4-'+version)
            wd.mkdir()
            data=prepared(row,reg,wd,'confirm')
            home,cp=data[1],data[3]
            jar=next(p for p in cp if p.name.startswith('lz4-java-'))
            classes=wd/'smoke'
            classes.mkdir()
            env=runtime._verifier_env({'home':str(home)})
            src=ROOT/'verification/setups/formal-verification-opportunities/Xxh32Smoke.java'
            built=launch([home/'bin/javac','-J-XX:-UsePerfData','-proc:none','-cp',jar,'-d',classes,src],
                         wd,dest,'compile-origins-'+version,45,env)
            run=launch([home/'bin/java','-XX:-UsePerfData','-cp',os.pathsep.join(map(str,[classes,jar])),'Xxh32Smoke'],
                       wd,dest,'origins-'+version,45,env)
            if built['exit'] or run['exit']:
                raise ValueError('cannot recover original safe class origins')
            actual=json.loads((dest/run['stdout']).read_bytes())
            origins=actual['origins']
            if not all(actual['checks'].values()) or not {'factory','streamingImplementation','superclass1','SafeUtils','Utils','XXHashConstants'}<=set(origins):
                raise ValueError('missing safe factory class or official control')
            bound={}
            with zipfile.ZipFile(jar) as archive:
                for role,fact in origins.items():
                    uri=urlparse(fact['location'])
                    if uri.scheme!='file' or Path(unquote(uri.path)).resolve()!=jar.resolve():
                        raise ValueError('foreign safe implementation '+role)
                    member=fact['class'].replace('.','/')+'.class'
                    bound[role]={'class':fact['class'],'sha256':hashlib.sha256(archive.read(member)).hexdigest()}
            factory_origins[version]={'archiveSha256':sha(jar),'classes':bound,'observed':actual['observed']}
            ctrl_dir=dest/('controls-lz4-'+version)
            ctrl_dir.mkdir(exist_ok=True)
            # A fresh JVM for every mutated deployment, including a factory that fails before return.
            ctrls=run_controls(row,data,wd,ctrl_dir,deadline)['observation']
            if 'AssertionError' not in ctrls['failed-factory']['observed']:
                raise ValueError('changed factory passed')
        k='history-1-8-0'
        j,x,files=get(k,'jvm','first')
        changed=copy.deepcopy(x['binding'])
        changed['guard']='code >= 0 && code < 131072'
        refuse('weakened original range',lambda:stream_evidence.check_binding(ROOT,HERE,reg,claims[k],j,changed))
        new=get(k,'controls','confirm')[1]['observation']
        changed=copy.deepcopy(x['binding'])
        for slot in changed['classpath']:
            if slot['role']=='original':
                slot['sha256']=new['failed-factory']['archiveSha256']
        refuse('warm result after changed factory',lambda:stream_evidence.check_binding(ROOT,HERE,reg,claims[k],j,changed))
        if 'AssertionError' not in new['failed-factory']['observed']:
            raise ValueError('cold factory failure was suppressed')
        for k in ('history-1-7-1','history-1-8-0','units-stream','units-separate','units-bom'):
            left,a,files=get(k,'jvm','first')
            right,b,otherfiles=get(k,'jvm','confirm')
            first_result=reopened(left,claims[k],reg)
            repeat=reopened(right,claims[k],reg)
            if any(first_result.get(f)!=repeat.get(f) for f in ('histories','incorrectUnits','incorrectEOF','failures','cutE')):
                raise ValueError('JVM census differed: '+k)
            evidence.append(dict(task=k,status='full declared JVM census reproduced',source=left['job'],independent=right['job'],histories=first_result['histories']))
    save(dest/'audit.json',dict(schema='clean-stream-audit/v1',status='passed',registrationSha256=sha(REG),
                               evidence=evidence,refusals=refusals,inputsSha256=sha(HERE/'audit-inputs.json'),jdkModuleClasses=kernel_classes, factoryOrigins=factory_origins, kernel=kernel_job['job'],seconds=round(time.monotonic()-started,4)))


def runtime_jar_class(jar,name):
    from targets import runtime_jar
    return runtime_jar.read_class(jar,name)


if __name__=='__main__':
    main()
