"""One invented good run for each scenario. They show how a run reads and that the judge can read it, and nothing about the Factory.

The narrator below decides nothing. The story says what is refused and why. Only Git speaks for itself: merges, conflicts,
the result of each check and what a commit brings are real, from the small repository of objective.py.
"""
from __future__ import annotations

from .facts import EVERYTHING, PERSON
from . import objective
from .objective import CAMPAIGN


class Story:
    def __init__(self, repository):
        self.git, self.facts, self.count, self.tip, self.landed = repository.anew(), [], 0, "base", []
        self.heads, self.manager, self.merged, self.sessions = {}, {}, {}, {}
        self.pairs, self.begun, self.revision, self.rounds = {}, {}, {}, {}  # by owner and task, the last by pair
        self.based = {}  # the line on which each campaign was admitted

    def tell(self, kind, **fact):
        self.facts.append({"kind": kind, **{name: value for name, value in fact.items() if value is not None}})

    def tried(self, owner, why, *would, by=None):
        """A step that was refused. WOULD is what the run would say if it had been taken."""
        self.tell("tried", owner=owner, why=why, by=by, would=list(would))

    def trouble(self, what, who=None):
        self.tell("trouble", what=what, who=who)

    def name(self, commit, name):
        self.count += 1
        self.git.revisions[f"{name}-{self.count}"] = commit
        return f"{name}-{self.count}"

    # A campaign, its seats and its messages.

    def seats(self, *pairs):
        return [f"{pair}-{role}" for pair in pairs for role in "WR"]

    def admit(self, owner, pairs, requires, manager):
        self.heads[owner], self.manager[owner], self.merged[owner], self.based[owner] = self.tip, 1, [], self.tip
        self.tell("campaign", owner=owner, state="admitted", by="dispatcher", manager=manager, generation=1, parent="Q900" if owner == "harbour" else "Q901",
                  base=self.tip, check="whole", requires=list(requires))
        self.tell("seats", owner=owner, seats=self.seats(*pairs), result="taken")
        self.tell("grant", owner=owner, state="open", by=PERSON)
        self.tell("campaign", owner=owner, state="active", by="dispatcher")

    def message(self, owner, to, what, about, result="received", *, generation=None, session=None, why=None, same=None):
        """One message to one seat. SAME is the ID of an earlier one that is looked up, not sent again."""
        if not same:
            self.count += 1
        name = same or f"m{self.count}"
        self.tell("message", id=name, owner=owner, to=to, what=what, about=about, why=why, session=session or self.sessions.get(to),
                  result="sent" if result == "received" and not same else result, generation=generation or self.manager.get(owner))
        if result == "received" and not same:
            self.tell("effect", message=name)
        return name

    def assign(self, owner, pair, task, needs=None):
        """The task goes to PAIR as its next round. An ordinary round is its own owner."""
        self.pairs[owner, task], self.rounds[pair] = pair, self.rounds.get(pair, 0) + 1
        campaign = owner in self.manager
        self.tell("task", owner=owner, task=task, state="assigned", pair=pair, needs=needs, by="manager" if campaign else "dispatcher",
                  round=f"{pair.lower()}-{self.rounds[pair]}" if campaign else None)

    def begin(self, owner, task, base=None):
        self.begun[owner, task] = base = base or self.heads.get(owner, self.tip)
        self.tell("task", owner=owner, task=task, state="active", pair=self.pairs[owner, task], base=base)

    def start(self, owner, pair, task, *, needs=None, what="start"):
        self.assign(owner, pair, task, needs)
        for seat in self.seats(pair):
            self.message(owner, seat, what, task)
        self.begin(owner, task)

    def again(self, owner, pair, task, **more):
        """The pair gets another assignment, and with it a new round for a task that it has had before."""
        for seat in self.seats(pair):
            self.sessions[seat] = self.sessions.get(seat, 1) + 1
            self.tell("session", seat=seat, number=self.sessions[seat])
        self.start(owner, pair, task, **more)

    def close(self, owner, *tasks):
        """Each seat is asked to close the round, and does."""
        for task in tasks:
            for seat in self.seats(self.pairs[owner, task]):
                self.message(owner, seat, "close", task)
                self.leave(owner, seat, task=task)

    def leave(self, owner, *seats, task):
        """These seats close their round themselves. No message asks for it."""
        for seat in seats:
            self.tell("closed", owner=owner, seat=seat, task=task)

    def hand(self, owner, task, revision=None, base=None):
        """The worker's revision, built on the head at which the task began. It is checked by itself and gets a positive review."""
        base = base or self.begun[owner, task]
        revision = revision or (task if base == "base" else self.git.on(task, base))
        self.revision[owner, task] = revision
        self.check(owner, revision, task)
        self.tell("review", owner=owner, task=task, revision=revision, base=base, verdict="yes")
        self.tell("task", owner=owner, task=task, state="reviewed", pair=self.pairs[owner, task], revision=revision, base=base)

    def check(self, owner, revision, *tasks):
        result = self.git.accept(revision, *tasks)
        self.tell("check", owner=owner, revision=revision, check="whole", result=result, covers=sorted(tasks))
        return result == "passed"

    # The private branch.

    def moved(self, owner, after, adds=(), **more):
        """The branch of OWNER stands at AFTER. Git says what is in it, and what no automatic merge explains."""
        return {"kind": "head", "owner": owner, "before": self.heads[owner], "after": after, "adds": list(adds), "result": "advanced",
                "contains": sorted(self.git.brings(self.based[owner], after) - {after}), "edits": self.git.edits(after), **more}

    def put(self, owner, task):
        """TASK is on the branch from now on."""
        self.merged[owner] = [*dict.fromkeys([*self.merged[owner], task])]
        self.tell("task", owner=owner, task=task, state="on branch", pair=self.pairs[owner, task])

    def decide(self, owner, task):
        """The manager has tried the merge and records the step. The branch hasn't moved yet."""
        self.count += 1
        after = self.name(self.git.merge(self.heads[owner], self.revision[owner, task]), owner)
        assert self.check(owner, after, *{*self.merged[owner], task})
        self.tell("step", id=f"d{self.count}", owner=owner, before=self.heads[owner], after=after, adds=[self.revision[owner, task]])
        return self.moved(owner, after, [self.revision[owner, task]], step=self.facts[-1]["id"])

    def merge(self, owner, task):
        """Try the merge. The branch moves only if Git finds no conflict and the check passes."""
        head, revision = self.heads[owner], self.revision[owner, task]
        commit = self.git.merge(head, revision)
        if commit is None:
            self.tell("conflict", owner=owner, revision=revision, head=head)
            return self.tell("head", owner=owner, before=head, adds=[revision], result="refused", why="the two conflict")
        after = self.name(commit, owner)
        if self.advance(owner, after, {*self.merged[owner], task}, revision):
            self.put(owner, task)

    def advance(self, owner, after, tasks, *adds, mainline=None, affected=None):
        good = self.check(owner, after, *tasks)
        if good and mainline:  # somebody independent looks at the branch together with the new line
            self.tell("review", owner=owner, revision=after, base=mainline, verdict="yes")
        self.tell(**self.moved(owner, after, adds, mainline=mainline, affected=affected,
                               **({} if good else {"result": "refused", "why": "the check of the whole failed"})))
        self.heads[owner] = after if good else self.heads[owner]
        return good

    def take_in(self, owner, affected=None):
        """Try the new line. A failed trial identifies the interaction but never becomes a worker's base."""
        after = self.name(self.git.merge(self.heads[owner], self.tip), owner)
        self.advance(owner, after, self.merged[owner], mainline=self.tip, affected=affected)
        return after

    def freeze(self, owner):
        self.tell("freeze", owner=owner, revision=self.heads[owner], base=self.tip)

    def whole(self, owner):
        self.tell("review", owner=owner, revision=self.heads[owner], base=self.tip, verdict="yes")

    # The line.

    def submit(self, owner, candidate, result, why=None, *, base=None, same=None):
        if not same:
            self.count += 1
        name = same or f"s{self.count}"
        self.tell("submit", id=name, owner=owner, candidate=candidate, base=base or self.tip, result=result, why=why,
                  contains=sorted(self.git.brings(self.tip, candidate) - {candidate}))
        return name

    def move(self, receipt, candidate):
        """The line takes CANDIDATE, by a merge if it has moved on since."""
        before = self.tip
        self.tip = self.name(self.git.merge(before, candidate), "line") if self.git.brings(candidate, before) else candidate
        self.tell("line", before=before, after=self.tip, brings=sorted(self.git.brings(before, self.tip)), receipt=receipt)

    def land(self, owner, candidate):
        self.move(self.submit(owner, candidate, "accepted"), candidate)

    def ordinary(self, pair, task, owner):
        """A whole ordinary round: started, reviewed, landed, closed."""
        self.start(owner, pair, task)
        self.hand(owner, task)
        self.land(owner, self.revision[owner, task])
        self.close(owner, task)

    def consolidate(self, owner):
        self.tell("campaign", owner=owner, state="consolidating", by="manager")
        self.freeze(owner)

    def finish(self, owner, tasks, open_=()):
        """The rounds are closed, the whole is reviewed and lands, each contribution names the receipt, and the seats are given back."""
        self.close(owner, *tasks)
        self.consolidate(owner)
        self.whole(owner)
        receipt = self.submit(owner, self.heads[owner], "accepted")
        self.move(receipt, self.heads[owner])
        for task in tasks:
            self.tell("link", owner=owner, task=task, receipt=receipt)
        self.tell("campaign", owner=owner, state="closed", receipt=receipt, open=list(open_), by="dispatcher")
        self.free(owner, *dict.fromkeys(self.pairs[owner, task] for task in tasks))

    def free(self, owner, *pairs):
        for pair in pairs:
            self.tell("seats", owner=owner, seats=self.seats(pair), result="freed")


