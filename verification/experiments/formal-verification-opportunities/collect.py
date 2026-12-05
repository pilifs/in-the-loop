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

import sys
sys.path.insert(0, str(ROOT / "jobs"))
import immutable


def keep_original(path, data):
    """Retain a collector's exact bytes. A competing first attempt needs its own key."""
    if path.is_file():
        if path.read_bytes() != data:
            raise ValueError(f"previous collector bytes differ at {path}; retain both attempts separately")
        return
    immutable.publish(path, data)


def archived(source,job_result,jobpath,item):
    relative=item["path"]
    for candidate in (jobpath.parent/"outputs"/relative,source/relative):
        if candidate.is_file() and sha(candidate)==item["sha256"]:
            return candidate.read_bytes()
    # A landed study may already have packed the original loose files. Reopen each
    # file by the collector's original digest even after its workspace copy has gone.
    packed = HERE/'receipts'/job_result['id']
    is_numbered = relative.startswith('examples/') and '/receipts/' in relative
    archive = packed/('numbered-replay.tar.gz' if is_numbered else 'evidence.tar.gz')
    member = (relative if is_numbered else relative.split('/audit-output/',1)[1]
              if '/audit-output/' in relative else Path(relative).name)
    if archive.is_file():
        with tarfile.open(archive) as previous:
            if member in previous.getnames():
                data=previous.extractfile(member).read()
                if hashlib.sha256(data).hexdigest()==item['sha256']:
                    return data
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
    keep_original(path, new)


def collector_commit(source, relative, recorded_digest, preferred=None):
    """Keep the first verified collector identity across trace-only rewrites and local merges."""
    def matches(revision):
        if not revision:
            return False
        raw = subprocess.run(["git", "-C", str(source), "show", revision + ":" + relative.as_posix()],
                             capture_output=True)
        return raw.returncode == 0 and hashlib.sha256(raw.stdout).hexdigest() == recorded_digest

    if matches(preferred):
        return preferred
    revision = subprocess.check_output(["git", "-C", str(source), "log", "-1", "--format=%H", "HEAD", "--",
                                        relative.as_posix()], text=True).strip()
    return revision if matches(revision) else None


def collect(source):
    found=[]
    pending=[]
    source_registrations={}
    previous_file=HERE/"collected.json"
    previous={j["job"]:j["collector"] for j in read(previous_file)["jobs"]} if previous_file.exists() else {}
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
            origin=collector_commit(src,rel,sha(path),previous.get(job))
            if not origin:
                pending.append(job)
                continue
            cmd=spec['override']['steps'][0]['run']
            if not result['steps'] or result['steps'][0]['run']!=cmd:
                raise ValueError('wrong collected command')
            dest=HERE/'receipts'/job
            dest.mkdir(parents=True,exist_ok=True)
            keep_original(dest/'result.json',path.read_bytes())
            prefix=spec['override']['outputs'][0].rstrip('/')+'/'
            contents={}
            numbered={}
            for o in result['outputs']:
                if o['path'].startswith(prefix):
                    local=o['path'][len(prefix):]
                    if '/' in local or local in contents:
                        raise ValueError('unexpected output name '+local)
                    contents[local]=archived(src,result,path,o)
                elif o['path'].startswith('examples/') and '/receipts/' in o['path']:
                    numbered[o['path']]=archived(src,result,path,o)
            if contents:
                put_pack(dest/'evidence.tar.gz',contents)
            if numbered:
                put_pack(dest/'numbered-replay.tar.gz',numbered)
                if ' pair-replay --trial paired-replay' in cmd and result['status']=='passed':
                    completed=[json.loads(data) for name,data in numbered.items() if name.endswith('/result.json')]
                    if len(completed)!=1 or completed[0]['conclusion']['expectation']!='yes':
                        raise ValueError('paired public replay did not validate both sides')
                    for name,data in numbered.items():
                        target=ROOT/name
                        target.parent.mkdir(parents=True,exist_ok=True)
                        if target.is_file() and target.read_bytes()!=data:
                            raise ValueError('changed numbered receipt')
                        keep_original(target,data)
            source_commit=result['sourceCommit']
            if source_commit not in source_registrations:
                source_data=subprocess.check_output(['git','-C',str(src),'show',source_commit+':'+str((HERE/'registration.json').relative_to(ROOT))])
                source_registrations[source_commit]=hashlib.sha256(source_data).hexdigest()
            if source_registrations[source_commit]!=sha(HERE/'registration.json'):
                raise ValueError('original registration changed at the job source')
            actual=json.loads(contents.get('attempt.json',b'{}'))
            found.append(dict(job=job,batch=manifest['batch'],row=spec['row'],collector=origin,
                              collectorFile=rel.as_posix(),receiptSha256=sha(path),source=result['sourceCommit'],
                              sourceRegistrationSha256=source_registrations[source_commit],status=result['status'],arm=actual.get('arm'),task=actual.get('task'),trial=actual.get('trial'),
                              output=prefix,**({'numberedPackSha256':sha(dest/'numbered-replay.tar.gz')} if numbered else {}),**({'packSha256':sha(dest/'evidence.tar.gz')} if contents else {})))
    save(HERE/'collected.json',dict(jobs=found,waiting=pending))
    return len(found),len(pending)


