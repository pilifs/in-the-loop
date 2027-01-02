"""CAM-03. One private head per campaign and the workspaces around it, in a disposable journal and repository only.

The journal decides where the head is. A private Git ref pins it, outside everything that a checkpoint or promotion sends.
Where the two disagree every reader stops. Nothing here falls back to the canonical line, merges or judges a contribution."""
from __future__ import annotations

import os
import subprocess

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import full_sha, key
from factory.landing import landing
from factory.landing.campaign_line import ref
from factory.rules import campaign_branches as rules
from factory.rules.campaigns import DISPATCHER, PROTECTIONS, event_id, owner, require
from factory.services import campaigns, pair_moves

def git(root, *args):
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    return subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True)


def jj(root, *args):
    return pair_moves.jj(root, *args, snapshot=False)


class Branches:
    """Use the decision you last saw as `previous`. Repeating a call that got through returns its first receipt."""
    def __init__(self, journal):
        self.campaigns = campaigns.Campaigns(journal)
        self.work, self.root = journal, journal.root

    # What is recorded

    def _pointer(self, campaign):
        return campaigns.PREFIX + campaign + "/branch"

    def _fold(self, campaign):
        first = next(iter(self.work.events(item=campaigns.PREFIX + campaign, limit=1)), None)
        require(first and first["event"]["kind"] == "CampaignAdmitted", "unknown campaign")
        branch, history, last = None, [], first["event"]["id"]
        for row in self.work.events(item=self._pointer(campaign)):
            event = row["event"]
            data = event["data"]
            require(event["kind"] == "CampaignBranch" and event["inputs"] == [last] and data["campaign"] == campaign
                    and data["previous"] == last and event["id"] == event_id(event["actor"], event["kind"], data), "forked branch history")
            branch, last = rules.step(branch, data), event["id"]
            history.append(dict(data, id=last, actor=event["actor"]))
        require(self.work.value(self._pointer(campaign)) == (last if history else None, len(history)), "branch history changed")
        return branch, last, history

    def _ref(self, campaign, name="head"):
        """The commit that a private ref names itself. One that points to another ref pins nothing, that one can move."""
        found = git(self.root, "for-each-ref", "--format=%(refname) %(objecttype) %(objectname) %(symref)", ref(campaign, name))
        said = found.stdout.split()  # Git also lists what lies below this name.
        require(found.returncode == 0 and (not said or len(said) == 3 and said[:2] == [ref(campaign, name), "commit"]),
                "a private ref of the campaign is unreadable, a link or a folder")
        return said[2] if said else None

    def inspect(self, campaign, *, changed=False):
        """The membership, the recorded branch and whether Git agrees with it."""
        view = self.campaigns.inspect(campaign, changed=changed)
        branch, last, history = self._fold(campaign)
        require(branch, "the campaign has no branch yet")
        return dict(view, branch=dict(branch, decision=last, history=history, pinned=self._ref(campaign) == branch["head"]))

    def head(self, campaign):
        """The accepted private head, or a refusal."""
        branch, _, _ = self._fold(campaign)
        require(branch, "the campaign has no branch yet")
        require(self._ref(campaign) == branch["head"], "the private branch differs from its record, the manager reconciles it first")
        return branch["head"]

    def holds(self, campaign, revision):
        """Whether the branch or a recorded pin keeps this revision, whatever happens to a workspace."""
        head = self.head(campaign)
        branch, _, _ = self._fold(campaign)
        pins = [r for r in branch["kept"] if self._ref(campaign, "pins/" + r) == r]
        return any(landing.is_ancestor(self.root, revision, held) for held in (head, *pins))

    # What the manager decides

    def open(self, actor, campaign, name, evidence):
        """The branch at the commissioned revision and an integration workspace of this name, where the journal puts it."""
        place = self.work.place(name)
        folder = key(str(place))

        def claims(view, branch):
            pair_moves.available(self.root, name)
            require(name not in pair_moves.run_common.workspaces(self.root) and not os.path.lexists(place), "the integration workspace exists already")
            taken = (pairing.reservation("workspace", name), pairing.reservation("folder", folder), "pairs/workspace/" + name)
            rows = pairing.values(self.work, *taken)
            require(all(row["value"] is None for row in rows), "the integration workspace belongs to somebody")
            return {}, [itl.put(r["name"], campaign, r["generation"]) for r in rows[:2]]

        view = self.campaigns.inspect(campaign)
        decision = self._write(actor, campaign, view["history"][0]["id"], "open", view["base"], evidence, claims, workspace=name, folder=folder)
        self.reconcile(actor, campaign)
        return decision

    def accept(self, actor, campaign, previous, revision, receipt):
        """Move the head to REVISION, which the manager committed on the expected head. CAM-05's receipt says what it takes in."""
        return self._accept(actor, campaign, previous, revision, receipt)

    def _accept(self, actor, campaign, previous, revision, receipt, *, cut=None, changes=(), correction=None):
        full_sha(revision)
        kind = rules.kind(receipt)
        extra = {"mainline": receipt["mainline"]} if kind == "incorporate" else {"revision": receipt["revision"]}

        def observe(view, branch):
            rules.bound(receipt, view, branch, self._bases(view))
            head, taken = branch["head"], receipt["revision"]
            source = receipt["mainline"] if kind == "incorporate" else taken
            if correction:
                rules.bound(correction, view, branch, self._bases(view))
                require(kind == "incorporate" and view.get("correction") and correction["base"] == head
                        and correction["task"] == view["correction"]["task"]
                        and self._in(correction["revision"], revision), "wrong correction")
            return dict(self._observe(head, revision, source, receipt.get("mainline", branch["mainline"]), correction),
                        included=self._in(source, revision) and (kind == "advance" or taken == revision),
                        based=kind == "advance" and self._in(receipt["base"], taken), fresh=not self._in(source, head)), []

        decision = self._write(actor, campaign, previous, kind, revision, key(receipt), observe, pin=revision,
                               cut=cut, together=changes, **extra)
        self.reconcile(actor, campaign)
        return decision

    def keep(self, actor, campaign, previous, revision, evidence):
        """Pin a committed revision that the branch doesn't take, such as a rejected or abandoned one. Then its workspace may move on."""
        def observe(view, branch):
            return dict(committed=self._committed(revision), fresh=not self._in(revision, branch["head"])), []
        head = self.head(campaign)
        return self._write(actor, campaign, previous, "keep", head, evidence, observe, pin=full_sha(revision), revision=revision)

    def retire(self, actor, campaign, previous, evidence):
        """Give up the integration workspace after the last release. The branch and its pins stay."""
        def observe(view, branch):
            now = pair_moves.inspect(self._place(branch))
            idle = not now.dirty and (self._in(now.parent, pair_moves.line(self.root)) or self.holds(campaign, now.parent))
            rows = pairing.values(self.work, *(pairing.reservation(field, branch[field]) for field in ("workspace", "folder")))
            require(all(row["value"] == campaign for row in rows), "the integration workspace belongs to somebody")
            return dict(idle=idle), [itl.put(r["name"], None, r["generation"]) for r in rows]
        return self._write(actor, campaign, previous, "retire", self.head(campaign), evidence, observe)

    def _write(self, actor, campaign, previous, action, head, evidence, observe, pin=None, cut=None, together=(), **fields):
        view = self.campaigns.inspect(campaign)
        branch, last, history = self._fold(campaign)
        wanted = dict(actor=actor, action=action, head=head, evidence=evidence, **fields)
        if done := next((entry for entry in history if entry["previous"] == previous), None):
            require(all(done.get(k) == v for k, v in wanted.items()), "stale branch decision, inspect the campaign again")
            return done["id"]
        require(previous == last, "stale branch decision, inspect the campaign again")
        if action in ("advance", "incorporate"):
            tested = self.work.value(campaigns.PREFIX + campaign + "/integration")[0]
            require(not tested or cut == view["snapshot"] and together, "expected current integration evidence")
            require(not view.get("correction") or action == "incorporate" and
                    self._in(view["correction"]["mainline"], fields["mainline"]),
                    "only incorporate the reviewed correction and its line")
        if branch:  # One step at a time. While Git doesn't show the last one, only repeating or reconciling it is possible.
            self.head(campaign)
        require(not view["control"]["paused"], "journal paused")
        data = dict(campaign=campaign, previous=previous, membership=view["head"], generation=view["generation"],
                    action=action, head=head, evidence=evidence, **fields)
        seen, changes = observe(view, branch)
        rules.allowed(branch, view, actor, data, seen)
        if pin:  # Before the record, so that no recorded revision can be missing from Git.
            self._move(campaign, "pins/" + pin, pin, self._ref(campaign, "pins/" + pin))
        identity = event_id(actor, "CampaignBranch", data)
        self.work.apply(itl.record(identity, "CampaignBranch", 1, self._pointer(campaign), data, actor=actor, inputs=[previous]),
                        itl.put(self._pointer(campaign), identity, len(history)), *changes, *together, id=identity, expect=view["snapshot"])
        return identity

    def _bases(self, view):
        """The heads that each round's worker started from, and those it moved to on the way."""
        workers, found = {m["seat"] for m in view["members"] if m["role"] == "worker"}, {}
        for member, data in campaigns.rounds(self.work, campaign=view["campaign"]).items():
            if data["seat"] in workers:
                heads = found.setdefault((data["team"], data["round"]), set())
                heads.add(data["base"])
                heads.update(pairing.event(self.work, row["event"]["inputs"][0], "PairMove")["data"]["target"]
                             for row in self.work.events(kind="PairMoveChecked", member=member) if row["event"]["data"]["result"] == "moved")
        return found

    # What Git shows

    def _in(self, revision, of):
        return landing.is_ancestor(self.root, full_sha(revision), full_sha(of))

    def _committed(self, revision):
        return jj(self.root, "log", "-r", f"{full_sha(revision)} ~ (working_copies() | conflicts())", "--no-graph", "-T", "commit_id") == revision

    def _observe(self, head, revision, source, mainline, correction=None):
        clean = self._committed(revision) and not jj(self.root, "log", "-r", f"({head}..{revision}) & conflicts()", "--no-graph", "-T", "commit_id")
        shared = jj(self.root, "log", "-r", f"heads(::{revision} & ::{pair_moves.line(self.root)})", "--no-graph", "-T", 'commit_id ++ "\\n"')
        # Besides what was accepted only the manager's own merge commit is new.
        allowed = f"::{source}"
        if correction:
            allowed += f" | ::{full_sha(correction['revision'])}"
        new = jj(self.root, "log", "-r", f"({head}..{revision}) ~ ({allowed})", "--no-graph", "-T", 'commit_id ++ "\\n"')
        return dict(committed=clean, descends=self._in(head, revision), separate=shared.split() == [mainline], alone=new.split() in ([], [revision]))

    def _move(self, campaign, name, new, old):
        if new == old:
            return
        moved = git(self.root, "update-ref", "--no-deref", ref(campaign, name), new, old or "0" * len(new))
        require(moved.returncode == 0, "the private branch was changed by somebody else, inspect it")

    def _place(self, branch):
        place = pair_moves.run_common.workspaces(self.root).get(branch["workspace"])
        require(place and place.is_dir() and key(str(place.resolve())) == branch["folder"], "the integration workspace is gone or another one")
        return place

    def reconcile(self, actor, campaign):
        """Finish what the last recorded decision began. It moves the ref by that one step and makes the new workspace, nothing else."""
        with campaigns.decision_lock(self.work, campaign):
            return self._reconcile(actor, campaign)

    def _reconcile(self, actor, campaign):
        view = self.campaigns.inspect(campaign)
        require(actor == DISPATCHER or owner(actor) == view["manager"], "not the current manager")
        branch, _, history = self._fold(campaign)
        require(branch, "the campaign has no branch yet")
        now, before = self._ref(campaign), branch["heads"][-2] if len(branch["heads"]) > 1 else None
        require(now in (branch["head"], before), "the private branch differs from its record in more than the last step")
        if now != branch["head"]:
            require(view["state"] != "paused" and not view["holds"] and not view["control"]["paused"]
                    and not view["control"]["stopped"], "pending private move waits for authorized resume")
            if before:
                cleanup = view["state"] == "abandoned" and actor == DISPATCHER
                require((cleanup or view["protected"] and view["state"] in ("active", "consolidating"))
                        and self._ref(campaign, "pins/" + branch["head"]) == branch["head"],
                        "pending private move needs current authority and the exact pin")
                if self.work.value(campaigns.PREFIX + campaign + "/integration")[0]:
                    from factory.services.campaign_integration import Integration
                    Integration(self.work, campaign)._pending(view, history[-1], before)
            require(view["snapshot"] == self.work.ask({"status": {}})["head"], "campaign changed during recovery")
            self._move(campaign, "head", branch["head"], now)
        if not branch["retired"] and branch["workspace"] not in pair_moves.run_common.workspaces(self.root):
            place = self.work.place(branch["workspace"])
            require(key(str(place)) == branch["folder"] and not os.path.lexists(place), "something else is where the integration workspace belongs")
            pair_moves.jj(self.root, "workspace", "add", "--name", branch["workspace"], "-r", branch["head"], str(place), snapshot=True)
        elif not branch["retired"]:
            place = self._place(branch)
        if not branch["retired"]:
            # A previous opening may have stopped just after workspace add.
            pair_moves.run_common.lock_workspace(self.root, place, f"Retain integration workspace for campaign {campaign}")
        return dict(head=branch["head"], moved=now != branch["head"])

    def protect(self, actor, campaign):
        """CAM-01's workspace protection, given only while the branch is pinned and every retained workspace is where it was."""
        view = self.inspect(campaign)
        require(actor == DISPATCHER or owner(actor) == view["manager"], "not the current manager")
        branch = view["branch"]
        if not branch["pinned"]:
            # A successor needs protection before resume, but cannot move
            # the ref before resume. Check both pins without moving either.
            require(view["state"] == "paused" and len(branch["heads"]) > 1
                    and self._ref(campaign) == branch["heads"][-2]
                    and self._ref(campaign, "pins/" + branch["head"]) == branch["head"],
                    "the private branch differs from its record")
        self._place(view["branch"])
        known = pair_moves.run_common.workspaces(self.root)
        for m in view["members"]:
            place = known.get(m["workspace"])
            require(m["team"] not in view["retained"] or place and place.is_dir() and key(str(place.resolve())) == m["folder"],
                    "a reserved workspace is gone or another one")
        row, = pairing.values(self.work, campaigns.protection(view, "workspace"))
        self.work.apply(itl.put(row["name"], campaigns.binding(view, view["control"]), row["generation"]), expect=view["snapshot"])

    # What the participants see

    def join(self, room, campaign, round_):
        """The caller's next round in the campaign that reserved it. Its role, team and workspace are the commissioned ones."""
        me = next((m for m in self.campaigns.inspect(campaign)["members"] if m["owner"] == owner(room.actor)), None)
        require(me, "this session has no place in the campaign")
        return room.join(me["seat"], me["role"], me["team"], round_, campaign=campaign)

    def survey(self, campaign):
        """How each workspace stands to the head, by its last snapshot. It touches none of them."""
        view, head = self.inspect(campaign), self.head(campaign)
        rows = {}
        for line in jj(self.root, "log", "-r", "working_copies()", "--no-graph", "-T",
                       'working_copies ++ "|" ++ parents.map(|p| p.commit_id()).join(" ") ++ "|" ++ empty ++ "|" ++ conflict ++ "\\n"').splitlines():
            names, parents, empty, conflict = line.split("|")
            rows.update({name.rstrip("@"): (parents.split(), empty == "false", conflict == "true") for name in names.split()})
        mine = [m["workspace"] for m in view["members"] if m["team"] in view["retained"]]
        answer = {}
        for name in [*mine, *([] if view["branch"]["retired"] else [view["branch"]["workspace"]])]:
            parents, edits, conflict = rows.get(name, ([], False, False))
            if len(parents) != 1:
                answer[name] = "missing" if not parents else "merge"
                continue
            answer[name] = rules.standing(head, parents[0], edits=edits, conflict=conflict, on_head=self._in(parents[0], head),
                                          on_mainline=self._in(parents[0], pair_moves.line(self.root)), kept=self.holds(campaign, parents[0]))
        return answer


