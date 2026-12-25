"""Back up a paused writer boundary and restore it without enabling effects or replacing an existing line."""

import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile

import artifacts
from capture_store import CaptureStore
from factory.landing.commit_writer import BASE, CONTROL, JOURNAL, LINE, PREFIX, WriterError, full_sha, key, path_scope
from factory.landing import landing_record
from factory.briefs import run_record

CONTROL_FILES = ("watch.json", "continue.md", "first.md", "messages.jsonl")


def controller_path(root, relative):
    parts = Path(relative).parts
    if parts == ("queue.json",):
        return Path(root) / "llm-dlc/loop-summaries/queue.json"
    if (
        len(parts) != 3
        or parts[0] != "runs"
        or parts[2] not in CONTROL_FILES
        or not run_record.NAME.fullmatch(parts[1])
    ):
        raise WriterError("unexpected controller recovery member")
    return run_record.Run(Path(root), parts[1]).dir / parts[2]


def reconcile_launches(authority):
    from factory.briefs.writer_runs import process_identity

    uncertain = []
    with authority.ledger() as ledger, ledger.transaction():
        for row in ledger.db.execute(
            "SELECT id FROM commands WHERE kind='ContinueRun' AND state IN ('launching','started')"
        ).fetchall():
            cmd = ledger.command(row[0])
            run = run_record.Run(authority.root, cmd["payload"]["run"])
            saved = run.read().get("loop") or {}
            if (
                saved.get("launchIntent") == cmd["id"]
                and saved.get("processIdentity")
                and saved["processIdentity"] == process_identity(saved.get("pid"))
            ):
                continue
            notice = {
                "state": "launch_unknown",
                "reservation": cmd["id"],
                "run": run.name,
                "reason": "restored controller has no matching live process identity",
            }
            ledger.answer(cmd["id"], "launch_unknown", notice)
            ledger.fact(
                authority.baseline()["repository"], "LaunchReconciliationNeeded", cmd["aggregate"], cmd["id"], notice
            )
            uncertain.append(cmd["id"])
    return uncertain


