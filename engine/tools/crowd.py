"""Let many programs add events to one checkout's history at the same time, and check every answer.

    cargo build --release --manifest-path engine/Cargo.toml -p itl
    python3 engine/tools/crowd.py engine/target/release/itl [WRITERS ...] [--seconds N] [--kill PERCENT] [--format 1|2] [--pack] [--folder DIR]

Each writer starts one `itl events append` after the other without a pause, and every fourth one keeps a single
`itl events append --stream` open. Most events are a writer's own, and some come from several writers. With `--kill`
that many of the commands are killed at a random moment, and their writers ask again. With `--pack` two more
programs compress the history all the time. Everything happens in a new repository with a new history, on the disk of `--folder`.

An answer is right if `added` names exactly the events that this command brought first. It is wrong to say so for an
event that isn't there, or to say `[]` to the one who brought it, also if whoever wrote it for others was killed. In the
end `itl history check` reads all of it. Prints a JSON object per number of writers. Exits with 1 if anything was wrong.
"""
import argparse
import contextlib
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import random
import selectors
import subprocess
import sys
import tempfile
import time


def identity(key):
    return hashlib.sha256(f"itl-event/v1\0crowd\0{key}".encode()).hexdigest()[:32]


def event(key):
    return {"source": "crowd", "key": key, "kind": "Noted", "version": 1, "occurred": None, "inputs": [], "data": {"key": key, "text": "x" * 80}}


class Killed(Exception):
    pass


