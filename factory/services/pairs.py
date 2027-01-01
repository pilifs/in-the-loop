"""Recipient-pulled advice. The shared work journal owns all routing and decisions."""
from __future__ import annotations

from collections import defaultdict
import hashlib
import os
from pathlib import Path
import uuid

from engine.python import itl_work as itl
from factory.base import pairing as seats, person
from factory.base.problem import Problem
from factory.base.refs import full_sha, key

POINTS = {"checkpoint": 1, "handoff": 2, "stop": 3, "start": 3}
DECISIONS = ("adopt", "adapt", "already-handled", "stale", "duplicate", "decline", "defer")
MAX_NOTE = 32768


def earliest(sender, recipient, requested=None):
    same = all(sender.data[k] == recipient.data[k] for k in ("team", "round"))
    editors = {sender.role, recipient.role} <= set(seats.EDITORS)
    direct = same and editors  # Two reviewers of one round also hand over to each other.
    minimum = "checkpoint" if direct else "handoff" if editors else "stop"
    choice = requested or ("checkpoint" if direct else "stop")
    if choice not in ("checkpoint", "handoff", "stop") or POINTS[choice] < POINTS[minimum]:
        raise Problem(f"earliest permitted delivery is {minimum}")
    return choice


def address(stage, member):
    return f"pairs/{stage}/{member}"


def slot(data):
    return address("topic", key([data[k] for k in ("sender", "recipient", "topic")]))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Notes:
    """Only a reference and a digest go in the permanent journal."""
    def __init__(self, common):
        home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        self.folder = home / "in-the-loop/pairs" / key(str(common.resolve()))

    def keep(self, path, field):
        with Path(path).open("rb") as src:
            raw = src.read(MAX_NOTE + 1)
        if not raw.strip() or len(raw) > MAX_NOTE:
            raise Problem(f"give a nonempty UTF-8 note up to {MAX_NOTE} bytes")
        raw.decode("utf-8")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        identity = digest(raw)
        file = self.folder / identity
        if file.is_symlink():
            raise Problem("the existing private note is a link")
        # The name is the content's digest, so a file that differs is damaged, such as by a crash. Write it whole again.
        if not file.is_file() or file.read_bytes() != raw:
            part = self.folder / f".{identity}.{uuid.uuid4().hex}"
            try:
                with part.open("xb") as out:
                    out.write(raw)
                    out.flush()
                    os.fsync(out.fileno())
                part.replace(file)
            finally:
                part.unlink(missing_ok=True)
        return {field: {"in": "pairs", "id": identity}, "digest": identity}

    def read(self, data, field):
        ref = data[field]
        identity = data["digest"]
        path = self.folder / identity
        if ref != {"in": "pairs", "id": identity} or path.is_symlink():
            raise Problem("unrecognized private note reference")
        try:
            raw = path.read_bytes()
        except OSError:
            return None
        if len(raw) > MAX_NOTE or digest(raw) != identity:
            return None
        return "".join(c if c.isprintable() or c == "\n" else " " for c in raw.decode("utf-8"))


