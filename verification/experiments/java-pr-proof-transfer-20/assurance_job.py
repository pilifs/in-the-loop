"""Apply registered evaluator controls to the original jars and separately compiled local variants."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from execute import HERE, dep, dump, invoke


def run(position):
    folder = HERE / "assurance"
    pin = dep.INPUTS[position-1]
    facts = json.loads((folder/"pins.json").read_bytes())[str(position)]
    jdk, jdk_identity = dep.stock_jdk(pin)
    result = {"position":position,"jdk":jdk_identity,"steps":[],"originals":{},"seeds":{},"job":os.environ["VERIFY_JOB_ID"]}
    directory = HERE / "measurements/assurance" / str(position) / result["job"]
    def step(label, argv):
        out = invoke(argv)
        result["steps"].append({"step":label,**out})
        if out["exit"]:
            raise ValueError(label + " failed: " + (out["stderr"] or out["stdout"])[-1200:])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            observers = work/"observers"
            observers.mkdir()
            step("compile independent observer", [jdk/"bin/javac","--release","11","-proc:none","-d",observers,folder/"SeedObservers.java"])
            classpaths = {}
            for side in ("parent","fix"):
                paths, meta = dep.original_archives(pin["receipt"],side,position,["guava" if position==20 else "."])
                classpaths[side] = paths
                record = work/f"{side}.json"
                step(side+" bytecode", [sys.executable,folder/"assure.py","--case",str(position),"--side",side,"--jar",paths[0],
                                        "--javap",jdk/"bin/javap","--out",record])
                result["originals"][side] = {"archives":meta,"result":json.loads(record.read_bytes())}
            original = work/Path(facts["sourcePath"]).name
            original.write_bytes(subprocess.check_output(["git","--git-dir",str(Path(pin["mirror"]).expanduser()),"show",pin["merge"]+":"+facts["sourcePath"]]))
            if dep.sha(original) != facts["fix"]["sourceSha256"]:
                raise ValueError("variant source does not identify the original merge")
            paths = classpaths["fix"]
            seeds = [r for r in json.loads((folder/"variants.json").read_bytes()) if r["position"]==position]
            core_cp = os.pathsep.join(map(str, [observers,*paths]))
            for v in seeds:
                ident = v["id"]
                d = work/ident
                d.mkdir()
                source = d/original.name
                classes = d/"classes"
                classes.mkdir()
                step(ident+" apply", [sys.executable,folder/"patch_variant.py",ident,"--source",original,"--out",source])
                step(ident+" compile", [jdk/"bin/javac","--release","8","-proc:none","-cp",core_cp,"-d",classes,source])
                for kind, entries in (("original",[observers,*paths]),("mutant",[observers,classes,*paths])):
                    step(ident+" "+kind, [jdk/"bin/java","-Xmx384m","-cp",os.pathsep.join(map(str,entries)),"SeedObservers",ident,kind])
                target = d/"checked.json"
                step(ident+" bytecode refusal", [sys.executable,folder/"assure.py","--case",str(position),"--side","fix",
                     "--javap",jdk/"bin/javap","--jar",paths[0],"--seed",ident,"--classes",classes,"--out",target])
                result["seeds"][ident]={"originalSource":dep.sha(original),"variantSource":dep.sha(source),
                                        "classes":{str(p.relative_to(classes)):dep.sha(p) for p in sorted(classes.rglob("*.class"))},
                                        "result":json.loads(target.read_bytes())}
            if position == 15:
                step("finite JDK arraycopy frame", [jdk/"bin/java","-Xmx384m","-cp",observers,"SeedObservers","arraycopy-bounded"])
            if position == 14:
                step("original parent iterator outcomes", [jdk/"bin/java","-Xmx384m","-cp",os.pathsep.join(map(str,[observers,*classpaths["parent"]])),
                                                         "SeedObservers","p14-early-modcount","parent"])
        result["status"]="complete"
    except (OSError,ValueError,subprocess.SubprocessError,dep.classpath.Problem) as exc:
        result.update(status="open",firstFailedOperation=str(exc))
    dump(directory/"result.json",result)
    print(position,result["status"],result.get("firstFailedOperation",""))
    return 0 if result["status"]=="complete" else 1


if __name__ == "__main__":
    sys.exit(run(int(sys.argv[1])))
