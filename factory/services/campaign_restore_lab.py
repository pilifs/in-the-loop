"""A small, invented Work history. No external checkout, message, grant or live campaign."""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.places import scratch
from factory.base.refs import LINE, encoded, key
from factory.landing.campaign_line import ref
from factory.rules import campaign_queue as queue, campaign_integration as integration, campaigns
from factory.services import campaign_fixture as lab, campaign_queue as entries, pairs
from factory.services.campaign_integration import Integration, KIND
from factory.services.campaigns import PREFIX, _commission
from factory.services.session_journal import _environment

NAME = "atlas"
MANAGER = lab.agent(NAME)
DESK = campaigns.DISPATCHER
CARD, COVER = (queue.task_id(NAME, part) for part in ("card", "cover"))


def _commits(work):
    """Only start is canonical. Neither the rejected child nor the failed merge reaches the head."""
    def git(*words, data=b""):
        return subprocess.run(["git", *words], input=data, env=work.env, cwd=work.root,
                              capture_output=True, check=True, timeout=5).stdout.decode().strip()

    lines = []
    # Two independent worker changes and their exact two-parent trials.
    for number, (label, parent, other, path, text) in enumerate([
        ("rejected", work.base, None, "card", "old"),
        ("revised", work.base, None, "card", "new"),
        ("accepted", work.base, ":2", "card", "new"),
        ("cover", ":3", None, "cover", "wrong"),
        ("failed", ":3", ":4", "cover", "wrong"),
    ], 1):
        lines += ["commit refs/heads/example", f"mark :{number}", "committer Lab <lab@example.invalid> 2 +0000",
                  f"data {len(label)}", label, "from " + parent]
        if other:
            lines.append("merge " + other)
        lines += ["M 100644 inline " + path, f"data {len(text)}", text, ""]
    marks = work.root.parent / "marks"
    git("fast-import", "--quiet", "--export-marks=" + str(marks),
        data=("\n".join(lines + ["reset refs/heads/example", "", "done", ""])).encode())
    commits = [line.split()[1] for line in sorted(marks.read_text().splitlines())]
    return commits


