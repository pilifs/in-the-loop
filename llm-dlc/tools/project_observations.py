"""Qualify supplemental evidence on a reopened comparison and retain each failed attempt."""
import json
import re

import project_pr
from project_evidence import JobOutput, digest, load, within
from project_environment import qualify


def linked_questions(comparison, pair, plan, routing):
    """Bind each new finite question to its subject, wider obligation and independent history."""
    sides = {"parent", "fix"}
    if (comparison.get("schema") != "public-comparison/v1" or comparison.get("source") != pair["url"]
            or comparison.get("revisions") != {"parent": pair["before"], "fix": pair["after"]}):
        raise project_pr.Problem("the linked public comparison must use the assessment's URL and original pins")
    prior = {q["id"]: q.get("subjectId") for q in plan["claims"]}
    subjects = {s["id"]: s for s in routing["rows"]}
    rows = comparison["questions"]
    by_id = {q["id"]: q for q in rows}
    if (len(by_id) != len(rows) or prior.keys() & by_id.keys()
            or {q.get("role") for q in rows} != {"Narrower obligation", "Control"}):
        raise project_pr.Problem("register new question IDs and a separate control for each linked caller")
    for q in rows:
        subject = q.get("subjectId")
        parents = q.get("parentQuestions")
        control = by_id.get(q.get("control"), {})
        is_control = q["role"] == "Control"
        if (not all(isinstance(q.get(k), str) and q[k].strip() for k in
                    ("id", "domain", "history", "prediction", "basis", "refutation", "limitation"))
                or subject not in subjects or subjects[subject]["decision"] in ("scope", "open")
                or not isinstance(parents, list) or len(set(parents)) != len(parents)
                or any(p not in prior or prior[p] != subject for p in parents)
                or not is_control and not parents):
            raise project_pr.Problem(f"{q['id']}: bind the narrower question to its original obligation, subject and domain")
        if (not q.get("args") or set(q.get("expected", {})) != sides or q.get("omit")
                or control.get("role") != "Control" or control.get("subjectId") != subject
                or (is_control and (control is not q or q["expected"]["parent"] != q["expected"]["fix"]))
                or (not is_control and control["args"] == q["args"])):
            raise project_pr.Problem(f"{q['id']}: register both side predictions and an independent unchanged history")
    return by_id


def assess_measurement(question, registered, answers, receipt, job):
    """Keep missing controls and contradictory observations visible at the registered scope."""
    ident, control = question["id"], registered["control"]
    sides = {side: answers.get((ident, side)) for side in ("parent", "fix")}
    control_id = ident if question["role"].lower() == "control" else control
    controls = {side: answers.get((control_id, side)) for side in sides}
    if None in sides.values():
        status = "missing side"
    elif None in controls.values():
        status = "missing control"
    elif not all(controls.values()):
        status = "control mismatch"
    elif not all(sides.values()):
        status = "prediction mismatch"
    else:
        status = "matched"
    question["freshObservation"] = {"status": status, "method": question["evidenceClass"], "sides": sides, "control": control,
                                    "receipt": receipt, "job": job}
    if status != "matched":
        question["priorVerdict"] = question["verdict"]
        question["verdict"] = "open"
        question["firstOperation"] = f"{ident}: {status} in the new JVM observation ({job})"


