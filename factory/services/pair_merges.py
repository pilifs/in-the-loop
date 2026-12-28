"""Pull ordinary merge requests from handoff facts. Reading the mailbox never admits work."""
from collections import defaultdict
import json
import subprocess

from engine.python import itl_work as itl
from factory.base import pair_replay, pairing, person
from factory.base.problem import Problem
from factory.base.refs import LINE, full_sha, key
from factory.services import pair_evidence, pair_review
from factory.services.dispatch_installation import COMMAND
from factory.services.pairs import Pairs, address

MODE = "pairs/merge/mode"
CLEAR = "pairs/merge/clear/"
ATTEMPT = "pairs/merge/attempt/"


def require(condition, reason):
    if not condition:
        raise Problem(reason)


def watcher_pin(member, owner, generation):
    return key(["pair-merge/v2", member, owner, generation])


def configure(room, mode, name):
    require(person.at_terminal() and room.actor == itl.PERSON, "Only the operator at a terminal may change merge mode.")
    require(mode in ("review", "auto"), "Choose review or auto.")
    value = None
    checks = []
    require(mode == "auto" or not name, "Review mode applies to every watcher. Omit --watcher.")
    if mode == "auto":
        require(name, "Name the enrolled watcher with --watcher NAME.")
        member = pairing.member(room.work, pairing.word(name))
        require(member.role == "watcher", "Choose an active watcher seat.")
        owner, check = pairing.selected(room.work, address("owner", name))
        require(owner and room.work.value(owner)[0] == name, "The watcher session is no longer bound.")
        checks = [member.guard, check]
        value = watcher_pin(member.id, owner, check["check"]["generation"])
    current, gen = room.work.value(MODE)
    if current != value:
        room.work.apply(*checks, itl.put(MODE, value, gen))


def own_mode(room, member):
    require(member.role == "watcher", "Only the assigned watcher can process merge requests.")
    session = pairing.session(room.actor)
    owner, generation = room.work.value(address("owner", member.name))
    require(owner == session, "The watcher seat changed hands.")
    value, gen = room.work.value(MODE)
    return ("auto" if value == watcher_pin(member.id, session, generation) else "review"), gen


def clearance(room, reviewer, data, identity):
    """The reviewer explicitly cleared this handoff. Never infer that from 'reviewed'."""
    require(reviewer.role == "reviewer" and data["state"] == "reviewed",
            "Use --clear only with the reviewer's final reviewed report.")
    assigned = (row["event"] for row in room.work.events(kind="PairAssigned", team=reviewer.data["team"]))
    workers = [e for e in assigned if e["data"]["round"] == reviewer.data["round"] and e["data"]["role"] == "worker"]
    require(len(workers) == 1, "A clear review needs one worker in the same round.")
    worker, = workers
    member = worker["id"]
    active, guard = pairing.selected(room.work, pairing.active(worker["data"]["seat"]))
    require(active == member, "The worker has already left this round. Leave integration for review.")
    handoff = next(room.work.events(kind="PairHandoff", member=member, newest=True, limit=1), None)
    require(handoff and handoff["event"]["data"]["state"] == "handoff"
            and all(handoff["event"]["data"].get(k) == data[k] for k in ("phase", "base", "revision")),
            "Wait for the worker's exact phase, base and revision before clearing a review.")
    value, gen = room.work.value(MODE)
    return [guard, itl.check(name=MODE, generation=gen),
            itl.check(keys={"kind": "PairHandoff", "member": member}, after=handoff["seq"]),
            itl.put(CLEAR + identity, key([handoff["event"]["id"], value, gen]), 0)]


def _rounds(work):
    # Read only assignment identities, current bindings and the tail per active member.
    roster = {}
    for row in work.events(kind="PairAssigned"):
        e = pair_evidence.select(row, "PairAssigned")
        if e.role in pairing.EDITORS:
            roster[e.seat] = e
    people = list(roster.values())
    for pos in range(0, len(people), 40):
        batch = people[pos:pos + 40]
        questions = []
        for seat in batch:
            questions.extend([{"value": pairing.active(seat.seat)}, {"value": address("owner", seat.seat)},
                              {"value": address("moving", seat.seat)}, pair_review.latest("PairHandoff", member=seat.id)])
        rows = iter(work.ask(*questions)["answers"])
        for seat in batch:
            active, owner, move, reports = (next(rows) for _ in range(4))
            if active["value"] == seat.id:
                report = pair_evidence.select(reports["events"][0], "PairHandoff") if reports["events"] else None
                yield seat, report, owner["value"], move["value"]


