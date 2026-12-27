"""Discardable CAM-01 repository and journal for campaign owners. No caller-selected checkout."""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from engine.python import itl_work as itl
from factory import ROOT
from factory.base import pairing
from factory.base.refs import key
from factory.rules import campaigns as rules
from . import campaigns

TEAMS = ("Ash", "Birch", "Cedar", "Elm", "Fir", "Oak", "Pine", "Rose", "Willow", "Yew")


def agent(name):
    return itl.agent("codex", "invented-" + name)


def member(journal, team, role):
    pairing.word(team, "team")
    seat = team + ("-W" if role == "worker" else "-R")
    return dict(seat=seat, role=role, team=team, workspace=seat, folder=key(str(journal.root / seat)),
                owner=rules.owner(agent(seat)), assignment=key(["assignment", seat, team, "previous"]))


def proposal(journal, teams=TEAMS[:3], *, campaign="atlas", parent="Q801"):
    return dict(campaign=campaign, parent=parent, edition=1, frozen=key(["edition", campaign, 1]),
                base=journal.base, manager=rules.owner(agent(campaign)),
                members=[member(journal, t, r) for t in teams for r in pairing.EDITORS])


def example(view):
    """Shared wire example for CAM-02 through CAM-07. The receipts below are invented, never authorizations."""
    team = view["retained"][0]
    scope = {k: view[k] for k in ("version", "campaign", "parent", "edition", "frozen", "manager", "generation")}
    scope["membership"] = view["head"]
    work = dict(scope, task=view["campaign"] + "/task/index", attempt=1, team=team,
                round=team + "-7", phase="links", base=view["base"])
    local = dict(work, kind="local-acceptance", revision="a" * 40, review=key("reviewed"), checks=key("checks"))
    superseded = dict(work, kind="superseded", revision=local["revision"], supersededBy="b" * 40)
    current = dict(local, revision=superseded["supersededBy"], review=key("reviewed-again"), checks=key("rechecked"))
    combined = dict(scope, kind="canonical-return", expectedBase=view["base"], revision="c" * 40,
                    included=[key(current)], submission="commit/" + key("combined"), review=key("combined-review"))
    return dict(queue=dict(work, item=key(work)), sender=dict(work, recipients=[
        m for m in view["members"] if m["team"] == team]), writer=[local, superseded, current, combined])


class Journal(pairing.ReservationJournal):
    """The only campaign backend. Every command uses a new process and the same private state."""
    def __init__(self):
        self._temp = tempfile.TemporaryDirectory(prefix="campaign-")
        top = Path(self._temp.name).resolve()
        root = self.root = top / "repository"
        root.mkdir()
        env = dict(PATH=os.environ["PATH"], HOME=str(top), TMPDIR=str(top), XDG_STATE_HOME=str(top / "state"),
                   ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1")

        def run(args, text, directory, timeout):
            result = subprocess.run(args, input=text, cwd=root, env=env, capture_output=True, timeout=timeout)
            return result.returncode, result.stdout, result.stderr.decode()

        def setup(*args, data=b""):
            return subprocess.run(args, input=data, cwd=root, env=env, capture_output=True, check=True, timeout=5).stdout

        setup("git", "init", "-q")
        setup("git", "fast-import", "--quiet", data=(
            b"commit refs/heads/start\ncommitter Trial <a@example.invalid> 1 +0000\ndata 5\nstart\n\ndone\n"))
        self.base = setup("git", "rev-parse", "refs/heads/start").decode().strip()
        kinds = root / ".itl/events"
        kinds.mkdir(parents=True)
        shutil.copy(Path(__file__).with_name("campaign-dispatch-events.toml"), kinds)
        for filename in ("pairs.toml", "pair-dispatch.toml"):
            shutil.copy(ROOT / ".itl/events" / filename, kinds)
        shutil.copy(Path(__file__).with_name("campaign-events.toml"), kinds)
        setup("itl", "work", "init")
        setup("itl", "work", "kinds", "update", "--by", "service:campaign-fixture")
        super().__init__(root, by=itl.service("campaign-fixture"), run=run, timeout=5)

    def seed(self, teams):
        """The previous ordinary rounds closed. Their session and workspace bindings persist."""
        changes = []
        for m in proposal(self, teams)["members"]:
            name, ref = m["seat"], m["assignment"]
            (self.root / name).mkdir()
            actor, closed = agent(name), key(["closed", ref])
            data = {k: m[k] for k in ("seat", "team", "workspace", "folder", "role")}
            session = pairing.session(actor)
            changes += [itl.record(ref, "PairAssigned", 1, "pairs/" + ref, dict(data, round="previous"),
                                   actor=actor, inputs=[]),
                        itl.put(pairing.active(name), ref, 0), itl.put("pairs/owner/" + name, session, 0),
                        itl.put(session, name, 0), itl.put("pairs/home/" + name, m["folder"], 0),
                        itl.put("pairs/workspace/" + name, name, 0),
                        itl.record(closed, "PairHandoff", 1, "pairs/" + closed,
                                   dict(member=ref, state="closed", phase="previous"), actor=actor, inputs=[ref]),
                        itl.put(pairing.active(name), None, 1)]
        self.apply(*changes)

    def protect(self, view, parts=rules.PROTECTIONS):
        """Stand-ins only. These markers are bound to the selected edition and manager generation."""
        names = [campaigns.protection(view, part) for part in parts]
        self.apply(*(itl.put(row["name"], campaigns.binding(view, view["control"]), row["generation"])
                     for row in pairing.values(self, *names)), expect=view["snapshot"])

    def offer(self, m, parent="Q899"):
        """Simulate the sender's issue transaction without a grant, message, signing or delivery."""
        owner = m["owner"]
        draft, batch, delivery = (key([owner, name]) for name in ("draft", "batch", "delivery"))
        actor = itl.service("invented-sender")
        checks = self.ordinary_checks(seat=m["seat"], team=m["team"], owner=owner, parent=parent)
        self.apply(*checks, itl.put("dispatch/standing/entry/" + parent, batch, 0),
                   itl.record(draft, "DispatchDraft", 1, draft, dict(document=draft, scope=draft, author=owner),
                              actor=actor, inputs=[]),
                   itl.record(batch, "DispatchApproval", 1, batch, dict(draft=draft, manifest=batch, proof=batch,
                              channel="rehearsal"), actor=actor, inputs=[draft]),
                   itl.issue(delivery, "DispatchDelivery", 1, "dispatch/" + delivery,
                             dict(batch=batch, owner=owner, manifest=batch, route="queue"), actor=actor, inputs=[batch]),
                   itl.answer(delivery, "pending", states=["recorded"]))
        return delivery


@contextmanager
def rehearsal(teams=TEAMS[:3]):
    journal = Journal()
    try:
        journal.seed(teams)
        yield journal
    finally:
        journal._temp.cleanup()
