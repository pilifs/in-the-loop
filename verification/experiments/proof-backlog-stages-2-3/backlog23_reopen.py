"""Reopen the campaign without a proof start. Use the ledger's exact collector commits and digests."""
import hashlib
import itertools
import json
import runpy
from pathlib import Path
import sys
import tempfile
from backlog23_guards import boundaries, member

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


def spring_controls(name, records, sides):
    """Read the driver's actual lines. A mutation must disagree at the registered challenge."""
    example = "305" if name == "R03" else "306"
    module = next((ROOT/"examples").glob(example+"-*/controls/oracle.py"))
    oracle = runpy.run_path(str(module))
    probes = oracle["load_probes"]()
    result = {}
    if name == "R03":
        challenge = "200"
        check({None, 199, 200, -(1<<31), (1<<31)-1} <= set(probes), module)
    else:
        challenge = tuple(oracle["token"](oracle["units"](v)) for v in ("abc*", "xbcdef"))
        for value, expected in (("abcdef", True), ("xbcdef", False)):
            args = (oracle["units"]("abc*"), oracle["units"](value))
            check(args in probes and oracle["reaches_prefix_check"](*args)
                  and oracle["expected"](*args) == expected, module)
    for run in read(records/"controls.json")["records"]:
        side = run["revision"]
        file = records/Path(run["stdout"]).name
        ident = run["identities"]
        check(run["status"] == "exited" and run["exitCode"] == 0 and ident["replay"] == "original-jvm", file)
        check(ident["inputs"]["oracleSha256"] == digest(module), file)
        lines = file.read_text().splitlines()
        seen = oracle["read"](lines, probes)
        check(len(seen) == len(lines) == len(probes), file)
        misses = oracle["problems"](lines)
        if side == "mutant":
            check(challenge in [k for k, _ in misses], file)
            if name == "R03":
                check(len(misses) == 1 and seen[challenge]["value"] == "INFORMATIONAL", file)
            else:
                check(seen[challenge]["value"] is True, file)
        else:
            check(not misses, file)
        result[side+"-"+str(ident["jdkFeature"])] = dict(probes=len(seen), errors=len(misses),
            challenge=seen[challenge], sha256=digest(file), seconds=run["seconds"])
    check(set(result) == {s+"-"+j for s in sides for j in ("21","25")}, records)
    return result


def wildcard(file):
    doc = read(file)
    spec = read(HERE/"wildcard-models.json")
    check(doc["product"] == PRODUCT["binary"] and doc["prior"] == spec["job"], file)
    rows = {}
    for r in doc["observations"]:
        side = r["side"]
        model = r["model"]
        check(r["inputs"] == spec["models"][model] and r["classpath"] == spec["classpath"][side], file)
        check(r["jdk"]["feature"] == r["feature"] and r["observed"]["outcome"] == "returned", file)
        check(r["expected"] is False and r["observed"]["value"] == (side == "mutant"), file)
        rows["/".join((side, r["feature"], model))] = r["observed"]["value"]
    check(set(rows) == {"/".join((s, j, m)) for s in spec["classpath"]
                       for j in ("21","25") for m in spec["models"]}, file)
    return rows


