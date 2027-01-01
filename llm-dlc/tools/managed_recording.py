"""Host-local recording policy for the writer controller and verification keeper."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
from factory.base.problem import Problem

GRANT = "AGENT_CLIENT_ITL_JOURNAL_WRITE"
SCHEMA = "managed-recording/v1"
PROTOCOL = "managed-worker/v1"
# Check the worker protocol at the selected checkout. Never execute
# code from a private head to decide whether it is compatible.
TOOLS = {
    "loop": ("llm-dlc/tools/feature-loop.sh", "FEATURE_LOOP_EVENT_BINDING"),
    "compactions": ("llm-dlc/tools/loop_events.py", "CompactionRequested"),
    "claude": ("llm-dlc/tools/claude_events.py", "ContextSupplied"),
    "clients": ("llm-dlc/tools/agent_client.py", "observed_launch"),
    "jobs": ("jobs/pipeline.py", "observe_submission"),
    "batch": ("jobs/batch.py", "observe_batch"),
    "attempts": ("jobs/attempt_roster.py", "ITL_EVENT_ATTEMPT_ROSTER"),
    "events": ("engine/python/itl_events.py", "ITL_EVENT_START"),
}
CLIENT_MODULE = "factory/clients/agent_client.py"
CLIENT_PLACE = "build/orchestration/clients/agent_client.py"    # where its move puts it (build/libs/layout.py)
EVENTS = TOOLS["events"][0]
RECORDERS = {f"llm-dlc/tools/{name}.py": f"build/observability/recording/{name}.py"
             for name in ("loop_events", "claude_events", "client_events", "observation_roster")}
# The runner's own files keep their names in jobs/, and the code is in build/jobs/ (build/libs/layout.py).
RUNNER = {path: "build/" + path for path, _ in TOOLS.values() if path.startswith("jobs/")}
WORKER_SOURCES = [path for path, _ in TOOLS.values()] + [CLIENT_MODULE, CLIENT_PLACE, "core/" + EVENTS, *RUNNER.values()]
WORKER_SOURCES.extend(RECORDERS[TOOLS[name][0]] for name in ("compactions", "claude"))


def recorder_source(read, rel):
    """Only the declared forward can switch a source marker to its implementation."""
    data = read(rel)
    target = RECORDERS.get(rel) or RUNNER.get(rel)
    if target:
        header = data.partition(b"\n")[2] if data.startswith(b"#!") else data
        if header.startswith(b'"""Moved to '):
            return read(target) if header.startswith(f'"""Moved to {target}.'.encode()) else b""
    return data


# Advisory source markers only. A worker may predate these additions while
# still meeting the launch contract. Check both the caller and its adapter.
FEATURES = {
    "claudeProgress": (("loop-common.sh", "loop_events.ClaudeProgress("), ("loop_events.py", "class ClaudeProgress:")),
    "claudePolicy": (("claude_events.py", "permissionMode=permission_mode("), ("client_events.py", '"LaunchPolicy", _claude_policy(')),
    "loopResults": (("loop-common.sh", "recording.result("), ("loop_events.py", '"LoopTurnResult"')),
    "dispatchReceipts": (("client_events.py", "observation_roster.save("), ("observation_roster.py", "def save(")),
    "planReceipts": (("project_plan.py", "observation_roster.plan("), ("observation_roster.py", "def plan(")),
}


def worker_features(folder):
    root = Path(folder).resolve()

    def read(rel):
        path = root / rel
        if path.resolve() == path and path.is_file():
            with path.open("rb") as source:
                return source.read(1 << 20)
        return b""

    sources = {}
    for checks in FEATURES.values():
        for name, _ in checks:
            if name in sources:
                continue
            try:
                sources[name] = recorder_source(read, "llm-dlc/tools/" + name)
            except (OSError, RuntimeError):
                sources[name] = b""
    return {key: all(marker.encode() in sources[name] for name, marker in checks)
            for key, checks in FEATURES.items()}


def worker_source(folder, rel):
    """Read only a regular file at its declared path in the worker."""
    path = folder / rel
    try:
        if path.resolve() == path and path.is_file():
            return path.read_bytes()
    except (OSError, RuntimeError):
        pass
    return b""


def capabilities(folder):
    folder = Path(folder).resolve()
    return missing_tools(lambda rel: worker_source(folder, rel))