class Single:
    """A program for each append."""

    def __init__(self, program, repository, environment):
        self.words, self.options = [program, "events", "append"], dict(cwd=repository, env=environment, stdin=subprocess.PIPE,
                                                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def ask(self, text, limit):
        """What it added, or None and why not."""
        command = subprocess.Popen(self.words, **self.options)
        try:
            said, why = command.communicate(text, timeout=limit)
        except subprocess.TimeoutExpired:
            command.kill()
            command.communicate()
            raise Killed from None
        return (json.loads(said)["added"], "") if command.returncode == 0 else (None, why.decode().strip())


class Open(Single):
    """One program that stays open."""
    command = None

    def ask(self, text, limit):
        if self.command is None:
            self.command = subprocess.Popen([*self.words, "--stream"], **self.options)
        with contextlib.suppress(BrokenPipeError):
            self.command.stdin.write(text + b"\n")
            self.command.stdin.flush()
        with selectors.DefaultSelector() as pipe:
            pipe.register(self.command.stdout, selectors.EVENT_READ)
            if limit is not None and not pipe.select(limit):
                self.command.kill()
                self.command.communicate()
                self.command = None
                raise Killed
        if not (line := self.command.stdout.readline()):
            # It has given up, for example because the history was busy for too long.
            _, why = self.command.communicate()
            self.command = None
            return None, why.decode().strip()
        answer = json.loads(line)
        return answer.get("added"), answer.get("error", "")


def writer(job):
    """What one writer asked for and heard, until the time is over."""
    number, program, repository, environment, until, kill = job
    dice, heard = random.Random(number), []
    program = (Open if number % 4 == 3 else Single)(program, repository, environment)
    for turn in range(10**9):
        if time.time() > until:
            return heard, time.time()
        # Every tenth request is one that other writers have too.
        shared = turn % 10 == 9
        keys = [f"shared/{turn}"] if shared else [f"{number}/{turn}/{n}" for n in range(dice.choice((1, 1, 1, 3)))]
        text, killed, start = json.dumps([event(key) for key in keys]).encode(), 0, time.perf_counter()
        while True:
            try:
                answer, why = program.ask(text, dice.expovariate(200) if dice.random() * 100 < kill else None)
                break
            except Killed:
                killed += 1
        heard.append((keys, shared, killed, answer, why[:100], (time.perf_counter() - start) * 1000))


def packer(number, program, options, until, kill):
    """Pack the history again and again. Returns how often that was finished, and what went wrong."""
    dice, times, wrong = random.Random(number), 0, []
    while time.time() < until:
        command = subprocess.Popen([program, "history", "pack", "--free"], **options, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            _, why = command.communicate(timeout=dice.expovariate(50) if dice.random() * 100 < kill else None)
            times += command.returncode == 0
            wrong += [why.decode().strip()[:200]] if command.returncode else []
        except subprocess.TimeoutExpired:
            command.kill()
            command.communicate()
    return times, wrong


def crowd(program, writers, seconds, kill, number, pack, folder):
    with tempfile.TemporaryDirectory(dir=folder) as base:
        repository, state = Path(base) / "repository", Path(base) / "state"
        repository.mkdir()
        state.mkdir(mode=0o700)
        environment = {"PATH": os.defpath, "HOME": base, "XDG_STATE_HOME": str(state), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

        def itl(*args, text=b""):
            return subprocess.run([program, *args], cwd=repository, env=environment, input=text, capture_output=True, check=True).stdout

        for words in ("init", "-q"), ("-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-q", "--allow-empty", "-m", "x"):
            subprocess.run(["git", *words], cwd=repository, env=environment, check=True)
        if number == 2:
            itl("history", "upgrade")
        start = time.time()
        with ProcessPoolExecutor(writers + 2, multiprocessing.get_context("fork")) as pool:
            packers = [pool.submit(packer, n, program, {"cwd": repository, "env": environment}, start + seconds, kill) for n in range(2) if pack]
            rows = list(pool.map(writer, [(n, program, repository, environment, start + seconds, kill) for n in range(writers)]))
            done = [one.result() for one in packers]
            packs, wrong = sum(times for times, _ in done), [why for _, bad in done for why in bad]
        took, heard = max(end for _, end in rows) - start, [one for row, _ in rows for one in row]
        itl("history", "check")
        pages = itl("events", "changes", "--stream").splitlines()
        there = {row["id"] for page in pages for row in json.loads(page)["events"]}

    first = {}
    for keys, shared, killed, answer, why, _ in heard:
        ids = [identity(key) for key in keys]
        known = [ident in there for ident in ids]
        if answer is None:
            # A refusal can come from the time that itl waits. But all of a request is there or nothing.
            fine = len(set(known)) == 1
        elif shared:
            fine = all(known) and answer in ([], ids)
            first.setdefault(keys[0], []).append((bool(answer), killed))
        else:
            # After a kill nobody knows whether the first try was recorded. Without one the answer has to name all events.
            fine = all(known) and (answer == ids or killed and answer == [])
        if not fine:
            wrong.append({"keys": keys, "answer": answer, "there": known, "killed": killed, "why": why})
    for key, answers in first.items():
        news = sum(new for new, _ in answers)
        if news > 1 or not news and not any(killed for _, killed in answers):
            wrong.append({"keys": [key], "told that it is new": news, "of": len(answers)})
    times = sorted(ms for *_, answer, _, ms in heard if answer is not None)
    at = lambda part: round(times[int((len(times) - 1) * part)], 1) if times else None  # noqa: E731
    refused = [why for *_, answer, why, _ in heard if answer is None]
    return {"writers": writers, "format": number, "answered": len(times), "per second": round(len(times) / took), "killed": sum(one[2] for one in heard),
            "refused": len(refused), "p50 ms": at(0.5), "p99 ms": at(0.99), "longest ms": at(1), "fewest by one writer": min(len(row) for row, _ in rows),
            **({"packed": packs} if pack else {}), "wrong": len(wrong), "examples": wrong[:3] + sorted(set(refused))[:2]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("writers", nargs="*", type=int, default=[8, 32])
    parser.add_argument("--seconds", type=float, default=5)
    parser.add_argument("--kill", type=float, default=0, metavar="PERCENT")
    parser.add_argument("--format", type=int, choices=(1, 2), default=2)
    parser.add_argument("--pack", action="store_true")
    parser.add_argument("--folder", type=Path)
    args = parser.parse_args()
    good = True
    for writers in args.writers:
        result = crowd(str(args.program.resolve()), writers, args.seconds, args.kill, args.format, args.pack, args.folder)
        print(json.dumps(result), flush=True)
        good &= not result["wrong"]
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()
