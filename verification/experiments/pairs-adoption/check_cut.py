"""Compare a private, independently pinned list with both installed ITLs and the installed hold scan.

For the authorized operator at a quiet boundary. Reads dispatch and optional peer and writer metadata. No delivery,
acknowledgment, pause, restart or approval. A match cannot establish readiness to switch.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
import os
from pathlib import Path
import re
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


def expected_peers(peers):
    require(type(peers) is dict and set(peers) == {"assignments", "advice"})
    require(all(type(rows) is list for rows in peers.values()))
    members, notes = set(), set()
    for row in peers["assignments"]:
        require(set(row) == {"assignment", "owner", "generation", "role", "progress", "boundary", "moving"})
        member = identity(row["assignment"])
        require(member not in members and row["role"] in pairing.ROLES)
        members.add(member)
        identity(row["owner"])
        require(type(row["generation"]) is int and row["generation"] > 0)
        for field in ("progress", "boundary", "moving"):
            if row[field] is not None:
                require(re.fullmatch(r"[0-9a-f]{32}(?:[0-9a-f]{32})?", row[field]), "invalid peer event ID")
    for row in peers["advice"]:
        require(set(row) == {"advice", "assignment", "earliest", "boundary"})
        note = identity(row["advice"])
        require(note not in notes and row["assignment"] in members)
        notes.add(note)
        require(row["earliest"] in ("checkpoint", "handoff", "stop"))
        if row["boundary"] is not None:
            identity(row["boundary"])


def saved_desk(path, plan):
    """Retain the position and comparison inputs, never the desk's private rows."""
    from factory.rules.desk_snapshot import snapshot

    raw = read_file(path, 16 * 1024 * 1024, private=True)
    require(digest(raw) == identity(plan["deskSha256"]), "the saved desk changed")
    data = decode(raw)
    view = snapshot(data)
    cut = view["cut"]
    require(not view["gaps"] and view["roster"] != "unknown", "incomplete desk evidence")
    require((cut["head"], cut["seq"]) == (plan["head"], plan["seq"]), "desk from another stop")
    return dict(cut=cut, at=data["observedAt"], landingHold=view["wait"] == "landing-hold", comparison=key(data))


def expected(path, pin, desk_path=None):
    raw = read_file(path, 16 * 1024 * 1024, private=True)
    require(digest(raw) == identity(pin), "the fixed list changed")
    plan = decode(raw)
    require(set(plan) - {"peers", "deskSha256"} == {"head", "seq", "after", "lastReceipt", "artifacts", "deliveries", "holds"})
    if "peers" in plan:
        expected_peers(plan["peers"])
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
    if desk_path is not None or "deskSha256" in plan:
        require(desk_path is not None and "deskSha256" in plan and "peers" in plan,
                "use --desk with the pinned desk digest and fixed peer list")
        plan["desk"] = saved_desk(desk_path, plan)
    return plan


class FixedReader:
    """Apply the same stop to every dispatch page, desk history page and live binding request."""

    def __init__(self, work, plan):
        self.work, self.plan = work, plan

    def ask(self, *questions):
        reply = self.work.ask(*questions)
        require(reply["head"] == self.plan["head"] and type(reply["seq"]) is int
                and reply["seq"] == self.plan["seq"], "journal moved")
        require(len(reply["answers"]) == len(questions), "missing journal answer")
        return reply

    def one(self, question):
        return self.ask(question)["answers"][0]


