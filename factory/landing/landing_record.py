"""What became of every request to land a commit: one ordered chain of records in private Git refs.

`record` names the newest record. A record is a commit whose only parent is the record before it. Records join the
chain in the same Git step as what they describe, so there are always both or neither.

An attempt has one final outcome. If it lands, `accepted/` says so. If it ends in any other way, `ended/` does. Either
step has Git verify that the other hasn't happened, so an agent that slept while its attempt was given up can never
land it. Each ref and object of a step costs a wait for the disk, which is why a landing gets no `ended/` of its own.

Records say what was done, when and by whom, never why in free text. The words of a refusal lie in a private file, and the
record names it. The kinds and the fields around `data` are shared with ITL's event format (.itl/events/landings.toml).
Change them only together. Private origin and integration observations beside an event stay out of its shared data."""

from __future__ import annotations

import bisect
import contextlib
from datetime import datetime, timezone
import functools
import hashlib
import json
import os
from pathlib import Path
import threading

from factory.base.decided import actor
from factory.landing.commit_writer import JOURNAL, LINE, PREFIX, WriterError, full_sha, identifier, key

CHAIN, ENDED, ACCEPTED = PREFIX + "record", PREFIX + "ended/", PREFIX + "accepted/"
FAMILY = "itl-landing-record/"  # whatever its version
SCHEMA, VERSION = FAMILY + "v1", 1
RESTORED = "restored-record"  # the newest record that came from a backup
NOTE = "landing-record.json"  # what was open at some record, so that nobody has to read the chain from its start
NOTE_EVERY = 200  # records
TEXTS = "refusals"  # what was said with each refusal, in private files named by their digest
NOWHERE = {"in": "nowhere"}
BATCH = 100  # the most outcomes one pass adds while it holds the lock

