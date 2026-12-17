"""Join job submissions to observed turns or the earlier run-level queue history."""
from collections import Counter, defaultdict
import re

from . import bundle, digest, encode, files
from .turn_protocol import identity


JOB_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}")


def by_run(git):
    """Return queue context through launch, excluding later amendments and resumed legs.

    Jobs without a turn keep this run-level context. A later submissionTurn
    belongs to the individual job and cannot be inferred from these events.
    Early setup can name its run without the ordinary single- prefix.
    """
    import brief_lifecycle
    from viewer_snapshot import watcher_history

    def _name(value):
        return isinstance(value, str) and brief_lifecycle.RUN.fullmatch(value) is not None

    records = watcher_history.journal(git, allow_absent=True)
    additions = Counter()
    history, owners, launches = defaultdict(list), defaultdict(set), {}
    for record in records:
        row = record.row
        action, name, run = row["action"], row.get("name"), row.get("run")
        if action == "preparation" and row.get("state") != "running":
            continue
        if action == "set" and "definitionSha256" not in row:
            continue
        if action not in ("add", "move", "set", "start", "preparation"):
            continue
        event = dict(action=action, sequence=record.sequence, time=brief_lifecycle._date(row.get("time")),
                     locator=record.locator, sha256=record.sha256)
        if action in ("add", "move", "set"):
            if not _name(name):
                continue
            if action == "add":
                additions[name] += 1
            if row.get("position") in ("before", "after", "first", "last"):
                event["position"] = row["position"]
            if _name(row.get("other")):
                event["other"] = row["other"]
            if type(row.get("index")) is int and row["index"] >= 0:
                event["index"] = row["index"]
            digest = row.get("definitionSha256")
            if "definitionSha256" in row:
                if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
                    history[name].append(None)
                    continue
                event["definitionSha256"] = digest
            history[name].append(event)
        elif _name(run):
            event["run"] = run
            if action == "preparation":
                event["state"] = "running"
            events = [*history[name], event] if _name(name) else []
            keys = (run, "single-" + run) if action == "start" else (run,)
            for key in keys:
                owners[key].add((name if _name(name) else None, run))
                launches.setdefault(key, dict(brief=name, events=events))
    return {key: launch for key, launch in launches.items()
            if len(owners[key]) == 1 and (events := launch["events"])
            and additions[launch["brief"]] == 1 and all(e and e["time"] for e in events)
            and events[0]["action"] == "add"}


def _submission(job):
    """A local claim on a work cycle. Receipt and session names stay private."""
    turn = job.get("submissionTurn")
    if "submissionTurn" not in job and "submissionThreadSha256" not in job:
        return None
    run = job.get("run")
    if (type(turn) is not dict or set(turn) != {"leg", "cycle", "sessionSha256"}
            or any(type(turn[k]) is not int or not 1 <= turn[k] <= 999999999 for k in ("leg", "cycle"))
            or not isinstance(run, str) or not JOB_ID.fullmatch(run)
            or job.get("invalid", False) is not False or job.get("withheld", False) is not False):
        raise ValueError("invalid job submission turn")
    if turn["sessionSha256"] is not None:
        bundle.unhex(turn["sessionSha256"])
    if "submissionThreadSha256" in job:
        bundle.unhex(job["submissionThreadSha256"])
        if turn["sessionSha256"] is None:
            raise ValueError("thread commitment without a submitting session")
    return (identity("run", run), turn["leg"], turn["cycle"]), job.get("submissionThreadSha256")


def _portable(sources, claims):
    slots = defaultdict(list)
    for i, link in enumerate(sources):
        if link:
            slots[link[0]].append((i, link[1]))
    for claim, _ in claims:
        if not claim:
            yield dict(Err="Unbound")
            continue
        key, context = claim
        choices = slots[key]
        if not choices:
            yield dict(Err="Missing")
        elif len(choices) > 1:
            yield dict(Err="Ambiguous")
        else:
            (i, expected), = choices
            if context is None or expected is None:
                yield dict(Err="Unreadable")
            elif context != expected:
                yield dict(Err="Conflict")
            else:
                yield dict(Ok=i)


