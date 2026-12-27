"""The only source of watcher runner inputs. No option for an existing repository or authority."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

from engine.python import itl_work as itl
from factory import ROOT
from factory.base import pairing
from factory.base.places import scratch
from factory.base.refs import LINE, encoded, key, full_sha
from factory.landing import commit_writer, watcher_exceptions, writer_checks, writer_maintenance as locks
from factory.rules.pair_verdicts import Target
from factory.rules import watcher_collector as grouping
from factory.services import pair_moves, pair_verdicts, pairs, session_journal, watcher_collector

PILOT = "fixture/ordinary-docs-v1"


class _Evidence(writer_checks.Evidence):
    def custody(self, archive, session, digest, row, policy, candidate):
        # Never follow the legacy path which seals a log as a side effect of evaluating it.
        if not row.get("cutId") or row.get("withdrawn"):
            raise commit_writer.WriterError("custody.unavailable")
        return super().custody(archive, session, digest, row, policy, candidate)


def _services(root, top):
    from capture_store import CaptureStore
    from factory.older import sync
    from factory.services.session_capture import Scanner
    from factory.services.session_records import Policy

    policy = Policy("1"*32, "2"*32, (), "", secrets.token_bytes(32), frozenset(), frozenset())
    state = SimpleNamespace(STATE=top/"state", REDACTION_POLICY=sync.REDACTION_POLICY, full_audit=sync.full_audit,
                            Redactor=lambda at: Scanner(policy), finding_id=Scanner(policy).id_of)
    def jj(*args):
        return subprocess.run(["jj", *args], cwd=root, text=True, capture_output=True, timeout=8)
    repo = SimpleNamespace(REPO=root, jj=jj, trace_owned=sync.trace_owned, session_trailers=sync.session_trailers)
    # The exercise excludes decision files altogether. No command or producer supplies the scanner.
    def decisions(rev):
        names = commit_writer.Authority(root).call("ls-tree", rev, "--", "llm-dlc/allowlist.json",
                                                  "llm-dlc/reviewed-findings.json")
        return ["unexpected decisions"] if names else []

    services = SimpleNamespace(repo=repo, state=state, decisions=SimpleNamespace(decision_problems=decisions))
    source = top/"invented.jsonl"
    source.write_text(encoded(dict(type="user", message=dict(role="user", content="An invented fixture."))) + "\n")
    cut, stored, _ = CaptureStore().capture(source, "fixture", "fixture-stream", Scanner(policy))
    log = dict(bytes=cut["bytes"], cutId=stored["cutId"], stream=cut["stream"], generation=cut["generation"])
    manifest = dict(session_id="fixture", logs={cut["sha256"]: log}, redaction_policy=state.REDACTION_POLICY)
    return services, manifest


class _Trial:
    """One trusted fixture owner. All control and Pairs mutations go through the same exclusion."""

    def __init__(self, top):
        self.top, self.root = top, top/"repository"
        self.root.mkdir(mode=0o700)
        self.control = top/"control.json"
        self.book = watcher_exceptions.Book(top/"issues", create=True)
        kinds = self.root/".itl/events"
        kinds.mkdir(parents=True)
        for source in (ROOT/".itl/events/pairs.toml", pair_verdicts.DECLARATION):
            shutil.copyfile(source, kinds/source.name)
        for cmd in (["git", "init", "-q", "--template="], ["itl", "work", "init"],
                    ["itl", "work", "kinds", "update", "--by", "service:fixture"]):
            subprocess.run(cmd, cwd=self.root, capture_output=True, timeout=5, check=True)
        self.repository = watcher_collector.repository(self.root)
        self.work = itl.Work(self.root, by=itl.service("runner-fixture"))
        self.identity = self.root.stat()
        self.writer = commit_writer.Authority(self.root)
        self.services, manifest = _services(self.root, top)
        self.digest, = manifest["logs"]
        self.base = self.commit({"docs/start.md": "# Start\n",
                                 "llm-dlc/traces/fixture/manifest.json": encoded(manifest)}, parents=[], trace=False)
        self.services.repo.jj("git", "init", "--colocate", ".").check_returncode()
        self.writer.initialize(self.base, repository=self.repository)
        self.writer.set_mode("paused")
        self.writer.set_mode("active")
        with self.writer.lock():
            header = self.writer.record.step()
            header._begin()
            self.writer.transaction(header.lines())
        self.reconcile()
        self.evaluator = _Evidence(self.writer, self.services)
        self.targets, self.owners, self.latest, self.decisions, self.repairs = {}, {}, {}, {}, {}
        self.clock = watcher_collector.now_ms() // 1000 + 180
        self.policy = key([PILOT, self.repository, self.base])
        self.fault = lambda point, member: None
        locks.write(self.control, dict(mode="off", epoch=0, stopped=False, pushStop=True, holds=[],
                                       idleSince=self.clock - 180, idleFor=120, frozen=False, complete=True,
                                       reliable=True, wait=[], never=[], replaced=[], superseded=[], heldResults=[]))
        locks.write(top/"drain.json", self._empty())

    def _empty(self):
        body = dict(repository=self.repository, groups=[], rows={}, first={}, stopped=False)
        return dict(body=body, digest=key(body))

    def reconcile(self):
        with self.writer.ledger() as ledger:
            self.writer.reconcile(ledger)

    def guard(self):
        return locks.exclusive(self.top/"control.lock", wait=False)

    def isolated(self):
        """A leaked handle cannot operate outside the rehearsal's environment or after exit."""
        return (self.root == self.writer.root == self.top/"repository" and self.root.resolve() == self.root
                and os.path.samestat(self.identity, self.root.lstat())
                and self.repository == watcher_collector.repository(self.root)
                and os.environ.get("ITL_DEFAULT_CHECKOUT") == str(self.root)
                and os.environ.get("ITL_LANDING_RELAY") == "off"
                and all(os.environ.get(k) == v for k,v in session_journal._environment(self.top).items()
                        if k != "PATH"))

    def controls(self):
        return locks.read(self.control)

    def update(self, **changes):
        with self.guard():
            control = self.controls()
            if "grant" in changes or changes.get("mode", "off") not in ("off", "shadow"):
                raise ValueError("use the separate fixture delegation")
            if "mode" in changes:
                control.pop("grant", None)
            locks.write(self.control, {**control, **changes, "epoch": control["epoch"] + 1})

    def delegate(self):
        """One explicit fixture-only grant. The runner cannot add subjects or decide a new owner."""
        with self.guard():
            control = self.controls()
            members = {h: self.subject(h) for h in self.latest.values()}
            grant = dict(repository=self.repository, writer=locks.binding(self.writer), policy=self.policy,
                         members=members, since=self.clock, until=self.clock + 600, generation=control["epoch"]+1)
            locks.write(self.control, dict(control, mode="execute", epoch=grant["generation"], grant=grant))

    def restart(self):
        """Reopen the actual writer, archive reader and exception history without the runner's memory."""
        self.writer = commit_writer.Authority(self.root)
        self.evaluator = _Evidence(self.writer, self.services)
        self.book = watcher_exceptions.Book(self.top/"issues")

    def manual(self, revision, *, submission=None):
        """A separate, sequential control using the ordinary submission wrapper in this fixture."""
        from factory.landing import writer_workspace as ws
        from factory.older.sync_commands import writer
        with self.guard():
            git = self.writer
            line = git.ref(LINE)
            candidate = revision
            if ws._movement(git, line, revision) == "merge":
                candidate = ws.merge_candidate(self.root, line, revision, ["Merge " + revision])
            selection = dict(incoming=revision, mode=git.mode())
            result = writer.submit(self.services, git, submission or "land-candidate/"+revision,
                                   line, candidate, producer="fixture", selection=selection,
                                   integration=ws._integration(revision, [], candidate),
                                   fence=lambda _: ws.check_selection(git, selection))
            self.reconcile()
            return result

    def subject(self, handoff):
        t = self.targets[handoff]
        return key([vars(t), self.repairs.get(t.revision)])

    def commit(self, files, *, parents=None, trace=True):
        """Invented Git objects only. Never use an index or a file of the caller's repository."""
        from factory.services.session_commits import _message
        if parents is None:
            parents = [self.base]
        git = self.writer.call
        rows = []
        for path, value in sorted(files.items()):
            if value is None:
                rows.append(f"0 {'0'*40}\t{path}\0")
            else:
                oid = git("hash-object", "-w", "--stdin", data=value.encode()).decode().strip()
                rows.append(f"100644 {oid}\t{path}\0")
        git("read-tree", parents[0] if parents else "--empty")
        git("update-index", "-z", "--index-info", data="".join(rows).encode())
        tree = git("write-tree").decode().strip()
        message = _message("Invented documents", [("fixture", self.digest)]) if trace else "Fixture"
        rev = git("commit-tree", tree, *(arg for p in parents for arg in ("-p", full_sha(p))),
                  data=message.encode()).decode().strip()
        git("update-ref", "refs/heads/trial-"+rev, rev)
        if (self.root/".jj").is_dir():
            self.services.repo.jj("git", "import").check_returncode()
        return rev

    def _file(self, data):
        path = self.top/key(data)
        path.write_text(encoded(data))
        return path

    def offer(self, team, revision, *, base=None, kind="ordinary", verdict="clear", owned=None):
        """Real Pairs assignments, reports, explicit verdict and independent invented series receipt."""
        base = base or self.base
        with self.guard():
            rooms, ids = [], []
            for role in ("worker", "reviewer"):
                who = team+"-"+role
                with patch.object(pairing, "location", return_value=who), patch.object(pair_moves, "ready"), \
                        patch.object(pair_moves, "verify_scope"):
                    (self.root/who).mkdir(exist_ok=True)
                    room = pairs.Pairs(self.root/who, actor=itl.agent("codex", who))
                    ids.append(room.join(who, role, team, "one"))
                    rooms.append(room)
            report = self._file(["invented handoff", team, revision])
            t = Target(self.repository, team, "one", "docs", ids[0], (ids[1],), base, revision,
                       key(["edition", team]), sha256(report.read_bytes()).hexdigest(), "")
            checks = self._file(dict(version=1, repository=self.repository, scope=t.scope, base=base,
                                     revision=revision, run=key(["quick", team]), complete=True, status="passed"))
            t = replace(t, series=sha256(checks.read_bytes()).hexdigest())
            with patch.object(pairing, "location", side_effect=lambda root:root.name), \
                    patch.object(pair_moves, "verify_scope"), patch.object(pair_moves, "ready"):
                h = rooms[0].status("handoff", t.phase, revision, base, report)
                review = rooms[1].status("reviewed", t.phase, revision, base, self._file(["review", team]))
                self.decisions[team] = pair_verdicts.record(
                    rooms[1], t, review, disposition=verdict, series=checks,
                    details=self._file(dict(limitations=["fixture only"], blockers=[])),
                    previous=self.decisions.get(team), request=key(["decision", review]))
            self.targets[h] = t
            self.latest[team] = h
            for commit in owned if owned is not None else [revision]:
                self.owners[commit] = dict(kind=kind, assignment=t.assignment, scope=t.scope, predecessors=[])
            return h

    def resolution(self, issue):
        """The operator has resolved and committed the source conflict in the Q167 workspace."""
        from factory.services import watcher_repair
        row = self.book.get(issue)
        ticket = watcher_repair.for_runner(self.book, issue, row["token"], self.writer)
        self.repairs[ticket["revision"]] = dict(issue=issue, token=row["token"], ticket=ticket)
        pin = row["member"]
        return self.offer(pin["team"], ticket["revision"], base=pin["base"])

    def verified_repair(self, revision, *, before_request=False):
        from factory.services import watcher_repair as repair
        from factory.landing import writer_workspace as workspace
        if revision not in self.repairs:
            return None
        item = self.repairs[revision]
        ticket = item["ticket"]
        row = self.book.get(item["issue"])
        if before_request:
            current = repair.for_runner(self.book, item["issue"], item["token"], self.writer)
            if current != ticket:
                raise ValueError("resolution ticket changed")
        incoming = ticket["previous"]["revision"]
        folder = repair._location(self.writer, incoming)
        if (row["token"] != item["token"] or ticket["expectedLine"] != self.writer.ref(LINE)
                or repair._committed(self.writer, folder, incoming) != revision
                or workspace.jj(folder, "diff", "--name-only", snapshot=True)):
            raise ValueError("resolution moved")
        return item["issue"]

    def verdict(self, h, line):
        room = pairs.Pairs(self.root, actor=itl.service("fixture-consumer"))
        return pair_verdicts.read(room, self.targets[h], line)

    def collect(self):
        """Use the collector's actual reader and grouping without installing a collector switch."""
        reader = watcher_collector.Reader(self.root, self.repository)
        journal, sight = reader.look(None)
        now = self.clock*1000
        answers = dict(editions={t.assignment:t.edition for t in self.targets.values()},
                       holds=dict(complete=True, at=now, rows=[dict(revision=r) for r in self.controls()["holds"]]),
                       verdicts=[self.verdict(h, sight.writer.line) for h in self.latest.values()])
        return grouping.collect(journal, replace(sight, answers=answers), now)


@contextmanager
def rehearsal():
    """Create all inputs from scratch. No path, options, live switches, maintainer grant or dispatch."""
    with scratch("watcher-runner-") as name:
        top = Path(name)
        env = session_journal._environment(top)
        for program in ("itl", "jj"):
            path = shutil.which(program)
            if not path:
                raise RuntimeError("fixture needs itl and jj")
            env["PATH"] += os.pathsep + str(Path(path).parent)
        env.update(ITL_UNDER_TEST="1", ITL_LANDING_RELAY="off", ITL_DEFAULT_CHECKOUT=str(top/"repository"),
                   GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="file",
                   GIT_TERMINAL_PROMPT="0", GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
                   JJ_USER="Fixture", JJ_EMAIL="fixture@example.invalid", XDG_RUNTIME_DIR=str(top/"runtime"))
        with patch.dict(os.environ, env, clear=True):
            listing = subprocess.check_output([sys.executable, str(ROOT/"llm-dlc/tools/artifacts.py"), "list", "--json"],
                                              cwd=top, timeout=5)
            if json.loads(listing) != []:
                raise RuntimeError("non-empty fixture store")
            yield _Trial(top)
