"""Disposable Linux Pairs rehearsal. Run as a module with an explicit synthetic scene directory."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import resource
import secrets
import shutil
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
                                         "engine/python", "lib/tools", "verification/*.py", ".itl"], cwd=ROOT, env=env)
        for name in set(files.decode().split("\0")) | {"factory/test_pairs_viewer.py"}:
            p = Path(name)
            if not (name in (".itl/operational-store.toml", ".itl/events/pairs.toml", "factory/contracts/pairs_board_v2.sha256",
                             "factory/test_pairs_viewer.py", "factory/operational/test_pairs_wire.py")
                    or name.startswith("factory/contracts/pairs_board_v2/")
                    or (p.suffix == ".py" and not p.name.startswith("test_")
                        and (name.startswith("factory/") or p.parent.as_posix() in
                             ("llm-dlc/tools", "jobs", "engine/python", "lib/tools", "verification")))):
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
        self.cli("init")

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

    def get(self):
        began = time.monotonic()
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(2)
            client.connect(str(self.address))
            client.sendall(b"GET /v2/pairs HTTP/1.1\r\nHost: pairs\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n")
            with client.makefile("rb") as stream:
                raw = stream.read(262_144 + 1024)
        elapsed = round((time.monotonic() - began) * 1000, 2)
        at = time.time_ns() // 1_000_000
        board = response(raw)
        self.samples.append((board["state"], elapsed, at - board.get("checkedAtMs", at), len(raw)))
        return board

    def summary(self):
        # Retain timings and counts only. The driver never prints a publication.
        for state in sorted({row[0] for row in self.samples}):
            print(state, [(ms, age, size) for key, ms, age, size in self.samples if key == state])
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        print("publication ms", self.delays, "child peak KiB", usage.ru_maxrss,
              "child CPU s", round(usage.ru_utime+usage.ru_stime, 3))

    def compare(self, expected):
        board = self.get()
        code = 0 if "policy" in board else 3
        require(board == json.loads(self.cli("pairs", "--json", code=code)), "CLI and socket disagree")
        require(board == expected, "unexpected publication")
        if code == 0:
            require(board["scope"] == self.scope, "wrong fixture scope")
            require(self.get() == board, "GET changed a publication")
        return board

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


def interactive(t, cases, endpoint):
    """One owner advances the scene on stdin. Nothing sent over HTTP can change it."""
    require(endpoint.parent.resolve() == endpoint.parent and endpoint.parent.stat().st_uid == os.geteuid()
            and stat.S_IMODE(endpoint.parent.stat().st_mode) == 0o700, "private rendezvous directory")
    with endpoint.open("x") as out:
        identity = os.fstat(out.fileno())
        json.dump({"socket": str(t.address), "scope": t.scope}, out)
    published = False
    try:
        for line in sys.stdin:
            name = line.strip()
            if name == "stop":
                break
            if name == "deny":
                t.deny()
                t.compare(DENIED)
            elif name == "allow":
                t.allow()
                t.compare(DENIED if published else ABSENT)
            else:
                if name.startswith("fresh "):
                    t.allow()
                    name = name.split()[1]
                t.compare(t.publish(cases[name]))
                published = True
            print("checked", name, flush=True)
    finally:
        if endpoint.exists() and os.path.samestat(identity, endpoint.lstat()):
            endpoint.unlink()


def playback(t, cases, endpoint=None, group=None):
    with t.listener():
        try:
            t.compare(DENIED)
            if endpoint:
                return interactive(t, cases, endpoint)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenes", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--group", choices=["R", "G"], help="Check independent scenes, each in a new epoch")
    mode.add_argument("--endpoint", type=Path, help="New private file for an interactive joint trial")
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    os.umask(0o077)
    if not args.inside:
        options = ["--scenes", str(args.scenes.resolve(strict=True))]
        if args.endpoint:
            options.extend(["--endpoint", str(args.endpoint.absolute())])
        if args.group:
            options.extend(["--group", args.group])
        launch(options)
        return
    supplied = scenes(args.scenes)
    trial = Trial()
    trial.init()
    playback(trial, supplied, args.endpoint, args.group)
    trial.summary()


if __name__ == "__main__":
    main()