def owner_differences(work, journal, deliveries):
    """Flag possible handovers. A correct fixed list alone cannot show who can still collect."""
    assigned, closed = {}, {}
    for event in journal.events:
        if event.kind == "PairAssigned":
            assigned[event.seat] = event  # The dispatcher only considers the newest round of a seat.
        elif event.kind == "PairHandoff" and event.state == "closed":
            closed[event.member] = event.actor
    bindings = {b.member: b for b in journal.bindings}
    active, editors = set(), set()
    for first in assigned.values():
        binding = bindings[first.member]
        if binding.active:
            if binding.owner != first.actor:
                active.add(first.member)
        elif first.role in pairing.EDITORS and closed[first.member] != first.actor:
            editors.add(first.member)

    # A closed or later round can still have an unread or unacknowledged command.
    # Use the same two directions as the protected reader, including the reverse
    # binding of an earlier owner who no longer occupies any active seat.
    def values(names):
        ordered = sorted(set(names))
        result = {}
        for i in range(0, len(ordered), 128):
            batch = ordered[i:i+128]
            rows = work.ask(*({"value": k} for k in batch))["answers"]
            for name, row in zip(batch, rows, strict=True):
                require(row["name"] == name and type(row["generation"]) is int
                        and row["generation"] >= (0 if row["value"] is None else 1))
                result[name] = row["value"], row["generation"]
        return result

    owners = {row["delivery"]: "pairs/session/" + identity(row["owner"]) for row in deliveries
              if row["state"] not in ("completed", "withdrawn")}
    reverse = values(owners.values())
    forward = values("pairs/owner/" + pairing.word(name) for name, _ in reverse.values() if name is not None)
    unbound = set()
    for delivery, session in owners.items():
        name, _ = reverse[session]
        if not name or forward["pairs/owner/" + name][0] != session:
            unbound.add(delivery)
    return dict(active=active, closedEditors=editors, unboundDeliveries=unbound), key([reverse, forward])


def owner_report(plan, changes):
    """Count all differences, including extra commands. Only the pinned list supplies row numbers."""
    report = dict(ownerDifferences={k: len(ids) for k, ids in changes.items()})
    if changes["active"] or changes["unboundDeliveries"]:
        report["ownerRows"] = dict(
            assignments=[i for i, r in enumerate(plan["peers"]["assignments"]) if r["assignment"] in changes["active"]],
            deliveries=[i for i, r in enumerate(plan["deliveries"]) if r["delivery"] in changes["unboundDeliveries"]])
    return report


def peer_observation(work, repository, deliveries=()):
    """Reuse desk reconciliation, without reading reports, advice bodies or writer data."""
    # The dispatch-only history trial runs from a sealed archive without the desk.
    from factory.services import pair_evidence as desk
    from factory.rules import pairs

    journal, counts = desk.history(work, repository, None)
    require(not journal.paused, "journal paused")
    bindings = list(desk.bindings(work, journal, counts))
    events, notes, offers = defaultdict(list), {}, {}
    for event in journal.events:
        events[event.member].append(event)
        if event.kind == "PairAdvice":
            notes[event.id] = event
        if event.kind == "PairOffer":
            require(event.id == "offer-" + event.advice and event.advice not in offers, "invalid peer offer")
            offers[event.advice] = event.boundary

    assignments, advice = [], []
    for binding in bindings:
        rows = events[binding.member]
        first = rows[0]
        require(binding.member == key(["assignment", first.seat, first.team, first.round]),
                "inconsistent assignment")
        seat = pairs.observe(rows, binding)
        require(not seat["missing"], "incomplete peer ownership, progress, queue or move evidence")
        require(len(set(binding.held + binding.inbox)) == len(binding.held) + len(binding.inbox),
                "repeated peer obligation")
        if not binding.active:
            continue
        assignments.append(dict(assignment=binding.member, owner=binding.owner.removeprefix("pairs/session/"),
                                role=seat["role"], generation=seat["generation"], moving=binding.moving or None,
                                progress=(seat["progress"] or {}).get("id"), boundary=(seat["boundary"] or {}).get("id")))
        for note in (*binding.held, *binding.inbox):
            advice.append(dict(advice=note, assignment=binding.member, earliest=notes[note].point,
                               boundary=offers.get(note)))
    journal = replace(journal, bindings=tuple(bindings))
    owners, directions = owner_differences(work, journal, deliveries)
    history = key([[vars(e) for e in journal.events], [vars(b) for b in bindings], directions])
    return dict(assignments=assignments, advice=advice, historySha256=history, owners=owners, journal=journal)


def check_desk(root, saved, journal=None):
    """Bracket the scan with the saved repository and writer pins. Evaluate the agreed peer history once."""
    from factory.rules import pairs
    from factory.services import pair_evidence as desk

    cut = saved["cut"]
    revisions = pairs.candidates(journal.events) if journal else ()
    bases = pairs.open_bases(journal) if journal else ()
    try:
        repository = (pairing.common_dir(root) / "itl/repository").read_text().strip()
        writer = desk.writer(desk.LocalAuthority(root), revisions, bases)
    except desk.UNREADABLE:
        raise Problem("repository or writer unavailable") from None
    require(repository == cut["repository"] and not writer.problem and
            (writer.line, writer.journal, writer.control) == (cut["line"], cut["writerJournal"], cut["writerControl"]),
            "repository or writer differs from the saved desk")
    if journal:
        # Preserve time-dependent move checks and the operator's display choice. Neither sets a hold.
        current = pairs.evaluate(journal, writer, saved["at"], landing_hold=saved["landingHold"])
        require(not current["coverage"]["gaps"], "incomplete current desk evidence")
        return key(current) == saved["comparison"]


