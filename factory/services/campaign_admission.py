"""CAM-06. One reviewed combined return to the canonical writer, in a disposable campaign workshop only.

The journal says what was sent before the writer hears of it. The writer decides under its own lock and the campaign's, so a
pause comes before the decision or after the line has moved, never in between. What landed is read from the writer's receipt."""
from __future__ import annotations

from contextlib import contextmanager

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.places import watcher_root
from factory.base.problem import Problem
from factory.base.refs import LINE, PLACES, PREFIX, encoded, key
from factory.landing import campaign_line
from factory.landing.commit_writer import WriterError
from factory.older.sync_commands import writer as canonical
from factory.rules import campaign_admission as rules
from factory.rules.campaign_integration import SETTLED
from factory.rules.campaigns import DISPATCHER, TERMINAL, require
from factory.rules.pair_dispatch import decode
from . import campaign_trials as trials, campaigns, pair_evidence, pair_moves
from .campaign_integration import Integration, WRITER, _last
from .dispatch_campaign import execution


class Returning:
    """What the writer asks about one attempt, after everything else and right before the line moves."""
    def __init__(self, admission, document):
        self.admission, self.document, self.campaign = admission, document, document["campaign"]

    @contextmanager
    def __call__(self, request):
        a = self.admission
        with a.i.deciding():
            document = a.document(self.document["freeze"], sent=True)
            require(document == self.document, "the return changed after it was sent")
            require((request["submission"], request["attempt"], request["before"], request["candidate"]) == (
                self.document["submission"], key(rules.attempt(self.document)), self.document["expectedBase"], self.document["revision"]),
                "the writer has another attempt")
            yield