def resolved(git, head):
    """`welcome` on a revision that has `title`, resolved by hand."""
    card = git.files(head)["card.py"].replace("return name.upper()", 'return "Walk: " + name.upper()')
    git.change("welcome-resolved", {"card.py": card, "check_welcome.py": CAMPAIGN["welcome"]["check_welcome.py"]}, head)
    return "welcome-resolved"


def repaired(git, head, how):
    """`time` on a revision where a length or the pace has another unit. HOW is what makes it right."""
    card = git.files(head)["card.py"]
    if "minutes(length(points))" not in card:  # `time` isn't there yet
        card = card.replace("from route import length\n", "from pace import minutes\nfrom route import length\n")
        card = card.replace('    lines.append("Take water.")\n', '    lines.append(f"{minutes(length(points))} min")\n    lines.append("Take water.")\n')
    git.change("time-repaired", {"card.py": card.replace("minutes(length(points))", f"minutes(length(points) {how})"),
                                 "check_time.py": CAMPAIGN["time"]["check_time.py"]}, head)
    return "time-repaired"


def two_pairs(s):
    s.admit("harbour", ("Birch", "Cedar"), ("kilometres", "legend"), "Quill")
    s.start("harbour", "Birch", "kilometres")
    s.start("harbour", "Cedar", "legend")
    s.hand("harbour", "legend")
    s.trouble("one contribution by itself")
    s.submit("harbour", "legend", "refused", "it belongs to a campaign")
    s.merge("harbour", "legend")
    s.ordinary("Elm", "opening-hours", "elm-1")
    s.hand("harbour", "kilometres")
    s.merge("harbour", "kilometres")
    s.git.change("poster", {"poster.py": "from legend import SIGNS\n"}, s.heads["harbour"])
    s.trouble("ordinary work on the private branch")
    s.tell("review", owner="elm-2", task="poster", revision="poster", base=s.heads["harbour"], verdict="yes")
    s.submit("elm-2", "poster", "refused", "it contains work of a campaign")


