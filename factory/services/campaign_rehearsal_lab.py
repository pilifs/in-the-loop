"""One throwaway place in which the real parts work together: membership, messages, private workspaces, queue, integration and the writer.

    python3 -B -m factory.services.campaign_rehearsal_lab FOLDER

takes a campaign through three sequences of single steps and keeps their records in FOLDER, to test the reader and the judge. The scenarios themselves are in
campaign_rehearsal_runs.py.

Everybody in it is invented, and so are the key and the clock. The parts are the real ones, also the writer, which has a line of its own here. The queue hears of deliveries
and of the work from Q146, which reads the records of the messages and of the pairs. What a part can't do yet goes through `Record.cannot`, which shows the refusal and names the step.
Nothing of this works outside its own temporary folder, and a scenario takes up to a minute, so no quick test runs one.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
from functools import partial
import json
from pathlib import Path
import subprocess
import sys
import time
from types import MappingProxyType
from unittest.mock import patch

from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.campaign_rehearsal import evidence, objective, reader
from factory.landing.writer_workspace import land_candidate
from factory.older.sync_commands import writer as asking
from factory.rules import campaign_queue as queue
from factory.rules.campaigns import DISPATCHER, owner
from factory.rules.pair_dispatch import canonical, deadline, decode, landed
from . import campaign_fixture as lab, dispatch_campaign_lab, dispatch_lab, pair_moves, pairs
from .campaign_admission import Admission
from .campaign_integration import WRITER
from .dispatch_campaign import CampaignDispatch
from .dispatch_delivery import Deliveries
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
            journal.writer, journal.services = lab.canonical(journal)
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
        self.place, self.nth = None, 0  # where the writer's own record has been read to

    def add(self, kind, data):
        self.rows.append(dict(id=f"seen-{len(self.rows)}", seq=self.seq, kind=kind, actor=dict(id="the rehearsal"), data=data))

    def trouble(self, what, who=None):
        """What the rehearsal puts in on purpose."""
        self.catch_up()
        self.add("Trouble", dict(what=what, **({"who": who} if who else {})))

    def stop(self):
        """The global stop. It leaves no record of its own, so the rehearsal says that it was made and that the dispatcher sees it."""
        Deliveries(self.trial.d).stop()
        self.catch_up()
        self.add("Grant", dict(campaign="everything", state="stopped", by="Filip"))

    def cannot(self, what, by, says, call):
        """A step that the scenario needs and a part can't do yet. CALL shows it. As soon as it goes through, the scenario has to be written to its end."""
        before = len(self.catch_up())
        try:
            call()
        except Problem as problem:
            why = str(problem)
        else:
            raise AssertionError(f"{by} can do this now: {what}")
        if says not in why or len(self.catch_up()) != before:
            raise AssertionError(f"{what}, something else is in the way: {why}")
        self.add("Cannot", dict(what=what, by=by, why=why))

    def look_at_the_line(self, *landed):
        """The check of the whole on this state of the line, with those of the contributions that have landed. Returns its result."""
        self.catch_up()
        named = {name: self.work.checks[name](self.work.root, self.tip) for name in ("whole", *landed)}
        result = next((word for word in ("failed", "unavailable") if word in named.values()), "passed")
        self.add("Ran", dict(campaign=None, revision=self.tip, named=named, result=result))
        return result

    def refused(self, by, says, call, *would, campaign=None):
        """The part that owns CALL has to refuse it and say SAYS. CALL is that one operation, all it needs has been read before. WOULD are the facts that it would have made.
        A record of a refusal is kept only if nothing has changed, neither in the journal nor on a branch or the line."""
        before = len(self.catch_up())
        try:
            call()
        except Problem as problem:
            why = str(problem)
        else:
            raise AssertionError(f"{by} was allowed to do what had to be refused")
        if not says or says not in why:
            raise AssertionError(f"{by} was refused for another reason: {why}")
        if len(self.catch_up()) != before:
            raise AssertionError(f"{by} was refused, and something has changed all the same")
        self.add("Refused", dict(campaign=campaign, by=by, why=why, would=list(would)))

    def catch_up(self):
        """Read what is new in the journal, and then look where the branches and the line stand."""
        for row in self.work.events():
            if row["seq"] <= self.seq:
                continue
            self.seq, event = row["seq"], row["event"]
            actor = event["actor"]
            one = dict(id=event["id"], seq=row["seq"], kind=event["kind"], data=event["data"], actor=dict(id=actor.get("id"), **({"owner": owner(actor)} if actor.get("kind") == "agent" else {})))
            if (digest := event["data"].get("document")) and event["kind"] not in ("CampaignPermission", "CampaignDelivery", "DispatchDraft"):  # the reader needs neither text nor path of these, and a delivery has that of its message
                one["doc"] = self.document(digest)
            if event["kind"] == "DispatchApproval":  # for whom each part is and which landing it waits for, never its text
                one["doc"] = dict(sections=[dict(members=part["members"], landed=landed(part)) for part in self.document(event["data"]["manifest"])["sections"]])
            if event["kind"] == "PairHandoff" and event["data"].get("report"):
                one["doc"] = dict(text=pairs.Notes(pairing.common_dir(self.work.root)).read(event["data"], "report"))
            if event["kind"] == "CampaignIntegration" and event["data"]["action"] == "writer":
                one["doc"]["said"] = self.document(one["doc"]["evidence"])
            self.rows.append(one)
        lines = []
        for row in self.work.writer.record.read(self.place)["records"]:
            self.place, self.nth, data = row["id"], self.nth + 1, row["data"]
            one = dict(id=row["id"], nth=self.nth, kind=row["kind"], actor=dict(id="the writer"), inputs=row["inputs"],
                       data={name: value for name, value in data.items() if name not in ("process", "text", "request")})
            if row["kind"] == "LandingRequested":  # what is asked for, and what it would bring to the line beside itself, by Git
                asked = (row.get("integration") or {}).get("incoming") or data["candidate"]
                one["doc"] = dict(asked=asked, contains=self.brings(data["before"], asked))
            elif row["kind"] == "CommitLanded":
                lines.append(data["line"])
            self.rows.append(one)
        for campaign, camp in self.heads.items():
            stands = camp.branch._ref(camp.name)
            if stands != camp.seen:
                self.add("Ref", dict(campaign=campaign, before=camp.seen, head=stands, contains=self.brings(self.work.base, stands), edits=self.edits(stands)))
                camp.seen = stands
        for line in [*lines, pair_moves.line(self.work.root)]:  # each landing by itself, and then whatever else has moved it
            if line != self.tip:
                self.add("Line", dict(before=self.tip, after=line, brings=[*self.brings(self.tip, line), line], edits=self.edits(line)))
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

    def __init__(self, record, name, parent, teams, tasks, needs=objective.NEEDS, limits=None):
        self.record, self.trial, self.work, self.name, self.manager = record, record.trial, record.work, name, lab.agent(name)
        self.admission = Admission(self.work, name, self.work.writer, self.work.services)
        self.integration = self.admission.i
        self.branch, self.queue, self.desk = self.integration.branch, self.integration.queue, CampaignDispatch(self.trial.d)
        record.vaults.append(self.integration.vault)
        self.count, self.reviewer = 0, lab.agent(name + "-whole")
        self.tasks = {task: queue.task_id(name, task) for task in tasks}
        specs = [self.spec(task, number, needs) for number, task in enumerate(self.tasks, 1)]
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
        self.permit(limits)
        self.desk.receipts.connect(DISPATCHER, name)
        self.seen, record.heads[name] = self.work.base, self
        self.rooms, self.held, self.reviewed, self.starts = {}, {}, {}, {}  # by task. `starts` is by assignment
        record.catch_up()

    def spec(self, task, number, needs=MappingProxyType({})):
        return dict(task=queue.task_id(self.name, task), check=key(["check", task]), content=key(["input", task]), priority=number, shares=[], canonical=[],
                    needs=[self.tasks[needs[task]]] if needs.get(task) in self.tasks else [])

    def permit(self, limits=None):
        """Filip signs a grant for the manager of this moment."""
        goals = {full: dict(phase=PHASE, goal=f"Build {task} for the card.", areas=[]) for task, full in self.tasks.items()}
        self.grant = self.trial.sign(self.desk.prepare(self.name, "Make the card for the walk.", goals, until=self.trial.now + 4 * 3600, limits=limits))
        self.record.catch_up()

    def revoke(self):
        self.trial.revoke(self.name, self.grant)
        self.record.catch_up()

    def replace(self, name):
        """Another manager during a pause, with new protections. The old grant ends first, and a new one can be signed only after the pause. Returns the former manager and their grant."""
        former = self.manager, self.grant
        self.revoke()
        self.manager = lab.agent(name)
        self.decide("replace", replacement=owner(self.manager))
        self.protect()
        return former

    def protect(self):
        self.branch.protect(self.manager, self.name)
        self.work.protect(self.branch.campaigns.inspect(self.name), ("dispatch",))
        self.admission.reserve(DISPATCHER)

    def evidence(self, *what):
        self.count += 1
        return key([self.name, self.count, *what])

    # The dispatcher, the queue and the messages.

    def deciding(self, action, by=DISPATCHER, **fields):
        """The call of this decision, with everything read that it needs. Nothing has happened yet."""
        view = self.branch.campaigns.inspect(self.name)
        return partial(self.branch.campaigns.change, by, self.name, view["head"], view["generation"], action, self.evidence(action), **fields)

    def decide(self, action, by=DISPATCHER, **fields):
        self.deciding(action, by, **fields)()
        self.record.catch_up()

    def changing(self, action, **fields):
        """The same for a change of the queue."""
        call = self.queue.observe if action in queue.FIXTURE else partial(self.queue.change, self.manager)
        return partial(call, self.queue.inspect(self.name), action, self.evidence(action), **fields)

    def change(self, action, **fields):
        self.changing(action, **fields)()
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
        rows = self.issue(kind, **args)
        for row, result in zip(rows, results):
            self.deliver(row, result)
        return rows

    def issue(self, kind, **args):
        """The message is decided, and nobody has got it yet."""
        batch = self.desk.issue(self.manager, self.desk.draft(self.manager, self.grant, kind, **args))
        if kind == "start":
            self.starts[args["item"]] = batch
        self.record.catch_up()
        return self.desk.status(batch)

    def progress(self, task):
        """The queue learns what the messages and the pair have recorded since the last time. The manager asks for it."""
        self.desk.receipts.advance(self.manager, self.starts[self.held[task]["item"]])
        self.record.catch_up()

    def deliver(self, row, result="accepted"):
        self.desk.offer(self.manager, row["delivery"])
        self.desk.outcome(self.manager, row["delivery"], result)
        if result == "accepted":
            self.read(row)
        self.record.catch_up()

    def retry(self, row):
        """The same message to the same seat under a new name. Returns the new delivery."""
        new = self.desk.retry(self.manager, row["delivery"], self.grant)
        self.record.catch_up()
        return dict(row, delivery=new)

    def withdraw(self, row, by=None):
        self.desk.withdraw(by or self.manager, row["delivery"])
        self.record.catch_up()

    def message(self, to, what, about, **more):
        """How the judge would see a message that nobody was allowed to send."""
        view = self.branch.campaigns.inspect(self.name)
        self.count += 1
        return dict(dict(kind="message", id=f"{self.name}-unsent-{self.count}", owner=self.name, to=to, what=what, about=about, generation=view["generation"], session=1, result="sent"), **more)

    def read(self, row):
        """The recipient finds a message of which its sender knew nothing."""
        self.desk.read(lab.agent(row["name"]), row["delivery"])
        self.desk.ack(lab.agent(row["name"]), row["delivery"])
        self.record.catch_up()

    def start(self, team, round_, results=("accepted", "accepted")):
        """Assign, send the start, join both to the private round and begin. A seat for which RESULTS says `unknown` finds its message a little later."""
        task = self.assign(team, round_)
        for row, result in zip(self.send("start", results, item=self.held[task]["item"]), results):
            if result == "unknown":
                self.read(row)
        return self.begin(team, round_, task)

    def join(self, seat, round_):
        room = pairs.Pairs(self.work.homes / seat, work=self.work, actor=lab.agent(seat))
        self.branch.join(room, self.name, round_)
        pair_moves.sync(room)
        self.record.catch_up()
        return room

    def begin(self, team, round_, task):
        """Both have got their message. They join, and the worker says that the work has begun."""
        self.rooms[task] = [self.join(seat, round_) for seat in (f"{team}-W", f"{team}-R")]
        self.rooms[task][0].status("working", PHASE)
        self.progress(task)
        return task

    # A pair, and what the manager does with its contribution.

    def report(self, task, who, base=None):
        """The worker hands the committed revision over, or the reviewer has looked at it."""
        note = self.work.homes / "note"
        note.write_text("invented\n")
        room = self.rooms[task][("handoff", "reviewed").index(who)]
        room.status(who, PHASE, revision=self.revision(task), base=base or self.held[task]["base"], report=note)

    def hand_over(self, task, change):
        """The worker commits CHANGE, files by name, and reports it. The queue sees it come back. During a pause it takes nothing in, and the review waits for the end of the pause."""
        room = self.rooms[task][0]
        for path, text in change.items():
            (room.root / path).write_text(text)
        pair_moves.jj(room.root, "commit", "-m", f"{task} for the card", snapshot=True)
        self.report(task, "handoff")
        self.progress(task)

    def review(self, task, positive=True):
        self.report(task, "reviewed")
        review = self.reviewed[task] = self.integration.review(self.rooms[task][1].actor, self.held[task]["item"], self.revision(task), positive)
        self.record.catch_up()
        return review

    def hand(self, task, change, positive=True):
        """Both, one after the other. Returns the review."""
        self.hand_over(task, change)
        return self.review(task, positive)

    def rebase(self, task):
        """The worker goes on from the branch as it stands now, with nothing of the first version."""
        pair_moves.jj(self.rooms[task][0].root, "new", self.seen, snapshot=True)

    def by_hand(self, task, path, more):
        """The manager merges the reviewed contribution, adds a line of their own and wants this to be the head."""
        place, head = self.work.homes / f"{self.name}-merge", self.seen
        pair_moves.jj(place, "new", head, self.revision(task), snapshot=True)
        with (place / path).open("a") as file:
            file.write(more)
        pair_moves.jj(place, "commit", "-m", "merged by hand", snapshot=True)
        after = pair_moves.inspect(place).parent
        pair_moves.jj(place, "new", head, snapshot=True)
        work, suite = self.held[task], self.entry(self.try_out(self.reviewed[task])[0])["checks"]
        receipt = dict({k: v for k, v in work.items() if k != "item"}, kind="local-acceptance", revision=self.revision(task), review=self.reviewed[task], checks=key(suite))
        before = self.branch.inspect(self.name)["branch"]["decision"]
        self.refused(MANAGER, "expected current integration evidence", partial(self.branch.accept, self.manager, self.name, before, after, receipt), *self.merge(task, after))

    def takes_in_the_line(self):
        """The new line with its check and a review of the whole. Returns the trial."""
        trial, result = self.try_out()
        assert result == "passed", result
        self.approve(trial)
        self.advance(trial)
        return trial

    def asks_too_early(self, trial):
        """The manager asks for the end of the work, and the watcher for the return of what was reviewed as a whole, while a task is missing."""
        self.refused(MANAGER, "incomplete campaign", self.changing("finish"), dict(kind="campaign", owner=self.name, state="consolidating", by=MANAGER))
        self.refused("the watcher", "need a current freeze", partial(self.admission.submit, WRITER, trial), self.returned(trial))

    def trying(self, review=None):
        """The same for a trial."""
        return partial(self.integration.trial, self.manager, self.branch.inspect(self.name)["branch"]["decision"], review=review)

    def try_out(self, review=None):
        """The manager tries a contribution, or the new line. Returns the trial and its result."""
        trial = self.trying(review)()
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
        self.admission = Admission(self.work, self.name, self.work.writer, self.work.services)
        self.integration = self.admission.i
        self.branch, self.queue, self.desk = self.integration.branch, self.integration.queue, CampaignDispatch(self.trial.d)

    def merge(self, task, after=None):
        """What a merge of the reviewed contribution would say, for a refused one: its own check, the check of the whole and the step. AFTER is another merge than the automatic one."""
        head, revision = self.seen, self.revision(task)
        after = after or self.record.merged(head, revision)
        there = [one for one, row in self.queue.inspect(self.name)["tasks"].items() if row["accepted"]]
        tasks = sorted([task, *(one.rpartition("/")[2] for one in there)])
        done = [dict(kind="check", owner=self.name, revision=one, check="whole", covers=covers,
                     result="passed" if all(self.work.checks[name](self.work.root, one) == "passed" for name in ("whole", *covers)) else "failed") for one, covers in ((revision, [task]), (after, tasks))]
        return [*done, dict(kind="head", owner=self.name, before=head, after=after, adds=[revision], result="advanced", contains=self.record.brings(self.work.base, after), edits=self.record.edits(after))]

    @staticmethod
    def stop(*_):
        raise InterruptedError("the manager is gone")

    def refused(self, by, says, call, *would):
        self.record.refused(by, says, call, *would, campaign=self.name)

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

    def close(self, task, seats=2):
        """The manager tells both that their contribution is on the branch, and each closes. With SEATS 1 the reviewer hasn't got the message yet, and it is returned."""
        rows = self.issue("close", item=self.held[task]["item"], after=dict(local=self.reviewed[task]))
        for row, room in [*zip(rows, self.rooms[task])][:seats]:
            self.deliver(row)
            room.close()
        self.record.catch_up()
        return rows[-1]

    def take_back(self, task):
        """An assignment ends without a contribution. If its message went out, both close first, and Q146 sees that. If not, Q146 has to find that nothing went out."""
        item = self.held[task]["item"]
        if item in self.starts:
            self.leave(task)
            self.progress(task)
        else:
            self.desk.receipts.retract(self.manager, self.name, item)
        self.change("reconcile", task=self.tasks[task], item=item)

    def freeze(self):
        frozen = self.integration.freeze(self.manager)
        self.record.catch_up()
        return frozen

    def reopen(self, trial):
        self.integration.reopen(DISPATCHER, trial)
        self.record.catch_up()

    def submit(self, frozen, lost=None):
        """The canonical watcher sends the return to the writer. Returns what became of it. LOST is where the watcher is interrupted:
        `before` the writer hears of it, or `after` the line has moved and before anybody knows."""
        cut = {None: nullcontext(), "before": patch.object(asking, "submit", side_effect=InterruptedError),
               "after": patch.object(self.work.writer.record, "landed", side_effect=InterruptedError)}[lost]
        try:
            with cut:
                return self.admission.submit(WRITER, frozen)["result"]
        except InterruptedError:
            return "unknown"
        finally:
            self.record.catch_up()

    def settle(self, frozen):
        """The same without sending anything."""
        answer = self.admission.settle(WRITER, frozen)
        self.record.catch_up()
        return answer["result"]

    def end(self):
        """Each contribution is compared with the receipt, the parent closes and every pair is given back."""
        self.compare()
        self.decide("close")
        for team in sorted({one["team"] for one in self.branch.campaigns.inspect(self.name)["members"]}):
            self.release(team)

    def ends_during_a_pause(self):
        """Closing and giving back a pair, both tried while the campaign is paused. The receipt is there already."""
        self.compare()
        receipt = next(one["subject"] for one in self.integration.history() if one["action"] == "writer" and one["result"] == "accepted")
        links = [dict(kind="link", owner=self.name, task=task, receipt=receipt) for task in self.tasks]
        closed = dict(kind="campaign", owner=self.name, state="closed", receipt=receipt, open=[], by="dispatcher")
        teams = sorted({one["team"] for one in self.branch.campaigns.inspect(self.name)["members"]})
        freed = [dict(kind="seats", owner=self.name, seats=[f"{team}-W", f"{team}-R"], result="freed") for team in teams]
        self.refused("dispatcher", "invalid campaign transition", self.deciding("close"), *links, closed)
        self.refused("dispatcher", "end the campaign before releasing a pair", self.deciding("release", team=teams[0]), *links, closed, *freed)

    def compare(self):
        """What Q112 says about each contribution, and what the queue still has open."""
        found, queued = self.admission.outcomes(), self.queue.inspect(self.name)
        left = sorted([*(name for name, one in queued["tasks"].items() if not one["accepted"] and not one["retired"]), *queued["summary"]["decisions"]])
        self.record.catch_up()
        self.record.add("Outcomes", dict(campaign=self.name, tasks={task: row["submission"] for task, row in found["tasks"].items()}, open=left))
        return left

    def entry(self, name):
        """A trial or a freeze as Q111 keeps it."""
        return next(one for one in self.integration.history() if one["id"] == name)

    def returned(self, frozen):
        """How the judge would see a return that nobody was allowed to send."""
        found = self.entry(frozen)
        base = found.get("base") or found["line"]
        self.count += 1
        return dict(kind="submit", id=f"{self.name}-unsent-{self.count}", owner=self.name, candidate=found["candidate"], base=base,
                    contains=self.record.brings(base, found["candidate"]), result="accepted")

    def answered(self, frozen):
        """The same return once more, after its end. Nothing new gets into the records, so the rehearsal keeps the answer."""
        before = len(self.record.catch_up())
        answer = self.admission.submit(WRITER, frozen)
        if len(self.record.catch_up()) != before:
            raise AssertionError("a settled return has changed something")
        said = {name: answer[name] for name in reader.RECEIPT if name in answer}
        own, parent = ({name: found[name] for name in reader.RECEIPT} if name and (found := self.work.writer.receipt(name)) else None
                       for name in (said.get("submission"), "campaign-return/" + self.branch.campaigns.inspect(self.name)["parent"]))
        self.record.add("Answer", dict(campaign=self.name, subject=frozen, result=answer["result"], said=said, own=own, parent=parent))
        return answer["result"]

    def submit_into_a_pause(self, frozen):
        """The writer has checked everything and holds its lock. Now somebody pauses the campaign."""
        writer, evaluated, step = self.work.writer, asking.Evidence.evaluate, self.work.writer.record.step

        def pause(*args, **kwargs):
            writer.record.step = step
            self.deciding("pause")()
            return step(*args, **kwargs)

        def last(check, request, satisfied):
            found = evaluated(check, request, satisfied)
            writer.record.step = pause
            return found
        try:
            with patch.object(asking.Evidence, "evaluate", last):
                return self.submit(frozen)
        finally:
            writer.record.step = step

    def edit(self, path, more):
        """The manager adds a line to the reviewed head by hand. The rehearsal looks whether it still works. Returns the revision."""
        place, head, ran = self.work.homes / f"{self.name}-merge", self.seen, len(self.work.ran)
        pair_moves.jj(place, "new", head, snapshot=True)
        with (place / path).open("a") as file:
            file.write(more)
        pair_moves.jj(place, "commit", "-m", "by hand", snapshot=True)
        revision = pair_moves.inspect(place).parent
        pair_moves.jj(place, "new", head, snapshot=True)
        for name in ("whole", *self.tasks):
            self.work.checks[name](self.work.root, revision)
        self.record.catch_up()
        self.record.ran_again(self.name, revision, ran)
        return revision

    def begins_on(self, task, broken):
        """The pair builds on a trial that failed, and reports it. Q146 doesn't count that as handed over, and Q111 has to refuse the review."""
        worker, reviewer = self.rooms[task]
        pair_moves.jj(worker.root, "new", broken, snapshot=True)
        (worker.root / "legend.py").open("a").write("# On the failed trial.\n")
        pair_moves.jj(worker.root, "commit", "-m", "on the failed trial", snapshot=True)
        for who in ("handoff", "reviewed"):
            self.report(task, who, broken)
        self.progress(task)
        self.refused(reviewer.current()[0].name, "expected the current task in review", partial(self.integration.review, reviewer.actor, self.held[task]["item"], self.revision(task), True),
                     dict(kind="task", owner=self.name, task=task, state="active", pair=self.held[task]["team"], base=broken))
        pair_moves.jj(worker.root, "new", self.seen, snapshot=True)

    def settle_open(self):
        """After giving up, the dispatcher settles what is still outstanding."""
        for item in sorted(self.branch.campaigns.inspect(self.name)["outstanding"]):
            self.decide("settle", item=item)

    def revision(self, task):
        return pair_moves.inspect(self.rooms[task][0].root).parent

    def look(self):
        """Which decisions are open in the queue now."""
        found = self.decisions()
        self.record.catch_up()
        self.record.add("Decisions", dict(campaign=self.name, open={name: row["task"] for name, row in found.items()}))

    def decisions(self):
        return self.queue.inspect(self.name)["summary"]["decisions"]

    def still_there(self):
        """Every private revision of the campaign that Git can still show."""
        known = {one["revision"] for one in self.integration.history() if one["action"] == "review"} | {one[name] for one in self.integration.history() if one["action"] == "advance" for name in ("before", "after")}
        there = sorted(one for one in known if one != self.work.base and subprocess.run(["git", "cat-file", "-e", f"{one}:card.py"], cwd=self.work.root, capture_output=True).returncode == 0)
        self.record.catch_up()
        self.record.add("Kept", dict(campaign=self.name, revisions=there))

    def release(self, team):
        self.decide("release", team=team)
        self.admission.reserve(DISPATCHER)
        self.record.catch_up()


