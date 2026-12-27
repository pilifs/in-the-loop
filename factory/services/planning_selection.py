"""Enrolled desk and common verifier. A receipt accounts for transfer only."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.rules.pair_dispatch import require
from factory.rules.planning_selection import reference, review_key


class Verifier:
    def __init__(self, ledger):
        self.log = ledger

    def verify(self, ref, use, *, part=None):
        """Resolve a full reference on every use. Apply any resulting journal effect with expect=snapshot."""
        state, cut = self.log.read()
        row = state.resolve(ref, use)
        selection = state.receipts[row["receipt"]]
        member = next(m for m in selection["members"] if m["id"] == row["id"])
        for cover in selection.get("covers", []):
            if any(m["id"] == row["id"] for m in cover["rows"]):
                self.log.content(cover)
        raw = self.log.content(member)
        if use != "copy":
            require(self.log.copies.read(member["sha256"]) == raw, "execution copy inconsistent")
        targets = []
        if part is not None or use == "start":
            targets = state.targets(ref, part)
            for target in targets:
                self.log.copies.read(target["ref"]["sha256"])
        return dict(row, reference=reference(row), use=use, member=member, snapshot=cut, targets=targets, mode="trial",
                    repository=self.log.repository, context=self.log.context)

    def check(self, ref, use, *, part=None):
        try:
            return self.verify(ref, use, part=part)
        except (Problem, itl.WorkError, OSError) as exc:
            ref = ref if isinstance(ref, dict) else {}
            return dict(status="refused", reason=str(exc), use=use, receipt=ref.get("receipt"), id=ref.get("id"))


class Desk(Verifier):
    def __init__(self, ledger, signer):
        super().__init__(ledger)
        self._sign = signer

    def pending(self):
        state, _ = self.log.read()
        require(not state.disabled, "intake disabled")
        pending = {}
        for rid, facts in state.receipts.items():
            if rid not in state.results:
                for item in facts["members"] + facts["covers"]:
                    self.log.content(item)
                pending[rid] = [dict(m, withdrawn=(rid, m["id"]) in state.withdrawn) for m in facts["members"]]
        return pending

    def report(self, receipt):
        state, _ = self.log.read()
        return state.report(receipt)

    def _write(self, action, facts):
        for retry in range(3):
            try:
                state, cut = self.log.read()
                doc = self.log.document(state, action, facts)
                previous = next((rid for rid, entry in state.history.items() if review_key(entry) == review_key(doc)), None)
                if previous:
                    return previous
                if action == "decide":
                    request = state.receipts.get(facts["receipt"])
                    require(request, "no committed receipt")
                    for item in request["members"] + request.get("covers", []):
                        self.log.content(item)
                else:
                    ref = facts["ref"]
                    use = "start" if action == "delivered" else "copy" if action == "hold" else action
                    result = self.verify(ref, use, part=facts.get("part"))
                    require(result["snapshot"] == cut, "intake changed during read")
                    if action == "copy":
                        self.log.copies.save(self.log.content(result["member"]))
                return self.log.commit(state, cut, doc, self._sign)
            except itl.Refused as error:
                if error.reason != "headMoved" or retry == 2:
                    raise

    def decide(self, receipt, plans):
        self._write("decide", dict(receipt=receipt, plans=plans))
        return self.report(receipt)

    def materialize(self, ref):
        self._write("copy", dict(ref=ref))
        state, _ = self.log.read()
        state.resolve(ref, "copy")
        require(ref["binding"] in state.copies, "copy not committed")
        return self.log.copies.read(ref["sha256"])

    def complete(self, ref, evidence):
        return self._write("complete", dict(ref=ref, evidence=evidence))

    def delivered(self, ref, part, evidence):
        """Record an already observed effect in the rehearsal. This sends nothing."""
        return self._write("delivered", dict(ref=ref, part=part, evidence=evidence))

    def hold(self, ref, reason):
        return self._write("hold", dict(ref=ref, reason=reason))
