"""Copy one bounded page of writer observations to an existing shared journal.

Git owns the facts. Nothing here installs declarations, dispatches work, or
retries a landing. Maintenance can retry a page after a lost reply.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import tomllib

from factory.base.refs import full_sha, key

CURSOR = "feed/landing-record/v1"
RECORDER = {"kind": "service", "id": "landing-relay", "known": "process"}
BATCH = 64


def installed(work):
    """Check just the landing kinds. Their descriptions may change independently."""
    from factory.landing.landing_record import KINDS, VERSION

    path = Path(__file__).resolve().parents[2] / ".itl/events/landings.toml"
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 1 << 20:
            return False
        declared = tomllib.load(source)
    present = {k["kind"]: k for k in work._call("kinds")["kinds"] if k["version"] == VERSION}
    # The work journal stores alternatives in lexical order.
    for name in KINDS:
        for section in ("facts", "optional"):
            for words in declared[name].get(section, {}).values():
                if isinstance(words, list):
                    words.sort()
    return all(name in present and all(present[name].get(field) == declared[name].get(field)
                                       for field in ("version", "role", "facts", "optional", "keys", "latest"))
               for name in KINDS)


def suffix(git, head, after, maintenance):
    """The common case reads only recent IDs. For a large backlog only
    maintenance counts what is missing, then loads its oldest page."""
    import git_objects
    from factory.landing.landing_record import SCHEMA, VERSION, KINDS

    def revisions(*args):
        return git("rev-list", "--first-parent", *args, head, "--").stdout.decode().split()

    ids = revisions(f"--max-count={BATCH + 1}")
    if not ids or ids[0] != head:
        raise ValueError("missing landing record")
    if after in ids:
        ids = ids[:ids.index(after)]
    elif len(ids) > BATCH:
        if not maintenance:
            return []
        count, = revisions("--count", *(["^" + after] if after else []))
        ids = revisions(f"--skip={max(0, int(count) - BATCH)}", f"--max-count={BATCH}")
    # Bound bytes before requesting any bodies, even if this ref was
    # accidentally pointed at a chain of ordinary commits.
    sizes = git("cat-file", "--batch-check=%(objectsize)", data=("\n".join(ids) + "\n").encode()).stdout.splitlines()
    if not ids or len(sizes) != len(ids) or sum(map(int, sizes)) > 4 << 20:
        raise ValueError("oversized landing records")
    rows = []
    for oid, header, body in git_objects.commit_objects(git, ids[::-1], BATCH):
        parents = [line[7:] for line in header.splitlines() if line.startswith("parent ")]
        doc = json.loads(body)
        if (parents != ([after] if after else []) or doc["schema"] != SCHEMA or doc["version"] != VERSION
                or doc["kind"] not in KINDS or not after and doc["kind"] != "LandingRecordStarted"):
            raise ValueError("discontinuous landing record")
        rows.append((oid, doc))
        after = oid
    return rows


def publish(work, rows, generation):
    """Only declared event facts travel. An earlier input outside the retained
    chain keeps a qualified reference to its source."""
    from factory.landing.landing_record import KINDS
    from engine.python import itl_work as itl

    def event(oid):
        return "landing-record/" + full_sha(oid)

    earlier = sorted({i for _, doc in rows for i in doc["inputs"]} - {oid for oid, _ in rows})
    known = set()
    if earlier:
        found = work.ask(*({"show": event(i)} for i in earlier))["answers"]
        known.update(i for i, row in zip(earlier, found, strict=True) if row and row["recorded"]["by"] == RECORDER)
    changes = []
    for oid, doc in rows:
        kind = doc["kind"]
        data = {k: v for k, v in doc["data"].items() if k in KINDS[kind] and k != "process"}
        item = "landing/" + data["submission"] if "submission" in data else "landing-record"
        inputs = [event(i) if i in known else itl.there("landing-record", full_sha(i)) for i in doc["inputs"]]
        changes.append(itl.record(event(oid), kind, doc["version"], item, data, actor=doc["actor"],
                                  inputs=inputs, occurred=doc.get("occurred")))
        known.add(oid)
    through = rows[-1][0]
    changes.append(itl.put(CURSOR, through, generation))
    work.apply(*changes, id="landing-relay/" + key([generation, through]))


def deliver(authority, *, maintenance=False):
    """After releasing the writer lock. A copy cannot affect the writer's answer."""
    try:
        if (os.environ.get("ITL_LANDING_RELAY") == "off" or authority._holder is not None
                or not (authority.directory.parent / "itl/repository").is_file()):
            return
        from factory.landing.landing_record import CHAIN
        from engine.python import itl_work as itl

        search = os.pathsep.join(p for p in os.get_exec_path() if os.path.isabs(p))
        cli = shutil.which("itl", path=search)
        if not cli or not os.path.isabs(cli) or os.path.realpath(cli).startswith(str(authority.root.resolve()) + os.sep):
            return
        deadline = time.monotonic() + 2
        # The relay is a service. Never attach its caller's tool to historical work.
        env = dict(os.environ, ITL_HOOKS="off")
        env.pop("ITL_EVENT_INVOCATION", None)

        def remaining(timeout):
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            return min(timeout, left)

        def run(args, text, directory, timeout):
            result = subprocess.run(args, input=text, cwd=directory, env=env, capture_output=True,
                                    timeout=remaining(timeout))
            return result.returncode, result.stdout, result.stderr.decode(errors="replace")

        def git(*args, timeout=2, **options):
            result = authority.command("--no-lazy-fetch", "-c", "protocol.allow=never", *args, timeout=remaining(timeout), **options)
            result.check_returncode()
            return result

        work = itl.Work(authority.root, program=cli, by=RECORDER, run=run, attempts=1, timeout=2)
        try:
            head = full_sha(git("show-ref", "--verify", "--hash", CHAIN).stdout.decode().strip())
        except subprocess.CalledProcessError:
            # A newly initialized writer has no landing record yet. A
            # broken ref is a different failure and still needs a warning.
            try:
                git("show-ref", "--verify", "--quiet", CHAIN)
            except subprocess.CalledProcessError as error:
                if error.returncode == 1:
                    return
            raise
        after, generation = work.value(CURSOR)
        if head == after or not installed(work):
            return
        rows = suffix(git, head, full_sha(after) if generation else None, maintenance)
        if rows:
            publish(work, rows, generation)
    except Exception as error:
        print(f"ITL landing relay pending ({type(error).__name__}). Maintenance will retry.", file=sys.stderr)
