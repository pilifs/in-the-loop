"""Install a checked baseline while its former owners are fenced. Import historical observations without dispatch."""

import contextlib
import fcntl
import hashlib
import json
from pathlib import Path
import sys

import checkpoint
from commit_writer import BASE, LINE, WriterError, key
import operation_events
import promotion
import queue_lock
import queue_state
import run_common
import writer_attention
import writer_runs
import writer_shadow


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
    from assembly_records import collector_lock

    shared = Path(run_common.store(root) or root / "verification/.state")
    with contextlib.ExitStack() as stack:
        stack.enter_context(queue_lock.writer(root))
        stack.enter_context(collector_lock(shared / "assembly-writer"))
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
    if not (record := base.get("migration")):
        return None
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
        identity = key([base["repository"], "import", base["after"]])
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
                    expected=0,
                )
        writer_attention.observe(authority, {}, record["watch"], {})
        writer_attention.record_interventions(authority, record["operations"])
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
                    "source": authority.ref(BASE),
                    "inventory": key(record["shadow"]),
                    "entries": len(record["entries"]),
                    "historicalDeliveries": 0,
                },
                [],
            )
    return identity


def install(services, authority, base, repository=None, binding_index=None):
    root = authority.root
    if queue_state.watcher_root(root) != root.resolve():
        raise WriterError("initialize the authority from its integration workspace")
    if authority.ref(BASE):
        installed = authority.initialize(base, repository, binding_index)
    else:
        record = preparation(services, authority, base)
        with old_writers(services, root):
            selected = checkpoint.resolve(services, "@-")
            if selected["commit"] != base or selected["conflict"] or run_common.working_parents(root) != [base]:
                raise WriterError("the checked integration parent changed before cutover")
            if record["queueStamp"] != queue_stamp(root) or record["legacyIntents"] != legacy_intents(services):
                raise WriterError("queue or remote intents moved during preparation. Retry from the current boundary")
            installed = authority.initialize(base, repository, binding_index, migration=record)
    return {
        "repository": installed["repository"],
        "commit": authority.ref(LINE),
        "mode": authority.mode(),
        "import": import_baseline(authority),
        "inventory": key(installed.get("migration", {}).get("shadow")),
    }
