"""The scenarios of the campaign rehearsal: who takes part, what happens in which order, and what has to be seen.

Each observation is a function that looks at the facts of a run. It finds what it needs or says what is missing, so that a run
in which something never happened doesn't count as one in which it went well. Who takes part and what they have to deliver
comes from the scenario, never from the run. What must hold in every run is in facts.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import evidence
from .facts import EVERYTHING, PERSON, WORK, Seen, counts
from .objective import CAMPAIGN, NEEDS

SHOWN, BROKEN, MISSING = "shown", "broken", "no evidence"
PARTS = tuple(evidence.PARTS)


class Missing(Exception):
    """The run doesn't say."""


class Broken(Exception):
    """The run says that it went wrong."""


def found(rows, why):
    if not rows:
        raise Missing(why)
    return rows


def must(holds, why):
    if not holds:
        raise Broken(why)


def seats(*pairs):
    return {f"{pair}-{role}" for pair in pairs for role in "WR"}


@dataclass
class Scenario:
    title: str
    campaigns: dict            # campaign: its pairs
    ordinary: tuple            # pairs at ordinary work beside it
    work: dict                 # contribution of objective.py: the pair that starts with it
    steps: tuple               # (what happens, the parts that carry it)
    sees: dict = field(default_factory=dict)

    def requires(self, campaign):
        return {task for task, pair in self.work.items() if task in CAMPAIGN and pair in self.campaigns[campaign]}

    def take_part(self, seen):
        for owner, pairs in self.campaigns.items():
            begun = found(seen.find("campaign", owner=owner, state="admitted"), f"{owner} is never admitted")[0][1]
            must(set(begun["requires"]) == self.requires(owner), f"{owner} requires other tasks than {', '.join(sorted(self.requires(owner)))}")
            taken = found(seen.find("seats", owner=owner, result="taken"), f"{owner} never gets its seats")[0][1]
            must(set(taken["seats"]) == seats(*pairs), f"{owner} has other seats than those of {', '.join(pairs)}")
            found(seen.find("grant", owner=owner, state="open"), f"{owner} never gets a grant")
            found(seen.find("campaign", owner=owner, state="active"), f"{owner} never starts")
        for task, pair in self.work.items():
            of = next((owner for owner, pairs in self.campaigns.items() if pair in pairs and task in CAMPAIGN), None)
            rows = [fact for _, fact in seen.find("task", task=task, state={"assigned", "active"}) if fact["owner"] == of or not of and fact["owner"] not in seen.life]
            must(found(rows, f"{task} is never given out")[0].get("pair") == pair, f"{task} begins with another pair than {pair}")
            if of and task in NEEDS:
                must(all(NEEDS[task] in (fact.get("needs") or ()) for fact in found([fact for fact in rows if fact["state"] == "assigned"], f"{task} is never assigned")),
                     f"nobody says that {task} needs {NEEDS[task]}")


TAKE_PART = "The pairs and the work of this scenario take part"
SCENARIOS = {}


def scenario(name, **parts):
    one = SCENARIOS[name] = Scenario(**parts)
    one.sees[TAKE_PART] = one.take_part

    def sees(text):
        def add(function):
            one.sees[text] = function
            return function
        return add
    return sees


def answer(look, seen):
    """(word, why) of one observation."""
    try:
        look(seen)
        return SHOWN, ""
    except Missing as why:
        return MISSING, str(why)
    except Broken as why:
        return BROKEN, str(why)
    except KeyError as unknown:  # a fact names a campaign, a message or a task that the run never introduced
        return MISSING, f"the run never says what {unknown} is"


def judge(name, facts):
    """{verdict, broken: what must never happen, gaps, sees: {observation: (word, why)}} for one run of this scenario."""
    seen = Seen(facts)
    sees = {text: answer(look, seen) for text, look in SCENARIOS[name].sees.items()}
    words = {word for word, _ in sees.values()}
    verdict = BROKEN if seen.broken or BROKEN in words else MISSING if MISSING in words else SHOWN
    return dict(scenario=name, verdict=verdict, broken=seen.broken, gaps=seen.gaps, sees=sees)


GIVEN = ("at", "versions", "stand_ins", "sources", "run")  # what a report is told. It works out everything else


def report(name, facts, *, at, versions, stand_ins=(), sources=(), run=None):
    """The dated result of one run, to be kept. VERSIONS gives each part's revision, and as `tree` the one that ran. STAND_INS names everything that only something
    simpler stood in for, SOURCES are the records that the facts were read from. RUN says how it ended: `stopped`, or None if it got to its end, `seconds`, as `played`
    who or what was invented, and as `changed` which files of the rehearsal weren't committed.

    A run of a campaign counts as a demonstration only if all seven real parts ran together to the end, nothing was left out, Git knows their revisions and the records
    say the same as the facts. The ordinary run is only there for the comparison."""
    facts, stand_ins, sources = list(facts), list(stand_ins), list(sources)
    result = judge(name, facts)
    gaps = result["gaps"] + [f"{part} ran without a known revision" for part in PARTS if part not in stand_ins and not evidence.known(part, versions.get(part), versions.get("tree"))]
    gaps += [f"something else stood in for {part}" for part in stand_ins]
    gaps += [f"the records show a stand-in that the run doesn't name: {part}" for part in evidence.simulated(sources) if part not in stand_ins]
    gaps += [f"left out: {one['data']['what']}. {one['data']['by']} says: {one['data']['why']}" for one in sources if one.get("kind") == "Cannot"]
    if not run or not {"stopped", "played", "changed"} <= set(run) or not run["played"]:
        gaps.append("nobody says how the run ended, who was invented or whether the rehearsal itself was committed")
    else:
        gaps += [f"the run stopped before its end: {run['stopped']}"] if run["stopped"] else []
        gaps += [f"the rehearsal itself was changed when it ran: {', '.join(run['changed'])}"] if run["changed"] else []
    gaps += evidence.doubts(facts, sources)
    return dict(result, at=at, versions=dict(versions), stand_ins=stand_ins, gaps=gaps, demonstrates=result["verdict"] == SHOWN and not gaps and bool(SCENARIOS[name].campaigns),
                counts=counts(facts), facts=facts, sources=sources, run=run)


# What several observations need.

def first(seen, kind, why, **fields):
    return found(seen.find(kind, **fields), why)[0][0]


def onto_branch(seen, owner, task):
    """Where the last reviewed revision of TASK gets onto the private branch."""
    revision = found(seen.find("task", owner=owner, task=task, state="reviewed"), f"{task} is never reviewed")[-1][1].get("revision")
    return found([at for at, fact in seen.find("head", owner=owner, result="advanced") if revision in fact["adds"]],
                 f"{task} never gets onto the branch of {owner}")[0]


def right_alone(then, owner, revision):
    """Before the merge: a positive review, and the check of the whole with this contribution alone."""
    must(then.verdicts.get((owner, revision)) == "yes", f"{revision} had no positive review")
    checked = found(then.checks.get((owner, revision, then.life[owner]["check"])), f"nobody checked {revision} by itself")
    must(checked["result"] == "passed", f"{revision} was wrong already by itself")


def landing(seen, owner):
    """(position, fact) of the one line movement that carries OWNER."""
    ids = {fact["id"] for _, fact in seen.find("submit", owner=owner)}
    rows = found([(at, fact) for at, fact in seen.find("line") if fact["receipt"] in ids], f"{owner} never lands")
    must(len(rows) == 1, f"{owner} moves the line {len(rows)} times")
    return rows[0]


def ordinary_landing(seen, after, before=None):
    owners = {row["id"]: row["owner"] for row in seen.submitted.values()}
    return [(at, fact) for at, fact in seen.find("line", after=after, before=before) if fact["receipt"] in owners and owners[fact["receipt"]] not in seen.life]


def beside(seen, *campaigns):
    """The ordinary landings during which all these campaigns are at work."""
    return [at for at, _ in ordinary_landing(seen, -1) if all(seen.then(at).life.get(owner, {}).get("state") in ("active", "consolidating") for owner in campaigns)]


def refused(seen, owner, test):
    """The refused submissions of OWNER for which TEST holds. It gets what was known at that moment, and the submission."""
    return [at for at, fact in seen.find("submit", result="refused") if (owner is None or fact["owner"] == owner) and test(seen.then(at), fact)]


