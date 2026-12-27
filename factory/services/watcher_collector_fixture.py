"""Invented pairs, an invented writer and a clock that only its owner moves. Nothing here reads a real journal or repository."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from statistics import median

from factory.base.refs import key
from factory.rules import pairs, watcher_collector as collector
from factory.rules.pairs import Binding, Fact, Inclusion, Journal, Writer

SECOND, MINUTE = 1000, 60_000
START = 1_800_000_000_000


def sha(name):
    return hashlib.sha1(b"invented " + name.encode()).hexdigest()


class Story:
    """What happened, in order. `look` gives the collector's view of it, and nobody else ever sees it."""

    def __init__(self):
        self.now, self.events, self.bindings = START, [], {}
        self.parents, self.names, self.line, self.receipts = {}, {}, "", {}
        self.requests, self.answers, self.excluded, self.unreadable, self.trouble = {}, {}, [], set(), {}
        self.line = self.commit("line")

    # Git

    def commit(self, name, *parents):
        made = sha(name)
        self.parents[made] = [self.names.get(p, p) for p in parents]
        self.names[name] = made
        return made

    def reach(self, revision):
        found, todo = set(), [revision]
        while todo:
            if (one := todo.pop()) not in found:
                found.add(one)
                todo += self.parents[one]
        return found

    # The pairs' journal

    def add(self, kind, member, **facts):
        seq = len(self.events) + 1
        e = Fact(seq, key(["invented", seq])[:32], kind, member, self.now, **facts)
        if kind == "PairAssigned":
            e = replace(e, id=member)
        self.events.append(e)
        return e

    def join(self, seat, role, team, name):
        member = key(["assignment", seat, team, name, len(self.events)])
        self.add("PairAssigned", member, actor="session/" + seat, seat=seat, role=role, team=team, round=name)
        self.bindings[member] = Binding(member, True, 1, "session/" + seat, active_generation=1)
        return member

    def pair(self, team, name="one", reviewers=1):
        return Pair(self, team, name, reviewers)

    # The writer

    def land(self, revision, receipt="accepted"):
        """The invented writer brings a revision in with a merge. Its receipt names only what somebody asked for."""
        revision = self.names.get(revision, revision)
        self.requests.pop(revision, None)
        if revision in self.reach(self.line):
            receipt = receipt and "satisfied"
        else:
            self.line = self.commit(f"merge {len(self.names)}", self.line, revision)
        if receipt:
            self.receipts[revision] = receipt

    def place(self, revision):
        inside, receipt = revision in self.reach(self.line), self.receipts.get(revision)
        return Inclusion(revision, (receipt or "indirect") if inside else "conflict" if receipt else "outside")

    # One look

    def journal(self):
        return Journal("d" * 32, key(["head", len(self.events), sorted(map(repr, self.bindings.values()))]), len(self.events), tuple(self.events),
                       tuple(self.bindings.values()), problem=self.trouble.get("journal", ""))

    def sight(self):
        named = sorted(self.names.values())
        bases = {e.base for e in self.events if e.base}
        replaced = tuple(b for b in bases if any(old in self.reach(b) for old in self.excluded))
        writer = Writer(self.line, sha("journal"), tuple(map(self.place, named)), replaced_bases=replaced)
        if "writer" in self.trouble:
            return collector.Sight(Writer("", "", problem=self.trouble["writer"]), answers=self.answers)
        inside = self.reach(self.line)
        contains = {r: frozenset(self.reach(r) - inside) for r in named if r not in inside and r not in self.unreadable}
        return collector.Sight(writer, contains, frozenset((e.base, e.revision) for e in self.events if e.base and e.revision
                                                           and e.base not in self.reach(e.revision)), dict(self.requests), self.answers)

    def look(self, last=None, terms=collector.Terms()):
        return json.loads(json.dumps(collector.collect(self.journal(), self.sight(), self.now, last, terms)))  # as its file has it

    def wait(self, milliseconds):
        self.now += milliseconds
        return self


class Pair:
    def __init__(self, story, team, name, reviewers):
        self.story, self.team, self.name = story, team, name
        self.worker = story.join(team + "-W", "worker", team, name)
        self.reviewers = [story.join(f"{team}-R{n or ''}", "reviewer", team, name) for n in range(reviewers)]

    def report(self, member, state, revision="", base="", phase="part"):
        names = self.story.names
        owner = self.story.bindings[member].owner
        return self.story.add("PairHandoff", member, actor=owner, state=state, phase=phase, revision=names.get(revision, revision),
                              base=names.get(base, base), report=True)

    def hand(self, revision, base="line", phase="part"):
        if revision not in self.story.names:
            self.story.commit(revision, base)
        return self.report(self.worker, "handoff", revision, base, phase)

    def review(self, revision, base="line", phase="part", by=0):
        return self.report(self.reviewers[by], "reviewed", revision, base, phase)

    def work(self, phase="next"):
        return self.report(self.worker, "working", phase=phase)

    def ready(self, revision, base="line", phase="part"):
        self.hand(revision, base, phase)
        for n in range(len(self.reviewers)):
            self.review(revision, base, phase, n)
        return self

    def close(self):
        for member in [self.worker, *self.reviewers]:
            self.report(member, "closed")
            self.story.bindings[member] = Binding(member, False)