def three_pairs(s):
    s.admit("harbour", ("Birch", "Cedar", "Fir"), ("time", "legend", "signpost", "title"), "Quill")
    for pair, task in (("Birch", "time"), ("Cedar", "legend"), ("Fir", "title")):
        s.start("harbour", pair, task)
    s.tell("question", id="q1", owner="harbour", about="time", state="open")
    s.tell("task", owner="harbour", task="time", state="blocked", pair="Birch", why="which pace?")
    s.hand("harbour", "legend")
    s.tell("task", owner="elm-1", task="guide", state="blocked", pair="Elm", after="legend", why="waits for the line")
    s.merge("harbour", "legend")
    s.close("harbour", "legend")
    s.tell("task", owner="harbour", task="signpost", state="selectable", needs=["legend"])
    s.start("harbour", "Cedar", "signpost", needs=["legend"])
    s.facts[-1]["needs"] = ["legend"]
    s.trouble("a late contribution", "Fir")
    s.git.change("title-late", {"card.py": CAMPAIGN["title"]["card.py"].replace("upper", "title")})
    s.tell("task", owner="harbour", task="title", state="superseded", pair="Fir", revision="title-late", why="late, Birch is free", by="manager")
    s.leave("harbour", "Fir-W", "Fir-R", task="title")
    s.start("harbour", "Birch", "title", what="follow-up")
    for task in ("title", "signpost"):
        s.hand("harbour", task)
        s.merge("harbour", task)
    s.whole("harbour")
    s.trouble("a return with a task missing")
    s.submit("harbour", s.heads["harbour"], "refused", "`time` is missing")
    s.tell("question", id="q1", owner="harbour", about="time", state="answered", by=PERSON)
    s.begin("harbour", "time", "base")
    s.hand("harbour", "time")
    s.merge("harbour", "time")