def submissions(jobs, rows, baseline, index, *, report=None):
    """Link the pinned capture once. Without an edited report, assess original support only."""
    path, pin = jobs
    bundle.unhex(pin)
    history, _ = files.load(path, pin)
    facts = history["jobs"]
    if (not facts or type(facts) is not list or digest(encode(history)) != pin
            or any(type(f.get("id")) is not str or not JOB_ID.fullmatch(f["id"]) for f in facts)
            or [f["id"] for f in facts] != sorted({f["id"] for f in facts})):
        raise ValueError("expected a canonical ordered job history")

    keys, contexts = {}, {}

    def link(key, thread):
        return keys.setdefault(key, len(keys)), contexts.setdefault(thread, len(contexts)) if thread else None

    sources, claims = [], []
    sessions, threads = {}, {}
    for row in rows:
        launch = row["request"]["launch"]
        sources.append(link((launch["run"], launch["leg"], launch["cycle"]), row["thread"])
                       if launch and launch["kind"] == "cycle" else None)
    for fact in facts:
        marker = _submission(fact)
        if marker and (thread := marker[1]) is not None:
            # Both names derive from the same submitted session. An older
            # capture with only one name cannot inherit a thread this way.
            session = fact["submissionTurn"]["sessionSha256"]
            if (sessions.setdefault(thread, session) != session
                    or threads.setdefault(session, thread) != thread):
                raise ValueError("inconsistent submission session and thread commitments")
        claims.append((link(*marker) if marker else None, fact.get("status") == "passed"))
    survey = report.get("survey") if report is not None else None
    if index:
        matches, totals = index.query({"PromptOrigins": [sources, claims, bool(survey)]})
    else:
        matches, totals = _portable(sources, claims), None

    reasons = dict(Unbound="no recorded turn", Missing="cycle absent", Ambiguous="ambiguous cycle",
                   Unreadable="missing thread commitment", Conflict="different thread")
    missing, linked = defaultdict(list), []
    weights = Counter()
    passed = Counter()
    for n, (job, match) in enumerate(zip(facts, matches, strict=True), 1):
        if "Err" in match:
            missing[reasons[match["Err"]]].append(n)
            continue
        i = match["Ok"]
        row = report["rows"][i] if report is not None else None
        if baseline[i][0] != "recorded":
            state = "unsupported"
        else:
            state = "retained" if row is None or row["outcome"] == "recorded" else "lost"
            weights[i + 1] += 1
            passed[i + 1] += job.get("status") == "passed"
        linked.append(dict(job=n, status=job.get("status"), turn=i + 1, context=state,
                           cause=(row["blockedBy"] or i + 1) if state == "lost" else None))
    counts = Counter(item["context"] for item in linked)
    summary = {key: counts[key] for key in ("retained", "lost", "unsupported")}
    summary.update(total=len(facts), linked=len(linked), sourceGaps=history["sourceGaps"],
                   lostPasses=sum(x["context"] == "lost" and x["status"] == "passed" for x in linked),
                   missingResults=sum(not f.get("status") for f in facts))
    result = dict(schema="factory-turn-submissions/v1", historySha256=pin, summary=summary,
                  rows=linked, unlinked=dict(missing))
    if survey:
        # Reconcile the reverse graph projection with the independent
        # forward reply survey, including multiple jobs on the same turn.
        losses = survey["lostReplies"]

        def count(i):
            return [sum(weights[t] for t in losses[i]), sum(passed[t] for t in losses[i])]

        if totals is None:
            totals = [count(i) for i in range(len(losses))]
        else:
            check = {len(losses) - 1, *range(0, len(losses), 32)}
            check.update(i for i, r in enumerate(report["rows"]) if r["outcome"] == "fresh")
            if len(totals) != len(losses) or any(totals[i] != count(i) for i in check):
                raise ValueError("submitted job counts disagree with the prompt survey")
        result["survey"] = [dict(lost=n, lostPasses=p) for n, p in totals]
    return result
