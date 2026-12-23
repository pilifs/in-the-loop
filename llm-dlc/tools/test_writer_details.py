"""Synthetic writer cuts. No writer, client, worktree or journal is opened."""
from copy import deepcopy
import json
import unittest

from factory.landing.commit_writer import key
from factory_events import Group, identity
import writer_details
import writer_events
from factory.landing.writer_ledger import fact_document


def row(seq, kind, **values):
    ident = values.pop("id", key(["fixture", seq]))
    payload = dict(repository="repo", id=ident, kind=kind, **values)
    return dict(seq=seq, kind=kind, id=ident, payload=payload)


def command(seq, kind, aggregate, **fields):
    cmd = key(["request", seq])
    return row(seq, kind, aggregate=aggregate, command=cmd, generation=1,
               id=key(["repo", kind, cmd]), payload=fields)


def fact(seq, kind, aggregate, cause, **fields):
    p = fact_document("repo", kind, aggregate, cause, fields)
    return dict(seq=seq, id=p["id"], kind=p["kind"], payload=p)


class Detail(unittest.TestCase):
    def supplements(self, records):
        group = Group(None)
        writer_events.observe_records(group, records)
        prior = deepcopy(group.rows)
        added = writer_details.details(group, records)
        self.assertEqual(prior, group.rows[:len(prior)])
        rows = group.rows[len(prior):]
        self.assertEqual(len(rows), added)
        for item in rows:
            self.assertEqual((item["kind"], item["source"], item["version"]), ("WriterDetail", "writer-detail/repo", 1))
            self.assertEqual(item["inputs"][0], identity("writer/repo", item["key"]))
        self.assertNotIn("sensitive", json.dumps(rows))
        return rows

    def test_replay_preserves_v1_and_keeps_only_bounded_pins_and_counts(self):
        initial, = self.supplements([row(1, "WriterInitialized", bindingIndex="sensitive")])
        self.assertEqual(initial["data"]["fields"], dict(hasBindingIndex=True))
        pin, commit = "b" * 64, "c" * 40
        records = [
            command(1, "ContinueRun", "run/r", run="r", memberGeneration=3, pollGeneration=5,
                    envelope="sensitive", brief=dict(copy="sensitive", definitionSha256=pin, revision=2)),
            row(3, "AgentLegEnded", cause="orphan", memberGeneration=3, finalHead=commit, finalDirty="sensitive"),
            command(8, "PrepareReview", "review/test", input="sensitive", receipts=["sensitive"], plan=pin),
            row(10, "ViewPublished", aggregate="review/test", revision=commit,
                files={"sensitive": pin}, receipts={"sensitive": {"path": "sensitive"}}),
            row(11, "WriterRetentionPlanned", receipt=dict(keepDays=5, count=10, backup={"path": "sensitive"})),
            row(12, "DisclosureAnswered", actor="sensitive", answer={"state": "sensitive"}),
        ]
        previous = deepcopy(records)
        rows = self.supplements(records)
        self.assertEqual(rows, self.supplements(records))
        self.assertEqual(records, previous)
        self.assertEqual([r["data"]["fields"] for r in rows], [
            dict(memberGeneration=3, pollGeneration=5, brief=dict(definitionSha256=pin, revision=2)),
            dict(memberGeneration=3, finalHead=commit), dict(plan=pin, receiptsCount=1),
            dict(filesCount=1, receiptsCount=1), dict(keepDays=5, count=10)])

    def test_checkpoint_requires_the_exact_earlier_command_and_both_target_pins(self):
        old, new, scope = "1" * 40, "2" * 40, "remote/origin/develop"
        request = command(2, "RequestCheckpoint", scope, before=old, target=new)
        outcome = fact(4, "DevelopCheckpointPublished", scope, request["payload"]["command"],
                       before=old, after=new, receiptSha256="3" * 64)
        first, second = self.supplements([request, outcome])
        self.assertEqual(first["data"]["fields"], {"before": old, "target": new})
        self.assertEqual(second["inputs"][1:], [identity("writer/repo", request["id"])])
        self.assertFalse(self.supplements([outcome]))
        for k, v in (("before", new), ("after", old), ("cause", "4" * 64)):
            other = deepcopy(outcome)
            other["payload"][k] = v
            self.assertEqual(self.supplements([request, other]), [first])

    def test_job_clear_links_the_specific_predecessor_without_copying_the_blocker(self):
        token = "sensitive"
        opened = fact(1, "JobActionObserved", "job/j", key([token, None]), blocker=token,
                      observation=dict(reason="sensitive", source="queue", level="action"))
        closed = fact(2, "JobActionCleared", "job/j", key([token, opened["id"]]), blocker=token)
        first, second = self.supplements([opened, closed])
        self.assertEqual(first["data"]["fields"], {"source": "queue", "level": "action"})
        self.assertEqual(second["inputs"][1:], [identity("writer/repo", opened["id"])])
        closed["payload"]["blocker"] = "another"
        self.assertEqual(self.supplements([opened, closed]), [first])

    def test_invalid_types_and_unrecognized_fields_never_enter_the_summary(self):
        records = [
            command(1, "ConfigureVerification", "settings", verification="shadow", actions=["collect", "sensitive"]),
            command(2, "ConfigureQueue", "queue", authority="sensitive", scope=["sensitive"]),
            row(3, "WriterRetentionObserved", pins="sensitive"),
            row(4, "RunFinishObserved", stage="domain", commit="sensitive", memberGeneration=True,
                journalPending=False, steps=["sensitive"]),
            row(5, "TracePublished", named="sensitive", readback="verified", url="sensitive"),
            row(6, "InterventionWindow", completedCases=0, unknownClientRuns=["sensitive"],
                counts={"sensitive": 3, "permission-denied": 2, "user-wakeup": -1}),
            row(7, "JobReceiptObserved", observations=[{"level": "action", "reason": "sensitive"}, {"level": "info"}]),
            row(8, "UnknownEvent", target="sensitive", actor="sensitive"),
        ]
        self.assertEqual([r["data"]["fields"] for r in self.supplements(records)], [
            dict(verification="shadow"), dict(stage="domain", journalPending=False, stepsCount=1),
            dict(readback="verified"), dict(completedCases=0, unknownClientRunsCount=1, counts={"permission-denied": 2}),
            dict(observationsCount=2, actionCount=1)])
        with self.assertRaises(ValueError):
            writer_details.details(Group(None), list(reversed(records)))

    def test_mode_authority_and_run_generation_cannot_borrow_an_unrelated_command(self):
        mode = command(1, "ConfigureQueue", "queue-mode/brief-queue", authority="armed", scope="brief-queue")
        choice = fact(2, "QueueModeChanged", "queue/brief-queue", mode["payload"]["command"],
                      authority="armed", generation=1, scope="brief-queue")
        launch = command(4, "ContinueRun", "run/one", run="one", leg="2", memberGeneration=3)
        done = fact(7, "AgentLegEnded", "run/one", launch["payload"]["command"],
                    run="one", leg="2", memberGeneration=3, status=0, outcome="clean")
        records = [mode, choice, launch, done]
        rows = self.supplements(records)
        self.assertEqual([len(r["inputs"]) for r in rows], [1, 2, 1, 2])
        self.assertEqual(rows[1]["data"]["fields"], dict(authority="armed", scope="brief-queue"))
        choice["payload"]["generation"] = True
        done["payload"]["memberGeneration"] = 4
        self.assertEqual([len(r["inputs"]) for r in self.supplements(records)], [1, 1, 1, 1])
