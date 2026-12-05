"""Recover the two warm Imaging consumer graphs inside their original closed repository door."""
import json
import os
from pathlib import Path
import sys
import tempfile

from execute import HERE, ROOT, dep, dump, execute, invoke
sys.path.insert(0,str(ROOT/"jobs"))
import archives


def rebuild(side, work, spec, steps):
    if os.environ.get("ITL_READINESS_KEY") != spec["receipt"]:
        raise ValueError("require the original consumer-runtime readiness operation")
    recipe=ROOT/spec["recipe"]
    if dep.sha(recipe)!=spec["recipeSha256"]:
        raise ValueError("consumer build recipe differs from registration")
    out=work/("record-"+side)
    kept=work/"artifacts"
    out.mkdir()
    os.environ.update(CASE_JARS_TO=str(kept), PR558_MIRROR=str(Path(dep.INPUTS[11]["mirror"]).expanduser()),
                      PR558_JDK=str(dep.stock_jdk(dep.INPUTS[11])[0]),PR558_MAVEN=str(Path.home()/".sdkman/candidates/maven/3.10.0"))
    measured=invoke([sys.executable,"-I",recipe,side,out],limit=900)
    steps[side]={k:measured[k] for k in ("exit","seconds","cpuSeconds","peakMB","killed")}
    if measured["exit"]:
        raise ValueError("original prepared Maven consumer build exited "+str(measured["exit"])+": "+measured["stdout"][-400:])
    got=json.loads((out/f"consumer-{side}-baseline.json").read_bytes())
    total=json.loads((out/f"imaging-{side}.json").read_bytes())
    expected=spec["expectedDeployment"][side]
    if total["revision"]!=spec["parent" if side=="parent" else "merge"] or got["flags"] or got["setting"]!="baseline":
        raise ValueError("rebuilt side or unoverridden consumer profile changed")
    paths=[]; identity=[]
    for new,old in zip(got["entries"],expected["entries"],strict=True):
        if any(new[k]!=old[k] for k in ("coordinates","file","index")):
            raise ValueError("consumer graph order or Maven coordinates changed")
        jar=kept/side/"baseline"/f"{new['index']:03d}-{new['file']}"
        dh=dep.sha(jar)
        if dh!=new["sha256"]:raise ValueError("rebuilt consumer output has changed bytes")
        binding="archive"
        if dh!=old["sha256"]:
            if new["index"]!=0 or archives.bound(expected["archive"],archives.identity(jar))!="entries":
                raise ValueError("consumer JAR differs in content from the frozen graph: "+new["file"])
            binding="entries"
        paths.append(jar)
        identity.append({"file":new["file"],"coordinates":new["coordinates"],"sha256":dh,"registeredSha256":old["sha256"],
                         "boundBy":binding,"receipt":spec["receipt"],"kind":"own" if not new["index"] else "repository"})
    if not paths:raise ValueError("the original consumer produced no runtime graph")
    return paths,identity


if __name__=="__main__":
    p=Path(sys.argv[1]);expected=sys.argv[2]
    if dep.sha(p)!=expected:raise SystemExit("adaptive registration changed")
    spec=json.loads(p.read_bytes());job=os.environ["VERIFY_JOB_ID"]; steps={}
    with tempfile.TemporaryDirectory() as tmp:
        data=execute(spec,job,supplied=lambda side:rebuild(side,Path(tmp),spec,steps))
    data.update(registrationSha256=expected,builds=steps)
    dump(HERE/"measurements"/spec["arm"]/"12"/job/"result.json",data)
    print({s:r["stage"] for s,r in data["sides"].items()})
    sys.exit(int(any(r["stage"]!="measured" for r in data["sides"].values())))