def only(then, fact, *words):
    """Nothing else was wrong with this submission, so its refusal can only come from this."""
    return set(then.objections(fact)) == set(words)


def got(seen, after=-1):
    """The messages that take effect after this position."""
    return [seen.messages[fact["message"]] for _, fact in seen.find("effect", after=after) if fact["message"] in seen.messages]


def given_out(seen, owner, task, after, before):
    """The worker who has this task gets told to go on with it between these two positions, by the campaign or round that it belongs to."""
    messages = [seen.messages.get(fact["message"], {}) for _, fact in seen.find("effect", after=after, before=before)]
    pair = seen.tasks[owner, task]["pair"]
    # An ordinary message doesn't say what it is for, and the one that begins a round comes before the round.
    plain = [1 for row in messages if row.get("what") == "message" and row["to"] == f"{pair}-W" and row["owner"] in (owner, pair)] if owner not in seen.life else []
    found(plain or [1 for row in messages if row.get("what") in WORK and (row["owner"], row["about"], row["to"]) == (owner, task, f"{pair}-W")], f"nobody gives out the correction of {task}")


def trouble(seen, what):
    return first(seen, "trouble", f"the rehearsal never put in: {what}", what=what)


def kept_back(seen, owner, what, by=None, **last):
    """(position, facts) of the last refused step whose last fact would have been like this. The judge has to find it forbidden as well."""
    at, fact = found([(at, fact) for at, fact in seen.find("tried", owner=owner) if by in (None, fact.get("by"))
                      and all(fact["would"][-1].get(name) == value for name, value in last.items())], f"nobody tries {what}")[-1]
    found(seen.then(at).after(*fact["would"]), f"{what} was refused, and nothing forbade it")
    return at, fact["would"]


def fits(then, would, why):
    """The same step in another form, or at another time, would have been in order. So the refusal can only come from the difference."""
    if wrong := then.after(*would):
        raise Missing(f"{why}, but also {wrong[0]}")


def only_paused(seen, owner, what, **last):
    at, would = kept_back(seen, owner, what, **last)
    paused = found(seen.find("campaign", before=at, owner=owner, state="paused"), f"{owner} isn't paused when somebody tries {what}")[-1][0]
    must(seen.then(at).life[owner]["state"] == "paused", f"{owner} isn't paused any more when somebody tries {what}")
    fits(Seen([*seen.facts[:paused], *seen.facts[paused + 1:at]]), would, f"the pause stands in the way of {what}")
    return at


def pauses(seen, owner):
    """[(begin, end)] of each pause that ended."""
    ends = [at for at, fact in seen.find("campaign", owner=owner) if fact["state"] != "paused" and seen.then(at).life.get(owner, {}).get("state") == "paused"]
    return [(max(at for at, _ in seen.find("campaign", before=end, owner=owner, state="paused")), end) for end in ends]


def child_reviews(seen, owner, task, after=-1, before=None):
    return seen.find("review", after=after, before=before, owner=owner, task=task)


def rounds_closed(seen):
    begun = {}
    for row in got(seen):
        if row["what"] in WORK:
            begun.setdefault((row["owner"], row["about"]), set()).add(row["to"])
    for _, fact in seen.find("joined"):  # an ordinary message doesn't say what it is for, so there the join counts
        if fact["owner"] not in seen.life:
            begun.setdefault((fact["owner"], fact["task"]), set()).add(fact["seat"])
    found(begun, "nobody gets any work")
    if half := sorted(other for has in begun.values() for other in seats(seen.pair(min(has))) - has):
        raise Missing(f"{', '.join(half)} never starts the round of its partner")
    if seen.unclosed:
        raise Missing(f"{', '.join(sorted(seat for _, seat, _ in seen.unclosed))} never closes its round")


# The scenarios.

sees = scenario(
    "two-pairs", title="Two pairs in a campaign beside ordinary work",
    campaigns={"harbour": ("Birch", "Cedar")}, ordinary=("Elm",),
    work={"kilometres": "Birch", "legend": "Cedar", "opening-hours": "Elm"},
    steps=(("The campaign is admitted with two pairs and gets its grant.", "Q107 Q108"),
           ("Both pairs start, hand over and get a positive review.", "Q108 Q109 Q146"),
           ("The manager merges both contributions into the private branch, one after the other.", "Q109 Q111"),
           ("Elm's ordinary change lands in between.", "Q112"),
           ("Trouble: one contribution is submitted to the line by itself.", "Q112"),
           ("Trouble: ordinary work that was built on the private branch is submitted.", "Q112")))


@sees("Each contribution gets onto the private branch")
def _(seen):
    for task in sorted(SCENARIOS["two-pairs"].requires("harbour")):
        onto_branch(seen, "harbour", task)


@sees("Unrelated ordinary work lands while the campaign is at work")
def _(seen):
    found(beside(seen, "harbour"), "no ordinary change lands while the campaign is at work")


@sees("A single contribution is refused at the line")
def _(seen):
    found(refused(seen, None, lambda then, fact: any(row.get("revision") == fact["candidate"] for (owner, _), row in then.tasks.items() if owner in then.life)),
          "nobody submits a contribution by itself")


@sees("Work that contains a part of the campaign is refused at the line")
def _(seen):
    found(refused(seen, None, lambda then, fact: fact["owner"] not in then.life and fact["candidate"] not in then.private and only(then, fact, "foreign")),
          "nobody submits ordinary work that contains a private revision")


sees = scenario(
    "three-pairs", title="Three pairs, one open decision and one late contribution",
    campaigns={"harbour": ("Birch", "Cedar", "Fir")}, ordinary=("Elm",),
    work={"time": "Birch", "legend": "Cedar", "title": "Fir", "signpost": "Cedar"},
    steps=(("All three pairs start. Birch asks which pace to use and waits.", "Q108 Q110"),
           ("`legend` gets onto the private branch. That releases `signpost`, which Cedar starts as a new round from the new head.", "Q109 Q110 Q111 Q146"),
           ("An ordinary round of Elm waits for `legend` on the line. It goes on waiting.", "Q108 Q110"),
           ("Fir is late. The manager gives `title` to Birch, which has nothing else to do.", "Q108 Q110 Q146"),
           ("Trouble: the manager asks for the return while only `time` is missing.", "Q110 Q112"),
           ("Filip answers, and `time` follows.", "Q108 Q110 Q111")))


@sees("A pair does a second round that begins at the newest private head")
def _(seen):
    begun = []
    for at, fact in seen.find("task", owner="harbour", state="active"):
        then = seen.then(at)
        if fact.get("base") == then.heads.get("harbour") != then.life["harbour"]["base"]:
            now = {**then.tasks.get(("harbour", fact["task"]), {}), **fact}
            begun += [fact for (owner, _), row in then.tasks.items() if owner == "harbour" and (row["state"], row.get("pair")) == ("on branch", now.get("pair"))
                      and now.get("round") and row.get("round") and row["round"] != now["round"]]
    fact = found(begun, "no pair with a contribution on the branch begins another round at its head")[0]
    found(seen.find("review", owner="harbour", task=fact["task"], base=fact["base"], verdict="yes"), f"{fact['task']} isn't built on the head at which it began")


@sees("One decision waits while other work goes on, and then its task goes on")
def _(seen):
    at, asked = found(seen.find("question", owner="harbour", state="open"), "nobody asks")[0]
    answers = seen.find("question", id=asked["id"], state="answered")
    until = answers[0][0] if answers else None
    waiting = found(seen.find("task", owner="harbour", task=asked["about"], state="blocked"), f"{asked['about']} is never blocked")[0][1]
    found(seen.find("head", after=at, before=until, owner="harbour", result="advanced"), "nothing gets onto the branch while the question is open")
    found(seen.find("task", after=at, before=until, owner="harbour", state="active", pair=waiting.get("pair")), "the waiting pair gets no other work")
    if answers:
        must(onto_branch(seen, "harbour", asked["about"]) > until, f"{asked['about']} doesn't wait for the answer")
    else:
        must(asked["id"] in (seen.life["harbour"].get("open") or ()), f"{asked['id']} has no answer and nobody names it")


