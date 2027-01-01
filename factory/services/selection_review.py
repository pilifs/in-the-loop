"""The attended side of the isolated transfer. Never let a desk supply a preview or a signer."""
from __future__ import annotations

from datetime import datetime
import re

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import queue_scope
from factory.rules.pair_dispatch import canonical, decode, digest, identity, require
from factory.rules.planning_selection import review_key
from factory.services import selection_sources as sources
from factory.services.selection_ledger import MAX_AGE


def conditions(members, requested, covers):
    require(set(requested) <= {m["id"] for m in members}, "condition outside selection")
    aliases = {r["id"]: {item["ref"]: item["id"] for item in cover["rows"] if item.get("ref")}
               for cover in covers for r in cover["rows"]}
    for member in members:
        fields = requested.get(member["id"], {})
        require(set(fields) <= {"requires", "manager", "readiness", "hold"}, "unknown condition")
        deps = fields.get("requires", [])
        require(isinstance(deps, list) and len(deps) == len(set(deps)) and member["id"] not in deps
                and all(re.fullmatch(sources.ID, dep) for dep in deps), "invalid prerequisites")
        hold = member["exceptions"] or fields.get("hold", "")
        # Neither the cover nor an empty override can erase a member's own conditions.
        clauses = [member["dependencies"], member["row"].get("dependencies", "")]
        if not any(clauses) and member["related"]:
            clauses.append(member["related"])
        for clause in filter(None, clauses):
            mentioned = set(re.findall(r"\b" + sources.ID + r"\b", clause))
            for ref, name in aliases.get(member["id"], {}).items():
                if re.search(r"(?<![\w-])" + re.escape(ref) + r"(?![\w-])", clause):
                    mentioned.add(name)
            if (not mentioned and re.match(r"(?i)^(independent|none|no (?:campaign )?prerequisites?)\b", clause)
                    and not re.search(r"(?i)\b(after|needs?|requires?|wait|blocked|depends)\b", clause)):
                continue
            if not deps or not mentioned <= set(deps):
                hold = hold or "unresolved dependencies"
        member.update(requires=deps, hold=hold)
        if member["scope"] == "campaign":
            manager = fields.get("manager")
            require(isinstance(manager, str) and re.fullmatch(sources.NAME, manager), "name one campaign manager")
            member.update(manager=manager, readiness=identity(fields.get("readiness")))
        else:
            require(not ({"manager", "readiness"} & set(fields)), "ordinary work cannot commission a campaign")


def queue_conditions(facts, blobs, requested):
    """Freeze routing restrictions and explicit timing separately from the scheduling decision."""
    members = facts["members"]
    require(set(requested) <= {m["id"] for m in members}, "condition outside selection")
    for cover in facts["covers"]:
        queue_scope.check(blobs[cover["path"]].decode())
    for member in members:
        require(member["scope"] == "ordinary", "use a separate intake for a campaign")
        fields = requested.get(member["id"], {})
        require(isinstance(fields, dict) and set(fields) <= {"requires", "hold", "teams"}, "unknown queue condition")
        extra = fields.get("requires", [])
        require(isinstance(extra, list) and all(isinstance(dep, str) and re.fullmatch(sources.ID, dep) for dep in extra)
                and len(extra) == len(set(extra)), "invalid prerequisites")
        hold = member["exceptions"] or fields.get("hold", "")
        require(isinstance(hold, str), "invalid hold")
        member.update(hold=hold, requires=extra, requiredEditions={}, finalRequires=[], teams=[])
        try:
            member["teams"] = queue_scope.teams(member, fields)
            pinned, early = queue_scope.dependencies(member, extra)
            member.update(requires=sorted(set(extra) | pinned.keys()), requiredEditions=pinned, finalRequires=early)
            require(member["id"] not in member["requires"], "self dependency")
            queue_scope.check(blobs[member["path"]].decode())
        except Problem as exc:
            member["hold"] = hold or str(exc)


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

    def _transfer(self, action, build, *, request=None, fingerprint=None):
        state, cut = self.log.read()
        if request is not None:
            if previous := state.requests.get(request):
                require(state.receipts[previous]["requestDigest"] == fingerprint, "queue request reused for different inputs")
                return previous
            require(not state.fixed_only, "only fixed lists are enabled")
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
            conditions(facts["members"], requested, facts["covers"])
            for m in facts["members"]:
                if m["scope"] == "campaign":
                    claim = key([m[k] for k in ("id", "edition", "sha256", "manager", "readiness")])
                    require(claim in self.log.work.commissions, "unverified campaign readiness")
            facts["amendment"] = change
            return facts, blobs

        rid = self._transfer("submit", build)
        return self.log.find(prefix=rid)

    def queue(self, lines, authorize, *, subset=None, pins=None, constraints=None, amendment=None, request=None):
        """Review and sign one ordinary selection and its assignment terms. Repeated requests only recover."""
        args = canonical(dict(subset=subset, pins=pins, constraints=constraints or {}, amendment=amendment))
        fingerprint = key(["queue", lines, digest(args)])
        if request is None:
            request = fingerprint
        require(isinstance(request, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", request),
                "invalid queue request ID")

        def build():
            options = decode(args)
            change = options.pop("amendment")
            requested = options.pop("constraints")
            facts, blobs = sources.collect(self.root, lines, queue=True, **options)
            queue_conditions(facts, blobs, requested)
            facts.update(amendment=change, request=request, requestDigest=fingerprint)
            # Give the protected reviewer a copy. Its answer cannot alter the selected bytes.
            facts["authority"] = decode(canonical(authorize(decode(canonical(facts)))))
            require(isinstance(facts["authority"], dict) and facts["authority"], "missing assignment terms")
            return facts, blobs

        return self._assignable(build, request, fingerprint)

    def renew(self, previous, name, authorize):
        """An attended choice of one existing frozen member. No planning files are reopened."""
        previous = identity(previous)
        request = key(["renew", previous, name])

        def build():
            state, _ = self.log.read()
            member, row = state.reusable(previous, name)
            source = state.receipts[previous]
            excluded = [*source["excluded"], *(dict(m, reason="outside this renewal")
                                                for m in source["members"] if m["id"] != name)]
            facts = dict(renewal=previous, members=[member], covers=source["covers"], excluded=excluded,
                         amendment=None, request=request, requestDigest=request)
            blobs = {item["path"]: self.log.content(item) for item in [member, *facts["covers"]]}
            for raw in blobs.values():
                queue_scope.check(raw.decode())
            facts["authority"] = authorize(source["authority"], row)
            return facts, blobs

        return self._assignable(build, request, request)

    def _assignable(self, build, request, fingerprint):
        try:
            rid = self._transfer("queue", build, request=request, fingerprint=fingerprint)
        except (Problem, itl.Refused, itl.Unrecorded, OSError):
            # Another caller may have committed this same request, or the reply was lost.
            state, _ = self.log.read()
            rid = state.requests.get(request)
            if not rid or state.receipts[rid]["requestDigest"] != fingerprint:
                raise
        return self.log.find(prefix=rid)

    def fixed(self):
        """Retain the intake history and disable further queue-and-assign authority."""
        return self._transfer("fixed", lambda: ({}, {}))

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
            facts = dict(members=members)
            if gate := getattr(self.log.work, "intake_gate", None):
                facts["dispatch"] = gate.inventory()
            return facts, blobs

        return self._transfer("inventory", build)
