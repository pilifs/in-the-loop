"""Bind the XXH32 coordinates to the original compiled prefix and the locals its public calls consume."""
import hashlib
import os
from pathlib import Path
import struct
from measure import launch,sha
from targets import runtime,runtime_jar


def check(row,data,work,dest,deadline):
    folder,home,_,cp,_,binding,prep=data
    inputs=folder/'controls/mapping'
    classes=work/'mapping'
    (classes/'streams').mkdir(parents=True)
    original=next(runtime_jar.read_class(j,'streams/Partitions') for j in cp if runtime_jar.read_class(j,'streams/Partitions') is not None)
    raw=dest/'original.jvm-bytecode'
    raw.write_bytes(original)
    if sha(raw)!=binding['entry']['classSha256']:
        raise ValueError('foreign compiled entry')
    projected=classes/'streams/Partitions.class'
    exports=[]
    for name in ('jdk.internal.org.objectweb.asm','jdk.internal.org.objectweb.asm.tree'):
        exports+=['--add-exports','java.base/'+name+'=ALL-UNNAMED']
    env=runtime._verifier_env({'home':str(home)})
    compiler=launch([home/'bin/javac','-J-XX:-UsePerfData',*exports,'-proc:none','-d',classes,'-cp',
                     os.pathsep.join(map(str,cp)),inputs/'PrefixProjection.java',inputs/'streams/PrefixCheck.java'],
                    work,dest,'compile-projection',60,env)
    if compiler['exit']!=0:
        raise ValueError('compile prefix projection: '+(dest/compiler['stderr']).read_text()[-450:])
    built=launch([home/'bin/java','-XX:-UsePerfData',*exports,'-cp',classes,'PrefixProjection',raw,projected],
                 work,dest,'project-prefix',40,env)
    if built['exit']!=0:
        raise ValueError('actual bytecode correspondence: '+(dest/built['stderr']).read_text()[-450:])
    pool,methods,_=runtime_jar._declarations(original,with_code=True)
    _,body,handlers=methods['history','(I)I']
    candidates=[]
    for index,(tag,value) in pool.items():
        if tag!=10:
            continue
        owner,nt=value
        name,desc=pool[nt][1]
        if (runtime_jar._class_name(pool,owner),pool[name][1],pool[desc][1])==('streams/Partitions','framed','(I)[B'):
            candidates.append(b'\xb8'+struct.pack('>H',index))
    if handlers or len(candidates)!=1 or body.count(candidates[0])!=2:
        raise ValueError('ambiguous framed call')
    offset=body.index(candidates[0])
    _,pm,_=runtime_jar._declarations(projected.read_bytes(),with_code=True)
    _,pbody,ph=pm['history','(I)I']
    if ph or offset==0 or pbody[:offset]!=body[:offset] or pbody[offset]!=0x57:
        raise ValueError('projection changed original decode instructions')
    (dest/'projected.jvm-bytecode').write_bytes(projected.read_bytes())
    ran=launch([home/'bin/java','-XX:-UsePerfData','-cp',os.pathsep.join(map(str,[classes,*cp])),'streams.PrefixCheck'],
               work,dest,'verify-map',90,env)
    if ran['exit'] or (dest/ran['stdout']).read_text().strip()!='262144 exact seed/length/mask triples; both guard exits retained':
        raise ValueError('original compiled coordinates disagree with the independent enumeration')
    return dict(binding=binding,targetPreparationSeconds=prep,execution=ran,observation={'status':'checked selector mapping',
                'coordinates':262144,'unchangedPrefixBytes':offset,'prefixSha256':hashlib.sha256(body[:offset]).hexdigest(),
                'originalClassSha256':sha(raw),'projectedClassSha256':sha(projected),'locals':(dest/built['stdout']).read_text().strip()})
