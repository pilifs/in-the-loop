"""Every revision that a pair has handed over and the line doesn't have: where it stands, what to look at next, who is needed.

No reads, effects or implicit clock. The journal, the writer, the ancestry, the answers of other parts and the last view all come in.
A notification only says when to look. Nothing in here says that a revision may land.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field, replace
from itertools import groupby

from factory.base.refs import full_sha, key
from factory.base.pairing import word
from factory.base.problem import Problem
from factory.rules import pair_updates, pairs

SCHEMA = "factory.watcher.collector/v1"
POLICY = "watcher-collector/1"
FRESH = 60_000  # milliseconds that an answer about holds counts
GRACE = {"source": 60_000, "landing": 60_000}  # what often settles by itself is in the view at once, and told only after this
ROUTINE = 100  # outcomes that a view keeps
LANDED = (*pairs.INCLUDED, "included")  # the last one is on the line, and nobody has asked the writer how
CLOSED = (*LANDED, "superseded", "dropped")
# Something else in the view asks for these already, or the pair goes on by itself.
QUIET = ("needs-", "verdict-changes", "review-unmatched", "review-partial")
LASTING = ("conflict", "checks", "owner")  # refusals that the same request won't get past
CALM = ("ok", "not-connected")


@dataclass(frozen=True)
class Terms:
    """Trial settings in milliseconds. So far only an isolated comparison has used them."""
    wait: int = 120_000  # a group closes this long after its oldest revision was ready
    enough: int = 3  # or with this many revisions
    overdue: int = 600_000  # when a due group or an unanswered landing is told once more


@dataclass(frozen=True)
class Request:
    """What the writer's record has open about landing a revision."""
    state: str  # asked, interrupted (whoever asked has ended) or refused
    at: int = 0
    reason: str = ""


@dataclass(frozen=True)
class Sight:
    """One look at everything outside the journal. What could not be read is missing, never guessed."""
    writer: pairs.Writer
    contains: dict = field(default_factory=dict)  # by revision: its commits that the line doesn't have, itself included
    unrelated: frozenset = frozenset()  # (base, revision) where the base isn't an ancestor
    requests: dict = field(default_factory=dict)  # by revision
    answers: dict | None = field(default_factory=dict)  # from other parts, see ANSWERS. None if they can't be read
    record: str | None = None  # how far the writer's record was read


@dataclass(frozen=True)
class Handed:
    """One scope in one round. It has no assignment and no handoff if only a reviewer named it."""
    team: str
    round: str
    phase: str
    base: str
    revision: str
    assignment: str = ""
    handoff: str = ""
    seq: int = 0
    since: int = 0  # when the last report arrived that it needed
    reviews: tuple = ()  # the first report of each reviewer that stood by it for as long as the worker did
    earlier: tuple = ()  # other reviews of the same scope
    evidence: str = ""  # stays the same when somebody only repeats a report

    @property
    def scope(self):
        return self.team, self.round, self.phase, self.base, self.revision

    @property
    def id(self):
        return key(["outstanding", self.assignment, *self.scope])


# History

def _target(e, state):
    if e.kind == "PairHandoff" and e.state == state and e.revision and e.revision != e.base:
        return e.phase, e.base, e.revision


def _standing(reports, target, after, until):
    first = None
    for e in reports:
        if after < e.seq < until:
            first = (first or e) if _target(e, "reviewed") == target else None
    return first


