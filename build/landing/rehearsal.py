"""A rehearsal of a promotion: the release writer on this repository's own commits, with a stand-in for everything
it writes to.

`python3 llm-dlc/tools/sync.py release rehearse --rev REV [--base REV] [--keep]` makes, in a folder of its own under
~/.cache/in-the-loop/rehearsals:

  a remote           a bare repository whose `main` is the base (where the real remote's `main` is, unless --base
                     names an earlier commit) and whose `develop` holds REV. It borrows this repository's objects
                     and copies none.
  a clean checkout   a fresh clone of that remote and of nothing else, on the commit this checkout is on, so the
                     tools that run are the ones committed here. It has no log, no cache and no other workspace:
                     what the writer needs it must find by digest.
  a state folder     with a copy of this machine's recorded facts, of its record of whose the redaction decisions
                     are, and of its detection store: the receipts a promotion trusts.
  a private archive  a copy of this machine's journal, a store that is a folder, and a spool that holds only the
                     logs the commits name that are not public yet, where a commit's sealing puts them: each from
                     where the promotion would take it (the report says where).
  a CDN              an empty folder (sync.cdn_folder).

Then that checkout's own `sync.py release --rev REV` runs there, to its end: logs published, originals accounted
for, the inventory sealed, the tag made, `main` and the tag pushed in one atomic update, the remote read back. What
the stand-in remote, CDN and store hold afterwards is checked from outside the writer, and so is that this
repository has no tag of it.

It differs from the promotion it rehearses in what it says itself: it runs no default run (where no passed run
covers the tree the promotion would make one first, and the rehearsal's receipt says the tests were skipped), and a
log that only a workspace of this machine holds is handed to it through the stand-in archive's spool, since a
clone has no other workspace.

Nothing real is written, by the way it is built and not by care taken on the way: the clone knows no remote but
the folder, its state folder, archive and transfer log are the rehearsal's own, and with a folder standing in for
the CDN sync.py refuses every request to the real one. The one thing left outside the rehearsal's folder is a small
record in this machine's state folder (`rehearsals/`), which `sync.py release pilot` reads. The folder itself is
removed afterwards unless --keep.

The command boundary declares the services this workflow consumes in Services.
"""
from __future__ import annotations

from sync_interfaces import Services

import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import zlib
from dataclasses import replace
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import checkpoint
import promotion_records
import promotion
from checkpoint import DEVELOP, MAIN, REMOTE, git, have, is_ancestor, jq

SCHEMA = "itl-release-rehearsal/v1"
REHEARSED = "promoted on the stand-ins"
SKIPPED = "a rehearsal against stand-ins, which runs no default run"
FACTS = ("bindings.jsonl", "publications.jsonl", "decisions.jsonl")
# Which redaction decisions a person, or the watcher a person delegated to, is recorded as having taken on this
# machine (sync.unrecorded_decisions, delegation.py): without them every decision not yet on `main` would look
# like nobody's, and the rehearsal would be blocked where the promotion is not.
DECIDED = ("person-decisions.json", "reviewed-names.json", "delegation.json", "watcher-decisions.jsonl", "escalations.jsonl")
ROOM = 6 << 30  # a clean checkout of this repository is about 2.5 GB


def home() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop" / "rehearsals"


def records(s: Services) -> Path:
    return s.state.STATE / "rehearsals"


OWNER = "owner.json"  # in a rehearsal's folder: the process that runs it, and whether the folder is to be kept