def missing_tools(read_source):
    """Apply the same protocol check to the selected worker and a proposed upgrade."""
    missing = []
    for name, (rel, marker) in TOOLS.items():
        source = recorder_source(read_source, rel)
        # The loop launches the same script in both layouts. Older workers implement it there.
        if name == "clients" and b"from factory.clients import agent_client" in source:
            source = read_source(CLIENT_MODULE) if b"agent_client.main(" in source else b""
            if source.startswith(f'"""Moved to {CLIENT_PLACE}.'.encode()):
                source = read_source(CLIENT_PLACE)
        # After the engine's move the worker still imports the old name. It records only if that name leads to the code.
        if name == "events" and source.startswith(f'"""Moved to core/{EVENTS}.'.encode()):
            source = read_source("core/" + EVENTS)
        if marker.encode() not in source:
            missing.append(name)
    return missing


def home(root):
    key = hashlib.sha256(os.fsencode(Path(root).resolve())).hexdigest()
    return Path.home() / ".local/share/in-the-loop/managed-recording" / key


def private(folder, *, create=False):
    if create:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = folder.lstat()
    if (folder.resolve() != folder or info.st_uid != os.getuid() or not stat.S_ISDIR(info.st_mode)
            or info.st_mode & 0o077):
        raise Problem("managed recording requires an owner-only directory outside the checkout")
    return folder