def handed(events):
    """Read all of history, in either reporting order, so that a revision stays known after its worker has moved on."""
    seats = {e.id: e for e in events if e.kind == "PairAssigned"}
    reports, reviewers, reviewed = defaultdict(list), defaultdict(list), defaultdict(list)
    for e in events:
        if e.kind == "PairAssigned" and e.role == "reviewer":
            reviewers[e.team, e.round].append(e.id)
        elif e.kind == "PairHandoff" and e.state != "closed":
            reports[e.member].append(e)
            seat = seats[e.member]
            if seat.role == "reviewer" and (target := _target(e, "reviewed")):
                reviewed[seat.team, seat.round, *target].append(e)
    found = []
    for member, seat in seats.items():
        if seat.role != "worker":
            continue
        name = seat.team, seat.round
        runs = [(target, list(run)) for target, run in groupby(reports[member], lambda e: _target(e, "handoff"))]
        # Only its last unbroken run of reports counts for a scope. A review from before that has to be confirmed by somebody.
        for n in {target: n for n, (target, _) in enumerate(runs) if target}.values():
            target, run = runs[n]
            after = runs[n - 1][1][-1].seq if n else 0
            until = runs[n + 1][1][0].seq if n + 1 < len(runs) else float("inf")
            stood = {who: e for who in reviewers[name] if (e := _standing(reports[who], target, after, until))}
            others = [e for e in reviewed.pop((*name, *target), ()) if not (e.member in stood and stood[e.member].seq <= e.seq < until)]
            reviews = tuple(sorted(e.id for e in stood.values()))
            found.append(Handed(*name, *target, member, run[-1].id, run[-1].seq, max(e.at for e in [run[0], *stood.values()]),
                                reviews, tuple(e.id for e in others), key([run[0].id, reviews])))
    for scope, rows in reviewed.items():
        ids = tuple(e.id for e in rows)
        found.append(Handed(*scope, seq=rows[-1].seq, since=rows[0].at, earlier=ids, evidence=key(ids)))
    return sorted(found, key=lambda h: h.seq)


class Rounds:
    """What the journal alone says about all of these."""

    def __init__(self, events):
        self.all, self.peers = handed(events), defaultdict(list)
        self.closed = {e.member for e in events if e.kind == "PairHandoff" and e.state == "closed"}
        for h in self.all:
            self.peers[h.team, h.round].append(h)

    def later(self, h):
        """What this round handed over after it. Another worker's handoffs count only once this worker has closed."""
        return [o for o in self.peers[h.team, h.round] if o.assignment and o.seq > h.seq
                and (o.assignment == h.assignment or not h.assignment or h.assignment in self.closed)]

    def replaced(self, h):
        """Whether its worker has handed over another one for the same phase. Nobody can replace what only a reviewer named."""
        return bool(h.assignment) and any(o.phase == h.phase for o in self.later(h))


def baseline(last, journal):
    """How far the last view had read this journal. None if there is none, or if a restored journal has something else in that place."""
    cut = last["boundary"] if last else {}
    return cut["seq"] if cut.get("event") and any(e.id == cut["event"] for e in journal.events) else None


# What other parts say

def _rows(said):
    if type(said) is not list:
        raise TypeError("rows have to be a list")
    return said


def _holds(said):
    return type(said["at"]) is int and all(full_sha(r["revision"]) if "revision" in r else word(r["team"]) and word(r["round"])
                                           for r in _rows(said["rows"]))


def _verdicts(said):
    return (all(word(v["handoff"]) and full_sha(v["revision"]) and word(v["disposition"]) and v["scope"] and type(v["nextCheck"]) is bool
                for v in _rows(said)) and len({v["handoff"] for v in said}) == len(said))


def _hurry(said):
    return all(type(h["at"]) is int and type(h["approved"]) is bool and "evidence" in h
               and (h["reason"] == "flush" or h["reason"] == "dependency" and full_sha(h["revision"])) for h in _rows(said))


ANSWERS = {"holds": _holds, "verdicts": _verdicts, "hurry": _hurry,
           "editions": lambda said: all(type(v) is str and v for v in [*said, *said.values()]),
           "dropped": lambda said: all(full_sha(r["revision"]) and r["evidence"] for r in _rows(said))}


