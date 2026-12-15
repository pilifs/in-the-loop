"""Reopen the campaign without a proof start. Use the ledger's exact collector commits and digests."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path.cwd()
HERE = ROOT/"verification/experiments/proof-backlog-stages-2-3"
INDEX = ROOT/"llm-dlc/loops/proof-backlog-stages-2-3-roster.json"
sys.path[:0] = [str(ROOT/"jobs"),str(ROOT/"lib/python")]
import result_inputs
import jvmcontract_io as wire

SIDES = ("parent","fix")
DECIDED = ("established","refuted")


def read(f):
    return json.loads(f.read_bytes())


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def stage2(folder, task, key):
    """Recheck the ordinary conclusion, and the actual solver and replay evidence behind it."""
    name = folder.name
    if name == "G04":
        check(task["solver"]["sha256"] == PRODUCT["z3"]["sha256"] and task["repeated"],key)
        gaps = [a["name"] for a in task["obligations"] if a["expected"]!=a["obtained"]]
        check((task["status"]=="established") == (not gaps),key)
        return dict(id=key,status=task["status"],attempted=True,control=key=="caller-extra-any-length",
                    firstBlocker="SAT instead of UNSAT for "+gaps[0] if gaps else None,
                    certificateSha256=task["certificateSha256"])
    started = task.get("started",False)
    outcome = dict(id=key,attempted=started,status=task["status"],firstBlocker=task.get("firstBlocker"),
                   control=key in ("mutant-preservation","wrong-array","weak"),inputsKey=task["inputsKey"])
    if "receipt" not in task:
        return outcome
    file = folder/task["receipt"]
    check(digest(file)==task["sha256"],file)
    r = read(file)
    c = r["conclusion"]
    check(c["status"]==task["status"] and r["attempt"]["id"]==task["execution"],file)
    outcome.update(receipt=task["receipt"],sha256=task["sha256"],execution=task["execution"],
                   firstBlocker=task.get("firstBlocker") or r["evidence"].get("problem"))
    journal = folder/key/"executions"/task["execution"]
    launch = read(journal/"attempt.json")
    outcome.update(binding=launch.get("bindingId"),checkerSeconds=launch.get("checkerSeconds"),
                   sides=launch["revisions"],jdk=launch.get("checker",{}).get("jdk"))
    if started:
        check(launch["checker"]["jvmcontract"]==PRODUCT["binary"] and launch["checker"]["libTree"]==PRODUCT["tree"],file)
    if name=="R05" and started:
        archived=read(ROOT/"examples/341-utf8-chunk-boundaries/records/partitions.json")["separate"]["classpath"]
        actual=launch["bindings"]["separate"]["classpath"]
        check([(e["role"],e["sha256"]) for e in archived]==[(e["role"],e["sha256"]) for e in actual],file)
    if task["status"] in DECIDED:
        check(r["attempt"]["execution"]["status"]=="completed" and c["vacuous"] is False,file)
        if task["status"]=="refuted":
            replay=r["evidence"].get("replay") or {}
            check(replay.get("by")=="jvm" and replay.get("reproduced") is True,file)
            evidence=read(journal/"replay.json")
            check(evidence and all(m["by"]=="jvm" and m["reproduced"] for m in evidence),file)
            outcome["models"]=[m["inputs"] for m in evidence]
        else:
            rows=read(journal/"checker.json")["outcomes"]
            check(rows and all(wire.facts(r)["complete"] and wire.facts(r)["vacuity"]=="non-vacuous"
                               and not wire.facts(r)["assumedGaps"] for r in rows),file)
    return outcome


def jackson(folder, data):
    values=[]
    for side in SIDES:
        measured=data["sides"][side]
        if folder.name=="R02" and side=="parent":
            check(measured=={"jvm":[False,False]}, "must only replay the known parent witness")
            values.append(dict(id="negative-length-on-empty",side=side,attempted=False,status="reused refutation",jvm=measured["jvm"]))
            continue
        for key in ("claim","positive","negative"):
            call=measured[key]
            path=folder/(side+key+".json")
            check(digest(path)==call["outputSha256"],path)
            decoded,end=wire.read(path.read_text(),"prove",call["exit"],rows=1)
            check(end.ok,path)
            row,=decoded.outcomes
            facts=wire.facts(row)
            check(facts["verdict"]==call["verdict"] and row["assume"]==call["assume"]
                  and row["assert"]==call["assertion"],path)
            if measured["qualified"]:
                check(not facts["assumedGaps"] and not facts["contractGaps"],path)
                if facts["verdict"]=="verified":
                    check(facts["complete"] and facts["proof"] and facts["vacuity"]=="non-vacuous",path)
                else:
                    check(facts["verdict"]=="violation" and call["jvmReplay"]["reproduced"],path)
        claim=measured["claim"]
        status="unresolved"
        if measured["qualified"] and measured["controlsPassed"]:
            status="established" if claim["verdict"]=="verified" else "refuted"
        values.append(dict(id="three-letter-spelling" if folder.name=="R01" else "negative-length-on-empty",
                           side=side,attempted=True,status=status,firstBlocker=claim.get("firstBlocker"),
                           checkerSeconds=claim["wall"],jvm=measured["jvm"],controls=measured["controlsPassed"],
                           evidence={k:measured[k]["outputSha256"] for k in ("claim","positive","negative")}))
    return values


def pilot(folder,data):
    registration=HERE/"quantified"/folder.name/"registration.json"
    check(digest(registration)==data["registration"],registration)
    reg=read(registration)
    values=[]
    for deployment in reg["deploymentNames"]:
        for side in SIDES:
            trial=data["deployments"].get(deployment,{}).get(side,{})
            points=trial.get("points",[])
            rows={r["id"]:r for r in trial.get("checks",[])}
            control=rows.get("control",{})
            wrong=rows.get("wrong",{})
            passed=bool(points and all(p["match"] for p in points) and control.get("candidate")=="established"
                        and wrong.get("candidate")=="refuted" and set(wrong.get("replayed",{}))==set(SIDES))
            for spec in reg["checks"]:
                key=spec["id"]
                item=rows.get(key,{})
                candidate=item.get("candidate")
                if item:
                    output=folder/deployment/side/item["output"]
                    check(digest(output)==item["sha256"],output)
                    if candidate:
                        decoded,end=wire.read(output.read_text(),"prove",item["exit"],rows=1)
                        check(end.ok and wire.facts(decoded.outcomes[0])==item["facts"],output)
                        outcome,=decoded.outcomes
                        check(outcome["target"]==spec["entry"] and outcome["assume"]==spec["guard"]
                              and outcome["assert"]==spec["post"][side],output)
                        if candidate=="refuted":
                            inputs=wire.at(outcome,"counterexample","inputs")
                            check([int(x["value"]) for x in inputs]==item["model"] and set(item["replayed"])==set(SIDES) and set(item["observations"])==set(SIDES),output)
                            check(item["replayed"][side]=={"return":"false" if spec["post"][side]=="result" else "true"},output)
                is_control=spec["role"] in ("positive","negative")
                status=candidate if candidate and (is_control or passed) else ("unresolved" if item else "withheld")
                block=item.get("firstBlocker") or data.get("firstBlocker")
                if candidate and not is_control and not passed:
                    block="Candidate withheld. Check the registered JVM points and both strict controls."
                values.append(dict(id=key,side=side,deployment=deployment,role=spec["role"],control=is_control,
                                   controlsPassed=passed,attempted=bool(item and item.get("status")!="not-started"),
                                   candidate=candidate,status=status,firstBlocker=block,checkerSeconds=item.get("seconds"),
                                   evidence=item.get("sha256"),model=item.get("model"),replayed=item.get("replayed"),observations=item.get("observations")))
    return values


def rows(result, outputs):
    summaries = sorted((outputs/HERE.relative_to(ROOT)/"runs").glob("*/summary.json"))
    for file in summaries:
        data = read(file)
        folder = file.parent
        card = folder.name
        check(data["job"]==result["id"] and data["source"]==result["sourceCommit"], file)
        if not data.get("firstBlocker") or data.get("product"):
            check(data["product"]==PRODUCT["binary"],file)
        if card.startswith("S"):
            outcomes=pilot(folder,data)
        elif card in ("R01","R02"):
            outcomes=jackson(folder,data)
        else:
            outcomes=[stage2(folder,t,k) for k,t in data.get("tasks",{}).items()]
        yield card,dict(job=result["id"],summary=str(file.relative_to(outputs)),sha256=digest(file),
                        firstBlocker=data.get("firstBlocker"),obligations=outcomes)


def counts(positions,group):
    chosen=[p for p in positions if p["id"][0]==group]
    def items(p):
        return [x for x in p.get("measurement",{}).get("obligations",[]) if not x.get("control")]
    def decided(p,side):
        claims=[x for x in items(p) if x["side"]==side and x["role"]=="primary"]
        return any(x["status"]=="refuted" for x in claims) or bool(claims and all(x["status"]=="established" for x in claims))
    cases=dict(original=len(chosen),registered=sum(bool(p.get("registration")) for p in chosen),
               attempted=sum(any(x["attempted"] for x in items(p)) for p in chosen),
               completed=sum("measurement" in p for p in chosen))
    if group=="S":
        for side in SIDES:
            cases[side]=[p["id"] for p in chosen if decided(p,side)]
        cases["either"]=sorted(set(cases["parent"]+cases["fix"]))
    else:
        cases["decided"]=[p["id"] for p in chosen if items(p) and all(
            x["status"] in (*DECIDED,"reused refutation") for x in items(p))]
    def stats(cells):
        return dict(total=len(cells),attempted=sum(x["attempted"] for x in cells),
                    established=sum(x["status"]=="established" for x in cells),
                    refuted=sum(x["status"]=="refuted" for x in cells),
                    reused=sum(x["status"].startswith("reused") for x in cells),
                    unresolved=sum(x["status"]=="unresolved" for x in cells),
                    withheld=sum(x["status"]=="withheld" for x in cells))
    allcells=[x for p in chosen for x in p.get("measurement",{}).get("obligations",[])]
    return dict(cases=cases,claims=stats([x for x in allcells if not x.get("control")]),
                controls=stats([x for x in allcells if x.get("control")]),
                primary=stats([x for x in allcells if x.get("role")=="primary"]))


PRODUCT=read(HERE/"product.json")


def verify(index, work):
    by_card={p["id"]:p for p in index["positions"]}
    check(len(by_card)==len(index["positions"])==21, "position count")
    authority=result_inputs.Authority(ROOT)
    for p in by_card.values():
        if p.get("registration"):
            check(digest(ROOT/p["registration"]["path"])==p["registration"]["sha256"], p["id"])
        if p.get("measurement"):
            check(p["id"] in index["jobs"][p["measurement"]["job"]]["measurements"], p["id"])
    for job,record in index["jobs"].items():
        pin={k:record[k] for k in ("job","canonicalCommit","receiptSha256")}
        folder,raw=result_inputs.verified(authority,pin)
        result=json.loads(raw)
        check(job==pin["job"] and result["sourceCommit"]==record["source"] and result["status"]==record["status"],job)
        if record.get("measurements"):
            result_inputs.export(ROOT,record["source"],work,[pin])
            reopened=dict(rows(result,work/folder/"outputs"))
            check(set(reopened)==set(record["measurements"]),job)
            for c,values in reopened.items():
                check(values==by_card[c]["measurement"],c)
    totals={group:counts(index["positions"],group) for group in "RGS"}
    check(totals==index["totals"], "scorecard mismatch")
    return totals


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(verify(read(INDEX),Path(folder)),indent=2))