def file_hash(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def refs(authority):
    data = authority.call("for-each-ref", "--format=%(refname) %(objectname)", PREFIX)
    return dict(line.split(" ", 1) for line in data.decode().splitlines())


def backup(authority, destination, state_root=None):
    with authority.effect_lock(exclusive=True), CaptureStore().boundary(exclusive=True), authority.ledger() as witness:
        authority.reconcile(witness)
        version = witness.db.execute("PRAGMA data_version").fetchone()[0]
        return _backup(authority, destination, state_root, witness, version)


def _backup(authority, destination, state_root, witness, version):
    target = Path(destination).absolute()
    if target.exists() or target.is_relative_to(authority.root.resolve()):
        raise WriterError("choose a new backup directory outside the checkout")
    if authority.mode()["mode"] != "paused":
        raise WriterError("pause the local writer before taking a recovery boundary")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".writer-backup-") as temp:
        stage = Path(temp) / "boundary"
        stage.mkdir(mode=0o700)
        with authority.ledger() as ledger:
            at = authority.reconcile(ledger)
            with authority.lock():
                barrier, kept = authority.mode(), refs(authority)
                if barrier["mode"] != "paused" or at["cursor"] != kept[JOURNAL]:
                    raise WriterError("the selected recovery boundary moved")
                with contextlib.closing(sqlite3.connect(stage / "events.sqlite")) as db:
                    ledger.db.backup(db)
            bindings = []
            for row in ledger.db.execute("SELECT payload FROM events WHERE kind='CommitLanded'"):
                bindings.extend(json.loads(row[0]).get("evidence", {}).get("bindings", []))
            commands = [
                json.loads(row[0])
                for row in ledger.db.execute(
                    "SELECT payload FROM commands WHERE kind IN ('RequestPromotion','RequestCheckpoint')"
                )
            ]
            runs = {
                row[0]
                for row in ledger.db.execute("""SELECT DISTINCT json_extract(payload,'$.run') FROM commands
                    WHERE kind='ContinueRun' AND state NOT IN ('completed','cancelled')""")
                if row[0]
            }
        authority.call(
            "bundle", "create", str(stage / "refs.bundle"), "--stdin", data=("\n".join(kept) + "\n").encode()
        )
        copies = {}
        controls = ["queue.json", *("runs/" + name + "/" + member for name in sorted(runs) for member in CONTROL_FILES)]
        for relative in controls:
            source = controller_path(authority.root, relative)
            if source.is_file() and not source.is_symlink():
                copies["controller/" + relative] = source
        capture = CaptureStore()
        # Verify accepted cuts under the capture fence before snapshotting stream databases
        # (restore also rolls back any orphaned hot journal left by an interrupted capture).
        for binding in bindings:
            sid, sha = binding["session"], binding["sha256"]
            if binding.get("cutId"):
                if not capture.restore(sid, sha, binding["cutId"], return_plain=False):
                    raise WriterError("cannot back up missing accepted cut " + sha)
            elif binding.get("access") == "ordinary":
                obj = artifacts.home() / "spool/ordinary" / sha[:2] / (sha + ".gz")
                if obj.is_file():
                    copies["ordinary/" + sha + ".gz"] = obj
                else:
                    raise WriterError("restore the verified private archive copy before backing up cut " + sha)
        # Include the retained cuts of recorded but unadmitted producers and locally prepared successors.
        # Every member is redacted evidence or a private index. Raw provider streams have separate custody.
        sqlite_copies = {}
        for part in ("bindings", "streams", "segments", "renditions"):
            for obj in (capture.root / part).rglob("*"):
                if (
                    not obj.is_file()
                    or obj.is_symlink()
                    or obj.name.endswith((".lock", "-journal", "-wal", "-shm"))
                ):
                    continue
                relative = "capture/" + str(obj.relative_to(capture.root))
                if part == "streams" and obj.name == "index.sqlite":
                    sqlite_copies[relative] = obj
                else:
                    copies[relative] = obj
        # Private prepared inputs and launch envelopes are local obligations. They are never placed in a public refspec.
        for sub in ("prepared-reviews", "run-inputs", "private-line", "view-generations", "disclosure/sealed", landing_record.TEXTS):
            folder = authority.directory / sub
            if folder.is_dir():
                for obj in folder.rglob("*"):
                    if obj.is_file() and not obj.is_symlink():
                        copies["local/" + str(obj.relative_to(authority.directory))] = obj
        if state_root:
            state_root = Path(state_root)
            for doc in commands:
                head = doc.get("target")
                if not head:
                    continue
                paths = list((state_root / "checkpoints").glob(head + "*.json"))
                if release := doc.get("promotion"):
                    path_scope([release])
                    paths.append(state_root / "releases" / (doc["base"][:12] + "-" + head[:12] + ".json"))
                    paths.extend((state_root / "releases" / release).rglob("*"))
                for obj in paths:
                    if obj.is_file() and not obj.is_symlink():
                        copies["remote-state/" + str(obj.relative_to(state_root))] = obj
            for obj in (artifacts.home() / "publication-fences").glob("*.withdrawn"):
                copies["fences/" + obj.name] = obj
        for relative, source in copies.items():
            dest = stage / relative
            dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.copyfile(source, dest)
        for relative, source in sqlite_copies.items():
            dest = stage / relative
            dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with (
                contextlib.closing(sqlite3.connect(source, timeout=30)) as src_db,
                contextlib.closing(sqlite3.connect(dest)) as dst_db,
            ):
                src_db.backup(dst_db)
        pack = {str(p.relative_to(stage)): file_hash(p) for p in stage.rglob("*") if p.is_file()}
        descriptor = {
            "schema": "itl-writer-backup/v1",
            "repository": authority.baseline()["repository"],
            "tip": at["commit"],
            "cursor": at["cursor"],
            "barrier": barrier["ref"],
            "refs": kept,
            "bindings": bindings,
            "files": pack,
        }
        artifacts.write_durably(stage / "boundary.json", (json.dumps(descriptor, sort_keys=True) + "\n").encode())
        for path in stage.rglob("*"):
            if path.is_file():
                with path.open("rb") as f:
                    os.fsync(f.fileno())
        for folder in sorted(
            [stage, *(p for p in stage.rglob("*") if p.is_dir())], key=lambda p: len(p.parts), reverse=True
        ):
            artifacts.fsync_dir(folder)
        if refs(authority) != kept or authority.mode()["ref"] != barrier["ref"]:
            raise WriterError("the writer boundary changed during backup")
        if witness.db.execute("PRAGMA data_version").fetchone()[0] != version:
            raise WriterError("a command or late receipt arrived during backup. Retry at the new boundary")
        stage.rename(target)
        artifacts.fsync_dir(target.parent)
    return {
        "tip": at["commit"],
        "cursor": at["cursor"],
        "files": len(pack),
        "sha256": file_hash(target / "boundary.json"),
    }