def attach(root, pair, review, view):
    directory = root / project_pr.folder(pair)
    links = directory/"observation-batch.json"
    if not links.is_file():
        return
    selection = load(links)
    request_path = directory/"observation-request.json"
    request = load(request_path)
    seal = digest(request_path.read_bytes())
    if (request["url"] != pair["url"] or request["revisions"] != review["revisions"]
            or request["routingSha256"] != pair["routingSha256"] or selection["requestSha256"] != seal
            or request["original"] != review["reuse"]["case"]):
        raise project_pr.Problem("the supplemental registration differs from the frozen assessment")
    original = within(root,request["original"])
    handoff = load(original/"handoff.json")
    handoff["lock"] = request["originalLock"]
    environments = qualify(root,pair,request,handoff)
    comparison = load(original/"public/comparison.json")
    runtime = load(original/"public/runtime.json")
    batch = load(within(root/"verification/batches",selection["batch"]+".json"))
    batch_row = batch["rows"][selection["row"]]
    history = batch_row["history"]
    jobs = {j["id"]:j for j in view["jobs"]}
    seen = set()
    for item in history:
        job = item["job"]
        if job in seen:
            continue
        seen.add(job)
        entry = jobs.get(job,{})
        attempt = {"job":job,"state":entry.get("state","unknown")}
        review["attempts"].append(attempt)
        if not entry.get("result") or entry["result"].get("where") in ("staged","staged-elsewhere"):
            attempt["firstBlocker"] = "awaiting the committed collector receipt"
            continue
        source = JobOutput(root,job,entry["result"])
        r = source.receipt
        if r["job"]["spec"].get("case") != pair["entry"]:
            raise project_pr.Problem("a previous generation cannot publish into this assessment")
        attempt.update(status=r["status"],sourceCommit=r["sourceCommit"],receiptSha256=digest(source.raw),
                       wallSeconds=(r.get("usage") or {}).get("wallSeconds"))
        # Only the registered job source can authorize an observation. A retry may have a previous registration.
        from project_assessment import original_bytes, primary_outcome
        committed = original_bytes(root,r["sourceCommit"],request_path.relative_to(root))
        prefix = (project_pr.folder(pair)/"runs"/job).as_posix()+"/"
        for name in source.outputs:
            if not name.startswith(prefix):
                continue
            target = within(directory/"runs"/job,name[len(prefix):])
            data = source.output(name)
            if target.exists() and target.read_bytes() != data:
                raise project_pr.Problem("retained project observation differs from the collector")
            target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():
                target.write_bytes(data)
        output = directory/"runs"/job
        raw = load(output/"measurement.json") if (output/"measurement.json").is_file() else {}
        if digest(committed) != seal:
            attempt["previousRegistration"] = True
        if r["status"] != "passed" or r.get("fulfillment",{}).get("state") != "fulfilled" or not raw:
            attempt["firstBlocker"] = raw.get("firstBlocker") or next(iter(r.get("attention",[])), "job produced no qualified measurement")
            continue
        if attempt.get("previousRegistration"):
            continue
        for name, expected in request["inputs"].items():
            if digest(original_bytes(root,r["sourceCommit"],within(root,name).relative_to(root))) != expected:
                raise project_pr.Problem("the supplemental worker source or registered inputs differ at its job revision")
        observed = load(output/"observations.json")
        if (raw.get("job") != job or raw.get("revisions") != request["revisions"] or raw["registrationSha256"] != seal
                or raw.get("url") != pair["url"] or raw["environments"] != environments
                or raw["originalJars"] != runtime["sha256"] or digest((output/"observations.json").read_bytes()) != raw["observationsSha256"]
                or observed["comparisonSha256"] != digest((original/"public/comparison.json").read_bytes())
                or observed["runtimeSha256"] != digest((original/"public/runtime.json").read_bytes())):
            raise project_pr.Problem("the finite measurement differs from its original caller, role or deployment")
        for name, value in observed["inputs"].items():
            if digest(within(original/"public",name).read_bytes()) != value:
                raise project_pr.Problem("original caller or fixture no longer matches its observation")
        attempt["evidence"] = (output/"measurement.json").relative_to(directory).as_posix()
        if job != batch_row["current"]:
            continue
        from targets import public_comparison
        questions = {q["id"]:q for q in comparison["questions"]}
        answers = {}
        for deployment in observed["deployments"].values():
            for row in deployment["observations"]:
                key = row["id"],row["side"]
                if key in answers:
                    raise project_pr.Problem("ambiguous duplicate measurement for the same side and question")
                expected = questions[key[0]]["expected"][key[1]]
                answers[key] = public_comparison.agrees(expected,row["outcome"])
        href = (output/"observations.json").relative_to(directory).as_posix()
        for q in review["claims"]:
            ident = q["id"]
            if ident not in questions:
                continue
            assess_measurement(q, questions[ident], answers, href, job)
            if q["role"].lower() == "intent" and q["verdict"] == "open" and q.get("priorVerdict"):
                review.update(primaryOutcome=primary_outcome(review["claims"]), limitation=q["firstOperation"])
        if "methodEntries" in raw:
            for side, samples in raw["methodEntries"].items():
                order = runtime["deployments"]["pins"]["classpath"][side]
                if [v["args"] for v in samples] != request["tracedInputs"]:
                    raise project_pr.Problem("method-entry histories differ from the registered interaction")
                for sample in samples:
                    if sample["plain"] != sample["instrumented"]:
                        raise project_pr.Problem("the instrumented and original public histories differ")
                    for hit in sample["entries"]:
                        provider = hit["provider"]
                        if (hit["method"] not in request["methods"] or not re.fullmatch("[0-9a-f]{64}",hit["classSha256"])
                                or runtime["sha256"][order[provider["providerIndex"]]] != provider["artifactSha256"]):
                            raise project_pr.Problem("implementation reach lacks its registered method or original provider")
            review["implementationReach"] = {"receipt":(output/"measurement.json").relative_to(directory).as_posix(),
                                             "sides":raw["methodEntries"]}
    review["metrics"]["freshMeasurements"] = sum("freshObservation" in q for q in review["claims"])