def answered(given, last, now):
    """What other parts say, and what is wrong with it. If an answer is missing, broken or old, the last good one stays and can
    only grow, and nothing goes on because of it. A part that never answered is simply not connected."""
    before, trouble = (last or {}).get("answers", {}), None
    try:
        said = {name: part for name, part in given.items() if name in ANSWERS}
        if not all(ANSWERS[name](part) for name, part in said.items()):
            raise ValueError("an answer in the wrong form")
    except (KeyError, TypeError, AttributeError, ValueError, Problem):
        return before, "answers-unreadable"
    if before.keys() - said.keys():
        trouble = "answers-missing"
    elif "holds" in said and not (said["holds"].get("complete") is True and 0 <= now - said["holds"]["at"] <= FRESH):
        trouble = "holds-stale"
    if trouble and "holds" in before:
        rows = before["holds"]["rows"]
        said["holds"] = dict(before["holds"], rows=[*rows, *(r for r in said.get("holds", {}).get("rows", ()) if r not in rows)])
    return {**before, **said} if trouble else said, trouble


# Where each revision stands

class Look(Rounds):
    """The facts of one look, and what they say about each handoff. The desk decides which reports still count."""

    def __init__(self, journal, sight, now, answers, doubt):
        super().__init__(journal.events)
        self.sight, self.writer, self.answers, self.doubt = sight, sight.writer, answers, doubt
        self.repository = journal.repository
        desk = pairs.evaluate(pair_updates.prepare(journal), self.writer, now)
        self.rounds = {(r["team"], r["round"]): r for r in desk["rounds"]}
        self.places = {r.incoming: r.state for r in self.writer.results}
        self.verdicts = {v["handoff"]: v for v in self.answers.get("verdicts", ())}
        self.dropped = {r["revision"] for r in self.answers.get("dropped", ())}
        self.reviewers = defaultdict(list)
        for e in journal.events:
            if e.kind == "PairAssigned" and e.role == "reviewer":
                self.reviewers[e.team, e.round].append(e.id)

    def inside(self, h):
        return self.sight.contains.get(h.revision, frozenset())

    def carrier(self, h):
        """The last handoff of this round that contains it and still counts."""
        return next((o for o in reversed(self.later(h)) if h.revision in self.inside(o) and not self.replaced(o)
                     and o.revision not in self.dropped), None)

    def seats(self, h, role):
        row = self.rounds.get((h.team, h.round))
        return [p for p in row["seats"] if p["role"] == role and p["active"] is not False] if row else []

    def current(self, h):
        workers = self.seats(h, "worker")
        said = workers[0]["progress"] or {} if len(workers) == 1 else {}
        return (bool(said) and workers[0]["assignment"] == h.assignment and workers[0]["active"] is True and said["state"] == "handoff"
                and tuple(said.get(k, "") for k in ("phase", "base", "revision")) == (h.phase, h.base, h.revision))

    def findings(self, h):
        """What speaks about a revision, the weightiest first. The first word is where it stands."""
        place, request, row = self.places.get(h.revision, "unknown"), self.sight.requests.get(h.revision), self.rounds.get((h.team, h.round))
        if place in LANDED and h.base not in self.writer.replaced_bases:
            yield place, ""
            return
        if self.writer.problem:  # Nothing closes while the writer can't be asked.
            yield "uncertain", self.writer.problem
        if h.revision in self.dropped:
            yield "dropped", ""
        if request and request.state != "refused":
            yield ("in-flight", "landing-asked") if request.state == "asked" else ("uncertain", "landing-interrupted")
        if self.replaced(h) or h.assignment and not h.reviews and self.carrier(h):
            yield "superseded", ""
        if not self.writer.problem and place != "outside":
            yield "uncertain", "writer-unknown" if place == "unknown" else "writer-conflict"
        elif not self.writer.problem and (not self.inside(h) or h.base in self.writer.unknown_bases):
            yield "uncertain", "ancestry-unknown"
        workers = self.seats(h, "worker")
        if any(p["assignment"] == h.assignment for p in workers):
            yield from (("uncertain", gap) for gap in row["problems"] if not gap.startswith("writer-"))
            if len(workers) > 1:
                yield "uncertain", "two-workers"
        if self.held(h):
            yield "held", "hold"
        current = self.current(h)
        if not h.assignment:
            yield "review-only", "no-handoff"
        elif not current:
            yield "moved-on", "worker-closed" if h.assignment in self.closed else "worker-resumed"
        yield from self.obstacles(h, request)
        if current:
            yield from (("blocked", "reported-" + p["progress"]["state"]) for p in row["seats"]
                        if p["active"] and p["current"] and (p["progress"] or {}).get("state") in ("blocked", "incomplete"))
            if row["review"]["state"] != "observed-match":
                yield "missing-review", "review-" + row["review"]["state"]
            if "verdicts" in self.answers and (said := self.verdict(h)) != "clear":
                yield "blocked", "verdict-" + said
        if self.doubt:
            yield "blocked", self.doubt
        yield "ready", ""

    def held(self, h):
        rows = self.answers.get("holds", {}).get("rows", ())
        return any(r.get("revision") in {h.revision, *self.inside(h)} or (r.get("team"), r.get("round")) == (h.team, h.round) for r in rows)

    def obstacles(self, h, request):
        if h.base in self.writer.replaced_bases:
            yield "blocked", "replaced-base"
        elif (h.base, h.revision) in self.sight.unrelated:
            yield "blocked", "unrelated-base"
        elif h.base in self.inside(h) and not any(o.revision != h.revision and o.revision in self.inside(h) and h.base in self.inside(o)
                                                  for o in self.all):
            yield "blocked", "private-base"
        if request and request.state == "refused" and request.reason in LASTING:
            yield "blocked", "refused-" + request.reason

    def verdict(self, h):
        said = self.verdicts.get(h.handoff)
        if not said:
            return "missing"
        if any(said[name] != value for name, value in self.shared(h).items() if name in said):
            return "stale"
        return "incomplete" if said["disposition"] == "clear" and not said["nextCheck"] else said["disposition"]

    def edition(self, h):
        return self.answers.get("editions", {}).get(h.assignment)

    def digest(self, h):
        return key(dict(team=h.team, round=h.round, phase=h.phase, base=h.base, edition=self.edition(h)))

    def shared(self, h):
        """What all parts of the watcher call one scope. They have expectedLine too, but a review stays good when the line moves on."""
        active = [p["assignment"] for p in self.seats(h, "reviewer")]
        return dict(version=1, repository=self.repository, team=h.team, round=h.round, phase=h.phase, base=h.base, revision=h.revision,
                    edition=self.edition(h), scope=self.digest(h), assignment=h.assignment or None,
                    reviewers=sorted(active or self.reviewers[h.team, h.round]), handoff=h.handoff or None)

    def item(self, h):
        found, carrier, request = list(self.findings(h)), self.carrier(h), self.sight.requests.get(h.revision)
        return dict(
            self.shared(h), expectedLine=self.writer.line or None, evidence=key([self.digest(h), h.evidence]), disposition=found[0][0],
            reasons=list(dict.fromkeys(why for _, why in found if why)), id=h.id, seq=h.seq, since=h.since, reviews=list(h.reviews),
            earlierReviews=list(h.earlier), carriedBy=carrier.id if carrier else None, asked=request.at if request and request.state != "refused" else None,
            open=bool(self.seats(h, "worker")) and (bool(h.assignment) or not self.later(h)),  # its worker can still take it up
            refused=[request.at, request.reason] if request and request.state == "refused" else None)


