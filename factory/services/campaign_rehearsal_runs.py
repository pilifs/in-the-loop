"""The scenarios of the campaign rehearsal on the real parts, in throwaway folders with invented members.

    python3 -B -m factory.services.campaign_rehearsal_runs FOLDER [NAME ...]

runs these scenarios one after the other and keeps each result in FOLDER, with its records and what the judge says. Without a name it runs all.
A scenario goes on after an observation that can't be made, and the judge names what is missing. Where a part can't do a step yet, the run says so and leaves it out.
"""
from __future__ import annotations

import datetime
from functools import partial
import json
from pathlib import Path
import sys
import time

from factory.base.problem import Problem
from factory.base.refs import key
from factory.campaign_rehearsal import evidence, objective, reader, scenarios
from factory.campaign_rehearsal.objective import CAMPAIGN, ORDINARY
from factory.rules.campaigns import DISPATCHER
from . import campaign_fixture as lab
from .campaign_integration import WRITER
from .campaign_rehearsal_lab import MANAGER, PHASE, Camp, Pair, Record, land, ordinary, place

# Invented in every run. Beside these the queue still hears of each delivery and of the work from the rehearsal, which the report finds in the records.
PLAYED = ("the transport of a message and whether it arrived", "every participant, the operator's key and the clock", "the watcher, who asks the writer")
PRIVATE = "private work of the campaign harbour"


def merge(camp, task, change=None):
    """Hand over, review, try and take in one contribution."""
    trial, result = camp.try_out(camp.hand(task, change or CAMPAIGN[task]))
    assert result == "passed", f"{task}: {result}"
    camp.advance(trial)


def frozen(camp):
    found = camp.freeze()
    camp.approve(found)
    return found


def finish(camp):
    """Freeze, review, land once and end."""
    camp.change("finish")
    found = frozen(camp)
    assert camp.submit(found) == "accepted"
    camp.end()


def two_pairs(r):
    elm = Pair(r, "Elm")
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar"), ("kilometres", "legend"))
    first, second = c.start("Birch", "birch-1"), c.start("Cedar", "cedar-1")
    review = c.hand(second, CAMPAIGN[second])
    r.trouble("one contribution by itself")
    assert PRIVATE in land(r, c.revision(second))
    c.advance(c.try_out(review)[0])
    ordinary(r, elm, "opening-hours", ORDINARY["opening-hours"])
    merge(c, first)
    r.trouble("ordinary work on the private branch")
    elm.start("poster")
    assert PRIVATE in land(r, elm.hand({"poster.py": "from legend import SIGNS\n"}, on=c.seen))


def two_campaigns(r):
    elm = Pair(r, "Elm")
    harbour = Camp(r, "harbour", "Q900", ("Birch", "Cedar"), ("kilometres", "legend"))
    orchard = Camp(r, "orchard", "Q901", ("Fir", "Juniper"), ("title", "time"))
    r.trouble("a campaign that needs a pair of another one")
    wanted = lab.proposal(r.work, ("Oak", "Fir"), campaign="meadow", parent="Q902")
    r.refused("dispatcher", "resource already reserved", partial(harbour.branch.campaigns.admit, DISPATCHER, wanted),
              dict(kind="seats", owner="meadow", seats=["Oak-W", "Oak-R", "Fir-W", "Fir-R"], result="taken"), campaign="meadow")
    first = harbour.start("Birch", "birch-1")
    orchard.start("Fir", "fir-1")
    elm.start("opening-hours")
    task = orchard.assign("Juniper", "juniper-1")
    worker, reviewer = orchard.issue("start", item=orchard.held[task]["item"])
    orchard.deliver(worker, "unknown")
    r.trouble("one grant is revoked", "orchard")
    orchard.revoke()
    r.refused(MANAGER, "campaign permission revoked or replaced", partial(orchard.desk.offer, orchard.manager, reviewer["delivery"]),
              orchard.message("Juniper-R", "start", task, id=reviewer["delivery"]), campaign="orchard")
    second = harbour.start("Cedar", "cedar-1")
    orchard.withdraw(worker, by=DISPATCHER)
    merge(harbour, second)
    assert not land(r, elm.hand(ORDINARY["opening-hours"]))
    r.trouble("the global stop")
    r.stop()
    ask = partial(harbour.desk.draft, harbour.manager, harbour.grant, "question", item=harbour.held[first]["item"], seat="Birch-W", question="Which pace?")
    r.refused(MANAGER, "dispatch stopped", ask, harbour.message("Birch-W", "question", first), campaign="harbour")
    r.refused("the ordinary dispatcher", "dispatch stopped", elm.asks("Close your round."), elm.message("Elm-W"))


