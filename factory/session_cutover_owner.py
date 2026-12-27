"""A Q174 owner dies beside a Q176 directory that survives both writer and local authority."""
from collections import Counter
from contextlib import closing
from io import BytesIO
import json
import os
from pathlib import Path
import signal
from tempfile import TemporaryDirectory
from unittest.mock import patch

from factory.services import session_archive_r2 as remote, session_archive_source as protected
from factory.services import session_archive, session_owner, session_events
from factory.services.session_cutover import need
from factory.session_archive_fixture import empty, layout, permission, perform
from factory.services.session_archive_store import digest, encode
from factory.session_owner_fixture import Stage, environment
from factory.session_r2_fixture import stand_in
import trace_cut


class Writer(remote.Writer, protected.Writer):
    """Apply the per-stream lease and the protected source fence to the same Q101 transfer."""


def _writer(server, stage, classes):
    origin = server.origin(layout(), stage.said["repo"])

    def current():
        return session_archive.Authority(stage.owner.journal.read().view, classes, lambda _: False, lambda _: False)

    return Writer(layout(), origin, origin.reader, origin.writer, current), current


def _interrupt(server, top, classes, request, edge):
    pid = os.fork()
    if not pid:
        try:
            restarted = Stage(top)
            restarted.open()
            restarted.establish()
            writer, current = _writer(server, restarted, classes)
            lease = writer.claim(60, request)
            original = writer._origin.put

            def put(identity, key, body, **kwargs):
                moving = key.startswith("current-")
                if moving and edge == "before":
                    os.kill(os.getpid(), signal.SIGKILL)
                original(identity, key, body, **kwargs)
                if moving and edge == "after":
                    os.kill(os.getpid(), signal.SIGKILL)

            writer._origin.put = put
            with restarted.book().archive_source(request, current, layout().sessions) as source:
                perform(writer, lease, request, source)
        except BaseException as error:
            os.write(2, (type(error).__name__ + " in disposable child\n").encode())
        os._exit(1)
    _, status = os.waitpid(pid, 0)
    need(os.waitstatus_to_exitcode(status) == -signal.SIGKILL, "writer missed kill boundary")


