"""One throwaway place in which the real parts work together: membership, messages, private workspaces, queue and integration.

    python3 -B -m factory.services.campaign_rehearsal_lab FOLDER

takes a campaign through single steps of these parts and keeps their records in FOLDER. It shows that the parts fit together as far as they exist,
and that the reader and the judge of the campaign rehearsal understand them. It is no scenario of the rehearsal: nothing guards the line yet, a stand-in
answers for the writer, and no ordinary pair is at work.

Everybody in it is invented, and so are the key and the clock. The parts are the real ones. What no part does yet has no method here, so a rehearsal stops at
that point and says so. Nothing of this works outside its own temporary folder, and a whole scenario takes minutes, so no quick test runs one.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
import time
from types import MappingProxyType

from factory.base.problem import Problem
from factory.base.refs import key
from factory.campaign_rehearsal import evidence, objective
from factory.rules import campaign_queue as queue
from factory.rules.campaigns import DISPATCHER, owner
from factory.rules.pair_dispatch import decode
from . import campaign_fixture as lab, dispatch_campaign_lab, dispatch_lab, pair_moves, pairs
from .campaign_integration import Integration, WRITER
from .dispatch_campaign import CampaignDispatch
from .dispatch_files import Vault
from .pair_dispatch import Dispatch

PHASE = "card"
MANAGER = "manager"


def git(place, *args):
    return subprocess.run(["git", *args], cwd=place, capture_output=True, text=True, check=True, timeout=10).stdout


def files(place, revision):
    return {path: git(place, "show", f"{revision}:{path}") for path in git(place, "ls-tree", "-r", "--name-only", revision).split() if path.endswith(".py")}


def checks(ran):
    """The checks of the small program by name. Each reads one exact revision and says in RAN that it did. A check that isn't there has not passed."""
    def look(which, names):
        def check(place, revision):
            there = files(place, revision)
            missing = any(f"check_{name}.py" not in there for name in names)
            result = "unavailable" if missing else "passed" if all(objective.passes(there, name) for name in names) else "failed"
            ran.append((which, revision, result))
            return result
        return check
    every = {name: look(name, own) for name, own in objective.OWN.items() if name in objective.CAMPAIGN}
    return MappingProxyType({"whole": look("whole", ["whole"]), **every})


@contextmanager
def place(teams):
    """The journal and the repository with the small program on its line, a workspace for each seat, and the dispatcher with an invented key."""
    journal = lab.Journal(workspaces=True)
    loops, pair_moves.run_common.loops_in = pair_moves.run_common.loops_in, lambda *_, **__: []  # no managed run can have one of these workspaces
    try:
        with lab.isolated(journal):
            for path, text in objective.BASE.items():
                (journal.root / path).write_text(text)
            pair_moves.jj(journal.root, "commit", "-m", "the small program", snapshot=True)
            journal.base = pair_moves.line(journal.root)
            journal.seed(teams)
            journal.ran = []
            journal.checks = checks(journal.ran)
            top = journal.root.parent
            (top / "git").symlink_to(journal.root, target_is_directory=True)  # where the reader of the ordinary rehearsal looks
            actors = dispatch_lab.fixtures(journal, dict(seats=[]), {})
            with dispatch_lab.signer(dict(journal.env), None) as (verifier, child):
                dispatch = Dispatch(journal, Vault(top / "vault"), key(["campaign-trial", str(journal.root)]), verifier)
                trial = dispatch_campaign_lab.Trial(dispatch_lab.Lab(dispatch, top / "packet.json", actors, child), int(time.time()))
                dispatch.clock = lambda: trial.now
                yield trial
    finally:
        pair_moves.run_common.loops_in = loops
        journal._temp.cleanup()