class Pair:
    """An ordinary pair beside the campaigns. It gets its messages from the ordinary dispatcher, each approved with the invented key."""

    def __init__(self, record, team):
        self.record, self.trial, self.work, self.team, self.seats = record, record.trial, record.work, team, (f"{team}-W", f"{team}-R")

    def approved(self, text, after=None):
        """The dispatcher and the approved message to both. AFTER is a revision that has to be on the line first."""
        dispatch = self.trial.d
        draft = self.asks(text, after)()
        packet = dispatch.proposal(draft)["packet"]
        manifest = dispatch.review(draft, deadline(packet) if "expires" in packet else self.trial.now + 3600)
        payload = canonical(manifest)
        batch, desk = dispatch.release(payload, self.trial.operator.sign(payload)), Deliveries(dispatch)
        self.record.catch_up()
        return desk, desk.status(batch)

    def send(self, text, results=("accepted", "accepted")):
        """One message to both. RESULTS says what the transport answers. Whoever gets it reads it."""
        desk, rows = self.approved(text)
        for row, result in zip(rows, results):
            desk.begin(row["delivery"], row["route"])
            desk.finish(row["delivery"], result)
            if result == "accepted":
                desk.read(row["delivery"], lab.agent(row["name"]))
                desk.read(row["delivery"], lab.agent(row["name"]), acknowledge=True)
        self.record.catch_up()

    def message(self, to):
        """How the judge would see a message that the ordinary dispatcher may not send."""
        return dict(kind="message", id=f"{self.team}-unsent-{len(self.record.rows)}", owner=self.team, to=to, what="message", about=self.team, result="sent")

    def waits_for(self, revision):
        """The next round of this pair may begin only when REVISION is on the line. The dispatcher has to keep its message back."""
        desk, rows = self.approved("Join the next round.", revision)
        self.record.refused("the ordinary dispatcher", "waiting for the landing", partial(desk.begin, rows[0]["delivery"], rows[0]["route"]), self.message(rows[0]["name"]))

    def asks(self, text, after=None):
        """The call that would begin a message, with its packet written."""
        section = dict(members=list(self.seats), text=text, **({"after": {"landed": [after]}} if after else {}))
        self.trial.operator.packet.write_text(json.dumps(dict(seats=list(self.seats), message="A message for one pair.", everybody="Work in your own round.", sections=[section])))
        return partial(self.trial.d.draft, self.trial.operator.packet, dispatch_lab.ADVISOR, self.trial.advisor)

    def start(self, round_):
        self.send(f"Join the round {round_}.")
        self.rooms = []
        for seat, role in zip(self.seats, ("worker", "reviewer")):
            room = pairs.Pairs(self.work.homes / seat, work=self.work, actor=lab.agent(seat))
            room.join(seat, role, self.team, round_)
            pair_moves.sync(room)
            self.rooms.append(room)
        self.base = pair_moves.line(self.work.root)
        self.record.catch_up()

    def hand(self, change, positive=True, on=None):
        """The worker commits CHANGE and both report. The text of the second report has the verdict. ON is another revision to build on. Returns the revision."""
        room, note = self.rooms[0], self.work.homes / "note"
        if on:
            pair_moves.jj(room.root, "new", on, snapshot=True)
            self.base = on
        for path, text in change.items():
            (room.root / path).write_text(text)
        pair_moves.jj(room.root, "commit", "-m", f"{self.team} for the card", snapshot=True)
        revision = pair_moves.inspect(room.root).parent
        for one, word, text in zip(self.rooms, ("handoff", "reviewed"), ("done", "yes" if positive else "no")):
            note.write_text(text + "\n")
            one.status(word, PHASE, revision=revision, base=self.base, report=note)
        self.record.catch_up()
        return revision

    def corrects(self, more, *changes):
        """The next version, on the line as it stands now."""
        room, line = self.rooms[0].root, pair_moves.line(self.work.root)
        pair_moves.jj(room, "new", line, snapshot=True)
        card = (room / "card.py").read_text()
        for before, after in changes:
            assert card.count(before) == 1, before
            card = card.replace(before, after)
        return self.hand({**more, "card.py": card}, on=line)

    def leave(self):
        self.send("Close your round.")
        for room in self.rooms:
            pair_moves.sync(room)
            room.close()
        self.record.catch_up()


