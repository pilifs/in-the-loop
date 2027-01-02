"""Disposable Linux Pairs rehearsal. Run as a module with an explicit synthetic scene directory."""
import argparse
from contextlib import contextmanager, ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from factory.operational.test_pairs_wire import check_bundle, reference, response


def require(ok, what):
    if not ok:
        raise ValueError(what)


def launch(options):
    """Copy only source and declarations. No checkout metadata, client configuration or saved state."""
    check_bundle()
    cache = Path.home() / ".cache/in-the-loop"
    require(cache.is_absolute() and cache.resolve() == cache and cache.stat().st_uid == os.geteuid(), "private cache")
    with tempfile.TemporaryDirectory(dir=cache, prefix="v2-") as tmp:
        home = Path(tmp)
        base = home / ".cache/in-the-loop"
        root = base / "repo"
        for path in (home / ".cache", base, root, base / "state", base / "tmp", base / "socket"):
            path.mkdir(mode=0o700)
        env = dict(PATH=os.environ["PATH"], HOME=tmp, TMPDIR=str(base / "tmp"), XDG_STATE_HOME=str(base / "state"),
                   ITL_HOOKS="off", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
        subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
        files = subprocess.check_output(["git", "ls-files", "-z", "--", "factory", "llm-dlc/tools", "jobs",
                                         "engine/python", "core/engine/python", "build", "lib/tools", "verification/*.py", ".itl"], cwd=ROOT, env=env)
        for name in set(files.decode().split("\0")) | {"factory/test_pairs_viewer.py"}:
            p = Path(name)
            if not (name in (".itl/operational-store.toml", ".itl/events/pairs.toml", "factory/contracts/pairs_board_v2.sha256",
                             "factory/test_pairs_viewer.py", "factory/operational/test_pairs_wire.py")
                    or name.startswith("factory/contracts/pairs_board_v2/")
                    or (p.suffix == ".py" and not p.name.startswith("test_")
                        and (name.startswith(("factory/", "build/")) or p.parent.as_posix() in
                             ("llm-dlc/tools", "jobs", "engine/python", "core/engine/python", "lib/tools", "verification")))):
                continue
            require((ROOT / name).resolve() == ROOT / name, "source redirect")
            (root / p.parent).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, root / name)
        subprocess.run([sys.executable, "-B", "-m", "factory.test_pairs_viewer", "--inside", *options],
                       env=env, cwd=root, check=True)


