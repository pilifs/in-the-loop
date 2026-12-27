"""Review controls using retained prefixes, invented event tails and disposable Git objects."""
import os
from pathlib import Path
from copy import deepcopy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import key
from factory.campaign_evidence import audit, boundaries, records
from factory.campaign_rehearsal import facts, objective
from factory.rules import campaign_dispatch, campaigns
from factory.services import dispatch_campaign as dispatch
from factory.test_campaign_evidence import extra, readback, report, return_with_tail, trace
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def prefix(seq):
    kept = trace()
    rows = kept["sources"] = [r for r in kept["sources"] if r["seq"] <= seq]
    a = audit.Audit(report(kept)["facts"])
    ledger = records.Records(a, boundaries.Boundaries(a, {}, kept, kept, None, None))
    ledger.check(rows)
    return ledger


def notice(ledger, row):
    ledger.audit.current = row
    ledger.messages(row, records.actor(row))


def receipt(ledger, delivery, result, actor):
    notice(ledger, dict(id=key([dispatch.PREFIX, delivery, result]), kind="CampaignReceipt", actor=actor,
                        data=dict(delivery=delivery, result=result)))


def observation(rows, who, **doc):
    prior = next(r for r in reversed(rows) if r["kind"] == "CampaignIntegration")
    membership = next(r["id"] for r in reversed(rows) if r["kind"] == "CampaignDecision")
    data = dict(prior["data"], membership=membership, action="writer" if "result" in doc else "verdict",
                document=key(doc))
    inputs = sorted([prior["id"], membership, data["branch"]])
    event = dict(kind="CampaignIntegration", data=data, actor=who, doc=doc, seq=rows[-1]["seq"]+1)
    rows.append(dict(event, id=key(["CampaignIntegration", records.actor(event), data, inputs])))


