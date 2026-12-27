"""Bounded script intervals only. No fixture count can qualify a real input."""
from copy import deepcopy
from dataclasses import replace
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cost_tier import cost
from factory.base.refs import key
from factory.script_dark_example import START, TOOL
from factory.script_sample_example import threshold
from factory.services import script_dark as dark, script_dark_render as render, script_sample as sample
from factory.services.script_dark_fixture import fixture


def revised(packet, change):
    interval = deepcopy(packet[0])
    change(interval)
    interval["end"]["chain"] = dark.interval_key(interval)
    return interval, key(interval)


def cold(f, selection, packets):
    result = sample.Sample(selection)
    for packet in json.loads(json.dumps(packets)):
        result.append(f, *packet)
    return result


class Counting(unittest.TestCase):
    def test_threshold_uses_the_first_observation_and_never_the_calendar(self):
        for n, prospective, enough in [(99,30,False), (100,29,False), (100,30,True)]:
            with self.subTest(n=n, prospective=prospective):
                one = threshold(n, prospective, 1)
                self.assertEqual(one, threshold(n, prospective, 12))
                self.assertEqual(one["synthetic"], dict(distinct=n, afterCut=prospective,
                                 beforeCut=n - prospective, meetsCounts=enough, passes=enough))
                self.assertEqual(one["observations"]["repeatedInputs"], 1)
                self.assertEqual((one["realInputs"], one["prospectiveInputs"], one["authorized"]), (0,0,False))

    def test_two_bounded_pages_exceed_one_page_without_rereading_earlier_records(self):
        # A tiny Git stand-in supplies neutral records. Real admissions are checked separately.
        parent = None
        objects, reads = {}, []
        def cat(*args):
            reads.append(args[-1])
            return objects[args[-1]]
        git = SimpleNamespace(root="invented", call=cat,
                              read=lambda oid: (dict(repository="demo", after="root"), []))
        f = SimpleNamespace(git=git, lab=SimpleNamespace(root=git.root, repository="demo", isolated=lambda:True))
        selection = sample.Selection("demo", "1"*40, sample.BEGIN)
        sample1 = sample.Sample(selection)
        stop = None
        for n in (dark.LIMIT, 1):
            records = []
            for _ in range(n):
                oid = key(len(objects))
                data = {} if parent else dict(landing="journal", line="root")
                kind = "CommitPrepared" if parent else "LandingRecordStarted"
                doc = dict(data=data, schema=dark.dark_box.NEWER, version=1, kind=kind)
                header = "tree root" + ("\nparent " + parent if parent else "")
                objects[oid] = (header + "\n\n" + json.dumps(doc)).encode()
                records.append(dict(oid=oid, previous=parent))
                parent = oid
            end = dict(form=1, origin="journal", base="root", source="fixture", edition=dark.edition(),
                       repository="demo", records=len(objects), ledger=0, attempts=0, controls=0,
                       replacements={}, last=parent, journal="journal", line="root",
                       mirror=dict(repository="mirror", seq=0),
                       shadow=dict(repository="dark", seq=len(objects), through=parent))
            part = dict(end=end, previous=stop, records=records, first=records[0]["oid"],
                        ledger=[], shadow=[dict(id=r["oid"], kind="CommitPrepared") for r in records],
                        mirror=[], attempts=[], controls=[], deliveries={})
            end["chain"] = dark.interval_key(part)
            if stop is None:
                too_many = revised((part, None), lambda segment:segment["records"].append(records[0]))
                with self.assertRaisesRegex(dark.Gap, "interval-size"):
                    sample1.append(f, *too_many)
            sample1.append(f, part, key(part))
            sample1 = sample.Sample.reopen(selection, *sample1.checkpoint())
            stop = end
        self.assertEqual(len(reads), dark.LIMIT + 1)
        self.assertEqual(len(set(reads)), len(reads))
        self.assertEqual(sample1.report(key(part))["records"], dark.LIMIT + 1)

    def test_unanswered_landing_cannot_become_a_checkpoint(self):
        start = dict(line="base", journal="descriptor", last=key(0), records=1)
        for attempt in ({}, {"attempt":"test"}):
            asks = dict(submission="example", **attempt)
            record = dict(schema=dark.dark_box.NEWER, version=1, data=asks, inputs=[], kind="LandingRequested")
            refusal = dict(record, kind="LandingRefused", inputs=[key(1)])
            rows = [dict(oid=key(i), previous=key(i-1)) for i in (1,2)]
            def cat(*args):
                first = args[-1] == key(1)
                return ("tree x\nparent " + key(0 if first else 1) + "\n\n"
                        + json.dumps(record if first else refusal)).encode()
            git = SimpleNamespace(call=cat)
            with self.assertRaisesRegex(dark.Gap, "open-landing-request"):
                dark._history(git, dict(start,last=key(1)), rows[:1], prior=start, closed=True)
            closed = dark._history(git, dict(start,last=key(2)), rows, prior=start, closed=True)
            self.assertEqual(closed, [])

    def test_retry_requires_a_verified_published_pair_to_count_as_recovery(self):
        state = dict(lines={}, seen={}, open={}, unackedMatches=[], totals={}, windows=1, gaps=[])
        request = dict(id="request", revision="input")
        events = {name:[] for name in dark.STREAMS}
        events["attempts"] = [dict(request="request", ordinal=1, state="waiting"),
                              dict(request="request", ordinal=2, state="inapplicable", input="input")]
        delivery = dict(tries=2, state="done", detail=dict(state="not-applicable", revision="input"))
        frame = dict(events, end=dict(base="input"), deliveries={dark.HANDLER + ":request":delivery})
        git = SimpleNamespace(call=lambda *args:b"")
        view = sample.script_windows.Window(git, frame, state)
        view._finish("request", 1, request)
        sample._compare(state, view)
        self.assertEqual((state["totals"]["inapplicable"], state["totals"]["recovered"]), (1,0))
        # A durable result awaiting settlement may have been verified in an earlier window.
        view.retried.add(2)
        sample._compare(state, view)
        self.assertEqual(state["totals"]["recovered"], 0)
        state["unackedMatches"] = [2]
        sample._compare(state, view)
        self.assertEqual(state["totals"]["recovered"], 1)

    def test_producer_envelope_is_independently_pinned_and_one_to_one(self):
        attempts = [dict(request="one", ordinal=1, state="waiting"),
                    dict(request="one", ordinal=2, state="done", event="published", seal={"tree":"tree"})]
        edition = {"loaded":"producer"}
        rows = [dict(attempts[0], producer=edition, settlement="retry"),
                dict(attempts[1], producer=edition, settlement="done", input="input", tree="tree",
                     submission="submission", descriptor="receipt")]
        window = SimpleNamespace(published={"published"}, end={"edition":edition},
                                 ledger={"published":{"input":"input", "cause":"submission"}},
                                 accepted={"submission":{"descriptor":"receipt"}})
        interval = dict(end={}, attempts=attempts)
        interval["end"]["chain"] = dark.interval_key(interval)
        packet = dict(form=1, interval=interval, observations=rows, gaps=[])
        pin = key(packet)
        sample._observed(window, *sample._packet("q211", packet, pin))
        for bad in (dict(packet, source="real"), dict(packet, gaps=["storage-full"]),
                    dict(packet, observations=rows[1:]), dict(packet, form=True)):
            with self.assertRaises(dark.Gap):
                sample._packet("q211", bad, key(bad))
        large = dict(packet, observations=[rows[0], dict(rows[1], tree="x" * 65536)])
        with self.assertRaisesRegex(dark.Gap, "observation-bound"):
            sample._packet("q211", large, key(large))
        for field in rows[1]:
            changed = dict(packet, observations=[rows[0], dict(rows[1], **{field:"other"})])
            with self.subTest(field=field):
                with self.assertRaisesRegex(dark.Gap, "wrong-evidence-pin"):
                    sample._packet("q211", changed, pin)
                with self.assertRaisesRegex(dark.Gap, "observation-differs"):
                    sample._observed(window, *sample._packet("q211", changed, key(changed)))

    def test_inapplicable_companion_needs_the_actual_input_tree(self):
        tree = key("tree")
        window = SimpleNamespace(git=SimpleNamespace(call=lambda *args:("tree " + tree + "\n\n").encode()),
                                 end={"edition":"fixed"})
        attempt = dict(request="r", ordinal=1, state="inapplicable", input=key("input"))
        row = dict(attempt, tree=tree, producer="fixed", settlement="done")
        interval = dict(attempts=[attempt])
        sample._observed(window, interval, [row])
        with self.assertRaisesRegex(dark.Gap, "observation-differs"):
            sample._observed(window, interval, [dict(row, tree=key("other"))])

    def test_missing_evidence_blocks_even_a_numerically_sufficient_sample(self):
        groups = [dict(matched=True, after=i >= 70) for i in range(100)]
        progress = sample._progress(groups, False)
        self.assertTrue(progress["meetsCounts"])
        self.assertFalse(progress["passes"])
        groups[-1]["matched"] = False
        self.assertEqual(sample._progress(groups, True)["afterCut"], 29)

    def test_running_index_pattern_and_flags_are_part_of_the_edition(self):
        import script_inventory

        current = dark.edition()
        known = script_inventory._RESULT_INDEX
        for changed in (re.compile("different"), re.compile(known.pattern, known.flags ^ re.IGNORECASE)):
            with patch.object(script_inventory, "_RESULT_INDEX", changed):
                self.assertNotEqual(dark.edition()["loaded"], current["loaded"])
                self.assertEqual(dark.edition()["classifier"], current["classifier"])
        self.assertEqual(dark.edition(), current)

    def test_unavailable_checkpoint_or_input_permission_never_falls_back(self):
        for bad in (None, b"", b"changed"):
            with self.assertRaisesRegex(dark.Gap, "checkpoint-unavailable"):
                sample.Sample.reopen(None, bad, key(None))
        for cut, source in [("today", "q193"), (sample.BEGIN, "real")]:
            with self.assertRaises(dark.Gap):
                sample.Selection("repo", "1"*40, cut, source).binding()