def numbered_controls(name, records, sides):
    """The execution ledger and raw JVM lines agree even when the optional preview was capped."""
    durations = []
    jvms = {}
    for row in read(records/"execution.json")["records"]:
        if row["kind"] != "jvm-control":
            continue
        ident = row["identities"]
        check(row["status"] == "exited" and row["exitCode"] == 0 and ident["replay"] == "original-jvm", records)
        key = (row["revision"], str(ident["jdkFeature"]))
        lines = (records/Path(row["stdout"]).name).read_text().splitlines()
        check(key not in jvms and lines and [json.loads(line) for line in lines] == row["observations"], records)
        durations.append(row["seconds"])
        jvms[key] = lines
        if name == "R05":
            check(len(lines)==5578 and all(x["id"]==i and x["eof"] is True
                                         for i,x in enumerate(row["observations"])), records)
    check(jvms and set(r for r,j in jvms) == set(sides), records)
    out = dict(seconds=round(sum(durations),3), observations=sum(map(len,jvms.values())),
               executions=len(jvms), sha256=digest(records/"execution.json"))
    if name == "G01":
        oracle = runpy.run_path(str(next((ROOT/"examples").glob("105-*/controls/oracle.py"))))
        probes, deviations, domain = oracle["load"]()
        check(len(probes)==75 and not oracle["coverage"](probes, deviations, domain), records)
        out["outcomes"] = {}
        for side in sides:
            for feature in ("21","25"):
                seen = oracle["read"](jvms[side,feature], probes)
                errors, _ = oracle["check"](seen,side,probes,deviations,domain)
                check(not errors, records)
                out["outcomes"][side+"-"+feature] = list(seen[-2,31])
    return out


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
        check(not started and task["status"] == "withheld", key)
        if task.get("execution"):
            launch = read(folder/key/"executions"/task["execution"]/"attempt.json")
            refusal = launch.get("refusal", {})
            outcome.update(execution=task["execution"], stage=refusal.get("stage"),
                           detail=(refusal.get("diagnostic") or "")[:1100])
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
    outcome["jvmControls"] = numbered_controls(name,file.parent/"records",launch["revisions"])
    if name == "G01" and c["status"] is None:
        check(key in ("confined-change","regression"),file)
        command = read(journal/"checker.json")
        check(command["exitCode"]==2 and not command["outcomes"] and
              "Not a directory (os error 20)" in command["stderr"]["excerpt"],file)
        check(command["argv"][1]=="equivalence" and all(command["argv"][command["argv"].index(flag)+1].endswith(".jar")
              for flag in ("--before","--after")),file)
        outcome.update(status="withheld",receiptStatus=None,launched=True,attempted=False,
                       firstBlocker="Direct JAR equivalence exited 2 before any outcome. "+command["stderr"]["excerpt"].strip())
    if name in ("R03","R04"):
        outcome["probes"] = spring_controls(name, file.parent/"records", launch["revisions"])
        if key == "mutant-preservation":
            if name == "R03":
                check(r["evidence"]["replay"] == {"by":"interpreter","reproduced":False}
                      and "getStatus()=200" in outcome["firstBlocker"], file)
                outcome["modelStatus"] = 200
            else:
                spec = read(HERE/"wildcard-models.json")
                exact = journal/"checker.json"
                check(digest(exact) == spec["checkerSha256"] and launch["id"] == spec["execution"], exact)
                model = read(exact)["outcomes"][0]["pair"]["counterexample"]
                check(all(model[k] == v for k,v in spec["models"].items()), exact)
                replay, = read(journal/"replay.json")
                check(replay["inputs"] == model["inputs"] and not replay["reproduced"], exact)
                outcome.update(status="unresolved", receiptStatus=c["status"], models=spec["models"],
                               firstBlocker=replay["reason"])
    if name=="R05" and started:
        archived=read(ROOT/"examples/341-utf8-chunk-boundaries/records/partitions.json")["separate"]["classpath"]
        actual=launch["bindings"]["separate"]["classpath"]
        check([(e["role"],e["sha256"]) for e in archived]==[(e["role"],e["sha256"]) for e in actual],file)
    check(outcome["status"] in (*DECIDED,"unresolved","withheld"),file)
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
                           checks={k:dict(seconds=measured[k]["wall"],verdict=measured[k]["verdict"],
                                          replay=measured[k].get("jvmReplay"),blocker=measured[k].get("firstBlocker"))
                                   for k in ("positive","negative")},
                           evidence={k:measured[k]["outputSha256"] for k in ("claim","positive","negative")}))
    return values