class Admission:
    """Open it again over the same journal and writer after a lost reply. `submit` repeats an attempt, `settle` only looks."""
    def __init__(self, journal, campaign, authority, services):
        self.i, self.authority, self.services = Integration(journal, campaign), authority, services
        self.work, self.name = journal, campaign
        require(authority.root == journal.root == watcher_root(journal.root), "the canonical watcher works in the integration checkout")

    def _reserved(self, view):
        seats = {m["workspace"] for m in view["members"] if m["team"] in view["retained"]}
        return seats if view["branch"]["retired"] else seats | {view["branch"]["workspace"]}

    def reserve(self, actor):
        """CAM-01's writer protection. From here on the writer refuses everything private. Call it again after each release."""
        require(actor in (DISPATCHER, WRITER), "only the dispatcher or the canonical watcher reserves")
        with self.authority.admission_lock(), self.i.deciding():
            view = self.i.branch.inspect(self.name, changed=True)  # An unchanged pair can still be let go after the end.
            require(view["state"] in TERMINAL or not view["changed"], "a reserved seat has changed, contain the campaign first")
            line = self.authority.ref(LINE)
            require(line and line == pair_moves.line(self.work.root) and self.authority.ancestor(view["base"], line),
                    "the campaign and the writer have different lines")
            known = pair_moves.run_common.workspaces(self.work.root)
            wanted = {name: known.get(name) for name in self._reserved(view)}
            require(all(wanted.values()), "a reserved workspace is gone")
            news = campaign_line.reserve(self.authority, self.name, wanted)
            if view["state"] not in TERMINAL:
                row, = pairing.values(self.work, campaigns.protection(view, "writer"))
                self.work.apply(itl.put(row["name"], campaigns.binding(view, view["control"]), row["generation"]), expect=view["snapshot"])
            return news

    def document(self, frozen, *, sent=False):
        """The one return that can be admitted now, with who answers for each commit in it. With SENT it has to be the attempt
        that was recorded before the writer heard of it. A new verdict on the same freeze makes another one."""
        ready = self.i.ready(frozen, sent=sent)
        rules.complete(ready)
        view = self.i.branch.inspect(self.name)
        seats = campaign_line.kept(self.authority, key(self.name))[campaign_line.SEATS]
        seats = campaign_line.seats(self.authority, seats)
        require(seats["campaign"] == self.name and seats["workspaces"].keys() == self._reserved(view), "the writer has other reservations")
        document = dict(ready, coverage=self._coverage(ready), replaces=self._replaces(frozen))
        prior = self._sent(frozen) if sent else None
        # Returning asks again after the writer's checks, under both locks.
        document["grant"] = execution(self.work, view, returning=True, members=ready["members"])
        require(not sent or rules.attempt(document) == prior, "this is another attempt than the one that was sent")
        return document

    def _replaces(self, frozen):
        """What became of the freeze before this one, and the writer's attempt if one was sent. None for the first."""
        history, before = self.i.history(), None
        for entry in history:
            if entry["action"] == "freeze":
                if entry["id"] == frozen:
                    break
                before = entry["id"]
        if before is None:
            return None
        reply = _last(history, "writer", subject=before)
        require(reply and reply["result"] in SETTLED, "the return before this one isn't settled")
        sent = _last(history, "writer", subject=before, result="unknown")
        return dict(freeze=before, result=reply["result"], attempt=sent and key(self._sent(before)))

    def _coverage(self, ready):
        base, head, root = ready["expectedBase"], ready["revision"], self.work.root
        rows = [row.split() for row in self._git("rev-list", "--parents", head, "^" + base).splitlines()]
        accepted = [e["local"] for e in self.i.history() if e["action"] == "advance" and e["local"]]
        contributions = [(r["task"], set(self._git("rev-list", r["revision"], "^" + r["base"], "^" + base).split())) for r in accepted]
        automatic = set()
        for commit, *parents in rows:
            if len(parents) == 2:
                status, tree = trials.git(self.work, root, "merge-tree", "--write-tree", *parents, allow_conflict=True)
                if not status and tree.decode().strip() == self._git("show", "-s", "--format=%T", commit).strip():
                    automatic.add(commit)
        return rules.coverage(rows, contributions, automatic)

    def _git(self, *args):
        return trials.git(self.work, self.work.root, *args)[1].decode()

    def _reply(self, frozen):
        found = _last(self.i.history(), "writer", subject=frozen)
        return found and found["result"]

    def _sent(self, frozen):
        """The attempt as it was recorded before the writer heard of it."""
        found = _last(self.i.history(), "writer", subject=frozen, result="unknown")
        require(found, "nothing was sent for this freeze")
        sent = decode(self.i.vault.read(found["evidence"]))
        require(sent == rules.attempt(sent) and sent["freeze"] == frozen, "the record of what was sent is damaged")
        return sent

    def _note(self, frozen, result, evidence):
        """CAM-05 keeps the digest. Whoever follows it finds the evidence in the same private vault."""
        self.i.writer(WRITER, frozen, result, self.i.vault.save(encoded(evidence).encode()))
        return dict(evidence, freeze=frozen, result=result)

    def submit(self, actor, frozen):
        """The first try and every repetition. The answer is what `settle` finds afterwards."""
        require(actor == WRITER, "only the canonical watcher submits")
        self.authority.settle_before_retry()
        reply, stale = self._reply(frozen), None
        if reply == "unknown":
            found = self.settle(actor, frozen)
            if found["result"] != "unknown":
                return found
        if reply in (None, "unknown"):
            try:
                with self.i.deciding():
                    document = self.document(frozen, sent=reply is not None)
                    if reply is None:
                        self._note(frozen, "unknown", rules.attempt(document))
            except Problem as exc:
                if reply is None:
                    raise  # Nothing was sent, and nothing says so.
                stale = str(exc)
            else:
                canonical.submit(self.services, self.authority, document["submission"], document["expectedBase"], document["revision"],
                                 attempt=key(rules.attempt(document)), producer_root=self.work.root, returning=Returning(self, document),
                                 replaces=(document["replaces"] or {}).get("attempt"))
        return self.settle(actor, frozen, why=stale)

    def _receipt(self, view):
        """The writer's receipt for this parent, if the line really has it."""
        receipt = self.authority.receipt("campaign-return/" + view["parent"])
        if not receipt:
            return None
        document, line, journal = receipt["evidence"]["campaignReturn"], *pair_evidence.position(self.authority)
        require(receipt["state"] == "accepted" and receipt["evidence"]["integrity"]["errors"] == 0
                and document["campaign"] == self.name and document["submission"] == receipt["submission"]
                and (document["expectedBase"], document["revision"], document["revision"]) ==
                (receipt["before"], receipt["after"], receipt["candidate"])
                and self.authority.ancestor(receipt["descriptor"], journal)
                and self.authority.ancestor(self.authority.current_revision(receipt["after"]), line), "the writer's receipt doesn't fit")
        return receipt

    def settle(self, actor, frozen, *, withdraw=False, why=None):
        """What became of an attempt, by the writer's own records. While both locks are held nobody can be about to move the line.
        An attempt that could still land stays unknown until it is repeated or the watcher withdraws it."""
        require(actor == WRITER, "only the canonical watcher settles")
        with self.authority.admission_lock(), self.i.deciding():
            self.authority.settle_step()
            view, reply = self.i.branch.inspect(self.name), self._reply(frozen)
            receipt, current, attempts = self._receipt(view), False, []
            landed = bool(receipt) and receipt["evidence"]["campaignReturn"]["freeze"] == frozen
            if reply in ("unknown", "accepted"):
                # The writer knows a return by the name of the submission and by its parent. Both have to give the same answer.
                sent = self._sent(frozen)
                named = self.authority.receipt(sent["submission"])
                require((named and named["descriptor"]) == (receipt["descriptor"] if landed else None)
                        and (not landed or rules.answered(sent, receipt)), "the writer's records of this attempt disagree. Investigate first")
                attempts = self._attempts(sent["submission"], key(sent))
            candidate = _last(self.i.history(), "freeze", id=frozen)["candidate"]
            # A later return that landed contains the work of the ones it replaced.
            require(receipt or not self.authority.ancestor(candidate, self.authority.ref(LINE)),
                    "the line has this return and the writer has no receipt for it. Investigate first")
            if not landed and reply in (None, "unknown"):
                try:
                    current = bool(self.document(frozen, sent=reply is not None))
                except Problem as exc:
                    why = why or str(exc)
            result = rules.disposition(reply, landed, current=current, refusals=[r["reason"] for r in attempts if r["own"] and r["reason"]],
                                       withdrawn=withdraw)
            if landed:
                evidence = {k: receipt[k] for k in ("submission", "attempt", "before", "after", "candidate", "descriptor")}
            else:
                evidence = dict(line=self.authority.ref(LINE), record=self.authority.ref(PREFIX + "record"), attempts=attempts,
                                why="withdrawn by the canonical watcher" if withdraw else why)
            if result == reply:
                return dict(evidence, freeze=frozen, result=result)
            return self._note(frozen, result, evidence)

    def _attempts(self, submission, own):
        """Each request that the writer has under this name, with the reason of its last refusal. Only our own says anything about ours."""
        found = []
        for row in self.authority.pending_receipt(submission)["attempts"]:
            last = (self.authority.record.unanswered(row["attempt"]) or [None])[-1]
            over = self.authority.ref(PREFIX + "ended/" + key(row["attempt"]))
            found.append(dict(attempt=row["attempt"], own=row["attempt"] == own, reason="ended" if over else last["data"]["reason"] if last and last["kind"] == "LandingRefused" else None))
        return sorted(found, key=lambda r: r["attempt"])

    def outcomes(self):
        """Each task's accepted contribution and where it is. Landing with the parent is no landing of its own."""
        view, history = self.i.branch.inspect(self.name), self.i.history()
        receipt = self._receipt(view)
        line, journal = pair_evidence.position(self.authority)
        returned = receipt["evidence"]["campaignReturn"] if receipt else {}
        tasks = {}
        for entry in history:
            if entry["action"] == "advance" and (local := entry["local"]):
                tasks[local["task"]] = dict(team=local["team"], attempt=local["attempt"], revision=local["revision"], local=entry["receipt"],
                                            canonical=pair_evidence.inclusion(self.authority, local["revision"], line, journal).state,
                                            submission=returned.get("submission") if entry["receipt"] in returned.get("included", ()) else None)
        places = {}
        for name, place in PLACES:
            tip = self.authority.ref(place)
            places[name] = bool(receipt and tip) and self.authority.ancestor(receipt["after"], tip)
        return dict(campaign=self.name, parent=view["parent"], edition=view["edition"], tasks=tasks, places=places,
                    receipt=receipt and {k: receipt[k] for k in ("submission", "attempt", "before", "after", "descriptor")})
