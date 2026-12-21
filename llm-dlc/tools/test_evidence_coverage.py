"""Adversarial offline controls. No repository changes, agent launches or handler dispatch."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evidence_coverage as reader
from factory_events import Group, Java, ROOT, identity, key, digest


def rows(group):
    return [dict(r, id=identity(r["source"], r["key"])) for r in group.rows]


def analyze(streams, **extra):
    report = dict(scope={"test": 1}, streams={s: dict(status="verified", priorImports="excluded")
                                              for s in streams}, sources=[])
    return reader.analyze(report, streams, dict(dict(calls=[], exhaustive=False), **extra))


class Coverage(unittest.TestCase):
    def test_invocation_only_and_repeated_blocked_plan_facts(self):
        group = Group(None)
        selection = group.add("agent-client/agy", "s", "ContextSelected",
                              dict(attempt="first", session="s", invocation="i"), "i")
        source = "java/case"
        plan = group.add(source, key("plan", 0, "pin"), "PlanRecorded",
                         dict(case="case", revision=0, planSha256="pin"))
        blocker = group.add(source, key("blocker", plan), "PlanBlockerRecorded",
                            dict(planSha256="pin", firstBlockerSha256="b"), plan)
        for context in (selection, None):
            group.add(source, key("PlanCheckBlocked", "i", plan, context), "PlanCheckBlocked",
                      dict(invocation="i", planSha256="pin"), plan, "i", context, blocker)
        calls = [dict(ref=str(i), stream="worker", case="case", planSha256="pin", kind="PlanCheckBlocked",
                      selection=selection if i < 2 else None, due=True) for i in range(3)]
        report = analyze({"worker": rows(group)}, plans=calls)
        plans = report["plans"]
        self.assertEqual((plans["knownCalls"], plans["facts"], plans["matchedFacts"]), (3, 2, 1))
        self.assertEqual([r["state"] for r in plans["comparisons"]], ["shared fact", "shared fact", "unknown"])
        self.assertEqual(len(plans["unmatched"]), 1)
        self.assertNotIn("selection", plans["observations"][-1])

    def test_lost_ack_readback_and_invalid_resolution_do_not_erase_the_call(self):
        group = Group(None)
        call = group.add("jobs/direct", "call", "JobSubmitted",
                         dict(job="j", work=None, request="q", attempt="a"))
        group.add("jobs/direct", "bad", "JobResolved", {"returned": "wrong"}, call)
        roster = [dict(ref="x", job="j", route="direct", stream="w", attempt="a", due=True)]
        early = analyze({"w": []}, calls=roster, legs=[])
        late = analyze({"w": rows(group)}, calls=roster, legs=[])
        self.assertEqual(early["counts"]["missingCalls"], 1)
        self.assertEqual(late["counts"]["matchedCalls"], 1)
        self.assertEqual(late["counts"]["unresolvedCalls"], 1)
        self.assertEqual(len(late["gaps"]), 1)
        self.assertEqual(late["observations"][0]["turns"], [])
        self.assertEqual(reader.compare(early, late)["newlyVisible"][0]["event"], call)
        prior = [dict(r, _prior=True) for r in rows(group)[:1]]
        self.assertFalse(analyze({"w": prior})["observations"])

    def test_result_and_tool_arrive_later_and_source_loss_cannot_count_as_recovery(self):
        group = Group(None)
        selected = group.add("agent-client/agy", "s", "ContextSelected",
                             dict(attempt="a", session="s", invocation="i", promptSha256="p", number=1), "i")
        native = dict(stream="w", session="s", client="agy", number=1, promptSha256="p", ref="r", due=True)
        first = analyze({"w": rows(group)}, turns=[native])
        before = deepcopy(first)
        supplied = group.add("agent-client/agy", "d", "ContextSupplied", dict(attempt="a"), selected)
        bound = group.add("agent-client/agy", "b", "ThreadBound", dict(attempt="a", thread="t"), supplied)
        group.add("agent-client/agy", "open", "ToolStarted", dict(attempt="a", tool="file_read"), bound)
        group.add("agent-client/agy", "done", "ClientAttempt", dict(attempt="a", outcome="success"), bound)
        second = analyze({"w": rows(group)}, turns=[native])
        delta = reader.compare(first, second)
        self.assertEqual(first, before)
        self.assertEqual({i["unit"] for i in delta["newlyVisible"]}, {"supplied", "binding", "tool", "result"})
        self.assertEqual(second["clients"]["observations"][0]["paired"], 0)
        lost = reader.compare(second, analyze({}, turns=[native]))
        self.assertTrue(lost["noLongerVisible"])
        self.assertFalse(lost["newlyRecovered"])
        self.assertEqual(lost["later"]["clients"]["comparisons"][0]["state"], "unavailable")

    def test_accepted_review_needs_matching_judgment_receipt_revision_and_separate_delivery(self):
        case = Java(ROOT, next(ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        group = Group(None)
        case.register(group)
        case.collect(group)
        source = rows(group)
        receipt, = [r for r in source if r["kind"] == "JobCollected"]
        data = receipt["data"]
        pins = dict(job=data["job"], receipt=receipt["key"], sourceCommit=data["sourceCommit"])
        edition = dict(case=case.path, reviewSha256=case.review_pin, revision="accepted")
        writer = Group(None)
        published = writer.add("writer/fixture", "published", "ViewPublished", dict(payload=dict(
            repository="fixture", aggregate="review/" + case.path, files={"review.json": case.review_pin},
            revision="accepted", receipts={data["job"]: dict(receipt=pins["receipt"], source=pins["sourceCommit"])})))
        ack = dict(ref="delivered", stream="integration", edition=published, **edition, **pins)
        first = analyze({"worker": source, "integration": []})
        second = analyze({"worker": source, "integration": rows(writer)}, deliveries=[ack])
        self.assertEqual(first["reviews"][0]["firstMissing"], "accepted")
        chain, = second["reviews"]
        self.assertTrue(chain["judgments"])
        self.assertEqual(set(chain["delivered"]), {"delivered"})
        self.assertIsNone(chain["firstMissing"])
        self.assertTrue(any(i["unit"] == "accepted" for i in reader.compare(first, second)["newlyVisible"]))
        for changed in (dict(receipt="wrong"), dict(sourceCommit="wrong"), dict(revision="wrong"),
                        dict(stream="worker"), dict(edition=None)):
            late = analyze({"worker": source, "integration": rows(writer)}, deliveries=[dict(ack, **changed)])
            self.assertEqual(late["reviews"][0]["firstMissing"], "delivered")
        wrong = rows(writer)
        wrong[0]["data"]["payload"]["receipts"][data["job"]]["source"] = "other"
        self.assertEqual(analyze({"worker": source, "integration": wrong})["reviews"][0]["firstMissing"], "accepted")
        no_judgment = [r for r in source if r["kind"] != "ClaimReviewed"]
        self.assertEqual(analyze({"worker": no_judgment, "integration": rows(writer)})["reviews"][0]["firstMissing"],
                         "judgments")

    def test_checked_inputs_and_output_guard(self):
        with tempfile.TemporaryDirectory() as base:
            directory = Path(base)
            manifest, receipt = directory / "manifest.json", directory / "native.json"
            receipt.write_text('{"calls":[],"exhaustive":false}')
            stream = dict(status="missing", stream="test", utc="now", priorImports="indeterminate")
            cli = directory / "standin"
            cli.write_bytes(b"never executed")
            doc = dict(schema="itl-evidence/v1", scope={"fixture": 1}, streams=[stream], utc="now",
                       native=receipt.name, nativeSha256=digest(receipt.read_bytes()), binary=digest(cli.read_bytes()))
            manifest.write_text(json.dumps(doc))
            for p in (manifest, receipt):
                p.chmod(0o600)
            out = directory / "outside"
            out.mkdir()
            with patch.object(reader.factory.Events, "read", side_effect=AssertionError):
                report, histories, streams, native = reader.load(manifest, cli)
            self.assertFalse(histories)
            self.assertEqual(reader.analyze(report, streams, native)["status"], "partial")
            receipt.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "digest"):
                reader.load(manifest, cli)
            with self.assertRaises(ValueError):
                reader.child(directory, "../escape")
            (out / ".git").mkdir()
            with self.assertRaises(ValueError):
                reader.external(out / "new-report")
            with self.assertRaises(ValueError):
                reader.read(duplicate_json(directory))


def duplicate_json(folder):
    path = folder / "duplicate.json"
    path.write_bytes(b'{"same":1,"same":2}')
    path.chmod(0o600)
    return path
