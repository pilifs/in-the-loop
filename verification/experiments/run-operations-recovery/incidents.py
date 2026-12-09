"""Rebuild the Pulsar parent and replay Jackson's handoff without polling the host queue."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import single_run
import sync
from test_wave_operations import Wave


def command(folder, *args, data=None, env=None):
    return subprocess.run(args, cwd=folder, input=data, capture_output=True, check=True,
                          env=env).stdout.decode().strip()


def pulsar(folder):
    repo = folder / "history"
    repo.mkdir()
    env = dict(os.environ, GIT_AUTHOR_NAME="Receipt fixture", GIT_COMMITTER_NAME="Receipt fixture",
               GIT_AUTHOR_EMAIL="fixture@localhost", GIT_COMMITTER_EMAIL="fixture@localhost",
               GIT_AUTHOR_DATE="2026-12-07T00:00:00Z", GIT_COMMITTER_DATE="2026-12-07T00:00:00Z",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def git(*args, data=None):
        return command(repo, "git", *args, data=data, env=env)

    def commit(message, *parents):
        tree = git("write-tree")
        flags = [value for parent in parents for value in ("-p", parent)]
        return git("commit-tree", tree, *flags, "-m", message)

    git("init", "-q", "--object-format=sha1", "-b", "candidate")
    payload = b"synthetic available proof output\n"
    sha = hashlib.sha256(payload).hexdigest()
    (repo / "payload").write_bytes(payload)
    (repo / "bindings.json").write_text(json.dumps({"peer": [sha]}) + "\n")
    git("add", "bindings.json", "payload")
    base = commit("Fixture base")
    peer = commit(f"Valid member\n\nLLM-Trace: peer sha256:{sha}", base)
    member = commit(f"Affected member\n\nLLM-Trace: affected sha256:{sha}", peer)
    candidate = commit("Launcher parent", member)
    first = commit("First checked tree", candidate)
    (repo / "bindings.json").write_text(json.dumps({"peer": [sha], "affected": [sha]}) + "\n")
    git("add", "bindings.json")
    producer = commit("Producer records the binding", base)
    later = commit("Admit producer update", first, producer)
    for name, sha1 in {"candidate": candidate, "first": first, "producer": producer, "later": later}.items():
        git("update-ref", "refs/heads/" + name, sha1)
    git("read-tree", "--reset", "-u", candidate)
    command(repo, "jj", "git", "init", "--colocate")
    workspace, created = single_run.workspace_folder(SimpleNamespace(root=repo), "affected-member")
    selected = command(workspace, "jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@-", "-T", "commit_id")
    assert created and selected == candidate

    def inspect(revision):
        bindings = json.loads(git("show", revision + ":bindings.json"))
        available = hashlib.sha256(subprocess.check_output(["git", "show", revision + ":payload"], cwd=repo)).hexdigest()
        members = {}
        for tip in git("rev-list", revision).splitlines():
            for sid, digest in sync.session_trailers(git("show", "-s", "--format=%B", tip)):
                members[sid] = {"member": tip, "payloadAvailable": digest == available,
                                "binding": digest in bindings.get(sid, [])}
        return {"commit": revision, "tree": git("rev-parse", revision + "^{tree}"), "members": members}

    before, after = inspect(first), inspect(later)
    assert before["members"]["peer"]["binding"] and not before["members"]["affected"]["binding"]
    assert all(m["payloadAvailable"] for m in before["members"].values())
    assert all(m["binding"] for m in after["members"].values())
    return {"selectedParent": selected, "producer": producer, "digest": sha, "first": before, "later": after}


def replay_jackson():
    """Withhold the watcher call across the clean end, then reopen its queue and admit the next stage."""
    test = unittest.TestCase()
    try:
        wave = Wave(test, generate=1, setup=1, sessions=1)
        wave.case(0)
        wave.poll()
        wave.tick()
        saved = wave.root / "queue.json"
        saved.write_text(json.dumps(wave.data))
        wave.data = json.loads(saved.read_bytes())
        seed = len(wave.starts)
        before = {"landings": len(wave.lands), "admissions": len(wave.starts) - seed}
        wave.poll()
        after = {"landings": len(wave.lands), "admissions": len(wave.starts) - seed}
        assert before == {"landings": 0, "admissions": 0} and after == {"landings": 1, "admissions": 1}
        wave.poll()
        assert (len(wave.lands), len(wave.starts) - seed) == (1, 1)
        return {"beforeOrdinaryPoll": before, "afterOrdinaryPoll": after, "afterIdenticalPoll": after,
                "authorization": "watcher ordinary poll, autoLand enabled, clean exit and ready sibling stage"}
    finally:
        test.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", type=Path, help="rebuild the inspectable Git and jj fixture in this empty directory")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = args.keep or Path(tmp)
        folder.mkdir(exist_ok=True, parents=True)
        print(json.dumps({"pulsar": pulsar(folder), "jackson": replay_jackson()}, indent=2))
