"""The attended side of the isolated transfer. Never let a desk supply a preview or a signer."""
from __future__ import annotations

from datetime import datetime
import re

from factory.base.refs import key
from factory.rules.pair_dispatch import canonical, decode, digest, identity, require
from factory.rules.planning_selection import review_key
from . import selection_sources as sources
from .selection_ledger import MAX_AGE


def conditions(members, requested):
    require(set(requested) <= {m["id"] for m in members}, "condition outside selection")
    for member in members:
        fields = requested.get(member["id"], {})
        require(set(fields) <= {"requires", "manager", "readiness", "hold"}, "unknown condition")
        deps = fields.get("requires", [])
        require(isinstance(deps, list) and len(deps) == len(set(deps)) and member["id"] not in deps
                and all(re.fullmatch(sources.ID, dep) for dep in deps), "invalid prerequisites")
        hold = member["exceptions"] or fields.get("hold", "")
        # Free prose cannot resolve execution conditions or select another file.
        dependency_text = (member["row"].get("dependencies") or member["dependencies"]).strip()
        if "requires" not in fields and dependency_text and not re.match(
                r"(?i)^(independent\b|none\b|no (?:campaign )?prerequisite\b)", dependency_text):
            hold = hold or "unresolved dependencies"
        member.update(requires=deps, hold=hold)
        if member["scope"] == "campaign":
            manager = fields.get("manager")
            require(isinstance(manager, str) and re.fullmatch(sources.NAME, manager), "name one campaign manager")
            member.update(manager=manager, readiness=identity(fields.get("readiness")))
        else:
            require(not ({"manager", "readiness"} & set(fields)), "ordinary work cannot commission a campaign")


def panel(doc, blobs):
    facts = doc["facts"]
    selected = facts.get("members", [])
    summary = dict(action=doc["action"], count=len(selected), digest=key(doc), document=doc,
                   contents=[dict(path=item["path"], quoted=blobs[item["path"]].decode("utf-8"))
                             for item in facts.get("covers", []) + selected])
    # Canonical ASCII escapes terminal controls. Even a line resembling a command stays a string.
    return canonical(summary).decode("ascii")


class Operator:
    """The protected installation would own both the display and signing operations."""
    def __init__(self, ledger, root, terminal):
        require(root == ledger.work.planning, "unapproved planning root")
        self.log, self.root, self._terminal = ledger, root, terminal

    def _transfer(self, action, build):
        state, cut = self.log.read()
        facts, blobs = build()
        doc = self.log.document(state, action, facts)
        previous = next((rid for rid, entry in state.history.items() if review_key(entry) == review_key(doc)), None)
        if previous:
            return previous
        preview = panel(doc, blobs)
        at = datetime.fromisoformat(doc["time"]).timestamp()

        def unchanged():
            require(0 <= self.log.clock() - at <= MAX_AGE, "review expired, review again")
            now, bodies = build()
            require(canonical(now) == canonical(facts) and bodies == blobs, "input changed, review again")
            require(cut == self.log.work.ask({"status": {}})["head"], "intake changed, review again")

        try:
            self._terminal.show(preview)
            return self.log.commit(state, cut, doc, lambda raw: self._terminal.confirm(preview, raw),
                                   blobs=blobs.values(), recheck=unchanged)
        finally:
            self._terminal.clear()

    def submit(self, lines, *, subset=None, pins=None, constraints=None, amendment=None):
        args = canonical(dict(subset=subset, pins=pins, constraints=constraints or {}, amendment=amendment))

        def build():
            options = decode(args)
            change = options.pop("amendment")
            requested = options.pop("constraints")
            facts, blobs = sources.collect(self.root, lines, **options)
            conditions(facts["members"], requested)
            for m in facts["members"]:
                if m["scope"] == "campaign":
                    claim = key([m[k] for k in ("id", "edition", "sha256", "manager", "readiness")])
                    require(claim in self.log.work.commissions, "unverified campaign readiness")
            facts["amendment"] = change
            return facts, blobs

        rid = self._transfer("submit", build)
        return self.log.find(prefix=rid)

    def withdraw(self, ref, reason):
        return self._transfer("withdraw", lambda: (dict(ref=ref, reason=reason), {}))

    def rollback(self):
        return self._transfer("rollback", lambda: ({}, {}))

    def seal(self, rows):
        """One opening inventory. Every row names the historical mapping, never a fabricated original receipt."""
        def build():
            members, blobs = [], {}
            for entry, body, proof in rows:
                m = decode(canonical(entry))
                require(set(m) == {"id", "edition", "title", "sha256", "size", "scope", "assignment", "queues",
                                   "coverage", "requires", "status"} and re.fullmatch(sources.ID, m["id"])
                        and type(m["edition"]) is int and m["edition"] > 0
                        and m["status"] in ("completed", "accepted", "hold", "decline", "uncertain")
                        and m["scope"] == "ordinary" and m["sha256"] == digest(body) and len(body) == m["size"]
                        and isinstance(m["requires"], dict) and isinstance(m["coverage"], dict)
                        and len(m["coverage"]) == len(m["queues"])
                        and set(m["coverage"].values()) == set(m["queues"]), "not an exact historical mapping")
                bound = key(m)
                require(proof is None or proof == {"reconcile": bound} or
                        (proof == {"original": bound} and bound in self.log.work.originals),
                        "legacy submission needs independent evidence or exact operator reconciliation")
                m.update(evidence=proof, path="legacy/" + bound)
                members.append(m)
                blobs[m["path"]] = body
            return dict(members=members), blobs

        return self._transfer("inventory", build)
