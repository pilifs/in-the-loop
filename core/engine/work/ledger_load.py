"""Load a copy of the writer's ledger into an ITL journal and compare the two.

    python3 core/engine/work/ledger_load.py core/engine/target/release/itl .git/itl-writer-v1/events.sqlite

Reads the ledger once, to copy it, and the landing records that it names in Git. Everything else happens in a
throwaway folder. Prints counts and differences, never the content of an event.

Landings and what follows them take the kinds of .itl/events/landings.toml, and the ledger's record of each is made
again from the event and Git. The other events keep the ledger's kinds and field names, as declared in
ledger_kinds.toml. A field that is not declared stops the load. Text and long documents stay in the ledger, with a
place that says so.

The ledger keeps no history of claims, so each delivery is claimed as often as it was tried and then left in its
final state. An event says when it occurred if the ledger does.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from itertools import islice
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib

CHECKOUT = Path(__file__).resolve().parents[2]
if CHECKOUT.name == "core" and not (CHECKOUT / "build/checks").is_dir() and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "python"), str(CHECKOUT / "llm-dlc/tools")]
from itl_work import UNKNOWN, Work, answer, claim, cover, issue, record, retry, service, settle, utc  # noqa: E402
from writer_ledger import Ledger, encoded  # noqa: E402

LANDINGS = CHECKOUT / ".itl/events/landings.toml"
OTHERS = Path(__file__).with_name("ledger_kinds.toml")
BATCH, BYTES = 200, 4 << 20
WRITER = service("maintenance", known="stated")
COMMON = {"schema", "id", "kind", "aggregate", "repository"}


def copy(source, target):
    """Take the database and its log as one consistent pair, without opening them."""
    files = [source, source.with_name(source.name + "-wal")]
    state = lambda: [(f.stat().st_ino, f.stat().st_size, f.stat().st_mtime_ns) for f in files if f.exists()]  # noqa: E731
    for _ in range(20):
        before = state()
        for file in files:
            shutil.copyfile(file, target / file.name) if file.exists() else (target / file.name).unlink(missing_ok=True)
        if state() == before:
            return target / source.name
        time.sleep(0.5)
    sys.exit("the ledger changed during every copy")


def key(value):
    """How the ledger names its own events."""
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def given(facts):
    return {name: value for name, value in facts.items() if value is not None}


def moment(value):
    """One form for the ledger's texts and Unix seconds, to the millisecond."""
    if isinstance(value, float):
        return utc(datetime.fromtimestamp(value, timezone.utc))
    return utc(datetime.fromisoformat(value))


