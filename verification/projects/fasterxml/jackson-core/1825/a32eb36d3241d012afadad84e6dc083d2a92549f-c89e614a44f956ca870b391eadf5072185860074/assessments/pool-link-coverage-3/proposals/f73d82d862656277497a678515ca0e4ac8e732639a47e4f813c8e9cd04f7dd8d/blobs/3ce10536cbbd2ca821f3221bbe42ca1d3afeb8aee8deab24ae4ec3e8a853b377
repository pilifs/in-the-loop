"""Qualify a bounded TLC exploration independently of claims about the implementation."""
import json
import re
import sys
from pathlib import Path

import project_pr
from project_evidence import JobOutput, digest, load, within
import immutable

LIBRARY = Path(__file__).resolve().parents[2] / "lib/python"
sys.path.insert(0, str(LIBRARY))
import slot_permission


def configuration(req, config_text):
    """The profile explores the entire finite safety graph with the listed invariants."""
    module, config = req["module"], req["config"]
    if any(Path(n).name != n for n in (module, config)) or not module.endswith(".tla") or not config.endswith(".cfg"):
        raise project_pr.Problem("name the two case-owned model files")
    tokens = config_text.split()
    if (tokens != ["SPECIFICATION", "Spec", "CHECK_DEADLOCK", "FALSE", "INVARIANTS", *req["invariants"]]
            or not req["invariants"] or len(set(req["invariants"])) != len(req["invariants"])):
        raise project_pr.Problem("the TLC configuration differs from the registered finite safety check")
    if "successorCover" in req:
        if req["successorCover"] != slot_permission.PROFILE:
            raise project_pr.Problem("unknown protocol successor cover")
        for name in ("slot_permission.py", "proof_coverage.py"):
            if req.get("inputs", {}).get("lib/python/" + name) != digest((LIBRARY / name).read_bytes()):
                raise project_pr.Problem(f"the registered successor checker differs: {name}")
    return ["-workers", "1", "-fp", "0", "-metadir", "metadata", "-dump", "reachable.txt", "-config", config, module]


def scalar_states(dump):
    """TLC's text dump of states with boolean, integer and string variables."""
    states = []
    for line in dump.splitlines():
        if not line.strip():
            continue
        header = re.fullmatch(r"State (\d+):", line.strip())
        if header and int(header[1]) == len(states) + 1:
            states.append({})
            continue
        field = re.fullmatch(r'\s*/\\ (\w+) = (TRUE|FALSE|-?\d+|"(?:[^"\\]|\\.)*")\s*', line)
        if not field or not states or field[1] in states[-1]:
            raise project_pr.Problem("TLC state dump lacks a complete, uniquely numbered scalar state")
        value = {"TRUE": "true", "FALSE": "false"}.get(field[2], field[2])
        states[-1][field[1]] = json.loads(value)
    if (not states or not states[0] or any(s.keys() != states[0].keys() for s in states)
            or len({json.dumps(s, sort_keys=True) for s in states}) != len(states)):
        raise project_pr.Problem("the dumped states are empty, duplicated or have different variable sets")
    return states


def matches(state, fields):
    return all(key in state and type(state[key]) is type(value) and state[key] == value for key, value in fields.items())


def exploration(spec, output, dump, code):
    import build
    violated = re.search(r"^Error: Invariant (\w+) is violated", output, re.M)
    trace = re.findall(r"^State \d+: <[^\n]+>", output, re.M)
    execution, verdict = build.tlc_conclusion(code, output, None, "Model checking completed. No error has been found." in output, violated, trace)
    if verdict == "violation" and violated and violated[1] in spec["invariants"]:
        if "successorCover" in spec:
            raise project_pr.Problem("TLC found a violation before completing the registered successor cover")
        return {"status": "refuted", "violated": violated[1], "traceStates": len(trace)}
    if verdict != "verified" or code != 0:
        raise project_pr.Problem(execution.get("reason") or "TLC did not complete the registered safety check")
    count = re.search(r"([\d,]+) states generated, ([\d,]+) distinct states found, ([\d,]+) states left on queue", output)
    if not count:
        raise project_pr.Problem("TLC did not report a complete breadth-first exploration")
    generated, distinct, remaining = [int(v.replace(",", "")) for v in count.groups()]
    states = scalar_states(dump)
    if remaining != 0 or not 0 < distinct <= generated or len(states) != distinct:
        raise project_pr.Problem("the dumped state count differs from the completed TLC queue")
    observations = {}
    for probe in spec["stateChecks"]:
        population = [state for state in states if matches(state, probe["where"])]
        if (not probe["where"] or not probe["expect"] or probe["id"] in observations
                or not population or not all(matches(state, probe["expect"]) for state in population)):
            raise project_pr.Problem("the registered state observation is missing or contradicted: " + probe["id"])
        observations[probe["id"]] = {"matchingStates": len(population), "values": {k: population[0][k] for k in probe["expect"]}}
    result = {"status": "established", "generated": generated, "distinct": distinct, "remaining": remaining,
              "stateChecks": observations, "invariants": spec["invariants"]}
    if "successorCover" in spec:
        if spec["successorCover"] != slot_permission.PROFILE:
            raise project_pr.Problem("unknown protocol successor cover")
        try:
            result["successorCover"] = slot_permission.check(states)
        except ValueError as exc:
            raise project_pr.Problem(str(exc)) from exc
    return result


