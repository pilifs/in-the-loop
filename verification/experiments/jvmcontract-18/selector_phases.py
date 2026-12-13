"""Separate phase attribution for 345. Only the original end-to-end jobs establish coverage and wall speed."""
import json
import os
from pathlib import Path
import sys
import tempfile

import measure
from targets import native_selectors as native, route, runtime, runtime_jar, recipes, finite_check, sidecar


def profiles(slot, work, exe):
    folder = measure.example("345")
    example = measure.read(folder / "example.json")
    target = sidecar.load(folder, example)
    prepared, shared = {}, {}
    for name in ("bytes", "count", "page", "positive"):
        plan = route.resolve(folder, example, target, name+"-fix-fix")
        rev, = plan.revisions
        p = route.prepare_revision(plan, rev, work / "prepare" / name, prepared)
        if getattr(p, "stage", None) != "artifacts-ready":
            raise ValueError(f"registered fixture was not prepared: {getattr(p, 'diagnostic', p)}")
        where = runtime._preparation_dir(p)
        recipe = recipes.translate(plan)
        owner, method, desc = runtime_jar.parse_target(recipe.entry)
        rows = recipe.bind(plan, exe, {rev:(where,p,runtime._checked(where,p))}, "native-selectors", 90).classpaths[rev]
        cp = [where / r["path"] for r in rows]
        data = runtime.bound_class(where,p,rows[0]["path"],owner)
        parameter, = runtime_jar.parameter_names(data,method,desc)[0]
        guard, bounds = plan.claim["assume"],plan.claim["bounds"]
        lo,hi = finite_check.envelope(guard,parameter,finite_check.LIMIT)
        jdk = runtime._verifier_jdk(plan,{rev:p})
        home = Path(jdk["home"])
        key = (recipe.entry,tuple(r["sha256"] for r in rows),json.dumps(bounds,sort_keys=True),lo,hi)
        directory,cases = shared.setdefault(key,(work/"sites"/name,{}))
        root = work/"tasks"/name
        reused = set(cases)
        if slot=="before":
            admitted,_ = native.admitted_selectors(home,root,guard,parameter,lo,hi)
            classes = root/"classes"
            native.compiled_calls(home,root,owner,method,lo,hi,cp,classes)
            for value in admitted:
                if value not in cases:
                    cases[value] = native.native_case(exe,jdk,cp,classes,value,bounds,90,root/str(value),
                                                     directory/"cases"/native.case_name(value))
        else:
            admitted,_,_,_ = native.selector_batch(exe,jdk,cp,owner,method,parameter,guard,lo,hi,bounds,90,root/"work",
                                                   root,directory,cases,10)
        for value in admitted:
            record = cases[value]
            if record["status"] != "established":
                raise ValueError(f"{name} selector {value}: "+record.get("firstBlocker","no proof"))
            if value in reused:
                continue
            raw = directory/"cases"/native.case_name(value)/"native.json"
            measure.check(raw,record["rawSha256"])
            result, = measure.read(raw)
            row = measure.profile(result)
            yield dict(task=name,selector=value,sym=row["symbolic"],enc=row["encoding"],solv=row["solving"],
                       other=row["driver"]["other"],jvm=row["driver"]["jvm"],sha256=record["rawSha256"])


def main(slot):
    deployment = measure.read(measure.HERE/"guard.json")[slot]
    checker = Path(deployment["path"]).expanduser()
    measure.check(checker,deployment["sha256"])
    os.environ.update(JAVA_HOME=str(measure.BUILD),JVMCONTRACT=str(checker))
    out = measure.HERE/("clocks" if "--clocks" in sys.argv else "phases")/(slot+".json")
    out.parent.mkdir(exist_ok=True)
    result = dict(schema="jvmcontract-selector-phases/v1",job=os.environ["VERIFY_JOB_ID"],slot=slot,
                  checker=deployment["sha256"],tree=deployment["tree"],measurements=[])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            result["measurements"].extend(profiles(slot,Path(tmp),str(checker)))
        if len(result["measurements"])!=288:
            raise ValueError("expected 288 independently checked invocations")
    except Exception as error:
        result["firstBlocker"]=str(error)[:350]
        raise
    finally:
        out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main(sys.argv[1])