def first(items):
    """Of several that name the same revision, the one that was ready first. It stands for all of them."""
    return min((i for i in items if i["disposition"] == "ready"), key=lambda i: (i["eligible"], i["id"]), default=None)


def relate(items, contains):
    """What has to land first, and who names the same revision. One that can't go holds up only those that contain it."""
    items = sorted(items, key=lambda i: (len(contains.get(i["revision"], ())), i["seq"]))
    for i in items:
        if i["disposition"] in CLOSED:  # It only matters to those that contain it. There can be very many.
            continue
        inside, below = contains.get(i["revision"], frozenset()), defaultdict(list)
        for o in items:
            if o is not i and (o["revision"] in inside or o["revision"] == i["revision"]):
                below[o["revision"]].append(o)
        same = below.pop(i["revision"], [])
        i.update(sameRevision=[o["id"] for o in same], contains=[o["id"] for rows in below.values() for o in rows], after=[], eligible=i["since"])
        i["reasons"] += ["needs-" + o["id"][:12] for o in same if o["disposition"] in ("held", "blocked")]
        for rows in below.values():
            if parent := first(rows):  # Somebody else can hand over the same one later. That changes nothing here.
                i["after"].append(parent["id"])
                i["eligible"] = max(i["eligible"], parent["eligible"])
                continue
            for o in rows:
                state, foreign = o["disposition"], (o["team"], o["round"]) != (i["team"], i["round"])
                if state == "dropped" or state == "superseded" and foreign and not o["carriedBy"]:
                    i["reasons"].append("contains-" + state)
                elif foreign or state in ("held", "in-flight"):
                    i["reasons"].append("needs-" + (o["carriedBy"] if state == "superseded" else o["id"])[:12])
        if i["disposition"] == "ready" and i["reasons"]:
            i["disposition"] = "blocked"
    needed = {why for i in items for why in i["reasons"] if why.startswith("needs-")}
    for i in items:
        i["holdsUp"] = "needs-" + i["id"][:12] in needed
    return items


