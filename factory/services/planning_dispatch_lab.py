"""Disposable joint rehearsal. Invented dispatch, intake and campaign identities share one Work journal."""
from contextlib import contextmanager
import subprocess
import time
from unittest.mock import patch

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import LINE, key
from factory.rules.pair_dispatch import canonical, digest
from factory.rules.planning_selection import reference
from factory.services import campaign_fixture as campaigns, dispatch_approval, dispatch_blanket, dispatch_campaign_lab
from factory.services import dispatch_groups, dispatch_lab, dispatch_list, dispatch_permission, selection_fixture as selection
from factory.services.dispatch_clients import Programs
from factory.services.dispatch_delivery import Deliveries
from factory.services.dispatch_files import Vault
from factory.services.pair_dispatch import Dispatch
from factory.services.planning_dispatch import Gate

DEFECT = "esc-" + "a" * 32
RECORDS = (
    dict(kind="direct", team="Birch", round="Birch-label", scope="Check the label on the album cover."),
    dict(kind="agreed", team="Cedar", round="Cedar-date", scope="Correct the album date."),
    dict(kind="factory", team="Cedar", round="Cedar-order", scope="Check the existing sort order."),
)


class Simulated(Programs):
    def ready(self):
        return True

    def _run(self, *args, **kwargs):
        raise AssertionError("no client programs in this fixture")

    def directory(self, dispatch, name, actor):
        self.check(dispatch, name, actor)
        return [dict(name="Trial", sessionId=actor["id"])]

    def queue(self, dispatch, actor, notice):
        self.check(dispatch, notice.name, actor)
        return True


