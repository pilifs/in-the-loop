"""One disposable Git repository, work journal and signing process per rehearsal."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

from engine.python import itl_work as itl
from factory import ROOT
from factory.base import pairing
from factory.base.refs import key
from factory.rules.pair_dispatch import canonical, require
from factory.services.dispatch_files import Vault, read_file
from factory.services.dispatch_signing import Verifier
from factory.services.pair_dispatch import Dispatch

TEAMS = ("Birch", "Cedar", "Elm", "Fir", "Juniper", "Oak", "Pine", "Willow",
         "Ash", "Aspen", "Beech", "Lime", "Maple", "Pear", "Plum", "Rose")
ADVISOR = "Sketch"


def sample(count):
    require(1 <= count <= 32, "choose 1 to 32 fictional recipients")
    members, sections = [], []
    for i in range(0, count, 2):
        team = TEAMS[i // 2]
        group = [team + "-W", team + "-R"][:count-i]
        members.extend(group)
        sections.append(dict(members=group, text=f"Find a leaf from the {team} tree."))
    return dict(seats=members, message="Please prepare a page for the class album.",
                everybody="Describe its color in a sentence.", sections=sections)


def fixtures(work, packet, sessions):
    actors, changes = {}, []
    names = packet["seats"]
    for i, name in enumerate([*names, ADVISOR]):
        client = "claude" if name == ADVISOR else "codex" if i % 2 == 0 else "agy" if i == 15 else "claude"
        actor = actors[name] = itl.agent(client, sessions.get(name, str(uuid.uuid4())))
        role = "actions" if name == ADVISOR else "reviewer" if i % 2 else "worker"
        data = dict(seat=name, role=role, team=name.split("-")[0], round="album")
        if role in pairing.EDITORS:
            data.update(workspace=name, folder=key(["trial", name]))
            changes.extend([itl.put("pairs/workspace/" + name, name, 0),
                            itl.put("pairs/home/" + name, data["folder"], 0)])
        ref, owner = key(["assignment", name, data["team"], "album"]), pairing.session(actor)
        changes.extend([itl.record(ref, "PairAssigned", 1, "pairs/" + ref, data, actor=actor, inputs=[]),
                        itl.put(pairing.active(name), ref, 0), itl.put("pairs/owner/" + name, owner, 0),
                        itl.put(owner, name, 0)])
    work.apply(*changes)
    return actors


@dataclass
class Lab:
    dispatch: Dispatch
    packet: Path
    actors: dict
    child: subprocess.Popen | None

    def sign(self, payload):
        require(self.child is not None, "this rehearsal needs an external signer")
        self.child.stdin.write(payload + b"\n")
        self.child.stdin.flush()
        return bytes.fromhex(self.child.stdout.readline().decode())

    def draft(self):
        return self.dispatch.draft(self.packet, ADVISOR, self.actors[ADVISOR])


@contextmanager
def rehearsal(count=16, *, sessions=None, relay_names=None, public=None):
    """Never inherit a parent checkout, a caller identity, hooks, or a work state home."""
    packet = sample(count)
    with tempfile.TemporaryDirectory(prefix="pair-message-") as temporary:
        top = Path(temporary)
        root = top / "git"
        root.mkdir()
        env = dict(PATH=os.environ["PATH"], HOME=temporary, TMPDIR=temporary,
                   XDG_STATE_HOME=str(top / "state"), ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")
        def setup(*args):
            return subprocess.run(args, env=env, cwd=root, check=True, timeout=4, capture_output=True).stdout

        setup("git", "init", "-q", str(root.absolute()))
        require(Path(os.fsdecode(setup("git", "rev-parse", "--show-toplevel").strip())) == root.resolve(),
                "not a fresh rehearsal repository")
        kinds = root / ".itl/events"
        kinds.mkdir(parents=True)
        for filename in ("pairs.toml", "pair-dispatch.toml"):
            shutil.copy(ROOT / ".itl/events" / filename, kinds)
        setup("itl", "work", "init")
        setup("itl", "work", "kinds", "update", "--by", "service:dispatch-lab")

        work = trial_work(top)
        actors = fixtures(work, packet, sessions or {})
        directory = top / "claude-directory.json"
        directory.write_bytes(canonical(claude_directory(actors, relay_names or {})))
        directory.chmod(0o600)
        source = top / "example.json"
        source.write_bytes(canonical(packet))
        with signer(env, public) as (verifier, child):
            service = Dispatch(work, Vault(top / "private"), key(["trial", str(root)]), verifier)
            marker = top / "rehearsal.pub"
            marker.write_text(verifier.public)
            marker.chmod(0o600)
            yield Lab(service, source, actors, child)


@contextmanager
def signer(env, public):
    if public is not None:
        yield Verifier(public, True), None
        return
    with subprocess.Popen([sys.executable, "-B", "-m", "factory.services.dispatch_trial_signer"],
                          cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            yield Verifier(child.stdout.readline().decode().strip(), True), child
        finally:
            child.stdin.close()


def trial_work(top):
    env = dict(PATH=os.environ["PATH"], HOME=str(top), TMPDIR=str(top),
               XDG_STATE_HOME=str(top / "state"), ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")

    def isolated(args, text, directory, timeout):
        result = subprocess.run(args, cwd=top / "git", env=env, input=text, capture_output=True, timeout=timeout)
        return result.returncode, result.stdout, result.stderr.decode()

    return itl.Work(top / "git", by=itl.service("dispatch-lab"), run=isolated, timeout=4)


def connect():
    """The only CLI backend. No fallback to the installation or its work journal."""
    value = os.environ.get("ITL_DISPATCH_TRIAL")
    require(value, "live dispatch is off in a checkout, use the rehearsal or /usr/local/lib/itl-pairs/dispatch")
    top = Path(value)
    require(top.is_absolute() and top.name.startswith("pair-message-") and top.resolve() == top
            and top.stat().st_uid == os.getuid() and not top.stat().st_mode & 0o077,
            "expected a private rehearsal directory")
    for name in ("git/.git", "state", "private"):
        folder = top / name
        require(folder.is_dir() and folder.resolve() == folder, "not an isolated rehearsal")
    verifier = Verifier(read_file(top / "rehearsal.pub", 2048, private=True).decode("ascii"), True)
    return Dispatch(trial_work(top), Vault(top / "private"), key(["trial", str(top / "git")]), verifier)

def claude_directory(actors, names):
    return [dict(sessionId=a["id"], name=names.get(seat, "Session-" + seat))
            for seat, a in actors.items() if a["client"] == "claude"]