# Groups

def closing(group, urgent, terms):
    """A group closes some time after its oldest became ready, with enough revisions, or at once if somebody has approved that, with
    evidence. This changes when to look and grants nothing."""
    start, ready = group[0]["eligible"], {i["revision"]: i["eligible"] for i in group}
    due = [(start + terms.wait, "waited", None)]
    if len(ready) == terms.enough:
        due.append((max(ready.values()), "enough", None))
    for h in (h for h in urgent if h["approved"] and h["evidence"]):
        if h["reason"] == "flush" and h["at"] >= start:
            due.append((h["at"], "flush", h["evidence"]))
        elif h["reason"] == "dependency" and h["revision"] in ready:
            due.append((max(h["at"], ready[h["revision"]]), "dependency", h["evidence"]))
    return dict(zip(("at", "reason", "evidence"), min(due, key=lambda d: d[0])))


def groups(ready, urgent, now, terms=Terms()):
    """Split the ready ones, oldest first, by when they became ready and never by when somebody looked. A late look and a repeated
    one give the same groups, and a later arrival can't move an earlier deadline."""
    split, due = [], None
    for i in sorted(ready, key=lambda i: (i["eligible"], len(i["contains"]), i["seq"])):
        if not split or due["at"] < i["eligible"] or len(split[-1]) == terms.enough:
            split.append([])
        split[-1].append(i)
        due = closing(split[-1], urgent, terms)
    for group in split:
        due, members = closing(group, urgent, terms), [i["id"] for i in group]
        evidence = [i["evidence"] for i in group]
        yield dict(id=key([POLICY, members, evidence]), members=members, evidence=evidence, open=members, due=due,
                   state="due" if due["at"] <= now else "collecting")


def propose(items, last, urgent, now, trouble, terms):
    """A due group keeps its name while its members land one by one. What falls out of it can come back in a later group."""
    before, named = (last or {}).get("proposals", []), defaultdict(list)
    if trouble:
        return [dict(g, blockers=trouble) for g in before]
    for i in items:
        named[i["revision"]].append(i)
    ready, taken, result = {i["id"]: i for i in map(first, named.values()) if i}, set(), []
    for g in before:
        left = []
        for m, evidence in zip(g["members"], g["evidence"]):
            if g["state"] == "due" and m in ready and ready[m]["evidence"] == evidence and taken.issuperset(ready[m]["after"]):
                left.append(m)
                taken.add(m)
        if left:
            result.append(dict(g, open=left))
    result += groups([i for i in ready.values() if i["id"] not in taken], urgent, now, terms)
    return [dict(g, blockers=[]) for g in result]


# What needs somebody

def unsure(item, shared):
    """Whether a source that everybody shares keeps us from saying where it stands."""
    return bool(item["reasons"]) and item["reasons"][0] in shared


