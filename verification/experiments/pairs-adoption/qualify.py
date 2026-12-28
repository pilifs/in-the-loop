"""Rehearse a complete Pairs reader change on a fresh journal. Never open an installed journal or send a notice."""
import argparse
from collections import Counter
import hashlib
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
from factory.base.refs import LINE
from factory.commands import pairs as commands
from factory.rules.pair_dispatch import QUICK_WORK, canonical, deadline
from factory.services import pair_inbox, pair_receive, pairs
from factory.test_pair_inbox import Trial, ids

CLIENTS = {"codex": "CODEX_THREAD_ID", "claude": "CLAUDE_CODE_SESSION_ID", "agy": "ANTIGRAVITY_CONVERSATION_ID"}
EDITORS = ("worker", "reviewer")
SUPPORT = ("advisor", "actions", "log", "watcher")
EXPECTED = Counter(DispatchDraft=1, DispatchApproval=1, DispatchDelivery=2, DispatchReceipt=4,
                   PairAdvice=6, PairBoundary=8, PairOffer=6, PairDecision=6, PairHandoff=6)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def history(folder, binaries, previous, mode):
    """Produce two independent histories. No checkout modules in either dispatcher process."""
    old, current, recovery = (folder / name for name in ("previous", "candidate", "recovery"))
    shutil.copyfile(previous, old)
    old.chmod(0o700)
    dispatch_bundle.build(current)
    dispatch_bundle.build(recovery)
    if digest(current) != digest(recovery):
        raise ValueError("the recovery build differs")
    results = {}
    for source in (old, current):
        command = [sys.executable, "-ISB", Path(__file__).with_name("transition.py"), source.name, mode]
        answer = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                text=True, timeout=27, check=True)
        results[source.name] = json.loads(answer.stdout)
    return dict(previous=digest(old), candidate=digest(current), recovery=digest(recovery),
                itl=[digest(p) for p in binaries], histories=results)