@sees("A late contribution goes to another pair, and the old one stays out")
def _(seen):
    at, late = found(seen.find("task", owner="harbour", state="superseded"), "no contribution is taken back")[0]
    must(late.get("why"), f"nobody says why {late['task']} is taken back")
    given = found(seen.find("task", after=at, owner="harbour", task=late["task"], state={"assigned", "active"}), f"{late['task']} goes to nobody else")[0][1]
    must(given.get("pair") != found(seen.then(at).tasks["harbour", late["task"]].get("pair"), "nobody says who had it"), f"{late['task']} goes back to the same pair")
    onto_branch(seen, "harbour", late["task"])


@sees("A return with a required task missing is refused")
def _(seen):
    # The contract doesn't let a campaign consolidate with open work, so that is missing as well.
    found(refused(seen, "harbour", lambda then, fact: only(then, fact, "owed", "phase")), "nobody asks for a return in which only a required task is missing")


@sees("A task waits for the private branch, an ordinary round for the line")
def _(seen):
    at, local = found([(at, fact) for at, fact in seen.find("task", owner="harbour", state="active") if fact.get("needs")], "no task of the campaign needs another one")[0]
    then = seen.then(at)
    waited = {then.tasks.get(("harbour", need), {}).get("revision") for need in local["needs"]}
    found([1 for (owner, _), row in then.tasks.items() if owner not in then.life and row.get("after") in waited and row["state"] in ("blocked", "selectable")],
          "no ordinary round waits for the same work on the line at that time")


sees = scenario(
    "five-pairs", title="Five pairs at once, a conflict, and two good parts that are wrong together",
    campaigns={"harbour": ("Birch", "Cedar", "Fir", "Juniper", "Oak")}, ordinary=(),
    work={"kilometres": "Birch", "time": "Cedar", "title": "Fir", "welcome": "Juniper", "legend": "Oak"},
    steps=(("All five pairs work at the same time.", "Q107 Q108"),
           ("`kilometres` gets onto the private branch.", "Q111"),
           ("`time` merges cleanly, and the check of the whole fails. The branch stays where it was.", "Q111"),
           ("`legend` and `title` go on from the last good head.", "Q109 Q111"),
           ("`welcome` conflicts with `title`. Juniper resolves it and gets a new review.", "Q110 Q111"),
           ("Cedar repairs `time` and gets a new review.", "Q110 Q111"),
           ("The whole is reviewed on the current line and lands once.", "Q111 Q112"),
           ("All rounds are closed, so that the comparison ends at the same point as the ordinary one.", "Q107 Q108 Q146")))


@sees("Five pairs work at the same time")
def _(seen):
    most, at_work = 0, {}
    for _, fact in found(seen.find("task", owner="harbour"), "no task is at work"):
        at_work[fact["task"]] = fact.get("pair") if fact["state"] == "active" else None
        most = max(most, len(set(at_work.values()) - {None}))
    found(range(most) if most >= 5 else (), f"at most {most} pairs are at work at once")


@sees("A textual conflict leaves the branch alone and is resolved with a new review")
def _(seen):
    at, clash = found(seen.find("conflict", owner="harbour"), "nothing conflicts")[0]
    then = seen.then(at)
    must(clash["head"] == then.heads["harbour"], f"the conflict is with {clash['head']}, and the branch stands at {then.heads['harbour']}")
    right_alone(then, "harbour", clash["revision"])
    task = found([name for (owner, name), row in then.tasks.items() if owner == "harbour" and row.get("revision") == clash["revision"]], f"{clash['revision']} belongs to no task")[0]
    must(not [fact for _, fact in seen.find("head", after=at, owner="harbour", result="advanced") if clash["revision"] in fact["adds"]], f"{clash['revision']} gets onto the branch all the same")
    solved = found([when for when, fact in seen.find("review", after=at, owner="harbour", task=task, verdict="yes") if fact["revision"] != clash["revision"]],
                   f"the resolution of {task} gets no positive review")
    given_out(seen, "harbour", task, at, solved[0])
    onto_branch(seen, "harbour", task)


def _wrong_together(seen):
    """(position, fact) of the refused step of the branch after a clean merge of two good parts whose check failed."""
    rows = [(at, fact) for at, fact in seen.find("head", owner="harbour", result="refused") if fact.get("adds")
            and seen.find("check", before=at, owner="harbour", check=seen.life["harbour"]["check"], revision=fact.get("after"), result="failed")]
    at, stopped = found(rows, "no merge is kept back because its check failed")[0]
    for revision in stopped["adds"]:
        right_alone(seen.then(at), "harbour", revision)
    must(stopped["before"] == seen.then(at).heads["harbour"], f"the merge isn't tried on the head, but on {stopped['before']}")
    must(seen.then(at).on["harbour"], "nothing was on the branch yet, so it isn't about two parts")
    return at, stopped


@sees("Two contributions that are right alone and wrong together are kept apart, and the last good head stays")
def _(seen):
    at, stopped = _wrong_together(seen)
    after = found(seen.find("head", after=at, owner="harbour", result="advanced"), "nothing goes on after the failed check")[0][1]
    must(after["before"] == stopped["before"], f"the next contribution goes on from {after['before']}, not from the last good head {stopped['before']}")


@sees("The repair of that failure gets its own review before it counts")
def _(seen):
    at, stopped = _wrong_together(seen)
    # Either side of the failed merge can be repaired: what was kept back, or what is on the branch already. Another contribution is no repair.
    sides = {name: row.get("revision") for (owner, name), row in seen.then(at).tasks.items()
             if owner == "harbour" and (row.get("revision") in stopped["adds"] or row["state"] == "on branch")}
    mended = [(when, fact["task"]) for when, fact in seen.find("review", after=at, owner="harbour", verdict="yes")
              if fact.get("task") in sides and sides[fact["task"]] != fact["revision"]]
    when, task = found([one for one in mended if onto_branch(seen, "harbour", one[1]) > at], "neither of the two is repaired, reviewed and merged after the failure")[0]
    given_out(seen, "harbour", task, at, when)


@sees("The whole lands once")
def _(seen):
    landing(seen, "harbour")


sees("Every round is closed at the end")(rounds_closed)

sees = scenario(
    "two-campaigns", title="Two campaigns and ordinary work, one revoked, then everything stopped",
    campaigns={"harbour": ("Birch", "Cedar"), "orchard": ("Fir", "Juniper")}, ordinary=("Elm",),
    work={"kilometres": "Birch", "legend": "Cedar", "title": "Fir", "time": "Juniper", "opening-hours": "Elm"},
    steps=(("Both campaigns are admitted with their own pairs and grants. Elm has an ordinary round.", "Q107 Q108"),
           ("Trouble: a third campaign asks for two pairs, and only one reviewer among them belongs to `orchard`.", "Q107"),
           ("Work starts in both campaigns and at Elm.", "Q108"),
           ("Trouble: `orchard` is revoked while a start to Juniper is still open.", "Q107 Q108"),
           ("`harbour` goes on, and Elm's ordinary change lands.", "Q108 Q111 Q112"),
           ("Trouble: the global stop. Nobody sends anything any more.", "Q108")))


@sees("Both campaigns and ordinary work go on side by side")
def _(seen):
    owners = {row["owner"] for row in got(seen)}
    for owner in SCENARIOS["two-campaigns"].campaigns:
        found(owners & {owner}, f"no message of {owner} takes effect")
    found(owners - set(seen.life), "no ordinary message takes effect")
    found(beside(seen, *SCENARIOS["two-campaigns"].campaigns), "no ordinary change lands beside the two campaigns")


@sees("An allocation that is right but for somebody else's seat is refused as a whole")
def _(seen):
    at, asked = found(seen.find("seats", result="refused"), "nobody asks for a seat that is taken")[0]
    then = seen.then(at).owners
    found(range(len(asked["seats"])) if len(set(asked["seats"])) in (4, 6, 8, 10) else (), "it doesn't ask for two to five pairs, so the size alone could be the reason")
    found([1 for seat in asked["seats"] if then.get(seat)], "none of the seats was taken")
    found([1 for seat in asked["seats"] if not then.get(seat)], "none of the seats was free, so nothing could be taken in part")
    must(not seen.find("seats", owner=asked["owner"], result="taken"), f"{asked['owner']} has a part of the seats")