def interrupted_manager(r):
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar"), ("kilometres", "legend"), limits=dict(messages=1, closes=2, starts=3, discoveries=0, exchange=2))
    c.change("discover", specs=[c.spec("title", 3)], source=c.tasks["kilometres"], scope="uncertain")  # a question for Filip that stays open the whole time
    task = c.assign("Birch", "birch-1")
    worker, reviewer = c.issue("start", item=c.held[task]["item"])
    c.deliver(worker)
    c.deliver(reviewer, "unknown")
    r.trouble("partial delivery", "the manager")
    c.again()
    c.withdraw(reviewer)
    c.deliver(c.retry(reviewer))
    c.begin("Birch", "birch-1", task)
    c.look()
    other = c.assign("Cedar", "cedar-1")
    late = partial(c.desk.draft, c.manager, c.grant, "start", item=c.held[other]["item"])
    r.trouble("changed assignment", "Cedar-W")
    c.change("withdrawn", task=c.tasks[other], item=c.held[other]["item"])
    c.change("reconcile", task=c.tasks[other], item=c.held[other]["item"])
    c.assign("Cedar", "cedar-2")
    r.refused(MANAGER, "assignment no longer outstanding", late, c.message("Cedar-W", "start", other, session=1), campaign="harbour")
    r.trouble("spent budget")
    draft = partial(c.desk.issue, c.manager, c.desk.draft(c.manager, c.grant, "start", item=c.held[other]["item"]))
    r.add("Grant", dict(campaign="harbour", state="spent", why="its one work message is used"))
    r.refused(MANAGER, "message limit reached", draft, c.message("Cedar-W", "start", other, session=2), campaign="harbour")
    c.revoke()
    c.permit()
    c.send("start", item=c.held[other]["item"])
    c.begin("Cedar", "cedar-2", other)
    trial, _ = c.try_out(c.hand(other, CAMPAIGN[other]))
    r.trouble("interrupted merge", "the manager")
    c.advance(trial, interrupted=True)
    c.again()
    c.advance(trial)
    r.trouble("one-sided close", "the manager")
    c.rooms[other][1].close()
    ends_a_round(c, other, "Cedar")
    c.look()


def final_admission(r):
    elm = Pair(r, "Elm")
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar"), ("time", "legend"))
    for task in (c.start("Birch", "birch-1"), c.start("Cedar", "cedar-1")):
        merge(c, task)
        c.leave(task)
    c.change("finish")
    first = c.freeze()
    r.trouble("no review of the whole")
    c.refused("the watcher", "need positive review", partial(c.admission.submit, WRITER, first), c.returned(first))
    c.approve(first)
    r.trouble("the candidate changes after its review")
    edited = c.edit("card.py", "\n# One more line.\n")
    assert PRIVATE in land(r, edited)
    r.trouble("a contribution on hold")
    reason = c.evidence("a question about the legend")
    c.decide("hold", item=reason)
    c.refused("the watcher", "campaign inactive or held", partial(c.admission.submit, WRITER, first), c.returned(first))
    c.decide("clear", item=reason)
    assert c.settle(first) == "never-sent"  # a hold is another state of the campaign, also once it is over
    second = frozen(c)
    ordinary(r, elm, "opening-hours", ORDINARY["opening-hours"])
    r.trouble("the line has moved, and nothing breaks")
    c.refused("the watcher", "stale or already attempted", partial(c.admission.submit, WRITER, second), c.returned(second))
    assert c.settle(second) == "never-sent"
    trial, result = c.try_out()
    assert result == "passed", result
    c.approve(trial)
    c.advance(trial)
    third = frozen(c)
    assert c.submit(third, lost="before") == "unknown"
    ordinary(r, elm, "pace-in-kilometres", ORDINARY["pace-in-kilometres"])
    r.trouble("the line has moved")
    trial, result = c.try_out()
    assert result == "failed", result
    broken = c.entry(trial)["candidate"]
    opened = dict(kind="campaign", owner="harbour", state="active", by="dispatcher", repair="time", submission=third, trial=broken)
    r.trouble("nobody knows what became of the attempt", "the dispatcher")
    c.refused("dispatcher", "need proof of refusal or non-submission", partial(c.integration.reopen, DISPATCHER, trial), opened)
    assert c.settle(third) == "refused"
    r.trouble("a reopening without the dispatcher", "the manager")
    c.refused(MANAGER, "only the dispatcher may reopen", partial(c.integration.reopen, c.manager, trial), {**opened, "by": MANAGER})
    c.reopen(trial)
    r.trouble("the correction goes to another task", "the manager")
    c.refused(MANAGER, "expected one fresh correction", c.changing("assign", team="Cedar", round="cedar-2", phase=PHASE),
              dict(kind="task", owner="harbour", task="legend", state="assigned", pair="Cedar", round="cedar-2", by=MANAGER))
    task = c.start("Birch", "birch-2")
    r.trouble("the correction begins on the failed trial", "Birch-W")
    c.begins_on(task, broken)
    trial, result = c.try_out(c.hand(task, {"card.py": repaired(c, task)}))
    assert result == "passed", result
    c.approve(trial)
    c.advance(trial)
    c.leave(task)
    c.change("finish")
    last = frozen(c)
    r.trouble("the reply is lost")
    assert c.submit(last, lost="after") == "unknown"
    assert c.submit(last) == "accepted"
    c.end()