def pack_outputs():
    """Rehome only byte-identical public working copies already kept in a checked archive."""
    removed=0
    for row in read(HERE/"collected.json")["jobs"]:
        directory=HERE/"receipts"/row["job"]
        result=read(directory/"result.json")
        for key,name in [("packSha256","evidence.tar.gz"),("numberedPackSha256","numbered-replay.tar.gz")]:
            if key not in row:continue
            if key=="numberedPackSha256" and row["arm"]=="pair-replay" and row["status"]=="passed":continue
            archive=directory/name
            if sha(archive)!=row[key]:raise ValueError("changed retained archive "+row["job"])
            with tarfile.open(archive) as saved:
                digests={o["path"]:o["sha256"] for o in result["outputs"]}
                for member in saved.getmembers():
                    relative=(row["output"]+member.name) if key=="packSha256" else member.name
                    path=ROOT/relative
                    if not path.is_file():continue
                    if not path.resolve().is_relative_to(ROOT) or relative not in digests:
                        raise ValueError("unregistered output "+relative)
                    expected=digests[relative]
                    if sha(path)!=expected or hashlib.sha256(saved.extractfile(member).read()).hexdigest()!=expected:
                        raise ValueError("newer or unarchived data at "+relative)
                    # Never remove a sole copy. The collector still names the original bytes and
                    # the independently checked pack is published beside its full receipt.
                    path.unlink()
                    removed+=1
    for manifest in sorted(HERE.glob("audit-job*.json")):
        batch=read(ROOT/"verification/batches"/(read(manifest)["batch"]+".json"))
        for row in batch["rows"].values():
            job=row["current"]
            directory=HERE/"receipts"/job
            archive=directory/"evidence.tar.gz"
            if not archive.is_file():continue
            captured={v["path"]:v["sha256"] for v in read(directory/"result.json")["outputs"]}
            with tarfile.open(archive) as tar:
                for member in tar.getmembers():
                    target=HERE/"audit-output"/member.name
                    relative=target.relative_to(ROOT).as_posix()
                    if not target.is_file() or relative not in captured:continue
                    if not target.resolve().is_relative_to((HERE/"audit-output").resolve()):
                        raise ValueError("unsafe audit output name")
                    if sha(target)==captured[relative] and hashlib.sha256(tar.extractfile(member).read()).hexdigest()==captured[relative]:
                        target.unlink()
                        removed+=1
    return removed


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
            pointer=HERE/"clean-audit-source.json"
            prior=read(pointer) if pointer.is_file() else {}
            rev=collector_commit(source,relative,sha(path),prior.get("collector") if prior.get("job")==job else None)
            if not rev:
                continue
            dest=HERE/"receipts"/job
            dest.mkdir(parents=True,exist_ok=True)
            keep_original(dest/"result.json",path.read_bytes())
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
    p.add_argument('--pack-outputs',action='store_true',help='rehome verified duplicate files into the retained archives')
    a=p.parse_args()
    print('collected %d; remaining %d'%collect(a.collector.resolve()))
    collect_audit(a.collector.resolve())
    if a.pack_outputs:print('repacked',pack_outputs(),'verified duplicate files')