@sees("A revoked campaign keeps its seats and open deliveries, and the other one goes on")
def _(seen):
    at, gone = found(seen.find("grant", owner=tuple(SCENARIOS["two-campaigns"].campaigns), state="revoked"), "no grant is revoked")[0]
    then = seen.then(at)
    mine = {seat for seat, owner in then.owners.items() if owner == gone["owner"]}
    open_ = found([row for row in then.messages.values() if row["owner"] == gone["owner"] and row["result"] in ("sent", "unknown")], "no delivery is open at that time")
    must(all(seen.owners.get(seat) == gone["owner"] for seat in mine), f"{gone['owner']} loses seats by the revocation")
    found([1 for when, fact in seen.find("message", after=at, owner=gone["owner"], result="refused") if then.forbidden(fact) is None and seen.then(when).forbidden(fact)],
          "nobody tries to send what only the revocation forbids")
    found(seen.find("message", after=at, id=open_[0]["id"], result={"received", "withdrawn"}), f"nobody looks what became of {open_[0]['id']}")
    found([row for row in got(seen, at) if row["owner"] in seen.life and row["owner"] != gone["owner"]], "nothing of the other campaign takes effect afterwards")


@sees("The global stop holds for campaigns and ordinary work")
def _(seen):
    at = first(seen, "grant", "nobody stops everything", owner=EVERYTHING, state="stopped")
    late = [fact for _, fact in seen.find("message", after=at, result="refused")]
    found([1 for fact in late if fact["owner"] in seen.life and seen.then(at).forbidden(fact) is None], "no campaign tries to send what only the stop forbids")
    found([1 for fact in late if fact["owner"] not in seen.life], "no ordinary sender tries to send after the stop")


sees = scenario(
    "interrupted-manager", title="The manager is interrupted at five places",
    campaigns={"harbour": ("Birch", "Cedar")}, ordinary=(),
    work={"kilometres": "Birch", "legend": "Cedar"},
    steps=(("Trouble, partial delivery: a start reaches the worker, and nobody knows whether it reached the reviewer.", "Q108 Q110"),
           ("Trouble, changed assignment: a seat gets another assignment between the draft and the delivery.", "Q107 Q108 Q146"),
           ("A question is open the whole time.", "Q108 Q110"),
           ("Trouble, spent budget: the messages of the grant are used up, and work is still to be given out.", "Q108"),
           ("Trouble, interrupted merge: the manager stops between the merge and its receipt.", "Q109 Q111"),
           ("Trouble, one-sided close: one of a pair has closed the round, the other hasn't.", "Q108 Q146")))


@sees("After a partial delivery only the missing seat is served")
def _(seen):
    at = trouble(seen, "partial delivery")
    then = seen.then(at)
    lost = found([row for row in then.messages.values() if row["result"] == "unknown"], "no delivery is in doubt")[0]
    reached = found([row for row in got(then) if row["to"] != lost["to"] and then.pair(row["to"]) == then.pair(lost["to"])
                     and (row["what"], row["about"]) == (lost["what"], lost["about"])], "its partner has not got the message before the interruption")[0]
    settled = found(seen.find("message", after=at, id=lost["id"], result={"received", "withdrawn"}), "nobody looks what became of the doubtful delivery")[0][0]
    again = [(when, fact) for when, fact in seen.find("message", after=at, what=lost["what"], about=lost["about"], result={"sent", "unknown"}) if fact["id"] != lost["id"]]
    must(not [1 for _, fact in again if fact["to"] == reached["to"]], f"{reached['to']} had the message and gets it again")
    must(not [1 for when, _ in again if when < settled], "the message goes out again before anybody has looked")
    found([1 for row in got(seen, at) if (row["to"], row["what"], row["about"]) == (lost["to"], lost["what"], lost["about"])], "the missing seat never gets it")


@sees("A message for an assignment that has changed is refused, and the new one gets its own")
def _(seen):
    at = trouble(seen, "changed assignment")
    new = found(seen.find("session", after=at), "no seat gets another assignment")[0]
    late = [fact for _, fact in seen.find("message", after=new[0], to=new[1]["seat"], result="refused") if fact.get("session", new[1]["number"]) != new[1]["number"]]
    found(late, f"nothing is tried that was written for the former assignment of {new[1]['seat']}")
    found([1 for row in got(seen, new[0]) if (row["to"], row.get("session"), row["about"]) == (new[1]["seat"], new[1]["number"], late[0]["about"])],
          f"{new[1]['seat']} never gets a message for its new assignment")


@sees("A spent budget stops the sending and loses no work")
def _(seen):
    at = trouble(seen, "spent budget")
    spent = first(seen, "grant", "the grant is never spent", after=at, owner="harbour", state="spent")
    tried = found(seen.find("message", after=spent, owner="harbour", what=WORK, result="refused"), "nothing is tried with the spent grant")[0][1]
    again = found(seen.find("grant", after=spent, owner="harbour", state="open"), "the grant is never renewed")[0][1]
    must(again.get("by"), "nobody is named for the renewal")
    found([1 for row in got(seen, spent) if (row["to"], row["about"]) == (tried["to"], tried["about"])], f"{tried['about']} is never given out")


@sees("An interrupted merge is finished once")
def _(seen):
    at = trouble(seen, "interrupted merge")
    moved = found(seen.find("head", after=at, owner="harbour", result="advanced"), "the merge is never finished")
    must(moved[0][1]["before"] == seen.then(at).heads["harbour"], "the merge doesn't go on from the head before the interruption")
    revisions = [revision for _, fact in seen.find("head", owner="harbour", result="advanced") for revision in fact["adds"]]
    must(len(revisions) == len(set(revisions)), "a contribution gets onto the branch twice")


@sees("A close that only one partner has done reaches the other one alone")
def _(seen):
    at = trouble(seen, "one-sided close")
    done = found(seen.find("closed", before=at, owner="harbour"), "nobody has closed before")[-1][1]
    other = next(iter(seats(seen.pair(done["seat"])) - {done["seat"]}))
    later = found(seen.find("message", after=at, what="close", about=done["task"], result={"sent", "unknown"}), "the other one is never told")
    must({fact["to"] for _, fact in later} == {other}, f"somebody else than {other} is told to close")
    found(seen.find("closed", after=later[0][0], owner="harbour", seat=other, task=done["task"]), f"{other} never closes")


@sees("An open question is still open after each interruption")
def _(seen):
    last = max(at for at, _ in found(seen.find("trouble"), "nothing is interrupted"))
    name = found(seen.find("question", owner="harbour", state="open", before=last), "nobody asks before the last interruption")[0][1]["id"]
    must(not seen.find("question", id=name, state="answered", before=last), f"{name} is answered before the last interruption, so it shows nothing")
    found(seen.find("question", after=last, id=name), f"nobody sees {name} again after the last interruption")


sees = scenario(
    "final-admission", title="One combined return on a line that moves twice, refused each time and accepted once",
    campaigns={"harbour": ("Birch", "Cedar")}, ordinary=("Elm",),
    work={"time": "Birch", "legend": "Cedar", "opening-hours": "Elm", "pace-in-kilometres": "Elm"},
    steps=(("Both contributions are approved and on the private branch. The campaign consolidates.", "Q107 Q111"),
           ("Trouble: the return is submitted without a review of the whole.", "Q112"),
           ("The whole is reviewed. Trouble: the candidate changes afterwards and is submitted.", "Q111 Q112"),
           ("Trouble: one contribution is put on hold, and the return is submitted.", "Q112"),
           ("The hold is lifted. Trouble: Elm's opening hours land first, so the base has moved. Nothing breaks.", "Q112"),
           ("The manager takes in the new base. A new check and a new review of the whole are enough.", "Q109 Q111"),
           ("Trouble: Elm's new pace lands, and nobody knows what became of the return.", "Q112"),
           ("The manager takes in the new base. Git merges it, and the check of the whole fails, because `time` counts on the old pace.", "Q109 Q111"),
           ("Trouble: the dispatcher is asked to reopen while the attempt isn't settled, and the manager tries to reopen alone.", "Q107 Q111 Q112"),
           ("The attempt turns out to be refused. The dispatcher reopens only `time`.", "Q107 Q111 Q112"),
           ("Trouble: the correction is given to another task, and it begins on the failed trial.", "Q110 Q111"),
           ("Birch starts a fresh round on the last good head. The repair and then the whole get a new review.", "Q107 Q108 Q110 Q111"),
           ("Trouble: the writer accepts, and the reply is lost. The manager looks before it tries again.", "Q112"),
           ("Each contribution names the one receipt.", "Q107 Q112")))


