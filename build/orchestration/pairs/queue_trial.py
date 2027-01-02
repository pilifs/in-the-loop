"""Throwaway queue installation. This launcher is never part of the dispatcher zip.

    with rehearsal(count=14, busy=("Pine",)) as x:
        page = x.page("factory/leaves")
        result = x.cli("queue", "--intake-only", "e1", str(page))
        receipt, = x.desk.pending()
        rows = x.desk.decide(receipt, {"factory/leaves": dict(status="accepted",
                             reason="new", objective="leaf index", assignment="Birch")})
        book = x.book(rows)
        opened = x.cli("open", "--blanket", "--list", book, "--hours", "12")

For an interactive trial use rehearsal(attended=True) in a personal terminal and
run the printed path x.binary there. Without that option only the launcher knows
a fresh passphrase for this trial. It answers OpenSSH on a private pseudo-terminal.
No dispatcher flag grants approval. All agent sessions are invented here.
Use x.cli(..., seat="Sketch") for the desk, x.cli(..., seat="Birch-W") for a
recipient and x.admit("Birch-W", round_name) for the journal part of a new join.
"""
from __future__ import annotations

from contextlib import contextmanager
import errno
import os
from pathlib import Path
import pty
import select
import shutil
import signal
import subprocess
import tempfile
import termios
import time
import uuid
from zipfile import ZipFile

from engine.python import itl_work as itl
from factory import ROOT, dispatch_bundle
from factory.base import pairing
from factory.base.refs import LINE, key
from factory.rules.pair_dispatch import canonical, decode, require
from factory.rules.planning_selection import reference
from factory.services import dispatch_approval, dispatch_lab, dispatch_list, queue_installation as queue
from factory.services.dispatch_files import Vault
from factory.services.dispatch_signing import KEYGEN, Verifier
from factory.services.pair_dispatch import Dispatch, roster
from factory.services.selection_fixture import Trial as Selection


def _terminal(argv, cwd, env, phrase, timeout):
    """Answer only the disposable key's prompts. Never place a passphrase in arguments, output or the environment."""
    pid, fd = pty.fork()
    if not pid:
        try:
            os.chdir(cwd)
            os.execve(argv[0], argv, env)
        finally:
            os._exit(127)
    output, end = bytearray(), time.monotonic() + timeout
    try:
        while True:
            left = end - time.monotonic()
            if left <= 0 or not select.select([fd], [], [], left)[0]:
                raise subprocess.TimeoutExpired(argv, timeout)
            try:
                block = os.read(fd, 65536)
            except OSError as exc:
                if exc.errno == errno.EIO:
                    break
                raise
            if not block:
                break
            output.extend(block)
            require(len(output) <= 32 * 1024 * 1024, "unexpected trial output")
            if output.endswith(b": ") and not termios.tcgetattr(fd)[3] & termios.ECHO:
                prompt = output[-2048:].split(b"\n")[-1]
                if prompt.startswith((b"Enter passphrase", b"Enter same passphrase")):
                    os.write(fd, phrase + b"\n")
        code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    except BaseException:
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
        raise
    finally:
        os.close(fd)
    text = output.replace(phrase, b"[private]").decode("utf-8", "replace").replace("\r\n", "\n")
    return subprocess.CompletedProcess(argv, code, text, "")


def _key(path, env, phrase=None, *, desk=False):
    args = [KEYGEN, "-q", "-t", "ed25519", "-C", "", "-f", str(path)]
    if desk:
        subprocess.run([*args, "-N", ""], env=env, stdin=subprocess.DEVNULL, check=True, capture_output=True, timeout=5)
    elif phrase is not None:
        _terminal(args, path.parent, env, phrase, 5).check_returncode()
    else:
        dispatch_approval.foreground()
        print("Create a password-protected disposable operator key for this queue trial.", flush=True)
        subprocess.run(args, env=env, check=True)
    return path.with_suffix(".pub").read_text().strip()


def _prepare(top, env):
    repo = top / "git"
    repo.mkdir()
    def run(*args, data=b""):
        return subprocess.run(args, cwd=repo, env=env, input=data, capture_output=True, check=True, timeout=5)
    run("git", "init", "-q")
    run("git", "fast-import", "--quiet", data=(
        f"commit {LINE}\ncommitter Trial <a@example.invalid> 1 +0000\ndata 5\nstart\n\n").encode())
    kinds = repo / ".itl/events"
    kinds.mkdir(parents=True)
    for name in ("pairs.toml", "pair-dispatch.toml"):
        shutil.copy(ROOT / ".itl/events" / name, kinds)
    shutil.copy(Path(__file__).with_name("selection-events.toml"), kinds)
    run("itl", "work", "init")
    run("itl", "work", "kinds", "update", "--by", "service:dispatch-lab")
    return dispatch_lab.trial_work(top)