def repaired(camp, task):
    """The correction works on the last passing head and when the new pace reaches it."""
    card = (camp.rooms[task][0].root / "card.py").read_text()
    for before, after in (("from pace import minutes", "from pace import minutes, METRES_PER_UNIT"), ("minutes(length(points))", "minutes(length(points) / METRES_PER_UNIT)")):
        assert card.count(before) == 1, before
        card = card.replace(before, after)
    return card


def closure(r):
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar"), ("kilometres", "legend"))
    c.decide("pause")
    former, old = c.replace("reed")
    c.decide("resume")
    c.permit()
    for task in (c.start("Birch", "birch-1"), c.start("Cedar", "cedar-1")):
        merge(c, task)
        c.leave(task)
    finish(c)
    birch = Pair(r, "Birch")
    birch.start("opening-hours")
    r.trouble("late instructions of former managers")
    item = c.held["legend"]["item"]
    c.refused("a former manager", "", partial(c.desk.draft, former, old, "start", item=item), c.message("Birch-W", "start", "legend", generation=1))
    c.refused(MANAGER, "", partial(c.desk.draft, c.manager, c.grant, "start", item=item), c.message("Birch-W", "start", "legend", generation=2))
    assert not (why := land(r, birch.hand(ORDINARY["opening-hours"]))), why
    birch.leave()


def abandonment(r):
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar"), ("legend", "kilometres"))
    first = c.start("Cedar", "cedar-1")
    merge(c, first)
    c.leave(first)
    task = c.assign("Birch", "birch-1")
    worker, reviewer = c.issue("start", item=c.held[task]["item"])
    c.deliver(worker)
    c.deliver(reviewer, "unknown")
    room = c.join("Birch-W", "birch-1")
    c.decide("pause")
    c.withdraw(reviewer, by=DISPATCHER)
    room.close()
    assert c.compare() == [c.tasks[task]]
    c.decide("abandon")
    c.still_there()
    c.settle_open()
    for team in ("Birch", "Cedar"):
        c.release(team)


def pause_at_the_return(r):
    elm = Pair(r, "Elm")
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar"), ("title", "legend"))
    for task in (c.start("Birch", "birch-1"), c.start("Cedar", "cedar-1")):
        merge(c, task)
        c.leave(task)
    c.change("finish")
    first = frozen(c)
    r.trouble("a pause right before the writer decides")
    assert c.submit_into_a_pause(first) == "refused"
    c.decide("resume")
    second = frozen(c)
    r.trouble("the attempt from before the pause comes again")
    assert c.answered(first) == "refused"
    r.trouble("a pause right after the writer has accepted")
    assert c.submit(second, lost="after") == "unknown"
    c.decide("pause")
    assert c.submit(second) == "accepted"
    assert c.answered(second) == "accepted"  # asked for once more, the same receipt comes back
    ordinary(r, elm, "opening-hours", ORDINARY["opening-hours"])
    c.ends_during_a_pause()
    c.decide("resume")
    c.end()


