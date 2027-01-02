"""Discardable repository, workspaces and journal for campaign owners. No caller-selected checkout."""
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
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_branches, campaigns as rules
from factory.services import campaign_workspaces, campaigns, pair_moves

TEAMS = ("Ash", "Birch", "Cedar", "Elm", "Fir", "Oak", "Pine", "Rose", "Willow", "Yew")


def agent(name):
    return itl.agent("codex", "invented-" + name)


def member(journal, team, role):
    pairing.word(team, "team")
    seat = team + ("-W" if role == "worker" else "-R")
    return dict(seat=seat, role=role, team=team, workspace=seat, folder=key(str(getattr(journal, "homes", journal.root) / seat)),
                owner=rules.owner(agent(seat)), assignment=key(["assignment", seat, team, "previous"]))


def proposal(journal, teams=TEAMS[:3], *, campaign="atlas", parent="Q801"):
    return dict(campaign=campaign, parent=parent, edition=1, frozen=key(["edition", campaign, 1]),
                base=journal.base, manager=rules.owner(agent(campaign)),
                members=[member(journal, t, r) for t in teams for r in pairing.EDITORS])


def accepted(view, branch, round_, revision, *, attempt=1):
    """An invented local acceptance of one contribution, in the shape that CAM-05 is to write. ROUND_ is a recorded campaign round."""
    scope = {k: view[k] for k in campaign_branches.SCOPE}
    return dict(scope, membership=view["head"], task=view["campaign"] + "/task/" + round_["team"], attempt=attempt, team=round_["team"],
                round=round_["round"], phase="links", base=round_["base"], kind="local-acceptance", revision=revision,
                review=key(["reviewed", revision]), checks=key(["checks", revision]))


