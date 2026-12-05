"""Run isolated changed implementations through the original released caller and its sibling."""
import json
import os
from pathlib import Path
import struct
import time
import zipfile
from measure import launch,sha
from targets import runtime,runtime_jar


def changed_class(data,name,desc,kind):
    pool,methods,_=runtime_jar._declarations(data,with_code=True)
    _,code,handlers=methods[name,desc]
    if handlers or data.count(code)!=1:
        raise ValueError("ambiguous selected method")
    changes=bytearray(code)
    if kind in ('stale-codec','stale-xxh'):
        field='unprocessedLength' if kind=='stale-codec' else 'memSize'
        at=7 if kind=='stale-codec' else 53
        tag,(_,nt)=pool[int.from_bytes(code[at+1:at+3],'big')]
        if code[at]!=0xb5 or tag!=9 or pool[pool[nt][1][0]][1]!=field:
            raise ValueError("original reset field differs")
        changes[at:at+3]=bytes([0x58,0,0])  # consume receiver and value, omit only the field write
    elif kind=='high-bit':
        at=1
        if code[:4]!=bytes([0x1a,0x11,0,255]):
            raise ValueError("pending high-byte load differs")
        changes[3]=127
    elif kind=='crossing':
        at=75
        if code[at:at+2]!=bytes([0x10,16]) or code[81:83]!=bytes([0x64,0xb8]):
            raise ValueError("stripe completion arraycopy differs")
        changes[at+1]=15
    else:
        at=243
        if code[at]!=0x9f or code[at+3]!=0xbb:
            raise ValueError("32-bit factory self-test differs")
        changes[at]=0xa0
    return data.replace(code,changes,1),at