class Record:
    """Everything that a run leaves behind, in its order. The parts write the journal, the rehearsal adds what it saw in Git and what was refused."""

    def __init__(self, trial):
        self.trial, self.work, self.rows, self.seq, self.vaults = trial, trial.d.work, [], 0, [trial.d.vault]
        self.heads, self.tip = {}, trial.d.work.base

    def add(self, kind, data):
        self.rows.append(dict(id=f"seen-{len(self.rows)}", seq=self.seq, kind=kind, actor=dict(id="the rehearsal"), data=data))

    def catch_up(self):
        """Read what is new in the journal, and then look where the branches and the line stand."""
        for row in self.work.events():
            if row["seq"] <= self.seq:
                continue
            self.seq, event = row["seq"], row["event"]
            actor = event["actor"]
            one = dict(id=event["id"], seq=row["seq"], kind=event["kind"], data=event["data"], actor=dict(id=actor.get("id"), **({"owner": owner(actor)} if actor.get("kind") == "agent" else {})))
            if (digest := event["data"].get("document")) and event["kind"] not in ("CampaignPermission", "CampaignDelivery"):  # the reader needs no text of a grant, and a delivery has that of its message
                one["doc"] = self.document(digest)
            self.rows.append(one)
        for campaign, camp in self.heads.items():
            stands = camp.branch._ref(camp.name)
            if stands != camp.seen:
                self.add("Ref", dict(campaign=campaign, before=camp.seen, head=stands, contains=self.brings(self.work.base, stands), edits=self.edits(stands)))
                camp.seen = stands
        if (line := pair_moves.line(self.work.root)) != self.tip:
            self.add("Line", dict(before=self.tip, after=line, brings=[*self.brings(self.tip, line), line], receipt="nobody"))
            self.tip = line
        return self.rows

    def ran_again(self, campaign, revision, since):
        """The checks of REVISION that ran since then, if no part has a record of them."""
        named = {name: result for name, one, result in self.work.ran[since:] if one == revision}
        if named:
            self.add("Ran", dict(campaign=campaign, revision=revision, named=named, result=next((word for word in ("failed", "unavailable") if word in named.values()), "passed")))

    def merged(self, head, revision):
        """What the automatic merge of both would be. Nothing points to it, and no branch moves."""
        tree = git(self.work.root, "merge-tree", "--write-tree", head, revision).split()[0]
        return subprocess.run(["git", "-c", "user.name=Rehearsal", "-c", "user.email=rehearsal@example.invalid", "commit-tree", tree, "-p", head, "-p", revision, "-m", "tried"],
                              cwd=self.work.root, capture_output=True, text=True, check=True, timeout=10).stdout.strip()

    def document(self, digest):
        for vault in self.vaults:
            try:
                return decode(vault.read(digest))
            except (Problem, OSError):
                continue
        raise Problem(f"the document {digest[:12]} of a record is missing")

    def brings(self, before, after):
        return sorted(set(git(self.work.root, "rev-list", after, f"^{before}").split()) - {after})

    def edits(self, revision):
        """In which files this commit isn't the automatic merge of its parents."""
        parents = git(self.work.root, "show", "-s", "--format=%P", revision).split()
        if len(parents) != 2:
            return git(self.work.root, "diff", "--name-only", parents[0], revision).split() if parents else []
        done = subprocess.run(["git", "merge-tree", "--write-tree", *parents], cwd=self.work.root, capture_output=True, text=True, timeout=10)
        return git(self.work.root, "diff", "--name-only", done.stdout.split()[0], revision).split()