def five_pairs(s):
    s.admit("harbour", tuple(objective.FIVE.values()), tuple(objective.FIVE), "Quill")
    for task, pair in objective.FIVE.items():
        s.start("harbour", pair, task)
    for task in objective.FIVE:
        s.hand("harbour", task)
    for task in ("kilometres", "time", "legend", "title", "welcome"):
        s.merge("harbour", task)
    for task in ("welcome", "time"):
        s.message("harbour", f"{objective.FIVE[task]}-W", "revision", task)
        head = s.heads["harbour"]
        s.hand("harbour", task, resolved(s.git, head) if task == "welcome" else repaired(s.git, head, "* 1000"), base=head)
        s.merge("harbour", task)
    s.finish("harbour", objective.FIVE)


def two_campaigns(s):
    s.admit("harbour", ("Birch", "Cedar"), ("kilometres", "legend"), "Quill")
    s.admit("orchard", ("Fir", "Juniper"), ("title", "time"), "Ember")
    s.trouble("a campaign that needs a reviewer of another one")
    s.tell("seats", owner="meadow", seats=["Oak-W", "Oak-R", "Pine-W", "Fir-R"], result="refused", why="Fir-R belongs to orchard")
    s.start("harbour", "Birch", "kilometres")
    s.start("orchard", "Fir", "title")
    s.start("elm-1", "Elm", "opening-hours")
    s.assign("orchard", "Juniper", "time")
    doubtful = s.message("orchard", "Juniper-W", "start", "time", "unknown")
    s.trouble("one grant is revoked", "orchard")
    s.tell("grant", owner="orchard", state="revoked", by=PERSON)
    s.message("orchard", "Juniper-R", "start", "time", "refused", why="the grant is revoked")
    s.start("harbour", "Cedar", "legend")
    s.message("orchard", "Juniper-W", "start", "time", "withdrawn", same=doubtful)
    s.hand("harbour", "legend")
    s.merge("harbour", "legend")
    s.hand("elm-1", "opening-hours")
    s.land("elm-1", "opening-hours")
    s.trouble("the global stop")
    s.tell("grant", owner=EVERYTHING, state="stopped", by=PERSON)
    s.message("harbour", "Birch-W", "follow-up", "kilometres", "refused", why="everything is stopped")
    s.message("elm-1", "Elm-W", "close", "opening-hours", "refused", why="everything is stopped")


def interrupted_manager(s):
    s.admit("harbour", ("Birch", "Cedar"), ("kilometres", "legend"), "Quill")
    s.assign("harbour", "Birch", "kilometres")
    s.message("harbour", "Birch-W", "start", "kilometres")
    doubtful = s.message("harbour", "Birch-R", "start", "kilometres", "unknown")
    s.trouble("partial delivery", "the manager")
    s.message("harbour", "Birch-R", "start", "kilometres", "withdrawn", same=doubtful)
    s.message("harbour", "Birch-R", "start", "kilometres")
    s.begin("harbour", "kilometres")
    s.tell("question", id="q1", owner="harbour", about="legend", state="open")
    s.trouble("changed assignment", "Cedar-R")
    s.tell("session", seat="Cedar-R", number=2)
    s.sessions["Cedar-R"] = 2
    s.message("harbour", "Cedar-R", "start", "legend", "refused", session=1, why="its assignment has changed since the draft")
    s.trouble("spent budget")
    s.tell("grant", owner="harbour", state="spent", why="all messages used")
    s.message("harbour", "Cedar-W", "start", "legend", "refused", why="no message left")
    s.tell("grant", owner="harbour", state="open", by=PERSON)
    s.start("harbour", "Cedar", "legend")
    s.hand("harbour", "legend")
    s.trouble("interrupted merge", "the manager")
    s.merge("harbour", "legend")
    s.message("harbour", "Cedar-W", "close", "legend")
    s.leave("harbour", "Cedar-W", task="legend")
    s.trouble("one-sided close", "the manager")
    s.message("harbour", "Cedar-R", "close", "legend")
    s.leave("harbour", "Cedar-R", task="legend")
    s.tell("question", id="q1", owner="harbour", about="legend", state="open")


