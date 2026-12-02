"""Qualify new finite measurements on a reopened comparison and retain each failed attempt."""
import re

import project_pr
from project_evidence import JobOutput, digest, load, within
from project_environment import qualify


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
    history = batch["rows"][selection["row"]]["history"]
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
        from project_assessment import original_bytes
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
            good = {s:answers.get((ident,s)) for s in ("parent","fix")}
            control = questions[ident]["control"]
            qualified_control = (all(good.values()) if q["role"].lower() == "control" else
                                 all(answers.get((control,s)) for s in good))
            if all(val is not None for val in good.values()) and qualified_control:
                q["freshObservation"] = {"status":"matched" if all(good.values()) else "prediction mismatch",
                    "method":q["evidenceClass"],"sides":good,"control":control,"receipt":href,"job":job}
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
        attempt["evidence"] = (output/"measurement.json").relative_to(directory).as_posix()
    review["metrics"]["freshMeasurements"] = sum("freshObservation" in q for q in review["claims"])