class Trial:
    def __init__(self, journal, signer, *, legacy, originals):
        self.journal, self.top = journal, journal.root.parent
        self.now = int(time.time())
        self.actors = dispatch_lab.fixtures(journal, dict(seats=[]), {})
        for team, reviewer in (("Birch", "claude"), ("Cedar", "agy")):
            for role, client in (("worker", "codex"), ("reviewer", reviewer)):
                name = team + ("-W" if role == "worker" else "-R")
                folder = journal.root / name
                folder.mkdir()
                actor = self.actors[name] = itl.agent(client, "invented-" + name)
                data = dict(seat=name, role=role, team=team, round="previous", workspace=name, folder=key(str(folder)))
                ref, owner = key(["assignment", name, team, "previous"]), pairing.session(actor)
                journal.apply(itl.record(ref, "PairAssigned", 1, "pairs/" + ref, data, actor=actor, inputs=[]),
                              itl.put(pairing.active(name), ref, 0), itl.put("pairs/owner/" + name, owner, 0),
                              itl.put(owner, name, 0), itl.put("pairs/home/" + name, data["folder"], 0),
                              itl.put("pairs/workspace/" + name, name, 0))
        self.advisor = self.actors[dispatch_lab.ADVISOR]
        self.signer = dispatch_lab.Lab(Dispatch(journal, Vault(self.top / "dispatch-private"),
                                      key(["joint", journal.base, str(self.top)]), signer[0], clock=lambda: self.now),
                                      self.top / "packet.json", self.actors, signer[1])
        self.d = self.signer.dispatch
        self.d.programs = Simulated(self.d.scope, self.d.verifier, frozenset(
            (seat, a["client"], a["id"]) for seat, a in self.actors.items()))
        self.desk = Deliveries(self.d)
        self.campaign = dispatch_campaign_lab.Trial(self.signer, self.now)
        claim = key(["campaign/atlas", 1, digest(selection.PARENT.encode()), "atlas", key("trial")])
        self.selection = selection.Trial(self.top, selection.consent, lambda: self.now, originals, False, [claim], joint=journal)
        if not legacy:
            self.enroll()

    def enroll(self):
        charter = dict(objective="Check the tree album.", work={
            "atlas/task/index": dict(phase="links", goal="Check the tree index.", areas=["leaves"])})
        self.gate = Gate(self.d, self.selection.verifier, RECORDS, {digest(selection.PARENT.encode()): charter})

    def file(self, data, name="packet.json"):
        path = self.top / name
        path.write_bytes(canonical(data))
        return path

    def packet(self, *handles, after=()):
        expiry = dispatch_permission.utc(self.now + 7200).replace(" ", "T", 1).replace(" UTC", "Z")
        return self.gate.packet(handles, expiry, after=after) if handles else dict(expires=expiry)

    def draft(self, packet):
        return self.d.draft(self.file(packet), dispatch_lab.ADVISOR, self.advisor)

    def group(self, *packets, **kwargs):
        windows = {n: i for i, n in enumerate(self.actors)}
        return dispatch_groups.submit(self.d, self.advisor,
                                      self.file(dict(messages=list(packets), windows=windows)), **kwargs)

    def release(self, ref):
        raw = canonical(self.d.review(ref, self.now + 7200))
        return self.d.release(raw, self.signer.sign(raw))

    def approve(self, number, *, chat=False):
        selector = f"{number}-all"
        _, _, raw = dispatch_groups.prepare(self.d, selector)
        if chat:
            raw, proof = dispatch_permission.endorse(self.d, raw, self.advisor["id"], f"group-{number}")
        else:
            proof = self.signer.sign(raw)
        return dispatch_groups.release(self.d, selector, raw, proof)

    def authorize(self, kind, book=None, **options):
        # Replace only the attended terminal with the existing throwaway dispatcher signer.
        with (patch.object(dispatch_approval, "foreground"), patch.object(dispatch_approval, "display"),
              patch.object(dispatch_approval, "sign", side_effect=lambda d, raw: self.signer.sign(raw))):
            if kind == "chat":
                return dispatch_permission.open_channel(self.d, 1, list(self.actors)[1:])
            if kind == "standing":
                return dispatch_list.authorize(self.d, book, 1)
            assert kind == "blanket"
            return dispatch_blanket.authorize(self.d, hours=1, requested=list(self.actors)[1:],
                                              number=book, **options)

    def close(self, *names):
        for name in names:
            m = pairing.member(self.journal, name)
            ref = key(["closed", m.id])
            self.journal.apply(itl.record(ref, "PairHandoff", 1, "pairs/" + ref,
                                         dict(member=m.id, state="closed", phase=m.data["round"]),
                                         actor=self.actors[name], inputs=[m.id]), m.guard,
                               itl.put(pairing.active(name), None, m.guard["check"]["generation"]))

    def accepted(self, name="factory/labels", team="Birch"):
        t = self.selection
        page = t.page(name)
        rid = t.operator.submit("e1 " + str(page))["receipts"][0]["receipt"]
        row, = t.desk.decide(rid, {name: dict(status="accepted", objective=name, reason="new", assignment=team)})
        ref = reference(row)
        t.desk.materialize(ref)
        return ref

    def list(self, *handles):
        path = self.file(dict(entries=[self.gate.entry(h) for h in handles]), "list.json")
        return dispatch_list.freeze(self.d, self.advisor, path)


@contextmanager
def rehearsal(*, legacy=False, originals=()):
    journal = campaigns.Journal(intake=True)
    try:
        top = journal.root.parent
        (top / "git").symlink_to(journal.root, target_is_directory=True)
        journal.seed(("Oak", "Pine"))
        defect = canonical(dict(id=DEFECT, classification="escape", symptom="wrong color", paths=["leaves.py"]))
        change = (f"commit {LINE}\ncommitter Trial <a@example.invalid> 2 +0000\ndata 6\nrecord\nfrom {journal.base}\n"
                  f"M 100644 inline llm-dlc/regressions/{DEFECT}.json\ndata {len(defect)}\n").encode()
        subprocess.run(["git", "fast-import", "--quiet"], env=journal.env, cwd=journal.root,
                       input=change + defect + b"\nM 100644 inline verification/findings.md\ndata 5\nNotes\n\ndone\n",
                       check=True, capture_output=True, timeout=5)
        with dispatch_lab.signer(journal.env, None) as signer:
            yield Trial(journal, signer, legacy=legacy, originals=originals)
    finally:
        journal._temp.cleanup()