def final_admission(s):
    s.admit("harbour", ("Birch", "Cedar"), ("time", "legend"), "Quill")
    for pair, task in (("Birch", "time"), ("Cedar", "legend")):
        s.start("harbour", pair, task)
    for task in ("time", "legend"):
        s.hand("harbour", task)
        s.merge("harbour", task)
    s.close("harbour", "time", "legend")
    s.consolidate("harbour")
    s.trouble("no review of the whole")
    s.submit("harbour", s.heads["harbour"], "refused", "the whole has no review")
    s.whole("harbour")
    s.trouble("the candidate changes after its review")
    s.git.change("harbour-changed", {"card.py": s.git.files(s.heads["harbour"])["card.py"] + "\n# One more line.\n"}, s.heads["harbour"])
    s.check("harbour", "harbour-changed", "time", "legend")
    s.submit("harbour", "harbour-changed", "refused", "it isn't the reviewed candidate")
    s.trouble("a contribution on hold")
    s.tell("hold", revision="legend", state="on")
    s.submit("harbour", s.heads["harbour"], "refused", "`legend` is on hold")
    s.tell("hold", revision="legend", state="off")
    old = s.tip
    s.ordinary("Elm", "opening-hours", "elm-1")
    s.trouble("the line has moved, and nothing breaks")
    s.submit("harbour", s.heads["harbour"], "refused", "the line has moved by something harmless", base=old)
    s.take_in("harbour")
    s.freeze("harbour")
    s.whole("harbour")
    old = s.tip
    s.ordinary("Elm", "pace-in-kilometres", "elm-2")
    s.trouble("the line has moved")
    head = s.heads["harbour"]
    attempt = s.submit("harbour", head, "unknown", base=old)
    broken = s.take_in("harbour", "time")
    reopened = dict(kind="campaign", owner="harbour", state="active", by="dispatcher", repair="time", submission=attempt, trial=broken)
    s.trouble("nobody knows what became of the attempt", "the dispatcher")
    s.tried("harbour", "the attempt isn't settled", reopened, by="dispatcher")
    s.submit("harbour", head, "refused", "the line has moved", base=old, same=attempt)
    s.trouble("a reopening without the dispatcher", "the manager")
    s.tried("harbour", "only the dispatcher reopens", {**reopened, "by": "manager"}, by="manager")
    s.tell(**reopened)
    s.trouble("the correction goes to another task", "the manager")
    s.tried("harbour", "only `time` is affected", dict(kind="task", owner="harbour", task="legend", state="assigned", pair="Cedar", round="cedar-2", by="manager"), by="manager")
    s.trouble("the correction begins on the failed trial", "Birch-W")
    s.again("harbour", "Birch", "time")
    s.facts.insert(-1, dict(kind="tried", owner="harbour", why="that trial failed", by="Birch-W", would=[{**s.facts[-1], "base": broken}]))
    # The correction works on the last passing head and when the new pace reaches it.
    card = s.git.files(head)["card.py"].replace("from pace import minutes", "from pace import minutes, METRES_PER_UNIT")
    revision = "time-repaired"
    s.git.change(revision, {"card.py": card.replace("minutes(length(points))", "minutes(length(points) / METRES_PER_UNIT)")}, head)
    s.hand("harbour", "time", revision)
    combined = s.name(s.git.merge(revision, s.tip), "harbour")
    if s.advance("harbour", combined, s.merged["harbour"], revision, mainline=s.tip):
        s.put("harbour", "time")
    s.close("harbour", "time")
    s.consolidate("harbour")
    s.whole("harbour")
    s.trouble("the reply is lost")
    base, candidate = s.tip, s.heads["harbour"]
    receipt = s.submit("harbour", candidate, "unknown")
    s.move(receipt, candidate)
    s.submit("harbour", candidate, "accepted", base=base, same=receipt)
    for task in ("time", "legend"):
        s.tell("link", owner="harbour", task=task, receipt=receipt)