def process_start(pid: int) -> str | None:
    """When the process was started, in the kernel's clock ticks: with the pid, it names one process and no later
    one that was given the same number. None where that cannot be read."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def running(owner: dict) -> bool:
    pid = owner.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # there, and another user's
    return owner.get("start") is None or process_start(pid) in (None, owner["start"])


def sweep(s: Services, where: Path) -> list[str]:
    """Remove what a rehearsal that was killed left behind: a folder a rehearsal marked (sync.REHEARSAL_MARK) whose
    record says it was not to be kept and whose process is gone. Each is about 3 GB (a clean checkout, copies of
    the journal, the decision records and the detection store with its key), and nothing swept them until
    2026-12-02. Left as they are: a folder kept with --keep, one whose rehearsal still runs, and one with no
    record of who made it. Returns the names removed."""
    removed = []
    try:
        folders = sorted(p for p in where.iterdir() if p.is_dir() and not p.is_symlink())
    except OSError:
        return removed
    for root in folders:
        try:
            owner = json.loads((root / OWNER).read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(owner, dict) or owner.get("keep") is not False or not (root / s.traces.REHEARSAL_MARK).is_file() or running(owner):
            continue
        forget_repo_config(s, root / "checkout")
        shutil.rmtree(root, ignore_errors=True)
        removed.append(root.name)
    return removed


def copy_sqlite(source: Path, dest: Path) -> bool:
    """A consistent copy of an SQLite file others may be writing, readable by this user alone. Whether there was one."""
    if not source.exists():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.close(os.open(dest, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600))
    src = sqlite3.connect(f"file:{urllib.parse.quote(str(source))}?mode=ro", uri=True, timeout=60)
    try:
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return True


def _run(argv: list, cwd: Path | None = None, timeout: float = 900) -> str:
    r = subprocess.run([str(a) for a in argv], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"`{' '.join(str(a) for a in argv[:4])} ...` failed: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def stand_ins(s: Services, root: Path, base: str, develop: str, tools: str) -> tuple[Path, Path]:
    """(the bare remote, the clean checkout). The remote borrows this repository's objects; the checkout is a clone of
    the remote alone, on the tools' commit, and knows no other remote: that is checked before anything runs in it."""
    common = Path(git(s, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.decode().strip())
    if not (common / "objects").is_dir():
        raise RuntimeError(f"this repository's object store was not found ({common})")
    remote, checkout = root / "remote.git", root / "checkout"
    _run(["git", "init", "-q", "--bare", remote])
    (remote / "objects" / "info" / "alternates").write_text(f"{common / 'objects'}\n")
    for name, sha in ((MAIN, base), (DEVELOP, develop)):
        _run(["git", "--git-dir", remote, "update-ref", f"refs/heads/{name}", sha])
    _run(["git", "--git-dir", remote, "symbolic-ref", "HEAD", f"refs/heads/{MAIN}"])
    for row in promotion.release_tags(s):  # the records of the promotions before the base, as a clone of the remote has them
        if row["commit"] == base or is_ancestor(s, row["commit"], base):
            _run(["git", "--git-dir", remote, "update-ref", f"refs/tags/{row['tag']}", row["object"]])
    _run(["git", "clone", "-q", "--shared", "--no-checkout", "--origin", REMOTE, remote, checkout])
    _run(["git", "-C", checkout, "checkout", "-q", "--detach", tools])
    (checkout / ".git" / s.traces.REHEARSAL_CHECKOUT).write_text(root.name + "\n")  # no command runs here outside this rehearsal (sync.main)
    _run([s.repo.JJ, "git", "init", "--colocate"], cwd=checkout)
    # What counts as published is read through these two (sync.DECISIONS_PUBLISHED): the clone takes this
    # repository's, not what jj would work out for a fresh clone from the stand-in's default branch.
    for name in ('revset-aliases."trunk()"', 'revset-aliases."immutable_heads()"'):
        if value := jq(s, "config", "get", name).stdout.strip():
            _run([s.repo.JJ, "--ignore-working-copy", "config", "set", "--repo", name, value], cwd=checkout)
    urls = {_run(["git", "-C", checkout, "remote", "get-url", *flag, REMOTE]) for flag in ((), ("--push",))}
    if _run(["git", "-C", checkout, "remote"]).split() != [REMOTE] or {Path(u).resolve() for u in urls} != {remote.resolve()}:
        raise RuntimeError(f"the rehearsal's checkout would reach something other than its stand-in remote ({', '.join(sorted(urls))}): "
                           "nothing was run in it")
    return remote, checkout


def with_progress(stage, items):
    """Only counts travel to the job log while large private files are being processed."""
    total, next_report = len(items), 0
    for index, item in enumerate(items, 1):
        if time.monotonic() >= next_report:
            print(f"rehearsal progress {stage} {index - 1}/{total}", flush=True)
            next_report = time.monotonic() + 10
        yield item
    print(f"rehearsal progress {stage} {total}/{total}", flush=True)


def seed(s: Services, root: Path, base: str, head: str) -> dict:
    """What a promotion trusts, copied: this machine's facts, its record of whose decisions the redaction decisions
    are, its detection store, its archive's journal. And each log still to publish, put into the stand-in
    archive's spool from where the promotion would take it."""
    import artifacts
    import detections
    state = root / "state" / "llm-traces"
    (state / "facts").mkdir(parents=True, mode=0o700)
    seeded = {"facts": 0, "decided": 0, "detections": False, "journal": False, "logs": {}, "missing": []}
    for kind, source, names in (("facts", promotion.facts_dir(s), FACTS), ("decided", s.state.STATE, DECIDED)):
        for name in names:
            dest = state / ("facts" if kind == "facts" else "") / name
            try:
                os.close(os.open(dest, os.O_CREAT | os.O_WRONLY, 0o600))
                shutil.copyfile(source / name, dest)
                seeded[kind] += 1
            except FileNotFoundError:
                dest.unlink(missing_ok=True)
    if (s.state.STATE / detections.KEY).exists():
        os.close(os.open(state / detections.KEY, os.O_CREAT | os.O_WRONLY, 0o600))
        shutil.copyfile(s.state.STATE / detections.KEY, state / detections.KEY)
        seeded["detections"] = copy_sqlite(s.state.STATE / detections.NAME, state / detections.NAME)
    if not artifacts.off():
        seeded["journal"] = copy_sqlite(artifacts.home() / "journal.sqlite", root / "originals" / "journal.sqlite")
    doc = promotion.inventory(s, base, head, archive=False, test=None)
    locations, spool = promotion_records.WorkspaceLogs(s), root / "originals" / "spool" / "ordinary"
    # A log that a workspace of this machine marks as withdrawn: the promotion records that and sends nothing, and a
    # clone has no other workspace to find the mark in. It is written into the rehearsal's facts, never this machine's.
    marks = promotion.withheld_here(s, doc, locations)
    scratch = replace(s, state=replace(s.state, STATE=state))
    for (sid, sha), mark in sorted(marks.items()):
        promotion.record_publication(scratch, sid, sha, "withdrawn", reason=mark["reason"], occurrence=mark["occurrence"], basis="inferred",
                                     inferred_from=f"the session's manifest in the workspace {Path(mark['where']).name}", by="the rehearsal's seeding")
    pending = [(t["session"], t["digest"].split(":", 1)[1]) for t in doc["members"]["traces"] if t["disposition"] == "pending"]
    pending = [pair for pair in pending if pair not in marks]
    sources, stage = {}, root / "seed"
    for sid, sha in with_progress("seeding", pending):
        if sha not in sources:
            path, where = promotion.log_source(s, sid, sha, stage, locations)
            if path is None:
                seeded["missing"].append(f"{sid}/{sha}")
                continue
            dest = spool / sha[:2] / f"{sha}.gz"
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Archive recovery already placed a private copy inside this rehearsal.
            # Only move that disposable copy. Keep every source workspace intact.
            if path.resolve().is_relative_to(stage.resolve()):
                path.replace(dest)
            else:
                shutil.copyfile(path, dest)
            sources[sha] = where.split(" (")[0]
        origin = sources[sha]
        seeded["logs"][origin] = seeded["logs"].get(origin, 0) + 1
    # The writer restores its sample by the private store's object key. Both names are disposable.
    for sha in sources:
        dest = root / "store" / artifacts.BUCKETS["ordinary"] / artifacts.object_key(sha, "gzip")
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.link(spool / sha[:2] / (sha + ".gz"), dest)
    # What the promotion would have its uploader finish first: the rehearsal uploads nothing real, so it stops at these.
    waiting = promotion_records.originals(s, promotion_records.frozen(s, base, head), head,
                                          traces=[], seed_spool=spool)["unverified"] if seeded["journal"] else []
    seeded.update(expected=doc["expected"], pending=len(pending), traces=doc["held"]["traces"], originals_waiting=len(waiting), withheld=len(marks))
    return seeded


def environment(root: Path, ident: str) -> dict:
    """The environment of the writer in the clean checkout: every place it writes to is the rehearsal's."""
    env = {k: v for k, v in os.environ.items() if k not in ("ITL_ORIGINALS_OFF", "ITL_PROMOTE_WORKSPACE")}
    env.update(XDG_STATE_HOME=str(root / "state"), ITL_ORIGINALS_HOME=str(root / "originals"), ITL_ORIGINALS_STORE=f"dir:{root / 'store'}",
               ITL_ORIGINALS_CACHE=str(root / "originals-cache"), ITL_ORIGINALS_UPLOAD="manual", ITL_TRANSFERS_HOME=str(root / "transfers"),
               LLM_TRACES_CDN=f"dir:{root / 'cdn'}", ITL_REHEARSAL=ident)
    return env


def forget_repo_config(s: Services, checkout: Path) -> None:
    """Remove what jj keeps of the clone outside it: `jj config set --repo` writes under the user's own configuration
    folder (`~/.config/jj/repos/ID/`), one folder a clone, and each rehearsal left one behind for a checkout that no
    longer exists. Only a folder jj names for this clone, under that place, and never this repository's own."""
    try:
        if not (checkout / ".jj").is_dir():
            return
        ask = lambda cwd: Path(subprocess.run([s.repo.JJ, "--ignore-working-copy", "config", "path", "--repo"], cwd=cwd, capture_output=True,
                                              text=True, timeout=60).stdout.strip() or "/")
        mine, own = ask(checkout), ask(s.repo.REPO)
        repos = Path.home() / ".config" / "jj" / "repos"
        if mine.name == "config.toml" and mine.parent.parent == repos and mine != own and checkout.resolve() not in mine.resolve().parents:
            shutil.rmtree(mine.parent, ignore_errors=True)
    except (OSError, subprocess.SubprocessError):
        pass


def run_writer(s, checkout: Path, head: str, env: dict, log: Path) -> int:
    """That checkout's own `sync.py release --rev HEAD`, to its end, its output shown as it comes and kept."""
    argv = [sys.executable, "-u", str(checkout / "llm-dlc" / "tools" / "sync.py"), "release", "--rev", head, "--skip-tests", SKIPPED]
    with open(log, "wb") as out:
        proc = subprocess.Popen(argv, cwd=checkout, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for line in proc.stdout:
            out.write(line)
            sys.stdout.buffer.write(b"  | " + line)
            sys.stdout.buffer.flush()
        return proc.wait()


def observe(s: Services, root: Path, remote: Path, base: str, head: str, develop: str, tag_before: str) -> tuple[dict, dict | None, dict | None]:
    """(what was checked from outside the writer, the receipt the stand-in's tag carries, the writer's own state)."""
    at = lambda ref: subprocess.run(["git", "--git-dir", str(remote), "rev-parse", "-q", "--verify", ref], capture_output=True, text=True).stdout.strip()
    tag = promotion.tag_name(head)
    message = subprocess.run(["git", "--git-dir", str(remote), "cat-file", "tag", f"refs/tags/{tag}"], capture_output=True, text=True).stdout
    receipt = promotion.read_receipt(message)
    state = promotion._load(root / "state" / "llm-traces" / "releases" / f"{base[:12]}-{head[:12]}.json")
    served, wrong = set(), 0
    for path in with_progress("verifying", sorted((root / "cdn").rglob("*.jsonl.gz"))):
        try:
            with gzip.open(path, "rb") as body:
                ok = hashlib.file_digest(body, "sha256").hexdigest() == path.name.split(".", 1)[0]
        except (OSError, EOFError, zlib.error):
            ok = False
        served.add((path.parent.name, path.name.split(".", 1)[0]))
        wrong += not ok
    published = ((state or {}).get("work") or {}).get("published", 0)
    here = git(s, "rev-parse", "-q", "--verify", f"refs/tags/{tag}").stdout.decode().strip()
    checks = {
        f"the stand-in's {MAIN} is the commit itself": at(f"refs/heads/{MAIN}") == head,
        "its tag is on the commit and carries the receipt of this promotion": at(f"refs/tags/{tag}^{{commit}}") == head and bool(receipt)
        and (receipt.get("commit"), receipt.get("base")) == (head, base),
        f"its {DEVELOP} was not written": at(f"refs/heads/{DEVELOP}") == develop,
        "each log in the stand-in CDN holds the content of its name, and there is one for each the writer published":
            wrong == 0 and len(served) == published,
        "this repository has no tag of the rehearsal": here == tag_before,
    }
    ledger = root / "checkout" / ".git" / "itl-writer-v1" / "events.sqlite"
    if ledger.exists():
        db = sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True)
        try:
            done = db.execute("SELECT count(*) FROM commands WHERE kind='RequestPromotion' AND state='completed'").fetchone()[0]
            held = {(r[0], r[1]) for r in db.execute("""
                SELECT json_extract(payload,'$.session'),json_extract(payload,'$.sha256') FROM events
                WHERE kind='TracePublished' AND json_extract(payload,'$.readback')='verified'""")}
            checks["the initialized writer completed its request and the CDN exactly matches its receipts"] = (
                done == 1 and held == served)
        finally:
            db.close()
    return checks, receipt, state


def cmd_rehearse(s: Services, args: list[str]) -> int:
    keep = "--keep" in args
    args = [a for a in args if a != "--keep"]
    options = dict(zip(args[::2], args[1::2]))
    if len(args) % 2 or "--rev" not in options or set(options) - {"--rev", "--base"}:
        print("usage: sync.py release rehearse --rev REV [--base REV] [--keep]", file=sys.stderr)
        return 2
    with s.repo.read_only_jj():
        return _rehearse(s, options["--rev"], options.get("--base"), keep)


def _rehearse(s: Services, rev: str, base_rev: str | None, keep: bool) -> int:
    started = time.perf_counter()

    def no(why: str) -> int:
        print(f"not rehearsed: {why}", file=sys.stderr)
        return 1
    try:
        head = checkpoint.resolve(s, rev)["commit"]
        given = checkpoint.resolve(s, base_rev)["commit"] if base_rev else None
    except ValueError as e:
        return no(str(e))
    parents = jq(s, "log", "--no-graph", "-r", "@-", "-T", 'commit_id ++ "\n"').stdout.split()
    if len(parents) != 1:
        return no(f"this checkout's working copy has {len(parents)} parents: the rehearsal runs the tools of the one commit a checkout is on")
    tools = parents[0]
    if git(s, "cat-file", "-e", f"{tools}:llm-dlc/tools/rehearsal.py").returncode:
        return no(f"the commit this checkout is on ({tools[:12]}) has no rehearsal: it runs the tools as committed, in a clean clone")
    try:
        real_main, real_develop, asked = checkpoint.remote_ref(s, MAIN), checkpoint.remote_ref(s, DEVELOP), "asked of it now"
    except RuntimeError:
        local = lambda name: git(s, "rev-parse", "-q", "--verify", f"refs/remotes/{REMOTE}/{name}").stdout.decode().strip() or None
        real_main, real_develop, asked = local(MAIN), local(DEVELOP), "as this repository last fetched them: it could not be read"
    base = given or real_main
    if base is None:
        return no(f"{REMOTE} has no {MAIN} to rehearse from: name a base with --base")
    if not have(s, base):
        return no(f"this repository does not have {base[:12]}: fetch first (`jj git fetch --remote {REMOTE}`)")
    if base == head or not is_ancestor(s, base, head):
        return no(f"{base[:12]} is not an earlier commit of {head[:12]}'s line: there is nothing between them to promote. --base names an "
                  "earlier one")
    on_develop = bool(real_develop and have(s, real_develop) and (head == real_develop or is_ancestor(s, head, real_develop)))
    develop = real_develop if on_develop else head
    where = home()
    if s.repo.REPO.resolve() in (where.resolve(), *where.resolve().parents):
        return no(f"{where} is inside this checkout: a rehearsal's folder is never there")
    where.mkdir(parents=True, exist_ok=True, mode=0o700)
    if swept := sweep(s, where):
        print(f"removed what {len(swept)} earlier rehearsal(s) left when they were killed: {', '.join(swept[:5])}", flush=True)
    if shutil.disk_usage(where).free < ROOM:
        return no(f"{where} has under {ROOM >> 30} GB free: a clean checkout does not fit")
    ident = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{head[:12]}"
    root = where / ident
    tag_before = git(s, "rev-parse", "-q", "--verify", f"refs/tags/{promotion.tag_name(head)}").stdout.decode().strip()
    record = {"schema": SCHEMA, "id": ident, "at": promotion.utc(), "repository": promotion.repository(s), "base": base, "commit": head,
              "stand_ins": {"develop": develop, "commit_is_on_the_remote_develop": on_develop, "tools": tools,
                            "remote_main": real_main, "remote_develop": real_develop, "remote_read": asked},
              "result": "not run", "kept": str(root) if keep else None}
    try:
        root.mkdir(mode=0o700)
        (root / s.traces.REHEARSAL_MARK).write_text(ident + "\n")  # what makes its folders stand-ins a command will take (sync.cdn_folder)
        (root / OWNER).write_text(json.dumps({"pid": os.getpid(), "start": process_start(os.getpid()), "keep": keep, "at": promotion.utc()}) + "\n")
    except OSError as e:
        return no(f"{root} could not be made: {e}")
    try:
        print(f"rehearsing the promotion of {head[:12]} on stand-ins in {root}: nothing here writes to {REMOTE}, the CDN, the private "
              "archive or a workspace", flush=True)
        try:
            remote, checkout = stand_ins(s, root, base, develop, tools)
            from factory.landing.writer_workspace import configured
            if configured(s.repo.REPO):
                from factory.landing.commit_writer import Authority
                Authority(checkout).initialize(develop, "isolated-rehearsal")
                record["stand_ins"]["initialized_writer"] = True
            seeded = seed(s, root, base, head)
        except (RuntimeError, OSError, sqlite3.Error, subprocess.TimeoutExpired) as e:
            record["result"] = f"not run: {e}"[:500]
            return no(str(e))
        record["seeded"], record["expected"] = {k: seeded[k] for k in ("facts", "decided", "detections", "journal", "logs", "missing", "pending", "originals_waiting", "withheld")}, seeded["expected"]
        print(f"  remote: a bare repository, {MAIN} at {base[:12]} ({'as --base names it' if given else f'where {REMOTE} has it, {asked}'}), "
              f"{DEVELOP} at {develop[:12]}"
              + ("" if on_develop else f" ({head[:12]} is not on {REMOTE}'s {DEVELOP}: the promotion itself wants it checkpointed first)"))
        print(f"  checkout: a clean clone on {tools[:12]}, the commit this checkout is on; what is uncommitted here is not rehearsed")
        print(f"  seeded: {seeded['facts']} file(s) of recorded facts, {seeded['decided']} of recorded decisions, {'the' if seeded['detections'] else 'no'} detection store, "
              f"{'the' if seeded['journal'] else 'no'} journal of the private archive; {seeded['pending']} log(s) to publish"
              + (": " + ", ".join(f"{n} from {src}" for src, n in sorted(seeded["logs"].items())) if seeded["logs"] else "")
              + (f"; {len(seeded['missing'])} found nowhere" if seeded["missing"] else "")
              + (f"; {seeded['withheld']} marked withdrawn in a workspace here, which the promotion records and does not publish" if seeded["withheld"] else ""),
              flush=True)
        if seeded["originals_waiting"]:
            print(f"  {seeded['originals_waiting']} original(s) of the range are not verified in the private archive yet. The promotion has its "
                  "uploader finish those first; the rehearsal uploads nothing real, so it will stop at them (`python3 "
                  "llm-dlc/tools/transfers.py status` says where they are; rehearse again when they are verified)", flush=True)
        prepared = time.perf_counter()
        code = run_writer(s, checkout, head, environment(root, ident), root / "output.log")
        ended = time.perf_counter()
        # What the record says if the checks from outside are cut off now (a caller's timeout): the writer ran. Until
        # 2026-12-07 such a record still said "not run" (the advisor's first rehearsal of 0d384185, P93).
        record.update(result="the writer finished; the checks from outside it did not", exit=code)
        checks, receipt, state = observe(s, root, remote, base, head, develop, tag_before)
        done = code == 0 and all(checks.values()) and (state or {}).get("stage") == "promoted"
        timing = dict((state or {}).get("timing_seconds") or {})
        timing.update(writer=round(ended - prepared, 2), stand_ins_and_seeding=round(prepared - started, 2))
        record.update(result=REHEARSED if done else "blocked", exit=code, checks=checks, receipt=receipt, timing_seconds=timing,
                      work=(state or {}).get("work"), stage=(state or {}).get("stage"),
                      reason=((state or {}).get("last_failure") or {}).get("reason") if not done else None)
        if done:
            work = record["work"] or {}
            print(f"rehearsed: the stand-in's {MAIN} went {base[:12]} -> {head[:12]} ({seeded['expected']['commits']} commit(s)) with the tag "
                  f"{promotion.tag_name(head)}, in {timing.get('eligible_cut_to_main', timing['writer']):.1f} s apart from tests "
                  f"({timing['writer']:.1f} s for the whole command, {timing['stand_ins_and_seeding']:.1f} s to make the stand-ins)")
            print(f"  work: {work.get('published', 0)} log(s) published to the stand-in, {work.get('scans', 0)} read by the scanner, 0 adopted "
                  "into a workspace, 0 manifest(s) rewritten, 0 commit(s) made, 0 merged back")
            print("  checked from outside the writer: " + "; ".join(checks))
            if not on_develop:
                # Said with the result, not only among the stand-ins: the stand-in's `develop` was put on the commit.
                print(f"  not promotable yet: {head[:12]} is not on {REMOTE}'s {DEVELOP}, and `sync.py release` refuses it until a "
                      "checkpoint has put it there. The checkpoint's own refusals were not rehearsed")
        else:
            failed = [name for name, ok in checks.items() if not ok]
            print(f"rehearsal blocked (the writer's exit was {code}): " + (record["reason"] or "see its output above")
                  + ("\n  not as a finished promotion leaves it: " + "; ".join(failed) if code == 0 and failed else ""), file=sys.stderr)
        return 0 if done else 1
    finally:
        try:
            records(s).mkdir(parents=True, exist_ok=True)
            s.state.atomic_write(records(s) / f"{ident}.json", json.dumps(record, indent=1, sort_keys=True) + "\n")
            print(f"  record: {records(s) / f'{ident}.json'}" + (f"; the rehearsal's folder is kept: {root}" if keep else ""), flush=True)
        finally:
            if not keep:
                forget_repo_config(s, root / "checkout")
                shutil.rmtree(root, ignore_errors=True)