class Records:
    """The landing records that stay in Git."""

    def __init__(self, git):
        self.process = git and subprocess.Popen(["git", "--git-dir", str(git), "--no-replace-objects", "cat-file", "--batch"],
                                                stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def __getitem__(self, commit):
        self.process.stdin.write(commit.encode() + b"\n")
        self.process.stdin.flush()
        size = int(self.process.stdout.readline().split()[2])
        body = self.process.stdout.read(size + 1)[:size]
        return json.loads(body.partition(b"\n\n")[2])


class History:
    """The ledger's events in order, and which of them belong together."""

    def __init__(self, ledger):
        read = ledger.db.execute
        self.events = [(row["id"], json.loads(row["payload"])) for row in read("SELECT id,payload FROM events ORDER BY seq")]
        self.known = {row["id"]: ledger.command(row["id"]) for row in read("SELECT id FROM commands")}
        self.deliveries = defaultdict(list)
        for row in read("SELECT * FROM deliveries ORDER BY consumer"):
            self.deliveries[row["event"]].append(row)
        self.names, issued = {}, set()
        for id, event in self.events:
            name = event.get("command")
            own = name in self.known and name not in issued and event["kind"] == self.known[name]["kind"] \
                and event.get("payload") == self.known[name]["payload"]
            self.names[id] = name if own else id
            if own:
                issued.add(name)
        of = lambda *kinds: ((id, event) for id, event in self.events if event["kind"] in kinds)  # noqa: E731
        self.commands = {name: id for id, name in self.names.items() if name != id}
        self.attempts = {event["attempt"]: id for id, event in of("SubmissionRecorded")}
        self.landings = {event["after"]: id for id, event in of("CommitLanded")}
        self.asked = {(event["revision"], event["handler"]): id for id, event in of("ProjectionRequested")}
        self.pages, self.reviews, self.copies = {}, {}, {}
        for id, event in of("ViewPublished"):
            if event["aggregate"].startswith("projection/"):
                self.pages[event["aggregate"], event["revision"]] = self.pages[event["aggregate"], event["input"]] = id
            else:
                self.reviews[event["submission"]] = id
        for id, event in self.events:
            # A worker often left a copy of an event, whole or without what every event has.
            self.copies[encoded(event)] = self.copies[encoded({k: v for k, v in event.items() if k not in COMMON | {"cause"}})] = id
        self.intake = defaultdict(set)
        for id, rows in self.deliveries.items():
            for row in rows:
                if row["consumer"] == "review-intake" and row["state"] == "done":
                    self.intake[json.loads(row["detail"]).get("reviewCommand")].add(id)
        # Somebody asked for a few reviews directly. Nobody recorded who, or what the state of the jobs was.
        self.requests = {id: key(["request", id]) for id, event in of("PrepareReview") if event["command"] not in self.intake}
        # Only the next command for an item reveals whether its predecessor advanced
        # the selection. Several unselected commands may share a generation.
        chosen, later, self.selected = {row["command"] for row in read("SELECT command FROM selections")}, {}, set()
        for name in reversed(self.commands):
            command = self.known[name]
            if name in chosen or later.get(command["aggregate"], 0) > command["generation"]:
                self.selected.add(name)
            later[command["aggregate"]] = command["generation"]
        self.kinds = tomllib.loads(OTHERS.read_text())
        self.blocked = {event["blocker"]: id for id, event in of("JobActionObserved")}

    def cause(self, name):
        """The event behind an ID or a command's name, if there is one."""
        return name if name in self.names else self.commands.get(name)

    def new(self, id, event, counts=None):
        """The kind, item, causes, actor and facts that an event of the ledger has in the journal."""
        return self.landing(id, event) or self.other(id, event, counts)

    def other(self, id, event, counts):
        """The kinds of ledger_kinds.toml. A field that names an earlier event becomes a cause instead of a fact."""
        kind = event["kind"]
        own = event["payload"] if "payload" in event else {k: v for k, v in event.items() if k not in COMMON}
        fields = {**own, **({"cause": event["cause"]} if "cause" in event else {})}
        causes = {cause: name for name in ("cause", "source", "leg", "dependency", "command")
                  if isinstance(fields.get(name), str) and (cause := self.cause(fields[name])) and cause != id}
        fields = {name: value for name, value in fields.items() if name not in causes.values()}
        if kind == "JobActionCleared":
            causes[self.blocked[event["blocker"]]] = None
        elif kind == "BaselineImported":
            causes[self.events[0][0]] = None
        return kind, event.get("aggregate") or "line/" + event["line"], list(causes), UNKNOWN, self.fit(kind, self.kinds[kind], fields, id, counts)

    def fit(self, at, type, value, id, counts):
        """A value in the form that its type asks for."""
        if isinstance(type, dict) and ("facts" in type or "optional" in type):
            types = {**type.get("facts", {}), **type.get("optional", {})}
            if missing := {name for name, inner in value.items() if inner is not None} - set(types):
                sys.exit(f"{at} has fields that nobody declared: {', '.join(sorted(missing))}")
            return {name: self.fit(f"{at}.{name}", types[name], inner, id, counts) for name, inner in value.items() if inner is not None}
        if isinstance(type, dict) and "list" in type:
            return [self.fit(at, type["list"], inner, id, counts) for inner in value if inner is not None]
        if isinstance(type, dict) and "map" in type:
            return {name: self.fit(at, type["map"][1], inner, id, counts) for name, inner in value.items()}
        if isinstance(type, dict):
            if counts is not None:
                counts["left in the ledger, with a place"] += 1
            return {"in": "ledger", "id": id}
        if type == "time":
            if counts is not None:
                counts["a time in one form"] += 1
            return moment(value)
        if counts is not None:
            counts["a name, once a number" if type == "name" and not isinstance(value, str) else "the same value"] += 1
        return str(value) if type == "name" else value

    def landing(self, id, event):
        """The kinds of .itl/events/landings.toml. `old` turns each of them back."""
        kind, payload = event["kind"], event.get("payload") or {}
        some = lambda *names: {name: event[name] for name in names if name in event}  # noqa: E731
        if kind == "SubmissionRecorded":
            prefix, maker = event["submission"].split("/")[0], event["producer"]
            who = WRITER if prefix in ("projection", "review", "review-batch", "classification") else \
                {"kind": "agent", "id": maker, "known": "stated"} if prefix in ("commit", "hook") and maker else UNKNOWN
            before = event.get("predecessor")
            return ("LandingRequested", "landing/" + event["submission"], [self.attempts[before]] if before else [], who,
                    given(dict(submission=event["submission"], attempt=event["attempt"], request=event["pin"], candidate=event["candidate"],
                               before=event["before"], replaces=before)))
        if kind in ("CommitLanded", "SubmissionSatisfied"):
            return (kind, "landing/" + event["submission"], [self.attempts[event["attempt"]]], UNKNOWN,
                    dict(submission=event["submission"], attempt=event["attempt"], landing=event["descriptor"], line=event["after"]))
        if kind == "ProjectionRequested":
            return kind, "projection/" + event["handler"], [event["cause"]], WRITER, dict(line=event["revision"])
        if kind == "ReviewEvidenceAvailable":
            return (kind, "review/" + event["case"], [self.landings[event["revision"]]], WRITER,
                    dict(line=event["revision"], **some("job", "receipt", "caller", "callerEntry")))
        if kind == "JobReceiptObserved":
            [ended] = {seen["observedAt"] for seen in event["observations"]} or {None}
            return (kind, "job/" + event["job"], [self.landings[event["revision"]]], WRITER,
                    given(dict(line=event["revision"], receipt=event["receipt"], finished=ended and moment(ended),
                               reasons=[dict(reason=seen["reason"], level=seen["level"]) for seen in event["observations"]])))
        if kind == "PrepareReview":
            return (kind, event["aggregate"], sorted(self.intake[event["command"]]) or [self.requests[id]], WRITER,
                    given(dict(line=payload["source"], folder=payload["input"], contents=payload["digest"], plan=payload["plan"],
                               registration=payload["registration"], jobs=payload["receipts"], checker=payload["handler"],
                               selector=payload.get("selectorQualifierSha256"), brief=payload.get("brief"))))
        if kind == "ViewPublished" and event["aggregate"].startswith("projection/"):
            return ("PagePublished", event["aggregate"], [self.asked[event["requested"], event["handler"]]], WRITER,
                    dict(line=event["revision"], madeFrom=event["input"], submission=event["cause"], files=event["files"]))
        if kind == "ViewPublished":
            return ("ReviewPublished", event["aggregate"], [self.commands[event["cause"]]], WRITER,
                    dict(line=event["revision"], submission=event["submission"], contents=event["input"], registration=event["registration"],
                         checker=event["handler"], **some("files", "receipts", "changes", "investigations")))

    def occurred(self, id, event):
        """When it was handed out, or a time that it holds itself. Many events have neither."""
        made = [row["created"] for row in self.deliveries[id]]
        inside = event.get("verifiedAt") or (event.get("observation") or {}).get("observedAt") or (event.get("observation") or {}).get("at")
        return moment(float(min(made))) if made else inside and moment(inside)


WAITS = {"awaiting canonical case": "case-missing", "awaiting canonical comparison": "case-missing",
         "comparison schema or registered folder mismatch": "mismatch", "caller lacks a unique parent or has a competing plan": "parent-unclear",
         "caller disagrees with its registered parent": "parent-disagrees", "supporting caller needs disposition": "needs-disposition",
         "awaiting a registered caller": "caller-missing", "caller receipt disagrees with its registered assessment": "caller-disagrees"}
PAGES = ("candidate-page", "metrics", "test-costs", "script-inventory", "finding-numbers")
WORKERS = (*PAGES, "projections", "notify", "private-transfer", "review", "review-intake")


def note(history, id, consumer, state, detail):
    """What becomes of a worker's note or an answer: an event that exists, a new one, or nothing if it says no more."""
    if detail in (None, {}) or consumer in ("projections", "notify"):
        return None  # The events that these two made name their cause.
    if not isinstance(detail, dict):
        return "LedgerNote", {"consumer": consumer, "state": state, "text": {"in": "ledger", "id": id}}
    if detail.get("state") == "recovered":
        return None
    if copied := history.copies.get(encoded(detail)):
        return history.names[copied]
    if consumer == "private-transfer":
        return ("LogsArchived", {"occurrences": detail["occurrences"]}) if detail["occurrences"] else None
    if consumer == "review-intake" and state == "waiting":
        reason = next(word for text, word in WAITS.items() if text in detail["reason"])
        return "ReviewWaiting", {"line": detail["revision"], "reason": reason, **({"missing": detail["member"]} if reason == "case-missing" else {})}
    if consumer in WORKERS and "reason" in detail:
        failures, upstream = detail.get("consecutiveFailures", 0), detail.get("upstreamEvent")
        return "TryFailed", given({"consumer": consumer, "reason": "error" if failures else "waiting" if upstream or "awaiting" in detail["reason"] else "moved",
                                   "failures": failures, "text": {"in": "ledger", "id": id}, "checker": detail.get("handlerVersion"),
                                   "waitsFor": history.names.get(upstream)})
    if consumer in PAGES and (page := history.pages.get(("projection/" + consumer, detail["revision"]))):
        return history.names[page]
    for command in (detail.get("reviewCommand"), detail.get("successor")):
        if command in history.commands:
            return command
    if review := history.reviews.get(detail.get("submission")):
        return review
    return "LedgerNote", {"consumer": consumer, "state": state, "text": {"in": "ledger", "id": id}}


def load(ledger, work):
    history, batch, size, number = History(ledger), [], 0, 0

    def send():
        nonlocal batch, size, number
        if batch:
            work.apply(*batch, id=f"load-{number}")
            batch, size, number = [], 0, number + 1

    def add(*changes):
        nonlocal size
        weight = len(encoded(changes))
        if len(batch) + len(changes) > BATCH or size + weight > BYTES:
            send()
        batch.extend(changes)
        size += weight
        return f"load-{number}"

    def said(id, consumer, state, detail):
        """The event for a note, recorded first if it is a new one."""
        found = note(history, id, "answer" if consumer is None else consumer, state, detail)
        if isinstance(found, tuple):
            name = key(["note", id, consumer])
            add(record(name, found[0], 1, items[id], found[1], actor=UNKNOWN, inputs=[history.names[id]]))
            return name
        return found

    items, counts = {}, Counter()
    for id, event in history.events:
        kind, item, causes, actor, data = history.new(id, event, counts)
        items[id] = item
        if asked := history.requests.get(id):
            add(record(asked, "ReviewRequested", 1, item, {"jobs": []}, actor=UNKNOWN, inputs=[]))
        name, inputs = history.names[id], [history.names.get(cause, cause) for cause in causes]
        options = dict(actor=actor, inputs=inputs, occurred=history.occurred(id, event), consumers=[row["consumer"] for row in history.deliveries[id]])
        if name == id:
            add(record(name, kind, 1, item, data, generation=event.get("generation"), **options))
        else:
            command = history.known[name]
            add(issue(name, kind, 1, item, data, expect=command["generation"] - 1, select=name in history.selected, **options))
    # A note can name an event that was recorded later, so all work comes after all events.
    history.notes, history.became = {}, counts
    for id, _ in history.events:
        name = history.names[id]
        for row in history.deliveries[id]:
            detail = json.loads(row["detail"]) if row["detail"] is not None else None
            text = history.notes[id, row["consumer"]] = said(id, row["consumer"], row["state"], detail)
            for attempt in range(row["tries"]):
                # A long retry history can span requests. Settle under the ID
                # of the request that actually took this claim.
                claimed = add(claim(row["consumer"], 86400, event=name))
                last = attempt + 1 == row["tries"]
                if last and row["state"] in ("leased", "pending"):
                    if row["state"] == "pending":
                        add(retry(row["consumer"], name, leased=True, note=text))
                    break
                add(settle(row["consumer"], name, claimed, row["state"] if last else "retry", text))
            if row["state"] == "done" and not row["tries"]:
                add(cover(row["consumer"], name, text))
        if name != id:
            command = history.known[name]
            if command["state"] != "recorded" or command["answer"] is not None:
                # Ledger.command already decoded the answer, even when it is a string.
                text = history.notes[id, None] = said(id, None, command["state"], command["answer"])
                add(answer(name, command["state"], text))
    send()
    return history


def old(shown, records, repository):
    """The ledger's record of an event about a landing, made from the event, those it names and Git."""
    event = shown.event
    kind, item, inputs, data = event["kind"], event["item"], event["inputs"], event["data"]
    page = item.partition("/")[2]

    def fact(kind, aggregate, cause, fields):
        return {**fields, "schema": "itl-writer-event/v1", "id": key([repository, kind, aggregate, cause]), "kind": kind,
                "aggregate": aggregate, "repository": repository, "cause": cause}

    if kind == "LandingRequested":
        name = "refs/itl/writer/v1/attempts/" + key(data["attempt"])
        return {**records[data["request"]], "id": key([repository, name, data["request"]]), "pin": data["request"]}
    if kind in ("CommitLanded", "SubmissionSatisfied"):
        landing = records[data["landing"]]
        return {**landing, "id": key([repository, landing["line"], data["landing"]]), "descriptor": data["landing"]}
    if kind == "ProjectionRequested":
        return fact(kind, page, inputs[0], {"revision": data["line"], "handler": page})
    if kind == "ReviewEvidenceAvailable":
        own = {"case": page, **{name: value for name, value in data.items() if name != "line"}}
        return fact(kind, item, key([inputs[0], own]), {**own, "revision": data["line"]})
    if kind == "JobReceiptObserved":
        ended = data.get("finished") and data["finished"][:-5] + "+00:00"
        seen = [dict(job=page, reason=why["reason"], level=why["level"], observedAt=ended,
                     source="collector" if why["reason"] == "outputs-unapplied" else "receipt") for why in data["reasons"]]
        return fact(kind, item, data["receipt"], {"job": page, "receipt": data["receipt"], "revision": data["line"], "observations": seen})
    if kind == "PrepareReview":
        payload = given(dict(source=data["line"], input=data["folder"], digest=data["contents"], plan=data["plan"], registration=data["registration"],
                             receipts=data["jobs"], handler=data["checker"], selectorQualifierSha256=data.get("selector"), brief=data.get("brief")))
        return {"schema": "itl-writer-event/v1", "kind": kind, "repository": repository, "aggregate": item, "command": event["id"],
                "generation": event["generation"], "payload": payload, "id": key([repository, kind, event["id"]])}
    if kind == "PagePublished":
        return fact("ViewPublished", item, data["submission"], {"revision": data["line"], "input": data["madeFrom"], "handler": page,
                                                                "requested": shown.all[inputs[0]]["event"]["data"]["line"], "files": data["files"]})
    if kind == "ReviewPublished":
        same = {name: data[name] for name in ("changes", "investigations", "files", "receipts", "registration", "submission") if name in data}
        return fact("ViewPublished", item, inputs[0], {**same, "revision": data["line"], "input": data["contents"], "handler": data["checker"],
                                                       "generation": event["generation"]})


class Shown:
    def __init__(self, all, name):
        self.all, self.event = all, all[name]["event"]


def compare(ledger, work, history, git=None):
    wrong, checked, records = Counter(), Counter(), Records(git)

    def same(what, expected, actual):
        checked[what] += 1
        wrong[what] += encoded(expected) != encoded(actual)

    read, names = ledger.db.execute, history.names
    chosen = {row["command"] for row in read("SELECT command FROM selections")}
    shown = {event["event"]["id"]: event for event in work.events()}
    timeless, more, alone, samples = Counter(), Counter(), Counter(), {name: Counter() for name in ("run", "commit", "command")}
    # Count conversions once at import. Re-reading the events for comparison
    # must leave the import report unchanged.
    for id, document in history.events:
        name = names[id]
        kind, item, causes, actor, data = history.new(id, document)
        found = shown[name]["event"]
        same("events", [kind, item, sorted(names.get(cause, cause) for cause in causes), actor, data, history.occurred(id, document), document.get("generation")],
             [found["kind"], found["item"], found["inputs"], found["actor"], found["data"], found.get("occurred"), found.get("generation")])
        timeless["occurred" in found] += 1
        alone[kind] += not found["inputs"]
        if git and (made := old(Shown(shown, name), records, document["repository"])):
            if document["kind"] == "PrepareReview" and document["payload"].get("brief", "") is None:
                made["payload"]["brief"] = None  # The ledger spells out that there is none.
            same("ledger records made again from an event and Git", document, made)
        for lookup, value in looked_up(document).items():
            samples[lookup][value] += name == id
        if name != id:
            kept, command = history.known[name], shown[name]["command"]
            same("commands", [kept["state"], kept["generation"], name in chosen, history.notes.get((id, None))],
                 [command["state"], command["generation"], command["selected"], command["answer"]])
        same("deliveries", [[row["consumer"], row["state"], row["tries"], history.notes[id, row["consumer"]]] for row in history.deliveries[id]],
             [[c["consumer"], c["state"], c["try"], c["note"]] for c in shown[name]["consumers"]])
    ours = set(names.values())
    same("order of events", list(names.values()), [name for name in shown if name in ours])
    same("number of commands", len(history.known), sum("command" in event for event in shown.values()))
    items = {item["item"]: item for item in work.items()}
    for view in ledger.views_snapshot().values():
        id = view["payload"]["id"]
        same("latest views", names[id], items[shown[names[id]]["event"]["item"]]["latest"]["event"]["id"])
    for row in read("SELECT * FROM selections"):
        item = items[row["aggregate"]]
        same("selections", [row["generation"], row["command"]], [item["generation"], item["command"]["event"]["id"]])
    fields = ("outstanding", "observedThrough", "nextOutstanding", "settledThrough")
    progress = {row["consumer"]: row for row in work.status()["consumers"]}
    for row in ledger.consumer_progress():
        same("progress", [row[fields[0]], *(names.get(row[f]) for f in fields[1:])], [progress[row["consumer"]][f] for f in fields])
    # Check each of the earliest and most frequent keys once.
    for lookup, values in samples.items():
        for value in dict(values.most_common(60) + list(islice(values.items(), 60))):
            # A command is found by its own ID now, and what it caused by its input.
            expected = [names[event["id"]] for event in ledger.lookup(**{lookup: value}) if lookup != "command" or names[event["id"]] == event["id"]]
            actual = {event["event"]["id"]: event["event"]["kind"] for event in work.events(**{"input" if lookup == "command" else lookup: value})}
            wanted = set(expected)
            same(f"lookups by {lookup}", expected, [id for id in actual if id in wanted])
            more.update(kind for id, kind in actual.items() if id not in wanted)
    notes = Counter("no note" if note is None else "an event that existed" if note in ours else shown[note]["event"]["kind"] for note in history.notes.values())
    return {"compared": {what: {"checked": n, "different": wrong[what]} for what, n in checked.items()},
            "notes and answers became": dict(notes.most_common()), "found only now": dict(more.most_common()),
            "events without a time": timeless[False], "events with a time": timeless[True],
            "events without a cause": dict((+alone).most_common()), "reviews that somebody asked for": len(history.requests),
            "a value of ledger_kinds.toml became": dict(history.became.most_common())}


def looked_up(event):
    """The names the ledger's own lookups use."""
    payload = event.get("payload") if isinstance(event.get("payload"), dict) else {}
    first = lambda *values: next((v for v in values if v is not None), None)  # noqa: E731
    found = {"run": first(event.get("run"), payload.get("run")), "command": event.get("command"),
             "commit": first(event.get("after"), event.get("revision"), payload.get("target"))}
    return {name: value for name, value in found.items() if isinstance(value, str) and value}


def main():
    program, source = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        os.environ["XDG_STATE_HOME"] = str(base / "state")
        root = base / "repository"
        (root / ".git").mkdir(parents=True)
        (root / ".git/HEAD").touch()
        (root / ".itl/events").mkdir(parents=True)
        shutil.copy(LANDINGS, root / ".itl/events")
        shutil.copy(OTHERS, root / ".itl/events")
        itl = lambda *args: subprocess.run([program, "work", *args], cwd=root, check=True, stdout=subprocess.PIPE).stdout  # noqa: E731
        journal = Path(json.loads(itl("init"))["path"])
        itl("kinds", "update", "--by", "service:ledger-load")
        with Ledger(copy(source, base)) as ledger:
            work, begin = Work(root, program=str(program), by=service("ledger-load"), timeout=300), time.perf_counter()
            history = load(ledger, work)
            loaded = time.perf_counter() - begin
            result = compare(ledger, work, history, git=source.parents[1])
            total = ledger.db.execute("SELECT count(*), sum(length(payload)) FROM events").fetchone()
        size = sum(f.stat().st_size for f in journal.rglob("*") if f.is_file())
        print(json.dumps({"events": total[0], "eventBytes": total[1], "loadSeconds": round(loaded, 1), "journalBytes": size,
                          "ledgerBytes": source.stat().st_size, "audit": json.loads(itl("audit")), **result}, indent=1))
    sys.exit(any(row["different"] for row in result["compared"].values()))


if __name__ == "__main__":
    main()
