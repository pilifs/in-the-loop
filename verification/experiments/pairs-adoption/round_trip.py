"""Check two reviews, a disposable writer admission and interrupted returns to its line."""
from collections import Counter
import os
from pathlib import Path
import shutil
from unittest.mock import patch

from engine.python import itl_work as itl
from factory import run
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import LINE, key
from factory.commands import changes, pairs as commands
from factory.landing.commit_writer import Authority
from factory.rules.pair_dispatch import ROUTES, canonical, digest
from factory.services import dispatch_lab, pair_moves, pairs
from factory.services.pair_moves import ready
from factory.test_pair_mailbox import CASES
from factory.test_pair_receive import ids
import check_cut
import reader_pins


def initialize(t):
    """Replace the fresh landing fixture's single synthetic ref with the disposable writer's first line."""
    lab = t.lab
    writer = Authority(t.root)
    assert lab.d.verifier.rehearsal and t.root.parent.parent == Path(os.environ["TMPDIR"])
    assert t.root == lab.lab.packet.parent / "git" and writer.directory.parent == t.root / ".git"
    assert os.environ["ITL_LANDING_RELAY"] == "off" and not writer.directory.exists()
    # Give the writer a real source tree. Keep the trial signer's two declarations and
    # the skill alias, so the installed comparison can check every file against Git.
    for name in sorted(reader_pins.SOURCES):
        source, target = reader_pins.ROOT / name, t.root / name
        if target.exists():
            t.assertEqual(target.read_bytes(), source.read_bytes())
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target, follow_symlinks=False)
    lab.git("add", "-f", "--", *sorted(reader_pins.SOURCES))
    lab.tree = lab.git("write-tree")
    lab.a = lab.commit("Disposable procedure", lab.a)
    lab.git("update-ref", "HEAD", lab.a)
    lab.git("update-ref", "-d", LINE, lab.start)
    writer.initialize(lab.a, repository="pairs-rehearsal")
    return writer


def reader(top, binary):
    """Start future ITL calls in the same disposable journal with the other executable."""
    with patch.dict(os.environ, PATH=str(binary.parent)+":/usr/bin:/bin"):
        return dispatch_lab.trial_work(top)