@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs local ITL and jj")
class Continuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Produce once. Each comparison below has its own selection, bytes and checkpoint.
        f = cls.producer = cls.enterClassContext(fixture())
        cls.candidate = f.land({**START, "verification/test-costs/example.json":"{}\n"})
        dark.require(f.attempt() == "waiting", "expected-wait")
        first = f.freeze()
        f.land({"guide.md":"Read verification/tool.py.\n"})
        f.costs_ready()
        dark.require(f.attempt(lose=True) == "lost", "expected-published")
        second = f.freeze(first[0]["end"])
        dark.require(f.attempt() == "duplicate", "expected-ack")
        cls.completed = f.freeze()
        f.land({TOOL:"print(2)\n"})
        f.attempt()
        cls.later = f.freeze(cls.completed[0]["end"])
        cls.pages = first, second, f.freeze(second[0]["end"])
        f.land({TOOL:START[TOOL]})
        f.attempt()
        cls.repeated = f.freeze(cls.completed[0]["end"])

    def reopened(self, selection, checkpoint, latest):
        # A new interpreter has no in-memory decisions, previous Git view or loaded modules.
        raw, pin = checkpoint
        child = """
import json, sys
from factory.base.refs import key
from factory.services.script_sample import Sample, Selection
config, raw, pin, latest = json.load(sys.stdin)
print(key(Sample.reopen(Selection(**config), raw.encode(), pin).report(latest)))
"""
        result = subprocess.run([sys.executable, "-B", "-c", child], capture_output=True, text=True,
                                input=json.dumps([vars(selection), raw.decode(), pin, latest]), timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr[-240:])
        sample1 = sample.Sample.reopen(selection, *checkpoint)
        self.assertEqual(result.stdout.strip(), key(sample1.report(latest)))
        return sample1

    @cost("tool")
    def test_resume_waiting_then_unacknowledged_and_rebuild_after_loss(self):
        f, candidate = self.producer, self.candidate
        first, second, third = self.pages
        before = f.sentinel()
        selection = sample.Selection(f.lab.repository, candidate, second[1])
        current = cold(f, selection, [first])
        self.assertEqual(current.report(first[1])["observations"]["pending"], 1)
        a = current.checkpoint()
        current = self.reopened(selection, a, first[1])
        current.append(f, *second)
        self.assertEqual(current.report(second[1])["observations"]["unacknowledged"], 1)
        b = current.checkpoint()
        for selection2 in [replace(selection, candidate="1"*40), replace(selection, cut=first[1]),
                           replace(selection, repository="elsewhere")]:
            with self.assertRaisesRegex(dark.Gap, "checkpoint-stale"):
                sample.Sample.reopen(selection2, *b)
        with self.assertRaises(dark.Gap):
            sample.Sample.reopen(selection, a[0], b[1])
        current = sample.Sample.reopen(selection, *b)
        with self.assertRaisesRegex(dark.Gap, "selection-incomplete"):
            current.report(third[1])
        with patch.object(render, "_project", wraps=render._project) as scans:
            self.assertTrue(current.append(f, *third))
            self.assertFalse(current.append(f, *third))
            self.assertEqual(scans.call_count, 1)
        report = current.report(third[1])
        self.assertTrue(report["complete"])
        self.assertEqual(report["synthetic"]["afterCut"], 1)
        self.assertEqual(report["observations"]["attempts"], 4)
        self.assertEqual(report["coverage"], dict(changed=1, unchanged=1, lateInputs=1, retries=2, recovered=1))
        self.assertEqual((report["scans"], current.work()["renderScans"]), (2,1))
        rebuilt = cold(f, selection, [first,second,third])
        self.assertEqual(rebuilt.checkpoint(), current.checkpoint())
        self.assertEqual(rebuilt.work()["renderScans"], 2)
        self.assertEqual(before, f.sentinel())

    @cost("tool")
    def test_damaged_second_file_on_a_repeat_invalidates_the_whole_group(self):
        f = self.producer
        first, second = self.completed, self.repeated
        selection = sample.Selection(f.lab.repository, self.candidate, first[1])
        current = cold(f, selection, [first])
        current = self.reopened(selection, current.checkpoint(), first[1])
        actual = render._admitted
        changes = []
        def damaged(*args):
            result = actual(*args)
            if changes:
                result[dark.PATHS[1]] += b"wrong"
            changes.append(1)
            return result
        with patch.object(render, "_admitted", side_effect=damaged):
            current.append(f, *second)
        result = current.report(second[1])
        self.assertEqual(len(changes), 2)
        self.assertFalse(result["complete"])
        self.assertEqual(result["earliest"][1], "files-differ")
        self.assertEqual(result["verifiedThrough"], 1)
        self.assertEqual(result["observations"]["repeatedInputs"], 1)
        self.assertEqual((result["synthetic"]["distinct"], result["observations"]["differing"]), (1,1))

    @cost("tool")
    def test_gap_before_later_success_and_wrong_source_or_replacement(self):
        f = self.producer
        good = self.completed
        selection = sample.Selection(f.lab.repository, self.candidate, sample.BEGIN)
        def omit(interval):
            page = next(row for row in interval["mirror"] if row["kind"] == "PagePublished")
            page["kind"] = "Absent"
        broken = revised(good, omit)
        following = revised(self.later, lambda packet:packet.update(previous=broken[0]["end"]))
        current = cold(f, selection, [broken])
        earlier = current.report(broken[1])["earliest"]
        current = self.reopened(selection, current.checkpoint(), broken[1])
        current.append(f, *following)
        result = current.report(following[1])
        self.assertEqual(result["earliest"], earlier)
        self.assertEqual(earlier[1], "outcome-missing")
        self.assertEqual(result["observations"]["matched"], 1)
        self.assertFalse(result["complete"])
        self.assertEqual(result["verifiedThrough"], 0)
        self.assertEqual(current.checkpoint(), cold(f, selection, [broken,following]).checkpoint())
        def corrupt(interval):
            publication = next(row for row in interval["attempts"] if row.get("seal"))
            publication["seal"]["proof"] = key("damaged")
        damaged = revised(good, corrupt)
        result = cold(f, selection, [damaged]).report(damaged[1])
        self.assertEqual(result["earliest"][1], "producer-unverified")
        self.assertEqual(result["coverage"]["recovered"], 0)
        for invalid in [dict(replacements={"old":"new"}), dict(source="prospective"),
                        dict(edition={}), dict(repository="somewhere else")]:
            bad = revised(good, lambda interval:interval["end"].update(invalid))
            with self.assertRaises(dark.Gap):
                cold(f, selection, [bad])
        with self.assertRaisesRegex(dark.Gap, "interval-discontinuous"):
            cold(f, selection, [good, following])
