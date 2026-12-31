"""Qualify a narrower strict target whose original initializer was recorded on the observation JVM."""
import re

import project_pr
from assessment_evidence import original_bytes
from project_evidence import digest, load, original_jars, within
import immutable


def require(condition, reason):
    if not condition:
        raise project_pr.Problem("startup-conditioned target: " + reason)


def records_state(stated, initializer, class_sha, state_sha):
    if not all(isinstance(d, str) and re.fullmatch("[0-9a-f]{64}", d) for d in (class_sha, state_sha)):
        return False
    captures = [a for a in stated.get("assumptions", []) if (a.get("id") or "").startswith("observed-initializer:")]
    return (len(captures) == 1 and captures[0].get("basis") == "engine" and captures[0].get("kind") == "library"
            and captures[0]["id"] == f"observed-initializer:{initializer}:{class_sha}:{state_sha}")


def retain(directory, root, source, job):
    out = directory / "inspections" / job
    prefix = out.relative_to(root).as_posix() + "/"
    for name in source.outputs:
        if name.startswith(prefix):
            immutable.publish(within(out, name[len(prefix):]), source.output(name))
    return out


def qualify(root, directory, spec, data, source, review):
    import example_build as build
    import result_format
    from targets import workflow
    side, = spec["sides"]
    require(side in ("parent", "fix") and data.get("jdkReleaseSha256") == spec["jdkReleaseSha256"],
            "the selected revision or observation JDK differs")
    original = within(root, review["reuse"]["case"])
    handoff = load(original / "handoff.json")
    anchor = load(original / "caller-target.json")
    previous = within(original, spec["priorTarget"])
    parent = next((q for q in review["claims"] if q["id"] == anchor["claim"]), {})
    require(anchor["claim"] in spec["parentQuestions"] and side in parent.get("formal", {})
            and (directory / parent["formal"][side]["receipt"]).resolve() == previous.resolve()
            and digest(previous.read_bytes()) == spec["priorTargetSha256"]
            and load(previous)["conclusion"]["status"] == "unresolved", "the original strict stop is missing")
    for name, sha in spec["inputs"].items():
        require(digest(original_bytes(root, source.receipt["sourceCommit"], within(root, name).relative_to(root))) == sha,
                "the worker or original registration changed at its source revision")
    out = retain(directory, root, source, data["job"])
    capture = out / "capture.json"
    require(capture.relative_to(root).as_posix() in source.outputs and digest(capture.read_bytes()) == data["captureSha256"],
            "the first capture is missing from the collector receipt")
    first = data.get("firstOperation") or {}
    projection = {"priorReceipt": parent["formal"][side]["receipt"], "capture": str(capture.relative_to(directory)),
                  "subject": parent["subject"]}
    if data["status"] == "open" and first and not data.get("targetReceipt"):
        return {**projection, "status": "open", "firstOperation": {side: first}}
    target = within(out, data["targetReceipt"])
    require(target.relative_to(root).as_posix() in source.outputs, "the target receipt was not collected")
    result = load(target)
    attempt_id = result["conclusion"]["attempt"]
    bundle = target.parent
    require(target.name == "result.json" and bundle == out/"target"/attempt_id, "the receipt belongs to a different target attempt")
    attempt_file = out/"target/executions"/attempt_id/"attempt.json"
    required = [bundle/"plan.json", bundle/"records/execution.json", bundle/"records/verifier.stdout", attempt_file]
    require(all(p.relative_to(root).as_posix() in source.outputs for p in required)
            and all(p.relative_to(root).as_posix() in source.outputs for p in bundle.rglob("*") if p.is_file()),
            "a target record is missing from the collector inventory")
    try:
        build.check_result(bundle, result_format.view(result))
    except SystemExit as error:
        raise project_pr.Problem("invalid startup target bundle: " + str(error)) from None
    attempt = load(attempt_file)
    frozen = load(bundle/"plan.json")
    require(attempt["job"] == data["job"] and attempt["task"] == anchor["tasks"][side] == spec["targetTask"]
            and frozen["key"] == workflow.canonical_digest(frozen["inputs"]), "the target key, task or job changed")
    base = load(previous.parent/"plan.json")["inputs"]
    inputs = frozen["inputs"]
    derived = {"key", "sha256", "observedInitializers"}
    require(inputs["example"] == result["claim"]["example"] == load(directory/"comparison.json")["entry"]
            and inputs["task"] == base["task"] and inputs["revisions"] == [side] and inputs["target"] == base["target"]
            and {k:v for k,v in inputs["claim"].items() if k not in derived}
            == {k:v for k,v in base["claim"].items() if k not in derived},
            "the bound target or the original statement, inputs or oracle changed")
    name = spec["initializer"]
    state = data.get("stateSha256", "")
    require(re.fullmatch("[0-9a-f]{64}", state) and inputs["claim"].get("observedInitializers") == {name: state},
            "the registered target must bind the first initializer state")
    artifact = spec["artifacts"][side]["sha256"]
    task = next(t for t in handoff["tasks"] if t["receiptKey"] == spec["readiness"])
    jar = next(j for j in original_jars(handoff, task)[side] if j["sha256"] == artifact)
    member = name.replace(".", "/") + ".class"
    hashes = {inventory[member] for inventory in (jar.get("changedClasses"), jar.get("members"))
              if inventory and member in inventory}
    require(hashes == {data["classSha256"]}, "the initializer definition lacks a matching original JAR member digest")
    capture_outcomes = load(capture)["outcomes"]
    require(len(capture_outcomes) == 1 and records_state(capture_outcomes[0]["stated"], name, data["classSha256"], state),
            "the first JVM and checker did not bind the original class and captured state")
    records = load(bundle/"records/execution.json")["records"]
    control, = [r for r in records if r["kind"] == "jvm-control" and r["status"] == "exited" and r["exitCode"] == 0]
    checker, = [r["identities"] for r in records if r["kind"] == "verifier" and r["status"] == "exited"]
    ci = control["identities"]
    require(ci["executionId"] == checker["executionId"] == attempt_id and checker["engine"] == "native"
            and checker["gaps"] == "strict" and checker["bounds"] == anchor["bounds"]
            and checker["checkedEntry"] == base["target"] and checker["timeout"] == anchor["seconds"],
            "the engine, strict gap policy, bounds or original entry differs")
    release = next(e for e in load(within(root, spec["originalLock"]))["entries"] if e["id"] == handoff["jdk"]["id"])["release"]
    for execution in (ci, checker):
        require(all(execution["jdkRelease"].get(k) == v for k,v in release.items()), "control or verifier used a different JDK")
    expected_order = [("original", data["callerJarSha256"]), ("dependency", artifact)]
    require([(p["role"], p["sha256"]) for p in checker["classpath"][side]] == expected_order
            and ci["classpath"][0]["role"] == "driver"
            and [(p["role"], p["sha256"]) for p in ci["classpath"][1:]] == expected_order, "control or verifier used different inputs")
    owner = base["target"].partition("#")[0]
    require(data["callerClasses"] == anchor["previousReceipts"][side]["callerClasses"]
            and checker["entryBindings"][side]["classSha256"] == data["callerClasses"][owner.replace(".", "/")+".class"],
            "the verifier did not check the original compiled caller")
    prior_control, = [r for r in load(previous.parent/"records/execution.json")["records"] if r["kind"] == "jvm-control"]
    readings = control["observations"]
    require(bool(readings) and ci["inputs"]["oracleSha256"] == prior_control["identities"]["inputs"]["oracleSha256"]
            and [{k:v for k,v in r.items() if k != "origins"} for r in readings]
            == [{k:v for k,v in r.items() if k != "origins"} for r in prior_control["observations"]]
            and all(r["origins"] == {owner: data["callerJarSha256"], name: artifact} for r in readings),
            "the independent original-JVM readbacks, providers or oracle changed")
    projection.update(targetReceipt=str(target.relative_to(directory)), initializer=name, stateSha256=state,
                      classSha256=data["classSha256"], originalJvmControls=len(readings), jdk=release["JAVA_RUNTIME_VERSION"])
    matched = {q["id"]: q for group in review.get("linkedCallers", []) for q in group["questions"]}
    observation = spec["observedCall"]
    require(within(directory, observation["receipt"]).parent.name == observation["job"]
            and observation["job"] in {n.get("job") for n in source.receipt["job"]["spec"].get("needs", [])},
            "the registered public lookup job is not the target's prerequisite")
    for ident in (observation["id"], observation["control"]):
        q = matched.get(ident, {})
        if (q.get("verdict") != "established" or q.get("receipt") != observation["receipt"]
                or digest(within(directory, q["receipt"]).read_bytes()) != observation["sha256"]):
            return {**projection, "status": "open", "firstOperation": {side: {"check original reflective lookup": ident}}}
    if data["status"] == "open" and first:
        return {**projection, "status": "open", "firstOperation": {side: first}}
    outcomes = load(bundle/"records/verifier.stdout")
    require(len(outcomes) == 1, "the verifier did not report exactly one property")
    outcome = outcomes[0]
    stated = outcome.get("stated") or {}
    require(outcome.get("verdict") == "verified" and stated.get("gap_mode") == "strict"
            and outcome.get("target") == capture_outcomes[0]["target"]
            and all(outcome.get(k) == base["claim"][k] for k in ("assume", "assert"))
            and (stated.get("bounds") or {}).get("complete") is True
            and (stated.get("vacuity") or {}).get("status") == "non-vacuous"
            and records_state(stated, name, data["classSha256"], state),
            "the verifier did not establish the complete original predicate under the captured state")
    require(data["status"] == result["conclusion"]["status"] == "established" and result["conclusion"]["vacuous"] is False
            and records_state(result["evidence"]["stated"], name, data["classSha256"], state),
            "the second check did not establish the same predicate with the same observed state")
    return {**projection, "status": "established"}