def requests(room, member):
    """Level triggered. A new report replaces the earlier request and inclusion retires it."""
    mode, gen = own_mode(room, member)
    groups = defaultdict(list)
    for seat, report, owner, move in _rounds(room.work):
        groups[seat.team, seat.round].append((seat, report, owner, move))
    authority = pair_evidence.LocalAuthority(room.root)
    line = authority.ref(LINE)
    rows = []
    for (team, number), group in sorted(groups.items()):
        workers = [p for p in group if p[0].role == "worker"]
        reviewers = [p for p in group if p[0].role == "reviewer"]
        if len(workers) != 1 or not reviewers:
            continue
        worker, hand, _, _ = workers[0]
        if not hand or hand.state != "handoff" or not hand.revision or not hand.report:
            continue
        target = hand.phase, hand.base, hand.revision
        if not all(r and r.state == "reviewed" and r.report and (r.phase, r.base, r.revision) == target
                   for _, r, _, _ in reviewers):
            continue
        if line and (authority.ancestor(hand.revision, line) or pair_replay.resolve(authority, hand.revision, line)):
            continue
        review_ids = sorted(r.id for _, r, _, _ in reviewers)
        identity = key([hand.id, review_ids])
        reason = "Review requested. Inspect both reports and the writer preview."
        ready = False
        attempt = room.work.value(ATTEMPT + identity)[0]
        if attempt:
            reason = "Landing attempt recorded. Reconcile the writer receipt before manual integration."
        elif not line:
            reason = "The writer line could not be verified. Hold this landing."
        elif not hand.base or not authority.ancestor(hand.base, line) or not authority.ancestor(hand.base, hand.revision):
            reason = "The reviewed base is outside the current line or handoff. Check the range before integration."
        elif len(reviewers) != 1 or any(not owner or move or r.actor != owner for _, r, owner, move in group):
            reason = "The roster, ownership or workspace changed. Reconcile the assignments before landing."
        elif mode == "auto":
            pin = room.work.value(MODE)
            clear = room.work.value(CLEAR + review_ids[0])
            if pin[1] != gen or clear != (key([hand.id, *pin]), 1):
                reason = "No explicit clear review under this setting. Check the verdict before landing."
            else:
                try:
                    ordinary_paths(room.root, line, hand.revision)
                except pair_evidence.UNREADABLE:
                    reason = "The incoming paths are protected or unverified. The watcher must review this request."
                else:
                    ready = True
                    reason = ("Ready for a direct fast-forward." if authority.ancestor(line, hand.revision)
                              else "Ready to check a clean replay onto the current line.")
        rows.append(dict(id=identity, team=team, round=number, phase=hand.phase, base=hand.base, revision=hand.revision,
                         worker=worker.seat, handoff=hand.id, reviews=review_ids, ready=ready, reason=reason,
                         attempted=bool(attempt), line=line, reviewKey=key(["watcher-review", identity, line])))
    require(room.current()[0].id == member.id, "Watcher ownership changed. Leave the request for the new owner.")
    return dict(mode=mode, requests=rows)


def holds(root, row):
    result = subprocess.run([COMMAND, "holds", "--json"], cwd=root, stdin=subprocess.DEVNULL,
                            timeout=30, capture_output=True)
    require(result.returncode == 0, "The protected landing hold check failed.")
    records = json.loads(result.stdout)
    require(isinstance(records, list), "The protected landing hold answer was incomplete.")
    for hold in records:
        require(isinstance(hold, dict) and all(hold.get(k) for k in ("window", "round", "team", "batch")),
                "The landing hold list contains an incomplete record.")
        require(hold["team"] != row["team"]
                and hold.get("revision") != row["revision"], "A blanket landing hold applies.")


def new_record(git, child, path, modes):
    """Only ordinary new defect records. Never accept edits to earlier evidence or policy."""
    from factory.briefs import regression_record
    prefix = regression_record.FOLDER + "/"
    if not (modes == ["000000", "100644"] and path.startswith(prefix) and path.endswith(".json")):
        return False
    name = path[len(prefix):-5]
    if not regression_record.ID.fullmatch(name):
        return False
    raw = git("cat-file", "blob", child + ":" + path)
    return len(raw) <= 131072 and regression_record.valid(json.loads(raw), name)


def ordinary_paths(root, base, revision):
    """Check the producer graph, including reverted changes and both sides of merges."""
    from factory.rules.watcher_gates import Refusal
    from factory.services import watcher_gate_git, watcher_gate_paths
    authority = pair_evidence.LocalAuthority(root)

    def git(*words):
        return authority.call("--no-lazy-fetch", *words)

    chain = git("rev-list", "--parents", "--reverse", base + ".." + revision, "--")
    require(chain, "No introduced revision in the requested range.")
    for line in chain.decode("ascii").splitlines():
        child, *parents = line.split()
        require(len(parents) in (1, 2), "Unexpected commit topology. Leave integration to the watcher.")
        try:
            for parent in parents:
                for path, modes in watcher_gate_git.changes(git, parent, child).items():
                    require(not watcher_gate_paths.reason(path, [modes], ()) or new_record(git, child, path, modes),
                            "The reviewed range touches a protected path or mode. Manual review required.")
        except Refusal:
            raise Problem("Could not verify the changed paths. Leave integration to the watcher.") from None


