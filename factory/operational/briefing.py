"""Publish and verify the inputs to an opt-in Factory briefing. Never save rendered answers."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import time

from factory import run
from factory.base.refs import encoded, key, OID
from factory.commands import now
from records import layout
from factory.operational import activity, activity_events, attempt_history, database, disclosure, local, local_inputs
from factory.operational.job_order import Order
from factory.operational import local_views as views, observe, project, source

WIP = "wip: another session's files"


def _origins(scope, last):
    """A path at an immutable head has one last change. Keep only the WIP distinction from its subject."""
    rows = {}
    for head, paths in last.items():
        for path, (commit, subject) in paths.items():
            job = layout.job_id_of(path)
            if not project._match(project.JOB, job) or not project._match(OID, commit):
                continue
            form = "flat" if path == layout.job_rel(job) else "shards"
            if path == layout.job_rel(job, form):
                rows[scope + ":" + key([head, path])] = encoded(dict(
                    type="job_origins", version=1, scope=scope, head=head, job=job, form=form, commit=commit, wip=subject == WIP))
    return rows


def _last(scope, rows, heads):
    accepted = {}
    for name, raw in rows.items():
        row = json.loads(raw)
        if (row["type"] != "job_origins" or row["version"] != 1 or row["scope"] != scope
                or not project._match(project.JOB, row["job"]) or row["form"] not in ("flat", "shards")
                or not project._match(OID, row["commit"]) or type(row["wip"]) is not bool or row["head"] not in heads):
            raise database.Error("bad-briefing")
        path = layout.job_rel(row["job"], row["form"])
        if name != scope + ":" + key([row["head"], path]):
            raise database.Error("bad-briefing")
        accepted.setdefault(row["head"], {})[path] = (row["commit"], WIP if row["wip"] else "")
    return accepted


def _rows(db, scope):
    return {table: dict(db.execute(f"SELECT key,doc FROM {table} WHERE key>=? AND key<? ORDER BY key",
                                   (scope + ":", scope + ";"))) for table in database.briefing_tables(db)}


def _digest(docs):
    # Preserve the original digest for readers in older checkouts. The optional
    # order index has a separate binding in the same transaction.
    return key({k: v for k, v in docs.items() if k != "job_order"})


def prepare(root, scope, last, owners):
    briefs, runs = activity.read(root)
    facts = {scope + ":" + tree: encoded(dict(type="result_owners", version=1, scope=scope, first=first,
                                             tree=tree, additional=additional))
             for (first, tree), additional in owners.items()}
    return dict(activity.project(scope, root, briefs, runs), job_origins=_origins(scope, last), result_owners=facts)


def _owners(scope, docs):
    for name, raw in docs.items():
        doc = json.loads(raw)
        if (doc["type"] != "result_owners" or doc["version"] != 1 or doc["scope"] != scope
                or not all(project._match(OID, doc[k]) for k in ("first", "tree"))
                or name != scope + ":" + doc["tree"] or type(doc["additional"]) is not bool):
            raise database.Error("bad-briefing")
        yield (doc["first"], doc["tree"]), doc["additional"]


def publish(db, scope, docs, header, stamp, *, verified=None, fixed_inputs=None):
    """Join the three observations to the same SQLite commit. The ledger position is a separate input."""
    saved = json.loads(header)
    published = dict(type="briefing_cuts", version=1, scope=scope, instance=saved["instance"],
                     observed=saved["observed"], verified=verified or saved["observed"], local=key(saved),
                     stamp=stamp, digest=_digest(docs), order_digest=key(docs["job_order"]), fixed_inputs=fixed_inputs)
    after = dict(docs, briefing_cuts={scope + ":": encoded(published)})
    views.replace(db, _rows(db, scope), after, tables=database.BRIEFING_TABLES)


def _cut(db, scope):
    row = db.execute("SELECT doc FROM briefing_cuts WHERE key=?", (scope + ":",)).fetchone()
    if not row:
        return None
    data = json.loads(row[0])
    if (not isinstance(data, dict) or data.get("type") != "briefing_cuts" or data.get("version") != 1 or data.get("scope") != scope
            or type(data.get("verified")) not in (int, float) or not project._when(data["verified"])
            or not all(project._match(project.SHA, data.get(k)) for k in ("local", "stamp", "digest"))):
        raise database.Error("bad-briefing")
    return data


def rechecked(db, scope, previous, stamp, at, max_age):
    """Only renew the check time for a quiet follower. Never redate an observation or redraw it on a timer."""
    cut = _cut(db, scope)
    if not cut or cut["local"] != key(previous) or cut["stamp"] != stamp:
        raise database.Error("inputs-changed")
    if at - cut["verified"] >= max_age / 2:
        db.execute("UPDATE briefing_cuts SET doc=? WHERE key=?", (encoded(dict(cut, verified=at)), scope + ":"))


def _covers(position, writer):
    return position and writer and all(position[k] == writer[k] for k in project.POSITION)


def summary(db, repo, root, restricted):
    scope = local.scope_of(root, repo)
    cut, saved = _cut(db, scope), local.header(db, scope)
    position = activity_events.position(db, repo)
    state = "observed" if cut and saved and cut["local"] == key(saved) else "briefing-unread"
    info = dict(state=state, through=position and position["seq"])
    if state == "observed":
        info["verified_at"] = cut["verified"]
    if not restricted:
        for table in (*database.briefing_tables(db), "brief_events", "run_events"):
            if table == "briefing_cuts":
                continue
            if table == "job_order" and (not cut or "order_digest" not in cut):
                info[table] = 0
                continue
            prefix = repo if table in database.EVENT_TABLES else scope
            n = db.execute(f"SELECT COUNT(*) FROM {table} WHERE key>=? AND key<?", (prefix + ":", prefix + ";")).fetchone()[0]
            info[table] = max(0, n - 1) if table == "briefs" else n
    return info


def _snapshot(cfg, root, repo, scope):
    with database.reader(cfg) as db:
        db.execute("BEGIN")
        if not database.has_briefing(db) or not database.has_local(db):
            raise database.Error("briefing-unread")
        cut, saved = _cut(db, scope), local.header(db, scope)
        if not cut or not saved or cut["local"] != key(saved):
            raise database.Error("briefing-unread")
        if not local._bound(saved, local._anchor(db, repo)) or local.discards(db, scope):
            raise database.Error("inputs-changed")
        position = project.get(db, "positions", repo)
        if not _covers(activity_events.position(db, repo), position):
            raise database.Error("activity-behind")
        observed = views.snapshot(db, scope)
        jobs = {views.decode("jobs_by_state", scope, raw)["job"] for raw in observed["jobs_by_state"].values()}
        attempts = attempt_history.stored_stamp(db, scope, jobs=jobs)
        rows = _rows(db, scope)
        db.execute("COMMIT")
    rows.pop("briefing_cuts")
    if _digest(rows) != cut["digest"] or key(observed) != saved["fingerprint"]:
        raise database.Error("bad-briefing")
    if "order_digest" not in cut:
        rows.pop("job_order", None)  # An older writer may have left a previous index behind.
    elif "job_order" not in rows or key(rows["job_order"]) != cut["order_digest"]:
        raise database.Error("bad-briefing")
    heads = tuple(doc["head"] for raw in observed["workspace_heads"].values()
                  if (doc := views.decode("workspace_heads", scope, raw))["kind"] == "queue")
    if len(heads) != saved["heads"]:
        raise database.Error("bad-briefing")
    return cut, saved, position, rows, observed["jobs_by_state"], (scope, jobs, attempts), heads


def _same_inputs(root, position, head):
    """Do not lose a verified read just because another workspace prepared a submission."""
    if head["journal"] != head["tip"] or head["line"] != position["line"]:
        return False
    if _covers(position, head):
        return True
    # Bound any additional work, including a sparse sequence. Never advance a cursor from a query.
    if not 0 < head["seq"] - position["seq"] <= 32:
        return False
    through = None
    relevant = source.ACTIONS | activity_events.KINDS | (source.DESCRIPTORS - {"SubmissionSatisfied"})
    for through, event in source.transitions(root, position, head, kinds=relevant):
        if event is not None:
            return False
    return _covers(through, head)


def _ready(root, cfg, repo, tracker, saved, cut, position, attempts, *, original=None):
    status = local._coverage(dict(saved, observed=cut["verified"]), cfg.max_age_seconds, now=time.time())
    if status["state"] != "observed":
        raise database.Error(status["state"])
    head = source.pin(root, position)
    if head["repository"] != repo or not _same_inputs(root, position, head):
        raise database.Error("writer-behind")
    inputs = tracker.probe()
    scope, jobs, digest = attempts
    recheck = original is None and inputs.fixed_inputs and inputs.fixed_inputs == cut.get("fixed_inputs")
    if (inputs.stamp != saved["stamp"] and not recheck) or attempt_history.live_stamp(scope, inputs.state, jobs) != digest:
        raise database.Error("inputs-changed")
    stamp = activity.stamp(root)
    if original is not None and stamp != cut["stamp"]:
        # A watcher can rewrite a record without changing a single field of the report.
        if (json.dumps(activity.read(root), ensure_ascii=False) != json.dumps(original, ensure_ascii=False)
                or stamp != activity.stamp(root)):
            raise database.Error("inputs-changed")
    return inputs, stamp


def _check_jobs(scope, records, work):
    """Rejoin only at the same job order, owner, state, source and reason. All volatile detail stays live."""
    if len(records) != len(work["jobs"]):
        raise database.Error("jobs-changed")
    for raw, row in zip(records.values(), work["jobs"], strict=True):
        doc = views.decode("jobs_by_state", scope, raw)
        if (doc["job"] != views.job_name(row["id"]) or doc["state"] != row["state"] or doc["source"] != row.get("source")
                or doc["result_head"] != (row.get("result") or {}).get("commit")
                or doc["explanation"] != key(row.get("why"))):
            raise database.Error("jobs-changed")


def _differences(candidate, reference):
    diffs = []
    for name, options in (("text", {}), ("full", dict(full=True)), ("json", dict(as_json=True))):
        if run.render(candidate, **options) != run.render(reference, **options):
            diffs.append(name)
    if [s for s in candidate.lines if s.startswith("needs a person")] != [
            s for s in reference.lines if s.startswith("needs a person")]:
        diffs.append("warnings")
    if (candidate.code, candidate.next) != (reference.code, reference.next):
        diffs.append("exit")
    return diffs


def _answer(root, cfg, repo, tracker, compare):
    scope = local.scope_of(root, repo)
    at = datetime.now(timezone.utc)
    start = time.monotonic()
    cut, saved, position, rows, records, attempts, heads = _snapshot(cfg, root, repo, scope)
    tracker.result_owners.update(_owners(scope, rows.pop("result_owners")))
    inputs, stamp = _ready(root, cfg, repo, tracker, saved, cut, position, attempts)
    # Evaluate current heads and runner notices once. Bind every subsequent check
    # to this exact reading, even when all projected job states remain unchanged.
    current = dict(saved, stamp=inputs.stamp)
    last = _last(scope, rows.pop("job_origins"), set(heads))
    order = Order(scope, rows.pop("job_order", {}))
    briefs, runs = activity.read(root)
    # Accept an earlier watcher rewrite only when every projected field still agrees.
    # Unprojected fields, such as the session name, come from this stable live reading.
    try:
        queue, active = activity.overlay(scope, root, briefs, runs, rows)
    except database.Error:
        if stamp != cut["stamp"]:
            raise database.Error("inputs-changed") from None
        raise
    if stamp != cut["stamp"] and stamp != activity.stamp(root):
        raise database.Error("inputs-changed")
    checked = dict(cut, stamp=stamp)
    with now.live_checks(at, root=root) as checks:
        begin_jobs = time.monotonic()
        work = observe.briefing(root, inputs.heads, at=at.timestamp(), sides=inputs.changes, last=last, order=order)
        _check_jobs(scope, records, work)
        end_jobs = time.monotonic()
        live = checks()
    candidate = now.assemble(queue, work, active, live)
    _ready(root, cfg, repo, tracker, current, checked, position, attempts, original=(briefs, runs))
    end = time.monotonic()
    if compare:
        original = observe.briefing(root, inputs.heads, at=at.timestamp())
        reference_end = time.monotonic()
        reference = now.assemble(briefs, original, runs, live)
        diffs = _differences(candidate, reference)
        _ready(root, cfg, repo, tracker, current, checked, position, attempts, original=(briefs, runs))
    with database.reader(cfg) as db:
        db.execute("BEGIN")
        end_cut = _cut(db, scope)
        latest = project.get(db, "positions", repo)
        if (not end_cut or dict(end_cut, verified=cut["verified"], stamp=cut["stamp"]) != cut or local.header(db, scope) != saved
                or local.discards(db, scope) or project.get(db, "gaps", repo)
                or not _covers(activity_events.position(db, repo), latest)):
            raise database.Error("inputs-moved")
    if not _covers(latest, position) and not _same_inputs(root, position, dict(latest, tip=latest["journal"])):
        raise database.Error("inputs-moved")
    if not compare:
        return candidate
    return dict(state="different" if diffs else "agrees", differences=diffs, briefing=True, through=position["seq"],
                candidate_ms=round((end - start) * 1000, 1), candidate_jobs_ms=round((end_jobs - begin_jobs) * 1000, 1),
                reference_jobs_ms=round((reference_end - end) * 1000, 1))


def read(root, *, compare=False):
    """The ordinary Factory read remains independent. Never emit a partial or out-of-policy briefing."""
    try:
        policy = disclosure.read(root)
        if policy.restricted:
            return {"state": "withheld"}
        with local_inputs.Tracker(root) as tracker:
            result = _answer(root, database.config(root), source.repository(root), tracker, compare)
        if disclosure.read(root).stamp != policy.stamp:
            return {"state": "policy-changed"}
        return result
    except database.Error as error:
        return {"state": str(error)}
    except disclosure.Unavailable:
        return {"state": "policy-unavailable"}
    except (source.Gap, source.Unavailable):
        return {"state": "source-unavailable"}
    except (Exception, SystemExit):
        # Live providers can include case names or untrusted diagnostic text in their exception.
        return {"state": "briefing-unavailable"}