def write(path, data):
    private(path.parent, create=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as stream:
        json.dump(data, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def read(path):
    private(path.parent)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
            or info.st_size > 1 << 20):
        raise Problem("unsafe private recording record")
    return json.loads(path.read_bytes())


def pin(binary):
    cli = Path(binary)
    info = cli.lstat()
    if (not cli.is_absolute() or cli.resolve() != cli or not stat.S_ISREG(info.st_mode)
            or info.st_uid not in (0, os.getuid()) or info.st_mode & 0o022 or not os.access(cli, os.X_OK)):
        raise Problem("select an absolute, trusted ITL executable without symlinks or shared writes")
    with cli.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def clean(env):
    return {k: v for k, v in env.items() if not k.startswith("ITL_EVENT_") and k != GRANT}


def probe(binary, folder):
    """Test the actual launch contract without a provider or a user journal."""
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        tree = Path(tmp) / "worker"
        env = dict(PATH=os.defpath, HOME=tmp, XDG_STATE_HOME=tmp + "/state", TMPDIR=tmp,
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="")
        def call(*args):
            return subprocess.run(args, cwd=tmp, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, check=True, timeout=10).stdout
        call("git", "init", "--quiet", "--template=", str(tree))
        if b"--events-if-available" not in call(binary, "help"):
            raise Problem("ITL lacks optional event launches")
        code = ('import os,sys;sys.exit(0 if all(os.environ.get("ITL_EVENT_"+k) '
                'for k in ("SESSION","START","CLI","INVOCATION")) else 1)')
        subprocess.run([binary, "run", "--events", "--", sys.executable, "-IB", "-c", code],
                       env=env, cwd=tree, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=10)


def policy(root):
    folder = home(root)
    path = folder / "policy.json"
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    doc = read(path)
    if (not isinstance(doc, dict) or doc.get("schema") != SCHEMA or doc.get("root") != str(Path(root).resolve())
            or type(doc.get("enabled")) is not bool):
        raise Problem("invalid managed recording policy")
    if doc["enabled"] and (not all(type(doc.get(k)) is bool for k in
                                   ("all", "keeper", "attempts", "journalWrite", "required"))
                           or not all(isinstance(doc.get(k), list) and all(isinstance(n, str) and n for n in doc[k])
                                      for k in ("briefs", "preparations"))
                           or not all(isinstance(doc.get(k), str) for k in ("binary", "sha256"))):
        raise Problem("invalid managed recording selection")
    return doc


@dataclass
class Selection:
    env: dict
    required: bool = False
    digest: str | None = None
    gap: str | None = None
    features: dict | None = None

    def require(self):
        if self.required and self.gap:
            raise Problem("required ITL recording unavailable (" + self.gap + "). Check managed_recording.py status")

    def describe(self):
        return dict(protocol=PROTOCOL, required=self.required, binarySha256=self.digest, gap=self.gap,
                    attempts=self.env.get("ITL_EVENT_ATTEMPTS") == "1",
                    roster=bool(self.env.get("ITL_EVENT_ATTEMPT_ROSTER")),
                    **({"workerFeatures": self.features} if self.features is not None else {}),
                    journalWrite=bool(self.env.get(GRANT)))


def select(root, queue=None, *, folder=None, keeper=False, environ=None):
    """An existing profile owns all controller selection. A missing one keeps legacy opt-in."""
    queue = queue or {}
    ambient = dict(os.environ if environ is None else environ)
    stripped = clean(ambient)
    try:
        config = policy(root)
    except (OSError, TypeError, ValueError, Problem):
        return Selection(stripped, gap="unreadable-policy")
    if config is None:
        result = Selection(ambient)
    else:
        if not config["enabled"]:
            return Selection(stripped)
        ticket = queue.get("earlySetup") or {}
        matches = config["all"] or queue.get("entry") in config["briefs"] or (
            ticket and (ticket.get("run") in config["preparations"] or queue.get("entry") in config["preparations"]))
        if not (config["keeper"] if keeper else matches):
            return Selection(stripped)
        result = Selection(stripped, config["required"] and not keeper, config["sha256"])
        try:
            if pin(config["binary"]) != result.digest:
                raise Problem("binary changed")
            if config["attempts"]:
                roster = private(home(root) / "attempts")
                stripped.update(ITL_EVENT_ATTEMPTS="1", ITL_EVENT_ATTEMPT_ROSTER=str(roster))
        except (OSError, Problem, ValueError):
            result.gap = "unverified-binary-or-roster"
            return result
        stripped["ITL_EVENT_CLI" if keeper else "ITL_EVENT_LEGS"] = config["binary"]
        if config["journalWrite"] and not keeper:
            stripped[GRANT] = config["binary"]
    if not keeper and folder and result.env.get("ITL_EVENT_LEGS"):
        result.features = worker_features(folder)
        if missing := capabilities(folder):
            result.gap = "worker-missing-" + ",".join(missing)
    return result


def annotate(history, binding, selection):
    from itl_events import event
    kind = "ManagedRecordingGap" if selection.gap else "ManagedRecordingSelected"
    history.append([event("managed-recording", binding, kind, selection.describe(), inputs=[binding])])


def keeper_env(root):
    selected = select(root, keeper=True)
    if selected.gap:
        print("ITL keeper recording unavailable (" + selected.gap + ")", file=sys.stderr)
    return selected.env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    configure = commands.add_parser("configure")
    configure.add_argument("--itl", type=Path, required=True)
    configure.add_argument("--brief", action="append", default=[])
    configure.add_argument("--preparation", action="append", default=[])
    for flag in ("all", "keeper", "attempts", "journal-write", "required"):
        configure.add_argument("--" + flag, action="store_true")
    commands.add_parser("disable")
    status = commands.add_parser("status")
    status.add_argument("--worker", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    target = home(root)
    try:
        if args.command == "status":
            doc = policy(root)
            status = dict(policy=doc or "legacy-environment", protocol=PROTOCOL,
                          workerMissing=capabilities(args.worker or root),
                          workerFeatures=worker_features(args.worker or root))
            if doc and doc["enabled"]:
                status["pinMatches"] = pin(doc["binary"]) == doc["sha256"]
            print(json.dumps(status, indent=2))
            return
        if not (root / "llm-dlc/tools/single_run.py").is_file() or target.is_relative_to(root):
            raise Problem("choose the integration checkout with a separate private recording directory")
        private(target, create=True)
        doc = dict(schema=SCHEMA, root=str(root), enabled=args.command == "configure")
        if doc["enabled"]:
            if not (args.all or args.brief or args.preparation or args.keeper):
                raise Problem("select a brief, preparation, all controllers or the keeper")
            digest = pin(args.itl)
            probe(args.itl, target)
            if pin(args.itl) != digest:
                raise Problem("binary changed during rehearsal")
            if args.attempts:
                private(target / "attempts", create=True)
            doc.update(binary=str(args.itl), sha256=digest, all=args.all, briefs=args.brief,
                       preparations=args.preparation, keeper=args.keeper, attempts=args.attempts,
                       journalWrite=args.journal_write, required=args.required)
        write(target / "policy.json", doc)
        print("Saved local recording policy", target / "policy.json")
    except (OSError, ValueError, Problem, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
