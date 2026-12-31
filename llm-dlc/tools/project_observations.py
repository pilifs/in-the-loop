"""Qualify supplemental evidence on a reopened comparison and retain each failed attempt."""
from assessment_evidence import original_bytes
from project_registration import linked_questions, assess_measurement, linked_verdicts, attach_registration  # noqa: F401  Others read it through this module.
import json
import re

import project_pr
from project_evidence import JobOutput, digest, load, within


def attach(root, pair, review, view):
    directory = root / project_pr.folder(pair)
    attach_registration(root, pair, review, view, directory)
    seen = {q["id"] for q in review["claims"] + review.get("priorQuestions", [])}
    for link in sorted(directory.glob("callers/*/observation-batch.json")):
        child = within(directory, link.parent.relative_to(directory))
        project_pr.assessment_key(child.name)
        group = attach_registration(root, pair, review, view, child)
        ids = {q["id"] for q in group["questions"]}
        if ids & seen:
            raise project_pr.Problem("a linked observation reuses an existing question ID in this assessment")
        seen.update(ids)
        review.setdefault("linkedCallers", []).append(group)


def attach_inspection(root, pair, review, view):
    """Publish a registered, narrower class-file result alongside its original obligations."""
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
    if request["method"] == "strict bounded bytecode from cold startup":
        review["metrics"].update(proofAdmissions=1, proofAttempts=len({h["job"] for h in selection["history"]}))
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
            if request["method"] in ("strict bytecode after observed initialization", "strict bounded bytecode from cold startup"):
                from project_startup_qualification import retain
                stopped = retain(directory, root, source, job) / "result.json"
                if stopped.relative_to(root).as_posix() in source.outputs:
                    raw_stop = load(stopped)
                    if raw_stop.get("job") == job and raw_stop.get("firstOperation"):
                        attempt.update(firstBlocker=raw_stop["firstOperation"], receipt=str(stopped.relative_to(directory)))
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
        verified = {}
        if request["method"] == "strict bytecode after observed initialization":
            from project_startup_qualification import qualify as qualify_startup
            verified = qualify_startup(root, directory, request, data, source, review)
        elif request["method"] == "strict bounded bytecode from cold startup":
            from project_cold_qualification import qualify as qualify_cold
            verified = qualify_cold(root, directory, request, data, source, review, view)
        elif request["method"] == "monitor eligibility":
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
            inspection.update(verified)
            if "targetResults" in verified:
                from project_cold_qualification import apply_result
                apply_result(review, inspection)
            if data["status"] == "unsupported":
                inspection["firstOperation"] = {side: row["firstOperation"] for side, row in data["sides"].items()}
        if not any(q.get("priorVerdict") for q in review["claims"]):
            review["limitation"] = request["limitation"]
