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
from .dispatch_files import Vault
from .dispatch_signing import Verifier
from .pair_dispatch import Dispatch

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


def fixtures(work, packet):
    actors, changes = {}, []
    names = packet["seats"]
    for i, name in enumerate([*names, ADVISOR]):
        client = "claude" if name == ADVISOR else "codex" if i % 2 == 0 else "agy" if i == 15 else "claude"
        actor = actors[name] = itl.agent(client, str(uuid.uuid4()))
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
    child: subprocess.Popen

    def sign(self, payload):
        self.child.stdin.write(payload + b"\n")
        self.child.stdin.flush()
        return bytes.fromhex(self.child.stdout.readline().decode())

    def draft(self):
        return self.dispatch.draft(self.packet, ADVISOR, self.actors[ADVISOR])


@contextmanager
def rehearsal(count=16):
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

        setup("git", "init", "-q")
        require(Path(os.fsdecode(setup("git", "rev-parse", "--show-toplevel").strip())) == root.resolve(),
                "not a fresh rehearsal repository")
        kinds = root / ".itl/events"
        kinds.mkdir(parents=True)
        for filename in ("pairs.toml", "pair-dispatch.toml"):
            shutil.copy(ROOT / ".itl/events" / filename, kinds)
        setup("itl", "work", "init")
        setup("itl", "work", "kinds", "update", "--by", "service:dispatch-lab")

        def isolated(args, text, directory, timeout):
            result = subprocess.run(args, cwd=root, env=env, input=text, capture_output=True, timeout=timeout)
            return result.returncode, result.stdout, result.stderr.decode()

        work = itl.Work(root, by=itl.service("dispatch-lab"), run=isolated, timeout=4)
        actors = fixtures(work, packet)
        source = top / "example.json"
        source.write_bytes(canonical(packet))
        with subprocess.Popen([sys.executable, "-B", "-m", "factory.services.dispatch_trial_signer"],
                              cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            try:
                verifier = Verifier(child.stdout.readline().decode().strip(), True)
                service = Dispatch(work, Vault(top / "private"), key(["trial", str(root)]), verifier)
                yield Lab(service, source, actors, child)
            finally:
                child.stdin.close()