class Boundaries(unittest.TestCase):
    # guards: esc-ffc279c22b5d4c28abeb1e378e0640ff
    def test_later_reports_keep_two_orders_and_need_the_matching_judge(self):
        # Keep the old vocabulary in this control even after the newer judge arrives.
        self.enterContext(patch.object(facts, "FACTS", {k: v for k, v in facts.FACTS.items() if k != "answered"}))
        dated = trace()
        dated["sources"] = [dict(dated["sources"][0]),
                            dict(nth=1, kind="LandingRecordStarted", inputs=[], id=key("writer")),
                            dict(id="seen-2", seq=1, kind="Answer", data={}, actor=dict(id="the rehearsal"))]
        dated.update(run=dict(stopped=None, seconds=1.0, played=["invented"], changed=[]),
                     scenario="closure", verdict="shown", facts=[dict(kind="answered", ref="seen-2")])
        answer = audit.run(dated, dated, key(dated), full=True)
        self.assertEqual(answer["independent"], "missing")
        self.assertIn("joint-comparison", answer["gaps"])
        self.assertEqual(answer["judge"]["reported"], "shown")
        self.assertEqual(answer["byFact"], ["missing"])
        self.assertEqual(audit.run(dated, None, None)["independent"], "missing")
        for at, field in ((0, "seq"), (1, "nth"), (2, "seq")):
            other = deepcopy(dated)
            other["sources"][at][field] += 1
            self.assertEqual(audit.run(other, other, key(other))["independent"], "contradictory")
        other = deepcopy(dated)
        other["run"]["played"].clear()
        self.assertIn("different-run", audit.run(other, dated, key(dated))["contradictions"])
        self.assertIn("different-report", audit.run(dict(dated, verdict="other"), dated, key(dated))["contradictions"])
        other = deepcopy(dated)
        other["facts"][0]["ref"] = "absent"
        self.assertEqual(audit.run(other, other, key(other))["independent"], "contradictory")

    # guards: esc-11a4e1ebdc6d47a19f06e2d8bea06492
    def test_round_inputs_follow_the_journal(self):
        bounds = prefix(29).bounds
        for member, branch in (("b", "a"), ("a", "b")):
            row = dict(kind="CampaignRound", seq=1, id=key("round"), data=dict(member=member, branch=branch))
            actor = records.itl.agent("codex", "invented")
            event = dict(id=row["id"], data=row["data"], kind=row["kind"], actor=actor, version=1, inputs=["a", "b"])
            bounds.raw = dict(rows=[dict(seq=1, event=event)])
            bounds.event(row, actor)
            event["inputs"] = ["a", "c"]
            with self.assertRaises(audit.ERRORS):
                bounds.event(row, actor)

    # guards: esc-3911419d03d84ce1a928a94325d3071c
    @cost("tool")
    def test_git_uses_the_resolved_scratch_directory(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        subprocess.run(["git", "init", "-q", "--initial-branch=line"], cwd=directory,
                       check=True, capture_output=True, timeout=4)
        with patch.dict(os.environ):
            os.environ.pop("TMPDIR", None)
            self.assertEqual(boundaries.Git(directory).path, directory.resolve())
            with self.assertRaises((OSError, ValueError)):
                boundaries.Git(Path("/"))

    # guards: esc-42ec259721624da08a6e038593323978
    def test_an_extra_unreferenced_effect_conflicts_with_a_complete_record(self):
        kept = trace()
        claim = report(kept)
        claim["facts"].extend([dict(kind="effect", message="no event"),
                              dict(kind="submit", owner="harbour", result="accepted", id="no receipt",
                                   candidate="a"*40, base="b"*40, contains=[])])
        self.assertEqual(audit.run(claim, None, None)["independent"], "missing")
        result = readback(claim, kept)
        self.assertIn("extra-fact", result["contradictions"])
        self.assertEqual(result["byFact"][-2:], ["contradictory"]*2)
        self.assertEqual(result["byFact"][-3], "supported")

    # guards: esc-9d2969150a564dd2b53af5be08c20ad0
    def test_only_withdrawn_deliveries_can_be_replaced(self):
        for result in ("accepted", "unknown", "attempting"):
            ledger = prefix(35)
            seen = list(ledger.seen.values())
            prior = seen[-1]["data"]["delivery"]
            first = ledger.seen[prior]
            sender = first["actor"]
            if result != "attempting":
                receipt(ledger, prior, result, sender)
            data = dict(first["data"], previous=prior)
            next_id = dispatch.replacement(data["batch"], data["owner"], prior, data["grant"])
            again = dict(first, id=next_id, data=data)
            with self.assertRaises(audit.ERRORS):
                notice(ledger, again)
            receipt(ledger, prior, "withdrawn", sender if result == "accepted" else dict(id=campaigns.DISPATCHER["id"]))
            notice(ledger, again)
            receipt(ledger, next_id, "attempting", sender)
            self.assertEqual(ledger.deliveries[next_id]["state"], "attempting")
            with self.assertRaises(audit.ERRORS):
                notice(ledger, again)

    # guards: esc-b7602b9b29b645f8bcffe6071abf3e9f
    def test_a_pause_preserves_the_frozen_subject(self):
        writer = dict(id="campaign-return-fixture")
        for phase in ("review", "reply", "new-attempt"):
            kept = trace()
            rows = kept["sources"]
            vote = rows[-1]
            common = {k: vote["doc"][k] for k in ("subject", "control")}
            if phase == "review":
                rows.pop()
            if phase == "reply":
                observation(rows, writer, **common, result="unknown", evidence=key("sent"))
            extra(kept, "pause")
            if phase == "review":
                observation(rows, vote["actor"], **vote["doc"])
            elif phase == "reply":
                observation(rows, writer, **common, result="accepted", evidence=key("landed"))
            else:
                observation(rows, writer, **common, result="unknown", evidence=key("sent"))
            result = audit.run(return_with_tail(kept), kept, key(kept), full=True)
            self.assertEqual(result["independent"], "contradictory" if phase == "new-attempt" else "missing", phase)
            if phase == "review":
                self.assertEqual(result["byFact"][-1], "supported")

    # guards: esc-49e9a2950dc747659010b3319fdb6900
    def test_retirement_belongs_to_the_dispatcher(self):
        ledger = prefix(29)
        name, view = next(iter(ledger.active.items()))
        head = ledger.branches[name]["head"]
        data = dict(action="retire", head=head, campaign=name, previous=ledger.branch_ids[name],
                    membership=view["head"], generation=view["generation"], evidence=key("idle"))
        manager = ledger.seen[ledger.branch_ids[name]]["actor"]

        def retire(who):
            row = dict(kind="CampaignBranch", data=data, actor=who)
            ledger.event(dict(row, id=campaigns.event_id(records.actor(row), "CampaignBranch", data)))

        service = dict(id=campaigns.DISPATCHER["id"])
        with self.assertRaises(audit.ERRORS):
            retire(service)
        ledger.active[name] = dict(view, state="abandoned", retained=[])
        with self.assertRaises(audit.ERRORS):
            retire(manager)
        retire(service)
        self.assertTrue(ledger.branches[name]["retired"])

    # guards: esc-993e19a0840e418e844441422b34d7e0
    def test_coordination_is_not_a_pair_assignment(self):
        advisor = dict(id="invented-advisor", owner=key(["claude", "invented-advisor"]))
        origin = dict(owner=advisor["owner"], name="advisor", role="actions")
        for op in ("summary", "parent", "exception"):
            ledger = prefix(32)
            name, view = next(iter(ledger.active.items()))
            ref, _ = ledger.grants[name]
            manager = ledger.seen[ledger.branch_ids[name]]["actor"]
            sender, recipient = (advisor, manager) if op == "parent" else (manager, advisor)
            target = (dict(role="manager", seat="manager", owner=view["manager"]) if op == "parent"
                      else dict(origin, seat=origin["name"]))
            membership = next(r["id"] for r in reversed(list(ledger.seen.values()))
                              if r["kind"] == "CampaignDecision" and r["seq"] < 29)
            terms = dict(origin=origin, membership=membership, operations=list(campaign_dispatch.EXCHANGE))
            ledger.bounds.grants[ref] = terms
            args = {"summary": dict(asof=view["head"]), "parent": {},
                    "exception": dict(item=next(iter(ledger.works)), reason="decision")}[op]
            evidence = [membership] + ([] if op == "parent" else [view["head"]])
            doc = dict(assignment=None, arguments=args, sender=sender["owner"], recipients=[target],
                       operation=op, grant=ref, evidence=evidence, text="invented")
            data = dict(operation=op, campaign=name, document=key(doc), grant=ref)
            batch = dispatch.batch_id(doc)
            notice(ledger, dict(kind="CampaignDispatch", id=batch, actor=sender, doc=doc, data=data))
            delivery = dispatch.recipient_id(batch, recipient["owner"])
            payload = dict(campaign=name, grant=ref, owner=recipient["owner"], batch=batch, document=key(doc))
            row = dict(kind="CampaignDelivery", actor=sender, id=delivery, data=payload)
            with self.assertRaises(audit.ERRORS):
                notice(ledger, dict(row, data=dict(payload, owner=sender["owner"])))
            notice(ledger, row)
            for state in ("attempting", "accepted", "read", "acknowledged"):
                receipt(ledger, delivery, state, recipient if state in ("read", "acknowledged") else sender)
            self.assertEqual(ledger.deliveries[delivery]["state"], "acknowledged")
            self.assertFalse(ledger.audit.errors)

    # guards: esc-2da9472415864968a32d1eaebb5fc828
    def test_revocation_names_the_active_grant(self):
        def check(change):
            ledger = prefix(29)
            name, (grant, _) = next(iter(ledger.grants.items()))
            namespace = key("disposable")
            earlier = key("expired")
            bounds = ledger.bounds
            for ref in (earlier, grant):
                bounds.grants[ref] = dict(namespace=namespace)
            doc = dict(action="revoke", campaign=name, format=campaign_dispatch.FORMAT,
                       namespace=namespace, grant=grant)
            if change in doc:
                doc[change] = earlier
            ref = key([dispatch.PREFIX, doc])
            bounds.raw = dict(through=30)
            bounds.archive["documents"] = {key(doc): doc}
            bounds.by_id[ref] = dict(event=dict(inputs=[key("other") if change == "inputs" else doc["grant"]]))
            data = dict(action="revoke", campaign=name, document=key(doc), proof=key("signed"))
            notice(ledger, dict(kind="CampaignPermission", actor=dict(id=dispatch.OPERATOR["id"]), id=ref, data=data))
            self.assertNotIn(name, ledger.grants)

        check(None)
        for field in ("inputs", "namespace", "format", "grant"):
            with self.assertRaises(audit.ERRORS, msg=field):
                check(field)

    # guards: esc-a3478ba7d8414941a9ef10c0a28e14c2
    @cost("tool")
    def test_a_branch_observation_must_match_the_git_paths(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        git = objective.Repository(folder)
        before, after = git.named("base"), git.named("time")
        b = prefix(29).bounds
        b.git = boundaries.Git(folder)
        b.raw, b.run = dict(through=1), key("kept")
        b.bases["test"] = before
        paths = subprocess.check_output(["git", "diff", "--name-only", before, after], cwd=folder,
                                        env=git.env, timeout=4, text=True).split()
        self.assertTrue(paths)
        data = dict(before=before, head=after, campaign="test", edits=paths, contains=[])
        row = dict(id="seen-1", seq=1, kind="Ref", data=data)
        b.archive["observations"] = {"seen-1": dict(run=b.run, kind="Ref", data=data, through=1)}
        self.assertTrue(b.ref(row))
        data["edits"] = ["invented.py"]
        with self.assertRaises(audit.ERRORS):
            b.ref(row)