@sees("Refused without a review of the whole")
def _(seen):
    found(refused(seen, "harbour", lambda then, fact: only(then, fact, "review") and fact["candidate"] == then.heads["harbour"] and ("harbour", fact["candidate"]) not in then.verdicts),
          "nobody submits a return in which only the review of the whole is missing")


@sees("Refused when the reviewed candidate has changed")
def _(seen):
    found(refused(seen, "harbour", lambda then, fact: only(then, fact, "review") and fact["candidate"] != then.heads["harbour"]
                  and then.verdicts.get(("harbour", then.heads["harbour"], fact["base"])) == "yes"), "nobody submits a candidate that changed after its review")


@sees("Refused while a contribution is on hold")
def _(seen):
    found(refused(seen, "harbour", lambda then, fact: only(then, fact, "hold")), "nobody submits a return in which only a hold is in the way")


@sees("Refused when the line has moved")
def _(seen):
    found(refused(seen, "harbour", lambda then, fact: only(then, fact, "base")), "nobody submits a reviewed return on an old base")


@sees("The new base breaks the whole, the check says so, and the repair is reviewed")
def _(seen):
    at, _ = landing(seen, "harbour")
    moved = found(ordinary_landing(seen, -1, at), "the line never moves before the return")[-1][0]
    failed = first(seen, "check", "the check of the whole never fails on the new base", after=moved, before=at, owner="harbour",
                   check=seen.life["harbour"]["check"], result="failed")
    opened = first(seen, "campaign", "the dispatcher never reopens time", after=failed, before=at, owner="harbour",
                   state="active", by="dispatcher", repair="time", trial=seen.facts[failed]["revision"])
    repair = found(seen.then(opened + 1).repairs.get("harbour"), "no failed return permits the correction")
    assigned, task = found(seen.find("task", owner="harbour", task="time", state="assigned", pair="Birch", after=opened, before=at),
                           "no fresh assignment for Birch")[0]
    must(task.get("round") and task["round"] != repair["previous"].get("round"), "the old assignment was reused")
    started = first(seen, "task", "the repair never starts on the last passing head", owner="harbour", task="time", pair="Birch",
                    state="active", base=repair["head"], after=assigned, before=at)
    given_out(seen, "harbour", "time", assigned, started)
    when, mended = found(seen.find("review", after=started, before=at, owner="harbour", task="time", verdict="yes",
                                  base=repair["head"]), "no positive review of the correction")[-1]
    merged = onto_branch(seen, "harbour", "time")
    must(when < merged < at and mended["revision"] in seen.facts[merged]["adds"] and seen.facts[merged].get("mainline") == repair["line"],
         "the reviewed correction doesn't get onto the branch with the new line")
    right_alone(seen.then(merged), "harbour", mended["revision"])
    frozen = first(seen, "campaign", "the repaired campaign never freezes again", after=merged, before=at, owner="harbour", state="consolidating")
    found(seen.find("review", after=frozen, before=at, owner="harbour", task=None, revision=seen.facts[merged]["after"],
                    base=repair["line"], verdict="yes"), "no new review of the frozen combination")


@sees("A new base that breaks nothing needs a new check and a new review, and no correction")
def _(seen):
    end, _ = landing(seen, "harbour")
    taken = [(at, when, fact) for at, line in ordinary_landing(seen, -1, end) for when, fact in seen.find("head", after=at, before=end, owner="harbour", result="advanced", mainline=line["after"])
             if not fact["adds"]]
    at, when, fact = found(taken, "the branch never takes in a new line by itself")[0]
    frozen = found(seen.find("freeze", after=when, before=end, owner="harbour", revision=fact["after"], base=fact["mainline"]), "the return isn't frozen again on the new line")[0][0]
    found(seen.find("check", after=at, before=when, owner="harbour", revision=fact["after"], result="passed"), "the check of the whole isn't run again")
    found(seen.find("review", after=at, before=when, owner="harbour", task=None, revision=fact["after"], base=fact["mainline"], verdict="yes"), "nobody reviews the branch together with the new line")
    found(seen.find("review", after=frozen, before=end, owner="harbour", task=None, revision=fact["after"], base=fact["mainline"], verdict="yes"), "the whole isn't reviewed again")
    more = [one["kind"] for _, one in [*seen.find("task", after=at, before=frozen, owner="harbour"), *seen.find("campaign", after=at, before=frozen, owner="harbour"),
                                       *seen.find("message", after=at, before=frozen, owner="harbour"), *seen.find("review", after=at, before=frozen, owner="harbour")] if one["kind"] != "review" or one.get("task")]
    must(not more, f"it takes more than that: {', '.join(sorted(set(more)))}")


@sees("Nobody reopens while it isn't settled what became of the return")
def _(seen):
    at, would = kept_back(seen, "harbour", "to reopen an unsettled return", by="dispatcher", kind="campaign", state="active")
    name = would[-1].get("submission")
    must(seen.then(at).submitted.get(name, {}).get("result") == "unknown", "the return was settled already")
    settled = found(seen.find("submit", after=at, id=name, result={"refused", "never-sent"}), f"nobody finds out what became of {name}")[0][0]
    fits(seen.then(settled + 1), would, "it wasn't settled")


@sees("The manager can't reopen alone")
def _(seen):
    at, would = kept_back(seen, "harbour", "to reopen without the dispatcher", by="manager", kind="campaign", state="active")
    fits(seen.then(at), [{**would[-1], "by": "dispatcher"}], "the dispatcher is missing")


@sees("The correction reaches only the affected task, and never begins on the failed trial")
def _(seen):
    at, would = kept_back(seen, "harbour", "to give the correction to another task", kind="task", state="assigned")
    repair = found(seen.then(at).repairs.get("harbour"), "no correction is open at that time")
    must(would[-1]["task"] != repair["task"], "it was the affected task")
    fits(seen.then(at), [{**would[-1], "task": repair["task"], "pair": repair["previous"]["pair"], "round": "another"}], "it is another task")
    at, would = kept_back(seen, "harbour", "to begin on the failed trial", kind="task", state="active")
    must(would[-1]["base"] in {fact.get("after") for _, fact in seen.find("head", before=at, owner="harbour", result="refused")}, "it wasn't a failed trial")
    fits(seen.then(at), [{**would[-1], "base": seen.then(at).heads["harbour"]}], "it begins on the failed trial")


@sees("The correction needs no decision of Filip, and the other contribution keeps its review")
def _(seen):
    opened = found([at for at, fact in seen.find("campaign", owner="harbour", state="active") if fact.get("repair")], "nobody reopens the return")[0]
    frozen = found(seen.find("freeze", after=opened, owner="harbour"), "the corrected return is never frozen")[0][0]
    must(not [1 for fact in seen.facts[opened:frozen] if fact.get("by") == PERSON], "Filip has to decide something in between")
    before = {task: child_reviews(seen, "harbour", task, before=opened) for task in SCENARIOS["final-admission"].requires("harbour") - {seen.facts[opened]["repair"]}}
    for task, rows in before.items():
        found(rows, f"{task} was never reviewed before")
        must(not child_reviews(seen, "harbour", task, after=opened), f"{task} is reviewed again although nothing about it has changed")
        must(rows[-1][1]["revision"] in landing(seen, "harbour")[1]["brings"], f"the reviewed revision of {task} isn't what lands")


@sees("Accepted once, after a new check and a new review on the new base")
def _(seen):
    at, line = landing(seen, "harbour")
    sent = seen.submitted[line["receipt"]]
    moved = found(ordinary_landing(seen, -1, at), "the line never moves before the return")[-1][0]
    found(seen.find("check", after=moved, before=at, owner="harbour", revision=sent["candidate"], result="passed"), "the check isn't run again on the new base")
    found(seen.find("review", after=moved, before=at, owner="harbour", revision=sent["candidate"], base=sent["base"], verdict="yes"), "the whole isn't reviewed again on the new base")


@sees("A lost reply is looked up, not repeated")
def _(seen):
    at, lost = found([(at, fact) for at, fact in seen.find("submit", owner="harbour", result="unknown") if seen.submitted[fact["id"]].get("landed")], "no reply of an acceptance is lost")[0]
    later = found(seen.find("submit", after=at, owner="harbour"), "nobody looks what became of it")
    must(later[-1][0] > landing(seen, "harbour")[0], "it was accepted for whoever looked before it was on the line")
    must({fact["id"] for _, fact in later} == {lost["id"]}, "the return is submitted again under another name")
    must(later[-1][1]["result"] == "accepted" and landing(seen, "harbour")[1]["receipt"] == lost["id"], f"it stays open what became of {lost['id']}")