class Private(pair_moves.Line):
    """A round of the campaign starts from its head. Coming from the canonical line leaves nothing behind."""
    def __init__(self, root, branches, campaign):
        super().__init__(root)
        self.branches, self.campaign = branches, campaign

    def tip(self):
        return self.branches.head(self.campaign)

    def keeps(self, revision):
        return landing.is_ancestor(self.root, revision, pair_moves.line(self.root)) or self.branches.holds(self.campaign, revision)

    def report(self, revision):
        """Keep every reported revision, whatever the workspace does next. The canonical writer refuses what the campaign keeps."""
        name = "reports/" + revision
        self.branches._move(self.campaign, name, revision, self.branches._ref(self.campaign, name))

    def follow(self, partner, revision):
        """The partner's work starts from the head its own round got, whatever the branch did since."""
        round_ = campaigns.rounds(self.branches.work, campaign=self.campaign).get(partner)
        require(round_ and landing.is_ancestor(self.root, round_["base"], revision), "the partner's revision doesn't descend from the head of its round")


class Released(Private):
    """Back on the canonical line. A clean workspace may leave what the campaign holds, landed or not."""
    def tip(self):
        return pair_moves.line(self.root)

    follow, report = pair_moves.Line.follow, pair_moves.Line.report


class Round(Private):
    """What a new campaign round of one participant relies on. The transaction that records the round checks it again."""
    def __init__(self, work, root, actor, campaign, data):
        super().__init__(root, Branches(work), campaign)
        self.actor, self.data, self.view = actor, data, self.branches.campaigns.inspect(campaign)
        require(any(m["owner"] == owner(actor) and m["team"] in self.view["retained"]
                    and all(m[k] == data.get(k) for k in ("seat", "team", "role", "workspace", "folder")) for m in self.view["members"]),
                "the campaign commissioned no such participant in this workspace")

    def settle(self, identity):
        view, work, data = self.view, self.branches.work, self.data
        require(view["eligible"], "campaign work is inactive")
        from factory.services.dispatch_campaign import execution, permission_slot
        grant_slot = permission_slot(self.campaign)
        generation = work.value(grant_slot)[1]
        execution(work, view)
        if repair := view.get("correction"):
            from factory.services.campaign_queue import CampaignQueue
            task = CampaignQueue(work).inspect(self.campaign)["tasks"][repair["task"]]
            require(repair["generation"] == view["generation"] and task["held"] and data["team"] == repair["team"]
                    and task["held"]["work"]["round"] == data["round"],
                    "only the assigned correction round may join")
        _, decision, history = self.branches._fold(self.campaign)
        names = {campaigns.PREFIX + self.campaign: len(view["history"]), self.branches._pointer(self.campaign): len(history),
                 grant_slot: generation,
                 "dispatch/stopped": view["control"]["dispatchGeneration"]}
        claimed = [pairing.reservation(field, data[field]) for field in ("seat", "team", "workspace", "folder")]
        claimed.append(pairing.reservation("owner", owner(self.actor)))
        rows = pairing.values(work, *claimed, *(campaigns.protection(view, part) for part in PROTECTIONS))
        require(all(row["value"] == self.campaign for row in rows[:len(claimed)]), "the campaign no longer reserves this participant")
        fact = dict(campaign=self.campaign, member=identity, seat=data["seat"], team=data["team"], round=data["round"],
                    branch=decision, base=self.tip(), generation=view["generation"])
        checks = [itl.check(name=name, generation=generation)
                  for name, generation in (*names.items(), *((row["name"], row["generation"]) for row in rows))]
        return checks, [itl.record(key(["campaign-round", identity]), "CampaignRound", 1, "campaign-round/" + identity, fact,
                                   actor=self.actor, inputs=[identity, decision])]


def home(work, root, seat, assignment=None):
    """The line of an assignment, from the campaign's own record of it."""
    mine = campaigns.rounds(work, seat=seat)
    if assignment in mine:
        return Private(root, Branches(work), mine[assignment]["campaign"])
    if assignment and work.value(pairing.reservation("seat", seat))[0]:
        raise Problem("a campaign reserves this participant and has no record of the round")
    return Released(root, Branches(work), [*mine.values()][-1]["campaign"]) if mine else pair_moves.Line(root)


def reservations(work):
    """The two identities and owner of every retained workspace, including between rounds."""
    branches = Branches(work)
    for row in work.events(kind="CampaignAdmitted"):
        campaign = row["event"]["data"]["campaign"]
        view = branches.campaigns.inspect(campaign)
        branch, _, _ = branches._fold(campaign)
        for m in view["members"]:
            if m["team"] in view["retained"]:
                yield campaign, m, f"{m['seat']} in the campaign {campaign}"
        if branch and not branch["retired"]:
            yield campaign, branch, f"the integration of the campaign {campaign}"


def kept(work):
    """Every workspace that a campaign still needs, also while nobody has a round open."""
    return {where: label for _, row, label in reservations(work) for where in (row["workspace"], row["folder"])}
