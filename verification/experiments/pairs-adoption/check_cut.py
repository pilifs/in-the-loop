"""Compare a private, independently pinned list with both installed ITLs and the installed hold scan.

For the authorized operator at a quiet boundary. Reads dispatch metadata only. No delivery,
acknowledgment, pause, restart or approval. A match cannot establish readiness to switch.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import ROUTES, decode, digest, identity, require
from factory.services import dispatch_installation
from factory.services.dispatch_files import read_file

PAGE = 250
RESULTS = {"attempting", "accepted", "offered", "unknown", "read", "acknowledged", "stale", "expired"}
STATES = {"pending", "attempting", "accepted", "offered", "unknown", "read", "completed", "withdrawn"}


def expected(path, pin):
    raw = read_file(path, 16 * 1024 * 1024, private=True)
    require(digest(raw) == identity(pin), "the fixed list changed")
    plan = decode(raw)
    require(set(plan) == {"head", "seq", "after", "lastReceipt", "artifacts", "deliveries", "holds"})
    identity(plan["head"])
    require(type(plan["seq"]) is type(plan["after"]) is int and 0 <= plan["after"] <= plan["seq"])
    if plan["lastReceipt"] is not None:
        identity(plan["lastReceipt"])
    require(set(plan["artifacts"]) == {"user", "protected", "dispatch"})
    for value in plan["artifacts"].values():
        identity(value)
    require(type(plan["deliveries"]) is list and type(plan["holds"]) is list)
    seen = set()
    for row in plan["deliveries"]:
        require(set(row) == {"delivery", "batch", "owner", "route", "state", "receipts"})
        for name in ("delivery", "batch", "owner"):
            identity(row[name])
        require(row["delivery"] not in seen and row["route"] in ROUTES.values() and row["state"] in STATES)
        seen.add(row["delivery"])
        require(type(row["receipts"]) is list and set(row["receipts"]) <= RESULTS)
    holds = set()
    for row in plan["holds"]:
        require({"batch", "window", "team", "round"} <= row.keys() <=
                {"batch", "window", "team", "round", "current", "revision"})
        handle = identity(row["batch"]), row["team"], row["round"]
        require(handle not in holds)
        holds.add(handle)
    return plan


def ask(work, plan, question):
    reply = work.ask(question)
    require(reply["head"] == plan["head"] and reply["seq"] == plan["seq"], "journal moved")
    answer, = reply["answers"]
    return answer


def pages(work, plan, kind):
    after = 0
    while True:
        query = dict(keys=dict(kind=kind), after=after, limit=PAGE)
        page = ask(work, plan, {"list": query})
        require(type(page["events"]) is list)
        for row in page["events"]:
            require(after < row["seq"] <= plan["seq"] and row["event"]["kind"] == kind)
            after = row["seq"]
            yield row
        if page["after"] is None:
            return
        require(page["events"] and page["after"] == after, "incomplete journal page")


def observation(work, plan):
    """Read both indexes to the end. Include earlier open commands and late receipts on old deliveries."""
    deliveries, receipts, history = {}, defaultdict(list), []
    last, seen = None, set()
    for row in pages(work, plan, "DispatchDelivery"):
        event = row["event"]
        ref = identity(event["id"])
        require(ref not in deliveries and event["inputs"] == [event["data"]["batch"]])
        require(row["command"]["selected"] is True and row["command"]["state"] in STATES)
        deliveries[ref] = row
        history.append(key(row))
    for row in pages(work, plan, "DispatchReceipt"):
        event = row["event"]
        data = event["data"]
        ref, last = data["delivery"], identity(event["id"])
        require(last not in seen and ref in deliveries and event["inputs"] == [ref])
        require(row["seq"] > deliveries[ref]["seq"] and data["result"] in RESULTS)
        if data["result"] in ("read", "acknowledged"):
            owner = deliveries[ref]["event"]["data"]["owner"]
            require(last == key(["receipt", ref, data["result"]]) and
                    pairing.session(event["actor"]) == "pairs/session/" + owner, "wrong reader")
        receipts[ref].append(row)
        seen.add(last)
        history.append(key(row))

    observed = []
    for ref, row in deliveries.items():
        data, command = row["event"]["data"], row["command"]
        trail = receipts[ref]
        state = command["state"]
        if state in ("pending", "withdrawn"):
            # A locally refused attempt can return to pending before any notice was sent.
            require(command["answer"] is None and all(r["event"]["data"]["result"] == "attempting" for r in trail))
        else:
            outcome = "acknowledged" if state == "completed" else state
            require(trail and trail[-1]["event"]["id"] == command["answer"]
                    and trail[-1]["event"]["data"]["result"] == outcome, "receipt gap")
        if state == "completed":
            require(len(trail) >= 2 and trail[-2]["event"]["data"]["result"] == "read", "missing read")
            # A withdrawal has no dated receipt. Only an earlier acknowledgment can retire a row here.
            if trail[-1]["seq"] <= plan["after"]:
                continue
        observed.append(dict(delivery=ref, batch=data["batch"], owner=data["owner"], route=data["route"],
                             state=state, receipts=[r["event"]["data"]["result"] for r in trail]))
    return dict(history=key(history), deliveries=observed, lastReceipt=last)


def differences(wanted, found):
    a, b = Counter(map(key, wanted)), Counter(map(key, found))
    return dict(expected=a.total(), observed=b.total(), missing=(a-b).total(), extra=(b-a).total())


def commands(rows):
    return [{k: v for k, v in row.items() if k != "receipts"} for row in rows]


def outcomes(rows):
    return [(r["delivery"], i, result) for r in rows for i, result in enumerate(r["receipts"])]


def compare(plan, readers, scan):
    """Bracket the protected scan with observations of the same work head. No automatic retries."""
    user, protected = readers
    left = observation(user, plan)
    holds = scan()
    require(type(holds) is list, "missing hold scan")
    right = observation(protected, plan)
    for reader in readers:
        require(ask(reader, plan, {"status": {}})["paused"] is False)
    require(left == right, "ITL readers disagree")
    rows = left["deliveries"]
    deliveries = differences(commands(plan["deliveries"]), commands(rows))
    receipts = differences(outcomes(plan["deliveries"]), outcomes(rows))
    landing = differences(plan["holds"], holds)
    last = left["lastReceipt"] == plan["lastReceipt"]
    matched = last and not any(d["missing"] or d["extra"] for d in (deliveries, receipts, landing))
    return dict(matched=matched, lastReceiptMatches=last, deliveries=deliveries, holds=landing,
                receipts=receipts, historySha256=left["history"])


def verify(plan, files, readers, scan):
    def check():
        require({name: digest(file.read_bytes()) for name, file in files.items()} == plan["artifacts"],
                "installed files differ from the fixed list")
    check()
    result = compare(plan, readers, scan)
    check()
    return result


def observe(plan, root, files, env):
    """Run only work ask and holds. Use the caller's unchanged identity for the protected scan."""
    def run(args, text, directory, timeout):
        require(args[1:] == ["work", "ask"])
        result = subprocess.run(args, cwd=directory, env=env, input=text, capture_output=True, timeout=timeout)
        return result.returncode, result.stdout, "ITL unavailable"

    def scan():
        result = subprocess.run([files["dispatch"], "holds", "--json"], cwd=root, stdin=subprocess.DEVNULL,
                                capture_output=True, check=True, timeout=60)
        return decode(result.stdout)

    readers = [itl.Work(root, program=files[name], run=run) for name in ("user", "protected")]
    return verify(plan, files, readers, scan)


def installed(plan):
    home = dispatch_installation.home()
    files = dict(user=home / ".local/bin/itl", protected=dispatch_installation.INSTALL / "itl",
                 dispatch=dispatch_installation.COMMAND)
    env = dict(HOME=str(home), XDG_STATE_HOME=str(home / ".local/state"), ITL_HOOKS="off", PATH="/usr/bin:/bin")
    return observe(plan, home / "code/in-the-loop", files, env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("list", type=Path, help="owner-only JSON with the fixed cut, executable pins, recipients and holds")
    parser.add_argument("--expect", required=True, help="independently retained SHA-256 of the list")
    args = parser.parse_args()
    try:
        plan = expected(args.list, args.expect)
        result = installed(plan)
    except (Problem, OSError, itl.WorkError, subprocess.SubprocessError, ValueError, KeyError, TypeError,
            AttributeError, RecursionError) as error:
        # Only our own fixed diagnostics. Child output can contain private details.
        reason = str(error) if isinstance(error, Problem) else "check the list, pins, journal and hold scan"
        print(f"Comparison incomplete · {reason}. Keep the first evidence and remain paused.", file=sys.stderr)
        return 3
    print(json.dumps(dict(result, expectedSha256=args.expect), sort_keys=True))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    sys.exit(main())