def pages(work, plan, kind):
    after = 0
    while True:
        query = dict(keys=dict(kind=kind), after=after, limit=PAGE)
        page = work.one({"list": query})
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
    repository = plan["desk"]["cut"]["repository"] if "desk" in plan else ""
    return dict(history=key(history), deliveries=observed, lastReceipt=last,
                peers=peer_observation(work, repository, observed) if "peers" in plan else None)


def differences(wanted, found):
    # The fixed list has unique IDs (and receipt positions). Retain its order
    # for locating omissions without printing either party's private details.
    expected = list(map(key, wanted))
    a, b = Counter(expected), Counter(map(key, found))
    missing = a - b
    result = dict(expected=a.total(), observed=b.total(), missing=missing.total(), extra=(b-a).total())
    if missing:
        result["missingRows"] = [i for i, digest in enumerate(expected) if digest in missing]
    return result


def commands(rows):
    return [{k: v for k, v in row.items() if k != "receipts"} for row in rows]


def outcomes(rows):
    return [(r["delivery"], i, result) for r in rows for i, result in enumerate(r["receipts"])]


def compare(plan, readers, scan, *, root=None):
    """Bracket the protected scan with observations of the same work head. No automatic retries."""
    user, protected = (FixedReader(reader, plan) for reader in readers)
    desk_matches = None
    if "desk" in plan:
        check_desk(root, plan["desk"])
    left = observation(user, plan)
    holds = scan()
    require(type(holds) is list, "missing hold scan")
    right = observation(protected, plan)
    require(left == right, "ITL readers disagree")
    if "desk" in plan:
        desk_matches = check_desk(root, plan["desk"], left["peers"]["journal"])
    for reader in (user, protected):
        require(reader.one({"status": {}})["paused"] is False)
    rows = left["deliveries"]
    deliveries = differences(commands(plan["deliveries"]), commands(rows))
    receipts = differences(outcomes(plan["deliveries"]), outcomes(rows))
    if receipts["missing"]:
        positions = [[i, j] for i, row in enumerate(plan["deliveries"]) for j in range(len(row["receipts"]))]
        receipts["missingRows"] = [positions[i] for i in receipts["missingRows"]]
    landing = differences(plan["holds"], holds)
    last = left["lastReceipt"] == plan["lastReceipt"]
    checks = [deliveries, receipts, landing]
    peers = None
    if "peers" in plan:
        peers = {k: differences(plan["peers"][k], left["peers"][k]) for k in ("assignments", "advice")}
        checks.extend(peers.values())
        peers["historySha256"] = left["peers"]["historySha256"]
        peers.update(owner_report(plan, left["peers"]["owners"]))
    matched = last and desk_matches is not False and not any(d["missing"] or d["extra"] for d in checks)
    return dict(matched=matched, lastReceiptMatches=last, deliveries=deliveries, holds=landing, peers=peers,
                receipts=receipts, historySha256=left["history"], deskMatches=desk_matches)


def incoming(plan, inventory, outgoing, recovery):
    """Keep the original list unchanged. Only the dispatcher is being replaced."""
    require("desk" in plan, "incoming comparison needs the original desk and fixed peer list")
    return dict(plan, incoming=dict(inventory=identity(inventory), outgoing=identity(outgoing), recovery=Path(recovery)))


def check_incoming(plan, files, hashes, root):
    import reader_pins

    previous = plan["artifacts"]["dispatch"]
    require(plan["artifacts"] == dict(hashes, dispatch=previous), "an ITL changed since the outgoing comparison")
    change = plan["incoming"]
    recovery = change["recovery"]
    require(recovery.is_file() and os.access(recovery, os.X_OK) and not recovery.samefile(files["dispatch"]),
            "keep a separately retained executable for recovery")
    artifacts = dict(previous=previous, candidate=hashes["dispatch"], recovery=reader_pins.digest(recovery),
                     user=hashes["user"], protected=hashes["protected"])
    require(artifacts["recovery"] == artifacts["candidate"], "recovery and incoming readers differ")
    revision = plan["desk"]["cut"]["line"]
    pins = reader_pins.inventory(revision, artifacts, root=root)
    require(reader_pins.inventory_digest(pins) == change["inventory"], "check the incoming inventory and writer line")