def run_controls(row,data,work,dest,deadline):
    folder,home,plan,cp,_,binding,prep=data
    env=runtime._verifier_env({'home':str(home)})
    observations={}
    def cmd(label,cmd):
        return launch(cmd,work,dest,label,min(75,deadline-time.monotonic()-2),env)
    def java(label,classes,main,*args):
        return cmd(label,[home/'bin/java','-XX:-UsePerfData','-cp',os.pathsep.join(map(str,classes)),main,*args])
    if row['example']=='341':
        classes=work/'late'
        classes.mkdir()
        source=work/'Inputs.java'
        text=(folder/'both/chunks/Inputs.java').read_text()
        old='InputStreamReader reader = new InputStreamReader(input, StandardCharsets.UTF_8)'
        new='java.io.Reader reader = new java.io.FilterReader(new InputStreamReader(input, StandardCharsets.UTF_8)) { boolean ended; public int read() throws IOException { if (ended) return 88; int val=super.read(); ended=val == -1; return val; } }'
        if text.count(old)!=1:
            raise ValueError('original EOF call differs')
        source.write_text(text.replace(old,new))
        build=cmd('build-eof-control',[home/'bin/javac','-cp',os.pathsep.join(map(str,cp)),'-d',classes,source])
        if build['exit']!=0:
            raise ValueError('compile independent second-read control')
        for label,deployment in [('released',cp),('character-after-eof',[classes,*cp])]:
            ran=java(label,deployment,'chunks.DecodeCases')
            if ran['exit']!=0:
                raise ValueError('EOF control JVM '+label)
            events=[json.loads(s) for s in (dest/ran['stdout']).read_text().splitlines()]
            if len(events)!=5578 or [e['id'] for e in events]!=list(range(5578)):
                raise ValueError('control census')
            observations[label]={'units':[e['units'] for e in events],'secondEOF':sum(e['eof'] is True for e in events),'cutE':events[3],'execution':ran}
        if observations['released']['units']!=observations['character-after-eof']['units'] or observations['released']['secondEOF']!=5578 or observations['character-after-eof']['secondEOF']!=0:
            raise ValueError('EOF property missed the changed read')
        for result in observations.values():
            del result['units']
    else:
        codec=row['example']=='648'
        original=next(p for p in cp if (p.name.startswith('commons-codec-') or p.name.startswith('lz4-java-')))
        classes=work/'controls'
        classes.mkdir()
        helper=folder/'controls'/('CodecWitness.java' if codec else 'FalseAfterReturn.java')
        b=cmd('compile-control',[home/'bin/javac','-cp',os.pathsep.join(map(str,cp)),'-d',classes,helper,*([folder/'controls/FactoryProfile.java'] if not codec else [])])
        if b['exit']!=0:
            raise ValueError('compile released sibling control')
        if codec:
            pre='org/apache/commons/codec/digest/MurmurHash3$IncrementalHash32x86'
            variants=[('stale-codec',pre,'start','(I)V'),('high-bit',pre,'orBytes','(BBBB)I')]
        else:
            pre='net/jpountz/xxhash/'
            variants=[('stale-xxh',pre+'AbstractStreamingXXHash32Java','reset','()V'),
                      ('crossing',pre+'StreamingXXHash32JavaSafe','update','([BII)V'),
                      ('failed-factory',pre+'XXHashFactory','<init>','(Ljava/lang/String;)V')]
        for label,owner,method,desc in [('released','','',''),*variants]:
            archive=original
            site=None
            if label!='released':
                archive=work/(label+'.jar')
                with zipfile.ZipFile(original) as src,zipfile.ZipFile(archive,'w') as dst:
                    for entry in src.infolist():
                        raw=src.read(entry)
                        if entry.filename==owner+'.class':
                            raw,site=changed_class(raw,method,desc,label)
                        dst.writestr(entry,raw)
                if site is None:
                    raise ValueError('missing class for '+label)
            deployment=[classes,*(archive if p==original else p for p in cp)]
            if codec:
                ran=java(label,deployment,'CodecWitness')
                stdout=(dest/ran['stdout']).read_text().strip()
                words=stdout.split()
                if ran['exit']!=0 or len(words)!=8:
                    raise ValueError('missing actual/reference digests for '+label)
                held=words[1]==words[3]
                if held!=(label=='released') or (label=='released' and words[5:]!=['true','reset','true']):
                    raise ValueError('undetected '+label)
                outcome=stdout
            else:
                code=49152 if label in ('released','crossing') else 0
                ran=java(label,deployment,'streams.HistoryCases',str(code),str(code+1))
                stdout=(dest/ran['stdout']).read_text()
                stderr=(dest/ran['stderr']).read_text()
                if label=='failed-factory':
                    if ran['exit']==0 or 'AssertionError' not in stderr or 'XXHashFactory.<init>' not in stderr:
                        raise ValueError('suppressed failing cold self-check')
                    outcome='factory self-test threw AssertionError before the caller returned'
                else:
                    want={'released':'histories 1 failures 0','stale-xxh':'first failure 0 -2','crossing':'first failure 49152 -3'}[label]
                    if ran['exit']!=0 or want not in stdout:
                        raise ValueError('unexpected '+label+' control: '+stdout[-200:])
                    outcome=want
            observations[label]=dict(changedClass=owner or None,bci=site,archiveSha256=sha(archive),observed=outcome,execution=ran)
        if not codec:
            profile=java('profile-factory',[classes,*cp],'FactoryProfile')
            words=(dest/profile['stdout']).read_text().split()
            if profile['exit'] or words[::2]!=['factoryNanos','resetControlsNanos','warmHistoryNanos']:
                raise ValueError('cold factory/profile controls failed')
            observations['startup-profile']={**dict(zip(words[::2],map(int,words[1::2]))),'execution':profile}
            ran=java('false-after-return',[classes,*cp],'FalseAfterReturn')
            if ran['exit']==0 or 'post-call false after return 1' not in (dest/ran['stderr']).read_text():
                raise ValueError('normal-return control unreachable')
            observations['post-call-false']={'observed':'normal return 1 then AssertionError','execution':ran}
    return dict(binding=binding,targetPreparationSeconds=prep,observation=observations)