def play(arrivals, terms, *, landing=MINUTE, urgent=(), lost=()):
    """Let revisions become ready at these times. Somebody else lands what is proposed, one after the other, LANDING apart.
    Each pair hands over two minutes before its review. A LOST notification is made good by the next regular look."""
    story, view, last_look = Story(), None, 0
    steps = []
    for n, (at, base) in enumerate(arrivals):
        pair, name, base = story.pair(f"T{n}"), f"rev-{n}", "line" if base is None else f"rev-{base}"
        story.commit(name, base)
        steps += [(at, lambda pair=pair, name=name, base=base: pair.hand(name, base), n in lost),
                  (at + 2 * MINUTE, lambda pair=pair, name=name, base=base: pair.review(name, base), n in lost)]
    for at, row in urgent:
        row = dict(row, at=START + at + 2 * MINUTE, approved=True, evidence="invented")
        row.update(revision=story.names[f"rev-{row['revision']}"] if "revision" in row else None)
        steps.append((at + 2 * MINUTE, lambda row=row: story.answers.setdefault("hurry", []).append(row), False))
    steps.sort(key=lambda s: s[0])
    ready, proposed, landed, groups, hints, flying = {}, {}, {}, {}, 0, None
    while steps or flying or any(i["disposition"] == "ready" for i in view["items"]):
        # The next moment at which anybody looks: a notification, a deadline or a landing, and else the regular look.
        moments = [START + at + (15 * SECOND if lost_one else SECOND) for at, _, lost_one in steps[:1]]
        moments += [t for t in (view and view["next"], flying and flying[1]) if t]
        story.now = min(moments)
        while steps and START + steps[0][0] < story.now:
            at, act, lost_one = steps.pop(0)
            now, story.now = story.now, START + at
            act()
            story.now, hints = now, hints + (not lost_one)
        if flying and flying[1] <= story.now:
            story.land(flying[0])
            landed[flying[0]], flying, hints = story.now, None, hints + 1
        view = story.look(view, terms)
        items = {i["id"]: i for i in view["items"]}
        ready.update({i["revision"]: i["since"] for i in view["items"] if i["disposition"] == "ready"})
        due = [g for g in view["proposals"] if g["state"] == "due"]
        for g in due:
            groups.setdefault(g["id"], len(g["members"]))
            for m in g["open"]:
                proposed.setdefault(items[m]["revision"], story.now)
        if not flying and due:
            flying = items[due[0]["open"][0]]["revision"], story.now + landing
    ages, waits = ([(when[r] - ready[r]) / SECOND for r in ready] for when in (landed, proposed))
    return dict(revisions=len(ready), groups=list(groups.values()), proposed=(median(waits), max(waits)), landed=(median(ages), max(ages)),
                notifications=hints, **view["counts"])


SCENES = {
    "one every 15 minutes": dict(arrivals=[(n * 15 * MINUTE, None) for n in range(8)]),
    "seven within half a minute": dict(arrivals=[(n * 5 * SECOND, None) for n in range(7)]),
    "one every 75 seconds": dict(arrivals=[(n * 75 * SECOND, None) for n in range(24)], lost=range(0, 24, 5)),
    "a chain of four": dict(arrivals=[(n * 20 * SECOND, n - 1 if n else None) for n in range(4)]),
    "two, and approved work waits for the second": dict(arrivals=[(0, None), (30 * SECOND, None)],
                                                       urgent=[(40 * SECOND, dict(reason="dependency", revision=1))]),
    "two, and an approved flush": dict(arrivals=[(0, None), (30 * SECOND, None)], urgent=[(45 * SECOND, dict(reason="flush"))]),
}
TERMS = {"two minutes or three": collector.Terms(), "each at once": collector.Terms(wait=0), "half an hour": collector.Terms(wait=30 * MINUTE, enough=99)}


def compare():
    """The same arrivals under the trial settings, without any waiting and with a half-hour window."""
    return {(scene, name): play(terms=terms, **facts) for scene, facts in SCENES.items() for name, terms in TERMS.items()}


def example():
    """One due group of two revisions, one after the other, and one revision that waits for its review. For the parts that build on it."""
    story = Story()
    story.pair("Ash").ready("ash-1")
    story.pair("Birch").ready("birch-1", "ash-1")
    story.pair("Cedar").hand("cedar-1")
    return story.wait(2 * MINUTE).look()


if __name__ == "__main__":
    print("| Arrivals | Settings | Groups | Proposed after, median and longest | On the line after | Told | Not repeated | Notifications |")
    print("|---|---|---|---|---|---|---|---|")
    for (scene, name), r in compare().items():
        print(f"| {scene} | {name} | {'+'.join(map(str, r['groups']))} | {r['proposed'][0]:.0f} s, {r['proposed'][1]:.0f} s "
              f"| {r['landed'][0]:.0f} s, {r['landed'][1]:.0f} s | {r['notices']} | {r['suppressed']} | {r['notifications']} |")
