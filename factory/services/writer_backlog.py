"""Retire historical operator work only where a durable receipt proves it redundant."""

import json

from factory.landing.commit_writer import BASE, JOURNAL, LINE, WriterError, key
from factory.briefs import queue_state
from factory.landing.writer_ledger import snapshot
from factory.rules import reviews
import writer_reviews


def superseded(reason, receipt):
    return {"state": "superseded-backlog", "reason": reason, "successor": receipt}


class Inspection:
    def __init__(self, authority, ledger):
        self.authority, self.ledger = authority, ledger
        self.tip = authority.ref(LINE)
        self.repo = authority.baseline()["repository"]
        self.entries = queue_state.read(authority.root)["entries"]
        self.open = ledger.db.execute(
            """SELECT d.event,d.consumer,d.state,d.tries,e.payload FROM deliveries d JOIN events e ON d.event=e.id
            WHERE d.state!='done' AND d.consumer IN ('launch','wake-queue','poll','review-intake') ORDER BY e.seq"""
        ).fetchall()
        self.leased = {json.loads(row["payload"]).get("command") for row in self.open if row["state"] == "leased"}

    def terminal(self, payload, *, entry_name=None):
        """Names repeat. Require both the member generation and the exact phase owner."""
        generation = payload.get("memberGeneration", payload.get("generation"))
        run = payload.get("run")
        stage = payload.get("phase") or payload.get("stage")
        matches = []
        for entry in self.entries:
            if (entry.get("generation") or 0) != generation:
                continue
            name = entry_name or payload.get("entry")
            if name and name != entry["name"]:
                continue
            if run:
                runs = entry.get("runs") or {}
                if (stage and runs.get(stage) != run) or run not in runs.values():
                    continue
            elif (not entry_name or not payload.get("digest")
                  or (entry.get("approvedBrief") or {}).get("digest") != payload["digest"]):
                continue
            matches.append(entry)
        if len(matches) != 1:
            return
        entry = matches[0]
        if entry["state"] not in ("done", "removed"):
            return
        receipt = {"entry": entry["name"], "memberGeneration": generation, "state": entry["state"],
                   "run": run, "entrySha256": key(entry)}
        return superseded("queue member reached its terminal state", receipt)

    def successor(self, cmd):
        selected = self.ledger.selected(cmd["aggregate"])
        if selected["generation"] > cmd["generation"]:
            later = self.ledger.command(selected["command"])
            if (later and later["kind"] == cmd["kind"] and later["aggregate"] == cmd["aggregate"]
                    and later["generation"] == selected["generation"]):
                return superseded("a later command owns this selection", selected)

    def completed(self, event):
        cmd = self.ledger.command(event.get("cause"))
        if (cmd and cmd["kind"] == "ContinueRun" and cmd["state"] == "completed"
                and cmd["answer"] == event and cmd["aggregate"] == event.get("aggregate")
                and event["kind"] == "AgentLegEnded" and event["repository"] == self.repo
                and all(event.get(k) == cmd["payload"].get(k) for k in ("run", "leg", "memberGeneration"))):
            return cmd

    @staticmethod
    def matches_end(payload, event):
        return (payload.get("source") == event["id"] and payload.get("run") == event["run"]
                and payload.get("memberGeneration") == event["memberGeneration"]
                and payload.get("modeGeneration") == event["pollGeneration"]
                and payload.get("outcome") == event["outcome"])

    def obsolete(self, cmd):
        kind, payload = cmd["kind"], cmd["payload"]
        if cmd["id"] in self.leased or cmd["state"] != "recorded" or cmd["answer"]:
            return
        if kind == "ContinueRun":
            if self.ledger.db.execute(
                """SELECT 1 FROM events WHERE kind IN ('LaunchAgentLeg','AgentLegStarted','LaunchReconciliationNeeded')
                AND json_extract(payload,'$.cause')=?""", (cmd["id"],)
            ).fetchone():
                return
            return self.successor(cmd) or self.terminal(payload)
        if kind == "FinishRun":
            return self.terminal(payload)
        if kind == "ApproveBriefGeneration":
            return self.successor(cmd) or self.terminal(payload, entry_name=cmd["aggregate"].removeprefix("brief/"))
        if kind == "OrdinaryPollDue":
            if self.ledger.db.execute(
                """SELECT 1 FROM events WHERE kind='OrdinaryPollAuthorized' AND json_extract(payload,'$.cause')=?""",
                (cmd["id"],)
            ).fetchone():
                return
            source = self.ledger.lookup(event=payload.get("source")) if payload.get("source") else []
            if len(source) != 1:
                return
            event = source[0]
            leg = self.completed(event)
            if leg and self.matches_end(payload, event):
                return self.successor(leg) or self.terminal(leg["payload"])

    def delivery(self, consumer, event, obsolete):
        if event["repository"] != self.repo:
            return
        if consumer == "review-intake":
            current = self.ledger.selected(event["aggregate"])
            cmd = self.ledger.command(current["command"])
            if cmd and writer_reviews.covers(self.authority, cmd, event, self.tip):
                return superseded("published review covers this evidence",
                                  {**current, "revision": cmd["answer"]["revision"]})
        elif consumer == "wake-queue":
            if not self.completed(event):
                return
            for row in self.ledger.db.execute(
                """SELECT id FROM commands WHERE kind='OrdinaryPollDue' AND json_extract(payload,'$.source')=?""",
                (event["id"],)
            ):
                poll = self.ledger.command(row[0])
                if self.matches_end(poll["payload"], event) and (poll["state"] == "completed" or poll["id"] in obsolete):
                    return superseded("leg issued its matching poll", {"command": poll["id"], "source": event["id"]})
        else:
            cmd = self.ledger.command(event.get("command"))
            if (not cmd or event["kind"] != cmd["kind"] or event["generation"] != cmd["generation"]
                    or event["aggregate"] != cmd["aggregate"] or event["payload"] != cmd["payload"]):
                return
            if cmd["id"] in obsolete:
                return obsolete[cmd["id"]]
            answer = cmd["answer"] or {}
            if consumer == "launch" and cmd["kind"] == "ContinueRun":
                if cmd["state"] == "completed" and answer.get("id"):
                    if self.ledger.lookup(event=answer["id"]) == [answer] and self.completed(answer) == cmd:
                        return superseded("controller completion acknowledged", {"event": answer["id"]})
                if cmd["state"] == "cancelled":
                    return self.successor(cmd)
            if consumer == "poll" and cmd["kind"] == "OrdinaryPollDue" and cmd["state"] == "completed":
                if answer and answer.get("source") == cmd["payload"].get("source"):
                    return superseded("poll already has a receipt", {"command": cmd["id"], "answerSha256": key(answer)})

    def non_case(self, event):
        """A registration-only trigger must trace to this exact path in a landed descriptor."""
        case, revision = event.get("case"), event.get("revision")
        if (not isinstance(case, str) or not case.startswith("verification/projects/")
                or not revision or event.get("repository") != self.repo
                or event.get("schema") != "itl-writer-event/v1" or event.get("kind") != "ReviewEvidenceAvailable"
                or event.get("aggregate") != "review/" + case or "job" in event or "receipt" in event
                or self.ledger.selected(event["aggregate"])["command"]):
            return None
        if event["id"] != key([self.repo, event["kind"], event["aggregate"], event.get("cause")]):
            return None
        path = case + "/comparison.json"
        sources = [source for source in self.ledger.lookup(commit=revision)
                   if source["kind"] == "CommitLanded" and source["repository"] == self.repo
                   and source["after"] == revision and path in source["evidence"].get("changedPaths", [])
                   and event.get("cause") == key([source["id"], {"case": case}])]
        if len(sources) != 1:
            return None
        source, = sources
        descriptor = source["descriptor"]
        doc, _ = self.authority.read(descriptor)
        if (source != {**doc, "descriptor": descriptor, "id": key([self.repo, doc["line"], descriptor])}
                or not self.authority.ancestor(descriptor, self.authority.ref(JOURNAL))
                or not self.authority.ancestor(self.authority.current_revision(revision), self.tip)):
            return None
        original = reviews.classify(self.authority, revision, case)
        if original["kind"] != "support":
            return None
        current = reviews.classify(self.authority, self.tip, case)
        if (current["kind"] != "support" or original["case"] != current["case"]
                or original["parentBlob"] != current["parentBlob"]):
            return None
        return {"state": "inapplicable-trigger", "reason": "supporting comparison belongs to the parent registration",
                "source": source["id"], "revision": revision, "original": original, "current": current,
                "selection": self.ledger.selected("review/" + original["case"])}

    def non_case_plan(self):
        deliveries, preserved = [], []
        for row in self.open:
            if row["consumer"] != "review-intake":
                continue
            item = {"event": row["event"], "consumer": row["consumer"]}
            event = json.loads(row["payload"])
            if row["state"] == "leased":
                preserved.append({**item, "reason": "leased"})
            elif row["event"] == event.get("id") and (receipt := self.non_case(event)):
                deliveries.append({**item, **receipt, "previousState": row["state"], "claims": row["tries"]})
            else:
                preserved.append({**item, **self.outstanding(event)})
        plan = {"commit": self.tip, "generation": self.authority.mode()["generation"],
                "base": self.authority.ref(BASE), "journal": self.authority.ref(JOURNAL),
                "commands": [], "deliveries": deliveries, "preserved": preserved, "externalActions": 0}
        return {**plan, "planSha256": key(plan)}

    def outstanding(self, event):
        if event.get("job") and event.get("receipt"):
            cmd = self.ledger.command(self.ledger.selected(event["aggregate"])["command"])
            if cmd and cmd["kind"] == "PrepareReview":
                answer = cmd["answer"] or {}
                if (answer.get("receipts") or {}).get(event["job"], {}).get("receipt") != event["receipt"]:
                    return {"reason": "selected review lacks the exact collector receipt",
                            "owner": "review", "job": event["job"], "receipt": event["receipt"]}
        return {"reason": "live or no matching successor receipt"}

    def plan(self):
        commands, deliveries, preserved = [], [], []
        obsolete = {}
        for row in self.ledger.db.execute(
            """SELECT id FROM commands WHERE state='recorded'
            AND kind IN ('ContinueRun','FinishRun','OrdinaryPollDue','ApproveBriefGeneration') ORDER BY rowid"""
        ):
            cmd = self.ledger.command(row[0])
            item = {"command": cmd["id"], "kind": cmd["kind"], "generation": cmd["generation"]}
            if receipt := self.obsolete(cmd):
                obsolete[cmd["id"]] = receipt
                commands.append({**item, **receipt})
            else:
                preserved.append({**item, "reason": "live or no matching successor receipt"})
        for row in self.open:
            item = {"event": row["event"], "consumer": row["consumer"]}
            if row["state"] == "leased":
                preserved.append({**item, "reason": "leased"})
            elif receipt := self.delivery(row["consumer"], json.loads(row["payload"]), obsolete):
                deliveries.append({**item, **receipt})
            else:
                preserved.append({**item, **self.outstanding(json.loads(row["payload"]))})
        return {"commit": self.tip, "generation": self.authority.mode()["generation"],
                "base": self.authority.ref(BASE), "journal": self.authority.ref(JOURNAL),
                "commands": commands, "deliveries": deliveries, "preserved": preserved, "externalActions": 0}