def decide(items, proposals, trouble, now, terms):
    """All that is unresolved, whoever has been told. Nothing here depends on an earlier notice."""
    flying = {i["id"] for i in items if i["disposition"] == "in-flight"}
    for name, why in trouble.items():
        yield "source", "source/" + name, [why], [], None
    for g in proposals:
        if g["state"] == "due" and not g["blockers"]:
            late = now - g["due"]["at"] >= terms.overdue and flying.isdisjoint(g["members"])
            yield "land", g["id"], ["overdue"] if late else [g["due"]["reason"]], g["open"], g["due"]["at"]
    held, shared = defaultdict(list), trouble.values()
    for i in items:
        if unsure(i, shared):
            continue
        state, own = i["disposition"], [why for why in i["reasons"] if not why.startswith(QUIET) and why not in shared]
        if state == "missing-review" and i["earlierReviews"]:
            own.append("earlier-review")
        alone = not i["carriedBy"] and (i["reviews"] or i["assignment"] and i["earlierReviews"] or i["holdsUp"] or not i["open"])
        if state == "held":
            held[i["team"], i["round"]].append(i)
        elif i["reasons"][:1] == ["landing-interrupted"] or state == "in-flight" and now - i["asked"] >= terms.overdue:
            yield "landing", i["id"], [i["reasons"][0] if state == "uncertain" else "overdue"], [i["id"]], i["asked"]
        elif own and (state in ("uncertain", "blocked", "missing-review") or state in ("moved-on", "review-only") and alone):
            yield state, i["id"], own, [i["id"]], i["since"]
    for (team, name), rows in held.items():
        yield "held", f"hold/{team}/{name}", ["only-the-user"], [i["id"] for i in rows], min(i["since"] for i in rows)


def tell(found, last, now, unsettled):
    """Mark what is new. A decision stays in the view until the facts settle it, whoever has been told."""
    before, rows = {d["subject"]: d for d in (last or {}).get("decisions", ())}, []
    for kind, subject, says, about, since in found:
        material = key([kind, [] if kind == "source" else says, [] if kind in ("source", "land") else sorted(about)])
        old = before.pop(subject, None)
        first, told = (old["first"], old["told"]) if old and old["material"] == material else (now, False)
        new = not told and now - first >= GRACE.get(kind, 0)
        rows.append(dict(kind=kind, subject=subject, says=says, items=about, since=first if since is None else since,
                         first=first, new=new, told=told or new, material=material))
    # What nobody can confirm or settle at the moment stays, and nobody hears of it again afterwards.
    return rows + [dict(d, new=False) for d in before.values() if unsettled.intersection([d["subject"], *d["items"]])]


# One view

def retained(last, items, places, line):
    """Open items that the journal no longer has, such as after a restore. They stay until their revision is on the line."""
    ids, scopes = {i["id"] for i in items}, {(i["scope"], i["revision"]) for i in items}
    for i in last["items"]:
        # What only a reviewer had named is there under the worker's assignment once it is handed over.
        if i["id"] not in ids and (i["assignment"] or (i["scope"], i["revision"]) not in scopes):
            landed = places.get(i["revision"]) in LANDED
            yield dict(i, expectedLine=line or None, disposition=places[i["revision"]] if landed else "uncertain",
                       reasons=[] if landed else ["handoff-not-in-journal"])


