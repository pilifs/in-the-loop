"""Qualify observed checker outputs against their exact assertion, control and original-JVM input."""
import json
import re
from collect import write
from deployment import HERE, ROOT


def literal(v):
    if isinstance(v,bool):return str(v).lower()
    return str(v)


def replays(position,group,side):
    if group=="stock":
        result={}
        for call in side.get("jvmReplays",[]):
            args=call["argv"];idx=next((i for i,s in enumerate(args) if s.endswith(f"P{position:02}")),None)
            if idx is None:continue
            mode,*args=args[idx+1:]
            if mode=="property":
                if call["exit"]==0:result[tuple(args)]=True
                elif "AssertionError" in call["stderr"]:result[tuple(args)]=False
        return result
    result={}
    if not side.get("calls"):return result
    for line in side["calls"][0]["stdout"].splitlines():
        if group=="guided":
            val,sep,reading=line.partition("=")
            if sep and re.fullmatch(r"-?\d+",val) and int(val)<=0:result[(val,)]=reading=="abcdefg..."
        else:
            pat=re.fullmatch(r"\w+=(true|false|-?\d+) \w+=(true|false)",line.strip())
            if pat:result[(pat[1],)]=pat[2]=="true"
    return result


def witness_inputs(prop):
    inputs=prop.get("inputs",[])
    return tuple(literal(v["data"]) for group in inputs for v in group if isinstance(v,dict) and "data" in v)


def stock_result(roles,jvm):
    if not roles:return {"status":"not requested"}
    def information(operation):
        fn=operation["argv"][operation["argv"].index("--function")+1]
        relevant=[p for p in operation.get("properties",[]) if p.get("sourceLocation",{}).get("propertyClass")=="assertion"
                  and p.get("sourceLocation",{}).get("function","").split(":(",1)[0]=="java::"+fn]
        other=[p["property"] for p in operation.get("properties",[]) if p.get("status")=="FAILURE" and p not in relevant]
        return relevant,other
    main=roles["property"]; control=roles["falseControl"]
    props,other=information(main); controls,control_other=information(control)
    row={"status":"open","targets":[[p.get("property"),p.get("status")] for p in props],
         "falseControls":[[p.get("property"),p.get("status")] for p in controls],
         "otherFailures":other,"otherControlFailures":control_other,"replays":len(jvm)}
    if main["killed"] or control["killed"]:
        return {**row,"reason":"wall-time ceiling before target and control completed"}
    if main["exit"] in (-9,137) or control["exit"] in (-9,137):
        return {**row,"reason":"checker killed before both target and control returned a complete result"}
    if len(props)!=1 or len(controls)!=1:
        return {**row,"reason":"missing or ambiguous registered post-call assertion"}
    pred,neg=props[0],controls[0]
    if neg["status"]!="FAILURE":
        return {**row,"reason":"packaged JBMC did not detect the deliberately false post-call assertion"}
    neg_input=witness_inputs(neg)
    if neg_input not in jvm:
        return {**row,"reason":"post-call counterexample has no matching original JVM input","controlInput":neg_input}
    if pred["status"]=="FAILURE":
        args=witness_inputs(pred)
        if args not in jvm:return {**row,"reason":"original JVM has no readback for the reported input","input":args}
        if jvm[args]:return {**row,"status":"refutation rejected on original JVM","input":args,"reason":"the same original call satisfied the registered property"}
        return {**row,"status":"original JVM refutation","input":args,"reason":"the named assertion failed and the original JVM returned false on the same input"}
    if pred["status"]!="SUCCESS" or main["exit"]!=0 or other:
        return {**row,"reason":"another exception, incomplete unwinding or missing successful target"}
    if not jvm or not all(jvm.values()):return {**row,"reason":"the original JVM contradicts the claim or has no readback"}
    return {**row,"status":"qualified bounded proof","reason":"target succeeded, false post-call assertion failed and every registered concrete control agreed"}


def native_result(roles,jvm):
    if not roles:return {"status":"not requested"}
    main,control=roles["property"],roles["falseControl"];row={"status":"open","replays":len(jvm)}
    if main["killed"] or control["killed"]:return {**row,"reason":"wall-time ceiling"}
    po,co=main.get("outcomes",[]),control.get("outcomes",[])
    if len(po)!=1 or len(co)!=1:return {**row,"reason":main.get("diagnostic") or "missing definitive native result"}
    p,c=po[0],co[0];row.update(raw=p["verdict"],falseControl=c["verdict"],completeBounds=(p.get("stated",{}).get("bounds") or {}).get("complete"))
    if p["verdict"]=="unverifiable":return {**row,"reason":p.get("problem") or p.get("proof") or "unsupported operation"}
    if c["verdict"]!="violation":return {**row,"reason":"false post-call control produced no violation"}
    ci=tuple(literal(v["value"]) for v in (c.get("counterexample") or {}).get("inputs",[]))
    if ci not in jvm:return {**row,"reason":"no original JVM observation of the false control's input","controlInput":ci}
    if p["verdict"]=="violation":
        args=tuple(literal(v["value"]) for v in (p.get("counterexample") or {}).get("inputs",[]))
        if args not in jvm:return {**row,"reason":"native witness lacks a matching original JVM readback","input":args}
        if jvm[args]:return {**row,"status":"refutation rejected on original JVM","input":args}
        return {**row,"status":"original JVM refutation","input":args}
    if (p["verdict"]=="verified" and row["completeBounds"] is True and (p.get("stated",{}).get("vacuity") or {}).get("status")=="non-vacuous"
        and jvm and all(jvm.values())):
        return {**row,"status":"qualified bounded proof","reason":p.get("proof")}
    return {**row,"reason":"the non-vacuity or original JVM checks are incomplete"}


def evaluate(jobs):
    groups={}
    for group in ("guided","matched","stock"):
        grades=groups[group]={}
        for job in jobs[group]:
            if not job.get("measurement"):continue
            d=json.loads((ROOT/job["measurement"]).read_bytes())
            sides=grades[str(job["position"])]={}
            for side,r in d["sides"].items():
                if not r.get("stock") and not r.get("native"):continue
                jvm=replays(job["position"],group,r)
                sides[side]={"actualJVM":[{"input":list(k),"property":v} for k,v in jvm.items()],
                             "stock":stock_result(r.get("stock"),jvm),"native":native_result(r.get("native"),jvm)}
                if group=="matched":
                    observation=sum(c["seconds"] for c in r.get("calls",[]))
                    use={e:round(observation+sum(c["seconds"] for c in r.get(e,{}).values()),3)
                         for e in ("stock","native")}
                    peak=job.get("peakMemoryBytes")
                    sides[side]["budgetSensitivity"]={"secondsIncludingOriginReplay":use,"wholeJobPeakBytes":peak,
                        "bothInsideDeclaredLimits":peak is not None and peak<=4*1024**3 and max(use.values())<=120,
                        "method":"Conservative retrospective filter. Each engine includes its target, false control and common JVM replay. Peak memory is charged to both sides at the maximum of the complete job."}
    return groups


if __name__=="__main__":
    data=evaluate(json.loads((HERE/"jobs.json").read_bytes()))
    write(HERE/"engine-grades.json",data)
    print([(side,v["native"]["status"],v["stock"]["status"]) for side,v in data["guided"].get("13",{}).items()])