class Camp:
    """One campaign. Each method is one step of one participant, taken through the part that owns it."""

    def __init__(self, record, name, parent, teams, tasks, needs=objective.NEEDS, hours=4):
        self.record, self.trial, self.work, self.name, self.manager = record, record.trial, record.work, name, lab.agent(name)
        self.integration = Integration(self.work, name)
        self.branch, self.queue, self.desk = self.integration.branch, self.integration.queue, CampaignDispatch(self.trial.d)
        record.vaults.append(self.integration.vault)
        self.count, self.reviewer = 0, lab.agent(name + "-whole")
        self.tasks = {task: queue.task_id(name, task) for task in tasks}
        specs = [dict(task=full, check=key(["check", task]), content=key(["input", task]), priority=number, shares=[], canonical=[],
                      needs=[self.tasks[needs[task]]] if needs.get(task) in self.tasks else []) for number, (task, full) in enumerate(self.tasks.items(), 1)]
        required = {one["task"]: one["check"] for one in specs}
        proposal = lab.proposal(self.work, teams, campaign=name, parent=parent)
        proposal["frozen"] = queue.commission(proposal, required)
        first = self.branch.campaigns.admit(DISPATCHER, proposal)
        self.branch.open(self.manager, name, name + "-merge", key(["open", name]))
        self.protect()
        self.branch.campaigns.change(DISPATCHER, name, first, 1, "start", key(["start", name]))
        self.change("commission", required=required)
        self.change("plan", specs=specs)
        self.integration.start(DISPATCHER, self.reviewer)
        goals = {full: dict(phase=PHASE, goal=f"Build {task} for the card.", areas=[]) for task, full in self.tasks.items()}
        self.grant = self.trial.sign(self.desk.prepare(name, "Make the card for the walk.", goals, until=self.trial.now + hours * 3600))
        self.seen, record.heads[name] = self.work.base, self
        self.rooms, self.held = {}, {}
        record.catch_up()

    def protect(self):
        self.branch.protect(self.manager, self.name)
        self.work.protect(self.branch.campaigns.inspect(self.name), ("dispatch", "writer"))

    def evidence(self, *what):
        self.count += 1
        return key([self.name, self.count, *what])

    # The dispatcher, the queue and the messages.

    def decide(self, action, by=DISPATCHER, **fields):
        view = self.branch.campaigns.inspect(self.name)
        self.branch.campaigns.change(by, self.name, view["head"], view["generation"], action, self.evidence(action), **fields)
        self.record.catch_up()

    def change(self, action, **fields):
        seen = self.queue.inspect(self.name)
        who = self.queue.observe if action in queue.FIXTURE else lambda *rest, **more: self.queue.change(self.manager, *rest, **more)
        who(seen, action, self.evidence(action), **fields)
        self.record.catch_up()

    def assign(self, team, round_):
        """The queue chooses the task. Returns its short name."""
        self.change("assign", team=team, round=round_, phase=PHASE)
        task, row = next((task, row) for task, full in self.tasks.items() if (row := self.queue.inspect(self.name)["tasks"][full])["held"]
                         and (row["held"]["work"]["team"], row["held"]["work"]["round"]) == (team, round_))
        self.held[task] = row["held"]["work"]
        return task

    def send(self, kind, results=("accepted", "accepted"), **args):
        """One message of the manager to a pair. RESULTS says for the worker and the reviewer what the transport answers. Whoever gets it reads it."""
        batch = self.desk.issue(self.manager, self.desk.draft(self.manager, self.grant, kind, **args))
        rows = self.desk.status(batch)
        for row, result in zip(rows, results):
            self.desk.offer(self.manager, row["delivery"])
            self.desk.outcome(self.manager, row["delivery"], result)
            if result == "accepted":
                self.desk.read(lab.agent(row["name"]), row["delivery"])
                self.desk.ack(lab.agent(row["name"]), row["delivery"])
        self.record.catch_up()
        return rows

    def start(self, team, round_):
        """Assign, send the start, join both to the private round and begin."""
        task = self.assign(team, round_)
        self.send("start", item=self.held[task]["item"])
        self.rooms[task] = []
        for seat in (f"{team}-W", f"{team}-R"):
            room = pairs.Pairs(self.work.homes / seat, work=self.work, actor=lab.agent(seat))
            self.branch.join(room, self.name, round_)
            pair_moves.sync(room)
            self.rooms[task].append(room)
        for status in ("sent", "received", "active"):
            self.change("delivery" if status != "active" else "activity", task=self.tasks[task], item=self.held[task]["item"], status=status)
        return task

    # A pair, and what the manager does with its contribution.

    def returning(self, task):
        """The queue sees the contribution come back. During a pause it takes no observation, and then the review waits for the end of the pause."""
        self.change("activity", task=self.tasks[task], item=self.held[task]["item"], status="in-review")

    def hand(self, task, change, positive=True):
        """The worker commits CHANGE, files by name, and both report. Returns the review."""
        room, work = self.rooms[task][0], self.held[task]
        for path, text in change.items():
            (room.root / path).write_text(text)
        pair_moves.jj(room.root, "commit", "-m", f"{task} for the card", snapshot=True)
        revision, note = pair_moves.inspect(room.root).parent, self.work.homes / "note"
        note.write_text("invented\n")
        if self.queue.inspect(self.name)["tasks"][self.tasks[task]]["state"] == "active":
            self.returning(task)
        for one, word in zip(self.rooms[task], ("handoff", "reviewed")):
            one.status(word, PHASE, revision=revision, base=work["base"], report=note)
        review = self.integration.review(self.rooms[task][1].actor, work["item"], revision, positive)
        self.record.catch_up()
        return review

    def try_out(self, review=None):
        """The manager tries a contribution, or the new line. Returns the trial and its result."""
        trial = self.integration.trial(self.manager, self.branch.inspect(self.name)["branch"]["decision"], review=review)
        self.record.catch_up()
        return trial, self.integration.history()[-1]["result"]

    def approve(self, subject):
        self.integration.verdict(self.reviewer, subject, True)
        self.record.catch_up()

    def advance(self, trial, interrupted=False):
        """Record the step and move the branch. INTERRUPTED stops between the two. The same call again finishes it."""
        ran, pending = len(self.work.ran), not self.branch.inspect(self.name)["branch"]["pinned"]
        reconcile = self.integration.branch.reconcile
        if interrupted:
            self.integration.branch.reconcile = self.stop
        try:
            self.integration.advance(self.manager, trial)
        except InterruptedError:
            pass
        finally:
            self.integration.branch.reconcile = reconcile
        if pending:
            self.record.ran_again(self.name, self.branch.inspect(self.name)["branch"]["head"], ran)
        self.record.catch_up()

    def again(self):
        """The manager starts again and knows only what the journal says."""
        self.integration = Integration(self.work, self.name)
        self.branch, self.queue, self.desk = self.integration.branch, self.integration.queue, CampaignDispatch(self.trial.d)

    def merge(self, task):
        """What a merge of the reviewed contribution would say, for a refused one: its own check, the check of the whole and the step."""
        head, revision = self.seen, pair_moves.inspect(self.rooms[task][0].root).parent
        after = self.record.merged(head, revision)
        there = [one for one, row in self.queue.inspect(self.name)["tasks"].items() if row["accepted"]]
        tasks = sorted([task, *(one.rpartition("/")[2] for one in there)])
        done = [dict(kind="check", owner=self.name, revision=one, check="whole", covers=covers,
                     result="passed" if all(self.work.checks[name](self.work.root, one) == "passed" for name in ("whole", *covers)) else "failed") for one, covers in ((revision, [task]), (after, tasks))]
        return [*done, dict(kind="head", owner=self.name, before=head, after=after, adds=[revision], result="advanced", contains=self.record.brings(self.work.base, after), edits=self.record.edits(after))]

    @staticmethod
    def stop(*_):
        raise InterruptedError("the manager is gone")

    def refused(self, by, call, *would):
        """CALL has to be refused by the part that owns it. WOULD are the facts that it would have made. Returns what the part said."""
        self.record.catch_up()
        try:
            call()
        except Problem as why:
            self.record.catch_up()
            self.record.add("Refused", dict(campaign=self.name, by=by, why=str(why), would=list(would)))
            return str(why)
        self.record.catch_up()
        raise AssertionError(f"{by} was allowed to do what had to be refused")

    def step(self, trial):
        """The movement of the branch that this trial would make, for a refused one."""
        doc = next(one for one in self.integration.history() if one["id"] == trial)
        pending = next((one["id"] for one in self.integration.history() if one["action"] == "advance" and one["trial"] == trial), None)
        return dict(kind="head", owner=self.name, before=doc["before"], after=doc["candidate"], adds=[doc["source"]] if doc["review"] else [], result="advanced",
                    contains=self.record.brings(self.work.base, doc["candidate"]), edits=self.record.edits(doc["candidate"]),
                    **({"step": pending} if pending else {}), **({"mainline": doc["line"]} if doc["operation"] != "child" else {}))

    def leave(self, task):
        """Both close their round themselves."""
        for room in self.rooms[task]:
            room.close()
        self.record.catch_up()

    def freeze(self):
        frozen = self.integration.freeze(self.manager)
        self.record.catch_up()
        return frozen

    def reopen(self, trial):
        self.integration.reopen(DISPATCHER, trial)
        self.record.catch_up()

    def answer(self, frozen, result):
        """What a stand-in for Q112 says about a return."""
        self.integration.writer(WRITER, frozen, result, self.evidence("writer", result))
        self.record.catch_up()