def fixed_cut(t, people, assignments, deliveries, batch, binaries, start, early, later, stage, *,
              handoff=None, review=None, revision=None, replacement=None, deferred=None, late=None):
    """Fix the complete trial roster from its enrollment inputs, including the original lab seats."""
    top = t.root.parent
    files = dict(user=binaries[0], protected=binaries[1], dispatch=top / ("previous" if replacement else "dispatch"))
    roster = []

    def seat(member, role, actor, *, progress=None, boundary=None):
        roster.append(dict(assignment=member, role=role, owner=pairing.session(actor).split("/")[-1],
                           generation=1, moving=None, progress=progress, boundary=boundary))

    for name, actor in t.lab.who.items():
        member = key(["assignment", name, name.split("-")[0], "album"])
        role = "actions" if name == dispatch_lab.ADVISOR else "worker" if name.endswith("-W") else "reviewer"
        seat(member, role, actor)
    for name, (role, team, phase) in CASES["people"].items():
        if name != dispatch_lab.ADVISOR:
            seat(key(["assignment", name, team, phase]), role, t.rooms[name].actor)

    worker = assignments["worker"]
    advisor = assignments["advisor"]
    initial = stage == "open"
    points = dict.fromkeys(assignments, "end")
    if initial:
        points = {"worker": "edit"}
    elif stage in ("deferred", "returned"):
        points.update(worker="revision", reviewer=None, advisor="pause" if stage == "deferred" else "back")
    elif stage == "uncovered":
        points.update(worker="updated", reviewer=None)
    for role, member in assignments.items():
        if stage == "one-closed" and role == "worker":
            continue
        boundary = key(["boundary", member, points[role]]) if points.get(role) else None
        progress = {"worker": handoff, "reviewer": review}.get(role)
        seat(member, role, people[role].actor, progress=progress, boundary=boundary)
    notes = []
    if initial:
        notes = [dict(advice=early, assignment=worker, earliest="checkpoint", boundary=key(["boundary", worker, "edit"])),
                 dict(advice=later, assignment=worker, earliest="checkpoint", boundary=None)]
    if deferred:
        release = key(["boundary", advisor, "back"]) if stage == "returned" else None
        notes.append(dict(advice=key(["defer", deferred]), assignment=advisor, earliest="stop", boundary=release))
    if late:
        notes.append(dict(advice=late, assignment=advisor, earliest="stop", boundary=None))
    signed = []
    for role, ref in zip(("worker", "reviewer"), deliveries, strict=True):
        actor = people[role].actor
        signed.append(dict(delivery=ref, batch=batch, owner=pairing.session(actor).split("/")[-1],
                           route=ROUTES[actor["client"]], state="pending" if initial else "completed",
                           receipts=[] if initial else ["read", "acknowledged"]))
    last = None if initial else key(["receipt", deliveries[-1], "acknowledged"])
    stop = t.work.ask({"status": {}})
    env = dict(PATH=str(binaries[0].parent)+":/usr/bin:/bin", HOME=str(top), TMPDIR=str(top),
               XDG_STATE_HOME=str(top / "state"), ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")
    with patch.dict(os.environ, env), patch.object(commands, "ROOT", t.root):
        desk = commands.desk()
    t.assertEqual(desk.code, 0)
    current, = [row for row in desk.data["rounds"] if row["team"] == "Check"]
    coverage = current["review"]["state"]
    inclusion = current["integration"]["state"]
    expected = {"uncovered": ("unmatched", "outside"), "one-closed": ("unknown", "accepted")}
    t.assertEqual((coverage, inclusion), expected.get(stage, ("no-current-handoff", "unreported")))
    t.assertEqual(current["integration"]["incoming"], revision or "")
    desk_path = top / (stage + "-desk.json")
    desk_raw = (run.render(desk, as_json=True) + "\n").encode()
    desk_path.write_bytes(desk_raw)
    desk_path.chmod(0o600)
    raw = canonical(dict(head=stop["head"], seq=stop["seq"], after=start, lastReceipt=last,
                         artifacts={name: digest(path.read_bytes()) for name, path in files.items()},
                         deliveries=signed, holds=[], peers=dict(assignments=roster, advice=notes),
                         deskSha256=digest(desk_raw)))
    path = top / (stage + ".json")
    path.write_bytes(raw)
    path.chmod(0o600)
    plan = check_cut.expected(path, digest(raw), desk_path)
    env["PATH"] = str(binaries[1].parent)+":/usr/bin:/bin"
    with patch.dict(os.environ, env):
        result = check_cut.observe(plan, t.root, files, env)
        if replacement:
            t.assertTrue(initial and result["matched"] and result["deskMatches"], result)
            before = check_cut.report(plan, digest(raw), result)
            outgoing = digest(check_cut.render(before).encode())
            pin, recovery = replacement
            incoming = check_cut.incoming(plan, pin, outgoing, recovery)
            files["dispatch"] = top / "dispatch"
            result = check_cut.report(incoming, digest(raw), check_cut.observe(incoming, t.root, files, env))
            t.assertTrue(result["outgoingMatches"])
    t.assertTrue(result["matched"] and result["deskMatches"], result)
    t.assertEqual(result["peers"]["ownerDifferences"], dict(active=0, closedEditors=0, unboundDeliveries=0))
    t.assertEqual(stop, t.work.ask({"status": {}}))
    return dict(assignments=result["peers"]["assignments"]["observed"], advice=result["peers"]["advice"]["observed"],
                receipts=result["receipts"]["observed"], review=coverage, inclusion=inclusion,
                outgoingMatches=result.get("outgoingMatches"))


def replaced_owner(t, worker, binary, availability):
    """Reproduce the known same-round draft refusal after the completed trial, on a separate invented assignment."""
    lab = t.lab
    name = worker.root.name
    other = reader(t.root.parent, binary)
    start = t.head()
    assignment = worker.join(name, "worker", "Check", "colors")
    expected = []
    for title, state in (("Leaf colors", "read"), ("Leaf shapes", "pending")):
        lab.lab.packet.write_bytes(canonical(dict(seats=[name], message=title, everybody="One label.",
                                                  sections=[dict(members=[name], text="Choose a leaf.")])))
        draft = lab.lab.draft()
        raw = canonical(lab.d.review(draft, int(lab.d.clock()) + 1800))
        batch = lab.d.release(raw, lab.lab.sign(raw))
        recipient, = lab.desk.manifest(batch)["recipients"]
        delivery = recipient["delivery"]
        if state == "read":
            lab.desk.read(delivery, worker.actor)  # Lose the reply before acknowledgment.
        t.assertEqual(lab.desk.ticket(delivery, worker.actor).state, state)
        expected.append(dict(delivery=delivery, batch=batch, owner=pairing.session(worker.actor).split("/")[-1],
                             route=ROUTES[worker.actor["client"]], state=state, receipts=["read"] if state == "read" else []))
    t.assertEqual([(item["identity"], item["state"]) for item in availability(worker.actor)["items"]],
                  [(expected[1]["delivery"], "unread"), (expected[0]["delivery"], "read")])
    worker.check("stop", "pause")
    actor = itl.agent(worker.actor["client"], "fictional-replacement")
    new = pairs.Pairs(worker.root, work=other, actor=actor)
    t.assertEqual(new.join(name, "worker", "Check", "colors", replace=assignment), assignment)
    new.status("working", "colors")

    def inspect(active, closed):
        stop = t.work.ask({"status": {}})
        plan = dict(head=stop["head"], seq=stop["seq"], after=start, peers={})
        left, right = [check_cut.observation(check_cut.FixedReader(work, plan), plan) for work in (t.work, other)]
        t.assertEqual(left, right)
        t.assertEqual(left["deliveries"], expected)
        t.assertEqual(left["lastReceipt"], key(["receipt", expected[0]["delivery"], "read"]))
        members = [dict(assignment=assignment)] if active else []
        report = check_cut.owner_report(dict(deliveries=expected, peers=dict(assignments=members)), left["peers"]["owners"])
        counts = report["ownerDifferences"]
        t.assertEqual(counts, dict(active=active, closedEditors=closed, unboundDeliveries=2))
        t.assertEqual(report["ownerRows"], dict(assignments=[0] if active else [], deliveries=[0, 1]))
        for row in expected:
            for owner in (actor, worker.actor):
                with t.assertRaises(Problem):
                    lab.desk.ticket(row["delivery"], owner)
        t.assertTrue(availability(actor)["empty"])
        t.assertEqual(stop, t.work.ask({"status": {}}))
        return counts

    with t.assertRaisesRegex(Problem, "assignment, owner or workspace changed"):
        lab.lab.draft()
    observations = [inspect(1, 0)]
    new.check("stop", "end")
    new.close()
    with t.assertRaisesRegex(Problem, "no active assignment or confirmed close"):
        lab.lab.draft()
    observations.append(inspect(0, 1))
    new.join(name, "worker", "Check", "next")
    t.assertEqual(lab.d.proposal(lab.lab.draft())["recipients"][0]["owner"], pairing.session(actor).split("/")[-1])
    observations.append(inspect(0, 0))
    receipt, = t.work.events(kind="DispatchReceipt", after=start)
    t.assertEqual(receipt["event"]["data"], dict(delivery=expected[0]["delivery"], result="read"))
    return observations


def deferred_return(t, people, observe, check_cutover, report, decisions, binary):
    """The trial authorizes one advisor return. Lose the deferral reply and then the offer reply."""
    advisor, worker = people["advisor"], people["worker"]
    note = worker.leave(advisor.root.name, "support", report)[0]
    t.assertFalse(ids(observe("advisor")))
    t.assertEqual(ids(observe("advisor", "stop", id_="pause")), [note])
    reason = report.with_name("reason")
    reason.write_text("Check the labels on return.")
    apply = advisor.work.apply

    def lose_reply(*args, **kwargs):
        apply(*args, **kwargs)
        raise itl.Unrecorded("lost deferral reply")

    def defer(room):
        return commands.decide.__wrapped__(room, note, "defer", until="stop", reason=reason)

    with patch.object(advisor.work, "apply", side_effect=lose_reply), t.assertRaises(itl.Unrecorded):
        defer(advisor)
    before = t.head()
    cold = pairs.Pairs(advisor.root, work=reader(t.root.parent, binary), actor=advisor.actor)
    receipt = defer(cold)
    successor = key(["defer", note])
    t.assertEqual(receipt.data, dict(advice=note, decision="defer", successor=successor, earliest="stop"))
    t.assertIn(successor, run.render(receipt))
    t.assertNotIn(reason.read_text(), run.render(receipt, as_json=True))
    t.assertFalse(ids(observe("advisor", room=cold)))
    with t.assertRaisesRegex(Problem, "outstanding advice"):
        cold.close()
    check_cutover("deferred", deferred=note)
    t.assertEqual(t.head(), before)

    def interrupt(*args, **kwargs):
        cold.release(*args, **kwargs)
        raise itl.Unrecorded("lost offer reply")

    with patch.object(advisor, "release", side_effect=interrupt):
        lost = observe("advisor", "start", id_="back", gaps=("retry-boundary",))
    t.assertFalse(ids(lost))
    late = worker.leave(advisor.root.name, "after", report)[0]
    before = t.head()
    returned = observe("advisor", "start", id_="back", room=cold)
    t.assertEqual((returned["boundary"]["cutoff"], ids(returned)), (lost["boundary"]["cutoff"], [successor]))
    t.assertEqual(returned["advice"][0]["text"], report.read_text())
    with t.assertRaisesRegex(Problem, "outstanding stop"):
        observe("advisor", "start", id_="again", room=cold)
    check_cutover("returned", deferred=note, late=late)
    t.assertEqual(t.head(), before)
    cold.decide(successor, "already-handled")
    t.assertEqual(ids(observe("advisor", "stop", id_="end", room=cold)), [late])
    cold.decide(late, "decline")
    before = t.head()
    t.assertEqual(defer(cold).data, receipt.data)
    t.assertFalse(ids(observe("advisor", room=cold)))
    t.assertEqual(t.head(), before)
    decisions.update({note: ("advisor", "defer"), successor: ("advisor", "already-handled"),
                      late: ("advisor", "decline")})


def reviewed(t, writer, worker, reviewer, observe, report, check_cutover):
    """Check a changed file on two successive commits outside the disposable writer's line."""
    lab = t.lab
    first, final, review = None, lab.start, None
    for label in ("oak", "pine"):
        blob = writer.call("hash-object", "-w", "--stdin", data=(label+"\n").encode()).decode().strip()
        lab.tree = writer.call("mktree", data=f"100644 blob {blob}\tlabel\n".encode()).decode().strip()
        final = lab.commit("Identify "+label, final)
        if first:
            t.assertFalse(observe("worker", "handoff", id_="updated")["offers"])
        else:
            first = final
        report.write_text(f"Worker checked {label} at {final}.")
        handoff = worker.status("handoff", "labels", final, lab.start, report)
        waiting = observe("reviewer")["round"]
        t.assertEqual(waiting["review"]["state"], "unmatched")
        t.assertEqual(waiting["handoff"]["revision"], final)
        if final != first:
            check_cutover("uncovered", handoff=handoff, review=review, revision=final)
        t.assertEqual(writer.call("show", final+":label").decode().strip(), label)
        report.write_text(f"Reviewer read {label} at {final}.")
        review = reviewer.status("reviewed", "labels", final, lab.start, report)
        seen = observe("worker")["round"]
        t.assertEqual(seen["review"]["state"], "observed-match")
        t.assertEqual(seen["handoff"]["revision"], final)
        t.assertEqual(seen["integration"]["state"], "outside")
    return first, final, review


def merge(t, writer, final):
    """The admission and its ledger are real. The integrity evaluation and follow-up consumers are stand-ins."""
    lab = t.lab
    entries = writer.call("ls-tree", lab.a) + writer.call("ls-tree", final)
    lab.tree = writer.call("mktree", data=entries).decode().strip()
    merged = lab.commit("Merge the reviewed labels", lab.a, final)
    request = writer.request("land-candidate/"+final, lab.a, merged)

    def evaluate(attempt, satisfied):
        t.assertFalse(satisfied)
        t.assertEqual(attempt["parents"], [lab.a, final])
        t.assertEqual(writer.call("show", merged+":label"), b"pine\n")
        return dict(checkedBase=lab.a, candidate=merged, integrity=dict(status="passed", errors=0))

    receipt = writer.admit(request["attempt"], evaluate)
    t.assertEqual(receipt["state"], "accepted")
    t.assertEqual(writer.ref(LINE), merged)
    t.assertTrue(writer.ancestor(final, merged))
    with writer.ledger() as ledger:
        t.assertEqual(writer.reconcile(ledger)["cursor"], receipt["descriptor"])
        t.assertFalse(ledger.lookup(commit=final, deliveries=True))
        pending = ledger.lookup(commit=merged, deliveries=True)
        t.assertEqual(sorted((p["consumer"], p["state"]) for p in pending),
                      [("notify", "pending"), ("private-transfer", "pending"), ("projections", "pending")])
    with patch.object(changes, "ROOT", t.root):
        incoming, admitted = (changes.show(rev).data for rev in (final, merged))
    t.assertTrue(incoming["on"]["the line"] and admitted["on"]["the line"])
    t.assertEqual(incoming["followUp"], [])
    t.assertEqual(admitted["followUp"], pending)
    return merged, pending


def return_to_line(t, writer, people, assignments, observe, report, binary, check_cutover):
    """Exercise ordinary finish with simulated jj snapshots. Lose one move reply and one close reply."""
    worker, reviewer = people["worker"], people["reviewer"]
    lab = t.lab
    snapshots, moves = {}, []

    def jj(root, action, expression, **options):
        t.assertEqual(action, "new")
        t.assertEqual(expression, f"{merged} & descendants(roots(::(@ & {snapshots[root].revision})))")
        t.assertNotIn(root, moves)
        moves.append(root)
        snapshots[root] = pair_moves.Snapshot(lab.commit("Idle", merged), "idle", merged, False)
        if root == worker.root:
            raise OSError("lost workspace reply")

    def scope(root, base, rev):
        t.assertIn(root, (worker.root, reviewer.root))
        t.assertTrue(writer.ancestor(base, rev))

    def finish(role, *, apply=False, rev=None, room=None):
        answer = commands.finish.__wrapped__(room or people[role], assignments[role], rev or final, apply=apply)
        t.assertEqual(answer.code, 3 if answer.data["state"] == "stopped" else 0)
        return answer.data

    t.enterContext(patch.object(pair_moves, "verify_scope", side_effect=scope))
    first, final, review = reviewed(t, writer, worker, reviewer, observe, report, check_cutover)
    for role in ("worker", "reviewer"):
        t.assertFalse(observe(role, "stop", id_="end")["offers"])
    before = t.head()
    t.assertIn("inclusion", finish("worker")["message"])
    merged, pending = merge(t, writer, final)
    t.assertEqual(finish("worker")["pending"], len(pending))
    t.assertEqual(finish("reviewer", rev=first)["state"], "stopped")
    t.assertEqual(t.head(), before)
    with writer.ledger() as ledger:
        for item in pending:
            lease = ledger.claim(item["consumer"], event=item["event"])
            t.assertTrue(ledger.settle(lease, "done", {"fixture": True}))
        t.assertEqual(writer.reconcile(ledger)["indexed"], 0)

    for room, parent in ((worker, final), (reviewer, lab.a)):
        snapshots[room.root] = pair_moves.Snapshot(lab.commit("Before sync", parent), "before", parent, False)
    t.enterContext(patch.object(pair_moves, "available", side_effect=lambda root, name: t.assertEqual(root.name, name)))
    t.enterContext(patch.object(pair_moves, "line", side_effect=lambda root: writer.ref(LINE)))
    t.enterContext(patch.object(pair_moves.landing, "is_ancestor", side_effect=lambda root, a, b: writer.ancestor(a, b)))
    t.enterContext(patch.object(pair_moves, "inspect", side_effect=lambda root, **kw: snapshots[root]))
    t.enterContext(patch.object(pair_moves, "ready", ready))
    t.enterContext(patch.object(pair_moves, "jj", side_effect=jj))
    draft = worker.root / "uncommitted"
    draft.write_text("Keep this change.")
    t.assertIn("uncommitted edits", finish("worker")["message"])
    t.assertEqual(draft.read_text(), "Keep this change.")
    draft.unlink()
    for role in ("worker", "reviewer"):
        view = finish(role)
        t.assertEqual((view["state"], view["inclusion"], view["pending"]), ("ready", "accepted", 0), view["message"])
        t.assertEqual(view["followUpCommits"], [final, merged])
    t.assertEqual(t.head(), before)
    lost = finish("worker", apply=True)
    t.assertEqual((lost["state"], lost["workspace"]), ("stopped", "unconfirmed"))
    cold = pairs.Pairs(worker.root, work=reader(t.root.parent, binary), actor=worker.actor)
    close = cold.close

    def interrupted(**options):
        close(**options)
        raise itl.Unrecorded("lost close reply")

    with patch.object(cold, "close", side_effect=interrupted):
        resumed = finish("worker", room=cold, apply=True)
    t.assertTrue(resumed["reconciled"])
    t.assertEqual(resumed["state"], "already-closed")
    t.assertEqual(observe("reviewer")["round"]["partners"][0]["state"], "closed")
    check_cutover("one-closed", review=review, revision=final)
    t.assertEqual(finish("reviewer", apply=True)["state"], "closed")
    before = t.head()
    for role in ("worker", "reviewer"):
        t.assertEqual(finish(role, apply=True)["state"], "already-closed")
        t.assertEqual(finish(role, rev=first)["state"], "stopped")
    t.assertEqual(t.head(), before)
    t.assertEqual(moves, [worker.root, reviewer.root])
    return (first, final), merged


def verify_returns(rows, people, assignments, base, revisions, merged):
    """The counts alone cannot detect exchanged owners, earlier revisions or checks of another move."""
    records = [r["event"] for r in rows]
    for kind in ("PairHandoff", "PairMove", "PairMoveChecked"):
        expected = 3 if kind == "PairHandoff" else 1
        assert Counter(e["data"]["member"] for e in records if e["kind"] == kind) == {
            assignments[role]: expected for role in ("worker", "reviewer")}
    handoffs = [e["data"]["state"] for e in records if e["kind"] == "PairHandoff"]
    assert handoffs == ["handoff", "reviewed"] * 2 + ["closed", "closed"]
    for role, state in (("worker", "handoff"), ("reviewer", "reviewed")):
        member = assignments[role]
        events = [e for e in records if e["kind"] in ("PairHandoff", "PairMove", "PairMoveChecked")
                  and e["data"]["member"] == member]
        assert all(e["actor"] == people[role].actor for e in events)
        first, final, move, checked, close = events
        for report, revision in zip((first, final), revisions, strict=True):
            data = report["data"]
            assert (data["state"], data["base"], data["revision"]) == (state, base, revision)
        assert move["data"]["target"] == merged and move["inputs"] == [member]
        assert checked["inputs"] == [move["id"]] and checked["data"]["result"] == "moved"
        assert close["data"]["state"] == "closed" and close["inputs"] == [member]


def verify_obligations(rows, people, assignments, deliveries, decisions):
    """Check each signed receipt and each advice disposition against the expected owner."""
    signed, peer = [], []
    for row in rows:
        event = row["event"]
        data = event["data"]
        if event["kind"] == "DispatchReceipt":
            assert event["inputs"] == [data["delivery"]]
            signed.append((data["delivery"], event["actor"], data["result"]))
        if event["kind"] == "PairOffer":
            peer.append((data["advice"], event["actor"], data["member"], "offered"))
        if event["kind"] == "PairDecision":
            assert event["inputs"] == ["offer-"+data["advice"]]
            peer.append((data["advice"], event["actor"], data["recipient"], data["decision"]))
    assert signed == [(identity, people[role].actor, outcome) for role, identity in deliveries.items()
                      for outcome in ("read", "acknowledged")]
    assert len(peer) == 2*len(decisions)
    for note, (role, decision) in decisions.items():
        assert [item for item in peer if item[0] == note] == [
            (note, people[role].actor, assignments[role], outcome) for outcome in ("offered", decision)]