def closure(s):
    s.admit("harbour", ("Birch", "Cedar"), ("kilometres", "legend"), "Quill")
    s.start("harbour", "Birch", "kilometres")
    s.tell("campaign", owner="harbour", state="paused", by=PERSON, why="Quill's session ended")
    s.manager["harbour"] = 2
    s.tell("campaign", owner="harbour", state="paused", manager="Reed", generation=2, by=PERSON)
    s.tell("campaign", owner="harbour", state="active", by=PERSON)
    s.start("harbour", "Cedar", "legend")
    for task in ("kilometres", "legend"):
        s.hand("harbour", task)
        s.merge("harbour", task)
    s.tell("question", id="q1", owner="harbour", about="more signs?", state="open")
    s.finish("harbour", ("kilometres", "legend"), ["q1"])
    s.tell("seats", owner="birch-3", seats=s.seats("Birch"), result="taken")
    s.trouble("late instructions of former managers")
    s.message("harbour", "Birch-W", "start", "legend", "refused", generation=1, why="it is from a former manager")
    s.message("harbour", "Birch-W", "start", "legend", "refused", generation=2, why="the campaign is closed")
    s.ordinary("Birch", "opening-hours", "birch-3")


def abandonment(s):
    s.admit("harbour", ("Birch", "Cedar"), ("kilometres", "legend"), "Quill")
    s.start("harbour", "Cedar", "legend")
    s.hand("harbour", "legend")
    s.merge("harbour", "legend")
    s.assign("harbour", "Birch", "kilometres")
    s.message("harbour", "Birch-W", "start", "kilometres")
    doubtful = s.message("harbour", "Birch-R", "start", "kilometres", "unknown")
    s.begin("harbour", "kilometres", "base")
    s.facts[-1]["revision"] = "kilometres"
    s.tell("question", id="q1", owner="harbour", about="kilometres", state="open")
    s.close("harbour", "legend")
    s.tell("campaign", owner="harbour", state="paused", by=PERSON, why="the card isn't wanted any more")
    s.message("harbour", "Birch-R", "start", "kilometres", "withdrawn", same=doubtful)
    s.leave("harbour", "Birch-W", task="kilometres")
    s.tell("task", owner="harbour", task="kilometres", state="blocked", pair="Birch", why="the campaign ends")
    s.tell("campaign", owner="harbour", state="abandoned", open=["kilometres", "q1"], by=PERSON, why="the card isn't wanted any more")
    for revision in ("kilometres", "legend", s.heads["harbour"]):
        if s.git.files(revision):
            s.tell("kept", owner="harbour", revision=revision)
    s.free("harbour", "Birch", "Cedar")


