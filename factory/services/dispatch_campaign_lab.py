"""Only invented sessions in a disposable repository. No installed key, client or transport."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
import time

from factory.base.refs import key
from factory.rules import campaign_dispatch as rules
from factory.rules.pair_dispatch import canonical
from factory.rules.campaigns import DISPATCHER
from . import campaign_fixture as lab, dispatch_lab
from .dispatch_files import Vault
from .dispatch_campaign import Permissions
from .pair_dispatch import Dispatch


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

    def admit(self, campaign="atlas", parent="Q801", teams=lab.TEAMS[:2]):
        service = Permissions(self.d).campaigns
        initial = service.admit(DISPATCHER, lab.proposal(self.d.work, teams, campaign=campaign, parent=parent))
        self.d.work.protect(service.inspect(campaign))
        service.change(DISPATCHER, campaign, initial, 1, "start", key(["trial", initial]))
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
        env = dict(PATH=os.environ["PATH"], HOME=str(top), TMPDIR=str(top), XDG_STATE_HOME=str(top / "state"),
                   ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")
        actors = dispatch_lab.fixtures(work, dict(seats=[]), {})
        with dispatch_lab.signer(env, None) as (verifier, child):
            d = Dispatch(work, Vault(top / "vault"), key(["campaign-trial", str(work.root)]), verifier)
            trial = Trial(dispatch_lab.Lab(d, top / "packet.json", actors, child), int(time.time()))
            d.clock = lambda: trial.now
            yield trial