def ordinary(record, change):
    """An ordinary change on the line. The writer isn't part of this yet, so nobody has accepted it."""
    root = record.work.root
    for path, text in change.items():
        (root / path).write_text(text)
    pair_moves.jj(root, "commit", "-m", "an ordinary change", snapshot=True)
    record.catch_up()


# The two sequences.

def the_return(record):
    """Two contributions, one return, a new line that breaks nothing, one that breaks the whole, and the correction."""
    camp = Camp(record, "harbour", "Q900", ("Birch", "Cedar"), ("time", "legend"))
    for task in (camp.start("Birch", "birch-1"), camp.start("Cedar", "cedar-1")):
        camp.advance(camp.try_out(camp.hand(task, objective.CAMPAIGN[task]))[0])
        camp.leave(task)
    camp.change("finish")
    frozen = camp.freeze()
    camp.approve(frozen)
    ordinary(record, objective.ORDINARY["opening-hours"])
    camp.answer(frozen, "refused")
    trial, result = camp.try_out()
    assert result == "passed", result
    camp.approve(trial)
    camp.advance(trial)
    frozen = camp.freeze()
    camp.approve(frozen)
    ordinary(record, objective.ORDINARY["pace-in-kilometres"])
    trial, result = camp.try_out()
    assert result == "failed", result
    candidate = next(one["candidate"] for one in camp.integration.history() if one["id"] == trial)
    opened = dict(kind="campaign", owner=camp.name, state="active", by="dispatcher", repair="time", submission=frozen, trial=candidate)
    camp.answer(frozen, "unknown")
    camp.refused("dispatcher", lambda: camp.integration.reopen(DISPATCHER, trial), opened)
    camp.answer(frozen, "refused")
    camp.refused(MANAGER, lambda: camp.integration.reopen(camp.manager, trial), {**opened, "by": MANAGER})
    camp.reopen(trial)
    camp.refused(MANAGER, lambda: camp.change("assign", team="Cedar", round="cedar-2", phase=PHASE),
                 dict(kind="task", owner=camp.name, task="legend", state="assigned", pair="Cedar", round="cedar-2", by=MANAGER))
    task = camp.start("Birch", "birch-2")
    card = (camp.rooms[task][0].root / "card.py").read_text()
    for before, after in (("from pace import minutes", "from pace import minutes, METRES_PER_UNIT"), ("minutes(length(points))", "minutes(length(points) / METRES_PER_UNIT)")):
        card = card.replace(before, after)
    trial, result = camp.try_out(camp.hand(task, {"card.py": card}))
    assert result == "passed", result
    camp.approve(trial)
    camp.advance(trial)
    camp.leave(task)
    camp.change("finish")
    camp.approve(camp.freeze())


