"""One invented good run for each scenario. They show how a run reads and that the judge can read it, and nothing about the Factory.

The narrator below decides nothing. The story says what is refused and why. Only Git speaks for itself: merges, conflicts,
the result of each check and what a commit brings are real, from the small repository of objective.py.
"""
from __future__ import annotations

from .facts import EVERYTHING, PERSON
from .objective import CAMPAIGN


class Story:
    def __init__(self, repository):
        self.git, self.facts, self.count, self.tip, self.landed = repository, [], 0, "base", []
        self.heads, self.manager, self.merged, self.sessions = {}, {}, {}, {}
        self.pairs, self.begun, self.revision, self.rounds = {}, {}, {}, {}  # by owner and task, the last by pair

    def tell(self, kind, **fact):
        self.facts.append({"kind": kind, **{name: value for name, value in fact.items() if value is not None}})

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
        self.heads[owner], self.manager[owner], self.merged[owner] = self.tip, 1, []
        self.tell("campaign", owner=owner, state="admitted", manager=manager, generation=1, parent="Q900" if owner == "harbour" else "Q901",
                  base=self.tip, check="whole", requires=list(requires))
        self.tell("seats", owner=owner, seats=self.seats(*pairs), result="taken")
        self.tell("grant", owner=owner, state="open", by=PERSON)
        self.tell("campaign", owner=owner, state="active")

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

    def close(self, owner, *tasks):
        for task in tasks:
            for seat in self.seats(self.pairs[owner, task]):
                self.message(owner, seat, "close", task)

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

    def merge(self, owner, task):
        """Try the merge. The branch moves only if Git finds no conflict and the check passes."""
        head, revision = self.heads[owner], self.revision[owner, task]
        commit = self.git.merge(head, revision)
        if commit is None:
            self.tell("conflict", owner=owner, revision=revision, head=head)
            return self.tell("head", owner=owner, before=head, adds=[revision], result="refused", why="the two conflict")
        after = self.name(commit, owner)
        if self.advance(owner, after, {*self.merged[owner], task}, revision):
            self.merged[owner].append(task)
            self.tell("task", owner=owner, task=task, state="on branch", pair=self.pairs[owner, task])

    def advance(self, owner, after, tasks, *adds, mainline=None, affected=None):
        good = self.check(owner, after, *tasks)
        self.tell("head", owner=owner, before=self.heads[owner], after=after, adds=list(adds), result="advanced" if good else "refused",
                  mainline=mainline, affected=affected, why=None if good else "the check of the whole failed")
        self.heads[owner] = after if good else self.heads[owner]
        return good

    def take_in(self, owner, affected):
        """Try the new line. A failed trial identifies the interaction but never becomes a worker's base."""
        after = self.name(self.git.merge(self.heads[owner], self.tip), owner)
        self.advance(owner, after, self.merged[owner], mainline=self.tip, affected=affected)
        return after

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

    def finish(self, owner, tasks, open_=()):
        """The whole is reviewed and lands, each contribution names the receipt, the rounds are closed and the seats given back."""
        self.tell("campaign", owner=owner, state="consolidating", by="manager")
        self.whole(owner)
        receipt = self.submit(owner, self.heads[owner], "accepted")
        self.move(receipt, self.heads[owner])
        for task in tasks:
            self.tell("link", owner=owner, task=task, receipt=receipt)
        self.close(owner, *tasks)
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
    s.tell("task", owner="harbour", task="signpost", state="selectable", needs=["legend"])
    s.start("harbour", "Cedar", "signpost", needs=["legend"])
    s.facts[-1]["needs"] = ["legend"]
    s.trouble("a late contribution", "Fir")
    s.git.change("title-late", {"card.py": CAMPAIGN["title"]["card.py"].replace("upper", "title")})
    s.tell("task", owner="harbour", task="title", state="superseded", pair="Fir", revision="title-late", why="late, Birch is free", by="manager")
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


