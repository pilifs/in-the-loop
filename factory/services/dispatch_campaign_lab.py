"""Only invented sessions in a disposable repository. No installed key, client or transport."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
import time

from factory.base.refs import key
from factory.rules import campaign_dispatch as rules
from factory.rules.pair_dispatch import canonical
from factory.rules.campaigns import DISPATCHER
from factory.services import campaign_fixture as lab, dispatch_lab
from factory.services.dispatch_files import Vault
from factory.services.dispatch_campaign import Permissions
from factory.services.pair_dispatch import Dispatch


@dataclass
class Trial:
    operator: dispatch_lab.Lab
    now: int

    @property
    def d(self):
        return self.operator.dispatch

    @property
    def advisor(self):
        return self.operator.actors[dispatch_lab.ADVISOR]

    def admit(self, campaign="atlas", parent="Q801", teams=lab.TEAMS[:2], *, specs=()):
        service = Permissions(self.d).campaigns
        proposal = lab.proposal(self.d.work, teams, campaign=campaign, parent=parent)
        if specs:
            from factory.rules.campaign_queue import commission
            from factory.services.campaign_queue import CampaignQueue
            required = {s["task"]: s["check"] for s in specs}
            proposal["frozen"] = commission(proposal, required)
        initial = service.admit(DISPATCHER, proposal)
        self.d.work.protect(service.inspect(campaign))
        service.change(DISPATCHER, campaign, initial, 1, "start", key(["trial", initial]))
        if specs:
            manager, queue = lab.agent(campaign), CampaignQueue(self.d.work)
            queue.change(manager, queue.inspect(campaign), "commission", key(required), required=required)
            queue.change(manager, queue.inspect(campaign), "plan", key(specs), specs=list(specs))
        return service.inspect(campaign)

    def assign(self, campaign, team, task, round, *, phase="links", attempt=1, source=None):
        """Fixture for CAM-04. Open once against the membership head before drafting any message."""
        service = Permissions(self.d).campaigns
        view = service.inspect(campaign)
        work = dict(rules.scope(view), membership=view["head"], task=task, attempt=attempt,
                    team=team, round=round, phase=phase, base=view["base"])
        item = key(work)
        queue = dict(work, item=item)
        rules.ticket(view, queue)
        evidence = self.d.vault.save(canonical(dict(queue=queue, source=source)))
        service.change(DISPATCHER, campaign, view["head"], view["generation"], "open", evidence, item=item, team=team)
        return item

    def proposal(self, campaign="atlas", *, hours=4, limits=None):
        tasks = {campaign + "/task/index": dict(phase="links", goal="Check the tree index.", areas=["leaves"])}
        return Permissions(self.d).prepare(campaign, "Check the tree album.", tasks,
                                           until=self.now+hours*3600, limits=limits)

    def sign(self, raw):
        return Permissions(self.d).commit(raw, self.operator.sign(raw))

    def revoke(self, campaign, ref):
        return self.sign(Permissions(self.d).cancellation(campaign, ref))


@contextmanager
def rehearsal(teams=lab.TEAMS[:5]):
    with lab.rehearsal(teams) as work:
        top = work.root.parent
        # The ordinary rehearsal reader locates the fixture Git repository
        # beside its vault under this name. Both use the same disposable Git.
        (top / "git").symlink_to(work.root, target_is_directory=True)
        env = dict(PATH=os.environ["PATH"], HOME=str(top), TMPDIR=str(top), XDG_STATE_HOME=str(top / "state"),
                   ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")
        actors = dispatch_lab.fixtures(work, dict(seats=[]), {})
        with dispatch_lab.signer(env, None) as (verifier, child):
            d = Dispatch(work, Vault(top / "vault"), key(["campaign-trial", str(work.root)]), verifier)
            trial = Trial(dispatch_lab.Lab(d, top / "packet.json", actors, child), int(time.time()))
            d.clock = lambda: trial.now
            work.messages = d.vault
            yield trial


def _spec(campaign, name):
    return dict(task=f"{campaign}/task/{name}", check=key(["check", name]), content=key(["input", name]),
                priority=1, needs=[], canonical=[], shares=[name])


def _queued(trial, campaign, team, task, round_name, *, source=None):
    from factory.services.campaign_queue import CampaignQueue
    manager, queue = lab.agent(campaign), CampaignQueue(trial.d.work)
    if source:
        queue.change(manager, queue.inspect(campaign), "discover", source, source=campaign+"/task/index",
                     scope="within", specs=[_spec(campaign, task.split("/")[-1])])
    queue.change(manager, queue.inspect(campaign), "assign", key([task, round_name]),
                 team=team, round=round_name, phase="links")
    return queue.inspect(campaign)["tasks"][task]["held"]["work"]["item"]


def comparison(*, use_queue=False):
    """Exercise a stopped seat, its active partner, a second campaign and ordinary delivery together."""
    from factory.services.dispatch_campaign import CampaignDispatch
    from factory.services.dispatch_delivery import Deliveries
    from factory.services.dispatch_campaign_evidence import WRITER
    from factory.rules.pair_dispatch import require

    with rehearsal() as x:
        x.admit(specs=[_spec("atlas", "index")] if use_queue else ())
        x.admit("orchard", "Q802", lab.TEAMS[2:4], specs=[_spec("orchard", "index")] if use_queue else ())
        def assign(*args, **fields):
            return _queued(x, *args, **fields) if use_queue else x.assign(*args, **fields)

        manager, other = lab.agent("atlas"), lab.agent("orchard")
        desk = CampaignDispatch(x.d)
        grants = {name:x.sign(x.proposal(name)) for name in ("atlas", "orchard")}
        a, b = grants["atlas"], grants["orchard"]
        origin = assign("atlas", "Ash", "atlas/task/index", "Ash-7")
        neighbor = assign("orchard", "Elm", "orchard/task/index", "Elm-3")

        def send(actor, grant, kind, **args):
            raw = desk.draft(actor, grant, kind, **args)
            return desk.issue(actor, raw)

        def receive(actor, row, recipient):
            ref = row["delivery"]
            require(desk.offer(actor, ref) == ref, "expected one new notice")
            desk.outcome(actor, ref, "accepted")
            text = desk.read(recipient, ref)
            require(desk.ack(recipient, ref), "expected one acknowledgment")
            return text

        def pair(batch, actor):
            for row in desk.status(batch):
                if not row["closed"]:
                    receive(actor, row, lab.agent(row["name"]))

        first = send(manager, a, "start", item=origin)
        worker, stopped = desk.status(first)
        receive(manager, worker, lab.agent("Ash-W"))
        pending = stopped["delivery"]
        require(desk.offer(manager, pending) == pending, "missing offer")
        desk.outcome(manager, pending, "unknown")
        parent = send(manager, a, "exception", item=origin, reason="decision")
        receive(manager, desk.status(parent)[0], x.advisor)

        # No polling or wake in the stopped conversation. Neither neighbor waits for it.
        second = send(other, b, "start", item=neighbor)
        pair(second, other)
        x.operator.packet.write_bytes(canonical(dict(message="Check leaves.", everybody="Read the note.",
            seats=["Fir-W"], sections=[dict(members=["Fir-W"], text="Which color?")])))
        draft = x.d.draft(x.operator.packet, dispatch_lab.ADVISOR, x.advisor)
        raw = canonical(x.d.review(draft, x.now + 600))
        regular = x.d.release(raw, x.operator.sign(raw))
        ordinary = Deliveries(x.d)
        oid = ordinary.status(regular)[0]["delivery"]
        user = lab.agent("Fir-W")
        require("Which color?" in ordinary.read(oid, user), "ordinary text changed")
        ordinary.read(oid, user, acknowledge=True)

        # Recreate the manager after an interruption. Resolve the uncertain side only.
        desk = CampaignDispatch(x.d)
        require(desk.status(first)[0]["state"] == "completed" and desk.status(first)[1]["state"] == "unknown",
                "partial delivery missing")
        require(desk.withdraw(manager, pending) == "withdrawn", "cannot reconcile")
        new = desk.retry(manager, pending, a)
        require(new != pending and desk.status(first)[1]["delivery"] == new, "replacement missing")
        receive(manager, desk.status(first)[1], lab.agent("Ash-R"))
        question = send(manager, a, "question", item=origin, seat="Ash-R", question="Which tree?")
        receive(manager, desk.status(question)[0], lab.agent("Ash-R"))

        def evidence(kind, actor, **fields):
            return desk.evidence.supply("atlas", origin, kind, actor, **fields)
        finding = evidence("finding", lab.agent("Ash-W"), area="leaves", issue="mismatch")
        follow = assign("atlas", "Birch", "atlas/task/leaf", "Birch-4", source=finding)
        pair(send(manager, a, "follow-up", item=follow), manager)
        handoff = evidence("handoff", lab.agent("Ash-W"), revision="a"*40)
        review = evidence("review", lab.agent("Ash-R"), handoff=handoff, positive=True)
        close = send(manager, a, "close", item=origin, after=dict(local=review))
        receipt = evidence("local-acceptance", WRITER, review=review, checks=key("checks"))
        evidence("closed", lab.agent("Ash-R"), review=review)
        require(desk.status(close)[1]["closed"], "missing independent close")
        pair(close, manager)
        x.revoke("orchard", b)
        summary = send(manager, a, "summary")
        receive(manager, desk.status(summary)[0], x.advisor)
        counts = {n: len(desk._usage(g)) for n, g in grants.items()}
        require(counts == {"atlas": 6, "orchard": 1}, "unexpected campaign message count")
        return dict(starts=[first, second], ordinary=regular, recovered=new, finding=finding,
                    receipt=receipt, question=question, close=close, exception=parent, summary=summary,
                    counts=counts)
