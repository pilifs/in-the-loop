"""Rehearse a complete Pairs reader change on a fresh journal. Never open an installed journal or send a notice."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "lib/tools")]
from engine.python import itl_work as itl
from factory import dispatch_bundle, run
from factory.commands import pairs as commands
from factory.rules.pair_dispatch import QUICK_WORK, canonical, deadline
from factory.services import pair_inbox, pair_receive, pairs
from factory.test_pair_mailbox import Native
from factory.test_pair_receive import ids
import reader_pins
import round_trip

CLIENTS = {"codex": "CODEX_THREAD_ID", "claude": "CLAUDE_CODE_SESSION_ID", "agy": "ANTIGRAVITY_CONVERSATION_ID"}
EDITORS = ("worker", "reviewer")
SUPPORT = ("advisor", "actions", "log", "watcher")
EXPECTED = Counter(DispatchDraft=1, DispatchApproval=1, DispatchDelivery=2, DispatchReceipt=4,
                   PairAdvice=8, PairBoundary=11, PairOffer=8, PairDecision=8, PairHandoff=6,
                   PairMove=2, PairMoveChecked=2)


def stage(folder, args):
    """Run only private copies. Inventory the copies that will actually be used."""
    inputs = {"previous": args.previous, "user": args.user_itl, "protected": args.protected_itl}
    if args.recovery:
        inputs["recovery"] = args.recovery
    copies = {}
    for name, source in inputs.items():
        if not source.is_file() or not os.access(source, os.X_OK):
            raise ValueError(f"missing or non-executable {name} input")
        target = folder / name
        if name in ("user", "protected"):
            target.mkdir()
            target /= "itl"
        shutil.copyfile(source, target)
        target.chmod(0o700)
        copies[name] = target
    for name in ("candidate", "recovery"):
        if name not in copies:
            copies[name] = folder / name
            dispatch_bundle.build(copies[name])
    return inputs, copies


def history(folder, mode):
    """Produce two independent histories. No checkout modules in either dispatcher process."""
    results = {}
    for source in ("previous", "candidate"):
        command = [sys.executable, "-ISB", Path(__file__).with_name("transition.py"), source, mode]
        answer = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                text=True, timeout=27, check=True)
        results[source] = json.loads(answer.stdout)
    return dict(histories=results)


def exercise(t, client, binaries, copies, pins=None):
    """Use the native disposable fixture's Git line, simulated workspace bindings and independent signer."""
    lab = t.lab
    lab.d.clock = time.time
    top = t.root.parent
    old, current = top / "previous", top / "dispatch"
    shutil.copy(copies["previous"], old)
    shutil.copy(copies["candidate"], current)
    people, assignments = {}, {}
    for role in EDITORS + SUPPORT:
        name = "Check-" + role
        folder = t.root / name
        folder.mkdir()
        person = itl.agent(client, "fictional-" + name)
        room = people[role] = pairs.Pairs(folder, work=t.work, actor=person)
        assignments[role] = room.join(name, role, "Check", "labels")
    worker, reviewer = (people[r] for r in EDITORS)
    report = top / "note"
    report.write_text("Check the number of labels.")
    markers = {"worker": "Private oak section", "reviewer": "Private pine section"}
    expected = [people[role].root.name for role in EDITORS]
    sections = [dict(members=[people[role].root.name], text=text+" "+QUICK_WORK) for role, text in markers.items()]
    sections[1]["after"] = dict(landed=[lab.a])
    lab.lab.packet.write_bytes(canonical(dict(message="Count labels.", everybody="Use the sample.", seats=expected,
                                               sections=sections)))
    start = t.head()

    def environment(role, binary):
        return dict(HOME=str(top), TMPDIR=str(top), ITL_HOOKS="off", PATH=str(binary.parent)+":/usr/bin:/bin",
                    GIT_CONFIG_NOSYSTEM="1", **{CLIENTS[client]: people[role].actor["id"]})

    def direct(role, program, binary, *words):
        result = subprocess.run([program, *words], env=environment(role, binary), cwd=top, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=8)
        t.assertEqual(result.returncode, 0, f"reader failed on {words[0]} with exit {result.returncode}")
        return result.stdout

    def observe(role, *args, program=current, gaps=(), room=None, **options):
        def probe(room, cursor, seconds):
            return pair_inbox._available(program, cursor, seconds, env=environment(role, binaries[1]))
        with patch.object(pair_inbox, "installed", side_effect=probe):
            answer = commands.mailbox.__wrapped__(room or people[role], *args, **options)
        for text in (run.render(answer, full=True), run.render(answer, as_json=True)):
            for body in markers.values():
                t.assertNotIn(body, text)
        t.assertEqual(answer.data["gaps"], list(gaps))
        return answer.data

    for role in people:
        empty = observe(role)
        t.assertEqual(empty["recipient"]["role"], role)
        t.assertEqual((empty["dispatch"]["available"], empty["offers"]), (0, 0))
    t.assertEqual(t.head(), start)
    early = reviewer.leave(worker.root.name, "first", report)[0]
    t.assertEqual(observe("worker")["checkpoint"], 1)
    draft = lab.lab.draft()
    raw = canonical(lab.d.review(draft, deadline(lab.d.proposal(draft)["packet"])))
    batch = lab.d.release(raw, lab.lab.sign(raw))
    recipients = lab.desk.manifest(batch)["recipients"]
    t.assertEqual([row["name"] for row in recipients], expected)
    deliveries = [row["delivery"] for row in recipients]
    t.assertEqual(len(set(deliveries)), 2)
    held = observe("reviewer")["dispatch"]
    t.assertTrue(held["held"])
    t.assertEqual(held["available"], 0)
    both = observe("worker")
    t.assertEqual((both["checkpoint"], both["dispatch"]["available"]), (1, 1))
    t.assertEqual(ids(both), [])
    t.assertNotIn(deliveries[0], json.dumps(both))
    # Earlier reader plus new client must report a gap, while retaining peer work.
    degraded = observe("worker", "checkpoint", id_="edit", program=old, gaps=("dispatch-unavailable",))
    t.assertEqual(degraded["dispatch"]["status"], "unavailable")
    t.assertEqual(ids(degraded), [early])
    later = reviewer.leave(worker.root.name, "later", report)[0]
    retry = observe("worker", "checkpoint", id_="edit")
    t.assertEqual((retry["boundary"]["cutoff"], ids(retry)), (degraded["boundary"]["cutoff"], [early]))
    t.assertEqual(retry["checkpoint"], 1)
    missing = observe("worker", program=top/"absent", gaps=("dispatch-unavailable",))
    t.assertIsNone(missing["dispatch"]["available"])
    t.assertEqual(ids(missing), [early])
    # Damage only the invented note. Neither a gap nor a repaired note makes a decision.
    saved = worker.notes.folder / reader_pins.digest(report)
    saved.write_text("different bytes")
    unreadable = observe("worker", gaps=("note-unavailable",))
    t.assertEqual(ids(unreadable), [early])
    t.assertIsNone(unreadable["advice"][0]["text"])
    t.assertEqual(unreadable["dispatch"]["available"], 1)
    saved.write_bytes(report.read_bytes())
    writer = round_trip.initialize(t)
    t.assertEqual(observe("reviewer")["dispatch"]["available"], 1)
    cuts = []

    def check_cutover(stage, **progress):
        cuts.append(round_trip.fixed_cut(t, people, assignments, deliveries, batch, binaries, start, early, later,
                                         stage, **progress))

    # Only the commit ID changes for the trial writer. Pinned trials must retain
    # the full source list and all five executable digests from qualification.
    if pins is None:
        pins = reader_pins.inventory(lab.a, reader_pins.artifacts(copies, {}), root=t.root)
    inventory = reader_pins.inventory_digest(dict(pins, revision=lab.a))
    check_cutover("open", replacement=(inventory, copies["recovery"]))
    for i, role in enumerate(EDITORS):
        ref = deliveries[i]
        before = t.head()
        # Both copies must see the same delivery. Run every read in a fresh process.
        for binary in binaries:
            t.assertIn(ref, direct(role, current, binary, "inbox", "--available", "--json"))
        # Interrupt one direct ID read on the old bundle and one new collection before display.
        if role == "worker":
            direct(role, old, binaries[i], "read", ref)
        else:
            direct(role, current, binaries[i], "read", "--next")
        t.assertEqual(observe(role)["dispatch"]["awaitingAck"], 1)
        recovered = direct(role, current, binaries[1-i], "read", "--next", "--recover")
        t.assertIn("From Rehearsal operator · via Pairs", recovered)
        t.assertIn(ref, recovered)
        t.assertIn(markers[role], recovered)
        t.assertNotIn(markers[EDITORS[1-i]], recovered)
        t.assertIn("--quick-only", recovered)
        direct(role, current, binaries[i], "ack", ref)  # lose the acknowledgment reply too
        for program in (current, old):
            t.assertIn("Already acknowledged", direct(role, program, binaries[1-i], "read", ref))
        t.assertEqual(t.writes(before), ["DispatchReceipt", "DispatchReceipt"])
        t.assertIsNone(observe(role)["collection"])
    t.assertEqual(ids(observe("worker")), [early])
    with patch.object(pair_receive, "PAGE", 1):
        first = observe("worker", "handoff", id_="revision")
        t.assertTrue(first["after"])
        second = observe("worker", after=first["after"])
        t.assertEqual(ids(first)+ids(second), [early, later])
    decisions = {}
    for note in (early, later):
        decisions[note] = ("worker", "already-handled")
        worker.decide(note, "already-handled")
        worker.decide(note, "already-handled")
    for role in SUPPORT:
        if role == "advisor":
            continue  # Exercise this seat separately through a stop and an interrupted authorized return.
        note = worker.leave(people[role].root.name, "support", report)[0]
        t.assertFalse(ids(observe(role)))
        t.assertEqual(ids(observe(role, "stop", id_="end")), [note])
        decisions[note] = (role, "decline")
        people[role].decide(note, "decline")
    round_trip.deferred_return(t, people, observe, check_cutover, report, decisions, binaries[1])
    revisions, merged = round_trip.return_to_line(t, writer, people, assignments, observe, report, binaries[1], check_cutover)
    # Count actual events, including any unexpected recipient or repeated effect.
    rows = list(t.work.events(after=start, limit=128))
    t.assertEqual(len(rows), t.head()-start)
    other = round_trip.reader(top, binaries[1])
    t.assertEqual(t.work.ask({"status": {}}), other.ask({"status": {}}))
    t.assertEqual(rows, list(other.events(after=start, limit=128)))
    round_trip.verify_returns(rows, people, assignments, lab.start, revisions, merged)
    round_trip.verify_obligations(rows, people, assignments, dict(zip(EDITORS, deliveries, strict=True)), decisions)
    counts = Counter(row["event"]["kind"] for row in rows)
    t.assertEqual(counts, EXPECTED)

    def availability(actor):
        env = environment("worker", binaries[1])
        env[CLIENTS[client]] = actor["id"]
        return pair_inbox._available(current, "", 5, env=env)

    owner_checks = round_trip.replaced_owner(t, worker, binaries[1], availability)
    t.assertFalse(lab.calls)
    return dict(client=client, roles=list(people), recipients=expected, counts=dict(counts), peerCuts=cuts,
                ownerDifferences=owner_checks,
                reviews=2, inclusion="accepted", followUps=3, interruptedMoves=1, lostCloseReplies=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=(*CLIENTS, "history", "burst", "pins", "review"),
                        help="one client, fixed approval history, twelve simultaneous collections, input inventory, "
                             "or review all five saved results and check local instruction sources")
    parser.add_argument("--results", type=Path, help="review only, folder with one private NAME.json per rehearsal. "
                        "Runs the local Codex prompt renderer. Starts no session or rehearsal")
    for name in ("previous", "user-itl", "protected-itl"):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--rev", help="full reviewed commit ID for pins or --expect")
    parser.add_argument("--recovery", type=Path, help="separately retained executable for pins or --expect")
    parser.add_argument("--expect", help="SHA-256 of the retained pins output, checked before and after the rehearsal")
    args = parser.parse_args()
    if not os.getenv("TMPDIR") or not __debug__:
        parser.error("use a private TMPDIR and ordinary Python checks")
    if args.client == "review":
        if args.results is None or not args.expect:
            parser.error("review requires --results and --expect")
    elif args.results is not None:
        parser.error("--results is for review only")
    if args.client == "pins" or args.expect is not None:
        if not args.rev or not args.recovery:
            parser.error("pins and --expect require --rev and --recovery")
    elif args.rev or args.recovery:
        parser.error("use pins to inventory inputs or supply --expect for a checked rehearsal")
    with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"]) as scratch:
        folder = Path(scratch)
        inputs, copies = stage(folder, args)
        binaries = [copies[name] for name in ("user", "protected")]
        env = dict(PATH=str(binaries[0].parent)+":/usr/bin:/bin", HOME=scratch, TMPDIR=scratch,
                   XDG_STATE_HOME=str(folder/"state"), XDG_CACHE_HOME=str(folder/"cache"),
                   ITL_HOOKS="off", ITL_LANDING_RELAY="off", GIT_CONFIG_NOSYSTEM="1")
        if args.client == "review":
            env["PATH"] = os.environ["PATH"]  # Find the local prompt renderer in a fresh home.
        with patch.dict(os.environ, env, clear=True), patch.object(tempfile, "tempdir", scratch):
            hashes = reader_pins.artifacts(copies, inputs)
            if args.rev:
                pins = reader_pins.inventory(args.rev, hashes)
                if args.expect is not None:
                    reader_pins.check(pins, args.expect)
                if args.client == "pins":
                    print(json.dumps(pins, sort_keys=True))
                    return
            if args.client == "review":
                import review_evidence
                result = review_evidence.review(ROOT, args.results, pins, args.expect, EXPECTED)
            elif args.client in ("history", "burst"):
                result = history(folder, args.client)
                result.update(recovery=hashes["recovery"])
            else:
                t = Native()
                try:
                    t.setUp()
                    result = exercise(t, args.client, binaries, copies, pins if args.rev else None)
                finally:
                    t.doCleanups()
            result.update(previous=hashes["previous"], candidate=hashes["candidate"], itl=[hashes["user"], hashes["protected"]])
            if args.expect is not None:
                after = reader_pins.artifacts(copies, inputs)
                reader_pins.check(reader_pins.inventory(args.rev, after), args.expect)
                result.update(revision=args.rev, inventorySha256=args.expect)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"qualification stopped · {error}") from None