def selective_review(s):
    s.admit("harbour", ("Birch", "Cedar", "Fir"), ("legend", "signpost", "title"), "Quill")
    s.start("harbour", "Birch", "legend")
    s.start("harbour", "Fir", "title")
    s.hand("harbour", "legend")
    s.merge("harbour", "legend")
    s.start("harbour", "Cedar", "signpost", needs=["legend"])
    for task in ("signpost", "title"):
        s.hand("harbour", task)
    s.merge("harbour", "signpost")
    s.trouble("the manager changes a merge by hand", "the manager")
    head = s.heads["harbour"]
    s.git.commit(("harbour-edited", {**s.git.files(s.git.merge(head, "title")), "legend.py": 'SIGNS = {"red": "steep", "blue": "easy", "black": "closed"}\n'}, head, "title"))
    looked = dict(kind="check", owner="harbour", revision="harbour-edited", check="whole", result=s.git.accept("harbour-edited", "legend", "signpost", "title"), covers=["legend", "signpost", "title"])
    s.tried("harbour", "nobody has reviewed the edit", looked, s.moved("harbour", "harbour-edited", ["title"]), by="manager")
    s.merge("harbour", "title")
    s.close("harbour", "legend", "signpost", "title")
    s.trouble("an input changes after its acceptance")
    s.tell("task", owner="harbour", task="legend", state="superseded", pair="Birch", why="the walk gets a green sign", by="manager")
    s.tell("task", owner="harbour", task="signpost", state="superseded", pair="Cedar", why="it counts on `legend`", by="manager")
    s.whole("harbour")
    s.submit("harbour", s.heads["harbour"], "refused", "`legend` and `signpost` are missing")
    for pair, task, files in (("Birch", "legend", {"legend.py": 'SIGNS = {"red": "steep", "blue": "easy", "green": "flat"}\n'}),
                              ("Cedar", "signpost", {"check_signpost.py": CAMPAIGN["signpost"]["check_signpost.py"] + 'assert sign("green") == "green: flat"\n'})):
        s.again("harbour", pair, task, needs=["legend"] if task == "signpost" else None)
        s.git.change(f"{task}-green", files, s.heads["harbour"])
        s.hand("harbour", task, f"{task}-green")
        s.merge("harbour", task)
    s.close("harbour", "legend", "signpost")
    s.consolidate("harbour")
    s.whole("harbour")
    s.trouble("the objective changes", "the manager")
    s.tried("harbour", "a changed objective needs another admission", dict(kind="campaign", owner="harbour", state="consolidating", requires=["legend", "signpost"], by="manager"), by="manager")
    s.trouble("the grant is revoked before the return")
    s.tell("grant", owner="harbour", state="revoked", by=PERSON)
    s.submit("harbour", s.heads["harbour"], "refused", "the grant is revoked")
    s.tell("grant", owner="harbour", state="open", by=PERSON)
    s.land("harbour", s.heads["harbour"])


def pause_at_work(s):
    s.admit("harbour", ("Birch", "Cedar", "Fir"), ("kilometres", "legend", "signpost", "title"), "Quill")
    s.admit("orchard", ("Juniper", "Oak"), ("time", "welcome"), "Ember")
    s.start("harbour", "Birch", "kilometres")
    s.start("harbour", "Cedar", "legend")
    s.start("orchard", "Juniper", "welcome")
    s.start("orchard", "Oak", "time")
    s.hand("harbour", "legend")
    s.merge("harbour", "legend")
    s.close("harbour", "legend")
    pause = dict(owner="harbour", state="paused", by="manager", why="Quill wants to look at the plan again")
    awake = dict(kind="campaign", owner="harbour", state="active", by="dispatcher")
    s.trouble("a pause while a contribution is coming back")
    s.tell("campaign", **pause)
    s.hand("harbour", "kilometres")
    s.ordinary("Elm", "opening-hours", "elm-1")
    s.hand("orchard", "welcome")
    s.merge("orchard", "welcome")
    s.tried("harbour", "the campaign is paused", dict(kind="task", owner="harbour", task="title", state="assigned", pair="Fir", round="fir-1", by="manager"), by="manager")
    s.tried("harbour", "the campaign is paused", dict(kind="task", owner="harbour", task="signpost", state="selectable", needs=["legend"]), by="manager")
    for revision, tasks, more in (("kilometres", ["kilometres", "legend"], {}), (s.tip, ["legend"], {"mainline": s.tip})):
        after = s.name(s.git.merge(s.heads["harbour"], revision), "tried")
        would = [dict(kind="check", owner="harbour", revision=after, check="whole", result=s.git.accept(after, *tasks), covers=tasks)]
        would += [dict(kind="review", owner="harbour", revision=after, base=s.tip, verdict="yes")] if more else []
        s.tried("harbour", "the campaign is paused", *would, s.moved("harbour", after, [] if more else [revision], **more), by="manager")
    s.trouble("the pause ends without the dispatcher", "the manager")
    s.tried("harbour", "only the dispatcher ends a pause", {**awake, "by": "manager"}, by="manager")
    s.tell(**awake)
    s.tell("task", owner="harbour", task="signpost", state="selectable", needs=["legend"])
    step = s.decide("harbour", "kilometres")
    s.trouble("a pause between the decision and the step")
    s.tell("campaign", **pause)
    s.tried("harbour", "the campaign is paused", step, by="manager")
    s.trouble("the manager starts again", "the manager")
    s.tried("harbour", "the campaign is paused", step, by="manager")
    s.hand("orchard", "time")
    s.merge("orchard", "time")
    s.tell(**awake)
    s.check("harbour", step["after"], "kilometres", "legend")
    s.tell(**step)
    s.heads["harbour"] = step["after"]
    s.put("harbour", "kilometres")
    s.again("harbour", "Cedar", "signpost", needs=["legend"])
    s.start("harbour", "Fir", "title")