_REQUEST = {"submission", "attempt", "request", "candidate", "before"}
_LANDING = {"submission", "attempt", "landing", "line", "late"}
KINDS = {
    "LandingRecordStarted": {"landing", "line", "lost"},  # complete after this landing. `lost`: an older chain broke off there
    "CommitPrepared": _REQUEST,  # a private commit, not yet a request to land
    "LandingRequested": _REQUEST | {"process", "replaces", "late"},  # no `attempt` if it was turned away at once
    "CommitLanded": _LANDING,
    "SubmissionSatisfied": _LANDING,  # already there: `landing` can belong to another attempt
    "LandingRefused": {"submission", "attempt", "candidate", "reason", "text"},  # the same attempt can be asked again
    "LandingRestarted": {"submission", "attempt", "line"},  # the line had moved to `line`
    "LandingGivenUp": {"submission", "attempt", "evidence"},
}
ASKED, REFUSED, PREPARED = "LandingRequested", "LandingRefused", "CommitPrepared"
UNLANDED = (REFUSED, "LandingRestarted", "LandingGivenUp")
GIVEN_UP = "LandingGivenUp"
FINAL = ("SubmissionSatisfied", "LandingRestarted", GIVEN_UP)
REASONS = {
    "paused": "the writer is paused",
    "generation": "the writer was paused or resumed while the checks ran",
    "parent": "the commit isn't built on the expected tip",
    "owner": "the commit is reserved for its watcher",
    "conflict": "the commit and the line changed the same place, so somebody has to merge them",
    "fence": "the caller's own last check failed, for example because its workspace moved on",
    "published": "a review of the batch is already published",
    "checks": "the admission checks refused the commit",
    "trouble": "the checks or the step could not be carried out",
    "interrupted": "whoever asked was stopped",
}
# What the name of a request says about who asked, for the landings of old code: the maintenance service, or the
# session that made the commit. Any other landing can have been asked for by someone else.
GENERATED, OWN = ("projection/", "review/", "review-batch/", "classification/"), ("commit/", "hook/")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _stat(pid):
    """The state, thread count and start time of a process, or None if there is none."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
        return fields[0], int(fields[17]), int(fields[19])
    except (FileNotFoundError, ProcessLookupError):
        return None


@functools.lru_cache(maxsize=1)
def _process(pid):
    try:
        host = Path("/etc/machine-id").read_bytes()
    except OSError:
        host = os.uname().nodename.encode()
    return {"pid": pid, "started": _stat(pid)[2], "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "host": hashlib.sha256(b"itl-landing-record " + host).hexdigest(), "space": os.stat("/proc/self/ns/pid").st_ino}


def process():
    return _process(os.getpid())


def gone(asked):
    """The proof that this process has ended, or None. Age proves nothing, and neither does what another host can see."""
    here = process()
    if asked["host"] != here["host"]:
        return None
    if asked["boot"] != here["boot"]:
        return "restarted"
    if asked["space"] != here["space"]:
        return None
    found = _stat(asked["pid"])
    ended = found is None or found[2] != asked["started"] or found[0] in "ZX" and found[1] <= 1
    return "exited" if ended else None


def over(record):
    """What to tell whoever still works on an attempt that has ended."""
    why = "was given up because the process that asked for it had ended" if record["kind"] == GIVEN_UP else "has already ended"
    return f"this attempt {why}. Submit it again as a new attempt"


def fold(state, rows):
    """What is unanswered, by attempt: a private commit, a refusal, or the requests of all who ask. More than one process
    can work on the same attempt. A refusal answers the requests it names. Any other outcome answers all of them."""
    for row in rows:
        attempt, kind = row["data"].get("attempt"), row["kind"]
        if not attempt:
            continue
        asking = [other for other in state.pop(attempt, []) if other["kind"] == ASKED]
        if kind == ASKED:
            state[attempt] = [*asking, row]
        elif kind == REFUSED:
            state[attempt] = [other for other in asking if other["id"] not in row["inputs"]] or [row]
        elif kind == PREPARED:
            state[attempt] = [row]


class Step:
    """New records for one Git step. Only for the holder of the writer's lock."""

    def __init__(self, record, *attempts, also=()):
        """`also` names other refs that the caller needs from the same moment. One Git process reads them all.
        A record that can't be read must not stop a landing. The chain then starts again, and says so."""
        self.record, self.authority = record, record.authority
        names = [JOURNAL, *also, *(ENDED + key(attempt) for attempt in attempts)]
        try:
            self.refs = self.authority.look(CHAIN, *names)
        except WriterError:  # one failed read proves no damage, so look again: at everything else, then at the record alone
            self.refs = {CHAIN: None, **self.authority.look(*names)}
            with contextlib.suppress(WriterError):
                self.refs |= self.authority.look(CHAIN)
        self.head, chain = self.refs[CHAIN] or (None, None)
        # Newer tools write a format that this code doesn't know. Leave their chain alone, as older tools leave this one.
        self.silent = bool(chain) and chain["schema"] != SCHEMA
        self.old = self.head or self.authority.ref(CHAIN)
        if not self.refs[JOURNAL]:
            raise WriterError("the landing journal is missing or damaged. Restore the writer's refs before landing")
        self.journal, entry = self.refs[JOURNAL]
        self.line, self.start = entry["after"], self.journal
        self.objects, self.changes, self.added = [], [], {}
        if self.silent:
            return
        if not chain or not chain.get("journal"):
            self.head = None
        elif chain["journal"] != self.journal:
            self._catch_up(chain["journal"])

    def oid(self, name):
        return (self.refs[name] or [None])[0]

    def ended(self, attempt):
        """The record that ended this attempt without landing it, or None."""
        found = self.refs[ENDED + key(attempt)]
        return found and {"id": found[0], **found[1]}

    def unanswered(self, attempt):
        known = self.record.unanswered(attempt, head=self.old)
        if attempt in self.added:
            state = {attempt: known}
            fold(state, self.added[attempt])
            return state.get(attempt, [])
        return known

    def descriptor(self, payload, parents=()):
        """An object of this step. All of them are written together."""
        made = self.authority.compose(payload, parents)
        self.objects.append(made)
        return made[0]

    def _put(self, kind, data, inputs=(), who=None, origin=None, integration=None):
        if unknown := data.keys() - KINDS[kind]:
            raise WriterError(f"{kind} has no field {min(unknown)}")
        if kind == "LandingRefused" and data["reason"] not in REASONS:
            raise WriterError(f"unknown reason for a refusal: {data['reason']}")
        doc = {"schema": SCHEMA, "version": VERSION, "kind": kind, **({} if data.get("late") else {"occurred": now()}),
               "actor": who or actor(), "inputs": sorted(set(inputs)), "data": data, "journal": self.journal}
        if origin is not None:
            doc["origin"] = origin
        if integration is not None:
            doc["integration"] = integration
        self.head = self.descriptor(doc, [self.head] if self.head else [])
        return {"id": self.head, **doc}

    def _begin(self):
        lost = {"lost": self.old} if self.old and not self.head else {}
        self._put("LandingRecordStarted", {"landing": self.start, "line": self.line, **lost})

    def add(self, kind, submission, attempt=None, *, inputs=(), who=None, origin=None, integration=None, **data):
        """One more record. `inputs` are the records it follows from."""
        if not self.head:
            here, self.journal = self.journal, self.start
            self._begin()
            self.journal = here
        data = {"submission": submission, **({"attempt": attempt} if attempt else {}), **data}
        record = self._put(kind, data, inputs, who, origin, integration)
        if attempt:
            self.added.setdefault(attempt, []).append(record)
        return record

    def end(self, kind, submission, attempt, *, inputs, **data):
        """A final outcome other than landing. Git refuses it if this attempt has one, or if anything has landed since we looked."""
        record, name = self.add(kind, submission, attempt, inputs=inputs, **data), ENDED + key(attempt)
        # The chain can have been set back by hand to before this attempt had ended. It then ends once more.
        known = self.refs.get(name)
        self.changes += [f"update {name} {record['id']} {known[0]}" if known else f"create {name} {record['id']}",
                         f"verify {JOURNAL} {self.journal}"]
        return record

    def ask(self, request, pin, *, replaces=None, prepared=False, known=(), because=(), origin=None, integration=None):
        """A private commit, or a request to land. A retry names the attempt it replaces, whatever it is called now.
        `known` is what the chain has unanswered for this attempt. `because` are the records of what led to the request."""
        name, attempt = request["submission"], request["attempt"]
        facts = {"request": pin, "candidate": request["candidate"], "before": request["before"]}
        inputs = [known[-1]["id"]] if known else []
        if prepared:
            return self.add(PREPARED, name, attempt, inputs=inputs, origin=origin, **facts)
        if not known:
            if replaces := replaces or request.get("predecessor"):
                inputs = self.record.answer_to(replaces)
            elif earlier := self._earlier(name, attempt):
                replaces, inputs = earlier["data"]["attempt"], [earlier["id"]]
            if replaces:
                facts["replaces"] = replaces
        return self.add(ASKED, name, attempt, inputs=[*inputs, *because], process=process(),
                        origin=origin, integration=integration, **facts)

    def _earlier(self, submission, attempt):
        """The last attempt under this name that has ended without landing. One that nobody works on any more ends here."""
        pins = self.authority.call("for-each-ref", "--format=%(refname)", PREFIX + "submissions/" + key(submission) + "/")
        others = {pin.rsplit("/", 1)[1] for pin in pins.decode().split()} - {key(attempt)}
        if not others:
            return None
        closed_before = self.authority.look(*(ENDED + other for other in sorted(others)))
        self.refs |= closed_before
        found = [{"id": held[0], **held[1]} for held in closed_before.values() if held]
        closed = None
        for name, rows in self.record.all_unanswered():
            # An older writer may have landed this request. Catch-up has already answered it in this step.
            if key(name) in others and name not in self.added:
                if evidence := self.record.gone(rows):
                    closed = self.end(GIVEN_UP, submission, name, inputs=[row["id"] for row in rows], evidence=evidence)
                found.append(rows[-1])
        if closed:
            return closed
        # Timestamps can repeat or run backwards. Only the newest record has no later descendant here.
        ended = {row["id"]: row for row in found if row["kind"] in UNLANDED}
        if len(ended) < 2:
            return next(iter(ended.values()), None)
        try:
            heads = self.authority.call("merge-base", "--independent", *ended).decode().split()
        except WriterError:  # an older record can't be read. Which attempt came last is not worth a landing
            return None
        return ended[heads[0]] if len(heads) == 1 else None

    def restart(self, line):
        """Keep the earlier records. Start a new series of forward moves at the replacement."""
        self._put("LandingRecordStarted", {"landing": self.journal, "line": line})

    def _catch_up(self, known):
        """Old code lands without a record. Add what the landing journal has since then: marked late, and without a time."""
        authority, head = self.authority, self.journal
        if authority.command("cat-file", "-e", known).returncode or not authority.ancestor(known, head):
            self._begin()  # Git was set back or repaired by hand. Say so, and never stop a landing for it.
            return
        entries = authority.call("rev-list", "--reverse", "--first-parent", head, "^" + known).decode().split()
        entries = list(authority.descriptors(entries))
        requests = [PREFIX + "attempts/" + key(e["attempt"]) for _, e in entries if e["kind"] != "LineReplaced"]
        pins = authority.look(*requests) if requests else {}
        for self.journal, entry in entries:
            if entry["kind"] == "LineReplaced":
                self.restart(entry["after"])
                continue
            pin = pins[PREFIX + "attempts/" + key(entry["attempt"])]
            name, attempt = entry["submission"], entry["attempt"]
            who = {"kind": "unknown"}
            if name.startswith(GENERATED):
                who = {"kind": "service", "id": "maintenance", "known": "stated"}
            elif name.startswith(OWN) and entry["producer"]:
                who = {"kind": "agent", "id": entry["producer"], "known": "stated"}
            asked = self.unanswered(attempt)
            if not asked or asked[-1]["kind"] != ASKED:
                asked = [self.add(ASKED, name, attempt, inputs=[row["id"] for row in asked], who=who, late=True,
                                  **({"request": pin[0]} if pin else {}), candidate=entry["candidate"], before=entry["before"])]
            self.add(entry["kind"], name, attempt, inputs=[row["id"] for row in asked], who=who, late=True, landing=self.journal, line=entry["after"])

    def lines(self):
        """Write the objects. The answer is the ref changes that make them count."""
        self.authority.write(self.objects)
        self.objects = []
        if self.silent:
            return []
        moved = [f"update {CHAIN} {self.head} {self.old}" if self.old else f"create {CHAIN} {self.head}"] if self.head != self.old else []
        return moved + list(dict.fromkeys(self.changes))


