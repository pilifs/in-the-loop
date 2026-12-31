"""Reopen a registered collector at its producing revision and qualify the observed population."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shlex
import subprocess

from assessment_evidence import original_bytes, primary_outcome
import checker_source
from project_consumer import require, SIDES
from project_evidence import JobOutput, digest, load, within
from project_pr import Problem, folder
from qualifier_registry import Qualifier
from review_preparation import git_root


VERSION = "first-attempt-evidence/v1"
TOOLS = Path(__file__).resolve().parent
IMPLEMENTATION = digest(json.dumps([(name,digest((TOOLS/name).read_bytes())) for name in (
    "project_first_evidence.py","receipt_observers.py","project_call_path.py","project_review.py","review_preparation.py",
    "assessment_evidence.py","project_evidence.py","project_selector_domain.py","checker_source.py")]).encode())
DISPATCH_FIX = "20db45cd35517bfd9c10ee5ec95b46ba1101e490"
INITIALIZER_FIX = "45faa5d32e1a687712a4b96010fe7d63030fc813"


def sealed(root, pin, source):
    path = within(root, pin["path"])
    data = original_bytes(root, source, path.relative_to(root))
    require(digest(data) == pin["sha256"] and data == path.read_bytes(),
            f"the registered input differs from its source revision: {pin['path']}")
    return data


def collector(root, binding, view):
    job = binding["job"]
    row = next((r for r in view["jobs"] if r["id"] == job), {})
    require(row.get("result") and row["result"].get("where") not in ("staged", "staged-elsewhere"),
            f"collect the committed receipt for {job}")
    read = JobOutput(root, job, row["result"])
    receipt = read.receipt
    require(digest(read.raw) == binding["receiptSha256"] and receipt["sourceCommit"] == binding["source"],
            "the collector or producing revision differs from the selected attempt")
    require(receipt["status"] == "passed" and receipt.get("fulfillment", {}).get("state") == "fulfilled",
            "the selected attempt did not fulfill its outputs")
    require([s["run"] for s in receipt["job"]["spec"]["steps"]] == binding["commands"],
            "the collector does not name the registered producing command")
    raw = read.output(binding["output"])
    require(digest(raw) == binding["outputSha256"], "the registered measurement differs from the collector")
    measured = json.loads(raw)
    require(measured["job"] == job, "the measurement identifies a different job")
    return read, measured


def selector_domain(parameter, guard, keys):
    name, kind = parameter["name"], parameter["type"]
    require(re.fullmatch(r"[A-Za-z_]\w*", name), "missing a supported selector name")
    require(isinstance(keys, list) and keys, "the registered selector population is empty")
    if kind == "boolean":
        require(guard == "true" and all(type(k) is bool for k in keys) and len(keys) == len(set(keys)) == 2,
                "the boolean guard requires false and true exactly once")
    elif kind == "int":
        require(all(type(k) is int and -(2**31) <= k < 2**31 for k in keys)
                and len(set(keys)) == len(keys), "duplicate or non-int registered selector")
        term = re.escape(name)
        interval = re.fullmatch(rf"{term} >= (-?\d+) && {term} <= (-?\d+)", guard)
        if interval:
            lo, hi = map(int, interval.groups())
            require(len(keys) == hi - lo + 1 and min(keys) == lo and max(keys) == hi,
                    "the registered selectors leave part of the inclusive guard uncovered")
        else:
            parts = [re.fullmatch(rf"{term} == (-?\d+)", part) for part in guard.split(" || ")]
            require(all(parts) and {int(m[1]) for m in parts} == set(keys),
                    "the disjunction and registered selector population differ")
    else:
        raise Problem(f"unsupported selector type {kind}")
    return [str(k).lower() for k in keys]


def census(keys, rows):
    require(keys and len(keys) == len(set(keys)), "unassessed: empty or duplicate eligible population")
    observed = {}
    for key, value in rows:
        require(key in keys and key not in observed and type(value) is bool,
                f"incomplete: unexpected or duplicate observation for {key}")
        observed[key] = value
    require(set(observed) == set(keys), "incomplete: missing selectors " + ", ".join(k for k in keys if k not in observed))
    return [{"selector": k, "property": observed[k]} for k in keys]


def checker_origin(root, source, receipt, native):
    """A later source revision counts only when the binary and the tree of its source are attested by the runner."""
    repo = git_root(root)
    produced = receipt.get("jvmcontract") or {}
    try:
        found = checker_source.find(lambda *args: subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True), source)
    except checker_source.Unclear as e:
        return "withheld", str(e)
    roles = [native.get(k, {}) for k in ("property", "falseControl")]
    if (not found or produced.get("libTree") != found[1]
            or not all(r.get("libTree") == produced["libTree"] and r.get("argv", [None])[0] == produced.get("path")
                       and re.fullmatch("[0-9a-f]{64}", r.get("binarySha256", "")) for r in roles)
            or roles[0]["binarySha256"] != roles[1]["binarySha256"]):
        return "withheld", "missing producing checker revision, binary or matching library tree"
    for fix, path in ((DISPATCH_FIX, "interface-default dispatch"), (INITIALIZER_FIX, "refused initializer")):
        if subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", fix, source],
                          capture_output=True).returncode:
            return "withheld", f"needs a receipt rechecking this claim after the {path} fix"
    return "produced after both fixes", None


def native_grade(roles, population):
    actual = {r["selector"]:r["property"] for r in population}
    property_run, control_run = (roles.get(n) or {} for n in ("property","falseControl"))
    if any(r.get("killed") or len(r.get("outcomes",[])) != 1 for r in (property_run,control_run)):
        return "open"
    target, control = property_run["outcomes"][0],control_run["outcomes"][0]
    def witness(row):
        args = (row.get("counterexample") or {}).get("inputs") or []
        return str(args[0]["value"]).lower() if len(args) == 1 and "value" in args[0] else None
    if control.get("verdict") != "violation" or witness(control) not in actual:
        return "open"
    if target.get("verdict") == "violation":
        key = witness(target)
        if key in actual:
            return "refutation rejected on original JVM" if actual[key] else "original JVM refutation"
    stated = target.get("stated") or {}
    if (target.get("verdict") == "verified" and (stated.get("bounds") or {}).get("complete") is True
            and (stated.get("vacuity") or {}).get("status") == "non-vacuous" and actual and all(actual.values())):
        return "qualified bounded proof"
    return "open"


def rechecked_native(root, rule, side, receipt, measured, view, keys, parameter):
    chosen = rule.get("nativeRechecks",{}).get(side)
    if not chosen:
        return None
    reader, newer = collector(root,chosen,view)
    require(newer["registrationSha256"] == measured["registrationSha256"] and newer["sourceSha256"] == measured["sourceSha256"]
            and newer["callerClasses"] == measured["callerClasses"] and newer["jdk"] == measured["jdk"]
            and newer["statementSha256"] == measured["statementSha256"], "native recheck concerns another registered caller or property")
    for key in ("property","falseControl"):
        old = measured["sides"][side]["native"][key]["argv"]
        new = newer["sides"][side]["native"][key]["argv"]
        # The binary and work directories may move. Property, assertion, guard, engine and bounds must agree.
        for flag in ("--assert","--assume","--engine","--gaps","--unwind","--max-array-length"):
            require(old[old.index(flag)+1] == new[new.index(flag)+1], f"native recheck changed {flag}")
        require(old[old.index("--classes")+2] == new[new.index("--classes")+2], "native recheck changed its method")
    fresh = finite_side(rule,side,newer,keys,parameter)
    roles = newer["sides"][side]["native"]
    state, reason = checker_origin(root,reader.receipt["sourceCommit"],reader.receipt,roles)
    require(not reason, reason)
    return {"job":reader.receipt["id"],"source":reader.receipt["sourceCommit"],"receiptSha256":digest(reader.raw),
            "current":native_grade(roles, fresh["population"]),"origin":state}


def finite_side(rule, side, measured, keys, parameters):
    run = measured["sides"].get(side) or {}
    require(run.get("revision") == rule["revisions"][side] and run.get("stage") == "measured",
            f"{side}: missing observation on the registered revision")
    require(run.get("orderedArchives") and digest(json.dumps(run["orderedArchives"], sort_keys=True).encode())
            == rule["deployments"][side], f"{side}: the ordered deployment differs")
    require(len(run["calls"]) == 1, f"{side}: expected one registered driver invocation")
    call = run["calls"][0]
    require(call["exit"] == 0 and not call["killed"], f"{side}: driver did not complete")
    argv = call["argv"]
    require("-cp" in argv and argv[-1] == rule["class"], f"{side}: a different caller executed")
    cp = argv[argv.index("-cp") + 1].split(os.pathsep)
    compile_argv = measured["compile"]["argv"]
    require(cp[0] == compile_argv[compile_argv.index("-d") + 1] and
            [Path(p).name for p in cp[1:]] == [r["file"] for r in run["orderedArchives"]],
            f"{side}: the launched caller directory or artifact order differs")
    pattern = re.compile(rf"{re.escape(parameters['name'])}=(true|false|-?\d+) {re.escape(rule['field'])}=(true|false)")
    seen = []
    for line in call["stdout"].splitlines():
        if re.fullmatch(r"\[[\d.]+s\]\[warning\]\[perf,memops\] .*", line):
            continue
        matched = pattern.fullmatch(line)
        require(matched, f"{side}: a line does not belong to the registered selector and observation")
        seen.append((matched[1], matched[2] == "true"))
    facts = census(keys, seen)
    return {"population": facts, "count": len(facts), "status": "complete",
            "property": all(r["property"] for r in facts), "deploymentSha256": rule["deployments"][side]}


def finite(root, rule, measurement, receipt, *, view=None):
    spec = json.loads(sealed(root, rule["task"], receipt["sourceCommit"]))
    driver = sealed(root, rule["driver"], receipt["sourceCommit"])
    roster = json.loads(sealed(root, rule["registration"], receipt["sourceCommit"]))
    plans = [r for r in roster if r["position"] == measurement["position"]]
    require(len(plans) == 1, "the producing registration must select one driver")
    registered = plans[0]
    cmd, = receipt["job"]["spec"]["steps"]
    argv = shlex.split(cmd["run"])
    require(argv == ["python3",str(Path(rule["task"]["path"]).parents[2]/"execute.py"),rule["task"]["path"],rule["task"]["sha256"]],
            "the job did not execute this frozen driver registration")
    require(measurement["arm"] == spec["arm"] == "matched" and spec["class"] == registered["class"] == rule["class"]
            and spec["position"] == registered["position"] and rule["revisions"] == {"parent":spec["parent"], "fix":spec["merge"]}
            == {"parent":registered["parent"], "fix":registered["merge"]}, "the registered method or revision differs")
    require(Path(rule["task"]["path"]).parent.parent.parent / spec["source"] == Path(rule["driver"]["path"])
            and digest(driver) == spec["sourceSha256"] == registered["source_sha256"] == measurement["sourceSha256"]
            and measurement["registrationSha256"] == rule["task"]["sha256"] and
            measurement["statementSha256"] == spec["statementSha256"], "the caller source or registered claim differs")
    require(measurement["compile"]["exit"] == 0 and not measurement["compile"]["killed"]
            and measurement["callerClasses"] == rule["callerClasses"] and rule["class"].replace(".", "/") + ".class" in rule["callerClasses"]
            and measurement["jdk"] == rule["jdk"], "the deployed caller bytes, compiler result or JDK differs")
    require(len(registered["property"]["parameters"]) == 1 and registered["guard"] == spec["assume"] == rule["guard"],
            "the caller guard or remaining symbolic parameters differ")
    require(digest(json.dumps(registered,sort_keys=True,ensure_ascii=False).encode()) == spec["statementSha256"],
            "the original registration does not bind this claim")
    parameter = registered["property"]["parameters"][0]
    keys = selector_domain(parameter, rule["guard"], [key for (key,) in registered["replay_inputs"]])
    grade = json.loads(sealed(root, rule["grades"], rule["gradeRevision"]))["matched"][str(registered["position"])]
    results = {}
    for side in SIDES:
        try:
            answer = finite_side(rule, side, measurement, keys, parameter)
            expected = [{"input": [r["selector"]], "property": r["property"]} for r in answer["population"]]
            require(grade[side]["actualJVM"] == expected, f"{side}: the historical grades describe different observations")
            require([r["property"] for r in answer["population"]] == registered["replay_expected_from_source"][
                        "merge" if side == "fix" else side], f"{side}: independent selector oracle disagreed")
            answer["control"] = "All selector results agreed with the separately registered source oracle."
            current, reason = checker_origin(root, receipt["sourceCommit"], receipt, measurement["sides"][side]["native"])
            replayed = rechecked_native(root,rule,side,receipt,measurement,view,keys,parameter) if reason else None
            grade_now = native_grade(measurement["sides"][side]["native"],answer["population"]) if not reason else "open"
            if not reason:
                require(grade_now == grade[side]["native"]["status"], "the native receipt does not reproduce its historical grade")
            answer["strict"] = {"stock": grade[side]["stock"], "nativeHistorical": grade[side]["native"],
                                "nativeCurrent": replayed["current"] if replayed else grade_now,
                                "producingRevision": receipt["sourceCommit"], "soundness":"rechecked" if replayed else current,
                                "reason":None if replayed else reason, **({"recheck":replayed} if replayed else {})}
            results[side] = answer
        except (KeyError, ValueError, TypeError, IndexError) as exc:
            results[side] = {"status": "incomplete", "firstOperation": str(exc)}
    return results


def signed_offset(rule, side, checked, original, steps):
    require(checked.get("status") == "full signed-domain conditional string result checked",
            "the signed-domain checker did not issue its original certificate")
    domain = checked["domain"]
    require(checked["caller"] == rule["caller"] and domain == rule["guard"], "caller, literal, width or guard differs")
    require(rule["method"] == "org/apache/commons/lang3/StringUtils.abbreviate(Ljava/lang/String;II)Ljava/lang/String;"
            and rule["method"] in {m["method"] for m in checked["methods"]} and checked["assumptions"] == rule["assumptions"],
            "missing method descriptor or signed-offset assumptions")
    require(checked["classSha256"] == rule["classes"][side]
            and {m["method"]:m["codeSha256"] for m in checked["methods"]} == rule["methods"][side],
            "the checked class or one of its methods changed")
    start = domain["lo"]
    exceptions = 0
    for row in checked["partition"]:
        require(row["from"] == start and row["to"] >= start and row["count"] == row["to"] - start + 1,
                "the signed-offset partition has a gap, overlap or incorrect cardinality")
        if row["value"] != domain["expected"]:
            exceptions += row["count"]
        start = row["to"] + 1
    require(start == domain["hi"] + 1 and domain["count"] == start - domain["lo"]
            and checked["positiveClaimForAllNonpositiveOffsets"] is (exceptions == 0), "incomplete signed-offset conclusion")
    witnesses = original["observations"]
    require({w["offset"] for w in witnesses} == set(rule["witnessOffsets"]) and len(witnesses) == len(rule["witnessOffsets"])
            and all(w["side"] == side and w["asRegistered"] is True and w["callerSha256"] == rule["caller"]["classSha256"]
                    and any(p["from"] <= w["offset"] <= p["to"] and p["value"] == w["returned"] for p in checked["partition"])
                    for w in witnesses), "missing an original JVM boundary witness")
    control = json.loads(steps[f"{side} negated post-call control"]["stdout"])
    require(control["mode"] == "control" and control["asRegistered"] and control["callerSha256"] == rule["caller"]["classSha256"]
            and checked["negatedPostCallControl"]["controlClaimTrue"] is False
            and all(checked["certificateFalsifiers"][k]["accepted"] is False for k in ("wrongOutput", "wrongSourceLiteral")),
            "the independent post-call or literal control failed")
    return {"status":"checked", "property":exceptions == 0, "domain":domain, "exceptions":exceptions,
            "partition":checked["partition"], "control":"original JVM post-call assertion and boundary witnesses",
            "summary":f"{domain['count']:,} offsets checked. {exceptions} differ from the registered return."}


def nested_search(rule, side, checked, original, steps):
    expected_status = ("range overload absent, whole-array preservation rule checked" if side == "parent"
                       else "checked bytecode family rule on landed range overload")
    require(checked.get("seed") is None and checked.get("status") == expected_status,
            "the changed-loop control or a rejected certificate cannot qualify the original method")
    require(checked["classes"] == rule["classes"][side] and checked["methodEvidence"] == rule["methods"][side],
            "the nested-search class, declaration or checked loop differs")
    method = next((m for m in checked["methodEvidence"] if m["method"] == rule["method"]), None)
    require(method and rule["method"] == "com/google/common/primitives/Ints.indexOf:([I[III)I",
            "missing the registered nested-search descriptor")
    require(checked["statement"] == rule["statement"] and checked["domain"] == rule["guard"][side]
            and [checked["condition"], *checked["trusted"]] == rule["assumptions"]
            and checked["frame"] and checked["termination"] and checked["invariants"] and checked["integerCertificates"],
            "missing the earliest-match, frame, termination or signed-bound premise")
    refused = checked["falseCertificates"]
    require(refused["scalarSearch"]["forcedBodyAlsoRejected"] and refused["scalarSearch"]["rejected"]
            and refused["missingLastCandidate"]["rejected"], "the scalar certificate or changed loop was accepted")
    original_run, mutated = [json.loads(steps[f"{rule['variant']} {kind}"]["stdout"]) for kind in ("original","mutant")]
    require(original_run["strong"] is True and mutated["strong"] is False
            and all(r["preserved"] is True and r["weak"] is True and r["driverSha256"] == rule["callerSha256"]
                    for r in (original_run, mutated)) and original_run["loadedClassSha256"] == rule["originalControlClass"]
            and original_run["loadedClassSha256"] != mutated["loadedClassSha256"], "the changed-loop control did not discriminate")
    absent = method["extent"] == "absent from declaration table"
    require(absent == (side == "parent") and (absent or method.get("normalizedCodeSha256")),
            "the selected overload is missing its expected declaration or complete method body")
    return {"status":"checked", "property":not absent, "domain":checked["domain"], "statement":checked["statement"],
            "frame":checked["frame"], "termination":checked["termination"], "control":"changed last candidate and scalar overload",
            "summary":"Range overload absent. The legacy whole-array search satisfies its registered rule." if absent
            else "The ranged overload returns the earliest match, terminates and preserves both arrays on the registered domain."}


def bytecode(root, rule, measurement, receipt):
    source = receipt["sourceCommit"]
    checkers = {Path(pin["path"]).name: digest(sealed(root,pin,source)) for pin in rule["checker"]}
    for path in rule["evaluator"]:
        sealed(root,path,source)
    argv = shlex.split(receipt["job"]["spec"]["steps"][0]["run"])
    executable, *args = rule["entry"]
    require(argv == ["python3",executable,*args] and executable in {r["path"] for r in rule["evaluator"]},
            "the collector did not execute the registered rule evaluator")
    pins = json.loads(sealed(root, rule["originals"], source))
    if "pinKey" in rule:
        pins = pins[rule["pinKey"]]
    require(measurement["status"] == "complete" and all(step["exit"] == 0 and not step["killed"] for step in measurement["steps"]),
            "original checker or control execution stopped")
    steps = {s["step"]: s for s in measurement["steps"]}
    sides = {}
    for side in SIDES:
        try:
            original = measurement["originals"][side]
            checked, pin = original["result"], pins[side]
            archive = checked.get("archive") or checked["jar"]
            require(checked["revision"] == pin["revision"] == rule["revisions"][side] and checked["side"] == side
                    and checked["receipt"] == pins["receipt"], "the rule names a different original revision or setup receipt")
            require(archive.get("sha256") == (pin.get("jarSha256") or pin["sha256"]) and
                    any(r["file"] == pin["jar"] and r["sha256"] == archive["sha256"] for r in original["archives"]),
                    "the original artifact differs from the rule's prepared bytes")
            require(checkers == checked["checker"], "the rule checker or its inputs differ from the producing revision")
            if rule["profile"] == "signed-offset/v1":
                sides[side] = signed_offset(rule, side, checked, original, steps)
            else:
                sides[side] = nested_search(rule, side, checked, original, steps)
            sides[side].update(method=rule["method"], assumptions=rule["assumptions"], archiveSha256=archive["sha256"])
        except (KeyError, ValueError, TypeError, IndexError) as exc:
            sides[side] = {"status":"incomplete", "firstOperation":str(exc)}
    return sides


def challenge(registration, observations):
    """A sensitivity control qualifies the observer at its stated boundary."""
    conditions = registration["alternatives"]
    require(len(conditions) == len(set(conditions)) == 2 and set(conditions) == set(observations),
            "both registered alternative implementations need observations")
    rows = [observations[k] for k in conditions]
    weak, discriminating, control = (registration[k] for k in ("weak","distinguishing","controlField"))
    require(len({weak,discriminating,control}) == 3 and all(k in r for r in rows for k in (weak,discriminating,control)),
            "missing the weak observation, distinguishing observation or independent control")
    require(rows[0][weak] == rows[1][weak] and rows[0][control] == rows[1][control] == registration["expectedControl"]
            and rows[0][discriminating] != rows[1][discriminating],
            "observer did not distinguish the alternatives with its independent control intact")
    return {"status":"distinguished", "boundary":"synthetic observer control","observations":observations,
            "remainingQuestion":registration["remainingQuestion"]}


def public_launch(root, rule, measurement, receipt):
    from project_call_path import preflight
    request = json.loads(sealed(root,rule["launch"],receipt["sourceCommit"]))
    pins = rule["revisions"]
    require(request["revisions"] == pins and measurement["registrationSha256"] == rule["launch"]["sha256"],
            "the measured launch belongs to another registration")
    results = {}
    if request["schema"] == "project-call-registration/v1":
        for name, sha in request["inputs"].items():
            sealed(root,{"path":name,"sha256":sha},receipt["sourceCommit"])
        original = load(within(root, request["asset"])/"comparison.json")
        histories = {q["id"]:q for q in original["questions"]}
        require(measurement["revisions"] == pins and measurement["jdk"] == request["jdk"], "the direct parser JDK or pins differ")
        for side in SIDES:
            seen = measurement["sides"].get(side,{})
            require(set(seen) == set(request["questions"]), f"{side}: missing a direct call or closed-template control")
            for ident,row in seen.items():
                pins_by_class = request["classes"][side]
                require(set(row["bindings"]) == set(pins_by_class) and
                        all(info["sha256"] == pins_by_class[name] for name,info in row["bindings"].items()),
                        f"{side} {ident}: the caller or loaded provider changed")
                require(row["outcome"] == histories[ident]["expected"][side], f"{side} {ident}: the public observation differed")
            require("org.jsoup.Jsoup did not load" in seen[request["primary"]]["wrongProvider"], "missing rejected facade control")
            results[side] = {"status":"complete","property":True,"control":request["control"],"observed":seen,
                             "registered":histories[request["primary"]]["expected"][side],
                             "summary":seen[request["primary"]]["outcome"]["return"],"callerStarted":True,"admitted":True}
        return results
    gate = preflight(root,request,{"before":pins["parent"],"after":pins["fix"]})
    require(measurement["admission"] == gate and measurement["callerStarted"] is True,
            "the actual launch did not match the registered admission")
    fields, controls = request["fields"], request["controls"]
    require(fields and controls and len(set(fields+controls)) == len(fields)+len(controls),
            "register nonempty distinct public observations and independent controls")
    for side in SIDES:
        data = measurement["sides"].get(side,{})
        require(data.get("revision") == pins[side] and data["deployment"] == request["deployments"][side]
                and data["callerClasses"] == request["callerClasses"], f"{side}: missing side or changed deployment")
        expected = {c:(p["sha256"], request["deployments"][side][p["index"]]["file"])
                    for c,p in request["providers"][side].items()}
        cls = request["class"]
        expected[cls] = (request["callerClasses"][cls.replace(".","/")+".class"], "caller")
        require(set(data["bindings"]) == set(expected) and all(row["sha256"] == expected[c][0]
                and row["provider"] in (expected[c][1], request["providers"][side].get(c,{}).get("archive"))
                for c,row in data["bindings"].items()), f"{side}: original class or caller binding mismatch")
        actual, registered = data["fields"],request["predictions"][side]
        require(all(k in registered and k in actual for k in fields+controls), f"{side}: missing required observation")
        require(all(actual[k] == registered[k] for k in controls), f"{side}: independent control differed")
        results[side] = {"status":"complete","property":all(actual[k] == registered[k] for k in fields),
                         "control":{k:actual[k] for k in controls},"observed":{k:actual[k] for k in fields},
                         "registered":{k:registered[k] for k in fields},
                         "summary":" · ".join(f"{k} = {actual[k]}" for k in fields),"callerStarted":True,
                         "admitted":True,"roles":gate["roles"],"bindings":data["bindings"]}
    return results


def persistence(root, rule, measurement, receipt):
    spec = json.loads(sealed(root, rule["task"], receipt["sourceCommit"]))
    require(spec["sourceSha256"] == digest(sealed(root,rule["driver"],receipt["sourceCommit"]))
            == measurement["sourceSha256"] and measurement["registrationSha256"] == rule["task"]["sha256"]
            and measurement["callerClasses"] == rule["callerClasses"], "the deployed persistence observer differs")
    answers = {}
    for side in SIDES:
        run = measurement["sides"][side]
        require(run["revision"] == rule["revisions"][side] and digest(json.dumps(run["orderedArchives"],sort_keys=True).encode())
                == rule["deployments"][side], "the original store deployment differs")
        write, read, order = run["calls"]
        require(all(c["exit"] == 0 and not c["killed"] for c in run["calls"])
                and write["argv"][-2] == "write" and read["argv"][-2] == "read" and write["argv"][-1] == read["argv"][-1]
                and order["argv"][-1] == "order", "the independent writer and reader did not run on the same store")
        require(rule["readback"] in read["stdout"].splitlines() and rule["orderControl"] in order["stdout"].splitlines(),
                "missing the fresh-JVM final value, sentinel or discriminating synthetic trace")
        answers[side] = {"status":"complete", "property":True, "control":rule["sentinel"],
                         "summary":rule["readback"],"syntheticOrder":rule["orderControl"]}
    return answers


def attach(root, pair, review, view):
    directory = root / folder(pair)
    plan = load(directory / "plan.json")
    bindings = plan.get("firstEvidence")
    if not bindings:
        return
    require(bindings["version"] == VERSION, "unknown first-evidence qualifier version")
    version = bindings.get("implementationSha256", IMPLEMENTATION)
    if version != IMPLEMENTATION:
        from pinned_first_evidence import replay
        return replay(version, root, pair, plan, review, view)
    results = []
    questions = {q["id"]: q for q in review["qualifiedQuestions"]}
    claims = {c["id"]: c for c in review["claims"]}
    for rule in bindings["rules"]:
        ident = rule["claim"]
        require(ident in questions and questions[ident]["statement"] == rule["scope"] and questions[ident]["control"] == rule["control"] and
                rule["control"] in claims and rule["revisions"] == review["revisions"],
                "the qualifier requires the registered claim, its control and both original revisions")
        output = {"claim":ident,"profile":rule["profile"],"scope":rule["scope"],"remaining":rule["remaining"],
                  "control":rule["control"],"challenge":rule["challenge"]}
        results.append(output)
        try:
            read, measured = collector(root, rule["collector"], view)
            profile = {"finite-selector/v1":finite, "signed-offset/v1":bytecode, "nested-search/v1":bytecode,
                       "bound-call/v1":public_launch, "clean-reopen/v1":persistence}[rule["profile"]]
            sides = profile(root, rule, measured, read.receipt, **({"view":view} if profile is finite else {}))
            link = os.path.relpath(root / read.directory / "result.json",directory)
            output.update(job=read.receipt["id"], collector=link, receiptSha256=digest(read.raw),
                          source=read.receipt["sourceCommit"], sides=sides)
            if Path(rule["collector"]["output"]).is_relative_to(folder(pair)/"runs"/output["job"]):
                local = directory/"runs"/output["job"]
                local.mkdir(parents=True,exist_ok=True)
                (local/"collector.json").write_bytes(read.raw)
                name = Path(rule["collector"]["output"]).name
                (local/name).write_bytes(read.output(rule["collector"]["output"]))
                output["collector"] = link = (local/"collector.json").relative_to(directory).as_posix()
                output["measurement"] = (local/name).relative_to(directory).as_posix()
            if not any(a.get("job") == output["job"] for a in review["attempts"]):
                review["attempts"].append({"job":output["job"],"state":"collected","status":read.receipt["status"],
                                           "sourceCommit":output["source"],"receiptSha256":output["receiptSha256"],
                                           "collector":link,"wallSeconds":read.receipt.get("wallSeconds"),"reusedObservation":True})
            questions[ident]["expected"] = dict(questions[ident].get("expected") or {})
            for side, record in sides.items():
                if record["status"] not in ("complete","checked"):
                    continue
                result = "matched" if record["property"] is rule["prediction"][side] else "unexpected difference"
                summary = record.get("summary")
                if not summary:
                    failed = [v["selector"] for v in record["population"] if not v["property"]]
                    summary = f"All {record['count']} registered selectors were observed. " + (
                        "The property was false at " + ", ".join(failed) + "." if failed else "The property held at each selector.")
                claims[ident]["sides"][side] = {"kind":rule["profile"],"conclusion":result,"receipt":link,
                                                "qualificationSummary":summary,"property":record["property"]}
                questions[ident]["sides"][side] = {"outcome":result,"receipt":link, "observed":record.get("observed",record["property"])}
                questions[ident]["expected"][side] = record.get("registered",rule["prediction"][side])
                control = rule["control"]
                if record.get("control"):
                    claims[control]["sides"][side] = {"kind":"original observation control","conclusion":"matched","receipt":link}
                    questions[control]["sides"][side] = {"outcome":"matched","receipt":link}
            complete = all(sides[s]["status"] in ("complete","checked") for s in SIDES)
            expected = questions[ident]["expected"]
            if set(expected) == set(SIDES):
                questions[ident]["expectedRelation"] = "predicted preservation" if expected["parent"] == expected["fix"] else "predicted difference"
            if not complete:
                output["firstOperation"] = next(r["firstOperation"] for r in sides.values() if "firstOperation" in r)
            elif rule["remaining"].get("schedules") or rule["remaining"].get("symbolicInputs"):
                output["firstOperation"] = "The selector dimension is complete. Additional registered inputs or schedules remain open."
            else:
                questions[ident].update(evidenceClass=rule["profile"], verdict="established" if
                    all(sides[s]["property"] is v for s,v in rule["prediction"].items()) and set(rule["prediction"]) == set(SIDES)
                    else "refuted", firstOperation=None)
            if all(sides[s].get("control") for s in SIDES):
                questions[rule["control"]].update(verdict="established", evidenceClass="original observation control", firstOperation=None)
        except (Problem, KeyError, ValueError, TypeError, OSError, IndexError) as exc:
            output["firstOperation"] = str(exc)
        if stop := output.get("firstOperation"):
            questions[ident].update(verdict="open", firstOperation=stop)
    review["firstEvidence"] = {"version":VERSION,"implementationSha256":IMPLEMENTATION,"results":results}
    if registered := plan.get("observerChallenge"):
        from receipt_observers import contrast
        try:
            evaluated = challenge(registered, contrast(registered))
        except (ValueError, KeyError, TypeError) as exc:
            evaluated = {"status":"open","firstOperation":str(exc)}
        review["firstEvidence"]["observerChallenge"] = {**registered, **evaluated}
    review["state"] = "reported"
    review["primaryOutcome"] = primary_outcome(review["qualifiedQuestions"], covered="covered")
    review["evidenceClasses"] = dict(Counter(q["evidenceClass"] for q in review["qualifiedQuestions"]))
    review["metrics"]["sideConclusions"] = dict(Counter(s["kind"] for c in claims.values() for s in c["sides"].values()))


def render(evidence):
    if not evidence:
        return []
    lines = ["## Receipt qualification", "", f"Qualifier `{evidence['version']}`.", ""]
    if observer := evidence.get("observerChallenge"):
        lines += [f"**Observer sensitivity — {observer['status']}.** {observer['alternative']}", "",
                  f"Public discriminator — {observer['observation']}. Independent control — {observer['independentControl']}.", "",
                  f"Original implementation question — {observer['remainingQuestion']}", ""]
    for row in evidence["results"]:
        lines += [f"**{row['claim']}** · {row['scope']}", "", row["challenge"], ""]
        for side, value in row.get("sides", {}).items():
            answer = value.get("summary") or value.get("firstOperation")
            if value.get("status") == "complete" and "population" in value:
                failed = [r["selector"] for r in value["population"] if not r["property"]]
                answer = f"All {value['count']} selectors observed. " + ("Property false at " + ", ".join(failed) + "." if failed else "Property held for every selector.")
                grades = value["strict"]
                answer += f" Packaged checker grade `{grades['stock']['status']}`. Native checker grade `{grades['nativeCurrent']}`."
            lines.append(f"- {side.capitalize()} — {answer}")
        if stop := row.get("firstOperation"):
            lines += ["", f"Open obligation — {stop}"]
        limits = [str(fact) for values in row["remaining"].values() for fact in values]
        if limits:
            lines += ["", "Remaining scope — " + " ".join(limits)]
        if row["profile"] == "finite-selector/v1" and not row.get("firstOperation"):
            lines += ["", "Every registered selector was observed on this deployment. Further checker time would address a stronger question about other inputs, environments or schedules."]
        if row.get("collector"):
            lines += ["", f"[Collector for {row['job']}]({row['collector']})"]
        lines.append("")
    return lines


QUALIFIER = Qualifier("firstEvidence", attach, render)