class _History:
    """Stage synthetic decisions as one Work transaction, using the CAM-04 reducer and CAM-05 documents."""
    def __init__(self, work):
        self.work = work
        self.integration = Integration(work, NAME)
        self.notes = pairs.Notes(work.root / ".git")
        self.changes, self.tips, self.members, self.accepted = [], {}, [], {}
        self.control = dict(paused=False, stopped=False, journalGeneration=0, dispatchGeneration=0)
        self.n = work.ask({"status": {}})["seq"]
        self.branch = self.previous = None

    def add(self, change):
        self.changes.append(change)
        if event := change.get("record"):
            self.n += 1
            if event["kind"] in ("CampaignAdmitted", "CampaignDecision"):
                self.members.append(dict(event["data"], id=event["id"], actor=event["actor"]))
                self.view = entries._cuts(dict(history=self.members))[event["id"]]
            return event["id"]
        if row := change.get("put"):
            self.tips[row["name"]] = (row["value"], row["expect"] + 1)

    def record(self, item, actor, kind, data, inputs, identity):
        self.add(itl.record(identity, kind, 1, item, data, actor=actor, inputs=inputs))
        self.add(itl.put(item, identity, self.tips.get(item, (None, 0))[1]))
        return identity

    def membership(self, **fields):
        kind = "CampaignAdmitted" if not self.members else "CampaignDecision"
        if self.members:
            fields.update(campaign=NAME, generation=1, previous=self.view["head"])
            inputs = [fields["previous"]]
        else:
            inputs = sorted(m["assignment"] for m in fields["members"])
        return self.record(PREFIX + NAME, DESK, kind, fields, inputs, campaigns.event_id(DESK, kind, fields))

    def move(self, action, head, evidence, **fields):
        prior = self.branch or self.view["head"]
        data = dict(fields, campaign=NAME, previous=prior, membership=self.view["head"], generation=1,
                    action=action, head=head, evidence=evidence)
        self.branch = self.record(PREFIX + NAME + "/branch", MANAGER, "CampaignBranch", data, [prior],
                                  campaigns.event_id(MANAGER, "CampaignBranch", data))

    def change(self, action, reason=None, **fields):
        actor = entries.OBSERVER if action in queue.FIXTURE else MANAGER
        data = dict(fields, action=action, reason=reason or key([action, fields]), campaign=NAME,
                    membership=self.view["head"], generation=1)
        if self.previous:
            data["previous"] = self.previous
        self.q, changes, linked = entries._apply(self.q, self.view, actor, data)
        for change in changes:
            self.add(change)
        self.previous = self.record(entries.QUEUE + NAME, actor, entries.KIND, data,
                                    entries._inputs(data, linked), entries._identity(actor, data))

    def evidence(self, actor, action, **doc):
        pointer = self.integration.pointer
        inputs = [self.view["head"], self.branch]
        if pointer in self.tips:
            inputs.append(self.tips[pointer][0])
        body = encoded(dict(doc, control=self.control)).encode()
        data = dict(campaign=NAME, membership=self.view["head"], branch=self.branch, action=action,
                    document=self.integration.vault.save(body))
        return self.record(pointer, actor, KIND, data, sorted(inputs), key([KIND, actor, data, sorted(inputs)]))

    def assign(self, team, task):
        self.change("assign", team=team, phase="proof", round=team + "-one")
        self.ticket = self.q["tasks"][task]["held"]["work"]
        self.assigned = {}
        for member in self.view["members"]:
            if member["team"] == team:
                seat, actor = member["seat"], lab.agent(member["seat"])
                data = {k: member[k] for k in ("seat", "role", "team", "workspace", "folder")}
                data["round"] = self.ticket["round"]
                who = key([actor, data])
                self.add(itl.record(who, "PairAssigned", 1, "pairs/" + who, data, actor=actor, inputs=[]))
                self.add(itl.put(pairing.active(seat), who, 2))
                fact = dict(campaign=NAME, member=who, seat=seat, team=team, round=data["round"],
                            branch=self.branch, generation=1, base=self.ticket["base"])
                self.add(itl.record(key(["campaign-round", who]), "CampaignRound", 1, "campaign-round/" + who,
                                    fact, actor=actor, inputs=[who, self.branch]))
                self.assigned[member["role"]] = (actor, who)
        for status in ("sent", "received", "active", "in-review"):
            self.change("delivery" if status in ("sent", "received") else "activity",
                        task=task, item=self.ticket["item"], status=status)

    def review(self, revision, positive):
        reports, ticket = {}, self.ticket
        for role, state in (("worker", "handoff"), ("reviewer", "reviewed")):
            actor, who = self.assigned[role]
            path = self.work.root.parent / "note"
            path.write_text(f"Invented {state} for {revision}\n")
            data = dict(member=who, phase=ticket["phase"], base=ticket["base"], revision=revision,
                        state=state, **self.notes.keep(path, "report"))
            identity = key([actor, data])
            self.add(itl.record(identity, "PairHandoff", 1, "pairs/" + identity, data, actor=actor, inputs=[who]))
            reports[role] = dict(member=who, report=identity, owner=campaigns.owner(actor), state=state,
                                 phase=ticket["phase"], base=ticket["base"], revision=revision, seq=self.n,
                                 team=ticket["team"], round=ticket["round"], generation=1)
        task = queue.inspect(self.q, self.view)["tasks"][ticket["task"]]
        report = integration.contribution(self.view, task, reports)
        return self.evidence(self.assigned["reviewer"][0], "review", **report, item=ticket["item"], positive=positive)

    def trial(self, source, candidate, passed):
        review = self.review(source, True)
        ticket = self.ticket
        task = ticket["task"]
        before = self.q["branch"]
        result = "passed" if passed else "failed"
        checks = dict(revision=candidate, named={**dict.fromkeys(self.accepted, "passed"), task: result,
                                                "whole": "passed"}, result=result)
        doc = dict(before=before, line=self.work.base, source=source, candidate=candidate, operation="child",
                   review=review, members=dict(self.accepted), freeze=None, queue=self.previous,
                   individual=dict(revision=source, result="passed", named={task: "passed", "whole": "passed"}),
                   checks=checks, result=result, affected=[] if passed else [task])
        trial = self.evidence(MANAGER, "trial", **doc)
        if not passed:
            self.change("correction", key(doc), task=task, item=ticket["item"])
            return trial
        local = dict({k: v for k, v in ticket.items() if k != "item"}, kind="local-acceptance",
                     revision=source, review=review, checks=key(checks))
        self.accepted[task] = local
        self.evidence(MANAGER, "advance", trial=trial, before=before, after=candidate, accepted=local,
                      members=self.view["members"], local=local, receipt=key(local), checks=checks)
        self.move("advance", candidate, key(local), revision=source)
        self.change("review", trial, task=task, item=ticket["item"], revision=source, review=review,
                    checks=key(checks), criteria=key(self.q["tasks"][task]["criteria"]))
        self.change("branch", trial, tip=candidate, included=[key(local)])
        self.change("accept", trial, task=task, item=ticket["item"])
        return trial


