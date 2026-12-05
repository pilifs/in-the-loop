"""Check the full signed partition and concrete original witnesses on both revisions."""
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from execute import dep, dump, invoke

pin = dep.INPUTS[12]
jdk, release = dep.stock_jdk(pin)
job = os.environ["VERIFY_JOB_ID"]
result = {"job":job,"position":13,"jdk":release,"originals":{},"steps":[]}
def checked(label,args):
    step = invoke(args)
    result["steps"].append({"step":label, **step})
    if step["exit"]:raise ValueError(label+" failed: "+(step["stderr"] or step["stdout"])[-1200:])
    return step

try:
    with tempfile.TemporaryDirectory() as d:
        work=Path(d);classes=work/"caller";classes.mkdir()
        for side in ("fix","parent"):
            paths, entries = dep.original_archives(pin["receipt"],side,13,["."])
            if side=="fix":
                checked("compile a single P13 caller", [jdk/"bin/javac","--release","8","-g","-proc:none","-cp",paths[0],"-d",classes,HERE/"P13SignedCaller.java"])
            partial=work/(side+".json")
            checked(side+" signed partition",[sys.executable,HERE/"assure13.py","--side",side,"--jar",paths[0],"--out",partial,
                                         "--caller-class",classes/"P13SignedCaller.class"])
            original=result["originals"][side]={"archives":entries,"result":json.loads(partial.read_bytes()),"observations":[]}
            for x in (-2147483648,-2147483632,-2147483631,-1,0):
                step=checked(side+" witness "+str(x),[jdk/"bin/java","-Xmx128m","-cp",os.pathsep.join(map(str,[classes,*paths])),
                                                    "P13SignedCaller","witness",side,str(x)])
                original["observations"].append(json.loads(next(l for l in step["stdout"].splitlines() if l.startswith("{"))))
            checked(side+" negated post-call control",[jdk/"bin/java","-Xmx128m","-cp",os.pathsep.join(map(str,[classes,*paths])),
                                                    "P13SignedCaller","control",side,"0"])
    result["status"]="complete"
except (ValueError, OSError, dep.classpath.Problem) as exc:
    result.update(status="open",firstFailedOperation=str(exc))
dump(HERE.parent/"measurements/assurance/13"/job/"result.json",result)
print(result["status"],result.get("firstFailedOperation",""))
sys.exit(int(result["status"]!="complete"))
