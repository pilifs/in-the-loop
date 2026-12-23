"""Select immutable exhibits for a managed brief. Never infer an invocation from time or Git ancestry."""
from collections import defaultdict
from pathlib import Path
import json
import re
import tempfile

import factory_events as factory


def _one(base, paths):
    found = [base / name for name in paths if (base / name).is_file()]
    if len(found) > 1:
        raise ValueError("ambiguous admitted job layout")
    return found[0].read_bytes() if found else None


def _retry_inputs(authority, line, base, spec):
    """Legacy retries can depend on a predecessor and batch history on the same admitted tree."""
    from records import layout
    import batch
    from factory.landing import writer_outputs
    registered = spec.get("batch")
    if not registered or not spec.get("supersedes") or batch.work_identity(spec) == registered["work"]:
        return
    previous, name = spec["supersedes"], registered["id"]
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]{0,199}", previous) or not batch.NAME.fullmatch(name):
        raise ValueError("unsafe retry registration")
    prior = [layout.job_rel(previous, shape) for shape in ("flat", "shards")]
    writer_outputs.materialize(authority, line, [
        *prior, f"{batch.FOLDER}/{name}.json", f"{batch.FOLDER}/history/{name}/views"], base)
    _one(base, prior)


def _job(native, integration, name, spec_raw, receipt_raw, root):
    from admission_history import reason
    if spec_raw is not None:
        spec = json.loads(spec_raw)
        if spec["id"] != name:
            raise ValueError("admitted job file and ID disagree")
        pin = factory.job_events.spec_digest(spec)
        native["jobs"].append(dict(job=name, ref=f"job/{name}/{pin}", spec=pin,
                                   **factory.fields(spec, "batch supersedes")))
    if receipt_raw is None:
        return
    # Reuse the collector's registration, batch work and input checks. Keep
    # only the identity fields, never the output listing, logs or prose.
    events = list(factory.job_events.receipt_events(name, receipt_raw, root=root))
    collected, = [r for r in events if r["kind"] == "JobCollected"]
    result = collected["data"]
    if not re.fullmatch("[0-9a-f]{40}", result["sourceCommit"]):
        raise ValueError("invalid receipt source revision")
    raw = json.loads(receipt_raw)
    queue = raw.get("timing", {}).get("queue", {})
    prior = []
    for row in queue.get("decisions") or ():
        if row.get("state") in ("invalid", "held") and isinstance(row.get("why"), str):
            code = reason(row["state"], row["why"])
            # Older runners reported both an absent blob and an unknown
            # inventory entry as "missing". Do not infer file absence.
            if code == "missing-input":
                code = "missing-or-unrecognized-input"
            prior.append(dict(state=row["state"], reason=code, at=row.get("at")))
    spec = raw["job"]["spec"]
    outputs = spec.get("outputs") or []
    experiment = (not spec.get("projectWork") and outputs and
                  all(isinstance(path, str) and path.startswith("verification/experiments/") for path in outputs))
    readiness = {}
    if spec.get("workload") == "resolution":
        verdict = (raw.get("conclusion") or {}).get("verdict")
        if verdict in ("ready", "withheld", "none"):
            readiness["readinessVerdict"] = verdict
    pin = result["receiptSha256"]
    native["results"].append(dict(ref=f"receipt/{name}/{pin}", stream=integration,
                                  **factory.fields(result, "job spec sourceCommit attempt status batch"),
                                  **({"assessment": "inapplicable"} if experiment else {}),
                                  **readiness, receipt=pin, admittedAt=queue.get("admittedAt"),
                                  collectedAt=(raw.get("collected") or {}).get("at"), decisions=prior))


