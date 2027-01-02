"""Read what pairs have handed over and what became of it, and keep one view of it in a folder of its own.

Shadow mode only. It writes nothing else, asks no model, tells nobody and never tries a landing. It is off unless a folder names this
repository in `mode.json`, which nothing here creates. A notification is only a hint: each look reads the journal and the writer again.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import re
import sys
import time

from engine.python import itl_work
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import WriterError
from factory.landing.landing_record import ASKED, CHAIN, REFUSED, Record
from factory.landing.writer_maintenance import exclusive, read, write
from factory.rules import pair_updates, pairs, watcher_collector as rules
from factory.services import pair_evidence as evidence

MODE, VIEW, COPY, ANSWERS = "mode.json", "view.json", "view-copy.json", "answers.json"
SUBMISSION = "land-candidate/"
LIMIT = 20_000  # commits beyond the line. More than that is no work of a pair
LIVENESS, PAUSE = 15.0, 5.0  # seconds: the longest and the shortest time between two looks


def now_ms():
    return time.time_ns() // 1_000_000


class Chain(Record):
    """The writer's record of every request to land. Unlike its other readers, this one leaves no note beside it."""

    def _note(self):
        pass


def beyond(authority, revisions, line):
    """By revision, its commits that the line doesn't have. One Git process reads them all. A revision that can't be read is left out."""
    def graph(names):
        said = authority.command("rev-list", "--parents", f"--max-count={LIMIT}", "--stdin", data="\n".join([*names, "^" + line, ""]).encode())
        rows = [row.split() for row in said.stdout.decode().splitlines()]
        return None if said.returncode or len(rows) == LIMIT else {commit: parents for commit, *parents in rows}

    def reach(found, revision):
        inside, todo = set(), [revision]
        while todo:
            one = todo.pop()
            if one in found and one not in inside:
                inside.add(one)
                todo += found[one]
        return frozenset(inside)

    revisions = sorted(set(revisions))
    if (found := graph(revisions)) is not None:
        return {r: reach(found, r) for r in revisions}
    alone = {r: graph([r]) for r in revisions}
    return {r: reach(found, r) for r, found in alone.items() if found is not None}