def three_pairs(r):
    """Without the second round of a pair. With three pairs that leaves the fourth task undone, so there is no return."""
    elm = Pair(r, "Elm")
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar", "Fir"), ("time", "legend", "title", "signpost"))
    pace, legend, title = c.start("Birch", "birch-1"), c.start("Cedar", "cedar-1"), c.start("Fir", "fir-1")
    c.change("block", task=c.tasks[pace], issue="commitment")
    merge(c, legend)
    elm.waits_for(c.revision(legend))
    ends_a_round(c, legend, "Cedar")
    c.leave(legend)
    second_round(c, "Cedar", "cedar-2")
    r.trouble("a late contribution", "Fir")
    takes_back(c, title)
    takes_back(c, pace)  # Birch waits for the answer and is free for something else
    merge(c, c.start("Birch", "birch-2"))
    ordinary(r, Pair(r, "Juniper"), "opening-hours", ORDINARY["opening-hours"])  # the whole can be reviewed only as a return or on a new line
    r.trouble("a return with a task missing")
    c.asks_too_early(c.takes_in_the_line())
    c.look()
    c.change("ruling", task=c.tasks[pace], decision=next(iter(c.decisions())), answer="retain")


def takes_back(camp, task):
    """An assignment ends without a contribution. The round of its pair is closed, if it has begun."""
    for action in ("withdrawn", "reconcile"):
        camp.change(action, task=camp.tasks[task], item=camp.held[task]["item"])
    if task in camp.rooms:
        camp.leave(task)
        del camp.rooms[task]


def five_pairs(r):
    """All of it. The two corrections begin without a message, because no message can ask for them."""
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar", "Fir", "Juniper", "Oak"), tuple(objective.FIVE))
    for team in objective.FIVE.values():
        c.start(team, team.lower() + "-1")
    merge(c, "kilometres")
    first = c.hand("time", CAMPAIGN["time"])
    trial, result = c.try_out(first)
    assert result == "failed", result
    corrects(c, "time", first)
    merge(c, "legend")
    merge(c, "title")
    second = c.hand("welcome", CAMPAIGN["welcome"])
    trial, result = c.try_out(second)
    assert result == "conflict", result
    corrects(c, "welcome", second)
    merge(c, "welcome", onto(c, "welcome", ("return name.upper()", 'return "Walk: " + name.upper()')))
    merge(c, "time", onto(c, "time", ("from route import length\n", "from pace import minutes\nfrom route import length\n"),
                          ('    lines.append("Take water.")\n', '    lines.append(f"{minutes(length(points) * 1000)} min")\n    lines.append("Take water.")\n')))
    for task in objective.FIVE:
        c.leave(task)
    finish(c)


def onto(camp, task, *changes):
    """The correction of TASK on the branch as it stands now, with the check that its first version brought."""
    worker = camp.rooms[task][0].root
    camp.rebase(task)
    card = (worker / "card.py").read_text()
    for before, after in changes:
        assert card.count(before) == 1, before
        card = card.replace(before, after)
    return {**CAMPAIGN[task], "card.py": card}


def corrects(camp, task, review):
    camp.record.cannot(f"a message that asks for the correction of {task}", "the dispatcher of the campaign", "need the latest private review",
                       partial(camp.desk.draft, camp.manager, camp.grant, "revision", item=camp.held[task]["item"], review=review))


def ends_a_round(camp, task, team):
    """The manager would tell both to close now, with the private acceptance."""
    review = camp.reviewed[task]
    camp.record.cannot(f"a message that closes the round of {team}", "the dispatcher of the campaign", "need the latest private review",
                       partial(camp.desk.draft, camp.manager, camp.grant, "close", item=camp.held[task]["item"], after=dict(local=review)))


def second_round(camp, team, round_):
    task = camp.assign(team, round_)
    camp.record.cannot(f"the start of {task}, the second round of {team}", "the dispatcher of the campaign", "close the previous campaign round first",
                       partial(camp.desk.draft, camp.manager, camp.grant, "start", item=camp.held[task]["item"]))


