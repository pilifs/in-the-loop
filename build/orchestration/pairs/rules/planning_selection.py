"""Deterministic projection of verified private intake events. No filesystem or sender."""
from __future__ import annotations

from graphlib import CycleError, TopologicalSorter
import re

from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import identity, landed, require

OPERATOR = ("submit", "queue", "fixed", "withdraw", "inventory", "rollback")
DESK = ("decide", "copy", "complete", "delivered", "hold")
USES = ("copy", "draft", "list", "group", "assign", "issue", "offer", "read", "start", "complete", "allocate")
FIELDS = ("receipt", "id", "edition", "sha256", "scope", "generation", "queues", "coverage", "binding")
QUEUES = r"Q[1-9][0-9]{0,11}"


def reference(row):
    require(row["status"] == "accepted", "no accepted binding")
    return {field: row[field] for field in FIELDS}


def normalized(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def check_amendment(prior, member, change):
    require(prior and prior["status"] == "accepted" and change and
            set(change) in ({"prior", "assignment", "delta"}, {"prior", "assignment", "delta", "newAssignment"})
            and change["prior"] == reference(prior) and change["assignment"] == prior["assignment"]
            and isinstance(change["delta"], str) and change["delta"].strip()
            and member["edition"] > prior["edition"] and member["scope"] == prior["scope"],
            "amendment needs the current receipt, edition, Q coverage, assignment and delta")


def review_key(doc):
    """Path moves can be found by receipt. Only the same reviewed input recovers without another signature."""
    return key([doc["action"], doc["facts"]])


def coverage(plan, groups, start):
    parts = plan.get("coverage", {"whole": ""})
    require(isinstance(parts, dict) and 1 <= len(parts) <= 16, "invalid coverage")
    result = {}
    for part, group in sorted(parts.items()):
        require(re.fullmatch("[a-z][a-z0-9-]{0,63}", part) and isinstance(group, str)
                and re.fullmatch("[a-z0-9-]{0,64}", group), "use explicit coverage and group labels")
        if not group or group not in groups:
            start += 1
            if group:
                groups[group] = "Q" + str(start)
        result[part] = groups[group] if group else "Q" + str(start)
    require(len(result) == len(set(result.values())), "duplicate coverage within a Q")
    return result, start


class State:
    def __init__(self):
        self.last, self.number, self.disabled = None, 0, False
        self.fixed_only, self.requests, self.renewed = False, {}, {}
        self.history, self.receipts, self.results, self.current = {}, {}, {}, {}
        self.editions, self.overlap, self.completed, self.effects = {}, {}, {}, {}
        self.copies, self.superseded, self.legacy = set(), set(), None
        self.prerequisites, self.withdrawn = {}, set()
        self.groups = {}

    def _prerequisite(self, name, receipt):
        """Check every pinned edge before calling unfinished work viable. Expand a shared ancestor once."""
        pending, graph, waiting = [(name, receipt)], {}, False
        while pending:
            dep, source = pending.pop()
            while (source, dep) in self.renewed:
                source = self.renewed[source, dep]
            other = self.current.get(dep)
            if not other or other["receipt"] != source or (source, dep) in self.withdrawn:
                return "unavailable"
            if other["status"] == "completed" and other.get("legacy") and other["evidence"]:
                continue
            if other["status"] != "accepted":
                return "unavailable"
            if dep not in graph:
                graph[dep] = other["requires"]
                pending.extend(other["requires"].items())
                if self.completed.get(dep, (None,))[0] != other["binding"]:
                    waiting = True
        try:
            TopologicalSorter(graph).prepare()
        except CycleError:
            return "unavailable"
        return "waiting" if waiting else "complete"

    def report(self, receipt):
        require(receipt in self.receipts, "unknown receipt")
        result = []
        for member in self.receipts[receipt]["members"]:
            name = member["id"]
            status = "withdrawn" if (receipt, name) in self.withdrawn else "pending"
            row = self.results.get(receipt, {}).get(name, dict(id=name, status=status))
            current = self.current.get(name, {})
            delivered = [part for (target, part), (binding, _) in self.effects.items()
                         if name == target and binding == row.get("binding")]
            waits = [dep for dep, source in row.get("requires", {}).items()
                     if self._prerequisite(dep, source) != "complete"]
            result.append(dict(row, current=current.get("status"), delivered=delivered, waits=waits,
                               superseded=row.get("binding") in self.superseded or (receipt, name) in self.renewed,
                               disabled=self.disabled,
                               copied=row.get("binding") in self.copies))
        return result

    def _index(self, rows):
        for row in rows.values():
            if row["status"] == "accepted":
                for part, q in row["coverage"].items():
                    slots = self.groups.setdefault(q, set())
                    require(all(self.current[name]["assignment"] == row["assignment"] for name, _ in slots),
                            "shared Q needs one assignment")
                    slots.add((row["id"], part))

    def targets(self, ref, part):
        require(part in ref["coverage"], "name an accepted part")
        entries = []
        for name, share in sorted(self.groups[ref["coverage"][part]]):
            row = self.current[name]
            bound = reference(row)
            self.resolve(bound, "start")
            require((name, share) not in self.effects, "work already delivered")
            entries.append(dict(ref=bound, part=share))
        return entries

    def _retire(self, name, status):
        old = self.current[name]
        self.superseded.add(old["binding"])
        self.current[name] = dict(old, status=status, generation=old["generation"] + 1)

    def reusable(self, previous, name):
        """Only the current exact selection. A hold on an accepted Q is never an unassigned member."""
        source = self.receipts.get(previous)
        require(source and "authority" in source and (previous, name) not in self.withdrawn
                and (previous, name) not in self.renewed, "expected a current operator selection")
        member = next((m for m in source["members"] if m["id"] == name), None)
        require(member and not member["hold"] and self.editions[name, member["edition"]] == (previous, member["sha256"]),
                "not an eligible frozen member")
        row = self.results.get(previous, {}).get(name)
        current = self.current.get(name)
        if row and row["status"] == "accepted":
            require(row == current and row["coverage"].keys() == {"whole"} and name not in self.completed
                    and (name, "whole") not in self.effects, "assignment no longer renewable")
            return member, row
        require(not source["amendment"] and (not row and not current or row == current and row
                and row["status"] == "hold" and not row.get("queues")), "reconcile the earlier decision first")
        return member, None

    def _renew(self, receipt, facts):
        """A new operator signature can reuse a desk decision, never invent or enlarge one."""
        previous = identity(facts["renewal"])
        require(len(facts["members"]) == 1 and not facts["amendment"], "renew one member only")
        member = facts["members"][0]
        name = member["id"]
        original, accepted = self.reusable(previous, name)
        require(member == original and facts["covers"] == self.receipts[previous]["covers"],
                "renewal requires the original frozen evidence")
        self.renewed[previous, name] = receipt
        self.editions[name, member["edition"]] = (receipt, member["sha256"])
        if accepted:
            # The permission changes. Keep the accepted assignment, prerequisite pins and all delays.
            self.receipts[receipt] = facts
            self.superseded.add(accepted["binding"])
            row = dict(accepted, receipt=receipt, generation=accepted["generation"] + 1,
                       binding=key([receipt, accepted["binding"]]))
            self.current[name] = row
            self.prerequisites[receipt, name] = accepted["requires"]
            self.results[receipt] = {name: row}
            return self.results[receipt]
        # No accepted Q existed. Refresh dependency availability and require a fresh desk decision.
        self.current.pop(name, None)
        self._select(receipt, facts)

    def _select(self, receipt, facts):
        members, amendment = facts["members"], facts["amendment"]
        require(members and len({m["id"] for m in members}) == len(members), "duplicate or empty selection")
        if amendment is not None:
            require(isinstance(amendment, dict), "expected an explicit amendment record")
            require(len(members) == 1 and not facts["covers"], "amend one individual edition at a time")
            m = members[0]
            name = m["id"]
            prior = self.current.get(name)
            if prior and prior["status"] == "amendment-withdrawn":
                # Explicitly bridge the abandoned edition. The old grant stays retired.
                canceled = prior["withdrawnReceipt"]
                require(amendment.get("withdrawn") == canceled and
                        m["edition"] > self.receipts[canceled]["members"][0]["edition"],
                        "name the withdrawn amendment and a newer edition")
                prior = self.results[prior["receipt"]][name]
                amendment = {k: v for k, v in amendment.items() if k != "withdrawn"}
            check_amendment(prior, m, amendment)
            require((name, m["edition"]) not in self.editions, "edition already submitted")
            self._retire(name, "amending")
        self.receipts[receipt] = facts
        for m in members:
            self.editions.setdefault((m["id"], m["edition"]), (receipt, m["sha256"]))
        for m in members:
            # A later receipt must not silently supply a previously missing prerequisite.
            required = {}
            for dep in m["requires"]:
                selected = next((other for other in members if other["id"] == dep), None)
                edition = m.get("requiredEditions", {}).get(dep)
                if selected:
                    original, sha = self.editions[dep, selected["edition"]]
                    matches = sha == selected["sha256"] and (edition is None or edition == selected["edition"])
                    required[dep] = original if matches else None
                elif edition is not None:
                    required[dep] = self.editions.get((dep, edition), (None,))[0]
                elif dep in self.current:
                    required[dep] = self.current[dep]["receipt"]
                else:
                    required[dep] = next((r for (n, _), (r, _) in self.editions.items() if n == dep), None)
            self.prerequisites[receipt, m["id"]] = required

    def _consider(self, receipt, m, plan, groups):
        name = m["id"]
        original, sha = self.editions[name, m["edition"]]
        prior = self.current.get(name)
        amendment = self.receipts[receipt]["amendment"]
        same = original == receipt
        status = plan.get("status")
        require(status in ("accepted", "hold", "decline", "uncertain", "match") and
                set(plan) <= {"status", "reason", "assignment", "objective", "coverage", "match", "after"} and
                isinstance(plan.get("reason"), str) and plan["reason"].strip(), "expected a disposition and reason per ID")
        row = dict(id=name, receipt=receipt, edition=m["edition"], sha256=m["sha256"], scope=m["scope"],
                   generation=1 if not prior else prior["generation"], status=status, reason=plan["reason"])
        if "after" in plan:
            require(status == "accepted" and "authority" in self.receipts[receipt], "unexpected landing condition")
            row["after"] = landed(plan)
        if (receipt, name) in self.withdrawn:
            return dict(row, status="withdrawn", reason="withdrawn before intake")
        if sha != m["sha256"]:
            return dict(row, status="uncertain", reason="different bytes under one edition")
        if not same:
            other = self.results.get(original, {}).get(name)
            if not other:
                return dict(row, status="hold", reason="earlier selection pending", match=original)
            return dict(row, status="match", reason="edition already accounted for", match=original,
                        queues=other.get("queues", []))
        if prior and not amendment:
            return dict(row, status="uncertain", reason="existing commitment requires a separate amendment")
        first = next(r for (n, _), (r, _) in self.editions.items() if n == name)
        if first != receipt and not amendment:
            return dict(row, status="uncertain", reason="earlier edition requires reconciliation", match=first)
        if amendment:
            require(prior["status"] == "amending", "amendment no longer current")
        if status == "match":
            target = self.current.get(plan.get("match"))
            require(target and target["status"] == "accepted", "match needs existing acceptance evidence")
            return dict(row, match=reference(target), queues=target["queues"])
        if status == "accepted":
            objective = normalized(plan.get("objective", ""))
            require(objective, "record the semantic overlap assessment")
            keys = (normalized(m["title"]), objective)
            overlap = next((self.overlap[k] for k in keys if k in self.overlap and self.overlap[k] != name), None)
            if overlap:
                return dict(row, status="uncertain", reason="possible semantic overlap", match=overlap)
            if m["hold"]:
                row.update(status="hold", reason=m["hold"])
            elif m.get("teams") and (amendment.get("newAssignment", prior["assignment"]) if amendment
                                    else plan.get("assignment")) not in m["teams"]:
                row.update(status="hold", reason="assignment outside allowed teams")
            elif any(self._prerequisite(dep, source) == "unavailable"
                     for dep, source in self.prerequisites[receipt, name].items()):
                row.update(status="hold", reason="unavailable prerequisite")
            elif amendment:
                require("assignment" not in plan and "coverage" not in plan, "amendment cannot silently reassign work")
                row.update(assignment=amendment.get("newAssignment", prior["assignment"]), coverage=prior["coverage"])
            else:
                if m["scope"] == "campaign":
                    require("coverage" not in plan and plan.get("assignment") == m["manager"],
                            "campaign needs one Q and its sole manager")
                parts, self.number = coverage(plan, groups, self.number)
                row.update(assignment=plan.get("assignment"), coverage=parts)
            if row["status"] == "accepted":
                require(isinstance(row["assignment"], str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", row["assignment"]),
                        "name the assignment")
                if m["scope"] == "campaign":
                    require(row["assignment"] == m["manager"], "changed campaign manager")
                for k in keys:
                    self.overlap[k] = name
                row.update(queues=list(row["coverage"].values()), requires=self.prerequisites[receipt, name])
                if m.get("finalRequires"):
                    row["finalRequires"] = m["finalRequires"]
                row["binding"] = key([receipt, row])
        self.current[name] = row
        return row

    def _inventory(self, receipt, facts):
        require(not self.history and self.legacy is None, "inventory can be sealed only once at opening")
        self.legacy = receipt
        for m in facts["members"]:
            name, qs = m["id"], m["queues"]
            require(name not in self.current and qs and len(set(qs)) == len(qs)
                    and all(re.fullmatch(QUEUES, q) for q in qs), "ambiguous historical mapping")
            self.number = max([self.number] + [int(q[1:]) for q in qs])
            self.editions[name, m["edition"]] = receipt, m["sha256"]
            status = m["status"] if m["evidence"] else "uncertain"
            row = dict(m, receipt=receipt, status=status, generation=1, binding=key([receipt, m]), legacy=True)
            self.current[name] = row
            self.overlap[normalized(m["title"])] = name
        self.receipts[receipt] = facts
        self.results[receipt] = dict(self.current)

    def apply(self, doc, rid):
        """All transitions are replayed from the signed inputs. The journal also pins the computed outcome."""
        require(not self.disabled and doc["previous"] == self.last and rid not in self.history,
                "retired or incompatible intake history")
        action, facts = doc["action"], doc["facts"]
        outcome = None
        if action == "inventory":
            self._inventory(rid, facts)
            outcome = self.results[rid]
        elif action == "rollback":
            self.disabled = True
        elif action == "fixed":
            require(not facts and not self.fixed_only, "invalid or repeated fixed-only decision")
            self.fixed_only = True
        elif action == "submit":
            require("authority" not in facts and not any(m.get("finalRequires") for m in facts["members"]),
                    "intake alone cannot authorize work")
            self._select(rid, facts)
        elif action == "queue":
            require(not self.fixed_only, "only fixed lists are enabled")
            request = facts["request"]
            require(isinstance(request, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", request)
                    and request not in self.requests, "invalid or repeated queue request")
            identity(facts["requestDigest"])
            require(isinstance(facts["authority"], dict) and facts["authority"], "missing assignment terms")
            for member in facts["members"]:
                require(member["scope"] == "ordinary", "only ordinary work can be queued")
                require(set(member["finalRequires"]) <= member["requiredEditions"].keys() <= set(member["requires"])
                        and all(type(v) is int and v > 0 for v in member["requiredEditions"].values()),
                        "unbound fixture prerequisite")
            if "renewal" in facts:
                outcome = self._renew(rid, facts)
            else:
                self._select(rid, facts)
            self.requests[request] = rid
        elif action == "decide":
            receipt, plans = facts["receipt"], facts["plans"]
            require(receipt in self.receipts and receipt not in self.results, "no pending verified selection")
            members = self.receipts[receipt]["members"]
            require(set(plans) == {m["id"] for m in members}, "account for the whole selection")
            # Decide prerequisites in this set first, regardless of the table's order.
            # A cycle has no available first member and receives holds.
            groups, outcome = {}, {}
            pending = {m["id"]: m for m in members}
            while pending:
                ready = [name for name in pending if not any(
                    source == receipt and dep in pending for dep, source in self.prerequisites[receipt, name].items())]
                for name in ready or list(pending):
                    outcome[name] = self._consider(receipt, pending.pop(name), plans[name], groups)
            self.results[receipt] = outcome
        elif action in ("withdraw", "hold"):
            ref = facts["ref"]
            require(facts["reason"].strip(), "record why")
            if action == "withdraw" and set(ref) == {"receipt", "id"}:
                receipt, name = ref["receipt"], ref["id"]
                require(receipt in self.receipts and receipt not in self.results and (receipt, name) not in self.withdrawn and
                        any(m["id"] == name for m in self.receipts[receipt]["members"]), "no pending member")
                self.withdrawn.add((receipt, name))
                if self.receipts[receipt]["amendment"]:
                    self.current[name] = dict(self.current[name], status="amendment-withdrawn", withdrawnReceipt=receipt)
            else:
                self.resolve(ref, "copy")
                self._retire(ref["id"], "withdrawn" if action == "withdraw" else "hold")
                self.current[ref["id"]]["reason"] = facts["reason"]
        elif action in ("copy", "complete", "delivered"):
            ref = facts["ref"]
            self.resolve(ref, {"delivered": "start"}.get(action, action))
            if action == "copy":
                self.copies.add(ref["binding"])
            elif action == "complete":
                self.completed[ref["id"]] = (ref["binding"], identity(facts["evidence"]))
            else:
                for target in self.targets(ref, facts["part"]):
                    slot = target["ref"]["id"], target["part"]
                    self.effects[slot] = (target["ref"]["binding"], identity(facts["evidence"]))
        else:
            raise Problem("unknown intake transition")
        if outcome:
            self._index(outcome)
        if self.last:
            require(doc["time"] >= self.history[self.last]["time"], "intake clock moved back")
        self.last = rid
        self.history[rid] = doc
        return key(outcome)

    def resolve(self, ref, use):
        require(isinstance(ref, dict) and isinstance(ref.get("id"), str)
                and isinstance(ref.get("receipt"), str), "expected a selected member reference")
        require(not self.disabled and use in USES, "unsupported or disabled intake use")
        name, receipt = ref.get("id"), ref.get("receipt")
        require(receipt in self.receipts and any(m["id"] == name for m in self.receipts[receipt]["members"]),
                "member was not selected")
        row = self.current.get(name)
        require(row and row["status"] == "accepted" and key(reference(row)) == key(ref), "missing, held or stale acceptance")
        if use != "copy":
            require(ref["binding"] in self.copies, "no committed execution copy")
            for dep, required_receipt in row["requires"].items():
                result = self._prerequisite(dep, required_receipt)
                fixtures = use != "complete" and dep in row.get("finalRequires", ())
                require(result == "complete" or fixtures and result == "waiting", "prerequisite still waiting")
        if use == "allocate":
            require(row["scope"] == "campaign", "only a campaign parent can be allocated")
        elif row["scope"] == "campaign":
            require(use in ("copy", "complete"), "a parent is only eligible for campaign allocation")
        if use == "start":
            require(row["scope"] == "ordinary", "parent intake cannot start a task")
        return row