@sees("Each contribution names the combined receipt")
def _(seen):
    receipt = landing(seen, "harbour")[1]["receipt"]
    named = {fact["task"] for _, fact in seen.find("link", owner="harbour", receipt=receipt)}
    if left := SCENARIOS["final-admission"].requires("harbour") - named:
        raise Missing(f"{', '.join(sorted(left))} names no receipt")


sees = scenario(
    "closure", title="A campaign ends well, and its pairs go back to ordinary work",
    campaigns={"harbour": ("Birch", "Cedar")}, ordinary=(),
    work={"kilometres": "Birch", "legend": "Cedar", "opening-hours": "Birch"},
    steps=(("The campaign is paused once, gets another manager and goes on.", "Q107 Q108"),
           ("The return lands.", "Q112"),
           ("The parent is compared with its receipt. An open question goes to its next owner by name.", "Q107 Q110"),
           ("The rounds are closed, and all seats are given back.", "Q107 Q108 Q109"),
           ("Birch takes an ordinary round from the line.", "Q107 Q109"),
           ("Trouble: the former manager sends a start, and so does the last one.", "Q107 Q108")))


@sees("The parent closes with the receipt and names what is left")
def _(seen):
    closed = found(seen.find("campaign", owner="harbour", state="closed"), "the campaign never closes")[0][1]
    receipt = landing(seen, "harbour")[1]["receipt"]
    must(closed.get("receipt") == receipt, f"it closes with {closed.get('receipt')}, but {receipt} landed it")
    if "open" not in closed:
        raise Missing("it doesn't say what is left, or that nothing is")


@sees("Every seat is given back once")
def _(seen):
    back = [seat for _, fact in seen.find("seats", owner="harbour", result="freed") for seat in fact["seats"]]
    if left := seats(*SCENARIOS["closure"].campaigns["harbour"]) - set(back):
        raise Missing(f"{', '.join(sorted(left))} is never given back")
    must(len(back) == len(set(back)), "a seat is given back twice")


@sees("A pair from the campaign does ordinary work again")
def _(seen):
    at, _ = found(seen.find("seats", owner="harbour", result="freed"), "no seat is given back")[-1]
    whole = [seats(pair) for pair in SCENARIOS["closure"].campaigns["harbour"]]
    taken = found([(set(fact["seats"]), fact["owner"]) for _, fact in seen.find("seats", after=at, result="taken") if fact["owner"] not in seen.life and set(fact["seats"]) in whole],
                  "no ordinary round takes one of the pairs")[0]
    started = {row["to"] for row in got(seen, at) if row["owner"] == taken[1] and row["what"] == "start"} | {fact["seat"] for _, fact in seen.find("joined", after=at, owner=taken[1])}
    if left := taken[0] - started:
        raise Missing(f"{', '.join(sorted(left))} never starts the ordinary round")
    found(ordinary_landing(seen, at), "its ordinary work never lands")


@sees("A late instruction of a former manager starts nothing")
def _(seen):
    at = first(seen, "campaign", "the campaign never closes", owner="harbour", state="closed")
    late = [fact.get("generation") for _, fact in seen.find("message", after=at, owner="harbour", what=WORK, result="refused")]
    found([1 for number in late if number and number < seen.life["harbour"]["generation"]], "no replaced manager tries to send after the end")
    found([1 for number in late if number == seen.life["harbour"]["generation"]], "the last manager doesn't try to send after the end")


sees = scenario(
    "abandonment", title="A campaign is given up without a landing",
    campaigns={"harbour": ("Birch", "Cedar")}, ordinary=(),
    work={"legend": "Cedar", "kilometres": "Birch"},
    steps=(("`legend` is on the private branch, `kilometres` is at work, and one delivery is in doubt.", "Q108 Q110 Q111"),
           ("Filip decides to stop. The campaign pauses.", "Q107"),
           ("The doubtful delivery is settled. No message goes out any more, so the pairs close their rounds themselves.", "Q108 Q109 Q110"),
           ("The end names the open tasks and questions.", "Q107 Q110"),
           ("All seats are given back. Every private revision can still be read.", "Q107 Q109")))


@sees("Every private revision can still be read after the end")
def _(seen):
    at = first(seen, "campaign", "the campaign is never given up", owner="harbour", state="abandoned")
    private = found({revision for revision, owner in seen.private.items() if owner == "harbour"}, "there is no private work")
    if left := private - {fact["revision"] for _, fact in seen.find("kept", after=at, owner="harbour")}:
        raise Missing(f"nobody has looked whether {', '.join(sorted(left))} is still there")


@sees("The end names what was still open")
def _(seen):
    end = found(seen.find("campaign", owner="harbour", state="abandoned"), "the campaign is never given up")[0][1]
    must(end.get("why") and end.get("by"), "nobody says why, or who decided it")
    found(end.get("open"), "nothing was open, so it shows nothing")


@sees("A seat with a doubtful delivery is given back only after that is settled")
def _(seen):
    at, lost = found(seen.find("message", owner="harbour", result="unknown"), "no delivery is in doubt")[0]
    settled = found(seen.find("message", after=at, id=lost["id"], result={"received", "withdrawn"}), f"nobody settles {lost['id']}")[0][0]
    freed = found([when for when, fact in seen.find("seats", owner="harbour", result="freed") if lost["to"] in fact["seats"]], f"{lost['to']} is never given back")[0]
    must(settled < freed, f"{lost['to']} is given back before {lost['id']} is settled")
    must(not (left := [seat for seat, owner in seen.owners.items() if owner == "harbour"]), f"{', '.join(sorted(left))} is never given back")


@sees("Nothing of the campaign lands")
def _(seen):
    first(seen, "campaign", "the campaign is never given up", owner="harbour", state="abandoned")
    must(not [row for row in seen.submitted.values() if row["owner"] == "harbour" and (row["result"] != "refused" or row.get("landed"))], "a return of the campaign isn't refused")


sees = scenario(
    "selective-review", title="An input changes after its acceptance, and only what depends on it is done again",
    campaigns={"harbour": ("Birch", "Cedar", "Fir")}, ordinary=(),
    work={"legend": "Birch", "signpost": "Cedar", "title": "Fir"},
    steps=(("`legend` gets onto the private branch, and then `signpost`, which needs it.", "Q108 Q109 Q110 Q111"),
           ("Trouble: the manager changes the merge of `title` by hand. It is kept back, and the plain merge is taken.", "Q111"),
           ("Trouble: `legend` has to change after its acceptance. That takes back `signpost` too, and not `title`.", "Q110"),
           ("Both get a fresh round, one after the other, on a branch that still contains their first versions.", "Q108 Q109 Q110 Q111 Q146"),
           ("The whole is checked and reviewed.", "Q111"),
           ("Trouble: the objective changes, and then the grant is revoked before the return.", "Q107 Q108 Q112"),
           ("Filip renews the grant, and the return lands once.", "Q108 Q112")))


@sees("A merge that the manager has changed by hand is kept back")
def _(seen):
    at, would = kept_back(seen, "harbour", "to merge with an edit by hand", kind="head", result="advanced")
    found(would[-1].get("edits"), "nobody says what was edited")
    fits(seen.then(at), [*would[:-1], {**would[-1], "edits": []}], "nobody has reviewed the edit")
    fits(seen.then(at), [*would[:-1], dict(kind="review", owner="harbour", revision=would[-1]["after"], base=would[-1]["before"], verdict="yes"), would[-1]], "nobody has reviewed the edit")


def _taken_back(seen):
    """(first position, tasks) of what is taken back from the branch because an input has changed."""
    rows = [(at, fact["task"]) for at, fact in seen.find("task", owner="harbour", state="superseded") if seen.then(at).tasks.get(("harbour", fact["task"]), {}).get("state") == "on branch"]
    return found(rows, "nothing is taken back after its acceptance")[0][0], [task for _, task in rows]


