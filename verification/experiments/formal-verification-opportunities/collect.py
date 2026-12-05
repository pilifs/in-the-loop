"""Copy completed public collector evidence for this comparison, verifying each retained byte."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from measure import HERE,ROOT,read,save,sha


def archived(source,job_result,jobpath,item):
    relative=item["path"]
    for candidate in (jobpath.parent/"outputs"/relative,source/relative):
        if candidate.is_file() and sha(candidate)==item["sha256"]:
            return candidate.read_bytes()
    # A worker may have recorded the bytes in the collector's diff instead of applying them.
    import sys
    sys.path.insert(0,str(ROOT/'jobs'))
    from setup import from_diff,as_written
    for name in ('changes.diff','changes.diff.gz'):
        f=jobpath.parent/name
        if f.is_file():
            body=from_diff(f.read_bytes(),relative,jobpath.read_bytes())
            if body is not None and hashlib.sha256(body).hexdigest()==item['sha256']:
                return body
    body=as_written(job_result['id'],relative,None,jobpath.read_bytes())
    if body is not None and hashlib.sha256(body).hexdigest()==item['sha256']:
        return body
    raise ValueError('missing original output '+relative+' '+item['sha256'])


def put_pack(path, entries):
    # Stable gzip and tar times let an independent reader reproduce the package itself.
    out=io.BytesIO()
    with gzip.GzipFile(fileobj=out,mode='wb',mtime=0) as gz,tarfile.open(fileobj=gz,mode='w') as tar:
        for name,data in sorted(entries.items()):
            ti=tarfile.TarInfo(name)
            ti.size=len(data)
            ti.mtime=0
            tar.addfile(ti,io.BytesIO(data))
    new=out.getvalue()
    if path.is_file() and path.read_bytes()!=new:
        raise ValueError('archived attempt changed '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(new)


def collect(source):
    found=[]
    pending=[]
    for mf in sorted(HERE.glob('*.manifest.json')):
        manifest=read(mf)
        batch=read(ROOT/'verification/batches'/(manifest['batch']+'.json'))
        for spec in manifest['rows']:
            job=batch['rows'][spec['row']]['current']
            rel=Path('verification/results')/job[:4]/job[4:6]/job[6:8]/job/'result.json'
            candidates=[(p,p/rel) for p in (source,ROOT) if (p/rel).is_file()]
            if not candidates:
                pending.append(job)
                continue
            src,path=candidates[0]
            result=read(path)
            if result['id']!=job:
                raise ValueError('collector job mismatch '+job)
            # Keep small result receipts intact even if the collector was on a sibling head.
            origin=subprocess.run(['git','-C',str(src),'log','-1','--format=%H','HEAD','--',rel.as_posix()],
                                  capture_output=True,text=True,check=True).stdout.strip()
            if not origin:
                pending.append(job)
                continue
            from_git=subprocess.run(['git','-C',str(src),'show',origin+':'+rel.as_posix()],capture_output=True)
            if from_git.returncode or hashlib.sha256(from_git.stdout).hexdigest()!=sha(path):
                pending.append(job)
                continue
            cmd=spec['override']['steps'][0]['run']
            if not result['steps'] or result['steps'][0]['run']!=cmd:
                raise ValueError('wrong collected command')
            dest=HERE/'receipts'/job
            dest.mkdir(parents=True,exist_ok=True)
            (dest/'result.json').write_bytes(path.read_bytes())
            prefix=spec['override']['outputs'][0].rstrip('/')+'/'
            contents={}
            for o in result['outputs']:
                if o['path'].startswith(prefix):
                    local=o['path'][len(prefix):]
                    if '/' in local or local in contents:
                        raise ValueError('unexpected output name '+local)
                    contents[local]=archived(src,result,path,o)
                elif o['path'].startswith('examples/') and '/receipts/' in o['path']:
                    target=ROOT/o['path']
                    target.parent.mkdir(parents=True,exist_ok=True)
                    body=archived(src,result,path,o)
                    if target.is_file() and target.read_bytes()!=body:
                        raise ValueError('changed numbered receipt')
                    target.write_bytes(body)
            if contents:
                put_pack(dest/'evidence.tar.gz',contents)
            actual=json.loads(contents.get('attempt.json',b'{}'))
            found.append(dict(job=job,batch=manifest['batch'],row=spec['row'],collector=origin,
                              collectorFile=rel.as_posix(),receiptSha256=sha(path),source=result['sourceCommit'],
                              status=result['status'],arm=actual.get('arm'),task=actual.get('task'),trial=actual.get('trial'),
                              output=prefix,**({'packSha256':sha(dest/'evidence.tar.gz')} if contents else {})))
    save(HERE/'collected.json',dict(jobs=found,waiting=pending))
    return len(found),len(pending)


def collect_audit(source):
    """Keep every independent reopening attempt. Only a passed collector can supply the final audit."""
    for manifest in sorted(HERE.glob("audit-job*.json")):
        spec=read(manifest)
        mapping=ROOT/"verification/batches"/(spec["batch"]+".json")
        if not mapping.is_file():
            continue
        for named in read(mapping)["rows"].values():
            job=named["current"]
            relative=Path("verification/results")/job[:4]/job[4:6]/job[6:8]/job/"result.json"
            path=source/relative
            if not path.is_file():
                continue
            record=read(path)
            rev=subprocess.run(["git","-C",str(source),"log","-1","--format=%H","HEAD","--",relative.as_posix()],
                               capture_output=True,text=True,check=True).stdout.strip()
            if not rev:
                continue
            actual=subprocess.run(["git","-C",str(source),"show",rev+":"+relative.as_posix()],capture_output=True)
            if actual.returncode or hashlib.sha256(actual.stdout).hexdigest()!=sha(path):
                continue
            dest=HERE/"receipts"/job
            dest.mkdir(parents=True,exist_ok=True)
            (dest/"result.json").write_bytes(path.read_bytes())
            prefix=(HERE.relative_to(ROOT)/"audit-output").as_posix()+"/"
            outputs={o["path"][len(prefix):]:archived(source,record,path,o) for o in record["outputs"] if o["path"].startswith(prefix)}
            if outputs:
                put_pack(dest/"evidence.tar.gz",outputs)
            if record["status"]=="passed" and "audit.json" in outputs:
                parsed=json.loads(outputs["audit.json"])
                if parsed["status"]!="passed" or parsed["registrationSha256"]!=sha(HERE/"registration.json"):
                    raise ValueError("independent audit is scoped to another registration")
                (HERE/"clean-audit.json").write_bytes(outputs["audit.json"])
                save(HERE/"clean-audit-source.json",dict(job=job,collector=rev,collectorFile=relative.as_posix(),
                     resultSha256=sha(dest/"result.json"),outputSha256=sha(HERE/"clean-audit.json"),packSha256=sha(dest/"evidence.tar.gz")))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--collector',type=Path,default=ROOT)
    a=p.parse_args()
    print('collected %d; remaining %d'%collect(a.collector.resolve()))
    collect_audit(a.collector.resolve())