def verify_backup(authority, directory):
    """Verify a paused writer backup directory's schema, file digests, Git bundle and SQLite integrity."""
    source = Path(directory).resolve()
    boundary_file = source / "boundary.json"
    if not boundary_file.is_file() or boundary_file.is_symlink():
        raise WriterError("missing writer backup boundary.json")
    descriptor = json.loads(boundary_file.read_bytes())
    if descriptor.get("schema") != "itl-writer-backup/v1":
        raise WriterError("unsupported writer backup")
    hold = descriptor["refs"]
    if (
        any(not name.startswith(PREFIX) for name in hold)
        or hold.get(LINE) != descriptor["tip"]
        or hold.get(JOURNAL) != descriptor["cursor"]
        or hold.get(CONTROL) != descriptor["barrier"]
    ):
        raise WriterError("backup does not identify one canonical boundary")
    for ref, oid in hold.items():
        full_sha(oid)
        if authority.command("check-ref-format", ref).returncode:
            raise WriterError("invalid ref in recovery boundary")
    for name, sha in descriptor["files"].items():
        path_scope([name])
        if name.startswith("controller/"):
            controller_path(authority.root, name.removeprefix("controller/"))
        if name not in ("refs.bundle", "events.sqlite") and not name.startswith(
            (
                "capture/segments/",
                "capture/streams/",
                "capture/bindings/",
                "capture/renditions/",
                "local/prepared-reviews/",
                "local/private-line/",
                "local/disclosure/sealed/",
                "local/run-inputs/",
                "local/view-generations/",
                f"local/{landing_record.TEXTS}/",
                "ordinary/",
                "remote-state/releases/",
                "remote-state/checkpoints/",
                "fences/",
                "controller/",
            )
        ):
            raise WriterError("unknown recovery member")
        path = source / name
        if (
            not path.resolve().is_relative_to(source)
            or path.is_symlink()
            or not path.is_file()
            or file_hash(path) != sha
        ):
            raise WriterError("damaged recovery file " + name)
    if "refs.bundle" not in descriptor["files"] or "events.sqlite" not in descriptor["files"]:
        raise WriterError("backup is missing refs.bundle or events.sqlite")
    bundle = str(source / "refs.bundle")
    authority.call("bundle", "verify", bundle)
    actual = dict(
        reversed(line.split(" ", 1))
        for line in authority.call("bundle", "list-heads", bundle).decode().splitlines()
    )
    if actual != hold:
        raise WriterError("Git bundle and boundary ref inventory differ")
    for name in sorted(descriptor["files"]):
        if name == "events.sqlite" or (name.startswith("capture/streams/") and name.endswith("/index.sqlite")):
            try:
                with contextlib.closing(sqlite3.connect((source / name).resolve().as_uri() + "?mode=ro", uri=True)) as db:
                    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                        raise WriterError(f"backup {name} failed integrity check")
            except sqlite3.Error as exc:
                raise WriterError(f"backup {name} failed integrity check") from exc
    return source, descriptor, hold