def land(record, revision):
    """The watcher asks the writer for one ordinary landing. Returns what the writer refused it for, or None."""
    try:
        land_candidate(record.work.services, record.work.writer, revision)
    except Problem as why:
        return str(why)
    finally:
        record.catch_up()


def ordinary(record, pair, round_, change):
    """A whole round of an ordinary pair, from its first message to the last."""
    pair.start(round_)
    assert not (why := land(record, pair.hand(change))), why
    pair.leave()


# The sequences of single steps.

def the_return(record):
    """Two contributions, one return, a new line that breaks nothing, one that breaks the whole, the correction, the landing and the end."""
    elm = Pair(record, "Elm")
    camp = Camp(record, "harbour", "Q900", ("Birch", "Cedar"), ("time", "legend"))
    for task in (camp.start("Birch", "birch-1"), camp.start("Cedar", "cedar-1")):
        camp.advance(camp.try_out(camp.hand(task, objective.CAMPAIGN[task]))[0])
        camp.leave(task)
    camp.change("finish")
    frozen = camp.freeze()
    camp.approve(frozen)
    ordinary(record, elm, "elm-1", objective.ORDINARY["opening-hours"])
    assert camp.settle(frozen) == "never-sent"
    trial, result = camp.try_out()
    assert result == "passed", result
    camp.approve(trial)
    camp.advance(trial)
    frozen = camp.freeze()
    camp.approve(frozen)
    assert camp.submit(frozen, lost="before") == "unknown"
    ordinary(record, elm, "elm-2", objective.ORDINARY["pace-in-kilometres"])
    trial, result = camp.try_out()
    assert result == "failed", result
    candidate = next(one["candidate"] for one in camp.integration.history() if one["id"] == trial)
    opened = dict(kind="campaign", owner=camp.name, state="active", by="dispatcher", repair="time", submission=frozen, trial=candidate)
    camp.refused("dispatcher", "need proof of refusal or non-submission", partial(camp.integration.reopen, DISPATCHER, trial), opened)
    assert camp.settle(frozen) == "refused"
    camp.refused(MANAGER, "only the dispatcher may reopen", partial(camp.integration.reopen, camp.manager, trial), {**opened, "by": MANAGER})
    camp.reopen(trial)
    camp.refused(MANAGER, "expected one fresh correction", camp.changing("assign", team="Cedar", round="cedar-2", phase=PHASE),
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
    frozen = camp.freeze()
    camp.approve(frozen)
    assert camp.submit(frozen, lost="after") == "unknown"
    assert camp.submit(frozen) == "accepted"
    camp.end()


def two_pauses(record):
    """A pause between a recorded step and the branch, with a new start of the manager, and one while a contribution comes back."""
    camp = Camp(record, "harbour", "Q900", ("Birch", "Cedar", "Fir"), ("title", "legend", "kilometres"))
    task = camp.start("Birch", "birch-1")
    trial, _ = camp.try_out(camp.hand(task, objective.CAMPAIGN[task]))
    camp.advance(trial, interrupted=True)
    camp.decide("pause")
    camp.refused(MANAGER, "waits for authorized resume", partial(camp.integration.advance, camp.manager, trial), camp.step(trial))
    camp.again()
    camp.refused(MANAGER, "waits for authorized resume", partial(camp.integration.advance, camp.manager, trial), camp.step(trial))
    camp.refused(MANAGER, "only the fixture dispatcher", camp.deciding("resume", by=camp.manager), dict(kind="campaign", owner=camp.name, state="active", by=MANAGER))
    camp.decide("resume")
    camp.advance(trial)
    camp.leave(task)
    task = camp.start("Cedar", "cedar-1")
    camp.hand_over(task, objective.CAMPAIGN[task])
    camp.decide("pause")
    review = camp.review(task)
    camp.refused(MANAGER, "campaign inactive", camp.changing("assign", team="Fir", round="fir-1", phase=PHASE), dict(kind="task", owner=camp.name, task="kilometres", state="assigned", pair="Fir", round="fir-1", by=MANAGER))
    camp.refused(MANAGER, "campaign inactive", camp.trying(review), *camp.merge(task))
    camp.decide("resume")
    camp.advance(camp.try_out(review)[0])


def side_by_side(record):
    """Two campaigns and an ordinary pair in one journal. One start arrives late at one seat, and two contributions change the same line."""
    harbour = Camp(record, "harbour", "Q900", ("Birch", "Cedar"), ("title", "welcome"))
    orchard = Camp(record, "orchard", "Q901", ("Fir", "Oak"), ("legend",))
    elm = Pair(record, "Elm")
    first, second = harbour.start("Birch", "birch-1", results=("accepted", "unknown")), harbour.start("Cedar", "cedar-1")
    elm.start("elm-1")
    other = orchard.start("Oak", "oak-1")
    assert not land(record, elm.hand(objective.ORDINARY["opening-hours"]))
    harbour.advance(harbour.try_out(harbour.hand(first, objective.CAMPAIGN[first]))[0])
    orchard.decide("pause")
    elm.leave()
    result = harbour.try_out(harbour.hand(second, objective.CAMPAIGN[second]))[1]
    assert result == "conflict", result
    orchard.decide("resume")
    orchard.advance(orchard.try_out(orchard.hand(other, objective.CAMPAIGN[other]))[0])


STEPS = {"the-return": the_return, "two-pauses": two_pauses, "side-by-side": side_by_side}
# What the rehearsal itself said in place of a part. Nobody may take these sequences for a demonstration.
STAND_INS = ("the transport of a message and whether it arrived", "every participant, the operator's key and the clock", "the watcher, who asks the writer")


def main(words):
    if len(words) != 1 or not Path(words[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    versions = evidence.versions()
    if changed := [f"{part}: {why}" for part, (_, why) in versions.items() if why and why.endswith("is changed here")]:
        print("Commit the parts first, or nobody can say which version ran.", *changed, sep="\n  ", file=sys.stderr)
        return 1
    for name, steps in STEPS.items():
        with place(("Birch", "Cedar", "Elm", "Fir", "Oak")) as trial:
            record = Record(trial)
            steps(record)
            rows = record.catch_up()
        kept = dict(steps=name, scenario=None, standIns=STAND_INS, tree=evidence.tree(), versions={part: found[0] for part, found in versions.items()}, sources=rows)
        (Path(words[0]) / f"{name}.json").write_text(json.dumps(kept, separators=(",", ":"), sort_keys=True) + "\n")
        print(f"{name}: {len(rows)} records")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
