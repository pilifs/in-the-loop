"""Try `itl work` with many processes, sudden kills and a long history.

    cargo build --release --manifest-path core/engine/Cargo.toml -p itl
    cargo build --release --manifest-path core/engine/Cargo.toml -p itl-local --example work_load
    python3 core/engine/tools/work_probe.py race core/engine/target/release/itl
    python3 core/engine/tools/work_probe.py decide core/engine/target/release/itl
    python3 core/engine/tools/work_probe.py time core/engine/target/release/itl core/engine/target/release/examples/work_load

`race` lets workers finish a list of work while their commands are killed at
random moments. `decide` makes decisions while others write without a break,
once stopping at anything new and once only at what the decision rests on.
`time` measures single commands on histories of several sizes. All use
throwaway folders on the disk of TMPDIR and print one JSON object.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from itl_work import Refused, Unrecorded, Work, check, claim, record, service, settle  # noqa: E402

ME = service("probe")
KINDS = """
schema = "itl-events/v1"
Piece = { version = 1, role = "input" }
Made = { version = 1, role = "input" }
Decided = { version = 1, role = "decision" }
"""


def repository(base, name="repository"):
    (base / name / ".git").mkdir(parents=True)
    (base / name / ".git/HEAD").touch()
    return base / name


def itl(program, where, *args):
    return json.loads(subprocess.run([program, "work", *args], cwd=where, capture_output=True, check=True).stdout)


def start(program, base):
    """A repository whose journal knows the kinds above."""
    root = repository(base)
    itl(program, root, "init")
    (root / ".itl/events").mkdir(parents=True)
    (root / ".itl/events/probe.toml").write_text(KINDS)
    subprocess.run([program, "work", "kinds", "update", "--by", "service:probe"], cwd=root, capture_output=True, check=True)
    return root


class Killer:
    """Run commands like the client does, and kill some of them on the way."""

    def __init__(self, share):
        self.share, self.killed, self.recent = share, 0, [0.01]

    def __call__(self, args, text, directory, timeout):
        begin = time.perf_counter()
        child = subprocess.Popen(args, cwd=directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        timer = None
        if random.random() < self.share:
            # Reach the end of a command as often as its start, however long
            # it waits for the others.
            timer = threading.Timer(random.uniform(0, 1.1) * random.choice(self.recent), child.kill)
            timer.start()
        try:
            output, message = child.communicate(text, timeout)
        except subprocess.TimeoutExpired:
            # The client can retry immediately. Finish this process first.
            child.kill()
            child.communicate()
            raise
        finally:
            if timer:
                timer.cancel()
        if child.returncode == -9:
            self.killed += 1
        else:
            self.recent = [*self.recent[-20:], time.perf_counter() - begin]
        return child.returncode, output, message.decode()


def race(program, base, workers, pieces, share):
    root = start(program, base)
    plain = Work(root, program=program, by=ME)
    names = [f"piece-{n}" for n in range(pieces)]
    for first in range(0, pieces, 500):
        plain.apply(*(record(name, "Piece", 1, "race", actor=ME, inputs=[], consumers=["worker"]) for name in names[first:first + 500]))
    begin = time.perf_counter()
    killer = Killer(share)
    done, repeats, slowest = [], 0, 0.0
    lock = threading.Lock()

    def worker(number):
        nonlocal repeats, slowest
        work = Work(root, program=program, by=service(f"worker-{number}"), attempts=100, wait=0, run=killer)
        while True:
            began = time.perf_counter()
            taken = work.apply(claim("worker", 60))
            held = taken["replies"][0]
            if not held["work"]:
                return
            [piece] = held["work"]
            name = piece["event"]["id"]
            ended = work.apply(settle("worker", name, held["claim"], "done", name))
            with lock:
                done.append(name)
                repeats += taken["repeated"] + ended["repeated"]
                slowest = max(slowest, time.perf_counter() - began)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(worker, range(workers)))
    seconds = time.perf_counter() - begin
    # Every piece was finished once, by one worker, at the first try.
    assert sorted(done) == sorted(names)
    states = {(event["consumers"][0]["state"], event["consumers"][0]["try"]) for event in plain.events(consumer="worker")}
    assert states == {("done", 1)}, states
    audit = itl(program, root, "audit")
    return {"pieces": pieces, "workers": workers, "killed": killer.killed, "alreadyRecorded": repeats,
            "secondsPerPiece": round(seconds / pieces, 4), "slowestPieceSeconds": round(slowest, 2), "audit": audit}


def decide(program, base, writers, seconds):
    root = start(program, base)
    plain, found = Work(root, program=program, by=ME), {}
    plain.apply(record("seed", "Made", 1, "seed", actor=ME, inputs=[]))
    for how in ("expect", "check"):
        end, wrote, tries, took = time.monotonic() + seconds, [0] * writers, [], []

        def write(number):
            work = Work(root, program=program, by=ME)
            while time.monotonic() < end:
                work.apply(record(f"{how}-{number}-{wrote[number]}", "Made", 1, f"other/{number}", actor=ME, inputs=[]))
                wrote[number] += 1

        def attempt(name):
            seen = plain.status()
            assert plain.show("seed")
            time.sleep(0.02)  # Reading from Git and applying the rules.
            made = record(name, "Decided", 1, "seed/decision", actor=ME, inputs=["seed"])
            try:
                if how == "expect":
                    plain.apply(made, expect=seen["head"])
                else:
                    plain.apply(check(keys={"item": "seed"}, after=seen["events"]), check(item="seed", generation=0), made)
                return True
            except Refused as refused:
                assert refused.reason == "headMoved", refused
                return False

        with ThreadPoolExecutor(writers) as pool:
            running = [pool.submit(write, number) for number in range(writers)]
            while time.monotonic() < end:
                began, count = time.monotonic(), 1
                while not (made := attempt(f"{how}-decision-{len(tries)}")) and time.monotonic() < end:
                    count += 1
                if made:
                    tries.append(count)
                    took.append(1000 * (time.monotonic() - began))
            for thread in running:
                thread.result()
        found[how] = {"decisions": len(tries), "mostTries": max(tries, default=None), "triesOfTheLast": count,
                      "medianMs": round(statistics.median(took)) if took else None, "otherWritesPerSecond": round(sum(wrote) / seconds)}
    return {**found, "audit": itl(program, root, "audit")}


def times(program, load, base, sizes, rounds):
    os.environ["XDG_STATE_HOME"] = str(base / "state")
    journals, works = base / "state/itl/repositories", {}
    journals.mkdir(parents=True)
    for folder in (base / "state", base / "state/itl", journals):
        folder.chmod(0o700)
    memory = Path("/dev/shm")
    builds = {}
    for size in sizes:
        name = f"{size:032d}"
        with tempfile.TemporaryDirectory(dir=memory if memory.is_dir() else base) as scratch:
            built = subprocess.run([load, f"{scratch}/{name}", str(size)], capture_output=True, check=True, text=True).stdout
            shutil.copytree(f"{scratch}/{name}", journals / name)
        builds[size] = json.loads(built)
        root = repository(base, f"r{size}")
        (root / ".git/itl").mkdir()
        (root / ".git/itl/repository").write_text(name + "\n")
        itl(program, root, "init", "--take-over")
        works[size] = Work(root, program=program, by=ME)
    found = {size: {} for size in sizes}

    def timed(size, what, act):
        begin = time.perf_counter()
        result = act()
        found[size].setdefault(what, []).append(1000 * (time.perf_counter() - begin))
        return result

    # Take turns, so that a busy moment of the disk affects every size.
    with (base / "sync").open("ab", buffering=0) as file:
        sync = file.fileno()
        for _ in range(rounds):
            for size, work in works.items():
                name = uuid.uuid4().hex
                timed(size, "one disk sync", lambda: (os.write(sync, bytes(1000)), os.fdatasync(sync)))
                data = {"run": "run-probe", "line": "0" * 40, "finished": "2026-12-23T03:33:20.125Z", "count": 1, "reasons": [],
                        "files": {f"reviews/case/page-{n}.md": "0" * 64 for n in range(4)}}
                timed(size, "append", lambda: work.apply(record(name, "Kind2", 1, f"item/{name}", data, actor=ME, inputs=[], consumers=["probe"])))
                held = timed(size, "claim", lambda: work.one(claim("probe", 60)))
                timed(size, "settle", lambda: work.apply(settle("probe", name, held["claim"], "done")))
                timed(size, "claim with nothing due", lambda: work.one(claim("probe", 60)))
                timed(size, "show", lambda: work.show(name))
                timed(size, "list 50", lambda: list(work.events(run="run-7", limit=50)))
                timed(size, "status", work.status)
    for size, work in works.items():
        builds[size]["auditOnDiskSeconds"] = timed(size, "audit", lambda: itl(program, base / f"r{size}", "audit")) and round(found[size].pop("audit")[0] / 1000, 2)
    return {str(size): {**{what: {"medianMs": round(statistics.median(ms), 1), "p90Ms": round(sorted(ms)[int(len(ms) * 0.9)], 1)}
                          for what, ms in found[size].items()}, "history": builds[size]} for size in sizes}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("race")
    one.add_argument("program", type=Path)
    one.add_argument("--workers", type=int, default=10)
    one.add_argument("--pieces", type=int, default=600)
    one.add_argument("--killed", type=float, default=0.4, help="share of commands to kill")
    three = commands.add_parser("decide")
    three.add_argument("program", type=Path)
    three.add_argument("--writers", type=int, default=3)
    three.add_argument("--seconds", type=float, default=10, help="for each of the two ways")
    two = commands.add_parser("time")
    two.add_argument("program", type=Path)
    two.add_argument("load", type=Path)
    two.add_argument("--sizes", type=int, nargs="+", default=[1000, 10_000])
    two.add_argument("--rounds", type=int, default=40)
    args = parser.parse_args()
    program = str(args.program.resolve())
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        os.environ["XDG_STATE_HOME"] = str(base / "state")
        if args.command == "race":
            result = race(program, base, args.workers, args.pieces, args.killed)
        elif args.command == "decide":
            result = decide(program, base, args.writers, args.seconds)
        else:
            result = times(program, str(args.load.resolve()), base, args.sizes, args.rounds)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    try:
        main()
    except Unrecorded as error:
        sys.exit(f"a request was never confirmed: {error}")