def manual_choice(room, member, row):
    """The watcher's explicit choice is for this single review on this line only."""
    owner, generation = room.work.value(address("owner", member.name))
    require(owner == pairing.session(room.actor), "The watcher seat changed hands.")
    return key(["reviewed-landing/v1", member.id, owner, generation, row["id"], row["line"]])


def eligible(room, identity, revision, line, *, candidate=None):
    """Resolve both sides afresh, also at the writer fence. No authority from notification text."""
    me, _ = room.current()
    view = requests(room, me)
    row = next((item for item in view["requests"] if item["id"] == identity), None)
    require(row and row["line"] == line and row["revision"] == full_sha(revision)
            and len(row["reviews"]) == 1, "The request or integration line changed.")
    authority = pair_evidence.LocalAuthority(room.root)
    require(authority.ancestor(row["base"], line) and authority.ancestor(row["base"], revision),
            "The review does not cover a range based on the current line.")
    session = pairing.session(room.actor)
    claim = room.work.value(ATTEMPT + identity)
    manual = claim == (manual_choice(room, me, row), 1)
    if not manual:
        require(view["mode"] == "auto" and claim == (session, 1), "No matching automatic watcher attempt.")
        ordinary_paths(room.root, line, revision)
        if candidate:
            # A concurrent rename can put a replayed edit under a different policy.
            ordinary_paths(room.root, line, candidate)
    holds(room.root, row)
    from factory.rules import pairs, pair_updates
    hand = room.work.show(row["handoff"])
    review = room.work.show(row["reviews"][0])
    for report in (hand, review):
        require(room.notes.read(report["event"]["data"], "report"), "A report is missing or has changed.")
    seat = pair_evidence.select(room.work.show(hand["event"]["data"]["member"]), "PairAssigned")
    cut, writer, _, _ = pair_review.scoped(room, seat, hand=pair_evidence.select(hand, "PairHandoff"))
    current, = pairs.evaluate(pair_updates.prepare(cut), writer, 0)["rounds"]
    require(not current["problems"] and not current["baseReplaced"] and writer.line == line and not writer.paused
            and not writer.problem and current["review"]["state"] == "observed-match"
            and {p["progress"]["id"] for p in current["seats"] if p["role"] in pairing.EDITORS}
            == {row["handoff"], *row["reviews"]}, "The current pair reports do not establish a matching range.")
    status = room.work.ask({"status": {}})["answers"][0]
    require(not status["paused"] and room.work.value("dispatch/stopped")[0] is None,
            "Dispatch or the journal is stopped. Leave this merge for review.")
    if manual:
        require(manual_choice(room, room.current()[0], row) == claim[0], "Review owner changed.")
        return
    mode = room.work.value(MODE)
    require(own_mode(room, room.current()[0]) == ("auto", mode[1])
            and room.work.value(CLEAR + row["reviews"][0]) == (key([row["handoff"], *mode]), 1),
            "The explicit review or automatic setting has changed.")


def fence(root, identity, revision, line, *, candidate=None):
    try:
        eligible(Pairs(root), identity, revision, line, candidate=candidate)
    except Problem as exc:
        return str(exc) or "Merge request checks failed."
    except pair_evidence.UNREADABLE:
        return "Merge evidence is incomplete. The watcher must review this request."


def process(room, land, *, reviewed=None):
    """One attempt per pull. Stop on an uncertain outcome even if the caller lost the reply."""
    me, guards = room.current()
    view = requests(room, me)
    for row in view["requests"]:
        if reviewed is not None and row["reviewKey"] != reviewed:
            continue
        if reviewed is None and not row["ready"]:
            continue
        require(not row["attempted"], "This request already has an attempt. Reconcile its receipt first.")
        mode, gen = own_mode(room, me)
        require(reviewed or mode == "auto", "The watcher is now in review mode.")
        claim = manual_choice(room, me, row) if reviewed else pairing.session(room.actor)
        room.work.apply(*guards, itl.check(name=MODE, generation=gen),
                        itl.put(ATTEMPT + row["id"], claim, 0))
        return land(row["revision"], "--pair-request", row["id"], slow=True)
    require(reviewed is None, "No current matching request. Check the watcher mailbox for changed reports.")
    return None


def messages(view):
    lines = []
    for row in view["requests"]:
        lines.append(f"Merge · {row['team']}/{row['round']} · {row['revision']} · {row['reason']}")
        if not row["attempted"]:
            lines.append(f"  Review request {row['reviewKey']} · base {row['base']} · line {row['line']}")
    return lines