def attach_inspection(root, pair, review, view):
    """Publish a registered, narrower class-file result alongside its original obligations."""
    from project_assessment import original_bytes
    from project_evidence import original_jars
    directory = root / project_pr.folder(pair)
    registration = directory / "bytecode-question.json"
    if not registration.is_file():
        return
    request = load(registration)
    seal = digest(registration.read_bytes())
    fields = ("url", "assessment", "routingSha256")
    claims = {q["id"] for q in review["claims"]}
    parents = request["parentQuestions"]
    if (request.get("schema") != "project-bytecode-question/v1" or any(request[k] != pair[k] for k in fields)
            or request["revisions"] != review["revisions"] or not parents or not set(parents) <= claims
            or not all(request.get(k) for k in ("domain", "basis", "falsifier", "control", "limitation"))):
        raise project_pr.Problem("the class-file registration differs from the assessment or its original obligations")
    original = within(root, review["reuse"]["case"])
    handoff, runtime = load(original / "handoff.json"), load(original / "public/runtime.json")
    task = next((t for t in handoff["tasks"] if t["receiptKey"] == request["readiness"]
                 and t["task"] == request["setupTask"] and t["jobStatus"] == "passed"), None)
    if not task or set(request["artifacts"]) != {"parent", "fix"}:
        raise project_pr.Problem("the class-file registration requires both original artifact inventories")
    for side, jars in original_jars(handoff, task).items():
        original_path = runtime["deployments"]["pins"]["classpath"][side][0]
        sha = runtime["sha256"][original_path]
        if (request["artifacts"][side] != {"path": original_path, "sha256": sha}
                or not any(j["sha256"] == sha for j in jars)):
            raise project_pr.Problem("the class-file inspection selects a different artifact or provider")
    batch = load(within(root / "verification/batches", request["batch"] + ".json"))
    selection = batch["rows"][request["row"]]
    jobs = {j["id"]: j for j in view["jobs"]}
    inspection = {k: request[k] for k in ("id", "method", "statement", "domain", "basis", "falsifier", "sides",
                                           "control", "parentQuestions", "limitation")}
    review["bytecodeInspection"] = inspection
    inspection.update(status="open", registration=registration.name, attempts=[])
    for job in dict.fromkeys(h["job"] for h in selection["history"]):
        state = jobs.get(job, {})
        attempt = {"job": job, "state": state.get("state", "unknown")}
        inspection["attempts"].append(attempt)
        result = state.get("result") or {}
        if not result or result.get("where") in ("staged", "staged-elsewhere"):
            attempt["firstBlocker"] = state.get("why") or "awaiting the committed inspection receipt"
            continue
        source = JobOutput(root, job, result)
        receipt = source.receipt
        spec = receipt["job"]["spec"]
        if (spec.get("case") != pair["entry"] or spec.get("batch", {}).get("id") != request["batch"]
                or spec["batch"].get("row") != request["row"]):
            raise project_pr.Problem("the inspection job belongs to another comparison or registration")
        attempt.update(status=receipt["status"], receiptSha256=digest(source.raw), sourceCommit=receipt["sourceCommit"],
                       wallSeconds=(receipt.get("usage") or {}).get("wallSeconds"))
        if receipt["status"] != "passed" or (receipt.get("fulfillment") or {}).get("state") != "fulfilled":
            attempt["firstBlocker"] = next(iter(receipt.get("attention", [])), "the inspection job did not fulfill its outputs")
            continue
        at_source = original_bytes(root, receipt["sourceCommit"], registration.relative_to(root))
        if digest(at_source) != seal:
            if job != selection["current"]:
                attempt["previousRegistration"] = True
                continue
            raise project_pr.Problem("the selected inspection job ran a different registered question")
        path = directory / "inspections" / job / "result.json"
        raw = source.output(path.relative_to(root).as_posix())
        data = json.loads(raw)
        if (data.get("schema") != "project-bytecode-observation/v1" or data.get("job") != job
                or data.get("registrationSha256") != seal
                or any(data.get(k) != request[k] for k in ("url", "assessment", "id", "revisions", "artifacts", "readiness"))):
            raise project_pr.Problem("the class-file observation does not bind its registration and original artifacts")
        if request["method"] == "monitor eligibility":
            checks = data.get("sides", {})
            if (data.get("status") != "unsupported" or set(checks) != set(request["sides"])
                    or any(set(c.get("firstOperation", {})) != {"counter", "synchronized-map"}
                           or not all(c["firstOperation"].values()) or c.get("control") != "entry and receiver accepted"
                           or not all(re.fullmatch("[0-9a-f]{64}", c.get(k, "")) for k in ("classSha256", "controlClassSha256"))
                           or c.get("schedulesExplored") != 0 for c in checks.values())):
                raise project_pr.Problem("the monitor eligibility receipt lacks the first gate or the independent control")
        elif request["method"] == "bounded class-file inspection":
            methods = data.get("methods", [])
            if (data.get("status") != "established" or set(data.get("control", {})) != {"parent", "fix"}
                    or any(not c.get("call") or not re.fullmatch("[0-9a-f]{64}", c.get("classSha256", ""))
                           for c in data["control"].values())
                    or [m["owner"] for m in methods] != request["classes"]
                    or any(not m.get("instructions") or not m.get("cases") or not re.fullmatch("[0-9a-f]{64}", m.get("classSha256", ""))
                           for m in methods)):
                raise project_pr.Problem("the bounded class-file receipt lacks a registered method or independent control")
        elif request["method"] == "packaged test oracle":
            checks = data.get("sides", {})
            subject = next((r for r in review["routing"]["rows"] if r["id"] == request["subjectId"]), {})
            if (subject.get("subject") != "published-test-tooling" or data.get("status") != "established"
                    or set(checks) != {"parent", "fix"} or data.get("consumerSha256") != request["consumerSha256"]
                    or digest(original_bytes(root, receipt["sourceCommit"], registration.with_name("ArchiveConsumer.java").relative_to(root)))
                       != request["consumerSha256"]):
                raise project_pr.Problem("the test archive observation lacks its registered subject, consumer or both sides")
            for side, sample in checks.items():
                blobs = {ref["path"]: ref["blob"] for ref in subject["files"] if ref["side"] == side}
                blobs.update({ref["module"]["path"]: ref["module"]["blob"] for ref in subject["files"] if ref["side"] == side})
                if (sample.get("revision") != request["revisions"][side] or sample.get("sourceBlobs") != request["sourceBlobs"][side]
                        or sample["sourceBlobs"] != blobs or sample.get("methods") != request["expected"][side]
                        or sample.get("mainContainsTester") is not False
                        or sample.get("member") != request["testClass"].replace(".", "/") + ".class"
                        or not all(re.fullmatch("[0-9a-f]{64}", sample.get(k, "")) for k in ("classSha256", "testArchiveSha256", "mainJarSha256"))):
                    raise project_pr.Problem(f"{side}: the packaged tester or unchanged control differs from its registered artifact")
        else:
            raise project_pr.Problem("unknown class-file inspection method")
        import immutable
        immutable.publish(path, raw)
        attempt["receipt"] = path.relative_to(directory).as_posix()
        if job == selection["current"]:
            inspection.update(status=data["status"], receipt=attempt["receipt"], job=job, sha256=digest(raw))
            if data["status"] == "unsupported":
                inspection["firstOperation"] = {side: row["firstOperation"] for side, row in data["sides"].items()}
        if not any(q.get("priorVerdict") for q in review["claims"]):
            review["limitation"] = request["limitation"]