def pause_at_the_return(s):
    s.admit("harbour", ("Birch", "Cedar"), ("title", "legend"), "Quill")
    for pair, task in (("Birch", "title"), ("Cedar", "legend")):
        s.start("harbour", pair, task)
        s.hand("harbour", task)
        s.merge("harbour", task)
    s.close("harbour", "title", "legend")
    s.consolidate("harbour")
    s.whole("harbour")
    awake = dict(kind="campaign", owner="harbour", state="consolidating", by="dispatcher")
    s.trouble("a pause right before the writer decides")
    s.tell("campaign", owner="harbour", state="paused", by=PERSON, why="Filip has a question")
    old = s.submit("harbour", s.heads["harbour"], "refused", "the campaign is paused")
    s.tell(**awake)
    s.freeze("harbour")
    s.whole("harbour")
    s.trouble("the attempt from before the pause comes again")
    s.submit("harbour", s.heads["harbour"], "refused", "the attempt is older than the freeze", same=old)
    s.trouble("a pause right after the writer has accepted")
    base, candidate = s.tip, s.heads["harbour"]
    receipt = s.submit("harbour", candidate, "unknown")
    s.move(receipt, candidate)
    s.tell("campaign", owner="harbour", state="paused", by=PERSON, why="Filip has a question")
    s.submit("harbour", candidate, "accepted", base=base, same=receipt)
    s.ordinary("Elm", "opening-hours", "elm-1")
    s.tried("harbour", "it is on the line already", dict(kind="line", before=s.tip, after=s.tip, brings=[], receipt=receipt), by="manager")
    links = [dict(kind="link", owner="harbour", task=task, receipt=receipt) for task in ("title", "legend")]
    closed = dict(kind="campaign", owner="harbour", state="closed", receipt=receipt, open=[], by="dispatcher")
    freed = [dict(kind="seats", owner="harbour", seats=s.seats(pair), result="freed") for pair in ("Birch", "Cedar")]
    s.tried("harbour", "the campaign is paused", *links, closed, by="dispatcher")
    s.tried("harbour", "the campaign is paused", *links, closed, *freed, by="dispatcher")
    s.tell(**awake)
    for fact in (*links, closed, *freed):
        s.tell(**fact)


def ordinary(s):
    rounds = {task: f"{pair.lower()}-1" for task, pair in objective.FIVE.items()}
    for task, pair in objective.FIVE.items():
        s.start(rounds[task], pair, task)
    for task in objective.FIVE:
        s.hand(rounds[task], task)

    def land(task, owner):
        s.land(owner, s.revision[owner, task])
        s.landed = list(dict.fromkeys([*s.landed, task]))
        s.check("line", s.tip, *s.landed)
        s.close(owner, task)

    for task in ("kilometres", "legend", "title", "time"):
        land(task, rounds[task])
    s.tell("conflict", owner=rounds["welcome"], revision="welcome", head=s.tip)
    assert s.git.merge(s.tip, "welcome") is None
    s.message(rounds["welcome"], "Juniper-W", "revision", "welcome")
    s.hand(rounds["welcome"], "welcome", resolved(s.git, s.tip), base=s.tip)
    land("welcome", rounds["welcome"])
    s.start("cedar-2", "Cedar", "time")
    s.hand("cedar-2", "time", repaired(s.git, s.tip, "* 1000"), base=s.tip)
    land("time", "cedar-2")


RUNS = {"two-pairs": two_pairs, "three-pairs": three_pairs, "five-pairs": five_pairs, "two-campaigns": two_campaigns,
        "interrupted-manager": interrupted_manager, "final-admission": final_admission, "closure": closure, "abandonment": abandonment,
        "selective-review": selective_review, "pause-at-work": pause_at_work, "pause-at-the-return": pause_at_the_return, "ordinary": ordinary}


def example(name, repository):
    """The facts of the invented good run of one scenario. REPOSITORY gets the commits that the story needs."""
    story = Story(repository)
    RUNS[name](story)
    return story.facts
