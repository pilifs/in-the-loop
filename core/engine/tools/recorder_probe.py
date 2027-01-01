#!/usr/bin/env python3
"""Exercise the Linux recorder in a disposable worktree. Print one JSON report.

    python3 core/engine/tools/recorder_probe.py --binary core/engine/target/release/itl

Each cold review starts a new process. OS file caches are left alone. An
independent contender times acquisition of the same directory flock with the
store's 5 ms retry cadence. It releases immediately and never reads the log.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Barrier, Event
from time import monotonic, sleep


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def handle(i):
    return f"{i:032x}"


def compact(value):
    return json.dumps(value, separators=(",", ":")).encode()


def request_limit(cli, directory, session):
    """Extend a private copy of one real completed turn. Each new turn
    continues that same edit, but only the first new outcome is protected.
    The CLI must verify every synthetic v1 frame before solving the request.
    """
    copy = directory / "copy"
    copy.mkdir(mode=0o700)
    archive = Path(cli("snapshot", copy).stdout.decode().strip())
    require(archive.parent == copy, "unexpected snapshot destination")
    tip = archive / "tip"
    head = json.loads(tip.read_bytes())["head"]
    parent = bytes.fromhex(handle(1))
    context = list(sha256(b"itl-consumes/v1\0" + parent).digest())

    def record(i, fact, source="Harness"):
        return dict(run=0, input=dict(version=1, id=handle(i), source=source, fact=fact))

    def offer(i):
        turn = handle(i)
        mark = sha256(b"itl-conversation/v1\0" + bytes.fromhex(handle(i+1)) + parent)
        return [
            record(i, dict(Started=dict(session=session, at_ms=i, base=None, instructions=None))),
            record(i+1, dict(Extension=dict(topic=0x49544C01, cause=turn, sha256=context)), "Extension"),
            record(i+2, dict(Extension=dict(topic=0x49544C07, cause=turn, sha256=list(mark.digest()))), "Extension"),
            record(i+3, dict(Finished=dict(invocation=turn, outcome=dict(Exit=0)))),
        ]

    # The v1 archive projects one unit decision per observation and one unit
    # state per touched slot. Batch only the fixture, never the measured runs.
    sizes = []
    count = 0
    for target in (26878, 26879):
        with (archive / "events").open("ab") as out:
            while count < target:
                end = min(count + 1024, target)
                rows = [row for j in range(count, end) for row in offer(4 * (j+1))]
                body = compact([head["sha256"], head["next"], rows]) + b"\n[null,[]]" * len(rows) + b"\n[0,null]"
                head = dict(next=head["next"] + len(rows), sha256=sha256(body).hexdigest())
                out.write(len(body).to_bytes(4, "little") + body + head["sha256"].encode())
                count = end
        tip.write_bytes(compact(dict(head=head, pending=[])))
        request = directory / f"{target}.json"
        proc = cli("impact", handle(1), "--protect", handle(4), "--offline", archive,
                   "--prepare", request, "--json", check=False)
        if target == 26878:
            require(proc.returncode == 0, proc.stderr.decode())
            raw = request.read_bytes()
            spec = json.loads(raw)
            require(sha256(raw).hexdigest() == json.loads(proc.stdout)["request"]
                    and spec["parent"] == head["sha256"] and spec["changed"] == [handle(1)]
                    and spec["preserve"] == [handle(4)] and not spec["inputs"]
                    and len(spec["attempts"]) == 1 and spec["attempts"][0][0] == handle(4)
                    and spec["costs"] == [[handle(4*i), 1] for i in range(1, count+1)],
                    "unexpected unit-price experiment")
            size = len(raw)
        else:
            require(proc.returncode == 2 and b"request exceeds 1 MiB" in proc.stderr and not request.exists(),
                    "oversized request was not refused at preparation")
            # The rejected file is never written. Head and attempt IDs are fixed width.
            spec["parent"] = head["sha256"]
            spec["costs"].append([handle(4*target), 1])
            size = len(compact(spec))
        require((size <= 2**20) == request.exists(), "request byte boundary changed")
        sizes.append(dict(offers=target, bytes=size, prepared=request.exists()))
    return sizes


def summarize(times):
    ordered = sorted(times)
    require(ordered, "no timing samples")
    return dict(samples=len(ordered), p95Ms=round(1000 * ordered[(95*len(ordered)-1)//100], 3))


def contention(cli, lock, workers, rounds):
    barrier = Barrier(workers + 2)
    stopped = Event()

    def writer(i):
        barrier.wait()
        ids = [handle(100 + j * workers + i) for j in range(rounds)]
        return {key: cli("run", "--once", key, "--", "true", check=False).returncode for key in ids}

    def observer(review):
        barrier.wait()
        times = []
        while not stopped.is_set():
            start = monotonic()
            if review:
                result = json.loads(cli("impact", "--protect", handle(1), "--json").stdout)
                require(handle(1) not in result["incomplete"], "seed receipt lost")
            else:
                while True:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        require(monotonic() - start < 2, "advisory sampler timed out")
                        sleep(.005)
                fcntl.flock(lock, fcntl.LOCK_UN)
            times.append(monotonic() - start)
            stopped.wait(.001)
        return summarize(times)

    with ThreadPoolExecutor(max_workers=workers + 2) as pool:
        jobs = [pool.submit(writer, i) for i in range(workers)]
        wait = pool.submit(observer, False)
        review = pool.submit(observer, True)
        try:
            codes = {k: v for job in jobs for k, v in job.result().items()}
        finally:
            stopped.set()
    rows = replay(cli)
    success = {k for k, v in codes.items() if v == 0}
    checked = {k for k in success if confirmed(rows.get(k))}
    return dict(workers=workers, submitted=len(codes), zeroExits=len(success), checkedSuccesses=len(checked),
                missingCompletions=sum(not rows.get(k, {}).get("outcome") for k in success),
                unconfirmed=len(success - checked), advisoryLockWait=wait.result(), coldReview=review.result())


def replay(cli):
    head = cli("impact", "--head").stdout.decode().strip()
    data = json.loads(cli("impact", "--at", head, "--export").stdout)["workflow"]
    rows = {s["invocation"]: s for s in data["steps"]}
    require(data["revision"] == head and len(rows) == len(data["steps"]), "replay differs or duplicates an ID")
    return rows


def confirmed(row):
    return bool(row and row["outcome"] == {"Exit": 0} and row["gap"] is False)


def restart(cli, lock, path, options, binary):
    # The child exits successfully while a competing process holds the
    # directory past the writer timeout. A zero exit alone earns no credit.
    key = handle(2)
    with subprocess.Popen([binary, "run", "--once", key, "--", "sh", "-c", "echo started; read go"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options) as child:
        require(child.stdout.readline() == b"started\n", "control child did not launch")
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            _, err = child.communicate(b"go\n", timeout=6)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
    require(child.returncode == 0 and b"completion unconfirmed" in err, "missing-completion control failed")
    before = monotonic()
    rows = replay(cli)
    elapsed = monotonic() - before
    require(rows[key]["outcome"] is None and not confirmed(rows[key]), "credited an unconfirmed command")
    retry = cli("run", "--once", key, "--", "true", check=False)
    require(retry.returncode != 0 and b"already recorded" in retry.stderr, "repeated an uncertain command")

    # A second, different interruption: the completion frame was synced
    # but its writer died before clearing the intent. Recreate only the tip.
    latest = handle(3)
    data, tip = path / "events", path / "tip"
    offset = data.stat().st_size
    cli("run", "--once", latest, "--", "true")
    clean = tip.read_bytes()
    with data.open("rb") as stream:
        stream.seek(offset)
        stream.seek(int.from_bytes(stream.read(4), "little") + 64, 1)
        body = stream.read(int.from_bytes(stream.read(4), "little"))
        previous, first, pending = json.loads(body.split(b"\n", 1)[0])
    require(pending[0]["input"]["fact"]["Finished"]["invocation"] == latest, "expected completion frame")
    tip.write_bytes(compact(dict(head=dict(next=first, sha256=previous), pending=pending)))
    require(cli("replay", check=False).returncode != 0, "reader accepted an unresolved intent")
    before = monotonic()
    retry = cli("run", "--once", latest, "--", "true", check=False)
    elapsed_retry = monotonic() - before
    require(retry.returncode != 0 and b"already recorded" in retry.stderr and tip.read_bytes() == clean,
            "the next writer did not reconcile the committed frame")
    rows = replay(cli)
    require(confirmed(rows[latest]) and rows[key]["outcome"] is None, "restart changed the evidence")
    return dict(forcedMissingCompletions=1, credited=0, replayMs=round(1000*elapsed, 3),
                pendingIntentReconciled=True, retryMs=round(1000*elapsed_retry, 3), duplicateLaunches=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="itl")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--rounds", type=int, default=8)
    args = parser.parse_args()
    executable = shutil.which(args.binary)
    if not executable or args.workers < 2 or args.rounds < 1:
        parser.error("supply a runnable itl, at least two workers and one round")
    binary = Path(executable).resolve()
    scratch = Path.home() / ".cache/in-the-loop"
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        root = Path(temp).resolve()
        repo = root / "repo"
        repo.mkdir()
        options = dict(cwd=repo, env=dict(PATH=os.defpath, HOME=str(root), XDG_STATE_HOME=str(root / "state"),
                                         TMPDIR=str(root), GIT_CONFIG_NOSYSTEM="1"))
        subprocess.run(["git", "init", "-q"], **options, check=True)

        def cli(*words, check=True):
            return subprocess.run([binary, *words], **options, check=check, capture_output=True, timeout=20)

        cli("run", "--once", handle(1), "--", "true")
        path = Path(cli("path").stdout.decode().strip())
        require(path.parent == root / "state/itl", "recorder outside probe state")
        seed = replay(cli)[handle(1)]
        require(confirmed(seed), "missing seed completion")
        sizes = request_limit(cli, root, seed["session"])
        lock = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            load = contention(cli, lock, args.workers, args.rounds)
            recovery = restart(cli, lock, path, options, binary)
        finally:
            os.close(lock)
        print(json.dumps(dict(schema="itl-recorder-probe/v1", requestLimit=sizes, contention=load,
                              restart=recovery), indent=2))


if __name__ == "__main__":
    main()