def restore(authority, directory, state_root=None):
    source, descriptor, hold = verify_backup(authority, directory)
    with authority.lock():
        identity = file_hash(source / "boundary.json")
        intent = authority.directory / "restore-intent"
        last = intent.read_text() if intent.is_file() else None
        existing = refs(authority)
        if existing and existing != hold:
            raise WriterError("restore would replace an existing authority")
        if (authority.directory / "events.sqlite").exists() and not existing and last != identity:
            raise WriterError("restore needs an empty local command ledger")
        if existing == hold:
            if authority.mode()["mode"] != "paused":
                raise WriterError("the restored authority has already resumed")
            return {
                "commit": hold[LINE],
                "state": "already-restored",
                "uncertainLaunches": reconcile_launches(authority),
            }
        bundle = str(source / "refs.bundle")
        authority.call("bundle", "unbundle", bundle)
        artifacts.write_durably(intent, identity.encode())
        # Whoever asked before the backup can't be at work here. Their requests can be given up.
        artifacts.write_durably(authority.directory / landing_record.RESTORED, hold.get(landing_record.CHAIN, "").encode())
        capture = CaptureStore()
        for name in descriptor["files"]:
            if name.startswith("capture/"):
                root, relative = capture.root, name.removeprefix("capture/")
            elif name.startswith("local/"):
                root, relative = authority.directory, name.removeprefix("local/")
            elif name == "events.sqlite":
                root, relative = authority.directory, name
            elif name.startswith("controller/"):
                root = authority.root / "llm-dlc/loop-summaries"
                relative = controller_path(authority.root, name.removeprefix("controller/")).relative_to(root)
            elif name.startswith("fences/"):
                root, relative = artifacts.home() / "publication-fences", name.removeprefix("fences/")
            elif name.startswith("remote-state/"):
                if not state_root:
                    raise WriterError("restore needs the local remote-intent directory")
                root, relative = Path(state_root), name.removeprefix("remote-state/")
            else:
                continue
            dest = root / relative
            if dest.is_symlink() or not dest.resolve().is_relative_to(root.resolve()):
                raise WriterError("recovery member leaves its destination: " + name)
            if dest.exists() and file_hash(dest) != descriptor["files"][name]:
                raise WriterError("recovery destination already contains different bytes for " + name)
            if not dest.exists():
                artifacts.write_durably(dest, (source / name).read_bytes(), replace=False)
        for binding in descriptor["bindings"]:
            sid, sha = binding["session"], binding["sha256"]
            if binding.get("cutId"):
                if not capture.restore(sid, sha, binding["cutId"], return_plain=False):
                    raise WriterError("restored cut is missing " + sha)
            elif binding.get("access") == "ordinary":
                with contextlib.closing(artifacts.Archive()) as archive:
                    archive.seal_log(source / "ordinary" / (sha + ".gz"), sha, f"traces/{sid}/{sha}.jsonl", session=sid)
        if (
            hold.get(CONTROL) != descriptor["barrier"]
            or authority.read(descriptor["barrier"])[0].get("mode") != "paused"
        ):
            raise WriterError("backup has no paused authority barrier")
        authority.transaction([f"create {name} {sha}" for name, sha in hold.items()])
    with authority.ledger() as ledger:
        reconciled = authority.reconcile(ledger)
    return {
        **reconciled,
        "state": "restored-paused",
        "mode": authority.mode(),
        "uncertainLaunches": reconcile_launches(authority),
    }


