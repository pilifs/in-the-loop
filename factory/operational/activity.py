"""Current brief and run facts, anchored to this checkout and the watcher's checkout.

Only the existing aggregate readers see the records. Names join by digest. Display text, paths,
sessions and settings stay with the live answer, even when a stored observation agrees.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import stat

from factory.base.refs import encoded, key
from factory.briefs import brief_queue, queue_state, single_run
from factory.operational import database, local_views, project as checks


@contextmanager
def _guard(reason="activity-unavailable"):
    """Never surface a path, queue detail or rejected field in a diagnostic."""
    try:
        yield
    except (Exception, SystemExit):
        raise database.Error(reason) from None


def _roots(root):
    root = root.resolve(strict=True)
    watcher = queue_state.watcher_root(root)
    # queue.view prefers a queue in this checkout. runs.known always uses the watcher.
    return root, root if (root / brief_queue.QUEUE).is_file() else watcher, watcher


def _require(ok):
    if not ok:
        raise ValueError


def _metadata(path, *, directory=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if directory:
        _require(stat.S_ISDIR(info.st_mode))
    else:
        _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _inputs(root):
    """Track replacements by inode and times. Never follow a redirected run or journal."""
    checkout, queue, watcher = _roots(root)
    watched, files = {}, {}

    def file(path):
        files[path] = _metadata(path)
        if files[path] is None:
            while not path.parent.is_dir():
                path = path.parent
        watched[path] = None

    for place in dict.fromkeys((checkout, watcher)):
        _metadata(place / "llm-dlc", directory=True)
        folder = (place / brief_queue.QUEUE).parent
        exists = _metadata(folder, directory=True)
        if place in (checkout, queue):
            file(place / brief_queue.QUEUE)
        if place == queue:
            kinds = place / brief_queue.KINDS
            _metadata(kinds.parent, directory=True)
            file(kinds)
        if exists and place in (queue, watcher):
            watched[folder] = None  # A new run can appear even without a queue update.
            for entry in sorted(p for p in folder.iterdir() if p.name.startswith("single-")):
                mode = entry.lstat().st_mode
                _require(not stat.S_ISLNK(mode))
                if stat.S_ISDIR(mode):
                    file(entry / "watch.json")
                    if place == queue:
                        file(single_run.session_costs.journal_path(entry))
    return (checkout, queue, watcher), list(watched), files


def paths(root: Path) -> list[Path]:
    with _guard():
        return _inputs(root)[1]


def stamp(root: Path) -> str:
    """PID exit or the disappearance of a workspace can change an answer without touching a record."""
    with _guard():
        roots, _, files = _inputs(root)
        _require(files[roots[1] / brief_queue.QUEUE] is not None)
        live = [[(key(row["name"]), row["running"], "needs" in row) for row in single_run.known_runs(place)]
                for place in dict.fromkeys(roots[1:])]
        return key([list(map(str, roots)), [(str(path), info) for path, info in files.items()], live])


def read(root: Path) -> tuple[dict, list]:
    with _guard():
        (_, queue, watcher), _, files = _inputs(root)
        path = queue / brief_queue.QUEUE
        # queue_state.read treats a missing file as a new queue. It cannot prove an empty observation.
        _require(files[path] is not None)
        answer = brief_queue.describe(queue), single_run.known_runs(watcher)
        _require(_metadata(path) == files[path])
        return answer


def _name(value):
    _require(isinstance(value, str) and 0 < len(value) <= 256)
    return key(value)


def _costs(costs):
    out = {}
    for phase, fields in costs.items():
        _require(phase in queue_state.PHASES and set(fields) in ({"usd", "turns"}, {"usd", "turns", "unknownTurns"}))
        _require(type(fields["usd"]) in (float, int) and 0 <= fields["usd"] < 10**12)
        for field in ("turns", "unknownTurns"):
            _require(type(fields.get(field, 0)) is int and 0 <= fields.get(field, 0) <= fields["turns"] < 2**63)
        out[phase] = fields
    return out


def _brief(row, aside):
    state = row["state"]
    due = None if aside else row["nextStep"]
    _require(state in queue_state.ALL_STATES and (due is None or due in queue_state.STEPS))
    early = row.get("earlySetup")
    _require(early in (None, "yes", "no"))
    phases = {}
    for phase, value in row["runs"].items():
        _require(phase in queue_state.PHASES)
        name, status = value, None
        if not aside:
            name, separator, status = value.removesuffix(")").rpartition(" (")
            _require(value.endswith(")") and separator and status in ("none", "running", "stopped"))
        phases[phase] = dict(run=_name(name), state=status)
    _require(all(type(row.get(flag, False)) is bool for flag in ("holdAfter", "pendingAdmission")))
    return dict(state=state, nextStep=due, aside=aside, phases=phases, costs=_costs(row.get("costs", {})),
                parked=bool(row.get("parked")), earlySetup=early, holdAfter=row.get("holdAfter", False),
                pendingAdmission=row.get("pendingAdmission", False))


def project(scope: str, root: Path, briefs: dict, runs: list) -> dict:
    """The root pin also covers an empty pair of source lists."""
    with _guard("activity-changed"):
        _require(checks._match(local_views.SCOPE, scope))
        roots = _roots(root)
        path = roots[1] / brief_queue.QUEUE
        _require(briefs["queueFile"] == str(path) and _metadata(path) is not None)
        rows = {"briefs": {}, "runs": {}}

        def put(table, identity, **fields):
            name = scope + ":" + identity
            doc = encoded(dict(type=table, version=1, scope=scope, id=identity, **fields))
            _require(name not in rows[table] and len(doc) <= 16384)
            rows[table][name] = doc

        put("briefs", "queue", roots=key(list(map(str, roots))), held=bool(briefs.get("hold")),
            current=_name(briefs["current"]) if briefs.get("current") else None,
            turns=key([_name(v) for v in briefs.get("turns", {}).values()]),
            attention=key([_name(item["run"]) for item in briefs["needsAPerson"]]))
        for group in ("queue", "deadLetter"):
            for i, row in enumerate(briefs[group]):
                put("briefs", _name(row["name"]), order=i, **_brief(row, group == "deadLetter"))
        for i, row in enumerate(runs):
            _require(type(row["running"]) is bool and all(checks._when(row[k]) for k in ("started", "ended")))
            put("runs", _name(row["name"]), order=i, running=row["running"], started=row["started"],
                ended=row["ended"], needs="needs" in row)
        return rows


def overlay(scope, root, briefs, runs, rows):
    """Verify every stored byte against checked live facts before using it. Keep the provider's JSON order."""
    with _guard("activity-changed"):
        expected = project(scope, root, briefs, runs)
        _require(all(rows[table] == docs for table, docs in expected.items()))

        def stored(table, row):
            return json.loads(rows[table][scope + ":" + _name(row["name"])])

        def brief(row):
            doc = stored("briefs", row)
            out = dict(row, state=doc["state"])
            if not doc["aside"]:
                out["nextStep"] = doc["nextStep"]
                out["runs"] = {phase: f"{name.rpartition(' (')[0]} ({doc['phases'][phase]['state']})"
                               for phase, name in row["runs"].items()}
            for field in ("holdAfter", "pendingAdmission", "earlySetup"):
                if field in row:
                    out[field] = doc[field]
            if "costs" in row:
                out["costs"] = {phase: {k: doc["costs"][phase][k] for k in fields}
                                for phase, fields in row["costs"].items()}
            return out

        def run(row):
            doc = stored("runs", row)
            return dict(row, running=doc["running"], started=doc["started"], ended=doc["ended"])

        return (dict(briefs, queue=[brief(row) for row in briefs["queue"]],
                     deadLetter=[brief(row) for row in briefs["deadLetter"]]), [run(row) for row in runs])
