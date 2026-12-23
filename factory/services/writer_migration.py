"""Install a checked baseline while its former owners are fenced. Import historical observations without dispatch."""

import contextlib
import fcntl
import hashlib
import json
import os
import sqlite3
import tempfile
from pathlib import Path
import sys

import artifacts
import checkpoint
from factory.landing.commit_writer import BASE, LINE, PREFIX, WriterError, key
from factory.landing.writer_ledger import Ledger
import operation_events
import promotion
import queue_lock
from factory.briefs import queue_state
import run_common
from factory.briefs import writer_attention
from factory.briefs import writer_runs
from factory.landing import writer_shadow


def legacy_intents(services):
    """Use the recorded request/result pair. A later tip alone cannot certify an individual past push."""
    rows = []
    folder = services.state.STATE / "checkpoints"
    for path in sorted(folder.glob("*.intent.json")):
        target = path.name.removesuffix(".intent.json")
        doc = json.loads(path.read_bytes())
        result = checkpoint.receipt_path(services, target)
        closed = result.is_file() and json.loads(result.read_bytes()).get("after") == target
        rows.append(
            {
                "kind": "checkpoint",
                "before": doc.get("before"),
                "target": target,
                "state": "confirmed" if closed else "awaiting remote reconciliation",
                "inputSha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    for path in sorted(promotion.releases(services).glob("*-*.json")):
        doc = json.loads(path.read_bytes())
        if doc.get("schema") == promotion.STATE_SCHEMA and doc.get("stage") not in ("promoted", "superseded"):
            rows.append(
                {
                    "kind": "promotion",
                    "before": doc["base"],
                    "target": doc["commit"],
                    "state": doc["stage"],
                    "inputSha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    return rows


def queue_stamp(root):
    path = root / queue_state.QUEUE
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def watch_state(data):
    state = data.get("watchSaid")
    if isinstance(state, str):
        state = json.loads(state)
    return state or {}


def preparation(services, authority, base):
    root = authority.root
    stamp = queue_stamp(root)
    data = queue_state.read(root)
    shadow = writer_shadow.inventory(services, base, queue_root=root)
    choices = {r["entry"] for r in shadow["queue"]["sourceChoices"]}
    entries = []
    for entry in data.get("entries", []):
        if entry.get("state") in ("done", "reported", "removed"):
            continue
        observation = {k: entry[k] for k in ("name", "generation", "runs", "done", "state") if k in entry}
        if entry.get("approvedBrief"):
            approved = writer_runs.brief_at(authority, root, entry, entry.get("generation"))
            writer_runs.brief_file(authority, approved)
            observation["approved"] = approved
        elif entry.get("copy") and entry["name"] not in choices:
            observation["approved"] = writer_runs.freeze_entry(authority, root, entry)
        entries.append(observation)
    provenance = operation_events.report(queue_state.journal_rows(root))
    return {
        "shadow": shadow,
        "queueStamp": stamp,
        "entries": entries,
        "watch": watch_state(data).get("jobActions", {}),
        "operations": provenance,
        "legacyIntents": legacy_intents(services),
    }


@contextlib.contextmanager
def old_writers(services, root):
    sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
    import immutable

    shared = Path(run_common.store(root) or root / "verification/.state")
    with contextlib.ExitStack() as stack:
        stack.enter_context(queue_lock.writer(root))
        stack.enter_context(immutable.checkout_lock(shared))
        stack.enter_context(services.state.Operation("writer-cutover", exclusive=True))
        # An operator can retry cutover if the existing dispatcher or remote transition is still at work.
        stack.enter_context(queue_state.queue_lock(root, "writer cutover", wait=0))
        for directory in (services.state.STATE / "checkpoints", promotion.releases(services)):
            directory.mkdir(parents=True, exist_ok=True)
            lock = stack.enter_context((directory / "lock").open("ab"))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise WriterError("finish the existing " + directory.name + " operation and retry cutover") from error
        yield


def import_baseline(authority):
    base = authority.baseline()
    if "migration" not in base:
        return None
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
        return import_record(ledger, base, authority.ref(BASE))


def import_id(base):
    return key([base["repository"], "import", base["after"]])


def import_record(ledger, base, descriptor):
    record = base["migration"]
    identity = import_id(base)
    if ledger.db.execute("SELECT 1 FROM events WHERE id=?", (identity,)).fetchone():
        return identity
    for entry in record["entries"]:
        if decision := entry.get("approved"):
            group = "brief/" + entry["name"]
            ledger.issue(
                base["repository"],
                key([base["after"], group, decision]),
                "ApproveBriefGeneration",
                group,
                decision,
                [],
                immediate=True,
                expected=0,
            )
    writer_attention.record_job_actions(ledger, base["repository"], {}, record["watch"])
    writer_attention.record_report(ledger, base["repository"], record["operations"])
    with ledger.transaction():
        for row in record["legacyIntents"]:
            ledger.fact(base["repository"], "LegacyRemoteIntentObserved", "remote/" + row["kind"], key(row), row)
        ledger.insert_event(
            {
                "schema": "itl-writer-event/v1",
                "id": identity,
                "kind": "BaselineImported",
                "repository": base["repository"],
                "aggregate": "writer/cutover",
                "revision": base["after"],
                "source": descriptor,
                "inventory": key(record["shadow"]),
                "entries": len(record["entries"]),
                "historicalDeliveries": 0,
            },
            [],
        )
    return identity


def selection_only(identity, generation, state, answer):
    """Accept old recorded choices or the precise new receipt for selection without an effect."""
    return (state == "recorded" and answer is None) or (
        state == "completed" and answer == {"state": "selected", "generation": generation, "command": identity}
    )


def archive_retired_ledger(path):
    """A pre-admission rollback leaves the cancelled commands and journal cursor on disk."""
    # A failed ref transaction can also leave a complete, undispatched baseline here.
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=0)) as db:
        db.execute("PRAGMA locking_mode=EXCLUSIVE")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise WriterError("existing writer ledger failed integrity check")
        cursor = db.execute("SELECT value FROM progress WHERE name='journal'").fetchone()
        if cursor:
            initial = db.execute(
                "SELECT json_extract(payload, '$.descriptor') FROM events WHERE kind='WriterInitialized'"
            ).fetchall()
            if initial != [cursor]:
                raise WriterError("existing writer ledger is beyond the initial baseline")
        elif db.execute("SELECT 1 FROM events LIMIT 1").fetchone():
            raise WriterError("existing writer ledger has events without a baseline")
        if db.execute("SELECT 1 FROM events WHERE kind='CommitLanded' LIMIT 1").fetchone():
            raise WriterError("existing writer ledger contains admitted commits")
        if db.execute("SELECT 1 FROM attempts LIMIT 1").fetchone():
            raise WriterError("existing writer ledger contains commit attempts")
        for identity, kind, generation, state, answer in db.execute(
            "SELECT id,kind,generation,state,answer FROM commands"
        ):
            if kind == "ContinueRun" and state == "cancelled":
                continue
            if kind not in ("ApproveBriefGeneration", "CancelRunGeneration") or not selection_only(
                identity, generation, state, json.loads(answer) if answer else None
            ):
                raise WriterError("existing writer ledger contains unretired commands")
        if db.execute("""SELECT 1 FROM deliveries WHERE consumer!='launch' OR state!='done'
                OR json_extract(detail, '$.state') IS NOT 'superseded' LIMIT 1""").fetchone():
            raise WriterError("existing writer ledger contains unsettled effects")
        # Close the WAL before moving the database. A busy reader prevents retirement.
        if db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise WriterError("could not close the previous writer journal")
    retired = Path(tempfile.mkdtemp(prefix="retired-", dir=path.parent))
    path.rename(retired / path.name)
    artifacts.fsync_dir(retired)
    artifacts.fsync_dir(path.parent)


def retire_orphan(path):
    """An exclusive Linux file lease fails even for a reader holding no SQLite lock."""
    import signal
    import stat

    shared = path.with_name(path.name + "-shm")
    others = [path, path.with_name(path.name + "-wal"), path.with_name(path.name + "-journal")]
    if not shared.exists() or any(os.path.lexists(other) for other in others):
        return
    if not stat.S_ISREG(shared.lstat().st_mode) or not hasattr(fcntl, "F_SETLEASE"):
        raise WriterError("cannot establish exclusive ownership of SQLite shared memory")
    fd = os.open(shared, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        # Block the break notification until the lease is dropped. A conflicting
        # open must wait and we refuse if the kernel has begun to break the lease.
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGIO})
        try:
            try:
                fcntl.fcntl(fd, fcntl.F_SETLEASE, fcntl.F_WRLCK)
            except OSError as exc:
                raise WriterError("SQLite shared memory is in use or cannot be leased") from exc
            if (any(os.path.lexists(other) for other in others)
                    or not os.path.samestat(os.fstat(fd), shared.lstat())
                    or fcntl.fcntl(fd, fcntl.F_GETLEASE) != fcntl.F_WRLCK):
                raise WriterError("SQLite files changed during orphan recovery")
            retired = Path(tempfile.mkdtemp(prefix="retired-", dir=path.parent))
            shared.rename(retired / shared.name)
            artifacts.fsync_dir(retired)
            artifacts.fsync_dir(path.parent)
        finally:
            os.close(fd)
            if signal.SIGIO not in old and signal.SIGIO in signal.sigpending():
                signal.sigtimedwait({signal.SIGIO}, 0)
            signal.pthread_sigmask(signal.SIG_SETMASK, old)
    except OSError as exc:
        raise WriterError("cannot retire SQLite shared memory safely") from exc


def prepare_ledger(authority, base, descriptor):
    """Build the complete baseline before the Git transaction selects the writer."""
    directory = authority.directory
    if authority.call("for-each-ref", "--format=%(refname)", PREFIX):
        raise WriterError("writer refs remain without a baseline. Recover the existing writer first")
    if (directory / "restore-intent").exists():
        raise WriterError("complete the pending writer restore before initialization")
    path = directory / "events.sqlite"
    with tempfile.TemporaryDirectory(dir=directory, prefix="initializing-") as temp:
        staged = Path(temp) / path.name
        with Ledger(staged) as ledger:
            authority.index_descriptor(ledger, base, descriptor)
            import_record(ledger, base, descriptor)
        if path.is_symlink():
            raise WriterError("refusing a symlink at the writer ledger")
        if path.exists():
            archive_retired_ledger(path)
        else:
            retire_orphan(path)
        if any(os.path.lexists(path.with_name(path.name + suffix)) for suffix in ("-wal", "-shm", "-journal")):
            raise WriterError("existing SQLite side files require writer recovery")
        # A competing file creator must not lose its ledger. The temporary link goes
        # away before the ref transaction makes this installation visible.
        os.link(staged, path)
        artifacts.fsync_dir(directory)


def install(services, authority, base, repository=None, binding_index=None):
    root = authority.root
    if queue_state.watcher_root(root) != root.resolve():
        raise WriterError("initialize the authority from its integration workspace")
    if authority.ref(BASE):
        installed = authority.initialize(base, repository, binding_index, existing_only=True)
        imported = import_baseline(authority)
    else:
        record = preparation(services, authority, base)
        with old_writers(services, root):
            selected = checkpoint.resolve(services, "@-")
            if selected["commit"] != base or selected["conflict"] or run_common.working_parents(root) != [base]:
                raise WriterError("the checked integration parent changed before cutover")
            if record["queueStamp"] != queue_stamp(root) or record["legacyIntents"] != legacy_intents(services):
                raise WriterError("queue or remote intents moved during preparation. Retry from the current boundary")
            with authority.effect_lock(exclusive=True):
                installed = authority.initialize(
                    base, repository, binding_index, migration=record, prepare_ledger=prepare_ledger
                )
            imported = import_id(installed)
    return {
        "repository": installed["repository"],
        "commit": authority.ref(LINE),
        "mode": authority.mode(),
        "import": imported,
        "inventory": key(installed.get("migration", {}).get("shadow")),
    }