def rollback(services, authority, directory):
    """Retire a paused pre-admission writer installation back to the previous writer in one exclusive window.
    Refuses if any commit was admitted, the canonical line moved, a run already reserved/started, non-launch
    or in-flight deliveries exist, or the verified backup disagrees with the live boundary. Preserves
    .git/itl-writer-v1/ on disk and removes the four active refs in one conditional Git ref transaction."""
    import checkpoint
    from factory.briefs import queue_state
    import run_common
    from factory.services import writer_migration

    root = authority.root
    if queue_state.watcher_root(root) != root.resolve():
        raise WriterError("roll back the authority from its integration workspace")
    source, descriptor, hold = verify_backup(authority, directory)
    expected_ref_names = {BASE, CONTROL, JOURNAL, LINE}
    if set(hold) != expected_ref_names:
        raise WriterError("pre-admission rollback requires a backup with only the four baseline writer refs")
    reason = "superseded by pre-admission rollback"
    with writer_migration.old_writers(services, root), authority.effect_lock(exclusive=True), authority.lock():
        if not authority.ref(BASE):
            raise WriterError("no local writer installation to roll back")
        mode = authority.mode()
        if mode.get("mode") != "paused":
            raise WriterError("pause the local writer before pre-admission rollback")
        baseline = authority.baseline()
        repo = baseline["repository"]
        if repo != descriptor["repository"]:
            raise WriterError("backup belongs to a different writer repository")
        live = refs(authority)
        if set(live) != expected_ref_names:
            raise WriterError("pre-admission rollback refuses after non-baseline writer refs exist")
        if live != hold:
            raise WriterError("live writer refs differ from the verified backup")
        if live[JOURNAL] != live[BASE] or live[LINE] != baseline["after"]:
            raise WriterError("pre-admission rollback refuses after the canonical line advanced")
        selected = checkpoint.resolve(services, "@-")
        if selected["commit"] != live[LINE] or selected["conflict"] or run_common.working_parents(root) != [live[LINE]]:
            raise WriterError("integration parent differs from the writer baseline")
        if run_common.loops_in(root):
            raise WriterError("pre-admission rollback refuses while a loop is active in the integration checkout")
        cancelled, superseded = [], []
        with authority.ledger() as ledger:
            if ledger.db.execute("SELECT count(*) FROM attempts").fetchone()[0]:
                raise WriterError("pre-admission rollback refuses after commit attempts have been recorded")
            if ledger.db.execute("SELECT count(*) FROM events WHERE kind='CommitLanded'").fetchone()[0]:
                raise WriterError("pre-admission rollback refuses after admitted commits")
            with contextlib.closing(sqlite3.connect(f"file:{source / 'events.sqlite'}?mode=ro", uri=True)) as bdb:
                b_cmds = bdb.execute("SELECT id, kind, state FROM commands ORDER BY id").fetchall()
            l_cmds = [(r[0], r[1], r[2]) for r in ledger.db.execute("SELECT id, kind, state FROM commands ORDER BY id")]
            if l_cmds != b_cmds:
                raise WriterError("live command ledger differs from the verified backup")
            commands = [ledger.command(r[0]) for r in ledger.db.execute("SELECT id FROM commands ORDER BY rowid")]
            unstarted_runs: dict[str, dict] = {}
            for cmd in commands:
                kind, state = cmd["kind"], cmd["state"]
                if kind in ("ApproveBriefGeneration", "CancelRunGeneration"):
                    if not writer_migration.selection_only(cmd["id"], cmd["generation"], state, cmd["answer"]):
                        raise WriterError(f"pre-admission rollback refuses command {cmd['id']} in state {state}")
                elif kind == "ContinueRun":
                    if state not in ("recorded", "cancelled"):
                        raise WriterError(
                            f"pre-admission rollback refuses ContinueRun {cmd['id']} in state {state}"
                        )
                    run_name = cmd["payload"].get("run")
                    if run_name:
                        run_obj = run_record.Run(root, run_name)
                        if run_obj.dir.exists() and run_obj.read().get("loop"):
                            raise WriterError(f"pre-admission rollback refuses while run {run_name} has loop state")
                    if state == "recorded":
                        unstarted_runs[cmd["id"]] = cmd
                else:
                    raise WriterError(f"pre-admission rollback refuses non-baseline command {kind}")
            event_command = {
                row["id"]: json.loads(row["payload"]).get("command")
                for row in ledger.db.execute("SELECT id, payload FROM events")
            }
            pending_launches = []
            for row in ledger.db.execute("SELECT event, consumer, state, tries, detail FROM deliveries"):
                if row["state"] == "done":
                    detail = json.loads(row["detail"]) if row["detail"] else {}
                    if row["consumer"] != "launch" or detail.get("state") != "superseded":
                        raise WriterError(
                            "pre-admission rollback refuses after non-superseded deliveries completed"
                        )
                    continue
                if (
                    row["state"] != "pending"
                    or row["tries"] != 0
                    or row["consumer"] != "launch"
                    or event_command.get(row["event"]) not in unstarted_runs
                ):
                    raise WriterError(
                        "pre-admission rollback refuses while deliveries are in flight or non-launch effects exist"
                    )
                pending_launches.append(row["event"])
            for cmd_id, cmd in unstarted_runs.items():
                run_name = cmd["payload"]["run"]
                cancel = ledger.issue(
                    repo,
                    key(["cancel", cmd_id]),
                    "CancelRunGeneration",
                    "run-control/" + run_name,
                    {"run": run_name, "leg": cmd_id, "reason": reason},
                    [],
                    immediate=True,
                )
                ledger.answer(cmd_id, "cancelled", {"state": "cancelled", "run": run_name, "reason": reason})
                cancelled.append({"command": cmd_id, "run": run_name, "cancelCommand": cancel["id"]})
            for event_id in pending_launches:
                lease = ledger.claim("launch", event=event_id)
                if not lease or not ledger.settle(lease, "done", {"state": "superseded", "reason": reason}):
                    raise WriterError(f"failed to supersede pending launch delivery {event_id}")
                superseded.append({"event": event_id, "consumer": "launch"})
            if ledger.db.execute("SELECT count(*) FROM deliveries WHERE state!='done'").fetchone()[0]:
                raise WriterError("pre-admission rollback left unsettled deliveries")
        # A verified live installation has finished any restore that created it.
        (authority.directory / "restore-intent").unlink(missing_ok=True)
        authority.transaction([f"delete {ref} {oid}" for ref, oid in sorted(live.items())])
        if refs(authority):
            raise WriterError("writer refs remained after pre-admission rollback")
    return {
        "state": "rolled-back",
        "repository": repo,
        "commit": live[LINE],
        "retiredRefs": live,
        "cancelledCommands": cancelled,
        "supersededDeliveries": superseded,
        "preservedDirectory": str(authority.directory),
        "backup": str(source),
    }