class Trial:
    def __init__(self):
        from factory.landing.commit_writer import Authority
        from factory.operational import database, source
        import held_results

        self.base = Path.home() / ".cache/in-the-loop"
        self.address = self.base / "socket/board.sock"
        self.scope = secrets.token_hex(16)
        self.samples = []
        self.delays = []
        self.cfg = database.config(ROOT)
        state = self.base / "state"
        require(ROOT == Path.cwd() == self.base / "repo" and len(bytes(self.address)) <= 107, "fixture root")
        for path in (self.base, ROOT, ROOT / ".git", state, self.base / "tmp", self.address.parent):
            require(path.is_dir() and path.resolve() == path and path.stat().st_uid == os.geteuid()
                    and stat.S_IMODE(path.stat().st_mode) == 0o700, "private fixture directories")
        require(not (ROOT / ".git/itl").exists() and not (ROOT / ".git/itl-writer-v1").exists()
                and not any((ROOT / ".git/objects").glob("??/*")), "fresh Git checkout")
        require(not any(state.iterdir()) and not any(self.address.parent.iterdir()), "fixture already used")
        require(Path(tempfile.gettempdir()) == self.base / "tmp" and os.environ["ITL_HOOKS"] == "off", "temporary files")
        self.writer = Authority(ROOT)
        require(self.writer.directory == ROOT / ".git/itl-writer-v1" and source.path(ROOT) == self.writer.directory / "events.sqlite"
                and self.cfg.path == state / "in-the-loop/operational.sqlite"
                and held_results.home() == state / "in-the-loop/held", "wrong state paths")

    def init(self):
        from factory.operational import pairs_policy, revision
        call = self.writer.call
        subprocess.run(["git", "add", "-A"], check=True)
        tree = call("write-tree").decode().strip()
        tip = call("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                   "commit-tree", tree, data=b"fixture").decode().strip()
        call("update-ref", "HEAD", tip)
        self.writer.initialize(tip, repository="fixture")
        with self.writer.ledger() as ledger:
            self.writer.reconcile(ledger)
        revision.Code(ROOT, pairs=True)
        subprocess.run(["itl", "work", "init"], check=True, stdout=subprocess.DEVNULL)
        work = (ROOT / ".git/itl/repository").read_text().strip()
        journal = pairs_policy.journal_home(self.cfg, work)
        require(journal.resolve() == self.base / "state/itl/repositories" / work and journal.is_dir(), "work outside fixture")
        subprocess.run(["itl", "work", "kinds", "update", "--by", "service:fixture"], check=True, stdout=subprocess.DEVNULL)
        self.journal = journal

    def paths(self):
        from factory.operational import database, pairs_policy, source
        import held_results

        state = self.base / "state"
        require(Path.cwd() == ROOT and self.cfg == database.config(ROOT)
                and self.writer.directory == ROOT / ".git/itl-writer-v1"
                and source.path(ROOT) == self.writer.directory / "events.sqlite"
                and held_results.home() == state / "in-the-loop/held"
                and Path(os.environ["TMPDIR"]) == self.base / "tmp", "fixture paths changed")
        work = (ROOT / ".git/itl/repository").read_text().strip()
        require(pairs_policy.journal_home(self.cfg, work) == self.journal, "wrong work journal")
        for path in (ROOT, ROOT / ".git", self.writer.directory, self.journal, self.cfg.path,
                     held_results.home(), self.address.parent, self.base / "tmp"):
            require(path.resolve() == path and (not path.exists() or path.stat().st_uid == os.geteuid()), "redirect")

    def cli(self, *args, code=0):
        self.paths()
        run = subprocess.run([sys.executable, "factory", "store", *args], timeout=5, capture_output=True)
        require(run.returncode == code, f"store {args[0]} returned {run.returncode}")
        return run.stdout

    def allow(self):
        self.cli("pairs-access", "allow", "--audience", "fixture", "--scope", self.scope, "--kept", "strict")

    def deny(self):
        self.cli("pairs-access", "deny")

    @contextmanager
    def listener(self):
        self.paths()
        child = subprocess.Popen([sys.executable, "factory", "store", "serve-pairs", "--socket", str(self.address)],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            end = time.monotonic() + 3
            while not self.address.is_socket() or not (self.address.parent / ".pairs-provider.sock").exists():
                require(child.poll() is None and time.monotonic() < end, "listener startup")
                time.sleep(.01)
            require(stat.S_IMODE(self.address.lstat().st_mode) == 0o600
                    and self.address.samefile(self.address.parent / ".pairs-provider.sock"), "listener identity")
            yield
        finally:
            child.terminate()
            try:
                child.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate()
                raise
            require(child.returncode == 0 and not self.address.exists(), "listener shutdown")

    def publish(self, scene):
        from factory.operational import database, pairs, pairs_policy, pairs_wire
        self.paths()
        with database.writer(self.cfg, "fixture", False) as db:
            database.enable_pairs(db)
            access = pairs_policy.permit(ROOT, self.cfg)
            epoch, serial = pairs.next_version(db, self.cfg, access)
            checked = pairs.now()
            board = dict(scene, epoch=epoch, scope=self.scope, version=serial, checkedAtMs=checked, expiresAtMs=checked+60000)
            pairs.publish(db, self.cfg, access, database.instance(db), pairs_wire.encode(board))
            self.delays.append(pairs.now() - checked)
        return board

    def get(self, address=None):
        began = time.monotonic()
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(2)
            client.connect(str(address or self.address))
            client.sendall(b"GET /v2/pairs HTTP/1.1\r\nHost: pairs\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n")
            with client.makefile("rb") as stream:
                raw = stream.read(262_144 + 1024)
        elapsed = round((time.monotonic() - began) * 1000, 2)
        at = time.time_ns() // 1_000_000
        board = response(raw)
        if address is None:
            self.samples.append((board["state"], elapsed, at - board.get("checkedAtMs", at), len(raw)))
        return board

    def summary(self):
        # Retain timings and counts only. The driver never prints a publication.
        for state in sorted({row[0] for row in self.samples}):
            print(state, [(ms, age, size) for key, ms, age, size in self.samples if key == state])
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        print("publication ms", self.delays, "child peak KiB", usage.ru_maxrss,
              "child CPU s", round(usage.ru_utime+usage.ru_stime, 3))

    def compare(self, expected=None):
        board = self.get()
        code = 0 if "policy" in board else 3
        cli = json.loads(self.cli("pairs", "--json", code=code))
        require(board == cli, "CLI and socket disagree")
        if expected is not None:
            require(board == expected, "unexpected publication")
        if code == 0:
            require(board["scope"] == self.scope, "wrong fixture scope")
            require(self.get() == board, "GET changed a publication")
        return cli

    def metadata(self, board):
        text = self.cli("pairs").decode()
        for k in ("scope", "epoch", "version", "checkedAtMs", "expiresAtMs", "workPin", "writerPin"):
            require(str(board[k] or "unknown") in text, "missing CLI metadata")
        headers = subprocess.check_output(["curl", "-q", "--max-time", "2", "--silent", "--show-error", "--output",
                                           os.devnull, "--dump-header", "-", "--unix-socket", str(self.address),
                                           "http://pairs/v2/pairs"])
        require(headers.startswith(b"HTTP/1.1 200 ") and b"Cache-Control: no-store" in headers, "curl status")


DENIED = {"schema": "pairs.board/2", "state": "withheld"}
ABSENT = {"schema": "pairs.board/2", "state": "unavailable"}


def scenes(folder):
    """The controller accepts only explicit, synthetic v2 JSON. No generator runs inside a request."""
    validate = reference()["validate"]
    result = {}
    for path in sorted(folder.glob("*.json")):
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 262_144, "invalid scene")
        name = path.stem.split("-")[0]
        require(name not in result and re.fullmatch("[A-Z][0-9]+", name), "ambiguous scene id")
        doc = validate(path.read_bytes())
        require("policy" in doc, "refusals come from the guard")
        result[name] = doc
    require(all(name in result for name in ("S1", "S2", "S3", "S4")), "missing linked scenes")
    return result


class Scenes(unittest.TestCase):
    def test_step_records_only_the_canonical_digest_and_public_control_fields(self):
        board = dict(version=4, scope="fixture", state="complete")
        expected = dict(step="fresh S3", version=4, state="complete", digest="1c15a7d906804044")
        self.assertEqual(step("fresh S3", board), expected)
        self.assertEqual(step("fresh S3", dict(reversed(board.items()))), expected)
        self.assertEqual(step("deny", DENIED), dict(step="deny", version=None, state="withheld", digest="d48b5d3b38e924d6"))
        self.assertEqual(step("stop-listener", None),
                         dict(step="stop-listener", version=None, state="unavailable", digest=None))

    def test_controller_requires_an_unambiguous_synthetic_success_for_each_step(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        examples = ROOT / "factory/contracts/pairs_board_v2/examples"
        for i in range(1, 5):
            shutil.copyfile(examples / "06-empty.json", folder / f"S{i}-step.json")
        self.assertEqual(set(scenes(folder)), {"S1", "S2", "S3", "S4"})
        extra = folder / "S1-other.json"
        shutil.copyfile(examples / "06-empty.json", extra)
        self.assertRaisesRegex(ValueError, "ambiguous", scenes, folder)
        extra.unlink()
        shutil.copyfile(examples / "07-withheld.json", folder / "S3-step.json")
        self.assertRaisesRegex(ValueError, "guard", scenes, folder)


def step(name, board):
    # A disconnected socket has no response to hash.
    if board is None:
        return dict(step=name, version=None, state="unavailable", digest=None)
    raw = json.dumps(board, sort_keys=True, separators=(",", ":")).encode()
    return dict(step=name, version=board.get("version"), state=board["state"], digest=sha256(raw).hexdigest()[:16])


def interactive(t, cases, endpoint):
    """One owner advances the scene on stdin. Nothing sent over HTTP can change it."""
    require(endpoint.parent.resolve() == endpoint.parent and endpoint.parent.stat().st_uid == os.geteuid()
            and stat.S_IMODE(endpoint.parent.stat().st_mode) == 0o700, "private rendezvous directory")
    with endpoint.with_suffix(".steps").open("x") as log, ExitStack() as listener:
        listener.enter_context(t.listener())
        t.compare(DENIED)
        with endpoint.open("x") as out:
            identity = os.fstat(out.fileno())
            json.dump({"socket": str(t.address), "scope": t.scope}, out)
        published, running = False, True
        try:
            for line in sys.stdin:
                name = line.strip()
                if name == "stop":
                    break
                if name == "stop-listener":
                    require(running, "listener already stopped")
                    listener.close()
                    running = False
                    board = None
                elif name == "start-listener":
                    require(not running, "listener already running")
                    listener.enter_context(t.listener())
                    running = True
                    board = t.compare()
                else:
                    require(running, "start the listener before the next check")
                    if name == "deny":
                        t.deny()
                        board = t.compare(DENIED)
                    elif name == "allow":
                        t.allow()
                        board = t.compare(DENIED if published else ABSENT)
                    elif name == "rebuild":
                        t.cli("rebuild")
                        published = False
                        board = t.compare(ABSENT)
                    elif name == "check":
                        board = t.compare()
                    else:
                        scene = cases[name.removeprefix("fresh ")]
                        if name.startswith("fresh "):
                            t.allow()
                        board = t.compare(t.publish(scene))
                        published = True
                print(json.dumps(step(name, board)), file=log, flush=True)
                print("checked", name, flush=True)
        finally:
            if endpoint.exists() and os.path.samestat(identity, endpoint.lstat()):
                endpoint.unlink()
            t.deny()
            if running:
                require(t.get() == DENIED, "denial")


def playback(t, cases, endpoint=None, group=None):
    if endpoint:
        return interactive(t, cases, endpoint)
    with t.listener():
        try:
            t.compare(DENIED)
            if group:
                selected = [cases[group + str(n)] for n in range(1, 6 if group == "R" else 7)]
                epochs = set()
                for doc in selected:
                    t.allow()
                    board = t.compare(t.publish(doc))
                    require(board["epoch"] not in epochs and board["version"] == 1, "independent epoch")
                    epochs.add(board["epoch"])
                return
            t.allow()
            t.compare(ABSENT)
            last = None
            for name in ("S1", "S2", "S3", "S4"):
                board = t.compare(t.publish(cases[name]))
                if last:
                    require((board["epoch"], board["version"]) == (last["epoch"], last["version"]+1), "lineage")
                if name == "S3":
                    t.metadata(board)
                last = board
            t.deny()
            require(t.get() == DENIED, "valid prior publication survived denial")
            t.allow()
            t.compare(DENIED)
            fresh = t.compare(t.publish(cases["S3"]))
            require(fresh["epoch"] != last["epoch"] and fresh["version"] == 1, "regrant reused a stream")
        finally:
            t.deny()
            require(t.get() == DENIED, "denial")
    with t.listener():
        t.compare(DENIED)
        try:
            t.allow()
            t.compare(DENIED)
            t.compare(t.publish(cases["S3"]))
        finally:
            t.deny()
            require(t.get() == DENIED, "denial")
    print("Controlled publications, CLI, socket, denial and restart agree.")


def ingest_under_load(t, initial):
    """Occupy an independent listener while the real ingester and its reader make progress."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Event
    from factory.operational import pairs_wire
    from factory.services import pairs_provider

    other = t.base / "other/board.sock"
    other.parent.mkdir(mode=0o700)
    full, release, stop = Barrier(9), Event(), Event()
    reply = 403, b""

    def guard():
        if not release.is_set():
            full.wait(timeout=2)
            release.wait(timeout=3)
        return reply

    with ThreadPoolExecutor(9) as pool:
        server = pool.submit(pairs_provider.serve, other, guard, stop)
        try:
            end = time.monotonic() + 2
            while not other.is_socket():
                require(not server.done() and time.monotonic() < end, "second listener startup")
                time.sleep(.01)
            occupied = [pool.submit(t.get, other) for _ in range(8)]
            full.wait(timeout=2)
            require(t.get(other) == ABSENT and t.get() == initial, "listener isolation")
            t.cli("ingest", "--pairs")
            updated = t.get()
            require(updated["version"] == initial["version"] + 1, "ingestion stalled")
            release.set()
            require(all(f.result() == DENIED for f in occupied), "busy guard did not refuse")
            t.deny()
            # Independent invented view. Never replay the board just denied.
            from factory.operational.test_pairs_wire import example
            now = time.time_ns() // 1_000_000
            unrelated = dict(example("06-empty"), checkedAtMs=now, expiresAtMs=now+60000)
            reply = 200, pairs_wire.encode(unrelated)
            require(t.get() == DENIED and t.get(other) == unrelated, "separate synthetic authorization")
        finally:
            reply = 403, b""
            release.set()
            stop.set()
            require(server.result(timeout=3)["busy"] == 1, "expected one over-capacity refusal")
    t.allow()
    t.compare(DENIED)
    t.cli("ingest", "--pairs")
    replacement = t.get()
    require(replacement["epoch"] != updated["epoch"] and replacement["version"] == 1
            and replacement["state"] == "complete" and len(replacement["rounds"]) == 1, "capture after regrant")
    return updated, replacement


def capture(t):
    """Exercise the real capture child. No playback documents enter this installation."""
    from engine.python import itl_work as itl
    from factory.base import pairing
    from factory.base.refs import key
    from factory.operational import database, pairs, revision

    actor = itl.agent("codex", "invented-worker")
    work = itl.Work(ROOT, by=actor, timeout=3)

    def terminal(count):
        t.paths()
        raw = subprocess.check_output([sys.executable, "factory", "pairs", "updates", "--json"], timeout=3)
        require(len(json.loads(raw)["updates"]) == count, "terminal update count")

    def state():
        with database.reader(t.cfg) as db:
            snapshot = list(db.iterdump())
        return snapshot, pairs.witness(t.cfg).read_bytes(), work.ask({"status": {}})

    terminal(0)
    require(not t.cfg.path.exists(), "terminal created a store")
    t.cli("init")
    with t.listener():
        try:
            t.allow()
            t.cli("ingest", "--pairs")
            first = t.get()
            require(first["state"] == "complete" and first["rounds"] == [], "verified empty capture")
            t.compare(first)
            seat, team, number = "Elm", "demo", "demo-1"
            member = key(["assignment", seat, team, number])
            owner = pairing.session(actor)
            data = dict(seat=seat, team=team, round=number, role="worker")
            t.paths()
            work.apply(itl.record(member, "PairAssigned", 1, "pairs/" + member, data, actor=actor, inputs=[]),
                       itl.put(pairing.active(seat), member, 0), itl.put("pairs/owner/" + seat, owner, 0),
                       itl.put(owner, seat, 0))
            second, baseline = ingest_under_load(t, first)
            require(second["state"] == "complete" and len(second["rounds"]) == 1
                    and second["rounds"][0]["seats"][0]["progress"] == "assigned"
                    and first["workPin"] != second["workPin"] and first["writerPin"] == second["writerPin"]
                    and first["epoch"] == second["epoch"] and second["version"] == first["version"]+1,
                    "populated capture")
            t.compare(baseline)
            t.cli("rebuild")
            t.compare(ABSENT)
            t.cli("ingest", "--pairs")
            rebuilt = t.get()
            require(rebuilt["epoch"] != baseline["epoch"] and rebuilt["version"] == 1
                    and rebuilt["state"] == "complete" and len(rebuilt["rounds"]) == 1, "rebuild reused old stream")
            baseline = t.compare(rebuilt)
            before = state()
            for _ in range(8):
                require(t.get() == baseline, "read changed a publication")
            require(state() == before, "read changed logical state")
            # A follow start must verify real landed inputs. Stop after one new publication.
            t.paths()
            proc = subprocess.Popen([sys.executable, "factory", "store", "ingest", "--pairs", "--follow"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                end = time.monotonic() + 4
                while proc.poll() is None and time.monotonic() < end:
                    current = t.get()
                    if current.get("version") == baseline["version"]+1:
                        break
                    time.sleep(.05)
                else:
                    raise ValueError("no follower publication")
                require(current["rounds"] == baseline["rounds"] and current["epoch"] == baseline["epoch"],
                        "follower changed work")
                # Observation is later than commit, giving a lower bound on the remaining margin.
                margin = baseline["expiresAtMs"] - 20_000 - time.time_ns() // 1_000_000
                require(margin > 0, "no renewal headroom")
                print("first follow publication headroom at least", margin, "ms")
                t.compare(current)
                t.deny()
                t.compare(DENIED)
            finally:
                proc.send_signal(signal.SIGINT)
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise
        finally:
            t.deny()
            require(t.get() == DENIED, "capture denial")
    with database.writer(t.cfg, "fixture", False):
        pass  # The follower released ownership.
    t.cfg.path.unlink()  # Retire only the disposable database after all services have stopped.
    terminal(1)
    require(not t.cfg.path.exists(), "direct read created a store")
    code = revision.Code(ROOT, pairs=True)
    path = ROOT / "build/orchestration/pairs/pairs_provider.py"
    with path.open("ab") as f:
        f.write(b"\n# synthetic follower input change\n")
    try:
        code.verify(force=True)
    except database.Error as exc:
        require(str(exc) == "restart-required", "unexpected follower diagnosis")
    else:
        raise ValueError("changed follower input was missed")
    print("Empty and populated captures, repeated reads, follower, restart check and terminal agree.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--scenes", type=Path)
    source.add_argument("--capture", action="store_true", help="Exercise real capture with a fresh invented journal")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--group", choices=["R", "G"], help="Check independent scenes, each in a new epoch")
    mode.add_argument("--endpoint", type=Path, help="New private NAME.json and sibling NAME.steps for an interactive trial")
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.capture and (args.endpoint or args.group):
        parser.error("capture runs alone")
    os.umask(0o077)
    if not args.inside:
        options = ["--capture"] if args.capture else ["--scenes", str(args.scenes.resolve(strict=True))]
        if args.endpoint:
            options.extend(["--endpoint", str(args.endpoint.absolute())])
        if args.group:
            options.extend(["--group", args.group])
        launch(options)
        return
    trial = Trial()
    trial.init()
    if args.capture:
        capture(trial)
    else:
        trial.cli("init")
        playback(trial, scenes(args.scenes), args.endpoint, args.group)
    trial.summary()


if __name__ == "__main__":
    main()