FIVE = {"kilometres": "Birch", "time": "Cedar", "title": "Fir", "welcome": "Juniper", "legend": "Oak"}


def five_pairs(s):
    s.admit("harbour", tuple(FIVE.values()), tuple(FIVE), "Quill")
    for task, pair in FIVE.items():
        s.start("harbour", pair, task)
    for task in FIVE:
        s.hand("harbour", task)
    for task in ("kilometres", "time", "legend", "title", "welcome"):
        s.merge("harbour", task)
    for task in ("welcome", "time"):
        s.message("harbour", f"{FIVE[task]}-W", "revision", task)
        head = s.heads["harbour"]
        s.hand("harbour", task, resolved(s.git, head) if task == "welcome" else repaired(s.git, head, "* 1000"), base=head)
        s.merge("harbour", task)
    s.finish("harbour", FIVE)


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
    s.trouble("one-sided close", "the manager")
    s.message("harbour", "Cedar-R", "close", "legend")
    s.tell("question", id="q1", owner="harbour", about="legend", state="open")


def final_admission(s):
    s.admit("harbour", ("Birch", "Cedar"), ("time", "legend"), "Quill")
    for pair, task in (("Birch", "time"), ("Cedar", "legend")):
        s.start("harbour", pair, task)
    for task in ("time", "legend"):
        s.hand("harbour", task)
        s.merge("harbour", task)
    s.close("harbour", "time")
    s.tell("campaign", owner="harbour", state="consolidating", by="manager")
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
    s.ordinary("Elm", "pace-in-kilometres", "elm-1")
    s.trouble("the line has moved")
    head = s.heads["harbour"]
    refused = s.submit("harbour", head, "refused", "the line has moved", base=old)
    broken = s.take_in("harbour", "time")
    s.tell("campaign", owner="harbour", state="active", by="dispatcher", repair="time", submission=refused, trial=broken)
    for seat in s.seats("Birch"):
        s.tell("session", seat=seat, number=2)
        s.sessions[seat] = 2
    s.start("harbour", "Birch", "time")
    # The correction works on the last passing head and when the new pace reaches it.
    card = s.git.files(head)["card.py"].replace("from pace import minutes", "from pace import minutes, METRES_PER_UNIT")
    revision = "time-repaired"
    s.git.change(revision, {"card.py": card.replace("minutes(length(points))", "minutes(length(points) / METRES_PER_UNIT)")}, head)
    s.hand("harbour", "time", revision)
    combined = s.name(s.git.merge(revision, s.tip), "harbour")
    if s.advance("harbour", combined, s.merged["harbour"], revision, mainline=s.tip):
        s.tell("task", owner="harbour", task="time", state="on branch", pair="Birch")
    s.tell("campaign", owner="harbour", state="consolidating", by="manager")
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
    s.tell("campaign", owner="harbour", state="paused", by=PERSON, why="the card isn't wanted any more")
    s.message("harbour", "Birch-R", "start", "kilometres", "withdrawn", same=doubtful)
    s.message("harbour", "Birch-W", "close", "kilometres")
    s.close("harbour", "legend")
    s.tell("task", owner="harbour", task="kilometres", state="blocked", pair="Birch", why="the campaign ends")
    s.tell("campaign", owner="harbour", state="abandoned", open=["kilometres", "q1"], by=PERSON, why="the card isn't wanted any more")
    for revision in ("kilometres", "legend", s.heads["harbour"]):
        if s.git.files(revision):
            s.tell("kept", owner="harbour", revision=revision)
    s.free("harbour", "Birch", "Cedar")


def ordinary(s):
    rounds = {task: f"{pair.lower()}-1" for task, pair in FIVE.items()}
    for task, pair in FIVE.items():
        s.start(rounds[task], pair, task)
    for task in FIVE:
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
        "ordinary": ordinary}


def example(name, repository):
    """The facts of the invented good run of one scenario. REPOSITORY gets the commits that the story needs."""
    story = Story(repository)
    RUNS[name](story)
    return story.facts
