"""Explicit disposition of a recorded setup limitation. Never alter a job or readiness receipt."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from factory.landing.commit_writer import LINE, full_sha, path_scope
from factory.briefs import early_setup
from factory.briefs.queue_settings import Problem
from factory.briefs import queue_state
import run_common
from factory.briefs import run_record
from factory.landing import writer_workspace


def require(ok, message):
    if not ok:
        raise Problem(message)


def single(items, label):
    values = list(items)
    require(len(values) == 1, "expected exactly one " + label)
    return values[0]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def evidence(host, folder, head, line, prep, view, job):
    """Check the actual blocked dependency against both immutable histories."""
    import readiness
    import setup_permits
    require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]*", job), "invalid job ID")
    row = single((r for r in view["jobs"] if r["id"] == job), "setup job")
    require(row["state"] == "blocked" and not any(row.get(k) for k in ("attempts", "result", "supersededBy"))
            and setup_permits.owner(row) == early_setup.permit(prep), "expected an unexecuted blocked job of this generation")
    need = single(row["needs"], "readiness dependency")
    key = need.get("readiness", "")
    require(need.get("state") == "failed" and re.fullmatch("[0-9a-f]{64}", key),
            "the blocker is not failed readiness")
    request = single((r for r in view["readiness"] if r["key"] == key), "matching readiness decision")
    require(request["state"] == "failed" and not request.get("unanswered") and job in request["wantedBy"],
            "readiness is unsettled or identifies another job")
    resolver = single(request["resolvers"], "resolver")
    result = single((r for r in view["jobs"] if r["id"] == resolver), "resolver result")
    outcome = result.get("result") or {}
    require(resolver not in (view.get("collectedNotCommitted") or []) and resolver not in (view.get("stagedForRelease") or [])
            and result["state"] == "collected" and outcome.get("status") == "failed"
            and not result.get("supersededBy") and outcome.get("path", "").startswith("verification/results/"),
            "expected a committed failed resolution")

    def committed(rev, path, *, local=False):
        path_scope([path])
        raw = host.call("cat-file", "blob", f"{rev}:{path}")
        if local:
            file = folder / path
            require(file.resolve() == file and file.read_bytes() == raw, "uncommitted or redirected setup input")
        return raw

    task_path = row["path"]
    require(task_path.startswith("verification/jobs/") and Path(task_path).name == job + ".json", "wrong setup job file")
    raw = committed(head, task_path, local=True)
    task = json.loads(raw)
    batch = single(task["labels"]["setup"], "setup batch")
    require(re.fullmatch("[a-z0-9][a-z0-9-]*", batch) and task["id"] == job and task["batch"] == row["batch"]
            and task["batch"]["id"] == batch and task["needs"] == [{"readiness": key}]
            and task["case"] == row["case"] and setup_permits.owner(task) == early_setup.permit(prep),
            "setup job specification or owner changed")
    rel = "verification/setups/" + batch
    record = committed(head, rel + "/setup-record.json", local=True)
    doc = json.loads(record)
    require(doc["schema"] == "itl-setup-record/v1" and doc["batch"] == batch and doc["folder"] == rel,
            "mismatched setup record")
    item = single((r for r in doc["withheld"] if isinstance(r.get("job"), dict) and r["job"].get("id") == job),
                  "documented withheld task")
    require(item["job"]["state"] == "blocked" and item["case"] == row["case"] and item["key"] == key
            and item["operation"] == f"verification/readiness/{key}.json"
            and not any(r.get("key") == key for r in doc["ready"]), "task is not exclusively documented as withheld")
    operation = committed(head, item["operation"], local=True)
    require(readiness.key(json.loads(operation)) == key and committed(line, item["operation"]) == operation,
            "readiness operation differs from the registered key or integration line")
    receipt = committed(line, outcome["path"] + "/result.json")
    collected = json.loads(receipt)
    spec = collected["job"]["spec"]
    require(collected["id"] == resolver == spec["id"] and spec["purpose"] == "resolve"
            and collected["status"] == "failed" and collected.get("collected"),
            "the committed result is not this resolver's failed receipt")
    decision = single((r for r in collected["conclusion"]["readiness"] if r["key"] == key), "matching withheld verdict")
    require(decision["verdict"] == "withheld" and not decision.get("bundleDigest")
            and all(item[k] == decision[k] for k in ("stage", "outcome", "level"))
            and decision["stage"] == "consumer", "only consumer-stage withholding can be acknowledged")
    return dict(job=job, generation=prep["generation"], run=prep["run"], input=prep["input"],
                case=item["case"], task=item["task"], level=item["level"], key=key, stage=item["stage"],
                outcome=item["outcome"], resolver=resolver, resultSha256=digest(receipt),
                jobSha256=digest(raw), operationSha256=digest(operation), recordSha256=digest(record))


def current(root, folder, head, p, view, jobs):
    """Remove only identical, acknowledged blockers from the handoff wait, never from the queue."""
    decisions = p.get("withheldDecisions") or {}
    if not decisions:
        return jobs
    host = writer_workspace.configured(root)
    require(host, "writer unavailable for withheld setup readback")
    line = full_sha(host.ref(LINE))
    remaining = list(jobs.get("stuck") or [])
    for job, decision in decisions.items():
        record = decision["evidence"]
        require(decision.get("reason") and decision.get("by") and decision.get("at")
                and record == evidence(host, folder, head, line, p, view, job),
                "withheld evidence changed. Review and revoke the stale decision")
        label = f"{job} (blocked)"
        require(label in remaining, "withheld job no longer matches the handoff. Review the decision")
        remaining.remove(label)
    return {**jobs, "stuck": remaining, "withheld": queue_state.digest(decisions)}


def command(api, root, args):
    from factory.briefs import early_dispatch
    from factory.briefs import machine_budget
    name = args.acknowledge_withheld or args.revoke_withheld
    home = api.watcher_root(root)
    if not args.preview:
        api.person_or_watcher("deciding withheld preparation evidence")
        require(home == root.resolve(), "decide withheld work from integration")
    data = api.read(home)
    entry = next((e for e in data["entries"] if e["name"] == name), None)
    p = (entry or {}).get("preparation") or {}
    require(p.get("state") in ("stopped", "waiting", "blocked") and entry["state"] == "queued"
            and not entry["runs"] and not p.get("draining") and api.run_state(home, p["run"]) == "stopped",
            "expected a stopped, unadopted preparation")
    run = run_record.Run(home, p["run"])
    info = run.read()
    require(early_setup.owns(info["queue"]["earlySetup"], p) and info["workspace"] == p["workspace"]
            and info["queue"].get("entry") == name and info["queue"].get("phase") == "setup",
            "the run does not own this setup")
    host = writer_workspace.configured(home)
    require(host, "expected the integration writer")
    line = full_sha(host.ref(LINE))
    head = single(run_common.working_parents(run.folder), "private head")
    decisions = dict(p.get("withheldDecisions") or {})
    ids = sorted(set(args.job or []))
    if args.revoke_withheld:
        require(ids and all(i in decisions for i in ids), "select existing withheld decisions using --job")
        pins = [decisions[i]["evidence"] for i in ids]
    else:
        require(early_setup.inputs(home, data, entry) == p["input"], "setup inputs changed")
        budget = machine_budget.HostBudget(home)
        jobs = budget.jobs(run.name)
        view = budget.observed_view()
        if not ids and args.preview:
            ids = sorted(r["id"] for r in view["jobs"] if r["state"] == "blocked"
                         and (r.get("labels") or {}).get("proof-producer") == [run.name] and not r.get("supersededBy"))
        require(ids and all(f"{i} (blocked)" in jobs["stuck"] for i in ids), "select blocked setup jobs using --job")
        pins = [evidence(host, run.folder, head, line, p, view, i) for i in ids]
    action = "revoke" if args.revoke_withheld else "acknowledge"
    detail = dict(action=action, run=run.name, generation=p["generation"], privateHead=head,
                  decisions=queue_state.digest(decisions), withheld=pins)
    token = queue_state.digest(detail)
    if args.preview:
        return dict(**detail, confirm=token, jobStatusUnchanged=True)
    require(args.confirm == token and (args.reason or "").strip(), "review --preview and supply --job, --confirm and --reason")
    with api.handover_lock(home), api.locked(home) as fresh:
        owner = early_dispatch._entry(fresh, name)
        require(owner == entry and api.run_state(home, run.name) == "stopped" and not early_dispatch._unresolved(home, run.name)
                and run_common.working_parents(run.folder) == [head] and host.ref(LINE) == line,
                "preparation changed after evidence selection")
        for pin in pins:
            if args.revoke_withheld:
                del decisions[pin["job"]]
            else:
                decisions[pin["job"]] = dict(evidence=pin, at=api.now(), by=api.who(), reason=args.reason.strip())
        early_setup.change(owner, p["state"], withheldDecisions=decisions)
    api.commit(home, [api.LOG], "Record the withheld setup disposition for " + name,
               "Keep the blocked jobs and the original setup limitations visible.")
    return dict(**detail, saved=True, jobStatusUnchanged=True)