def pilot(folder,data):
    registration=HERE/"quantified"/folder.name/"registration.json"
    check(digest(registration)==data["registration"],registration)
    reg=read(registration)
    check(digest(HERE/"backlog23_guards.py")==data["guardReader"], registration)
    points_file = ROOT/reg["points"]
    if reg["card"] == "S11":
        # The proof job consumed the original point questions. The linked finite review
        # corrects only its compiled caller pin. Check the two documents structurally.
        points_file = registration.parent/"points-at-registration.json"
        historical = read(points_file)
        for question in historical["questions"]:
            for side in SIDES:
                pinned = question["preparedClasses"][side]
                check(pinned["PublicCaller"] == "b8d928c6529005b8ee6cfcf6d06cd6f16e03b154ca32044cdc95bf211339e305",points_file)
                pinned["PublicCaller"] = "09ee724275767f07e3228df152ed3d0bf245c62e33881e674a2049d5888b55d7"
        check(historical == read(ROOT/reg["points"]), "Agrona questions changed")
    check(digest(ROOT/reg["study"]) == reg["studySha256"] and digest(points_file) == reg["pointsSha256"]
          and digest(ROOT/reg["deployment"]) == reg["runtimeSha256"] and digest(HERE/"product.json") == reg["product"],
          registration)
    manifest = read(ROOT/reg["deployment"])
    caller = (ROOT/reg["deployment"]).parent/"caller/PublicCaller.java"
    check(digest(caller)==reg["callerSha256"] and digest(HERE/"quantified/Replay.java")==reg["witnessReader"],
          registration)
    check({p.name:digest(p) for p in registration.parent.glob("*.java") if p.name!="Study.java"}==reg["companions"],
          registration)
    questions = read(points_file)["questions"]
    options = reg["options"]
    if not data.get("firstBlocker"):
        check(set(reg["deploymentNames"]) == set(data["deployments"]), registration)
        check(data["jdk"] == dict(name=manifest["jdk"],release=manifest["jdkReleaseSha256"]), registration)
    values=[]
    for deployment in reg["deploymentNames"]:
        for side in SIDES:
            trial=data["deployments"].get(deployment,{}).get(side,{})
            points=trial.get("points",[])
            edges=trial.get("boundaries",[])
            rows={r["id"]:r for r in trial.get("checks",[])}
            if not data.get("firstBlocker"):
                expected = [(q["id"],q["args"],q["expected"][side]) for q in questions]
                expected += [(s["id"],s["point"],{"return":str(s["expected"][side]).lower()})
                             for s in reg["checks"] if "point" in s]
                check([(p["id"],p["args"],p["expected"]) for p in points] == expected and
                      all(p["match"] == (p["expected"] == p["actual"]) for p in points), registration)
                probes = []
                for s in reg["checks"]:
                    for args, parent, fix in boundaries(reg["card"],s):
                        check(member(reg["card"], s, args), registration)
                        value = parent if side=="parent" else fix
                        predicted = {"return":str(value).lower()} if isinstance(value,bool) else {"throws":value}
                        probes.append((s["id"],args,predicted))
                check([(e["id"],e["args"],e["expected"]) for e in edges]==probes and
                      all(e["match"] == (e["actual"]==e["expected"]) for e in edges), registration)
                check([s["id"] for s in reg["checks"]] == [r["id"] for r in trial["checks"]], registration)
                if reg["card"] == "S11":
                    # The two historical rebuilds changed UnsafeApi. Only resolution bytes qualify.
                    retained = read(ROOT/reg["project"]/"retained.json")
                    names = manifest["deployments"][deployment]["classpath"][side]
                    hashes = [retained["archives"][name]["sha256"] for name in names]
                elif "project" in reg:
                    bound = read(ROOT/reg["prior"]/"original-deployment.json")["orderedClasspaths"][deployment][side]
                    hashes = [r["sha256"] for r in bound]
                else:
                    names = manifest["deployments"][deployment]["classpath"][side]
                    hashes = [manifest["sha256"][name] for name in names]
                check(hashes == [a["sha256"] for a in trial["classpath"]], registration)
                check(trial["flags"] == [f"--add-opens={m}=ALL-UNNAMED"
                      for m in manifest["deployments"][deployment].get("openModules",[])],registration)
                check({name:slot[0] for name, slot in trial["providers"].items()} ==
                      manifest["deployments"][deployment]["providers"], registration)
            control=rows.get("control",{})
            wrong=rows.get("wrong",{})
            passed=bool(not data.get("firstBlocker") and points and all(p["match"] for p in points) and control.get("candidate")=="established"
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
                        facts=wire.facts(outcome)
                        check(wire.at(outcome,"stated","gap_mode")=="strict" and not facts["assumedGaps"]
                              and not facts["contractGaps"] and wire.at(outcome,"stated","checker","engine")=="native"
                              and wire.at(outcome,"stated","bounds","unwind")==options["unwind"]
                              and wire.at(outcome,"search","max_array_length")==options["array"],output)
                        check(outcome["target"]==spec["entry"] and outcome["assume"]==spec["guard"]
                              and outcome["assert"]==spec["post"][side],output)
                        if candidate=="refuted":
                            check(facts["verdict"]=="violation",output)
                            inputs=wire.at(outcome,"counterexample","inputs")
                            check([{"name":v["name"],"type":v["type"]} for v in inputs]==spec["slots"],output)
                            check("point" not in spec or item["model"]==spec["point"],output)
                            check([int(x["value"]) for x in inputs]==item["model"] and set(item["replayed"])==set(SIDES) and set(item["observations"])==set(SIDES),output)
                            check(member(reg["card"],spec,item["model"]),output)
                            actual = item["replayed"][side]
                            if "throws" in actual:
                                check(reg["card"]=="S04" and key=="copy" and item["model"][1]>item["model"][0]
                                      and actual["throws"]=="java.lang.ArrayIndexOutOfBoundsException"
                                      and item["observations"][side].startswith("copy threw "+actual["throws"]+" ")
                                      and str(wire.at(outcome,"counterexample","outcome")).split("(")[0]
                                      in ("throws ArrayIndexOutOfBoundsException","throws java.lang.ArrayIndexOutOfBoundsException"),output)
                            else:
                                check(actual=={"return":"false" if spec["post"][side]=="result" else "true"},output)
                        else:
                            check(candidate=="established" and facts["verdict"]=="verified" and facts["proof"]
                                  and facts["complete"] and facts["vacuity"]=="non-vacuous",output)
                is_control=spec["role"] in ("positive","negative")
                status=candidate if candidate and (is_control or passed) else ("unresolved" if item else "withheld")
                block=item.get("firstBlocker") or data.get("firstBlocker")
                if candidate and not is_control and not passed:
                    block="Candidate withheld. Check the registered JVM points and both strict controls."
                if candidate=="established" and any(e["actual"]!={"return":"true"} for e in edges if e["id"]==key):
                    status="unresolved"
                    block="Quarantined. An in-guard Java call contradicted the positive checker result."
                values.append(dict(id=key,side=side,deployment=deployment,role=spec["role"],control=is_control,
                                   controlsPassed=passed,attempted=bool(item and item.get("status")!="not-started"),
                                   candidate=candidate,status=status,firstBlocker=block,checkerSeconds=item.get("seconds"),
                                   evidence=item.get("sha256"),model=item.get("model"),replayed=item.get("replayed"),
                                   replaySeconds=item.get("replaySeconds"), observations=item.get("observations")))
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
        measurement = dict(job=result["id"],summary=str(file.relative_to(outputs)),sha256=digest(file),
                           firstBlocker=data.get("firstBlocker"),obligations=outcomes)
        if card.startswith("S"):
            measurement["points"] = {name+"/"+side:dict(seconds=row.get("pointSeconds"),
                total=len(row.get("points",[])), missed=[p for p in row.get("points",[]) if not p["match"]],
                boundaries=len(row.get("boundaries",[])), exceptions=[p for p in row.get("boundaries",[]) if not p["match"]])
                for name,versions in data["deployments"].items() for side,row in versions.items()}
        yield card,measurement


def counts(positions, group):
    chosen = [p for p in positions if p["id"].startswith(group)]

    def cells(p):
        if "measurement" in p:
            return p["measurement"]["obligations"]
        if group != "S":
            return []
        reg = read(ROOT/p["registration"]["path"])
        return [dict(id=s["id"], role=s["role"], side=side, deployment=d, attempted=False,
                     control=s["role"] in ("positive","negative"), status="pending")
                for d in reg["deploymentNames"] for side in SIDES for s in reg["checks"]]

    inventory = {p["id"]:cells(p) for p in chosen}
    def claims(card):
        return [r for r in inventory[card] if not r.get("control") and (group != "S" or r["role"] == "primary")]

    def decided(card, side):
        rows = [x for x in claims(card) if x["side"] == side]
        return any(x["status"] == "refuted" for x in rows) or bool(rows and all(x["status"] == "established" for x in rows))

    cases = dict(original=len(chosen), eligible=len(chosen), registered=sum(bool(p.get("registration")) for p in chosen),
                 attempted=sum(any(x["attempted"] for x in claims(card)) for card in inventory),
                 completed=sum(bool(claims(card)) and all(x["attempted"] or x["status"].startswith("reused")
                               for x in claims(card)) for card in inventory),
                 collected=sum("measurement" in p for p in chosen))
    if group == "S":
        for side in SIDES:
            cases[side] = [c for c in inventory if decided(c,side)]
        cases["either"] = sorted(set(cases["parent"] + cases["fix"]))
        # S08 quantifies a table selector. Its formal decisions count only toward breadth.
        cases["symbolicFix"] = [c for c in cases["fix"] if c != "S08" and
                                all(x["status"]=="established" for x in claims(c) if x["side"]=="fix")]
    else:
        cases["decided"] = [c for c in inventory if claims(c) and all(
            x["status"] in (*DECIDED,"reused refutation") for x in claims(c))]

    def stats(rows):
        reused = sum(x["status"].startswith("reused") for x in rows)
        started = sum(x["attempted"] for x in rows)
        return dict(total=len(rows), registered=len(rows), eligible=len(rows)-reused, attempted=started,
                    completed=sum(x["attempted"] and x["status"] not in ("pending","withheld") for x in rows),
                    established=sum(x["status"]=="established" for x in rows),
                    refuted=sum(x["status"]=="refuted" for x in rows), reused=reused,
                    unresolved=sum(x["status"]=="unresolved" for x in rows),
                    withheld=sum(x["status"]=="withheld" for x in rows),
                    pending=sum(x["status"]=="pending" for x in rows))

    allcells = [x for rows in inventory.values() for x in rows]
    result = dict(cases=cases, claims=stats([x for x in allcells if not x.get("control")]),
                  controls=stats([x for x in allcells if x.get("control")]))
    if group == "S":
        for role in ("primary","secondary","preservation","positive","negative"):
            rows = [x for x in allcells if x["role"] == role]
            result[role] = {side:stats([r for r in rows if r["side"] == side]) for side in SIDES}
    return result


def costs(jobs):
    """Sum elapsed job seconds including preparation. Parallel jobs overlap."""
    groups = {}
    for j in jobs.values():
        group = ("setup" if j["batch"] in ("backlog-23-numbered","backlog-23-numbered-pin","resolutions")
                 else "product" if j["batch"] in ("backlog-23-product","backlog-23-solver")
                 else "wave A" if j.get("wave") == "A" else "wave B" if j.get("wave") == "B" else "stage 2")
        groups.setdefault(group,[]).append(j)
    def add(rows):
        return round(sum(rows),2) if all(v is not None for v in rows) else None
    return {k:dict(jobs=len(rows), failed=sum(j["status"] != "passed" for j in rows),
                   elapsed=add([j["wallSeconds"] for j in rows]),
                   preparation=add([j["preparation"] for j in rows]),
                   steps=add([j["steps"].get("wallSeconds") for j in rows]),
                   cpu=add([j["steps"].get("cpuSeconds") for j in rows]),
                   peakBytes=max(j["steps"].get("peakMemoryBytes") or 0 for j in rows) or None,
                   queue=add([j.get("queueSeconds") for j in rows])) for k,rows in groups.items()}


def blockers(positions):
    """Locate every current open result by run, side and original artifact relative to its export."""
    result = []
    for card in positions:
        m = card.get("measurement")
        if not m:
            continue
        for cell in m["obligations"]:
            if cell["status"] in (*DECIDED, "reused refutation"):
                continue
            result.append(dict(card=card["id"], key=cell["id"], side=cell.get("side", cell.get("sides")),
                               deployment=cell.get("deployment"), job=m["job"], execution=cell.get("execution"),
                               status=cell["status"], first=cell.get("firstBlocker") or m.get("firstBlocker"),
                               start=cell["attempted"]))
    return result


PRODUCT=read(HERE/"product.json")


def public_controls(index, work):
    """Join independently collected JVM observations to registered points, by question and side."""
    for p in index["positions"]:
        if p["id"]=="S11" and p.get("publicJob"):
            reg = read(ROOT/p["registration"]["path"])
            retained = read(ROOT/reg["project"]/"retained.json")
            for job in p.get("priorPublicJobs",[]) + [p["publicJob"]]:
                item = index["jobs"].get(job)
                if not item or not item.get("histories"):
                    continue
                file, = [n for n in item["outputs"] if n.endswith("/observations.json")]
                root = work/item["path"]/"outputs"
                hashes = {k:v["sha256"] for k,v in retained["archives"].items()}
                check(read((root/file).with_name("runtime.json"))["sha256"] == hashes, file)
                if job in p.get("priorPublicJobs",[]):
                    prior = read(root/file)
                    check(prior["comparisonSha256"]==reg["pointsSha256"],file)
                    blocked = prior["deployments"]["pins"]["observations"]
                    check(len(blocked)==32 and all(q["prediction"]=="unassessed" and
                          "PublicCaller:" in q["bindingBlocker"] for q in blocked), file)
        public = index["jobs"].get(p.get("publicJob"))
        if not public or not public.get("histories"):
            continue
        name, = [n for n in public["outputs"] if n.endswith("/observations.json")]
        path = work/public["path"]/"outputs"/name
        check(digest(path) == public["outputs"][name], path)
        observed = read(path)
        comparison = ROOT/p["projectAssessment"]/"public/comparison.json"
        # project_worker writes the parsed comparison with project_evidence.write.
        # The retained Agrona adapter copies the registration byte for byte.
        expected_digest = digest(comparison) if p["id"]=="S11" else hashlib.sha256(
            (json.dumps(read(comparison),indent=2,ensure_ascii=False)+"\n").encode()).hexdigest()
        check(expected_digest == observed["comparisonSha256"], comparison)
        questions = read(comparison)["questions"]
        expected = {(q["id"],s):q["expected"][s] for q in questions for s in SIDES}
        observations = observed["deployments"]["pins"]["observations"]
        actual = {(row["id"],row["side"]):row["outcome"] for row in observations}
        check(actual.keys()==expected.keys() and len(actual)==len(observations)==public["histories"], path)
        unavailable = sorted(row["id"]+"-"+row["side"] for row in observations if row.get("bindingBlocker"))
        check(unavailable==sorted(public.get("unassessed",[])),path)
        misses = sorted(k+"-"+s for (k,s),v in actual.items() if v != expected[k,s] and k+"-"+s not in unavailable)
        check(misses == sorted(public["mismatches"]), path)
        if p["stage"] == 3 and p.get("measurement") and not p["measurement"].get("firstBlocker"):
            measurement = p["measurement"]
            receipt = index["jobs"][measurement["job"]]
            summary = read(work/receipt["path"]/"outputs"/measurement["summary"])
            runtime = read(path.with_name("runtime.json"))
            check(observed["inputs"]["caller/PublicCaller.java"] == digest(comparison.parent/"caller/PublicCaller.java"),path)
            for side in SIDES:
                sequence = runtime["deployments"]["pins"]["classpath"][side]
                check([runtime["sha256"][entry] for entry in sequence] ==
                      [entry["sha256"] for entry in summary["deployments"]["pins"][side]["classpath"]],path)
            prepared = {q["id"]:q["preparedClasses"] for q in questions if q.get("preparedClasses")}
            for row in observations:
                if row["id"] in prepared and not row.get("bindingBlocker"):
                    check({k:v["sha256"] for k,v in row["classBindings"].items()} ==
                          prepared[row["id"]][row["side"]], path)
            for (k,s),v in actual.items():
                points = summary["deployments"]["pins"][s]["points"]
                point, = [q for q in points if q["id"]==k]
                check(point["actual"]==v, f"{p['id']} {k} {s} conflicts with the public review")


def finite_tables(base, record):
    """Independently check code coverage, raw encodings, wide arithmetic and exception phases."""
    for path,sha in record["outputs"].items():
        if not path.endswith(("/grid.json","/edges.json")):
            continue
        file = base/path
        check(digest(file)==sha,file)
        side = file.parent.name
        table = read(file)
        if path.endswith("/grid.json"):
            encodings = (("bff0000000000000","8000000000000000","0000000000000000","3ff0000000000000"),
                         ("bf800000","80000000","00000000","3f800000"))
            cases = {digits for n in range(1,4) for digits in itertools.product(range(4),repeat=n)}
            check(len(table)==84 and {tuple(r["digits"]) for r in table}==cases,file)
            misses = [0]*4
            for row in table:
                digits = row["digits"]
                code = (0,0,4,20)[len(digits)] + sum(d << (2*i) for i,d in enumerate(digits))
                expected = [values[f(digits)] for values in encodings for f in (max,min)]
                check(row["code"]==code and row["expected"]==expected and len(row["bits"])==4,file)
                for i,value in enumerate(expected):
                    misses[i] += row["bits"][i]!=value
            check(misses==record["gridErrors"][side],file)
        else:
            endpoints = (-(1<<63), 2**63-1)
            samples = [endpoints[0], endpoints[0]+1, -1, 0, 1, endpoints[1]-1, endpoints[1]]
            cases = set(itertools.product(samples,(-1000,-999,-1,0,1,999,1000)))
            check(len(table)==49 and {(int(r["m"]),int(r["r"])) for r in table}==cases,file)
            mismatches = parsed = 0
            for row in table:
                num = int(row["m"])*1000 + int(row["r"])
                q,rem = divmod(num,1000)
                q += int(num<0 and rem!=0)
                overflow = q < endpoints[0] or q > endpoints[1]
                expected = "ArithmeticException" if overflow else str(q)+"us"
                check(q==row["q"] and expected==row["expected"],file)
                detail = row["detail"]
                correct = (row["phase"]=="print" and detail[0]=="java.lang.ArithmeticException"
                           if overflow else row["text"]==expected)
                parsed_ok = row["phase"]=="ok" and int(detail[0])*10**9+int(detail[1])==1000*q
                check(parsed_ok==row["parsed"],file)
                mismatches += not correct
                parsed += parsed_ok
            check(record["edges"][side]==dict(total=49,printMismatches=mismatches,parsed=parsed),file)


def sequence(index, authority):
    """Use the actual source commits. A manifest timestamp can precede a proof by hours."""
    for wave, gate in (("A","stage2"), ("B","waveA")):
        launched = {j["source"] for j in index["jobs"].values() if j.get("wave")==wave}
        if not launched:
            continue
        commit = index["checkpoints"][gate]["revision"]
        previous = json.loads(authority.call("cat-file","blob",commit+":"+str(INDEX.relative_to(ROOT))))
        check(authority.ancestor(index["frozen"],commit) and not previous["outstanding"], gate)
        check(not any(j.get("wave")==wave for j in previous["jobs"].values()), gate)
        for source in launched:
            check(commit!=source and authority.ancestor(commit,source), "premature start in wave "+wave)
        originals = {p["id"]:p["registration"] for p in previous["positions"]}
        check(originals=={p["id"]:p["registration"] for p in index["positions"]}, "registration drift")
        for job,record in previous["jobs"].items():
            check(index["jobs"][job]["receiptSha256"]==record["receiptSha256"], job)


def verify(index, work):
    by_card={p["id"]:p for p in index["positions"]}
    check(len(by_card)==len(index["positions"])==21, "position count")
    authority=result_inputs.Authority(ROOT)
    sequence(index,authority)
    for p in by_card.values():
        evidence = [p["registration"], *p["bindings"]]
        evidence.extend(p["setup"][key] for key in ("lock","deployment") if key in p["setup"])
        evidence.extend(job["receipt"] for job in p.get("imported",[]))
        for task in p["setup"].get("tasks",[]):
            evidence.extend([task["receipt"],task["readiness"]])
        for item in evidence:
            check(digest(ROOT/item["path"])==item["sha256"], p["id"]+" binding changed at "+item["path"])
        if p.get("measurement"):
            check(p["id"] in index["jobs"][p["measurement"]["job"]]["measurements"], p["id"])
        if "publisher" in p:
            check(p["publisher"]["state"]=="reported" and index["jobs"][p["publicJob"]]["status"]=="passed",
                  p["id"]+" review has no successful receipt")
    for job,record in index["jobs"].items():
        pin={k:record[k] for k in ("job","canonicalCommit","receiptSha256")}
        folder,raw=result_inputs.verified(authority,pin)
        result=json.loads(raw)
        check(job==pin["job"] and result["sourceCommit"]==record["source"] and result["status"]==record["status"],job)
        check(result["usage"] == record["steps"] and result.get("preparationSeconds") == record["preparation"]
              and result["wallSeconds"] == record["wallSeconds"] and result["job"]["sha256"] == record["specSha256"], job)
        if record.get("histories") or record.get("measurements") or record.get("wildcard") or record.get("control"):
            result_inputs.export(ROOT,record["source"],work,[pin])
        if record.get("control"):
            path = work/folder/"outputs"/HERE.relative_to(ROOT)/"runs/decoder-control/control.json"
            check(read(path)["totals"] == record["control"] ==
                  "slices=78 masks=2048 eof=5578 badText=5448 rejectedExtra=true", path)
        if record.get("wildcard"):
            path = work/folder/"outputs"/HERE.relative_to(ROOT)/"runs/wildcard-readback/control.json"
            check(wildcard(path) == record["wildcard"], job)
        if record.get("measurements"):
            finite_tables(work/folder/"outputs", record)
            reopened=dict(rows(result,work/folder/"outputs"))
            check(set(reopened)==set(record["measurements"]),job)
            for c,values in reopened.items():
                card = by_card[c]
                check(values in [card.get("measurement"), *card.get("priorMeasurements",[])], c)
    public_controls(index,work)
    check(digest(ROOT/index["numberedRecord"]["path"])==index["numberedRecord"]["sha256"],"setup record differs")
    totals={group:counts(index["positions"],group) for group in "RGS"}
    check(totals==index["totals"], "scorecard mismatch")
    check(costs(index["jobs"]) == index["costs"], "resource totals mismatch")
    check(blockers(index["positions"]) == index["unresolved"], "blocker list mismatch")
    if "waveB" in index.get("checkpoints",{}):
        check(not index["outstanding"] and all(p.get("measurement") for p in by_card.values()), "unfinished campaign")
        for p in by_card.values():
            if p.get("publicJob"):
                result = index["jobs"][p["publicJob"]]
                check(result.get("histories") and not result.get("unassessed") and not result["mismatches"],p["id"])
    return totals


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(verify(read(INDEX),Path(folder)),indent=2))