def _size(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def _bad_backups(fresh, keeper, chain):
    """Damage only the disposable snapshot and put the original byte back for the next control."""
    count = 0
    for pattern in ("archive/**/index.sqlite", "journal-backup/**/*"):
        path = next(p for p in keeper.glob(pattern) if p.is_file() and p.stat().st_size)
        with path.open("r+b", buffering=0) as f:
            first = f.read(1)
            f.seek(0)
            f.write(bytes([first[0] ^ 1]))
            try:
                fresh.restore(chain)
            except session_owner.Refused:
                count += 1
            else:
                raise ValueError("damaged snapshot accepted")
            finally:
                f.seek(0)
                f.write(first)
    for unavailable in ([(keeper, "0"*64)], [(keeper / "absent", chain[0][1])]):
        try:
            fresh.restore(unavailable)
        except session_owner.Refused:
            count += 1
        else:
            raise ValueError("untrusted backup accepted")
    return count


def transfer(root, edge, *, witness=None):
    """Keep the policy and snapshot name separately, discard the fixture host, then restore."""
    keeper, classes = root / "keeper", {}
    with stand_in(root / "service", layout()) as server, TemporaryDirectory(dir=root) as folder:
        top = Path(folder)
        server.start()
        with patch.dict(os.environ, environment(top), clear=True):
            empty()
            stage = Stage(top)
            stage.create()
            with closing(stage):
                initial = stage.line()["line"]
                stage.say("alpha", "first invented input")
                stage.say("alpha", "successor")
                independent = trace_cut.snapshot(stage.source("alpha"), "alpha", "", str.encode)
                submission = stage.commit("note.md", "authored\n")
                prefix = stage.book().recover()
                tip = stage.line()["line"]
                need(tip != initial, "no event-only acceptance")
                changes = stage.shop.authority.call("diff", "--name-only", initial, tip).splitlines()
                need(changes == [b"note.md"], "tracked session output")
                link = prefix.view.required(submission["candidate"])
                cut = link["pins"][0]["cut"]
                seal = stage.owner.lookup(cut)
                grant, request = permission(stage.owner.repo, seal, link["binding"], classes)
                prefix = stage.owner.journal.append(grant, request, expect=prefix.head)
                need(len(list(prefix.view.effects())) == 1, "lost intent")
                saved = stage.checkpoint(keeper)
                policy = stage.said
                independent_policy = digest(encode(policy))
                client = server.origin(layout(), stage.owner.repo)
                client.prepare(client.writer)
                try:
                    Stage(top).open()
                except session_owner.Held:
                    pass
                else:
                    raise ValueError("competing owner accepted")
            _interrupt(server, top, classes, request["id"], edge)
            need(len(server.names("cuts-")) == 1 and not server.names("receipts-"), "unexpected interrupted state")
            moves = len(server.names("moves-"))
            need(moves == (1 if edge == "before" else 2), "wrong side of pointer move")
            live_bytes = _size(root)
        # Expire the local disposable host, including its Git checkout, journal and provider.
        server.restart()
        authority = top
        chain = [(keeper, saved["name"])]
        # The outer fixture owns this temporary directory. Preserve an inaccessible lost-host
        # image for coexistence accounting and create the replacement at the original absolute path.
        authority.rename(root / "offline")
        with patch.dict(os.environ, dict(environment(authority), ITL_TRANSFERS_HOME=str(authority / "new-transfers")),
                        clear=True):
            fresh = Stage(authority)
            need(digest(encode(policy)) == independent_policy, "policy changed")
            fresh.said = policy
            refused = _bad_backups(fresh, keeper, chain)
            # Include the simultaneous journal backup and Git bundle in the measured high water.
            import shutil
            remove_staging = shutil.rmtree
            def measure(path, *args, **kwargs):
                nonlocal live_bytes
                if Path(path) == authority / "restoring":
                    live_bytes = max(live_bytes, _size(root))
                return remove_staging(path, *args, **kwargs)
            with patch.object(shutil, "rmtree", measure):
                fresh.restore(chain)
            with closing(fresh):
                try:
                    fresh.owner.guard()
                except session_owner.Paused:
                    pass
                else:
                    raise ValueError("restored writer was live")
                fresh.establish()
                need(fresh.line()["line"] == tip, "accepted tip changed")
                prefix = fresh.book().recover()
                need(prefix.view.required(submission["candidate"]) == link
                     and prefix.view.status(cut, "ordinary") == "requested", "different recovery")
                writer, current = _writer(server, fresh, classes)
                lease = writer.claim(60, request["id"])
                result = perform(writer, lease, request["id"], None)
                prefix = fresh.owner.journal.append(*result, expect=prefix.head)
                need(len(result) == 2 and not list(prefix.view.effects()), "unsettled retry")
                need(not perform(writer, None, request["id"], None), "repeated transfer")
                # A new stream owner must also fence a previously valid conditional write.
                successor, _ = _writer(server, fresh, classes)
                next_lease = successor.claim(60, request["id"])
                need(next_lease.generation > lease.generation, "stream takeover lost")
                try:
                    writer._origin.put(writer._writer, lease.key, encode(json.loads(lease.body)["head"]),
                                       expected=lease.version, lease=lease, check=fresh.owner.guard)
                except session_events.Conflict as error:
                    need(str(error) == "stale archive owner", "different refusal")
                else:
                    raise ValueError("stale pointer write")
                server.restart()
                origin = server.origin(layout(), policy["repo"], writer=None)
                reader = remote.Reader(layout(), origin, origin.reader, current)
                out = BytesIO()
                reader.restore(request["id"], out)
                need(out.getvalue() == independent and fresh.owner.verify(cut, materialize=True) == independent,
                     "restored bytes differ")
                need(fresh.owner.journal.read().view.verification(grant["data"]["target"]), "missing receipt")
                overlap = max(live_bytes, _size(root))
                logs = server.requests()
                operations = Counter((method + " " + kind).strip() for method, kind, *_ in logs)
                need(operations["PUT parts"] == operations["PUT receipts"] == 1, "duplicate payload or receipt")
                if witness is not None:
                    witness[edge] = tip
                return dict(edge=edge, recovered=len(independent), accepted=1, extraTracked=0, pending=0,
                            snapshotBytes=saved["written"], coexistenceBytes=overlap, requests=dict(operations),
                            preRestartMoves=moves, staleWrite="refused", racingOwner="refused", restoredPaused=True, receiptCount=1,
                            rejectedBackups=refused, offHostCopy="not authorized", backupCopies=1)