class Pairs:
    def __init__(self, root, *, work=None, actor=None):
        self.root = root.resolve()
        self.common = seats.common_dir(root)
        self.notes = Notes(self.common)
        self.actor = actor or person.actor()
        self.work = work or itl.Work(root, by=self.actor)

    def current(self, *, moving=False):
        name = self.work.value(seats.session(self.actor))[0]
        if not name:
            raise Problem("join your assigned role first with pairs join")
        return seats.validate(self.root, self.work, name, self.actor, moving=moving)

    def record(self, kind, identity, data, inputs=(), consumer=None):
        return itl.record(identity, kind, 1, "pairs/" + identity, data, actor=self.actor, inputs=inputs,
                          consumers=[consumer] if consumer else None)

    def join(self, name, role, team, round_, replace=None, *, campaign=None):
        """CAMPAIGN names the one that reserved this participant. Only a rehearsal journal has any."""
        from factory.services import pair_moves
        if campaign and (replace or not isinstance(self.work, seats.ReservationJournal)):
            raise Problem("no campaign rounds here, or not for a replaced session")
        if role not in seats.ROLES:
            raise Problem("role must be " + ", ".join(seats.ROLES))
        name, team, round_ = map(seats.word, (name, team, round_))
        data = dict(seat=name, team=team, round=round_, role=role)
        session = seats.session(self.actor)
        workspace = seats.location(self.root) if role in seats.EDITORS else None
        if workspace:
            data.update(workspace=workspace, folder=key(str(self.root)))
        terms = self.work.campaign_round(self.root, self.actor, campaign, data) if campaign else None
        with seats.lock(self.common, workspace or "desk-" + name):
            active, owner = seats.active(name), address("owner", name)
            home = address("home", name)
            keys = [active, owner, session, home]
            if workspace:
                keys.append(address("workspace", workspace))
            rows = seats.values(self.work, *keys)
            current, previous, who, folder = (row["value"] for row in rows[:4])
            if who and who != name:
                raise Problem(f"this session already belongs to {who}")
            if workspace and folder and folder != data["folder"]:
                raise Problem("return to this agent's registered workspace")
            if workspace and rows[4]["value"] not in (None, name):
                raise Problem("workspace already belongs to another agent")
            identity = key(["assignment", name, team, round_])
            if current:
                if current != identity or seats.event(self.work, identity, "PairAssigned")["data"] != data:
                    raise Problem("close the previous assignment before changing domains")
                if previous == session:
                    return identity
                if replace != current:
                    raise Problem("active owner differs, confirm the stopped session before using --replace ASSIGNMENT")
            elif self.work.show(identity):
                raise Problem("that round is closed, give the new assignment a fresh round")
            elif workspace:
                pair_moves.ready(self.root, workspace, terms or pair_moves.home(self, name))
            if not current and replace:
                raise Problem("no current assignment to resume")
            wanted = [identity, session, name, data.get("folder", folder)]  # A read-only round keeps the home folder.
            if workspace:
                wanted.append(name)
            writes = [itl.put(r["name"], value, r["generation"]) for r, value in zip(rows, wanted)]
            checks, bound = terms.settle(identity) if terms else ([], [])
            if not terms and isinstance(self.work, seats.ReservationJournal):
                place = dict(workspace=workspace, folder=data["folder"]) if workspace else {}
                checks = self.work.ordinary_checks(seat=name, team=team, owner=session.split("/")[-1], **place)
            options = {}
            if role in seats.EDITORS and isinstance(self.work, seats.ReservationJournal):
                if gate := getattr(self.work, "intake_gate", None):
                    cut, start = gate.join(self.actor, data, campaign)
                    options["expect"] = cut
                    bound.append(start)
            if role != "watcher":
                seats.enroll_guard(self.common, self.root, session, workspace)
            self.work.apply(*checks, self.record("PairAssigned", identity, data), *bound, *writes, **options)
            return identity

    def progress(self, member):
        return next((r["event"]["data"] for r in self.work.events(
            kind="PairHandoff", member=member, newest=True, limit=1)), {})

    def stopped(self, member):
        """When MEMBER declared the stop that it hasn't come back from, in milliseconds."""
        last = next(self.work.events(kind="PairBoundary", member=member, newest=True, limit=1), None)
        if last and last["event"]["data"]["point"] == "stop" and not any(
                row["event"]["data"]["state"] in ("working", "testing")
                for row in self.work.events(kind="PairHandoff", member=member, after=last["seq"])):
            return last["recorded"]["at"]

    def begin(self):
        """The first sync of a round shows the others that its owner is at work."""
        me, guards = self.current()
        if not self.progress(me.id):
            data = dict(member=me.id, state="working", phase=me.data["round"])
            try:
                self.work.apply(*guards, itl.check(keys={"kind": "PairHandoff", "member": me.id}, after=0),
                                self.record("PairHandoff", key(["begun", me.id]), data, [me.id]))
            except itl.Refused as error:
                if error.reason != "newerEvent":  # Its own report came in between and says more.
                    raise

    def status(self, state, phase, revision=None, base=None, report=None, *, clear=False):
        me, guards = self.current()
        if state not in ("working", "waiting", "testing", "blocked", "incomplete", "reviewed", "handoff"):
            raise Problem("unknown state, see pairs status --help")
        if state in ("reviewed", "handoff"):
            expected = "reviewer" if state == "reviewed" else "worker"
            if me.role != expected or not (revision and base and report):
                raise Problem(f"{state} needs the {expected}, exact --base and --rev and a --report")
            from factory.services.pair_moves import verify_scope
            verify_scope(self.root, full_sha(base), full_sha(revision))
        if revision and isinstance(self.work, seats.ReservationJournal):
            from factory.services.pair_moves import home
            home(self, me.name, me.id).report(full_sha(revision))
        data = dict(member=me.id, state=state, phase=seats.word(phase))
        if revision:
            data["revision"] = full_sha(revision)
        if base:
            data["base"] = full_sha(base)
        if report:
            data.update(self.notes.keep(report, "report"))
        identity = uuid.uuid4().hex
        if clear:
            from factory.services.pair_merges import clearance
            guards.extend(clearance(self, me, data, identity))
        self.work.apply(*guards, self.record("PairHandoff", identity, data, [me.id]))
        return identity

    def close(self, *, finish=None):
        from factory.services import pair_moves
        me, guards = self.current()
        if finish and (me.id != finish.assignment or not me.data.get("workspace")):
            raise Problem("finish requires the original editor assignment")
        workspace = me.data.get("workspace")
        with seats.lock(self.common, workspace or "desk-" + me.name):
            now = self.work.ask(*({"list": {"consumer": address(stage, me.id), "open": True, "limit": 1}}
                                  for stage in ("held", "inbox")))
            if any(row["events"] for row in now["answers"]):
                raise Problem("check and decide outstanding advice before closing")
            if workspace:
                if self.progress(me.id).get("state") in ("waiting", "testing", "blocked"):
                    raise Problem("reconcile outstanding work before closing")
                before = pair_moves.ready(self.root, workspace, pair_moves.home(self, me.name, me.id))
            # A combined finish pins both reports, the boundary and all current
            # bindings through the same transaction as this ordinary close.
            expect = finish.guard(me, before.parent, None) if finish else None
            data = dict(member=me.id, state="closed", phase=me.data["round"])
            self.work.apply(*guards, itl.check(keys={"recipient": me.id}, after=now["seq"]),
                            self.record("PairHandoff", key(["closed", me.id]), data, [me.id]),
                            itl.put(seats.active(me.name), None, me.guard["check"]["generation"]), expect=expect)
        return me.name

    def leave(self, recipient, topic, path, at=None, revision=None):
        sender, guards = self.current()
        target = seats.member(self.work, recipient)
        if target.id == sender.id:
            raise Problem("choose another recipient")
        data = dict(sender=sender.id, recipient=target.id, topic=seats.word(topic),
                    earliest=earliest(sender, target, at), **self.notes.keep(path, "note"))
        if revision:
            data["revision"] = full_sha(revision)
        identity = key(["advice", data])
        # What its sender took back or replaced can be sent again. What the recipient decided stays decided.
        while done := self.work.show("decision-" + identity):
            answer = done["event"]["data"]["decision"]
            if answer not in ("withdrawn", "superseded", "defer"):
                raise Problem(f"{recipient} already answered this with {answer}. If something changed, say what")
            identity = key(["defer" if answer == "defer" else "again", identity])
        if sent := self.work.show(identity):  # After a deferral it arrives later than this sender asked.
            return identity, sent["event"]["data"]["earliest"], True
        topic_key = slot(data)
        previous, generation = self.work.value(topic_key)
        request = "send-" + identity
        changes = [*guards, target.guard]
        if previous:
            changes.extend(self.retire(previous, "superseded", request))
        changes += [self.record("PairAdvice", identity, data, [sender.id, target.id], address("held", target.id)),
                    itl.put(topic_key, identity, generation)]
        self.work.apply(*changes, id=request)
        return identity, data["earliest"], False

    def finish(self, identity, stage, request, note, member):
        # Claim and settle in one request. Nothing is leased while an agent reads or thinks.
        consumer = address(stage, member)
        return [itl.claim(consumer, 30, event=identity), itl.settle(consumer, identity, request, "done", note)]

    def retire(self, identity, decision, request):
        data = seats.event(self.work, identity, "PairAdvice")["data"]
        offered = self.work.show("offer-" + identity)
        target, stage = ("offer-" + identity, "inbox") if offered else (identity, "held")
        facts = {k: data[k] for k in ("recipient", "sender", "topic")}
        facts.update(advice=identity, decision=decision)
        done = "decision-" + identity
        return [self.record("PairDecision", done, facts, [target]),
                *self.finish(target, stage, request, done, data["recipient"])]

    def withdraw(self, identity):
        me, guards = self.current()
        data = seats.event(self.work, identity, "PairAdvice")["data"]
        if me.id != data["sender"]:
            raise Problem("only the sender can withdraw advice")
        while self.work.show(later := key(["defer", identity])):
            identity = later  # The sender knows only the ID from before the recipient deferred it.
        current, generation = self.work.value(slot(data))
        if current != identity:
            raise Problem("already replaced or considered")
        request = "withdraw-" + identity
        self.work.apply(*guards, *self.retire(identity, "withdrawn", request),
                        itl.put(slot(data), None, generation), id=request)

    def check(self, point, request=None):
        me, guards = self.current()
        boundary, cutoff = self.boundary(me, guards, point, request)
        self.release(me, guards, point, boundary, cutoff)
        return self.inbox()

    def boundary(self, me, guards, point, request, *, returning=False):
        """The same retry ID denotes one immutable break in either interface."""
        if point not in POINTS:
            raise Problem("choose checkpoint, handoff, stop or start")
        boundary = key(["boundary", me.id, seats.word(request) if request else uuid.uuid4().hex])
        facts = dict(member=me.id, point=point)
        if prior := self.work.show(boundary):
            event = prior["event"]
            if (event["kind"], event["actor"], event["data"], event["inputs"]) != ("PairBoundary", self.actor, facts, [me.id]):
                raise Problem("That break ID belongs to another declaration. Check the original point and owner.")
            return boundary, prior["seq"]
        checks = []
        if returning:
            since = self.work.ask({"status": {}})["seq"]
            previous = next(self.work.events(kind="PairBoundary", member=me.id, newest=True, limit=1), None)
            if (not previous or previous["event"]["actor"] != self.actor or previous["event"]["data"]["point"] != "stop"
                    or self.stopped(me.id) is None):
                raise Problem("Start needs this owner's outstanding stop and an authorized return.")
            for kind in ("PairHandoff", "PairBoundary"):
                checks.append(itl.check(keys=dict(kind=kind, member=me.id), after=since))
        self.work.apply(*guards, *checks, self.record("PairBoundary", boundary, facts, [me.id]), id=boundary)
        return boundary, self.work.show(boundary)["seq"]

    def release(self, me, guards, point, boundary, cutoff, limit=None):
        """Offer only the selected, earlier notes. A bounded caller can repeat the same boundary."""
        offered = 0
        for row in self.work.events(consumer=address("held", me.id), open=True):
            if row["seq"] >= cutoff:
                break
            queued = row["event"]
            data, identity = queued["data"], queued["id"]
            if POINTS[data["earliest"]] > POINTS[point]:
                continue
            current, guard = seats.selected(self.work, slot(data))
            if current != identity or data["recipient"] != me.id:
                continue
            if limit is not None and offered >= limit:
                return False
            offer = "offer-" + identity
            details = dict(member=me.id, advice=identity, boundary=boundary)
            request_id = key(["release", boundary, identity])
            self.work.apply(*guards, guard, self.record("PairOffer", offer, details, [identity, boundary],
                            address("inbox", me.id)), *self.finish(identity, "held", request_id, offer, me.id),
                            id=request_id)
            offered += 1
        return True

    def waiting(self):
        """How many notes the caller's own next checkpoint would release. None without an assignment."""
        name = self.work.value(seats.session(self.actor))[0] if self.actor["kind"] == "agent" else None
        me = name and self.work.value(seats.active(name))[0]
        return sum(row["event"]["data"]["earliest"] == "checkpoint"
                   for row in self.work.events(consumer=address("held", me), open=True)) if me else 0

    def inbox(self):
        me, guards = self.current()
        return self.offers(me, guards, self.work.events(consumer=address("inbox", me.id), open=True))

    def offers(self, me, guards, rows, *, partial=False):
        """Read a selected page or the full inbox under the original owner and topic guards."""
        groups = defaultdict(list)
        for row in rows:
            info = row["event"]["data"]
            identity = info["advice"]
            data = seats.event(self.work, identity, "PairAdvice")["data"]
            current, guard = seats.selected(self.work, slot(data))
            if current != identity or data["recipient"] != me.id:
                continue
            guards.append(guard)
            group = (data["topic"], data["digest"], data.get("revision"))
            groups[group].append((identity, data))
        batch = []
        for (topic, _, rev), items in groups.items():
            names = [seats.event(self.work, data["sender"], "PairAssigned")["data"]["seat"] for _, data in items]
            try:
                text = self.notes.read(items[0][1], "note")
            except (Problem, UnicodeError, OSError):
                if not partial:
                    raise
                text = None
            batch.append(dict(ids=[id_ for id_, _ in items], senders=names, topic=topic, revision=rev,
                              text=text))
        # No write. A replacement or reassignment during a read must not disclose stale text.
        if batch:
            fresh = seats.values(self.work, *(g["check"]["name"] for g in guards))
            if any(now["generation"] != g["check"]["generation"] for now, g in zip(fresh, guards)):
                raise Problem("advice changed while reading, check the inbox again")
        return batch

    def decide(self, identity, decision, reason=None, revision=None, until=None):
        """Return the successor recorded by a deferral, even on an exact retry. It may since have been settled."""
        me, guards = self.current()
        if decision not in DECISIONS:
            raise Problem("choose " + ", ".join(DECISIONS))
        offer = "offer-" + identity
        offered = seats.event(self.work, offer, "PairOffer")["data"]
        if offered["member"] != me.id:
            raise Problem("only the recipient can decide")
        data = seats.event(self.work, identity, "PairAdvice")["data"]
        following = later = None
        if decision == "defer":
            if not reason or until not in ("handoff", "stop") or POINTS[until] < POINTS[data["earliest"]]:
                raise Problem("defer needs --reason FILE and --until handoff or stop, respecting the original boundary")
            following, later = key(["defer", identity]), dict(data, earliest=until)
        elif until:
            raise Problem("--until is for deferrals")
        facts = {k: data[k] for k in ("sender", "recipient", "topic")}
        facts.update(advice=identity, decision=decision)
        if revision:
            facts["revision"] = full_sha(revision)
        if reason:
            facts.update(self.notes.keep(reason, "reason"))
        done = "decision-" + identity
        if old := self.work.show(done):
            if old["event"]["data"] != facts:
                raise Problem("already decided or replaced")
            # The decision doesn't hold the new boundary. Only the item that followed it does.
            if following and seats.event(self.work, following, "PairAdvice")["data"] != later:
                raise Problem("already deferred to another boundary, which stays as it was")
            return following
        current, generation = self.work.value(slot(data))
        if current != identity:
            raise Problem("this advice has changed")
        request = key(["consider", facts, until])
        changes = [*guards, self.record("PairDecision", done, facts, [offer]),
                   *self.finish(offer, "inbox", request, done, me.id)]
        if following:
            changes.append(self.record("PairAdvice", following, later, [done], address("held", me.id)))
        self.work.apply(*changes, itl.put(slot(data), following, generation), id=request)
        return following

    def board(self, name=None):
        """Staffing and counts only. Never turn a read into a delivery."""
        names = [name] if name else sorted({row["event"]["data"]["seat"]
                                           for row in self.work.events(kind="PairAssigned")})
        if not names:
            return []
        rows = []
        bindings = seats.values(self.work, *(seats.active(n) for n in names))
        for binding in bindings:
            identity = binding["value"]
            if not identity:
                continue
            record = seats.event(self.work, identity, "PairAssigned")
            data = record["data"]
            row = {k: data[k] for k in ("seat", "team", "round", "role", "workspace") if k in data}
            phase = self.progress(identity)
            row.update(assignment=identity, state=phase.get("state", "assigned"))
            row.update({k: phase[k] for k in ("revision", "phase", "base") if k in phase})
            if stopped := self.stopped(identity):
                row["stopped"] = stopped
            if "report" in phase:
                row["report"] = self.notes.read(phase, "report") if name else "recorded"
            for stage in ("held", "inbox"):
                row[stage] = sum(1 for _ in self.work.events(consumer=address(stage, identity), open=True, data=False))
            if name:
                row["decisions"] = []
                for answer in self.work.events(kind="PairDecision", sender=identity, newest=True, limit=12):
                    result = answer["event"]["data"]
                    row["decisions"].append({k: result[k] for k in ("topic", "advice", "decision", "revision") if k in result})
            rows.append(row)
        if bindings != seats.values(self.work, *(seats.active(n) for n in names)):
            raise Problem("assignment changed during the read")
        return rows