class Reader:
    """Looks at both sources. What it keeps between looks only saves time, so a new one gives the same answer."""
    ANCESTRY = 50_000  # answers of Git that it keeps, for those between two commits never change

    def __init__(self, root, repository, *, work=None, authority=None):
        self.repository = repository
        self.work, self.authority = work or itl_work.Work(root), authority or evidence.LocalAuthority(root)
        self.authority.ancestor = lru_cache(self.ANCESTRY)(self.authority.ancestor)
        self.chain, self.journal, self.open = Chain(self.authority), None, None

    def read(self):
        """Go on from what was read before if its last event is still in its place. A restored journal has another one there, or none."""
        if self.journal and self.journal.events:
            end = self.journal.events[-1]
            journal = evidence.journal(self.work, self.repository, replace(self.journal, seq=end.seq))
            try:
                if not journal.problem and evidence.select(evidence.ask(self.work, [{"show": end.id}], journal)[2][0], end.kind) == end:
                    return journal
            except (evidence.Moved, *evidence.UNREADABLE):
                pass
        return evidence.journal(self.work, self.repository)

    def look(self, last):
        journal = self.read()
        if not journal.problem:
            self.journal = journal
            try:
                self.open = pair_updates.prepare(journal)
            except ValueError:
                journal = replace(journal, problem="journal-inconsistent")
        for _ in range(2):
            sight = self.sight(journal, last)
            if sight.writer.problem != "writer-moved":
                break
        return journal, sight

    def sight(self, journal, last):
        if journal.problem:
            return rules.Sight(evidence.writer(self.authority, []))
        rounds, known, seen = rules.Rounds(journal.events), {i["revision"] for i in (last or {}).get("items", ())}, rules.baseline(last, journal)
        revisions = {h.revision for h in rounds.all} | known
        try:
            start = evidence.position(self.authority)
            head, open_, refused = self.requests(last)
            contains = beyond(self.authority, revisions | {r["data"]["candidate"] for r in open_}, start[0])
            outside = {r for r in revisions if contains.get(r) != frozenset()}
            # The writer's receipts only say something about what somebody still follows. For the rest, which grows for ever, Git is enough.
            followed = [h for h in rounds.all if h.revision in outside and not rounds.replaced(h)]
            asked = known | {h.revision for h in followed} | {h.revision for h in rounds.all if seen is not None and h.seq > seen}
            asked |= set(pairs.candidates(self.open.events))
            writer = evidence.writer(self.authority, sorted(asked), sorted({h.base for h in followed}))
            unrelated = {(h.base, h.revision) for h in followed if h.base not in contains.get(h.revision, (h.base,)) and not self.relates(h)}
            if not writer.problem and start != evidence.position(self.authority):
                writer = pairs.Writer(*start, problem="writer-moved")
        except evidence.UNREADABLE:
            return rules.Sight(pairs.Writer("", "", problem="writer-unavailable"))
        requests = {r: rules.Request("refused", *why) for r, why in refused.items() if r in outside}
        attempts = defaultdict(list)  # several processes can ask for one attempt
        for row in open_:
            attempts[row["data"]["attempt"]].append(row)
        for rows in attempts.values():
            request, data = rules.Request("interrupted" if self.chain.gone(rows) else "asked", moment(rows[0])), rows[0]["data"]
            brings = {data["submission"].removeprefix(SUBMISSION), *contains.get(data["candidate"], ())}
            requests.update({r: request for r in brings & outside})
        others = tuple(pairs.Inclusion(r, "outside" if contains[r] else "included") for r in sorted(revisions - asked) if r in contains)
        return rules.Sight(replace(writer, results=writer.results + others), {r: contains[r] for r in outside if r in contains},
                           frozenset(unrelated), requests, record=head)

    def relates(self, h):
        """Whether the base is an ancestor. If one of the two can't be read, that harms nobody else."""
        try:
            return self.authority.ancestor(h.base, h.revision)
        except evidence.UNREADABLE:
            return False

    def requests(self, last):
        """The end of the writer's record, its open requests, and the last refusal of each revision that nothing has answered since."""
        if not self.authority.ref(CHAIN):
            return None, [], {}
        after, refused = (last or {}).get("record"), {i["revision"]: i["refused"] for i in (last or {}).get("items", ()) if i["refused"]}
        try:
            said = self.chain.read(after)
        except WriterError:  # the record was restored or started again since then
            said, refused = self.chain.read(), {}
        for row in said["records"]:
            name = row["data"].get("submission", "")
            if name.startswith(SUBMISSION):
                refused.pop(name.removeprefix(SUBMISSION), None)
                if row["kind"] == REFUSED:
                    refused[name.removeprefix(SUBMISSION)] = [moment(row), row["data"]["reason"]]
        return said["head"], [r for r in said["open"] if r["kind"] == ASKED], refused


def moment(row):
    return int(datetime.fromisoformat(row["occurred"]).timestamp() * 1000) if "occurred" in row else 0


def repository(root):
    """The ID of its shared journal. None if there is none, or if nobody can read it just now."""
    try:
        name = (pairing.common_dir(root) / "itl/repository").read_text().strip()
    except (OSError, ValueError, Problem):
        return None
    return name if re.fullmatch("[0-9a-f]{32}", name) else None


class Off(Problem):
    """Nobody has switched it on for this repository and folder."""


class Collector:
    """One view in one folder. Only one process at a time looks for it."""

    def __init__(self, root, folder, *, clock=now_ms, reader=None):
        self.root, self.folder, self.clock = root, Path(folder), clock
        self.reader = reader or Reader(root, self.allowed())

    def allowed(self):
        """The journal that the switch names, unless it is another repository's. Read before each look, so that it also stops a loop.
        If nobody can tell whose it is, the look itself finds the journal unavailable."""
        try:
            mode = read(self.folder / MODE)
        except (OSError, ValueError):
            mode = None
        name = mode.get("repository") if type(mode) is dict else None
        if not re.fullmatch("[0-9a-f]{32}", str(name)) or mode != dict(mode="shadow", repository=name) or repository(self.root) not in (name, None):
            raise Off(f"the collector is off. {self.folder / MODE} doesn't switch on shadow mode for this repository")
        return name

    def last(self):
        """The view, or its copy. Without either the next look starts from the journal and the writer alone."""
        for name in (VIEW, COPY):
            try:
                if view := rules.intact(read(self.folder / name), self.reader.repository):
                    return view
            except (OSError, ValueError):
                pass

    def answers(self):
        """What other parts say. So far that is only an invented file. The rules decide what a missing or a broken one means."""
        try:
            return read(self.folder / ANSWERS, {})
        except (OSError, ValueError):
            return None

    def look(self):
        if self.allowed() != self.reader.repository:
            raise Off("the collector is off. This repository has another shared journal now")
        try:
            with exclusive(self.folder / "lock", wait=False):
                last = self.last()
                journal, sight = self.reader.look(last)
                view = rules.collect(journal, replace(sight, answers=self.answers()), self.clock(), last)
                for name in (COPY, VIEW):
                    write(self.folder / name, view)
                return view
        except BlockingIOError:
            raise Problem("another look is using this folder") from None