def enrich(root, integration, native, streams, *, scratch=None, java=False):
    """Look up only work observed on the selected controller legs, at one admitted Git tree."""
    from factory.landing.writer_workspace import configured, LINE
    from records import layout
    import evidence_match
    import evidence_projection
    from factory.landing import writer_outputs

    if any(native.get(section) for section in ("jobs", "results", "candidateAncestry", "javaReadback")):
        raise ValueError("admitted evidence already supplied")

    def gap(*_):
        # The report diagnoses gaps against the same copies. Never use a
        # broken request as a reason to scan every job in this checkout.
        pass

    worker = {s: rows for s, rows in streams.items() if s != integration}
    chosen, projected = evidence_projection.project(worker, native, gap)
    scoped = evidence_match.reconcile(chosen, native, gap)
    names = {r["job"] for r in scoped["jobs"]}
    names.update(c["job"] for c in native["calls"] if c.get("job"))
    authority = configured(root)
    line = authority.ref(LINE) if authority else None
    if not line:
        native["sources"].append(dict(ref="writer line", status="unavailable"))
        return
    native["sources"].append(dict(ref=line, status="admitted tree", selection="observed work"))
    native.update(jobs=[], results=[], candidateAncestry=[])
    candidates = {c["candidate"] for turn in projected["clients"]["observations"] for c in turn["candidates"]}
    for candidate in sorted(candidates):
        status = authority.command("merge-base", "--is-ancestor", candidate, line).returncode
        native["candidateAncestry"].append(dict(ref=line, candidate=candidate, included={0: True, 1: False}.get(status)))
    if not all(isinstance(name, str) and re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,199}", name) for name in names):
        raise ValueError("unsafe observed job identity")
    projects = {}
    ordered = sorted(names)
    for start in range(0, len(ordered), 32):
        paths = {name: ([layout.job_rel(name, shape) for shape in ("flat", "shards")],
                        [layout.result_rel(name, shape) + "/result.json" for shape in ("flat", "shards")])
                 for name in ordered[start:start + 32]}
        with tempfile.TemporaryDirectory(prefix="brief-receipts-", dir=scratch) as folder:
            base = Path(folder)
            writer_outputs.materialize(authority, line, [p for pair in paths.values() for group in pair for p in group], base)
            for name, (jobs, results) in paths.items():
                raw = _one(base, results)
                if raw:
                    spec = json.loads(raw)["job"]["spec"]
                    _retry_inputs(authority, line, base, spec)
                    if java:
                        import java_readback
                        if project := java_readback.project(spec):
                            projects[name] = project
                _job(native, integration, name, _one(base, jobs), raw, base)
    if java:
        import java_readback
        java_readback.export(authority, line, projects, native, streams, scratch)


def commits(turns, streams, native):
    """Join exact writer attempts, including a mirrored request on another stream."""
    selected = [(turn, item) for turn in turns for item in turn["candidates"]]
    if not selected:
        return []
    by_ref = {(turn["stream"], item["event"]): None for turn, item in selected}
    receipts = defaultdict(list)
    fields = "repository attempt submission before candidate tree".split()
    for stream, rows in streams.items():
        requests = {}
        for row in rows:
            kind = row["kind"]
            if (kind not in ("SubmissionRecorded", "CommitLanded", "SubmissionSatisfied") or row["version"] != 1
                    or not row["source"].startswith("writer/")
                    or row["id"] != factory.identity(row["source"], row["key"])):
                continue
            p = row["data"].get("payload")
            if (not isinstance(p, dict) or not all(isinstance(p.get(k), str) and p[k] for k in fields)
                    or row["source"] != "writer/" + p["repository"]):
                continue
            attempt = tuple(p[k] for k in fields)
            if kind == "SubmissionRecorded":
                requests[row["id"]] = attempt
                if (stream, row["id"]) in by_ref:
                    by_ref[stream, row["id"]] = attempt
                continue
            if (p.get("state"), p.get("after")) != (("accepted", p["candidate"]) if kind == "CommitLanded"
                                                   else ("satisfied", p["before"])):
                continue
            for ref in row["inputs"]:
                if requests.get(ref) == attempt:
                    receipts[ref, attempt].append(dict(stream=stream, event=row["id"], kind=kind, revision=p["after"]))
    ancestry = {v["candidate"]: v for v in native.get("candidateAncestry", [])}
    out = []
    for turn, item in selected:
        ref = item["event"]
        attempt = by_ref[turn["stream"], ref]
        matches = receipts[ref, attempt]
        answers = {(r["event"], r["kind"], r["revision"]) for r in matches}
        state = "ambiguous" if len(answers) > 1 else matches[0]["kind"] if matches else "unconfirmed"
        out.append(dict(stream=turn["stream"], selection=turn["event"], invocation=turn.get("invocation"),
                        candidate=item["candidate"], request=ref, writer=state, receipts=matches,
                        ancestry=ancestry.get(item["candidate"]), assertions=None))
    return out


def assertions(report, histories):
    """Only an active invocation assertion can support this particular contribution."""
    copies = {stream: (history, copy, pin) for stream, history, copy, pin in histories}
    cache = {}
    candidates = defaultdict(list)
    for row in report["commits"]:
        candidates[row["candidate"]].append(row)
    bound = {(t["stream"], t["event"], t.get("invocation"))
             for t in report.get("clients", {}).get("observations", [])
             if t.get("controllerBound") and t.get("binding") and t.get("supplied") and t.get("result")}
    for row in report["commits"]:
        key = row["stream"], row["candidate"]
        if row["stream"] not in copies or not row["invocation"]:
            continue
        if key not in cache:
            history, copy, pin = copies[row["stream"]]
            doc = history.contributions(row["candidate"], offline=copy, at=pin)
            if doc["head"] != pin or doc["commit"] != row["candidate"]:
                raise ValueError("contribution lookup belongs to a different snapshot")
            cache[key] = doc["assertions"]
        row["assertions"] = [a["id"] for a in cache[key] if a["scope"] == "invocation"
                             and a["withdrawn_by"] is None and a["invocation"] == row["invocation"]]
        # Never suggest overriding a withdrawal or a decision in another scope.
        if (not cache[key] and len(candidates[row["candidate"]]) == 1 and row["writer"] != "ambiguous"
                and (row["ancestry"] or {}).get("included") is True
                and (row["stream"], row["selection"], row["invocation"]) in bound
                and re.fullmatch("[0-9a-f]{32}", row["invocation"])
                and re.fullmatch("[0-9a-f]{40}", row["candidate"])):
            row["suggestedLink"] = ["itl", "link", "--invocation", row["invocation"], row["candidate"]]


