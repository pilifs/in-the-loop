"""Follow reported scores in an unfinished jury. Use jury_review for verified final evidence."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import time

import jury
import press_history
from itl_inference import Ledger, decode, encode, pin, require


class Watch:
    """A single pass over complete event lines. No inferred scores for unreported seats."""
    def __init__(self, contract, arm="duplicate"):
        size = contract["agents"]
        self.count = next(n for n, counts in jury.SIZES.items() if sum(counts) == size)
        require(contract["schema"] == "jury/v1" and contract["roster"] == [vars(a) for a in jury.roster(self.count)],
                "invalid roster")
        self.run = contract["id"]
        self.h = Ledger()
        self.pairs = self.h.watch_pairs(kind="vote", by=["case", "model"], arm="arm",
                                        left="real", right=arm, measure="verdict")
        self.hash, self.lines, self.failed = sha256(), 0, 0
        self.workers = set()

    def accept(self, line):
        row = decode(line)
        require(row["run"] == self.run and row["stage"] == "read", "wrong stage or run")
        match = re.fullmatch(r"jury-worker-([0-9]{4})-read-([0-9]+)-([a-z]+)-(Haiku|Luna)-([123])", row["id"])
        require(match, "invalid read id")
        worker, i, arm, model, attempt = match.groups()
        require(1 <= int(worker) <= self.count*10 and 0 <= int(i) < self.count and arm in jury.ARMS
                and model == jury.MODELS[(int(worker)-1) % 2] and int(attempt) == row["attempt"]
                and worker not in self.workers and row["ok"] is (not row["error"]), "invalid read")
        self.lines += 1
        self.hash.update(line)
        if not row["ok"]:
            self.failed += 1
            return
        self.workers.add(worker)
        key = f"worker-{int(i)+1:03}"
        score = jury.verdict(row["choice"])
        facts = dict(case=key, arm=arm, model=model)
        gaps = dict(request="log only")
        if score == "?":
            gaps["verdict"] = "uncertain"
        else:
            facts["verdict"] = score
        self.h.add(f"vote/{key}-{model}-{arm}", "vote", f"events.jsonl:{self.lines}#{pin(line)}",
                   facts=facts, gaps=gaps)

    def report(self):
        result = self.pairs.directions()
        result.update(provisional=True, lines=self.lines, sha256=self.hash.hexdigest(), failed=self.failed,
                      reads=len(self.h), remaining=10*self.count-len(self.h),
                      neither_side=self.count*2-sum(result["cases"].values()))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jury", type=Path)
    parser.add_argument("--pin", required=True, help="contract.json SHA-256")
    parser.add_argument("--arm", choices=jury.ARMS[1:], default="duplicate")
    parser.add_argument("--follow", action="store_true", help="wait for more complete lines until all reads arrive")
    args = parser.parse_args()
    watch = Watch(decode(press_history._checked(args.jury / "contract.json", args.pin)), args.arm)
    last = -1
    with (args.jury / "events.jsonl").open("rb") as stream:
        while len(watch.h) < watch.count * 10:
            position = stream.tell()
            line = stream.readline()
            if line.endswith(b"\n"):
                watch.accept(line)
                continue
            stream.seek(position)
            if not args.follow or (args.jury / "resources.json").exists():
                break
            if watch.lines != last:
                print(encode(watch.report()).decode(), flush=True)
                last = watch.lines
            time.sleep(1)
    print(encode(watch.report()).decode())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, StopIteration, OSError, RecursionError):
        raise SystemExit("Could not read the jury contract or events.") from None
