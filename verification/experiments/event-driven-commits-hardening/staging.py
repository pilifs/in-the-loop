"""Drive the landed writer on one persistent release rehearsal. Its only remote is a local directory."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import rehearsal
import sync

BASE = "04b284e645186328c8f360ff8fee2d3ad39099b1"
LINE = "refs/itl/writer/v1/line"
NAMES = {"pulsar": "writer03-pulsar", "junit": "writer03-junit"}
DEFAULT = "writer03-two-pr-01"


def output(args, cwd, env=None):
    return subprocess.check_output(args, cwd=cwd, env=env, text=True).strip()


def write_json(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


def check_remote(scope):
    checkout = scope / "checkout"
    if (scope / sync.REHEARSAL_MARK).read_text().strip() != scope.name:
        raise ValueError("missing rehearsal ownership marker")
    if (checkout / ".git" / sync.REHEARSAL_CHECKOUT).read_text().strip() != scope.name:
        raise ValueError("checkout belongs to another rehearsal")
    if output(["git", "remote"], checkout) != "origin":
        raise ValueError("unexpected rehearsal remotes")
    for flags in ([], ["--push"]):
        urls = output(["git", "remote", "get-url", *flags, "--all", "origin"], checkout).splitlines()
        if urls != [str(scope / "remote.git")]:
            raise ValueError("the checkout does not use its own bare remote")
    return checkout


def environment(scope):
    env = rehearsal.environment(scope, scope.name)
    env.update(XDG_CACHE_HOME=str(scope / "cache"), TMPDIR=str(scope / "tmp"),
               VERIFY_REPO_STORE=str(scope / "jobs"), BRIEF_QUEUE_INBOX=str(scope / "inbox"),
               ITL_TEST_RUNS=str(scope / "test-runs"), PYTHONDONTWRITEBYTECODE="1")
    return env


def tool(folder, env, *args):
    return output([sys.executable, str(folder / "llm-dlc/tools/sync.py"), *args], folder, env)


def refs(scope):
    checkout = check_remote(scope)
    lines = output(["git", "ls-remote", "origin", "refs/heads/*", "refs/tags/promotion-alpha/*"], checkout)
    return {ref: sha for sha, ref in (row.split() for row in lines.splitlines())}


def member_folder(scope, role):
    return scope / ("checkout-" + NAMES[role])


def initialize(scope):
    import run_common
    import single_run

    scope.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    scope.mkdir(mode=0o700, exist_ok=True)
    if scope.is_symlink() or scope.stat().st_uid != os.getuid() or scope.stat().st_mode & 0o077:
        raise ValueError("the staging directory must be private and owned by this account")
    with (scope / "setup.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        saved = scope / "initial.json"
        if saved.exists():
            check_remote(scope)
            return json.loads(saved.read_bytes())
        marker = scope / sync.REHEARSAL_MARK
        if not marker.exists():
            if any(p.name != "setup.lock" for p in scope.iterdir()):
                raise ValueError("unowned staging directory is occupied")
            marker.write_text(scope.name + "\n")
            write_json(scope / rehearsal.OWNER, {"keep": True, "at": rehearsal.promotion.utc()})
        if marker.read_text().strip() != scope.name:
            raise ValueError("another rehearsal owns this directory")
        for name in ("tmp", "cache", "jobs", "inbox", "cdn", "store"):
            (scope / name).mkdir(mode=0o700, exist_ok=True)
        if shutil.disk_usage(scope).free < 3 * rehearsal.ROOM:
            raise ValueError("the three real workspaces exceed staging headroom")
        if not (scope / "checkout" / ".jj").is_dir():
            rehearsal.stand_ins(sync.services(), scope, BASE, BASE, BASE)
        checkout = check_remote(scope)
        if not (scope / "seed.json").exists():
            seed = rehearsal.seed(sync.services(), scope, BASE, BASE)
            write_json(scope / "seed.json", {k: seed[k] for k in ("facts", "decided", "journal", "pending", "missing")})
        env = environment(scope)
        initial = refs(scope)
        if {initial.get("refs/heads/" + name) for name in ("main", "develop")} != {BASE}:
            raise ValueError("the staging branches moved before provisioning finished")
        admitted = json.loads(tool(checkout, env, "writer", "init", "--base", BASE, "--repository", scope.name))
        active = json.loads(tool(checkout, env, "writer", "activate", "--version", "1"))
        poll = json.loads(tool(checkout, env, "writer", "polling", "status", "--queue", "brief-queue"))
        if poll["authority"] != "watcher-only":
            raise ValueError("the staging queue already has an armed poller")
        members = {}
        for role, name in NAMES.items():
            selected = json.loads(tool(checkout, env, "writer", "select-parent", "--run", name,
                                       "--generation", "1", "--rev", BASE))
            path, _ = single_run.workspace_folder(single_run.Run(checkout, name), name, BASE)
            if path.resolve() != member_folder(scope, role) or run_common.working_parents(path) != [BASE]:
                raise ValueError("the selected member opened another workspace or parent")
            members[role] = {"workspace": name, "parent": BASE, "selection": selected}
        record = {"schema": "itl-hardening-staging/v1", "scope": scope.name, "created": rehearsal.promotion.utc(),
                  "tools": BASE, "writerRef": LINE, "initial": initial, "installed": admitted, "active": active,
                  "polling": poll, "members": members, "freeBytes": shutil.disk_usage(scope).free,
                  "destinations": {"git": "remote.git", "archive": "store", "served": "cdn"}}
        write_json(saved, record)
        return record


def scoped_cli(scope, role, args):
    checkout = check_remote(scope)
    env = environment(scope)
    if role != "watcher":
        checkout = member_folder(scope, role)
        if checkout.is_symlink() or not checkout.is_dir():
            raise ValueError("this producer workspace is unavailable")
        actual = output(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"], checkout, env)
        if Path(actual).resolve() != scope / "checkout":
            raise ValueError("the producer belongs to a different writer")
    allowed = {"commit", "trace", "writer"} if role != "watcher" else {"checkpoint", "release", "trace", "writer"}
    if not args or args[0] not in allowed or "--skip-tests" in args:
        raise ValueError("unknown scope operation or unsupported test exception")
    if args[0] == "release" and (len(args) < 2 or args[1] not in ("--rev", "show")):
        raise ValueError("use the selected revision or read its release record")
    if args[:2] in (["writer", "serve"], ["writer", "polling"]) and args[2:3] != ["status"]:
        raise ValueError("this rehearsal uses individual deliveries and watcher-only polling")
    return subprocess.call([sys.executable, str(checkout / "llm-dlc/tools/sync.py"), *args], cwd=checkout, env=env)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", default=DEFAULT, help="a new writer03- name starts an independent replay")
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("init")
    sub.add_parser("refs")
    call = sub.add_parser("call")
    call.add_argument("role", choices=["watcher", *NAMES])
    call.add_argument("args", nargs=argparse.REMAINDER)
    args = p.parse_args()
    if not re.fullmatch(r"writer03-[a-z0-9][a-z0-9-]{1,54}", args.name):
        p.error("the name must identify a writer03 rehearsal")
    scope = Path.home() / ".cache/in-the-loop/rehearsals" / args.name
    if args.action == "call":
        return scoped_cli(scope, args.role, args.args)
    result = initialize(scope) if args.action == "init" else refs(scope)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