def queue(streams, native, on_gap):
    """Keep same-name queue history separate from global holds and controller ownership."""
    from factory.briefs import queue_state
    from factory.briefs import early_setup

    subjects = {factory.key(leg["entry"]) for leg in native.get("legs", []) if leg.get("entry")}
    repos = {leg["repository"] for leg in native.get("legs", [])}
    out = []
    if not subjects:
        return out
    for stream, rows in streams.items():
        accepted = {}
        for row in rows:
            data = row["data"]
            if row["version"] != 1:
                continue
            if row["kind"] == "CommitLanded" and row["source"].startswith("writer/"):
                p = data.get("payload") or {}
                if (isinstance(p, dict) and isinstance(p.get("repository"), str) and p["repository"] in repos
                        and row["source"] == "writer/" + p["repository"]
                        and row["id"] == factory.identity(row["source"], row["key"])
                        and p.get("state") == "accepted" and p.get("candidate") == p.get("after")):
                    accepted[row["id"]] = p.get("after")
                continue
            if row["source"] != "queue-lifecycle" or row.get("_prior"):
                continue
            try:
                subject = data["subject"]
                transition = row["kind"] == "QueueTransitionRecorded"
                if not transition and (row["kind"] != "QueueObservationRecorded" or data.get("action") != "preparation"):
                    continue
                if subject not in subjects and not (subject is None and transition):
                    continue
                parent, = row["inputs"]
                if (row["id"] != factory.identity(row["source"], row["key"])
                        or not re.fullmatch("[0-9a-f]{40}", data["revision"])
                        or not re.fullmatch("[0-9a-f]{64}", data["journalSha256"])
                        or accepted.get(parent) != data["revision"]):
                    raise ValueError
                item = dict(stream=stream, event=row["id"], landing=parent,
                            **factory.fields(data, "subject revision journalSha256"))
                if transition:
                    valid = {"open", "held"} if subject is None else queue_state.ALL_STATES | {"dead-letter", None}
                    # An initial registration can establish the default queued
                    # state without asking the transition engine to update it.
                    initial = subject is not None and data["before"] is None and data["after"] == "queued"
                    if (data["before"] not in valid or data["after"] not in valid or data["after"] is None
                            or not isinstance(data["operations"], list) or not data["operations"] and not initial):
                        raise ValueError
                    operations = []
                    for op in data["operations"]:
                        if (op["actor"] not in queue_state.RULES[op["event"]].actors
                                or (op["event"] in ("hold", "resume")) != (subject is None)):
                            raise ValueError
                        if (("step" in op and op["step"] not in queue_state.STEPS)
                                or ("phase" in op and op["phase"] not in queue_state.PHASES)
                                or ("superseded" in op and op["superseded"] is not True)):
                            raise ValueError
                        operations.append(factory.fields(op, "actor event phase step superseded"))
                    item.update(scope="global" if subject is None else "entry", operations=operations,
                                before=data["before"], after=data["after"])
                else:
                    if (data["state"] not in early_setup.OPEN | early_setup.TERMINAL
                            or not re.fullmatch("[0-9a-f]{64}", data["generation"])):
                        raise ValueError
                    item.update(scope="preparation", state=data["state"], generation=data["generation"])
                out.append(item)
            except (KeyError, TypeError, ValueError):
                on_gap(stream, row)
    return out


def attach_work(report):
    """Keep reuse and conflicting claims out of the per-turn write count."""
    actions = defaultdict(list)
    for result in report["results"]:
        if result["origin"] != "attributed" or result["state"] != "matched":
            continue
        request, = [r for r in result["requesters"] if r["action"] in ("write", "resubmit")]
        selection, = request["turns"]
        actions[request["stream"], selection].append(dict(
            **factory.fields(result, "job receipt sourceCommit status"), resolution=request["event"]))
    for turn in report["clients"]["observations"]:
        turn["work"] = actions[turn["stream"], turn["event"]]


def by_leg(report):
    bound = defaultdict(list)
    for turn in report["clients"]["observations"]:
        if turn.get("controllerBound"):
            bound[turn["stream"], turn.get("legBinding")].append(turn)
    return bound