def selective_review(r):
    """All of it. An ordinary change lands in between, because the whole can be reviewed only as a return or on a new line."""
    elm = Pair(r, "Elm")
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar", "Fir"), ("legend", "signpost", "title"))
    legend = c.start("Birch", "birch-1")
    title = c.start("Fir", "fir-1")
    merge(c, legend)
    merge(c, c.start("Cedar", "cedar-1"))
    review = c.hand(title, CAMPAIGN[title])
    r.trouble("the manager changes a merge by hand", "the manager")
    c.by_hand(title, "legend.py", "# One more sign.\n")
    trial, result = c.try_out(review)
    assert result == "passed", result
    c.advance(trial)
    for task in ("legend", "signpost", "title"):
        c.leave(task)
    r.trouble("an input changes after its acceptance")
    c.change("input", task=c.tasks["legend"], content=c.evidence("the walk gets a green sign"))
    ordinary(r, elm, "opening-hours", ORDINARY["opening-hours"])
    c.asks_too_early(c.takes_in_the_line())
    merge(c, c.start("Birch", "birch-2"), {"legend.py": 'SIGNS = {"red": "steep", "blue": "easy", "green": "flat"}\n'})
    merge(c, c.start("Cedar", "cedar-2"), {"check_signpost.py": CAMPAIGN["signpost"]["check_signpost.py"] + 'assert sign("green") == "green: flat"\n'})
    r.trouble("the objective changes", "the manager")
    fewer = {full: key(["check", task]) for task, full in c.tasks.items() if task != "title"}
    c.refused(MANAGER, "expected one nonempty commission", c.changing("commission", required=fewer),
              dict(kind="campaign", owner="harbour", state="active", requires=["legend", "signpost"], by=MANAGER))
    c.change("finish")
    last = frozen(c)
    r.trouble("the grant is revoked before the return")
    c.revoke()
    c.submit(last)


def pause_at_work(r):
    """Up to the second round of Cedar."""
    elm = Pair(r, "Elm")
    c = Camp(r, "harbour", "Q900", ("Birch", "Cedar", "Fir"), ("legend", "kilometres", "signpost", "title"))
    orchard = Camp(r, "orchard", "Q901", ("Juniper", "Oak"), ("welcome", "time"))
    merge(c, c.start("Cedar", "cedar-1"))
    c.leave("legend")
    kilometres = c.start("Birch", "birch-1")
    welcome = orchard.start("Juniper", "juniper-1")
    orchard.start("Oak", "oak-1")
    elm.start("opening-hours")
    c.returning(kilometres)
    c.change("block", task=c.tasks["signpost"], issue="delay")
    delay = next(iter(c.decisions()))
    r.trouble("a pause while a contribution comes back")
    c.decide("pause")
    review = c.hand(kilometres, CAMPAIGN[kilometres])
    c.refused(MANAGER, "campaign inactive", c.changing("assign", team="Fir", round="fir-1", phase=PHASE), dict(kind="task", owner="harbour", task="title", state="assigned", pair="Fir", round="fir-1", by=MANAGER))
    c.refused(MANAGER, "campaign inactive", c.changing("resume", task=c.tasks["signpost"], decision=delay),
              dict(kind="question", id=delay, owner="harbour", about="signpost", state="answered", by=MANAGER), dict(kind="task", owner="harbour", task="signpost", state="selectable", by=MANAGER))
    c.refused(MANAGER, "campaign inactive", c.trying(review), *c.merge(kilometres))
    assert not land(r, elm.hand(ORDINARY["opening-hours"]))
    merge(orchard, welcome)
    c.refused(MANAGER, "only the fixture dispatcher", c.deciding("resume", by=c.manager), dict(kind="campaign", owner="harbour", state="active", by=MANAGER))
    c.decide("resume")
    trial, result = c.try_out(review)
    assert result == "passed", result
    c.advance(trial, interrupted=True)
    r.trouble("a pause between a decision and its step")
    c.decide("pause")
    c.refused(MANAGER, "waits for authorized resume", partial(c.integration.advance, c.manager, trial), c.step(trial))
    r.trouble("the manager starts again")
    c.again()
    c.refused(MANAGER, "waits for authorized resume", partial(c.integration.advance, c.manager, trial), c.step(trial))
    c.decide("resume")
    c.advance(trial)
    trial, result = c.try_out()
    assert result == "passed", result
    c.approve(trial)
    r.trouble("a pause before the new line is taken in")
    c.decide("pause")
    c.refused(MANAGER, "campaign inactive", partial(c.integration.advance, c.manager, trial), c.step(trial))
    c.decide("resume")
    c.takes_in_the_line()
    c.change("resume", task=c.tasks["signpost"], decision=delay)
    second_round(c, "Cedar", "cedar-2")
    c.start("Fir", "fir-1")