def _seed(work):
    rejected, child, head, cover, failed = _commits(work)
    h = _History(work)
    proposal = lab.proposal(work, ("Ash", "Birch"))
    required = {task: key(["check", task]) for task in (CARD, COVER)}
    proposal["frozen"] = queue.commission(proposal, required)
    h.membership(**proposal)
    for claim in sorted(campaigns.resources(h.view) | _commission(proposal)):
        h.add(itl.put(claim, NAME, 0))
    h.move("open", work.base, key("open"), workspace="integration", folder=key("integration"))
    h.membership(action="start", evidence=key("start"))
    h.q = queue.empty(h.view)
    h.change("commission", required=required)
    h.change("plan", specs=[dict(task=t, check=required[t], content=key(t), priority=i,
                                 needs=[], canonical=[], shares=[]) for i, t in enumerate(required, 1)])
    h.evidence(DESK, "start", reviewer=campaigns.owner(lab.agent("judge")),
               checks=dict(revision=work.base, named=dict(whole="passed"), result="passed"))
    h.assign("Ash", CARD)
    rejected_review = h.review(rejected, False)
    h.move("keep", work.base, rejected_review, revision=rejected)
    lost = h.trial(child, head, True)
    h.assign("Birch", COVER)
    h.trial(cover, failed, False)
    h.membership(action="hold", item=key("held"), evidence=key("hold"))
    work.apply(*h.changes)
    seats = encoded(dict(campaign=NAME, since=None, released={},
                         workspaces={m["workspace"]: m["folder"] for m in proposal["members"]})).encode()
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], input=seats, env=work.env,
                          cwd=work.root, capture_output=True, check=True, timeout=5).stdout.decode().strip()
    refs = {LINE: work.base, ref(NAME): head, ref(NAME, "seats"): blob}
    for group, revisions in (("pins", [head, rejected]), ("trials", [child, head, cover, failed])):
        refs.update({ref(NAME, group + "/" + r): r for r in revisions})
    batch = "".join(f"create {k} {v}\n" for k, v in refs.items())
    subprocess.run(["git", "update-ref", "--stdin"], input=batch.encode(), env=work.env, cwd=work.root,
                   capture_output=True, check=True, timeout=5)
    # Independent outbox observation. No live session, key or command exists.
    (work.root.parent / "pending.json").write_text(encoded(dict(advances=[lost], edits=["Birch-W"])))
    (work.homes / "Birch-W" / "unfinished").write_text("uncommitted, excluded\n")


@contextmanager
def source():
    # Resolve installed tools before replacing HOME. Run only in a single-process lab.
    tools = [shutil.which(name) for name in ("itl", "jj")]
    campaigns.require(all(tools), "the rehearsal needs the existing ITL and jj clients")
    paths = [str(Path(tool).parent) for tool in tools]
    with scratch("campaign-source-") as folder:
        env = _environment(Path(folder))
        env["PATH"] = os.pathsep.join(paths + [os.defpath])
        before, cached = dict(os.environ), tempfile.tempdir
        try:
            os.environ.clear()
            os.environ.update(env)
            # Python caches this independently of TMPDIR, even across workshops.
            tempfile.tempdir = folder
            with lab.workshop() as work:
                _seed(work)
                yield work
        finally:
            tempfile.tempdir = cached
            os.environ.clear()
            os.environ.update(before)


def rehearse():
    """Only the sealed bytes and separately retained digest cross the lifetime of the workshop."""
    from factory.services import campaign_restore as cold

    with scratch("campaign-copy-") as folder:
        path = Path(folder) / "campaign.json"
        with source() as work:
            origin = work.root.parent
            backup = cold.capture(work, NAME)
            pin = backup.pin
            path.write_bytes(backup.data)
            del backup
        campaigns.require(not origin.exists(), "source workshop survived")
        with cold.restore(path.read_bytes(), pin) as (top, view, size):
            installed = cold.decode((top / "journal.json").read_bytes())
            return dict(events=installed["seq"], privateRefs=len(cold._refs(top / "repository", NAME)),
                        evidenceFiles=len(list((top / "evidence").iterdir())),
                        objects=len(cold._git(top / "repository", "cat-file", "--batch-all-objects",
                                             "--batch-check=%(objectname)").splitlines()),
                        holds=len(view["membership"]["holds"]), editsExcluded=view["editsOutsideBackup"],
                        referenceOnly=len(view["referenceOnly"]), paused=view["paused"], eligible=view["eligible"],
                        effects=[effect["state"] for effect in view["effects"].values()],
                        copyBytes=path.stat().st_size, restoredBytes=size,
                        peakFileBytes=path.stat().st_size + size)


if __name__ == "__main__":
    print(encoded(rehearse()))