def original_readbacks(root, directory, req, check, source, view):
    """Compare a registered scalar in a reachable state with a named field of a prior public return."""
    from project_assessment import original_bytes
    from project_observations import attach_registration
    import os
    import project_routing
    ref = req["ordinaryControls"]
    mapping = directory / "model-readbacks.json"
    raw = mapping.read_bytes()
    record = json.loads(raw)
    if (record.get("schema") != "project-model-readbacks/v1" or not record.get("readbacks")
            or raw != original_bytes(root, source.receipt["sourceCommit"], mapping.relative_to(root))
            or record.get("protocolSha256") != digest((directory / "protocol-question.json").read_bytes())
            or [{k: row[k] for k in ("stateCheck", "question", "readback")} for row in record["readbacks"]] != ref["readbacks"]):
        raise project_pr.Problem("the registered mapping of model states to JVM observations differs")
    earlier = directory.parents[1] / "assessments" / project_pr.assessment_key(ref["assessment"])
    pair = load(earlier / "comparison.json")
    if (earlier != root / project_pr.folder(pair) or pair["url"] != req["url"]
            or req["revisions"] != {"parent": pair["before"], "fix": pair["after"]}):
        raise project_pr.Problem("the original JVM control belongs to another comparison")
    context = {"revisions": req["revisions"], "routing": project_routing.checked(earlier, pair), "reuse": load(earlier / "plan.json")["reuse"]}
    caller = earlier / "callers" / project_pr.assessment_key(ref["caller"])
    group = attach_registration(root, pair, context, view, caller)
    questions = {q["id"]: q for q in group["questions"]} if group else {}
    receipt = within(earlier, ref["receipt"])
    answer = {"status": "open", "scope": record["projection"], "registration": mapping.name, "readbacks": []}
    if not receipt.is_file() or receipt.parent.name != ref["job"] or digest(receipt.read_bytes()) != ref["sha256"]:
        return {**answer, "firstOperation": "recover the original two-revision JVM receipt"}
    answer["receipt"] = os.path.relpath(receipt, directory)
    for row in record["readbacks"]:
        q = questions.get(row["question"], {})
        if q.get("verdict") != "established" or q.get("receipt") != ref["receipt"]:
            return {**answer, "firstOperation": "qualify the original JVM observation " + row["question"]}
        value = check["stateChecks"][row["stateCheck"]]["values"][row["variable"]]
        if type(value) is not int:
            raise project_pr.Problem("the registered original snapshot projection needs an integer model field")
        expected = row["prefix"] + str(value)
        observed = {}
        for side in ("parent", "fix"):
            segments = q["observed"][side].get("return", "").split("|")
            fields = [v for k, eq, v in (s.partition("=") for s in segments) if eq and k == row["readback"]]
            if len(fields) != 1:
                return {**answer, "firstOperation": f"resolve {side} JVM readback {row['question']}/{row['readback']}"}
            observed[side] = fields[0]
        answer["readbacks"].append({"stateCheck": row["stateCheck"], "variable": row["variable"], "modelValue": value,
                                    "question": q["id"], "readback": row["readback"], "observed": observed})
        if any(v != expected for v in observed.values()):
            return {**answer, "status": "mismatch", "firstOperation": "compare the original readback at " + row["stateCheck"]}
    return {**answer, "status": "matched"}