def five_ordinary(r):
    """The five contributions without a campaign. Each lands by itself, and the rehearsal looks at the whole on each state of the line."""
    r.catch_up()  # what the fixture has seeded
    r.add("Begins", {})
    pairs, landed = {task: Pair(r, team) for task, team in objective.FIVE.items()}, []
    for task, pair in pairs.items():
        pair.start(task)
    handed = {task: pair.hand(CAMPAIGN[task]) for task, pair in pairs.items()}

    def lands(task, pair, revision):
        assert not (why := land(r, revision)), why
        landed.append(task)
        pair.leave()
        return r.look_at_the_line(*dict.fromkeys(landed))
    assert [lands(task, pairs[task], handed[task]) for task in ("kilometres", "legend", "title", "time")] == ["passed", "passed", "passed", "failed"]
    assert "conflict" in land(r, handed["welcome"])
    juniper = pairs["welcome"]
    juniper.send("Your change conflicts with the line. Go on from there.")
    lands("welcome", juniper, juniper.corrects(CAMPAIGN["welcome"], ("return name.upper()", 'return "Walk: " + name.upper()')))
    cedar = Pair(r, "Cedar")
    cedar.start("time.2")
    assert lands("time", cedar, cedar.corrects({}, ("minutes(length(points))", "minutes(length(points) * 1000)"))) == "passed"


RUNS = {"two-pairs": two_pairs, "three-pairs": three_pairs, "five-pairs": five_pairs, "two-campaigns": two_campaigns, "interrupted-manager": interrupted_manager,
        "final-admission": final_admission, "closure": closure, "abandonment": abandonment, "selective-review": selective_review, "pause-at-work": pause_at_work,
        "pause-at-the-return": pause_at_the_return, "ordinary": five_ordinary}
TEAMS = ("Birch", "Cedar", "Elm", "Fir", "Juniper", "Oak")


def run(name, folder):
    """One scenario from an empty journal to the judge. What a part refused unexpectedly ends the run and stands in the result."""
    begun, stopped = time.monotonic(), None
    with place(TEAMS) as trial:
        record = Record(trial)
        try:
            RUNS[name](record)
        except (Problem, AssertionError) as why:
            stopped = f"{type(why).__name__}: {why}"
        rows = record.catch_up()
    if any(path in json.dumps(rows) for path in (str(Path.home()), "/tmp/")):
        raise SystemExit("a path of this machine is in the records, so nothing is kept")
    versions = dict({part: found[0] for part, found in evidence.versions().items()}, tree=evidence.tree())
    told = reader.read(rows)
    result = scenarios.report(name, told, at=datetime.date.today().isoformat(), versions=versions, stand_ins=evidence.simulated(rows), sources=rows,
                              run=dict(stopped=stopped, seconds=round(time.monotonic() - begun, 1), played=PLAYED, changed=evidence.changed_here()))
    kept = json.loads(json.dumps(result))
    (Path(folder) / f"{name}.json").write_text(json.dumps(kept, separators=(",", ":"), sort_keys=True) + "\n")
    return kept


def main(words):
    names = words[1:] or list(RUNS)
    if not words or not Path(words[0]).is_dir() or set(names) - set(RUNS):
        print(__doc__, file=sys.stderr)
        return 2
    if changed := [f"{part}: {why}" for part, (_, why) in evidence.versions().items() if why]:
        print("Every part has to be there and committed, or nobody can say which version ran.", *changed, sep="\n  ", file=sys.stderr)
        return 1
    for name in names:
        kept = run(name, words[0])
        seen, ended = [word for word, _ in kept["sees"].values()], kept["run"]
        print(f"{name}: {kept['verdict']}, {seen.count(scenarios.SHOWN)} of {len(seen)} seen, {ended['seconds']} s" + (f", stopped: {ended['stopped']}" if ended["stopped"] else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