class Trial:
    page = Selection.page

    def __init__(self, top, count, busy, now, attended):
        self.top, self.root, self.binary = top, top / "planning", top / "dispatch"
        self.root.mkdir()
        self.env = dict(PATH=os.environ["PATH"], LC_ALL="C.UTF-8", HOME=str(top), TMPDIR=str(top),
                        XDG_CONFIG_HOME=str(top / "config"), XDG_STATE_HOME=str(top / "state"),
                        XDG_CACHE_HOME=str(top / "cache"), XDG_DATA_HOME=str(top / "data"),
                        ITL_ORIGINALS_HOME=str(top / "originals"), ITL_ORIGINALS_CACHE=str(top / "list-cache"),
                        ITL_ORIGINALS_STORE="dir:" + str(top / "store"), ITL_TRANSFERS_HOME=str(top / "transfers"),
                        LLM_TRACES_CDN="dir:" + str(top / "cdn"), ITL_HOOKS="off",
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
        self._phrase = None if attended else os.urandom(24).hex().encode()
        public = _key(top.parent / ("key-" + top.name), self.env, self._phrase)
        desk = _key(top / "desk", self.env, desk=True)
        pin = top / "rehearsal.pub"
        pin.write_text(public)
        pin.chmod(0o600)
        require(type(count) is int and count % 2 == 0 and 2 <= count <= 32, "use 1 to 16 complete pairs")
        work = _prepare(top, self.env)
        require(not next(work.events(limit=1), None), "queue rehearsal needs an empty journal")
        self.actors = dispatch_lab.fixtures(work, dispatch_lab.sample(count), {})
        self.advisor = self.actors[dispatch_lab.ADVISOR]
        require(set(busy) <= set(dispatch_lab.TEAMS[:count // 2]), "unknown busy pair")
        for name, actor in self.actors.items():
            if name != dispatch_lab.ADVISOR and name.split("-")[0] not in busy:
                _close(work, name, actor)
        self._service = Dispatch(work, Vault(top / "private"), key(["trial", str(top / "git")]), Verifier(public, True))
        cut = work.ask({"status": {}})["head"]
        config = dict(format=queue.VERSION, desk=desk, repository=key(["trial", uuid.uuid4().hex]),
                      controlled=not attended, baseline=cut)
        trial = dict(scope=self._service.scope, public=public, queue=config,
                     sessions=[[name, a["client"], a["id"]] for name, a in self.actors.items()])
        changes = [itl.put(queue.ENROLLMENT, key(trial), 0)]
        if not attended:
            changes.append(itl.put(queue.CLOCK, int(time.time()) if now is None else now, 0))
        work.apply(*changes, expect=cut)
        dispatch_bundle.build(self.binary, trial=trial)
        self.reopen()

    def reopen(self):
        with ZipFile(self.binary) as bundle:
            trial = decode(bundle.read("trial.json"))
        self.d = queue.connect(self._service, trial)
        self.gate = self.d.work.intake_gate
        self.operator, self.desk = self.gate.operator, self.gate.desk

    @property
    def now(self):
        return self.d.clock()

    @now.setter
    def now(self, value):
        old, generation = self.d.work.value(queue.CLOCK)
        require(generation and type(value) is int and value >= old, "invalid trial clock")
        self.d.work.apply(itl.put(queue.CLOCK, value, generation))

    def cli(self, *words, seat=None, tty=None, timeout=30):
        """Run only this installation. Use tty=False for a non-terminal control."""
        args, env = [str(self.binary), *map(str, words)], dict(self.env)
        if seat is not None:
            actor = self.actors[seat]
            channel = dict(codex="CODEX_THREAD_ID", claude="CLAUDE_CODE_SESSION_ID", agy="ANTIGRAVITY_CONVERSATION_ID")
            env[channel[actor["client"]]] = actor["id"]
        if tty is None:
            tty = seat is None
        if tty:
            if self._phrase is None:
                dispatch_approval.foreground()
                return subprocess.run(args, cwd=self.top, env=env, timeout=timeout)
            return _terminal(args, self.top, env, self._phrase, timeout)
        return subprocess.run(args, cwd=self.top, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)

    def book(self, rows):
        entries = []
        for row in rows:
            ref = reference(row)
            self.desk.materialize(ref)
            entries.append(self.gate.entry(self.gate.plan(ref)))
        path = self.top / "book.json"
        path.write_bytes(canonical(dict(entries=entries)))
        return dispatch_list.freeze(self.d, self.advisor, path)

    def close(self, seat):
        _close(self.d.work, seat, self.actors[seat])

    def admit(self, seat, round_):
        """Exercise the actual intake checks and joined marker, with a stand-in for workspace movement."""
        actor, work = self.actors[seat], self.d.work
        (who, _, caller), = roster(work, [seat])[0]
        require(actor == caller and who["role"] in pairing.EDITORS, "different trial participant")
        member = pairing.event(work, who["assignment"], "PairAssigned")
        data = dict(member["data"], round=pairing.word(round_))
        ref = key(["assignment", seat, data["team"], round_])
        cut, start = self.gate.join(actor, data)
        active, generation = work.value(pairing.active(seat))
        require(not active and not work.show(ref), "trial round occupied")
        checks = work.ordinary_checks(seat=seat, team=data["team"], owner=who["owner"],
                                      workspace=data["workspace"], folder=data["folder"])
        work.apply(*checks, start, itl.record(ref, "PairAssigned", 1, "pairs/" + ref, data, actor=actor, inputs=[]),
                   itl.put(pairing.active(seat), ref, generation), expect=cut)
        return ref


def _close(work, seat, actor):
    m = pairing.member(work, seat)
    ref = key(["closed", m.id])
    work.apply(itl.record(ref, "PairHandoff", 1, "pairs/" + ref,
                          dict(member=m.id, state="closed", phase=m.data["round"]), actor=actor, inputs=[m.id]),
               m.guard, itl.put(pairing.active(seat), None, m.guard["check"]["generation"]))


@contextmanager
def rehearsal(count=14, *, busy=(), now=None, attended=False):
    """One disposable git repository, Work journal and key pair per role. No caller-selected sessions."""
    require(now is None or not attended and type(now) is int and now > 0, "invalid trial time")
    with tempfile.TemporaryDirectory(prefix="queue-trial-") as temporary:
        top = Path(tempfile.mkdtemp(prefix="pair-message-", dir=temporary)).resolve()
        yield Trial(top, count, busy, now, attended)