def two_pauses(record):
    """A pause between a recorded step and the branch, with a new start of the manager, and one while a contribution comes back."""
    camp = Camp(record, "harbour", "Q900", ("Birch", "Cedar", "Fir"), ("title", "legend", "kilometres"))
    task = camp.start("Birch", "birch-1")
    trial, _ = camp.try_out(camp.hand(task, objective.CAMPAIGN[task]))
    camp.advance(trial, interrupted=True)
    camp.decide("pause")
    camp.refused(MANAGER, lambda: camp.integration.advance(camp.manager, trial), camp.step(trial))
    camp.again()
    camp.refused(MANAGER, lambda: camp.integration.advance(camp.manager, trial), camp.step(trial))
    camp.refused(MANAGER, lambda: camp.decide("resume", by=camp.manager), dict(kind="campaign", owner=camp.name, state="active", by=MANAGER))
    camp.decide("resume")
    camp.advance(trial)
    camp.leave(task)
    task = camp.start("Cedar", "cedar-1")
    camp.returning(task)
    camp.decide("pause")
    review = camp.hand(task, objective.CAMPAIGN[task])
    camp.refused(MANAGER, lambda: camp.change("assign", team="Fir", round="fir-1", phase=PHASE), dict(kind="task", owner=camp.name, task="kilometres", state="assigned", pair="Fir", round="fir-1", by=MANAGER))
    camp.refused(MANAGER, lambda: camp.try_out(review), *camp.merge(task))
    camp.decide("resume")
    camp.advance(camp.try_out(review)[0])


STEPS = {"the-return": the_return, "two-pauses": two_pauses}


def main(words):
    if len(words) != 1 or not Path(words[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    for name, steps in STEPS.items():
        with place(("Birch", "Cedar", "Fir")) as trial:
            record = Record(trial)
            steps(record)
            rows = record.catch_up()
        kept = dict(steps=name, tree=evidence.tree(), versions={part: found[0] for part, found in evidence.versions().items()}, sources=rows)
        (Path(words[0]) / f"{name}.json").write_text(json.dumps(kept, separators=(",", ":"), sort_keys=True) + "\n")
        print(f"{name}: {len(rows)} records")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