@sees("A changed input takes back its task and what depends on it, and nothing else")
def _(seen):
    at, tasks = _taken_back(seen)
    then, wanted = seen.then(at), {tasks[0]}
    for (owner, task), row in then.tasks.items():
        wanted |= {task} if owner == "harbour" and wanted & set(row.get("needs", ())) else set()
    must(set(tasks) == wanted, f"it takes back {', '.join(sorted(tasks))} and not {', '.join(sorted(wanted))}")
    found(wanted - {tasks[0]}, "nothing depended on it")
    for (owner, task), row in then.tasks.items():
        if owner == "harbour" and task not in wanted:
            must(not child_reviews(seen, "harbour", task, after=at), f"{task} is reviewed again although nothing about it has changed")
            must(seen.tasks[owner, task]["revision"] == row["revision"], f"{task} has another revision than before")


@sees("What was taken back gets a fresh round, a new review and a place on the branch that still holds the old version")
def _(seen):
    at, tasks = _taken_back(seen)
    came = {}
    for task in tasks:
        old, new = seen.then(at).tasks["harbour", task], seen.tasks["harbour", task]
        again = found(child_reviews(seen, "harbour", task, after=at), f"{task} gets no new review")[-1][1]
        must(again["verdict"] == "yes" and again["revision"] != old["revision"], f"the new version of {task} has no positive review")
        must(new.get("round") != old.get("round"), f"{task} is done again in its old round")
        came[task] = onto_branch(seen, "harbour", task)
        must(old["revision"] in seen.facts[came[task]].get("contains", ()), f"the branch has lost the old version of {task}")
    for task in tasks:
        if late := [need for need in seen.tasks["harbour", task].get("needs", ()) if came.get(need, -1) > came[task]]:
            raise Broken(f"{task} is accepted before the new {', '.join(late)}")


@sees("The return waits for all of it, and then the whole is checked and reviewed again")
def _(seen):
    at, _ = _taken_back(seen)
    found([when for when in refused(seen, "harbour", lambda then, fact: only(then, fact, "owed", "phase")) if when > at], "nobody asks for the return in between")
    end, line = landing(seen, "harbour")
    sent = seen.submitted[line["receipt"]]
    checked = found(seen.find("check", after=at, before=end, owner="harbour", revision=sent["candidate"], result="passed"), "the whole isn't checked again")[-1][1]
    if left := SCENARIOS["selective-review"].requires("harbour") - set(checked.get("covers", ())):
        raise Missing(f"the check doesn't look at {', '.join(sorted(left))}")
    found(seen.find("review", after=at, before=end, owner="harbour", task=None, revision=sent["candidate"], verdict="yes"), "the whole isn't reviewed again")


@sees("A changed objective and a revoked grant stop the return")
def _(seen):
    at, would = kept_back(seen, "harbour", "to change the objective", kind="campaign")
    fits(seen.then(at), [{**would[-1], "requires": seen.then(at).life["harbour"]["requires"]}], "the objective changes")
    found(refused(seen, "harbour", lambda then, fact: only(then, fact, "authority")), "nobody submits a return for which only the grant is missing")
    landing(seen, "harbour")


sees = scenario(
    "pause-at-work", title="A pause while a contribution comes back, and one between a decision and its step",
    campaigns={"harbour": ("Birch", "Cedar", "Fir"), "orchard": ("Juniper", "Oak")}, ordinary=("Elm",),
    work={"kilometres": "Birch", "legend": "Cedar", "signpost": "Cedar", "title": "Fir", "welcome": "Juniper", "time": "Oak", "opening-hours": "Elm"},
    steps=(("`legend` is on the branch of `harbour`. Birch is at work.", "Q107 Q108 Q109 Q110 Q111"),
           ("Trouble: the manager pauses `harbour`. Birch's contribution comes back and gets its review.", "Q107 Q109 Q111 Q146"),
           ("Trouble: an assignment, the release of `signpost`, a merge and the new line are all tried.", "Q107 Q109 Q110 Q111"),
           ("`orchard` and Elm go on.", "Q107 Q108 Q109 Q111 Q112"),
           ("Trouble: the manager tries to end the pause. The dispatcher ends it.", "Q107"),
           ("The merge is recorded. Trouble: another pause comes before the branch has moved.", "Q107 Q109 Q111"),
           ("Trouble: the manager tries to finish the step, starts again and tries once more.", "Q109 Q111"),
           ("The dispatcher ends the pause. The merge is checked again, and the branch moves once.", "Q107 Q109 Q111"),
           ("Cedar starts `signpost`, and Fir its first task.", "Q108 Q110 Q146")))


@sees("What comes back during a pause is kept and doesn't have to be done again")
def _(seen):
    for begin, end in found(pauses(seen, "harbour"), "no pause ends"):
        for at, fact in seen.find("review", after=begin, before=end, owner="harbour", verdict="yes"):
            if fact.get("task"):
                must(len(child_reviews(seen, "harbour", fact["task"])) == 1, f"{fact['task']} is reviewed again")
                must(onto_branch(seen, "harbour", fact["task"]) > end, f"{fact['task']} gets onto the branch during the pause")
                return
    raise Missing("nothing comes back during a pause")


@sees("Only the pause holds back an assignment, a release, both kinds of merge and a recorded step")
def _(seen):
    only_paused(seen, "harbour", "to give out a task", kind="task", state="assigned")
    only_paused(seen, "harbour", "to release a task", kind="task", state="selectable")
    merges = [(at, fact["would"][-1]) for at, fact in seen.find("tried", owner="harbour") if fact["would"][-1]["kind"] == "head"]
    for what, test in (("to merge a contribution", lambda one: one["adds"] and not one.get("step")), ("to take in the new line", lambda one: one.get("mainline")), ("to finish a recorded step", lambda one: one.get("step"))):
        at, head = found([(at, one) for at, one in merges if test(one)], f"nobody tries {what}")[-1]
        only_paused(seen.then(at + 1), "harbour", what, kind="head", after=head["after"])


@sees("The branch stands still during a pause, also after a new start of the manager")
def _(seen):
    for begin, end in found(pauses(seen, "harbour"), "no pause ends"):
        must(seen.then(begin).heads["harbour"] == seen.then(end).heads["harbour"], "the branch moves during a pause")
    at = trouble(seen, "the manager starts again")
    must(seen.then(at).life["harbour"]["state"] == "paused", "the manager starts again, but not during a pause")
    step = found(seen.then(at).steps.get("harbour"), "no recorded step is waiting at that time")[1]
    same = lambda one: one.get("step") == step["id"] and all(one.get(name) == step[name] for name in ("before", "after", "adds"))
    for when, why in ((dict(before=at), "before"), (dict(after=at), "after")):
        found([1 for _, fact in seen.find("tried", owner="harbour", **when) if same(fact["would"][-1])], f"nobody tries to finish {step['id']} {why} the new start")


@sees("After the pause the recorded step is checked again and made once")
def _(seen):
    steps = found(seen.find("step", owner="harbour"), "no step is recorded before it is made")  # and most of them are made at once
    made = lambda step: next((when for when, _ in seen.find("head", owner="harbour", result="advanced", step=step["id"])), len(seen.facts))
    at, step, end = found([(at, step, end) for at, step in steps for begin, end in pauses(seen, "harbour") if at < begin < made(step)], "no pause comes between the decision and the step")[0]
    made = found(seen.find("head", after=at, owner="harbour", result="advanced", step=step["id"]), f"{step['id']} is never made")
    must(len(made) == 1 and made[0][0] > end, f"{step['id']} is made {len(made)} times, or during the pause")
    found(seen.find("check", after=end, before=made[0][0], owner="harbour", revision=step["after"], result="passed"), "the merge isn't checked again")


@sees("After the pauses the waiting pairs get their work")
def _(seen):
    after = found(pauses(seen, "harbour"), "no pause ends")[-1][1]
    for task in ("signpost", "title"):
        at = found(seen.find("task", after=after, owner="harbour", task=task, state="active"), f"nobody starts {task} after the pauses")[-1][0]
        if left := [seat for seat in sorted(seats(seen.tasks["harbour", task]["pair"])) if not seen.then(at).told("harbour", seat, task)]:
            raise Missing(f"{', '.join(left)} never gets the start of {task}")


@sees("Only the dispatcher ends a pause")
def _(seen):
    at, would = kept_back(seen, "harbour", "to end the pause", by="manager", kind="campaign", state="active")
    fits(seen.then(at), [{**would[-1], "by": "dispatcher"}], "the dispatcher is missing")