def reconcile(authority, *, dry_run, non_cases=False, approve_plan=None):
    if approve_plan is not None and (not non_cases or dry_run):
        raise WriterError("--approve-plan requires --non-cases without --dry-run")
    inspect = Inspection.non_case_plan if non_cases else Inspection.plan
    if queue_state.watcher_root(authority.root) != authority.root.resolve():
        raise WriterError("inspect the backlog from the integration checkout")
    with snapshot(authority) as ledger:
        ledger.db.execute("BEGIN")
        plan = inspect(Inspection(authority, ledger))
    if not dry_run and (plan["commands"] or plan["deliveries"]):
        if non_cases and approve_plan != plan["planSha256"]:
            raise WriterError("preview --non-cases --dry-run and approve that exact selection with --approve-plan")
        with (authority.effect_lock(), queue_state.queue_lock(authority.root, "reconcile operator backlog"),
              authority.lock(), authority.ledger() as ledger, ledger.transaction()):
            if plan != inspect(Inspection(authority, ledger)):
                raise WriterError("operator backlog changed during inspection. Review the new selection")
            for item in plan["deliveries"]:
                detail = ({**item, "planSha256": plan["planSha256"], "tip": plan["commit"],
                           "generation": plan["generation"]} if non_cases else item)
                if not ledger.cover(item["event"], item["consumer"], detail):
                    raise WriterError("delivery changed during reconciliation")
            for item in plan["commands"]:
                ledger.answer(item["command"], "cancelled", item)
    return {"dryRun": dry_run, **plan}
