"""Trace copied results through a frozen registration or a reused JVM measurement."""
import re

from . import digest, encode


def registration(case, review, plan, job, attempt):
    """Only explicit retention links. Never search a repository for similar observations."""
    retained = plan.get("retainedAttempt")
    published = review.get("firstReceiptPublication")
    if not retained and not published:
        return None
    root, sep, _ = case.partition("/assessments/")
    if not sep or retained and published:
        raise ValueError(f"ambiguous retained assessment at {case}")
    link = retained or published
    # The registration names one attempt. Siblings use their own outputs,
    # unless they too claim retention and so need a matching registration.
    claimed = attempt.get("retainedFrom")
    if link["job"] != job and claimed is None:
        return None
    path = retained["plan"] if retained else published["originalRegistration"]
    revision = retained["revision"] if retained else published["planRevision"]
    pattern = r"/assessments/([a-zA-Z0-9][a-zA-Z0-9_.-]*)/plan-revisions/([1-9][0-9]*)\.plan\.json"
    match = re.fullmatch(re.escape(root) + pattern, path)
    if (not match or type(revision) is not int or str(revision) != match[2] or link["job"] != job
            or link["receiptSha256"] != attempt["receiptSha256"]):
        raise ValueError(f"unrelated retained registration at {case}")
    source = path.partition("/plan-revisions/")[0]
    expected = dict(assessment=match[1], revision=revision, planSha256=link["planSha256"])
    if (source == case or retained and retained["assessment"] != match[1]
            or (retained or claimed is not None) and encode(claimed) != encode(expected)):
        raise ValueError(f"retained attempt differs at {case}")
    return dict(case=source, path=path, **expected)


def verify_registration(origin, records, job, plan, hand_sha, execution_sha, observations_sha):
    source = origin["case"]
    prior_sha, prior = records[origin["path"]]
    if (prior_sha != origin["planSha256"] or prior["schema"] != "project-review-plan/v1"
            or any(encode(prior[k]) != encode(plan[k]) for k in ("url", "revisions", "claims"))
            or records[f"{source}/handoff.json"][0] != hand_sha
            or records[f"{source}/runs/{job}/execution.json"][0] != execution_sha
            or records[f"{source}/runs/{job}/observations.json"][0] != observations_sha):
        raise ValueError(f"retained evidence differs from original registration at {source}")


def measurement(case, job, previous, records, collectors):
    """One measured attempt, then one qualifying attempt. No inference from equal bytes alone."""
    owner = previous["job"]
    producer = collectors[owner]
    if (job == owner or previous["status"] != "passed" or not producer["fulfilled"]
            or previous.get("state") not in ("collected", "recorded-elsewhere")
            or producer["source"] != previous["sourceCommit"] or previous.get("reusedObservations")):
        raise ValueError(f"invalid earlier measurement for {job}")
    for key in (owner, job):
        for name in ("execution.json", "observations.json", "runtime.json"):
            path = f"{case}/runs/{key}/{name}"
            if collectors[key]["outputs"].get(path) != records[path][0]:
                raise ValueError(f"collector did not confirm {path}")
    old_sha, old = records[f"{case}/runs/{owner}/execution.json"]
    _, current = records[f"{case}/runs/{job}/execution.json"]
    obs_sha, obs = records[f"{case}/runs/{owner}/observations.json"]
    runtime_sha = records[f"{case}/runs/{owner}/runtime.json"][0]
    keys = {"observations.json": obs_sha, "runtime.json": runtime_sha}
    earlier, now = old["measurement"], current["measurement"]
    proof = {"records": keys, "receiptSha256": previous["receiptSha256"], "measuredBy": owner, "from": owner}
    fields = earlier["fields"]
    if set(fields) != {"plan", "handoff", "jdk", "orderedClasspaths", "caller", "inputs",
                       "runtime", "classOrigins", "measurement"}:
        raise ValueError(f"incomplete measurement inputs at {owner}")
    if (old["job"] != owner or any(encode(old[k]) != encode(current[k]) for k in
            ("schema", "url", "revisions", "planSha256", "handoffSha256", "observations"))
            or earlier.get("reused") or now["reused"] != proof or earlier["fields"] != now["fields"]
            or not earlier["schema"] == now["schema"] == "project-measurement/v1"
            or not earlier["key"] == now["key"] == digest(encode(fields))
            or any(fields[k] != digest(encode(value)) for k, value in (
                ("plan", old["planSha256"]), ("handoff", old["handoffSha256"]), ("runtime", runtime_sha)))
            or not earlier["records"] == now["records"] == keys or obs["runtimeSha256"] != runtime_sha
            or any(records[f"{case}/runs/{job}/{name}"][0] != sha for name, sha in keys.items())):
        raise ValueError(f"measurement or original receipt differs at {job}")
    return dict(job=owner, receiptSha256=previous["receiptSha256"], executionSha256=old_sha,
                runtimeSha256=runtime_sha, key=earlier["key"])


def paths(origin, case, job, attempt):
    if origin:
        source = origin["case"]
        return {origin["path"], f"{source}/handoff.json", f"{source}/runs/{job}/execution.json",
                f"{source}/runs/{job}/observations.json"}
    if reused := attempt.get("reusedObservations"):
        owner = reused["from"]
        if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}", owner):
            raise ValueError("invalid observation source job")
        return {f"{case}/runs/{owner}/{name}.json" for name in ("execution", "observations", "runtime")} | {
            f"{case}/runs/{job}/runtime.json"}
    return set()