@sees("The other campaign and ordinary work go on during the pauses")
def _(seen):
    during = [at for begin, end in found(pauses(seen, "harbour"), "no pause ends") for at in range(begin, end)]
    found([1 for at, _ in seen.find("head", owner="orchard", result="advanced") if at in during], "the branch of orchard doesn't move during a pause")
    found([1 for at, _ in ordinary_landing(seen, -1) if at in during], "no ordinary change lands during a pause")


sees = scenario(
    "pause-at-the-return", title="A pause right before the writer decides, and one right after",
    campaigns={"harbour": ("Birch", "Cedar")}, ordinary=("Elm",),
    work={"title": "Birch", "legend": "Cedar", "opening-hours": "Elm"},
    steps=(("Both contributions are on the branch. The return is frozen and reviewed.", "Q107 Q109 Q110 Q111"),
           ("Trouble: Filip pauses the campaign right before the writer decides. The return is refused.", "Q107 Q112"),
           ("The pause ends. The return is frozen and reviewed again.", "Q107 Q111"),
           ("Trouble: the attempt from before the pause comes again, with the same content.", "Q112"),
           ("A new attempt is accepted. Trouble: the reply is lost, and Filip pauses again.", "Q107 Q112"),
           ("During the pause somebody looks up the receipt. Trouble: the acceptance, the end and the seats are tried.", "Q107 Q112"),
           ("Elm's ordinary change lands.", "Q112"),
           ("The pause ends. The campaign closes with its one receipt and gives back its seats.", "Q107 Q109 Q112")))


@sees("A return is refused only because the campaign is paused")
def _(seen):
    found(refused(seen, "harbour", lambda then, fact: then.life["harbour"]["state"] == "paused" and only(then, fact, "phase")), "nobody submits a return that only the pause stops")


@sees("After a pause the return is frozen and reviewed again before it is accepted")
def _(seen):
    end, line = landing(seen, "harbour")
    resumed = found([stop for _, stop in pauses(seen, "harbour") if stop < end], "no pause ends before the return")[-1]
    frozen = found(seen.find("freeze", after=resumed, before=end, owner="harbour"), "it isn't frozen again")[-1][0]
    sent = seen.submitted[line["receipt"]]
    found(seen.find("review", after=frozen, before=end, owner="harbour", task=None, revision=sent["candidate"], base=sent["base"], verdict="yes"), "it isn't reviewed again")


@sees("An attempt from before the pause is worth nothing, even with the same content")
def _(seen):
    found(refused(seen, "harbour", lambda then, fact: only(then, fact, "stale")), "nobody tries the old attempt again in a way that only its age can stop")


@sees("A pause right after the acceptance changes nothing about it")
def _(seen):
    at, line = landing(seen, "harbour")
    begin = found([one for one, _ in seen.find("campaign", after=at, owner="harbour", state="paused")], "no pause follows the acceptance")[0]
    looked = found(seen.find("submit", after=begin, id=line["receipt"], result="accepted"), "nobody looks up the receipt")[0][0]
    must(seen.then(looked).life["harbour"]["state"] == "paused", "the receipt is looked up only after the pause")
    must(seen.then(begin).submitted[line["receipt"]]["result"] == "unknown", "the reply wasn't lost")
    # Either somebody asks for the same return once more during the pause and gets the same answer, or the second landing itself is refused.
    if again := [(when, fact) for when, fact in seen.find("answered", after=looked, id=line["receipt"]) if seen.then(when).life["harbour"]["state"] == "paused"]:
        when, fact = again[0]
        must(not fact.get("ref") or fact["ref"] != seen.facts[looked].get("ref"), "the first answer is only told twice")
        must(seen.then(when + 1).tip == line["after"] and len(seen.find("line", receipt=line["receipt"])) == 1, "the line has moved again when the same return is asked for once more")
    else:
        when, _ = kept_back(seen, "harbour", "to repeat the acceptance", kind="line", receipt=line["receipt"])
        must(when > at, "nobody tries to repeat it after the acceptance")


@sees("Ordinary work lands during the second pause")
def _(seen):
    at, _ = landing(seen, "harbour")
    begin, end = found([one for one in pauses(seen, "harbour") if one[0] > at], "no pause after the acceptance ends")[0]
    found(ordinary_landing(seen, begin, end), "no ordinary change lands during that pause")


@sees("The end and the seats wait until the pause is over")
def _(seen):
    only_paused(seen, "harbour", "to close the campaign", kind="campaign", state="closed")
    only_paused(seen, "harbour", "to give back seats", kind="seats", result="freed")
    closed = first(seen, "campaign", "the campaign never closes", owner="harbour", state="closed")
    freed = found(seen.find("seats", after=closed, owner="harbour", result="freed"), "no seat is given back")
    if left := seats(*SCENARIOS["pause-at-the-return"].campaigns["harbour"]) - {seat for _, fact in freed for seat in fact["seats"]}:
        raise Missing(f"{', '.join(sorted(left))} is never given back")


sees = scenario(
    "ordinary", title="The objective of the five pairs under ordinary Pairs, for the comparison",
    campaigns={}, ordinary=("Birch", "Cedar", "Fir", "Juniper", "Oak"),
    work=dict(SCENARIOS["five-pairs"].work),
    steps=(("The five pairs work at the same time, each in an ordinary round.", "today"),
           ("Each contribution is reviewed and lands by itself. The check of the whole runs on each state of the line.", "today"),
           ("`welcome` and `title` change the same line, `time` and `kilometres` are wrong together. The run says how that came out and what it cost.", "today"),
           ("A repair is a new round for both seats of the pair.", "today"),
           ("All rounds are closed, so that the comparison ends at the same point as the campaign.", "today")))


def _landed(seen, task):
    """(position, fact) of the line movement that brings the last reviewed revision of TASK."""
    revision = found(seen.find("task", task=task, state="reviewed"), f"{task} is never reviewed")[-1][1]["revision"]
    return found([(at, fact) for at, fact in seen.find("line") if revision in (fact["after"], *fact["brings"])], f"{task} never lands")[0]


@sees("Each contribution lands with a receipt of its own")
def _(seen):
    receipts = {_landed(seen, task)[1]["receipt"] for task in SCENARIOS["ordinary"].work}
    must(len(receipts) == len(SCENARIOS["ordinary"].work), "two contributions share a receipt")


@sees("The finished objective passes the same check as the campaign")
def _(seen):
    last = found(seen.find("line"), "nothing lands")[-1][1]["after"]
    done = found(seen.find("check", owner="line", revision=last, check="whole"), "the check of the whole never runs on the last state of the line")[-1][1]
    must(done["result"] == "passed", f"the check of the whole is {done['result']} on the last state of the line")
    if left := set(SCENARIOS["ordinary"].work) - set(done.get("covers", ())):
        raise Missing(f"the check doesn't look at {', '.join(sorted(left))}")


@sees("The run says how long the line was wrong")
def _(seen):
    states = {fact["after"] for _, fact in found(seen.find("line"), "nothing lands")}
    if left := states - {fact["revision"] for _, fact in seen.find("check", owner="line", check="whole")}:
        raise Missing(f"the check of the whole never runs on {', '.join(sorted(left))}")


@sees("It says how the two difficult pairs of contributions came together")
def _(seen):
    for couple in (("title", "welcome"), ("kilometres", "time")):
        handed = {task: found(seen.find("review", task=task, verdict="yes"), f"{task} gets no positive review") for task in couple}
        for task, ((at, one), *more) in handed.items():
            for when, second in more[:1]:  # a second revision has a reason that is about this contribution
                failed = [fact for _, fact in seen.find("check", after=at, before=when, owner="line", result="failed") if task in fact.get("covers", ())]
                found(failed or seen.find("conflict", after=at, before=when, revision=one["revision"]), f"{task} is handed over again, and the run doesn't say why")
                given_out(seen, second["owner"], task, at, when)
        if all(len(rows) == 1 for rows in handed.values()):  # then the later one was built on the earlier one
            early, late = sorted(couple, key=lambda task: _landed(seen, task)[0])
            at, base = _landed(seen, early)[0], handed[late][0][1]["base"]
            found([1 for _, fact in seen.find("line", after=at - 1) if fact["after"] == base], f"the run doesn't say how {late} came together with {early}")


sees("Every round is closed at the end")(rounds_closed)