def attach(root, pair, review, view):
    from project_assessment import original_bytes
    directory = root / project_pr.folder(pair)
    registration = directory / "protocol-question.json"
    if not registration.is_file():
        return
    req = load(registration)
    parents = req["parentQuestions"]
    bindings = {q["id"]: q.get("subjectId") for q in load(directory / "plan.json")["claims"]}
    if (req.get("schema") != "project-protocol-question/v1" or req.get("method") != "bounded protocol model"
            or any(req[k] != pair[k] for k in ("url", "assessment", "routingSha256")) or req["revisions"] != review["revisions"]
            or not parents or any(bindings.get(p) != req["subjectId"] for p in parents) or req["implementationSides"] != []
            or not all(req.get(k) for k in ("domain", "statement", "control", "falsifier", "invariants", "stateChecks"))):
        raise project_pr.Problem("the model must bind its original questions, assumptions and model-only scope")
    seal = digest(registration.read_bytes())
    check = {k: req[k] for k in ("id", "subjectId", "method", "parentQuestions", "domain", "statement", "control",
                                  "falsifier", "limitation", "implementationSides")}
    check.update(registration=registration.name, registrationSha256=seal, status="open", attempts=[])
    review["protocolModel"] = check
    batch = within(root / "verification/batches", req["batch"] + ".json")
    if not batch.is_file():
        check["firstOperation"] = "awaiting submission of the registered model"
        return
    selection = load(batch)["rows"][req["row"]]
    review["metrics"]["proofAdmissions"] += 1
    review["metrics"]["protocolModelAdmissions"] = 1
    jobs = {j["id"]: j for j in view["jobs"]}
    for job in dict.fromkeys(h["job"] for h in selection["history"]):
        entry = jobs.get(job, {})
        result = entry.get("result") or {}
        attempt = {"job": job, "state": entry.get("state", "unknown")}
        check["attempts"].append(attempt)
        if not result or result.get("where") in ("staged", "staged-elsewhere"):
            if job != selection["current"] and not result:
                attempt["supersededRegistration"] = True
                attempt["firstBlocker"] = "earlier registration has no collected attempt"
            else:
                attempt["firstBlocker"] = "awaiting the committed model-checker receipt"
            continue
        source = JobOutput(root, job, result)
        record = source.receipt
        spec = record["job"]["spec"]
        if (spec["case"] != pair["entry"] or spec["batch"]["id"] != req["batch"] or spec["batch"]["row"] != req["row"]):
            raise project_pr.Problem("the model receipt belongs to another comparison or batch")
        attempt.update(status=record["status"], sourceCommit=record["sourceCommit"], receiptSha256=digest(source.raw),
                       wallSeconds=record.get("usage", {}).get("wallSeconds"))
        # An assembly worker may publish only beneath its job-owned runs directory.
        # Select by the collector's sealed output names so a local copy cannot qualify a run.
        candidates = (directory / "model-runs" / job, directory / "runs" / job / "protocol")
        completed = [path for path in candidates if (path / "result.json").relative_to(root).as_posix() in source.outputs]
        if len(completed) > 1:
            raise project_pr.Problem("the model job collected two execution records")
        out = completed[0] if completed else candidates[0]
        prefix = out.relative_to(root).as_posix() + "/"
        for name in source.outputs:
            if name.startswith(prefix):
                immutable.publish(within(out, name[len(prefix):]), source.output(name))
        summary = out / "result.json"
        if summary.relative_to(root).as_posix() not in source.outputs:
            attempt["firstBlocker"] = (record.get("attention") or ["collect the model execution record"])[0]
            if any("ValueError: the submitted protocol question changed" in step.get("tail", []) for step in record["steps"]):
                attempt["firstBlocker"] = "The submitted registration digest differed from the job source before TLC started."
            saved = out / "collector-receipt.json"
            immutable.publish(saved, source.raw)
            attempt["receipt"] = saved.relative_to(directory).as_posix()
            continue
        data = load(summary)
        attempt["receipt"] = summary.relative_to(directory).as_posix()
        if digest(original_bytes(root, record["sourceCommit"], registration.relative_to(root))) != seal:
            attempt["previousRegistration"] = True
            attempt["firstBlocker"] = data.get("firstOperation") or "the job ran a previous model registration"
            continue
        if (data.get("registrationSha256") != seal or data.get("job") != job or data.get("url") != pair["url"]
                or data.get("assessment") != pair["assessment"]):
            raise project_pr.Problem("the model output omits its frozen question or generation")
        if record["status"] != "passed" or record.get("fulfillment", {}).get("state") != "fulfilled":
            attempt["firstBlocker"] = data.get("firstOperation") or "the model job did not fulfill its outputs"
            continue
        for name, sha in req["inputs"].items():
            if digest(original_bytes(root, record["sourceCommit"], within(root, name).relative_to(root))) != sha:
                raise project_pr.Problem("the original model, configuration or worker differs from registration")
        config = original_bytes(root, record["sourceCommit"], (directory / req["config"]).relative_to(root))
        if (data["toolSha256"] != req["toolSha256"] or data["jdkReleaseSha256"] != req["jdkReleaseSha256"]
                or data["arguments"] != req["arguments"] or data["arguments"] != configuration(req, config.decode())
                or any(str((directory / req[k]).relative_to(root)) not in req["inputs"] for k in ("module", "config"))):
            raise project_pr.Problem("the TLC executable, JDK or exhaustive command differs from registration")
        output, dump = (source.output(prefix + name).decode() for name in ("tlc-output.txt", "states.txt"))
        actual = exploration(req, output, dump, data["exitCode"])
        if actual != data["exploration"]:
            raise project_pr.Problem("the model conclusion differs from the sealed TLC output and state dump")
        if job == selection["current"]:
            check.update(**actual, receipt=attempt["receipt"], job=job, output=str((out / "tlc-output.txt").relative_to(directory)),
                         states=str((out / "states.txt").relative_to(directory)))
            if actual["status"] == "established" and req.get("ordinaryControls"):
                check["originalReadbacks"] = original_readbacks(root, directory, req, check, source, view)
    current = next((a for a in check["attempts"] if a["job"] == selection["current"]), {})
    review["metrics"]["protocolModelAttempts"] = sum("status" in a for a in check["attempts"])
    if current.get("firstBlocker"):
        check["firstOperation"] = current["firstBlocker"]