def intact(view, repository):
    """The last view if it is as this policy left it for this repository. Anything else counts as lost, whatever is wrong with it."""
    try:
        said = {name: value for name, value in view.items() if name != "digest"}
        right = (view["schema"], view["policy"], view["digest"]) == (SCHEMA, POLICY, key(said)) and repository in ("", view["repository"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    return view if right else None


def saved(answers, items):
    """Only what the open items still need. The rest would grow for ever."""
    handoffs, seats = {i["handoff"] for i in items}, {i["assignment"] for i in items}
    keep = {"verdicts": lambda said: [v for v in said if v["handoff"] in handoffs], "editions": lambda said: {k: v for k, v in said.items() if k in seats}}
    return {name: keep.get(name, lambda said: said)(said) for name, said in answers.items()}


def collect(journal, sight, now, last=None, terms=Terms()):
    """One view from fresh facts. LAST adds only what they can't give: the names of due groups, who has been told, and past outcomes."""
    last = intact(last, journal.repository)
    look, seen, known = None, baseline(last, journal), {i["id"] for i in last["items"]} if last else set()
    answers, doubt = answered(sight.answers, last, now)
    if not journal.problem:
        try:
            look = Look(journal, sight, now, answers, doubt)
        except ValueError:
            journal = replace(journal, problem="journal-inconsistent")
    sources = dict(journal=journal.problem or ("journal-paused" if journal.paused else "ok"),
                   writer=sight.writer.problem or ("writer-paused" if sight.writer.paused else "ok"),
                   answers=doubt or ("ok" if answers else "not-connected"))
    if look:
        items = [look.item(h) for h in look.all]
        if last:
            items += retained(last, items, look.places, sight.writer.line)
        if sight.writer.problem and seen is not None:  # What had landed before is not in doubt just because nobody can ask now.
            items = [i for i in items if i["id"] in known or i["seq"] > seen]
        landed, items = [i for i in items if i["disposition"] in LANDED], [i for i in items if i["disposition"] not in LANDED]
        items = landed + relate(items, sight.contains)
    else:  # Keep what was open. An empty answer would drop it.
        items = [dict(i, disposition="uncertain", reasons=list(dict.fromkeys([journal.problem, *i["reasons"]])))
                 for i in (last or {}).get("items", ())]
    closed, items = [i for i in items if i["disposition"] in CLOSED], [i for i in items if i["disposition"] not in CLOSED]
    trouble = {name: why for name, why in sources.items() if why not in CALM}
    proposals = propose(items, last, answers.get("hurry", ()), now, list(trouble.values()), terms)
    cut = last["boundary"] if last else dict(seq=0, event=None)
    if not journal.problem:
        cut = dict(seq=journal.seq, event=journal.events[-1].id if journal.events else None)
    boundary = dict(repository=journal.repository or None, head=journal.head or None, seq=cut["seq"], event=cut["event"],
                    line=sight.writer.line or None, writerJournal=sight.writer.journal or None, writerControl=sight.writer.control)
    unchecked = [name for name in ("holds", "verdicts") if name not in answers]
    for g in proposals:
        g.update(boundary=boundary, unchecked=unchecked, authorized=False)

    unsettled = {i["id"] for i in items if unsure(i, trouble.values())} | {g["id"] for g in proposals if g["blockers"]}
    decisions = tell(decide(items, proposals, trouble, now, terms), last, now, unsettled)
    outcomes = [{**{k: i[k] for k in ("id", "team", "round", "revision", "disposition")}, "at": now} for i in closed
                if i["id"] in known or seen is not None and i["seq"] > seen]
    counts = Counter(last["counts"] if last else {})
    counts.update(looks=1, notices=sum(d["new"] for d in decisions), suppressed=sum(d["told"] and not d["new"] for d in decisions),
                  routine=len(outcomes))
    times = [g["due"]["at"] + (terms.overdue if g["state"] == "due" else 0) for g in proposals]
    times += [i["asked"] + terms.overdue for i in items if i["disposition"] == "in-flight"]
    times += [d["first"] + GRACE[d["kind"]] for d in decisions if not d["told"]]
    view = dict(schema=SCHEMA, policy=POLICY, terms=asdict(terms), mode="shadow", observedAt=now, first=last is None,
                repository=journal.repository or (last or {}).get("repository"), boundary=boundary, sources=sources,
                unchecked=unchecked, answers=saved(answers, items), items=items, proposals=proposals, decisions=decisions,
                settled=dict(Counter(i["disposition"] for i in closed)), record=sight.record or (last or {}).get("record"),
                routine=[*(last["routine"] if last else []), *outcomes][-ROUTINE:], counts=dict(counts),
                next=min((t for t in times if t > now), default=None))
    return dict(view, digest=key(view))