def exercise(t, client, binaries, previous):
    """Use the native disposable fixture's Git line, simulated workspace bindings and independent signer."""
    lab, native = t.lab, t.native
    lab.d.clock = time.time
    top = t.root.parent
    old, current = top / "previous", top / "dispatch"
    shutil.copyfile(previous, old)
    old.chmod(0o700)
    dispatch_bundle.build(current)
    people = {}
    for role in EDITORS + SUPPORT:
        name = "Check-" + role
        folder = t.root / name
        folder.mkdir()
        person = itl.agent(client, "fictional-" + name)
        room = people[role] = pairs.Pairs(folder, work=native.work, actor=person)
        room.join(name, role, "Check", "labels")
    worker, reviewer = (people[r] for r in EDITORS)
    report = top / "note"
    report.write_text("Check the number of labels.")
    markers = {"worker": "Private oak section", "reviewer": "Private pine section"}
    expected = [people[role].root.name for role in EDITORS]
    sections = [dict(members=[people[role].root.name], text=text+" "+QUICK_WORK) for role, text in markers.items()]
    sections[1]["after"] = dict(landed=[lab.a])
    lab.lab.packet.write_bytes(canonical(dict(message="Count labels.", everybody="Use the sample.", seats=expected,
                                               sections=sections)))
    start = native.head()

    def environment(role, binary):
        return dict(HOME=str(top), TMPDIR=str(top), ITL_HOOKS="off", PATH=str(binary.parent)+":/usr/bin:/bin",
                    GIT_CONFIG_NOSYSTEM="1", **{CLIENTS[client]: people[role].actor["id"]})

    def direct(role, program, binary, *words):
        result = subprocess.run([program, *words], env=environment(role, binary), cwd=top, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=8)
        t.assertEqual(result.returncode, 0, f"reader failed on {words[0]} with exit {result.returncode}")
        return result.stdout

    def observe(role, *args, program=current, gaps=(), **options):
        def probe(room, cursor, seconds):
            return pair_inbox._available(program, cursor, seconds, env=environment(role, binaries[1]))
        with patch.object(pair_inbox, "installed", side_effect=probe):
            answer = commands.mailbox.__wrapped__(people[role], *args, **options)
        for text in (run.render(answer, full=True), run.render(answer, as_json=True)):
            for body in markers.values():
                t.assertNotIn(body, text)
        t.assertEqual(answer.data["gaps"], list(gaps))
        return answer.data

    for role in people:
        empty = observe(role)
        t.assertEqual(empty["recipient"]["role"], role)
        t.assertEqual((empty["dispatch"]["available"], empty["offers"]), (0, 0))
    t.assertEqual(native.head(), start)
    early = reviewer.leave(worker.root.name, "first", report)[0]
    t.assertEqual(observe("worker")["checkpoint"], 1)
    draft = lab.lab.draft()
    raw = canonical(lab.d.review(draft, deadline(lab.d.proposal(draft)["packet"])))
    batch = lab.d.release(raw, lab.lab.sign(raw))
    recipients = t.desk.manifest(batch)["recipients"]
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
    saved = worker.notes.folder / digest(report)
    saved.write_text("different bytes")
    unreadable = observe("worker", gaps=("note-unavailable",))
    t.assertEqual(ids(unreadable), [early])
    t.assertIsNone(unreadable["advice"][0]["text"])
    t.assertEqual(unreadable["dispatch"]["available"], 1)
    saved.write_bytes(report.read_bytes())
    lab.git("update-ref", LINE, lab.a)
    t.assertEqual(observe("reviewer")["dispatch"]["available"], 1)
    for i, role in enumerate(EDITORS):
        ref = deliveries[i]
        before = native.head()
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
        t.assertEqual(native.writes(before), ["DispatchReceipt", "DispatchReceipt"])
        t.assertIsNone(observe(role)["collection"])
    t.assertEqual(ids(observe("worker")), [early])
    with patch.object(pair_receive, "PAGE", 1):
        first = observe("worker", "handoff", id_="revision")
        t.assertTrue(first["after"])
        second = observe("worker", after=first["after"])
        t.assertEqual(ids(first)+ids(second), [early, later])
    for note in (early, later):
        worker.decide(note, "already-handled")
        worker.decide(note, "already-handled")
    for role in SUPPORT:
        note = worker.leave(people[role].root.name, "support", report)[0]
        t.assertFalse(ids(observe(role)))
        t.assertEqual(ids(observe(role, "stop", id_="end")), [note])
        people[role].decide(note, "decline")
    for revision in (lab.a, lab.both):
        worker.status("handoff", "labels", revision, lab.start, report)
        t.assertEqual(observe("reviewer")["round"]["review"]["state"], "unmatched")
        reviewer.status("reviewed", "labels", revision, lab.start, report)
        seen = observe("worker")["round"]
        t.assertEqual(seen["review"]["state"], "observed-match")
        t.assertEqual(seen["handoff"]["revision"], revision)
        t.assertEqual(seen["integration"]["state"], "outside")
    observe("worker", "stop", id_="end")
    worker.close()
    t.assertEqual(observe("reviewer")["round"]["partners"][0]["state"], "closed")
    observe("reviewer", "stop", id_="end")
    reviewer.close()
    # Count actual events, including any unexpected recipient or repeated effect.
    rows = list(native.work.events(after=start, limit=128))
    t.assertEqual(len(rows), native.head()-start)
    counts = Counter(row["event"]["kind"] for row in rows)
    t.assertEqual(counts, EXPECTED)
    t.assertEqual(Counter(row["event"]["data"]["delivery"] for row in rows
                          if row["event"]["kind"] == "DispatchReceipt"), Counter(deliveries*2))
    t.assertFalse(lab.calls)
    return dict(client=client, roles=list(people), recipients=expected, counts=dict(counts),
                previous=digest(old), candidate=digest(current), itl=[digest(p) for p in binaries])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=(*CLIENTS, "history", "burst"),
                        help="one client, fixed approval history, or twelve simultaneous collections and recovery")
    for name in ("previous", "user-itl", "protected-itl"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    if not os.getenv("TMPDIR") or not __debug__:
        parser.error("use a private TMPDIR and ordinary Python checks")
    with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"]) as scratch:
        folder = Path(scratch)
        binaries = []
        for name, source in (("user", args.user_itl), ("protected", args.protected_itl)):
            binary = folder / name / "itl"
            binary.parent.mkdir()
            shutil.copyfile(source, binary)
            binary.chmod(0o700)
            binaries.append(binary)
        env = dict(PATH=str(binaries[0].parent)+":/usr/bin:/bin", HOME=scratch, TMPDIR=scratch,
                   XDG_STATE_HOME=str(folder/"state"), XDG_CACHE_HOME=str(folder/"cache"),
                   ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")
        with patch.dict(os.environ, env, clear=True):
            if args.client in ("history", "burst"):
                result = history(folder, binaries, args.previous, args.client)
            else:
                t = Trial()
                try:
                    t.setUp()
                    result = exercise(t, args.client, binaries, args.previous)
                finally:
                    t.doCleanups()
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