class Record:
    """The chain of one repository. Keep the object: it remembers how far it has read, and what its process asks for.
    So one attempt belongs to one object and one thread of a process."""

    def __init__(self, authority):
        self.authority = authority
        self._asked, self._answers = {}, {}  # what this process asks and how it ended: attempt and record ID
        self._forget()

    def _forget(self):
        # The record we have read up to, what was unanswered there, and the moves of the line since the chain began.
        self._head, self._state, self._moves, self._compared, self._unnoted = None, {}, [], None, 0

    def step(self, *attempts, also=()):
        return Step(self, *attempts, also=also)

    def all_unanswered(self):
        """A record that can't be read stops readers, but never a landing."""
        try:
            self._follow()
        except WriterError:
            self._forget()
        return list(self._state.items())

    def unanswered(self, attempt, *, head=None):
        # A step holds the writer lock and has read the head for its whole batch.
        if not head or self._head != head:
            self.all_unanswered()
        return self._state.get(attempt, [])

    def answer_to(self, attempt):
        """The record that ended an attempt, as the inputs of the one that replaces it."""
        if attempt in self._answers:
            return [self._answers[attempt]]
        ended = self.authority.look(ENDED + key(attempt))[ENDED + key(attempt)]
        return [ended[0]] if ended else [row["id"] for row in self.unanswered(attempt) if row["kind"] == REFUSED]

    def asked(self, step, attempt):
        """Remember what this process has just asked for. Only whoever asks can be answered."""
        for row in step.added.get(attempt, ()):
            if row["kind"] == ASKED:
                self._asked[attempt] = row["id"]

    def answers(self, attempt):
        """The request of this process that an outcome answers, as the inputs of its record."""
        return [self._asked[attempt]] if attempt in self._asked else []

    def landed(self, attempt):
        self._asked.pop(attempt, None)

    def ask(self, request):
        """Say that this process asks, unless it already has. The answer is the record that ended the attempt, if one did."""
        attempt = request["attempt"]
        if attempt in self._asked:
            return None
        pin = PREFIX + "attempts/" + key(attempt)
        known = self.unanswered(attempt)
        # Only a pin with neither open state nor an ending ref could be an older client's request.
        # Check that exceptional case before taking the lock, since it can require a long read.
        if not known and self._head and not self.authority.ref(ENDED + key(attempt)):
            rows = []
            with contextlib.suppress(WriterError):  # an older record can't be read, which must not stop a landing
                rows = self._rows(self._head, None)
            if any(row["kind"] in (GIVEN_UP, "LandingRestarted") and row["data"]["attempt"] == attempt for row in rows):
                raise WriterError("the attempt has lost its ending ref")
        with self.authority.lock():
            landed = ACCEPTED + key(request["submission"])
            step = self.step(attempt, also=(pin, landed))
            if ended := step.ended(attempt):
                return ended
            if (receipt := step.refs[landed]) and receipt[1]["attempt"] == attempt:
                return None  # another process has landed it while we waited for the lock
            known = step.unanswered(attempt)
            mine = [row["id"] for row in known if row["kind"] == ASKED and row["data"]["process"] == process()]
            if mine:
                self._asked[attempt] = mine[-1]
            else:
                step.ask(request, step.oid(pin), known=known)
                self.authority.transaction(step.lines())
                self.asked(step, attempt)
        return None

    def close(self, request, kind, **data):
        """Answer the request of this process. Nobody answers for another one, which may still be at work."""
        name, attempt = request["submission"], request["attempt"]
        if not (follows := self.answers(attempt)):
            return
        landed = ACCEPTED + key(name)
        with self.authority.lock():
            step = self.step(attempt, also=(landed,))
            receipt = step.refs[landed]
            if not step.ended(attempt) and not (receipt and receipt[1]["attempt"] == attempt):
                put = step.add if kind == REFUSED else step.end
                answer = put(kind, name, attempt, inputs=follows, **data)
                self.authority.transaction(step.lines())
                self._answers[attempt] = answer["id"]
            self._asked.pop(attempt)  # not before Git has the answer

    def refuse(self, request, reason, said=None):
        self.close(request, REFUSED, candidate=request["candidate"], reason=reason, text=self.text(said))

    def text(self, said):
        """Where the words of a refusal are. They can hold what must never get into Git. Without room for them, the reason stands."""
        try:
            if not (data := str(said or "").encode(errors="backslashreplace")):  # a path in it can be no text
                return NOWHERE
            path = self.authority.directory / TEXTS / hashlib.sha256(data).hexdigest()
            path.parent.mkdir(mode=0o700, exist_ok=True)
            if not path.is_file():
                # Outside the folder, where a backup can't meet it half written.
                draft = self.authority.directory / f".{TEXTS}.{os.getpid()}.{threading.get_ident()}"
                with open(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as file:
                    file.write(data)
                draft.replace(path)
        except Exception:  # noqa: BLE001  whoever asked gets the refusal, with its words on record or without
            return NOWHERE
        return {"in": TEXTS, "id": path.name}

    def turn_away(self, submission, before, candidate, reason, said=None):
        """A request that was refused before it became an attempt. A paused writer takes no new requests, so it records none."""
        submission, before, candidate = identifier(submission), full_sha(before), full_sha(candidate)
        text = self.text(said)
        with self.authority.lock():
            if self.authority.mode()["mode"] == "active":
                step = self.step()
                asked = step.add(ASKED, submission, before=before, candidate=candidate, process=process())
                step.add(REFUSED, submission, inputs=[asked["id"]], candidate=candidate, reason=reason, text=text)
                self.authority.transaction(step.lines())

    @contextlib.contextmanager
    def asking(self, submission, candidate, before=None):
        """Somebody asks to land this commit. If that is refused before its request is frozen, the record has it all the same.
        A commit that doesn't exist is a slip, and no request."""
        try:
            yield
        except WriterError as no:
            with contextlib.suppress(Exception):  # whoever asked gets the refusal, not the trouble of writing it down
                if not self.authority.command("cat-file", "-e", candidate + "^{commit}").returncode:
                    self.turn_away(submission, before or self.authority.ref(LINE), candidate, no.reason or "trouble", no)
            raise

    def landings(self, revisions):
        """The records of the landings that moved the line to these commits. One from before the chain has none."""
        try:
            self._follow()
            return [row["id"] for row in self._landed() if row["data"]["line"] in revisions]
        except Exception:  # missing context cannot veto a landing or leave a half-read cache
            self._forget()
            return []

    def _landed(self):
        if self._moves is None:  # we began with the note, which doesn't have them
            self._move(self._rows(self._head, None))
        return self._moves

    def _rows(self, head, after):
        if head == after:
            return []
        if not head:
            raise WriterError("this repository has no landing record")
        listed = self.authority.call("rev-list", "--reverse", "--parents", head, *(["^" + full_sha(after)] if after else []))
        rows = [line.split() for line in listed.decode().splitlines()]
        if not rows or rows[0][1:] != ([after] if after else []):
            raise WriterError(f"the landing record doesn't contain {after}")
        try:
            return [{"id": oid, **doc} for oid, doc in self.authority.descriptors([row[0] for row in rows], SCHEMA)]
        except (ValueError, KeyError, RuntimeError) as exc:
            raise WriterError(f"the landing record can't be read: {exc}") from exc

    def _follow(self):
        """Bring what we know up to the newest record. The answer is where we were, and the records since then."""
        if self._head is None:
            self._recall()
        head = self.authority.ref(CHAIN)
        try:
            rows = self._rows(head, self._head)
        except WriterError:  # restored, set back or started again since then
            self._forget()
            rows = self._rows(head, None)
        fold(self._state, rows)
        if self._moves is not None:
            self._move(rows)
        before, self._head = self._head, head
        self._unnoted += len(rows)
        if self._unnoted >= NOTE_EVERY:
            self._note()
        return before, rows

    def _move(self, rows):
        for row in rows:
            if row["kind"] == "LandingRecordStarted":
                self._moves = [row]
            elif row["kind"] == "CommitLanded":
                self._moves.append(row)

    def _note(self):
        """Only a shortcut. Whoever finds none, or one that doesn't fit the chain, reads the chain itself."""
        path = self.authority.directory / NOTE
        draft = path.with_name(f".{NOTE}.{os.getpid()}.{threading.get_ident()}")
        try:
            note = {"schema": SCHEMA, "head": self._head, "unanswered": self._state}
            draft.write_text(json.dumps({**note, "digest": key(note)}))
            draft.replace(path)
            self._unnoted = 0
        except OSError:
            with contextlib.suppress(OSError):
                draft.unlink(missing_ok=True)

    def _recall(self):
        try:
            note = json.loads((self.authority.directory / NOTE).read_bytes())
            if note["schema"] == SCHEMA and note.pop("digest") == key(note):
                self._head, self._state, self._moves = full_sha(note["head"]), dict(note["unanswered"]), None
        except (OSError, ValueError, KeyError, TypeError):
            self._forget()

    def read(self, after=None):
        """The records after a given one, oldest first, and what is open now. `head` is where to go on next time.

        `open` holds the requests to land without an answer, `prepared` the private commits that no landing has
        brought in yet. Both are always complete, whatever `after` says."""
        before, rows = self._follow()
        if before != after:
            rows = self._rows(self._head, after)
        return {"head": self._head, "records": rows, "open": self._waiting(ASKED), "prepared": self._waiting(PREPARED)}

    def _waiting(self, kind):
        return [row for rows in self._state.values() for row in rows if row["kind"] == kind]

    def tend(self):
        """Add the outcomes that no process is left to record. For the maintenance service, between landings."""
        authority = self.authority
        chain, journal = authority.look(CHAIN, JOURNAL).values()
        if not (chain and journal) or chain[1]["schema"] != SCHEMA or authority.mode()["mode"] != "active":
            return 0
        if chain[1]["journal"] != journal[0]:
            with authority.lock():
                if authority.mode()["mode"] != "active":
                    return 0
                if lines := self.step().lines():
                    authority.transaction(lines)
        self._follow()
        found = [(rows, GIVEN_UP, {"evidence": why}, []) for rows in self._state.values() if (why := self.gone(rows))]
        trouble, added = None, 0
        try:
            if len(found) < BATCH:
                found += self._brought_in(self._waiting(PREPARED), BATCH - len(found))
        except WriterError as exc:  # the others still get their answer
            trouble = exc
        if found := found[:BATCH]:
            with authority.lock():
                if authority.mode()["mode"] != "active":
                    return 0
                last = [rows[-1]["data"] for rows, *_ in found]
                step = self.step(*(row["attempt"] for row in last), also={ACCEPTED + key(row["submission"]) for row in last})
                for rows, kind, data, inputs in found:
                    name, attempt, ids = rows[-1]["data"]["submission"], rows[-1]["data"]["attempt"], [row["id"] for row in rows]
                    if [row["id"] for row in step.unanswered(attempt)] != ids:
                        continue  # somebody has answered or asked meanwhile
                    receipt = step.refs[ACCEPTED + key(name)]
                    if receipt and receipt[1]["attempt"] == attempt:  # it did land, so it can't end in another way
                        step.add("SubmissionSatisfied", name, attempt, inputs=ids, landing=receipt[0], line=receipt[1]["after"])
                    else:
                        step.end(kind, name, attempt, inputs=[*ids, *inputs], **data)
                    added += 1
                if lines := step.lines():
                    authority.transaction(lines)
        if trouble:
            raise trouble
        return added

    def gone(self, rows):
        """The proof that nobody works on this attempt any more, or None. Everyone who asks has to be gone."""
        proofs = [row["kind"] == ASKED and self._ended(row) for row in rows]
        return proofs[-1] if all(proofs) else None

    def clear(self, names):
        """Old code settles an interrupted step without knowing these refs, and leaves the empty locks of its absence checks.

        They are only in the way of whoever writes the same name next. Any other lock here can belong to a living process."""
        for name in names:
            if name.startswith(ENDED):
                self.authority.clear_lock(name, absent=True)

    def _ended(self, row):
        if why := gone(row["data"]["process"]):
            return why
        try:
            restored = (self.authority.directory / RESTORED).read_text().strip()
        except FileNotFoundError:
            return None
        # Whoever asked before the backup asked the repository it was made of, not this one.
        return "restored" if restored and self.authority.ancestor(row["id"], restored) else None

    def _brought_in(self, prepared, limit):
        """The private commits that the line contains by now, each with the landing that brought it."""
        if not prepared:
            return []
        tip = self.authority.ref(LINE)
        state = tip, frozenset(row["id"] for row in prepared)
        if state == self._compared:
            return []
        wanted = "\n".join([*{row["data"]["candidate"] for row in prepared}, "^" + tip, ""])
        missing = set(self.authority.call("rev-list", "--stdin", data=wanted.encode()).decode().split())
        inside = [row for row in prepared if row["data"]["candidate"] not in missing]
        if not inside:
            self._compared = state
            return []
        moves, found = self._landed(), []
        for row in inside[:limit]:
            candidate = row["data"]["candidate"]
            at = bisect.bisect_left(moves, True, key=lambda move: self.authority.ancestor(candidate, move["data"]["line"]))
            if at < len(moves):  # else it landed a moment ago: the next pass has it
                facts = {name: moves[at]["data"][name] for name in ("landing", "line")}
                found.append(([row], "SubmissionSatisfied", facts, [moves[at]["id"]]))
        return found


def check(authority, refs):
    """What is unanswered in the chain, after making sure that the record's refs belong together. For the clean-up."""
    ended = {name: oid for name, oid in refs.items() if name.startswith(ENDED)}
    if CHAIN not in refs:
        if ended:
            raise WriterError("the landing record has lost its chain")
        return {}
    rows, state = authority.record._rows(refs[CHAIN], None), {}
    fold(state, rows)
    final = set()
    for row in rows:
        if row["kind"] in FINAL:
            alias = key(row["data"]["attempt"])
            final.add((ENDED + alias, row["id"]))
            # Collection retires an ending ref together with its request, never by itself.
            if (row["kind"] in (GIVEN_UP, "LandingRestarted") and PREFIX + "attempts/" + alias in refs
                    and ENDED + alias not in ended):
                raise WriterError("a pinned attempt has lost its ending ref")
    # The chain can have been set back or started again since then. Such an outcome has to speak for itself.
    before = ended.items() - final
    named = dict(authority.descriptors(sorted({oid for _, oid in before}), SCHEMA)) if before else {}
    for name, oid in before:
        if named[oid]["kind"] not in FINAL or ENDED + key(named[oid]["data"]["attempt"]) != name:
            raise WriterError("an ended/ ref names something that isn't the outcome of its attempt")
    return state
