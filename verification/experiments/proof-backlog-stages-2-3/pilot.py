"""Measure one frozen child in the verification runner, without publishing a checker verdict."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from backlog_product import check
from backlog23_guards import boundaries, member
from intake import ROOT, HERE, read, require, sha

sys.path[:0] = [str(ROOT/"lib/python"), str(ROOT/"jobs")]
import jvmcontract_io as wire
from targets import public_comparison, runtime
import project_worker as worker
from project_environment import admission

SIDES = ("parent", "fix")


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n")


def pinned(path, digest):
    path = Path(path).expanduser()
    require(sha(path) == digest, "digest mismatch at " + path.name)
    return path


def deployments(reg, manifest, work, log):
    """Require original archive bytes, including the resolution-only Agrona generations."""
    digest = manifest["sha256"]
    if "project" not in reg:
        base = Path.home()/".cache/in-the-loop"/manifest["cache"]
        return {k: {s: [pinned(base/p, digest[p]) for p in d["classpath"][s]] for s in SIDES}
                for k,d in manifest["deployments"].items()}
    folder = ROOT/reg["project"]
    plan, pair, handoff = [read(folder/n) for n in ("plan.json","comparison.json","handoff.json")]
    require(reg["pins"] == handoff["revisions"] == plan["revisions"], "wrong project pins")
    log["roles"] = admission(ROOT, pair, plan, handoff, worker=True)
    require(not log["roles"]["blocked"], "a required project role is blocked")
    require(reg["subjectId"] in {q["subjectId"] for q in plan["claims"]} and
            reg["routingSha256"] == pair["routingSha256"], "other shipped subject")
    pinned(ROOT/handoff["lock"], handoff["lockSha256"])
    original = read(ROOT/reg["prior"]/"original-deployment.json")
    task = worker.route_task(plan,handoff)
    require(task["receiptKey"] == original["readiness"], "different preparation")
    if reg["card"] == "S11":
        retained = read(folder/"retained.json")
        require(retained["key"] == task["receiptKey"] and retained["view"] == os.environ["ITL_READINESS_KEY"], "Agrona view")
        paths = {}
        for s in SIDES:
            inv = retained["inventories"][s]
            bound = read(pinned(inv["file"],inv["sha256"]))
            require(bound["revision"] == reg["pins"][s], "other Agrona pin")
            jar, = bound["jars"]
            name, = manifest["deployments"]["pins"]["classpath"][s]
            item = retained["archives"][name]
            require(item["sha256"] == jar["sha256"], "not the resolution archive")
            paths[s] = [pinned(item["path"],jar["sha256"])]
        return {"pins":paths}
    require(os.environ["ITL_READINESS_KEY"] == task["receiptKey"], "other readiness bundle")
    kept, jars, changes = worker.rebuilt(handoff,task,work,False)
    log["buildChanges"] = changes
    dependencies = {}
    worker.scoped(manifest,task,worker.original_jars(handoff,task),dependencies=dependencies)
    order = original["orderedClasspaths"]["pins"]
    paths = {}
    for s in SIDES:
        paths[s] = []
        for item in order[s]:
            name = item["file"]
            if item["role"] == "original":
                src = kept/s/Path(name).name
            else:
                src = worker.scopes.dependency(dependencies.get(("pins",s,name),item),kept/s,
                      Path(os.environ["ITL_READINESS_M2"]),Path(os.environ["ITL_READINESS_VIEW"]),worker.held_trees(task))
            require(src is not None, "missing dependency "+name)
            paths[s].append(pinned(src,item["sha256"]))
    return {"pins":paths}


def invoke(env, main, *args):
    cmd = [env["java"],"-Xmx256m","-Dfile.encoding=UTF-8","-Duser.timezone=UTC",*env["flags"],
           "-cp",env["launch"],main,*map(str,args)]
    return subprocess.run(cmd,cwd=env["cwd"],check=True,timeout=30,text=True,capture_output=True).stdout.strip()


def witness(env, name, values):
    value = invoke(env,"Replay",name,*values)
    require(value.startswith(("return ","throws ")) and "\n" not in value, "ambiguous public observation")
    kind, text = value.split(" ",1)
    return {kind:text}


def model(row, spec):
    args = wire.at(row,"counterexample","inputs")
    require(isinstance(args,list) and len(args)==len(spec["slots"]), "missing model arguments")
    values = []
    for actual,slot in zip(args,spec["slots"],strict=True):
        require(all(actual[k] == slot[k] for k in ("name","type")),"model binding mismatch")
        value = actual["value"]
        if isinstance(value,str) and str(int(value))==value:
            value = int(value)
        limit = 1 << (31 if slot["type"]=="int" else 63)
        require(type(value) is int and -limit <= value < limit,"non-integral witness")
        values.append(value)
    if "point" in spec:
        require(values == spec["point"], "control did not reach the registered input")
    return values


def measure(card, spec, options, side, pair, output):
    env = pair[side]
    args = [os.environ["JVMCONTRACT"],"prove",spec["entry"],"--classes",str(env["classes"]),
            "--classpath",env["cp"],"--engine","native","--gaps","strict","--assume",spec["guard"],
            "--assert",spec["post"][side],"--unwind",str(options["unwind"]),"--max-array-length",str(options["array"]),
            "--timeout",str(options["seconds"]),"--json"]
    out = output/(spec["id"]+".json")
    err = output/(spec["id"]+".err")
    usage = {}
    status, rc, seconds = runtime._run_one(args,env["cwd"],out,err,options["seconds"]+35,
                                         runtime._verifier_env({"home":str(env["home"])}),usage)
    r = dict(id=spec["id"],role=spec["role"],status=status,exit=rc,seconds=seconds,
             argv=args,output=out.name,sha256=sha(out),usage=usage)
    if not err.stat().st_size:
        err.unlink()
    if status!="exited":
        return dict(r,firstBlocker=status)
    decoded, end = wire.read(out.read_text(),"prove",rc,rows=1)
    if not end.ok:
        return dict(r,firstBlocker=end.reason)
    row, = decoded.outcomes
    facts = wire.facts(row)
    r.update(facts=facts)
    if row.get("problem") and facts["verdict"] != "violation":
        return dict(r,firstBlocker=row["problem"])
    if not (row.get("target")==spec["entry"] and row.get("assume")==spec["guard"]
            and row.get("assert")==spec["post"][side] and wire.at(row,"stated","gap_mode")=="strict"
            and wire.at(row,"stated","checker","engine")=="native"
            and wire.at(row,"stated","bounds","unwind")==options["unwind"]
            and wire.at(row,"search","max_array_length")==options["array"]
            and not facts["assumedGaps"] and not facts["contractGaps"]):
        return dict(r,firstBlocker="Different statement, startup, bound or evidence method")
    if facts["verdict"]=="verified" and facts["complete"] and facts["proof"] and facts["vacuity"]=="non-vacuous":
        return dict(r,candidate="established")
    if facts["verdict"]=="violation":
        try:
            values = model(row,spec)
            require(member(card,spec,values), "witness outside original guard")
            t = time.monotonic()
            actual = {s:witness(pair[s],spec["method"],values) for s in SIDES}
            history = {s:invoke(pair[s],"HistoryReadback",spec["method"],*values) for s in SIDES}
            r.update(model=values,replayed=actual,observations=history,replaySeconds=round(time.monotonic()-t,4))
            expect = "false" if spec["post"][side]=="result" else "true"
            if actual[side] != {"return":expect}:
                # The 541 parent can throw inside toArray. A failed assertion and a crash
                # in a reader are different observations. Demand the precise copy phase.
                if (card=="S04" and spec["id"]=="copy" and values[1]>values[0]
                        and actual[side]=={"throws":"java.lang.ArrayIndexOutOfBoundsException"}
                        and history[side].startswith("copy threw java.lang.ArrayIndexOutOfBoundsException ")
                        and str(wire.at(row,"counterexample","outcome")).split("(")[0]
                        in ("throws ArrayIndexOutOfBoundsException","throws java.lang.ArrayIndexOutOfBoundsException")):
                    return dict(r,candidate="refuted")
                return dict(r,firstBlocker="JVM replay differs or throws. Inspect the exact exception and phase.")
            return dict(r,candidate="refuted")
        except (KeyError,TypeError,ValueError,subprocess.SubprocessError) as problem:
            return dict(r,firstBlocker="Model replay withheld. "+str(problem)[:300])
    return dict(r,firstBlocker="No complete non-vacuous strict result")


def validate_points(env, reg, side, output):
    rows = []
    for q in read(ROOT/reg["points"])["questions"]:
        actual = witness(env,"observe",q["args"])
        expected = q["expected"][side]
        rows.append(dict(id=q["id"],args=q["args"],expected=expected,actual=actual,match=actual==expected))
    for spec in reg["checks"]:
        if "point" in spec:
            value = witness(env,spec["method"],spec["point"])
            expected = {"return":str(spec["expected"][side]).lower()}
            rows.append(dict(id=spec["id"],args=spec["point"],expected=expected,actual=value,match=value==expected))
    if reg["card"]=="S08":
        table=invoke(env,"Grid").splitlines()
        require(len(table)==84,"incomplete grid")
        enc=[["bff0000000000000","8000000000000000","0000000000000000","3ff0000000000000"],
             ["bf800000","80000000","00000000","3f800000"]]
        grid=[]
        import itertools
        for n,base in ((1,0),(2,4),(3,20)):
            for digits in itertools.product(range(4),repeat=n):
                code=base+sum(x*4**i for i,x in enumerate(digits))
                observed=table[code].split()
                require(observed[0]==str(code) and len(observed)==5,"grid key")
                grid.append(dict(code=code,digits=digits,bits=observed[1:],
                                 expected=[e[k] for e in enc for k in (max(digits),min(digits))]))
        write(output/"grid.json",grid)
    if reg["card"]=="S12":
        edge=[]
        for line in invoke(env,"Edges").splitlines():
            m,r,text,phase,*detail=line.split()
            num=1000*int(m)+int(r)
            q=(abs(num)//1000)*(-1 if num<0 else 1)
            correct=str(q)+"us" if -(1<<63)<=q<1<<63 else "ArithmeticException"
            edge.append(dict(m=m,r=r,text=text,phase=phase,detail=detail,q=q,expected=correct,
                             parsed=phase=="ok" and int(detail[0])*10**9+int(detail[1])==q*1000))
        require(len({(x["m"],x["r"]) for x in edge})==49,"missing endpoint check")
        write(output/"edges.json",edge)
    return rows


def boundary_points(env, reg, side):
    probes = []
    for spec in reg["checks"]:
        for args, parent, fix in boundaries(reg["card"],spec):
            require(member(reg["card"],spec,args), "probe outside original guard")
            value = parent if side == "parent" else fix
            expected = {"return":str(value).lower()} if isinstance(value,bool) else {"throws":value}
            actual = witness(env,spec["method"],args)
            probes.append(dict(id=spec["id"],args=args,expected=expected,actual=actual,match=actual==expected))
    return probes


def launch(card, reg, output, log, work):
    conf = read(pinned(ROOT/reg["deployment"], reg["runtimeSha256"]))
    pinned(ROOT/reg["points"],reg["pointsSha256"])
    pinned(HERE/"product.json",reg["product"])
    asset = (ROOT/reg["deployment"]).parent
    caller = pinned(asset/"caller/PublicCaller.java",reg["callerSha256"])
    study = pinned(ROOT/reg["study"],reg["studySha256"])
    pinned(HERE/"quantified/Replay.java",reg["witnessReader"])
    require({k.name:sha(k) for k in study.parent.glob("*.java") if k!=study} == reg["companions"], "companion drift")
    jdk = Path.home()/".sdkman/candidates/java"/conf["jdk"]
    pinned(jdk/"release",conf["jdkReleaseSha256"])
    log["jdk"] = dict(name=jdk.name,release=conf["jdkReleaseSha256"])
    cp = deployments(reg,conf,work,log)
    require(sorted(cp)==sorted(reg["deploymentNames"]),"deployment set")
    for name,paths in cp.items():
        config = conf["deployments"][name]
        trial = log["deployments"][name] = {}
        pair = {}
        for side in SIDES:
            dest = output/name/side
            dest.mkdir(parents=True)
            classes = work/name/side/"classes"
            classes.mkdir(parents=True)
            replay = classes.parent/"replay"
            replay.mkdir()
            classpath = os.pathsep.join(map(str,paths[side]))
            run = trial[side] = dict(classpath=[dict(file=p.name,sha256=sha(p)) for p in paths[side]],
                                     providers={},checks=[])
            for provider, slot in config["providers"].items():
                item=provider.replace(".","/")+".class"
                origins=[]
                for i,path in enumerate(paths[side]):
                    with zipfile.ZipFile(path) as jar:
                        if item in jar.namelist():
                            import hashlib
                            origins.append((i,hashlib.sha256(jar.read(item)).hexdigest()))
                require(len(origins)==1 and origins[0][0]==slot,"provider differs: "+provider)
                run["providers"][provider]=origins[0]
            flags = [f"--add-opens={m}=ALL-UNNAMED" for m in config.get("openModules",[])]
            run["flags"]=flags
            # Compile the subject-facing predicate alone. Reflection and reporting stay off the checker path.
            javac = [jdk/"bin/javac","-proc:none","-parameters","-g","-encoding","UTF-8"]
            subprocess.run([*javac,"-cp",classpath,"-d",classes,study],check=True,timeout=60)
            run["predicateClasses"]=public_comparison.class_digests(classes)
            supplements = [s for s in study.parent.glob("*.java") if s.name!="Study.java"]
            subprocess.run([*javac,"-cp",str(classes)+os.pathsep+classpath,"-d",replay,caller,
                            HERE/"quantified/Replay.java",HERE/"readback/HistoryReadback.java",
                            HERE/"readback"/card/"Readback.java",*supplements],check=True,timeout=60)
            run["replayClasses"]=public_comparison.class_digests(replay)
            env=pair[side]=dict(home=jdk,java=jdk/"bin/java",cwd=classes.parent,classes=classes,cp=classpath,
                                launch=os.pathsep.join((str(replay),str(classes),classpath)),flags=flags)
            now=time.monotonic()
            run["points"]=validate_points(env,reg,side,dest)
            run["boundaries"]=boundary_points(env,reg,side)
            run["pointSeconds"]=round(time.monotonic()-now,4)
            write(output/"summary.json",log)
        for side in SIDES:
            run=trial[side]
            for spec in reg["checks"]:
                proof=measure(card,spec,reg["options"],side,pair,output/name/side)
                run["checks"].append(proof)
                write(output/"summary.json",log)
            print(card, name, side, "point mismatches",sum(not r["match"] for r in run["points"]),
                  "checker calls",len(run["checks"]),flush=True)


def main(card):
    file = HERE/"quantified"/card/"registration.json"
    reg = read(file)
    out = HERE/"runs"/card
    out.mkdir(parents=True)
    log=dict(card=card,registration=sha(file),job=os.environ["VERIFY_JOB_ID"],
             source=os.environ["VERIFY_SOURCE_COMMIT"],deployments={},
             guardReader=sha(HERE/"backlog23_guards.py"))
    try:
        require(card==reg["card"],"card mismatch")
        log["product"]=check()
        with tempfile.TemporaryDirectory() as tmp:
            launch(card,reg,out,log,Path(tmp))
    except Exception as ex:
        log["firstBlocker"]=str(ex)[:1000]
        raise
    finally:
        write(out/"summary.json",log)


if __name__=="__main__":
    main(sys.argv[1])