def verify(plan, files, readers, scan, *, root=None):
    def check():
        hashes = {name: digest(file.read_bytes()) for name, file in files.items()}
        if "incoming" in plan:
            check_incoming(plan, files, hashes, root)
        else:
            require(hashes == plan["artifacts"], "installed files differ from the fixed list")
    check()
    result = compare(plan, readers, scan, root=root)
    check()
    return result


def observe(plan, root, files, env):
    """Run work ask, holds and optional local writer reads. Use the caller's identity for the protected scan."""
    def run(args, text, directory, timeout):
        require(args[1:] == ["work", "ask"])
        result = subprocess.run(args, cwd=directory, env=env, input=text, capture_output=True, timeout=timeout)
        return result.returncode, result.stdout, "ITL unavailable"

    def scan():
        result = subprocess.run([files["dispatch"], "holds", "--json"], cwd=root, stdin=subprocess.DEVNULL,
                                capture_output=True, check=True, timeout=60)
        return decode(result.stdout)

    readers = [itl.Work(root, program=files[name], run=run) for name in ("user", "protected")]
    return verify(plan, files, readers, scan, root=root)


def installed(plan):
    home = dispatch_installation.home()
    root = home / "code/in-the-loop"
    if "incoming" in plan:
        require(root.resolve() == Path(__file__).resolve().parents[3], "use the incoming integration checkout")
    files = dict(user=home / ".local/bin/itl", protected=dispatch_installation.INSTALL / "itl",
                 dispatch=dispatch_installation.COMMAND)
    env = dict(HOME=str(home), XDG_STATE_HOME=str(home / ".local/state"), ITL_HOOKS="off", PATH="/usr/bin:/bin")
    return observe(plan, root, files, env)


def render(answer):
    return json.dumps(answer, sort_keys=True) + "\n"


def report(plan, pin, result):
    """Reproduce the entire outgoing answer, including both histories and the original list digest."""
    answer = dict(result, expectedSha256=pin)
    if "incoming" in plan:
        change = plan["incoming"]
        same = digest(render(answer).encode()) == change["outgoing"]
        answer.update(matched=result["matched"] and same, outgoingMatches=same,
                      outgoingSha256=change["outgoing"], inventorySha256=change["inventory"])
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="missingRows and peers.ownerRows use zero-based "
                                     "positions in the fixed list. Receipt positions are [delivery, receipt].")
    parser.add_argument("list", type=Path, help="owner-only JSON with the fixed cut, executable pins, recipients and holds")
    parser.add_argument("--expect", required=True, help="independently retained SHA-256 of the list")
    parser.add_argument("--require-peers", action="store_true",
                        help="stop unless the fixed list includes active assignments and unresolved advice")
    parser.add_argument("--desk", type=Path,
                        help="compare a private pairs desk --json at this stop, with peers and deskSha256 in the list")
    parser.add_argument("--incoming", nargs=3, metavar=("INVENTORY_SHA256", "OUTGOING_SHA256", "RECOVERY"),
                        help="after dispatcher replacement only, compare with the retained qualification inventory, "
                        "successful outgoing result and separate recovery executable at the same desk and stop")
    args = parser.parse_args()
    try:
        plan = expected(args.list, args.expect, args.desk)
        require(not args.require_peers or "peers" in plan, "missing fixed peer list")
        if args.incoming:
            plan = incoming(plan, *args.incoming)
        result = report(plan, args.expect, installed(plan))
    except (Problem, OSError, itl.WorkError, subprocess.SubprocessError, ValueError, KeyError, TypeError,
            AttributeError, RecursionError, IndexError, StopIteration, OverflowError) as error:
        # Only our own fixed diagnostics. Child output can contain private details.
        reason = str(error) if isinstance(error, Problem) else "check the list, pins, journal and hold scan"
        print(f"Comparison incomplete · {reason}. Keep the first evidence and remain paused.", file=sys.stderr)
        return 3
    sys.stdout.write(render(result))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    sys.exit(main())
