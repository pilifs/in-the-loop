"""Drive the landed writer on one persistent release rehearsal. Its only remote is a local directory."""

from __future__ import annotations

import argparse
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import rehearsal
import sync

BASE = "04b284e645186328c8f360ff8fee2d3ad39099b1"
LINE = "refs/itl/writer/v1/line"
NAMES = {"pulsar": "proof-line-writer03-pulsar", "junit": "proof-line-writer03-junit"}
DEFAULT = "writer03-two-pr-01"
FAMILY = "event-driven-commits-hardening"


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


def readback(scope, args):
    """Check the bare remote from another checkout. Only lengths and digests leave the reader."""
    check_remote(scope)
    for revision in (args.commit, args.binding or args.commit, args.older or args.commit):
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("reader selections must be full commit IDs")
    env = environment(scope)
    with tempfile.TemporaryDirectory(dir=scope / "tmp", prefix="independent-reader-") as temp:
        reader = Path(temp) / "reader"
        output(["git", "clone", "--quiet", "--shared", "--no-checkout", str(scope / "remote.git"), str(reader)],
               scope, env)
        output(["git", "sparse-checkout", "set", "--no-cone", "/llm-dlc/standing-sessions.json"], reader, env)
        output(["git", "checkout", "--quiet", "--detach", args.commit], reader, env)
        git = lambda *words: output(["git", *words], reader, env)
        main, develop = (git("rev-parse", "refs/remotes/origin/" + name) for name in ("main", "develop"))
        binding = args.binding or args.commit
        git("merge-base", "--is-ancestor", binding, args.commit)
        git("merge-base", "--is-ancestor", args.commit, develop)
        if args.older:
            git("merge-base", "--is-ancestor", args.older, args.commit)
        cuts = []
        for sid, sha in sync.session_trailers(git("show", "-s", "--format=%B", binding)):
            if sid != args.session or not sha:
                continue
            if not re.fullmatch("[a-zA-Z0-9_-]+", sid) or not re.fullmatch("[a-f0-9]{64}", sha):
                raise ValueError("malformed session or content digest in the selected commit")
            rel = "llm-dlc/traces/" + sid + "/manifest.json"
            manifest = json.loads(git("show", args.commit + ":" + rel))
            cut = manifest["logs"][sha]
            loc = "raw-traces/" + sid + "/" + sha + ".jsonl.gz"
            served = scope / "cdn" / loc
            row = {"session": sid, "sha256": sha, "sealedBytes": cut["bytes"], "cutId": cut["cutId"],
                   "locator": loc, "available": served.is_file()}
            if served.is_file():
                with served.open("rb") as stream:
                    row["gzipSha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
                digest, size = hashlib.sha256(), 0
                with gzip.open(served, "rb") as stream:
                    while chunk := stream.read(1024 * 1024):
                        digest.update(chunk)
                        size += len(chunk)
                row.update(readbackSha256=digest.hexdigest(), readbackBytes=size)
                if (row["readbackSha256"], size) != (sha, cut["bytes"]):
                    raise ValueError("served bytes differ from the committed cut")
            if (args.visibility == "served") != row["available"]:
                raise ValueError("unexpected served availability at " + loc)
            cuts.append(row)
        if not cuts:
            raise ValueError("no digest-bound trailer for the requested producer on the selected binding commit")
        wanted = [args.commit, *([args.older] if args.older else [])]
        tags = {}
        for target in wanted:
            ref = "refs/tags/promotion-alpha/" + target
            if subprocess.run(["git", "show-ref", "--quiet", "--verify", ref], cwd=reader).returncode == 1:
                tags[target] = None
                continue
            if git("cat-file", "-t", ref) != "tag" or git("rev-parse", ref + "^{}") != target:
                raise ValueError("invalid annotated promotion tag for " + target)
            tags[target] = git("rev-parse", ref)
        return {"schema": "itl-hardening-independent-readback/v1", "at": rehearsal.promotion.utc(),
                "commit": git("rev-parse", "HEAD"), "binding": binding, "main": main, "develop": develop,
                "tags": tags, "cuts": cuts}


def member_folder(scope, role):
    record = scope / "initial.json"
    name = json.loads(record.read_bytes())["members"][role]["workspace"] if record.is_file() else NAMES[role]
    return scope / ("checkout-" + name)


def bind(scope, role, member):
    """Claim a staging worktree from the real queue's running member and its existing scope."""
    import queue_state
    import single_run
    sys.path.insert(0, str(ROOT / "jobs"))
    import assembly_records

    checkout = check_remote(scope)
    member = member.resolve()
    marker = assembly_records.worker(member)
    if not marker:
        raise ValueError("run bind from the queue member's assigned proof workspace")
    source = queue_state.watcher_root(member)
    queue = queue_state.read(source)
    matches = [e for e in queue["entries"] if (e.get("member") or {}).get("parent") == FAMILY
               and e["member"].get("position") == role and e.get("project") == marker["case"]
               and e.get("generation") == marker["generation"]
               and (e.get("runs") or {}).get("domain") == marker["producer"]]
    if len(matches) != 1 or marker.get("family") != FAMILY:
        raise ValueError("the assigned case, generation and domain run must match the released round")
    entry, = matches
    if queue.get("hold") or entry.get("parked") or entry.get("held") or entry.get("state") != "domain":
        raise ValueError("the real queue has not authorized this domain member to proceed")
    info = {k: marker[k] for k in ("case", "generation", "producer", "family")}
    folder = member_folder(scope, role)
    binding = {"scope": info, "entry": entry["name"], "slot": entry["member"]["slot"],
               "stagingWorkspace": str(folder), "round": entry["member"]["round"]}
    saved = scope / (role + "-member.json")
    if saved.is_file() and json.loads(saved.read_bytes()) != binding:
        raise ValueError("another queue member is already bound to this role")
    run = single_run.Run(checkout, info["producer"])
    if (old := run.read().get("scope")) and old != info:
        raise ValueError("another member generation already holds this staging workspace")
    target = folder / assembly_records.MARKER
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    single_run.claim_workspace(folder, NAMES[role], target, json.dumps(info), info)
    run.update(name=info["producer"], folder=str(folder), workspace=NAMES[role], scope=info)
    # Mirror the dispatcher-issued record under the staging queue's lock. Only the real
    # dispatcher owns the paid launch. The staging queue supplies the watcher's scope check.
    with queue_state.locked(checkout, "register released hardening member") as local:
        existing = [e for e in local["entries"] if e["name"] == entry["name"]]
        if existing and existing[0].get("generation") != info["generation"]:
            raise ValueError("staging queue generation has changed")
        if not existing:
            local["entries"].append(entry)
    write_json(saved, binding)
    return binding


def submission(scope, role):
    import single_run
    checkout = check_remote(scope)
    folder = member_folder(scope, role)
    saved = scope / (role + "-member.json")
    if not saved.is_file():
        raise ValueError("bind the released member before reading its logical submission")
    real_run = json.loads(saved.read_bytes())["scope"]["producer"]
    run = single_run.Run(checkout, real_run)
    owner = run.read().get("scope")
    if not owner:
        raise ValueError("bind the queue member before its first case landing")
    change = output(["jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@-", "-T", "change_id"], folder)
    candidate = output(["jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@-", "-T", "commit_id"], folder)
    return {"submission": f"land/{real_run}/{owner['generation']}/{change}",
            "candidate": candidate, "scope": owner}


def land(scope, role, drop):
    """The watcher calls its normal landing. Only the transport discards the first successful reply."""
    checkout = check_remote(scope)
    prepared = submission(scope, role)
    code = (
        "import json,sys;from pathlib import Path;sys.path.insert(0,'llm-dlc/tools');"
        "import landing,single_run;print(json.dumps(landing.land(single_run.Run(Path.cwd(),sys.argv[1]),sys.argv[2])))"
    )
    if drop and role != "pulsar":
        raise ValueError("the lost reply belongs to the first Pulsar case landing")
    saved = scope / (role + "-request.json")
    if saved.exists() and json.loads(saved.read_bytes()) != prepared:
        raise ValueError("this workspace has another committed candidate since the first request")
    if not saved.exists():
        write_json(saved, prepared)
    ack = json.loads(output([sys.executable, "-c", code, prepared["scope"]["producer"], NAMES[role]],
                            checkout, environment(scope)))
    if ack["submission"] != prepared["submission"] or ack["landed"] not in ("accepted", "satisfied"):
        raise ValueError("the watcher returned another submission")
    if drop:
        try:
            # The receiver has no acknowledgement bytes. Independent Git and receipt readers remain available.
            (scope / (role + "-reply-dropped")).touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            pass
        else:
            return 75
    print(json.dumps(ack, indent=2))
    return 0


def restore_pulsar(scope, remove):
    """Verify private custody with fresh ordinary readers on either side of producer loss."""
    checkout = check_remote(scope)
    env = environment(scope)
    request = json.loads((scope / "pulsar-request.json").read_bytes())
    receipt = json.loads(tool(checkout, env, "writer", "receipt", request["submission"]))
    cut, = receipt["evidence"]["bindings"]
    if (receipt["state"], receipt["phase"], receipt["after"], cut["session"], cut["access"]) != (
        "accepted", request["scope"], request["candidate"], receipt["producer"], "ordinary"
    ):
        raise ValueError("the admitted Pulsar submission must own one ordinary cut")
    status = json.loads(tool(checkout, env, "writer", "status", "--commit", receipt["after"]))
    landing, = (e for e in status["observations"] if e["kind"] == "CommitLanded"
                and e["submission"] == request["submission"])
    transfer, = (d for d in status["deliveries"] if d["event"] == landing["id"] and d["consumer"] == "private-transfer")
    if transfer["state"] != "done" or transfer["detail"]["verified"] != 1:
        raise ValueError("the private archive has not acknowledged Pulsar's cut")
    occurrence, = transfer["detail"]["occurrences"]
    folder = scope / ("checkout-" + NAMES["pulsar"])
    if scope.is_symlink() or folder.is_symlink() or member_folder(scope, "pulsar") != folder:
        raise ValueError("unexpected Pulsar rehearsal workspace")

    def cold_read():
        with tempfile.TemporaryDirectory(dir=scope / "tmp", prefix="archive-reader-") as tmp:
            temp = Path(tmp)
            reader = {**env, "ITL_ORIGINALS_CACHE": str(temp / "empty-cache")}
            payload = temp / (cut["sha256"] + ".jsonl")
            result = json.loads(output([sys.executable, "llm-dlc/tools/artifacts.py", "fetch", occurrence,
                                        "--flat", "--to", str(payload)], checkout, reader))
            with payload.open("rb") as stream:
                sha = hashlib.file_digest(stream, "sha256").hexdigest()
            if (result["id"], result["files"], result["bytes"], sha) != (occurrence, 1, cut["bytes"], cut["sha256"]):
                raise ValueError("the independently restored bytes differ from the admitted cut")
            return {"at": rehearsal.promotion.utc(), "bytes": result["bytes"], "sha256": sha,
                    "workspacePresent": folder.is_dir(), "readerCacheInitiallyEmpty": True}

    before = cold_read()
    removed = False
    if remove and folder.exists():
        binding = json.loads((scope / "pulsar-member.json").read_bytes())
        if (binding["stagingWorkspace"] != str(folder) or binding["scope"] != request["scope"]
                or submission(scope, "pulsar") != request
                or output(["jj", "workspace", "root", "--name", "default"], folder, env) != str(checkout)
                or output(["jj", "diff", "--name-only"], folder, env)):
            raise ValueError("Pulsar's disposable staging workspace differs from the admitted producer")
        output(["jj", "workspace", "forget", NAMES["pulsar"]], checkout, env)
        shutil.rmtree(folder)
        removed = True
    return {"submission": request["submission"], "descriptor": receipt["descriptor"], "occurrence": occurrence,
            "cutId": cut["cutId"], "privateTransfer": transfer, "before": before,
            "removedThisInvocation": removed, "after": cold_read() if removed else before}


def initialize(scope, revision):
    import queue_state
    import run_common
    import single_run

    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("the staging baseline needs a full Git commit ID")
    subprocess.run(["git", "merge-base", "--is-ancestor", BASE, revision], check=True, cwd=ROOT)
    scope.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    scope.mkdir(mode=0o700, exist_ok=True)
    if scope.is_symlink() or scope.stat().st_uid != os.getuid() or scope.stat().st_mode & 0o077:
        raise ValueError("the staging directory must be private and owned by this account")
    with (scope / "setup.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        saved = scope / "initial.json"
        if saved.exists():
            check_remote(scope)
            initial = json.loads(saved.read_bytes())
            if initial["tools"] != revision:
                raise ValueError("use a new scope for a different baseline")
            return initial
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
            rehearsal.stand_ins(sync.services(), scope, revision, revision, revision)
        checkout = check_remote(scope)
        with queue_state.locked(checkout, "initialize private hardening queue") as local:
            if local["entries"]:
                raise ValueError("the staging queue was occupied before its baseline was sealed")
        if not (scope / "seed.json").exists():
            seed = rehearsal.seed(sync.services(), scope, revision, revision)
            write_json(scope / "seed.json", {k: seed[k] for k in ("facts", "decided", "journal", "pending", "missing")})
        env = environment(scope)
        initial = refs(scope)
        if {initial.get("refs/heads/" + name) for name in ("main", "develop")} != {revision}:
            raise ValueError("the staging branches moved before provisioning finished")
        admitted = json.loads(tool(checkout, env, "writer", "init", "--base", revision, "--repository", scope.name))
        active = json.loads(tool(checkout, env, "writer", "activate", "--version", "1"))
        poll = json.loads(tool(checkout, env, "writer", "polling", "status", "--queue", "brief-queue"))
        if poll["authority"] != "watcher-only":
            raise ValueError("the staging queue already has an armed poller")
        members = {}
        for role, name in NAMES.items():
            selected = json.loads(tool(checkout, env, "writer", "select-parent", "--run", name,
                                       "--generation", "1", "--rev", revision))
            path, _ = single_run.workspace_folder(single_run.Run(checkout, name), name, revision)
            if path.resolve() != member_folder(scope, role) or run_common.working_parents(path) != [revision]:
                raise ValueError("the selected member opened another workspace or parent")
            members[role] = {"workspace": name, "parent": revision, "selection": selected}
        record = {"schema": "itl-hardening-staging/v1", "scope": scope.name, "created": rehearsal.promotion.utc(),
                  "tools": revision, "writerRef": LINE, "initial": initial, "installed": admitted, "active": active,
                  "polling": poll, "members": members, "freeBytes": shutil.disk_usage(scope).free,
                  "queue": {"file": str(queue_state.QUEUE), "sourceFamily": FAMILY, "initialEntries": 0,
                            "freshProofStarts": {"pulsar": 1, "junit": 0}, "paidLaunchOwner": "brief-queue round"},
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
        if (checkout / ".git").exists():
            for flags in ([], ["--push"]):
                if output(["git", "remote", "get-url", *flags, "--all", "origin"], checkout, env) != str(scope / "remote.git"):
                    raise ValueError("the producer has a different Git destination")
    allowed = {"commit", "trace", "writer"} if role != "watcher" else {"checkpoint", "release", "trace", "writer"}
    if not args or args[0] not in allowed or "--skip-tests" in args:
        raise ValueError("unknown scope operation or unsupported test exception")
    if args[0] == "release" and (len(args) < 2 or args[1] not in ("--rev", "show")):
        raise ValueError("use the selected revision or read its release record")
    if args[:2] in (["writer", "serve"], ["writer", "polling"]) and args[2:3] != ["status"]:
        raise ValueError("this rehearsal uses individual deliveries and watcher-only polling")
    return subprocess.call([sys.executable, str(checkout / "llm-dlc/tools/sync.py"), *args], cwd=checkout, env=env)


def coverage(scope, revision):
    checkout = check_remote(scope)
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("select a full admitted Git revision for coverage")
    develop = refs(scope)["refs/heads/develop"]
    for tip in (LINE, develop):
        output(["git", "merge-base", "--is-ancestor", revision, tip], checkout)
    log = scope / "coverage" / revision
    log.mkdir(mode=0o700, parents=True, exist_ok=True)
    code = (
        "import json,sys;from pathlib import Path;sys.path.insert(0,'llm-dlc/tools');import promotion,sync;"
        "state={'id':'writer03-'+sys.argv[1],'commit':sys.argv[1],'tree':sys.argv[2]};"
        "print(json.dumps(promotion.gate(sync.services(),state,Path(sys.argv[3]),None)))"
    )
    tree = output(["git", "rev-parse", revision + "^{tree}"], checkout)
    return subprocess.call([sys.executable, "-c", code, revision, tree, str(log)], cwd=checkout, env=environment(scope))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", default=DEFAULT, help="a new writer03- name starts an independent replay")
    sub = p.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init")
    init.add_argument("--revision", default=BASE)
    sub.add_parser("refs")
    reader = sub.add_parser("readback", help="inspect a case's refs, tag and eligibility from a fresh checkout")
    reader.add_argument("--commit", required=True)
    reader.add_argument("--binding", help="original producer commit when the watcher integrated a merge")
    reader.add_argument("--session", required=True)
    reader.add_argument("--older", help="also check this earlier landing's ancestry and tag")
    reader.add_argument("--visibility", choices=["served", "pending"], required=True)
    owner = sub.add_parser("bind", help="bind the released case's real assembly identity to staging")
    owner.add_argument("role", choices=NAMES)
    owner.add_argument("member_workspace", type=Path)
    key = sub.add_parser("key", help="read the logical key before contacting the watcher")
    key.add_argument("role", choices=NAMES)
    landing = sub.add_parser("land", help="run the selected producer's normal watcher landing")
    landing.add_argument("role", choices=NAMES)
    landing.add_argument("--lose-first-reply", action="store_true")
    restore = sub.add_parser("restore-pulsar", help="read the admitted cut from the independent ordinary archive")
    restore.add_argument("--remove-workspace", action="store_true",
                         help="after a verified cold read, remove only the bound staging producer and read again")
    gate = sub.add_parser("cover", help="obtain the normal covering default-test receipt for a checkpointed case")
    gate.add_argument("revision")
    call = sub.add_parser("call")
    call.add_argument("role", choices=["watcher", *NAMES])
    call.add_argument("args", nargs=argparse.REMAINDER)
    args = p.parse_args()
    if not re.fullmatch(r"writer03-[a-z0-9][a-z0-9-]{1,54}", args.name):
        p.error("the name must identify a writer03 rehearsal")
    scope = Path.home() / ".cache/in-the-loop/rehearsals" / args.name
    if args.action == "call":
        return scoped_cli(scope, args.role, args.args)
    if args.action == "land":
        return land(scope, args.role, args.lose_first_reply)
    if args.action == "cover":
        return coverage(scope, args.revision)
    if args.action == "bind":
        result = bind(scope, args.role, args.member_workspace)
    elif args.action == "key":
        result = submission(scope, args.role)
    elif args.action == "init":
        result = initialize(scope, args.revision)
    elif args.action == "readback":
        result = readback(scope, args)
    elif args.action == "restore-pulsar":
        result = restore_pulsar(scope, args.remove_workspace)
    else:
        result = refs(scope)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