# The loop

def loaded(root):
    """The files of this process's own code, by what it has imported. A list that somebody keeps misses the next module that moves."""
    files = {getattr(m, "__file__", None) for m in list(sys.modules.values())}
    return {f: hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files if f and Path(f).is_relative_to(root)}


@contextmanager
def hints(collector):
    """Wake on a write to the journal or to the writer's ledger. A lost or late one costs at most LIVENESS seconds."""
    from factory.operational import wake
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    with wake.watch(state / "itl/repositories" / collector.reader.repository / "ends",
                    [collector.reader.authority.directory / "events.sqlite"]) as wait:
        yield wait


def follow(collector, *, arm=hints, sleep=time.sleep, code=lambda: None):
    """Yield a view after each hint, at each deadline and at least every LIVENESS seconds. Ends once its own code has changed."""
    before = code()
    while True:
        with arm(collector) as wait:  # armed before the look, so that a change during it is not lost
            view = collector.look()
            now = code()
            if before is not None and any(now.get(f) != digest for f, digest in before.items()):
                return
            before = now
            yield view
            left = LIVENESS if view["next"] is None else min(LIVENESS, max(0.0, (view["next"] - collector.clock()) / 1000))
            sleep(min(PAUSE, left))
            if left > PAUSE:
                wait(left - PAUSE)


# In words

SAYS = {"land": "Look at these, in this order", "landing": "A landing without an answer", "held": "On hold, only the user can lift it",
        "uncertain": "Reconcile", "moved-on": "Reviewed, then the worker went on", "review-only": "Reviewed without a handoff",
        "blocked": "Blocked", "missing-review": "Confirm the earlier review by hand"}


def summary(view, path):
    """Short enough for one screen. The file has everything."""
    items, cut = {i["id"]: i for i in view["items"]}, view["boundary"]
    count = Counter(i["disposition"] for i in view["items"])
    trouble = [why for why in view["sources"].values() if why not in rules.CALM]
    lines = [f"Outstanding revisions · shadow · journal #{cut['seq']} · line {(cut['line'] or 'unknown')[:12]}",
             ", ".join(f"{n} {word}" for word, n in sorted(count.items())) or ("Unknown." if trouble else "None.")]
    if trouble:
        lines.append("Not confirmed just now: " + ", ".join(trouble))
    decisions = sorted(view["decisions"], key=lambda d: (d["kind"] != "land", not d["new"], d["since"]))
    kinds = dict.fromkeys(d["kind"] for d in decisions if d["kind"] in SAYS)  # a failed source is named above
    for kind in kinds:
        rows = [d for d in decisions if d["kind"] == kind]
        named = [f"{items[i]['team']}/{items[i]['round']} {items[i]['revision'][:12]}" for d in rows for i in d["items"] if i in items]
        more = f" and {len(named) - 3} more" if len(named) > 3 else ""
        why = ", ".join(dict.fromkeys(why for d in rows for why in d["says"]))
        lines.append(f"{SAYS[kind]} ({why}): {', '.join(named[:3])}{more}")
    if not decisions:
        lines.append("Nothing needs a decision.")
    lines.append(f"Not checked here: {', '.join(view['unchecked'])}. " * bool(view["unchecked"]) + "Nothing in this view permits a landing.")
    lines.append(f"Everything: {path}")
    return lines


def details(view):
    """One line for each open revision and for each routine outcome that the view still has."""
    def name(row):
        return f"{row['team']}/{row['round']}  {row['revision']}  {row['disposition']}"
    yield from (f"{name(i)}  {', '.join(i['reasons'])}".rstrip() for i in view["items"])
    if view["routine"]:
        yield "Settled without anybody"
        yield from (name(row) + f"  {datetime.fromtimestamp(row['at'] / 1000, timezone.utc):%Y-%m-%d %H:%M UTC}" for row in view["routine"])