def rebased(view, branch, mainline, revision):
    """An invented acceptance of a merge that brings a newer mainline base into the branch."""
    scope = {k: view[k] for k in campaign_branches.SCOPE}
    return dict(scope, membership=view["head"], kind="mainline-acceptance", expectedHead=branch["head"], mainline=mainline, revision=revision,
                review=key(["reviewed", revision]), checks=key(["checks", revision]))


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
    """The only campaign backend. Every command uses a new process and the same private state. With WORKSPACES the
    repository is also jj's, and each participant gets a real workspace beside it."""
    def __init__(self, workspaces=False, *, intake=False):
        self._temp = tempfile.TemporaryDirectory(prefix="campaign-")
        top = Path(self._temp.name).resolve()
        root = self.root = self.homes = top / "repository"
        root.mkdir()
        self.real = workspaces
        self._enrolled = False
        self._intake = None
        self.messages = None  # The dispatcher's private store. Without it nobody can say what an earlier message asked for.
        self.campaign_dispatch = None
        env = dict(PATH=os.environ["PATH"], HOME=str(top), TMPDIR=str(top), XDG_STATE_HOME=str(top / "state"),
                   XDG_CACHE_HOME=str(top / "cache"), XDG_DATA_HOME=str(top / "data"), XDG_CONFIG_HOME=str(top / "config"),
                   ITL_ORIGINALS_HOME=str(top / "archive"), ITL_ORIGINALS_CACHE=str(top / "list-cache"),
                   ITL_ORIGINALS_STORE=f"dir:{top / 'store'}", ITL_TRANSFERS_HOME=str(top / "transfers"),
                   LLM_TRACES_CDN=f"dir:{top / 'cdn'}", ITL_ORIGINALS_UPLOAD="manual",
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
        if workspaces:
            self.homes = top / "homes"
            self.homes.mkdir()
            (top / "jj.toml").write_text('[user]\nname = "Trial"\nemail = "a@example.invalid"\n')
            env["JJ_CONFIG"] = str(top / "jj.toml")
            setup("jj", "git", "init", "--colocate")
            setup("jj", "new", "start")
        self.env = env
        kinds = root / ".itl/events"
        kinds.mkdir(parents=True)
        shutil.copy(Path(__file__).with_name("campaign-dispatch-events.toml"), kinds)
        for filename in ("pairs.toml", "pair-dispatch.toml"):
            shutil.copy(ROOT / ".itl/events" / filename, kinds)
        for declaration in ("campaign-events.toml", "campaign-queue-events.toml", "campaign-integration-events.toml"):
            shutil.copy(Path(__file__).with_name(declaration), kinds)
        if intake:
            shutil.copy(ROOT / "build/orchestration/pairs/selection-events.toml", kinds)
        setup("itl", "work", "init")
        setup("itl", "work", "kinds", "update", "--by", "service:campaign-fixture")
        super().__init__(root, by=itl.service("campaign-fixture"), run=run, timeout=5)

    @property
    def intake_gate(self):
        if self._enrolled and not self._intake:
            raise Problem("missing the enrolled intake reader")
        return self._intake

    def enroll(self, reader):
        if self._enrolled or reader.work is not self:
            raise Problem("wrong or repeated intake enrollment")
        self._enrolled, self._intake = True, reader

    def bind_dispatch(self, dispatch):
        """The workshop supplies the verifier, vault and clock. No journal record can choose them."""
        rules.require(dispatch.work is self and dispatch.verifier.rehearsal and dispatch.programs is None,
                      "expected the workshop dispatcher")
        prior = getattr(self, "campaign_dispatch", None)
        rules.require(prior is None or prior is dispatch, "different workshop dispatcher")
        self.campaign_dispatch = dispatch

    def seed(self, teams):
        """The previous ordinary rounds closed. Their session and workspace bindings persist."""
        changes = []
        for m in proposal(self, teams)["members"]:
            name, ref = m["seat"], m["assignment"]
            if self.real:
                pair_moves.jj(self.root, "workspace", "add", "--name", name, "-r", self.base, str(self.homes / name), snapshot=True)
            else:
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

    def place(self, name):
        """Where a workspace of this name belongs, and nowhere else. Without real workspaces there is no such place."""
        if not self.real:
            raise Problem("this rehearsal has no workspaces")
        return self.homes / pairing.word(name, "workspace")

    def home(self, root, seat, assignment=None):
        return campaign_workspaces.home(self, root, seat, assignment)

    def campaign_round(self, root, actor, campaign, data):
        return campaign_workspaces.Round(self, root, actor, campaign, data)

    def campaign_workspaces(self):
        return campaign_workspaces.kept(self)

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
def isolated(journal):
    """The workspace tools read the caller's environment. For this test they see only the disposable one."""
    before = dict(os.environ)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        os.environ.pop(name, None)
    os.environ.update({k: v for k, v in journal.env.items() if k != "PATH"})
    try:
        yield journal
    finally:
        os.environ.clear()
        os.environ.update(before)


@contextmanager
def workshop(teams=TEAMS[:2], *, checks=None):
    """CAM-03's setting. The canonical line is the parent of the default workspace, as in any repository without a writer."""
    journal = Journal(workspaces=True)
    # Only the fixture supplies named check implementations. Never load
    # programs, scripts or configuration from a contribution.
    from types import MappingProxyType
    journal.checks = MappingProxyType(dict(checks or {}))
    try:
        with isolated(journal):
            journal.seed(teams)
            yield journal
    finally:
        journal._temp.cleanup()


def canonical(journal):
    """A writer for the disposable repository, with the real admission checks and an empty redaction policy. Its line replaces
    the parent of the default workspace. Returns the authority and what its checks need."""
    from types import SimpleNamespace
    from factory.landing.commit_writer import Authority
    from factory.older import sync
    from redactor import Redactor

    if not journal.real:
        raise Problem("this rehearsal has no workspaces")
    top, root = journal.root.parent, journal.root

    def jj(*args):
        return subprocess.run(["jj", *args], cwd=root, env=journal.env, capture_output=True, text=True, timeout=5)

    def redactor(at=None):
        return Redactor(((), ""), {}, ("00", frozenset(), frozenset()))

    authority = Authority(root)
    authority.initialize(journal.base, "campaign-fixture")
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
    state = SimpleNamespace(STATE=top / "sync-state", REDACTION_POLICY=sync.REDACTION_POLICY, full_audit=sync.full_audit,
                            finding_id=lambda kind, value: key(["finding", kind, value]), Redactor=redactor)
    repo = SimpleNamespace(REPO=root, jj=jj, trace_owned=sync.trace_owned, session_trailers=sync.session_trailers)
    return authority, SimpleNamespace(repo=repo, state=state, traces=SimpleNamespace(seal_run_records=lambda *a, **k: None),
                                      decisions=SimpleNamespace(decision_problems=lambda revision: []))


@contextmanager
def rehearsal(teams=TEAMS[:3]):
    journal = Journal()
    try:
        journal.seed(teams)
        yield journal
    finally:
        journal._temp.cleanup()
