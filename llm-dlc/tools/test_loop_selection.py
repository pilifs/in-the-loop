"""A selection can support a proposal without implying review of unseen decisions."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import loop
from loop_review import bundle, digest, edits, encode, engine, files, merkle, native, selection


def fixture(warning=False):
    first = dict(id="source-a", purpose="test", estimate=100, explicit=None, ceiling=500, timeout=400,
                 ratio=1.5, status="passed", warning=False, wall=360, stall=30, contextSha256=digest(b"a"),
                 steps=[dict(index=1, explicit=None, timeout=400, wall=360)])
    rows = [first, dict(first, id="source-b", status="failed"), dict(first, id="source-c", warning=True),
            dict(first, id="source-d", wall=4), dict(id="source-e", gap="missing receipt")]
    history = dict(schema=files.HISTORY, jobs=rows, sourceGaps=2, revision="a" * 40)
    inbox = {"source-a": dict(otherAttention=0, conflicts=0, notificationSha256=digest(b"notice"))}
    pin = digest(encode(history))
    policy = dict(engine.DEFAULT, multiplier=4 if warning else 1, warning=1.4, allow=["test"], keepJobs=["source-d"])
    parent = files.review(history, pin, engine.DEFAULT)
    report = files.review(history, pin, policy, parent)
    package, private, index = bundle.seal_indexed(history, report, inbox)
    return history, package, private, index, bundle.authenticate(package)


class Selection(unittest.TestCase):
    def test_source_signing_requires_an_exact_replay_before_allocating_openings(self):
        history, package, _, _, pin = fixture()
        sha = digest(encode(history))
        policy = dict(engine.DEFAULT, multiplier=1)
        original = files.review(history, sha, policy)
        for mutate in (
            lambda r: r["rows"][0].update(open=1),
            lambda r: r["rows"][0]["steps"][0].update(wall=360.0),
            lambda r: r["rows"][0].update(checkedJournals=False),
            lambda r: r["rows"][1].update(id="source-a"),
            lambda r: r["summary"].update(violations=0),
        ):
            altered = deepcopy(original)
            mutate(altered)
            with patch.object(bundle.secrets, "token_hex", side_effect=AssertionError):
                with self.assertRaisesRegex(ValueError, "differs from replay"):
                    bundle.seal(history, altered, {})
                with self.assertRaisesRegex(ValueError, "differs from replay"):
                    bundle.seal_indexed(history, altered, {})

        bundle.check_decisions(original, deepcopy(original), numbered=False)
        with self.assertRaisesRegex(ValueError, "position 1"):
            bundle.check_decisions(original, original)
        projected, _ = bundle.inspect(package, publisher=pin)
        with self.assertRaisesRegex(ValueError, "time decision"):
            bundle.check_decisions(projected, dict(projected, rows=[
                dict(projected["rows"][0], open=1), *projected["rows"][1:]]))

    def test_source_check_replays_the_returned_child_before_restoring_private_ids(self):
        history, package, private, _, pin = fixture()
        signed, evidence = bundle.inspect(package, publisher=pin)
        child = files.review(package["history"], signed["historySha256"],
                             dict(signed["policy"], keepJobs=["job-000001"]), signed)
        inbox = private["inbox"]
        for mutate in (
            lambda r: r["rows"][0].update(open=0),
            lambda r: r["fork"].update(decisionsSha256="a" * 64),
            lambda r: r["inbox"].update(linked=0),
        ):
            altered = deepcopy(child)
            mutate(altered)
            with self.assertRaisesRegex(ValueError, "differs from replay"):
                bundle.reconcile(package, evidence, altered, history, inbox, None)
            self.assertFalse(evidence["sourceChecked"])
        restored = bundle.reconcile(package, evidence, child, history, inbox, None)
        self.assertEqual(restored["policy"]["keepJobs"], ["source-a"])
        self.assertTrue(evidence["sourceChecked"])

    def test_follow_two_proposals_opens_only_the_edits_and_next_match(self):
        history, _, _, _, _ = fixture()
        # The old duration rule needs a warning the first row never recorded.
        fact = history["jobs"][0]
        history["jobs"] = [dict(fact, id=str(i)) for i in range(9)]
        history["jobs"][0].update(warning=None, ratio=None)
        report = files.review(history, digest(encode(history)), dict(engine.DEFAULT, multiplier=1, warning=1.4,
                                                                    keepJobs=["8"]))
        package, _, index = bundle.seal_indexed(history, report, {})
        pin = bundle.authenticate(package)
        parent, _ = bundle.inspect(package, publisher=pin)
        full = selection.Index(parent)
        a, b, c, d, e = [r["id"] for r in parent["rows"][:5]]
        source = full.select(index, ["crossing"], [])

        def pinned(doc):
            raw = encode(doc) + b"\n"
            return raw, digest(raw)

        view = selection.Disclosure(source, pin)
        left, right = view.protect([a, d]), view.protect([a, b])
        patches = [pinned(left), pinned(right)]
        combined = view.protect([a, b, d])
        policy, preview = edits.read(files.Embedded(encode(combined) + b"\n"), parent, package=package, publisher=pin)
        child = files.review(package["history"], parent["historySha256"], policy, parent)
        edits.check(child, preview)
        for library in (native.library(), None):
            with patch.object(native, "library", return_value=library):
                full = selection.Index(parent)
                packet = deepcopy(source)
                view = selection.Disclosure(packet, pin)
                packet["inputs"][0][0]["warning"] = True
                narrow, result = view.after(patches, ["crossing"], first=True)
                self.assertEqual(narrow, full.select(index, [], [a, b, c, d]))
                self.assertEqual(result["matches"], [c])
                self.assertEqual(result["patchSha256"], pinned(combined)[1])
                self.assertEqual(result["preview"], preview)
                self.assertEqual(result["rows"], [child["rows"][i] for i in (0, 1, 3)])
                selected = selection.verify(narrow, pin, ["crossing"], after=patches, first=True, proposal=True)
                self.assertEqual(selected["after"], result)
                self.assertEqual(selected["proposal"], view.protect([a, b, c, d]))
                self.assertNotIn("firstFor", selected)
                for labels in ([], ["crossing"], ["unknown"], ["unknown", "crossing"]):
                    subset, answer = view.after(patches[::-1], labels)
                    self.assertEqual(answer["patchSha256"], result["patchSha256"])
                    expected = [r["id"] for r in child["rows"] if r["outcome"] == "unknown" and "unknown" in labels
                                or "crossing" in labels and any(s["crossed"] for s in r["steps"])]
                    self.assertEqual(answer["matches"], expected)
                    self.assertEqual(subset, full.select(index, [], sorted({a, b, d, *expected})))
                with self.assertRaisesRegex(ValueError, "differs from requested"):
                    selection.verify(source, pin, ["crossing"], after=patches, first=True)
                with self.assertRaisesRegex(ValueError, "required label"):
                    view_only_edits = selection.Disclosure(full.select(index, [], [a, b, d, e]), pin)
                    view_only_edits.after(patches, ["crossing"], first=True)
                # Returned data must not change a subsequent query.
                result["rows"][0]["evidence"]["wall"] = 7
                narrow["index"]["body"]["totals"].clear()
                self.assertEqual(view.after(patches, ["crossing"], first=True)[1]["preview"], preview)
                self.assertEqual(view.protect([a, b, d]), combined)

    def test_follow_requires_an_exact_preview_even_if_another_proposal_covers_the_edit(self):
        _, package, _, index, pin = fixture()
        full = selection.prepare(package, index, pin)
        packet = full.select(index, ["crossing"], [])
        view = selection.Disclosure(packet, pin)
        one = view.protect(["job-000001"])
        both = view.protect()

        def pinned(doc):
            raw = encode(doc) + b"\n"
            return raw, digest(raw)

        for invalid in [
            (pinned(one)[0], "0" * 64), pinned(dict(one, schema=edits.SCHEMA)),
            pinned(dict(one, keepJobs=one["keepJobs"][:1])), pinned(dict(one, preview=both["preview"])),
            pinned(dict(one, keepJobs=["job-000002", "job-000004"])), pinned(dict(one, index=fixture()[3])),
            pinned(dict(one, preview=dict(one["preview"], crossings=True))),
            pinned(dict(one, extra=[])),
        ]:
            with self.assertRaises(ValueError):
                view.after([pinned(both), invalid], ["crossing"])
        with self.assertRaises(ValueError):
            view.after([], ["crossing"])
        self.assertEqual(view.after([pinned(both)], ["crossing"], first=True)[1]["matches"], [])

        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            src, left, joint, out, subset = [Path(folder) / name for name in ("src", "left", "both", "out", "subset")]
            src.write_bytes(pinned(packet)[0])
            left.write_bytes(pinned(one)[0])
            joint.write_bytes(pinned(both)[0])
            args = ["select", str(src), "--publisher", pin, "--after", str(left), pinned(one)[1],
                    "--match", "crossing", "--first", "--protect", str(out), "--out", str(subset)]
            bad = args + ["--after", str(joint), pinned(one)[1]]
            with self.assertRaisesRegex(ValueError, "supplied pin"):
                selection.run(loop.parser().parse_args(bad))
            self.assertFalse(out.exists() or subset.exists())
            self.assertEqual(selection.run(loop.parser().parse_args(args)), 1)
            self.assertEqual(out.read_bytes(), joint.read_bytes())
            self.assertEqual(subset.read_bytes(), src.read_bytes())

    def test_crossings_with_earlier_exceptions_replay_and_restore_a_full_patch(self):
        history, package, private, index, pin = fixture()
        parent, _ = bundle.inspect(package, publisher=pin)
        table = selection.prepare(package, index, pin)
        packet = table.select(index, ["crossing"], [])
        self.assertNotIn(b"source-a", encode(packet))
        self.assertNotIn(private["nonces"][0].encode(), encode(packet))
        self.assertNotIn(package["history"]["jobs"][2]["commitment"].encode(), encode(packet))
        opening = bundle.disclose(package, private, history, "job-000001")
        answer = selection.verify(packet, pin, ["crossing"], openings=[opening])
        self.assertEqual((answer["selected"], answer["withheld"], answer["sourceGaps"]), (2, 3, 2))
        self.assertEqual(answer["withheldViolations"], 1)
        self.assertFalse(answer["fullReportChecked"] or answer["sourceChecked"])
        self.assertEqual(answer["opened"]["job-000001"]["fact"], history["jobs"][0])
        self.assertEqual(encode(answer["rows"]), encode(parent["rows"][:2]))
        proposal = selection.protect(answer)
        self.assertEqual(proposal["keepJobs"], ["job-000001", "job-000002", "job-000004"])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "patch"
            path.write_bytes(encode(proposal))
            policy, preview = edits.read(path, parent)
            child = files.review(package["history"], parent["historySha256"], policy, parent)
            edits.check(child, preview)
        self.assertEqual((preview["crossings"], preview["violations"], preview["inboxChanges"]), (0, 1, 0))

    def test_indexed_proposal_checks_the_entire_child_even_when_counts_agree(self):
        history, _, _, _, _ = fixture()
        # An exception restores the old timeout, exposing a missing warning.
        # Either edit has exactly the same consequences in the totals.
        first = dict(history["jobs"][0], warning=None, ratio=None)
        history["jobs"] = [dict(first, id=str(i)) for i in range(3)]
        report = files.review(history, digest(encode(history)), dict(engine.DEFAULT, multiplier=1, warning=1.4))
        package, _, index = bundle.seal_indexed(history, report, {})
        pin = bundle.authenticate(package)
        parent, _ = bundle.inspect(package, publisher=pin)
        full = selection.Index(parent)
        packet = full.select(index, ["crossing"], [])
        view = selection.Disclosure(packet, pin)
        a, b = "job-000001", "job-000002"
        one, two = view.protect([a]), view.protect([b])
        self.assertEqual(one["preview"]["unknown"], 1)
        self.assertEqual(dict(one["preview"], root=None), dict(two["preview"], root=None))
        self.assertNotEqual(one["preview"]["root"], two["preview"]["root"])
        first = full.select(index, ["crossing"], [], first=True)
        self.assertEqual(selection.verify(first, pin, ["crossing"], first=True, proposal=True)["proposal"], one)
        with self.assertRaises(ValueError):
            selection.Disclosure(first, pin).protect([b])
        for jobs in ([], [a, a], ["job-000004"]):
            with self.assertRaises(ValueError):
                view.protect(jobs)

        def apply(doc, expected=None):
            raw = encode(doc) + b"\n"
            policy, preview = edits.read(files.Embedded(raw), parent, package=package, publisher=pin, pin=expected)
            child = files.review(package["history"], parent["historySha256"], policy, parent)
            edits.check(child, preview)
            return child

        expected = digest(encode(one) + b"\n")
        child = apply(one, expected)
        self.assertEqual(child["rows"][0]["outcome"], "unknown")
        with self.assertRaisesRegex(ValueError, "supplied pin"):
            apply(two, expected)
        with self.assertRaisesRegex(ValueError, "differ from full replay"):
            apply(dict(one, keepJobs=[b]))
        with self.assertRaisesRegex(ValueError, "differ from full replay"):
            apply(dict(one, preview=dict(one["preview"], unknown=True)))
        # A full replay also catches a change outside the edited positions.
        child["rows"][2]["evidence"]["wall"] = 360.0
        with self.assertRaisesRegex(ValueError, "differ from full replay"):
            edits.check(child, one["preview"])

    def test_indexed_patch_needs_the_exact_signed_parent_and_never_carries_openings(self):
        history, package, private, index, pin = fixture()
        parent, _ = bundle.inspect(package, publisher=pin)
        full = selection.Index(parent)
        packet = full.select(index, ["crossing"], [])
        opening = bundle.disclose(package, private, history, "job-000001")
        result = selection.verify(packet, pin, ["crossing"], openings=[opening], proposal=True)
        proposal = result["proposal"]
        raw = encode(proposal) + b"\n"
        self.assertNotIn(opening["nonce"].encode(), raw)
        self.assertNotIn(b"source-a", raw)
        self.assertEqual(proposal["keepJobs"], ["job-000001", "job-000002", "job-000004"])
        self.assertEqual(proposal["preview"]["violations"], 1)
        self.assertEqual(proposal["preview"]["inboxOpen"], 0)
        with patch.object(native, "library", return_value=None):
            self.assertEqual(encode(selection.Disclosure(packet, pin).protect()) + b"\n", raw)
        base = files.Embedded(raw)
        changed = deepcopy(package)
        changed["history"]["jobs"][0]["status"] = "failed"
        for origin, signer in ((None, pin), (package, None), (package, "0" * 64),
                               (dict(package, signature="0" * 128), pin), (changed, pin)):
            with self.assertRaises(ValueError):
                edits.read(base, parent, package=origin, publisher=signer)
        with self.assertRaisesRegex(ValueError, "signed parent"):
            edits.read(base, dict(parent, fork=None), package=package, publisher=pin)
        altered = deepcopy(proposal)
        altered["index"]["body"]["sourceGaps"] += 1
        for invalid in (raw[:-1], b'{"schema":0,' + raw[1:], encode(altered) + b"\n",
                        encode(dict(proposal, preview=edits.counts(parent))) + b"\n",
                        encode(dict(proposal, keepJobs=["job-000001"])) + b"\n",
                        encode(dict(proposal, keepJobs=["job-000003", "job-000004"])) + b"\n"):
            with self.assertRaises(ValueError):
                edits.read(files.Embedded(invalid), parent, package=package, publisher=pin)
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            source, out = (Path(folder) / name for name in ("source", "patch"))
            source.write_bytes(encode(packet) + b"\n")
            args = ["select", str(source), "--publisher", pin, "--match", "crossing", "--protect", str(out)]
            with self.assertRaisesRegex(ValueError, "supplied pin"):
                selection.run(loop.parser().parse_args(args + ["--expect-patch", "0" * 64]))
            self.assertFalse(out.exists())
            self.assertEqual(selection.run(loop.parser().parse_args(args + ["--expect-patch", digest(raw)])), 1)
            self.assertEqual(out.read_bytes(), raw)
            args = ["diff", "package", "--publisher", pin, "--expect-patch", digest(raw)]
            with self.assertRaisesRegex(ValueError, "requires"):
                loop.proposal(loop.parser().parse_args(args), package["history"], parent["historySha256"], parent)
            parsed = loop.parser().parse_args(args + ["--patch", str(out)])
            child = loop.proposal(parsed, package["history"], parent["historySha256"], parent, package=package)
            self.assertEqual(selection.Index(child).root, proposal["preview"]["root"])
            self.assertEqual(bundle.reconcile(package, bundle.inspect(package)[1], child, history, private["inbox"],
                                              None)["policy"]["keepJobs"], ["source-a", "source-b", "source-d"])

    def test_same_selection_with_and_without_native_code_and_empty_matches(self):
        _, package, _, index, pin = fixture(warning=True)
        table = selection.prepare(package, index, pin)
        matches, jobs = ["inbox-change", "unknown"], ["job-000004"]
        packet = table.select(index, matches, jobs)
        result = selection.verify(packet, pin, matches, jobs)
        self.assertEqual([row["id"] for row in result["rows"]],
                         ["job-000001", "job-000003", "job-000004", "job-000005"])
        self.assertEqual(selection.protect(result)["preview"]["inboxChanges"], 0)
        empty = table.select(index, ["crossing"], [])
        self.assertEqual(selection.verify(empty, pin, ["crossing"])["selected"], 0)
        with patch.object(native, "library", return_value=None):
            self.assertEqual(encode(selection.prepare(package, index, pin).select(index, matches, jobs)), encode(packet))
            self.assertEqual(encode(selection.verify(packet, pin, matches, jobs)), encode(result))
            self.assertEqual(selection.verify(empty, pin, ["crossing"])["withheld"], 5)
        with self.assertRaisesRegex(ValueError, "requested jobs"):
            selection.verify(empty, pin, ["unknown"])
        with self.assertRaisesRegex(ValueError, "requested jobs"):
            selection.verify(packet, pin, ["inbox-change", "unknown"])

    def test_missing_match_valid_subset_and_repeated_or_unrelated_openings(self):
        history, package, private, index, pin = fixture()
        table = selection.prepare(package, index, pin)
        packet = table.select(index, ["passed-crossing"], [])
        with self.assertRaisesRegex(ValueError, "omits"):
            selection.verify(packet, pin, ["crossing"])
        a, b = [bundle.disclose(package, private, history, f"job-00000{i}") for i in (1, 2)]
        for openings in ([a, a], [b], [dict(a, nonce=b["nonce"])], [dict(a, index=True)],
                         [dict(a, notification=dict(a["notification"], conflicts=0.0))]):
            with self.assertRaises(ValueError):
                selection.verify(packet, pin, ["passed-crossing"], openings=openings)
        _, other, _, second, second_pin = fixture()
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            selection.prepare(other, index, pin)
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            selection.verify(packet, second_pin, ["passed-crossing"])
        with self.assertRaises(ValueError):
            selection.verify(dict(packet, index=second), second_pin, ["passed-crossing"])

    def test_corrupt_counts_proofs_projection_and_notification_are_rejected(self):
        _, package, _, index, pin = fixture()
        table = selection.prepare(package, index, pin)
        original = table.select(index, ["crossing"], [])
        for change in (
                lambda p: p["inputs"].reverse(), lambda p: p["inputs"].pop(),
                lambda p: p["inputs"][0][0].update(wall=360.0), lambda p: p["inputs"][0][0].update(extra=False),
                lambda p: p["inputs"][0].__setitem__(1, None), lambda p: p["inputs"][0][1].update(conflicts=False),
                lambda p: p["hidden"].pop(), lambda p: p["hidden"].reverse(),
                lambda p: p["hidden"][0].__setitem__(0, True), lambda p: p["hidden"][0].__setitem__(0, 0),
                lambda p: p["index"]["body"].update(sourceGaps=0), lambda p: p.update(extra=[])):
            packet = deepcopy(original)
            change(packet)
            with self.assertRaises(ValueError):
                selection.verify(packet, pin, ["crossing"])
            with patch.object(native, "library", return_value=None), self.assertRaises(ValueError):
                selection.verify(packet, pin, ["crossing"])
        for jobs in [[], ["job-000000"], ["job-000001"] * 2, ["job-000006"]]:
            with self.assertRaises(ValueError):
                table.select(index, [], jobs)

    def test_a_hidden_baseline_violation_is_an_alert_even_on_a_negative_query(self):
        _, package, _, index, pin = fixture()
        packet = selection.prepare(package, index, pin).select(index, ["unexpected"], [])
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), redirect_stderr(StringIO()) as err:
            path = Path(folder) / "selection"
            path.write_bytes(encode(packet) + b"\n")
            args = loop.parser().parse_args(["select", str(path), "--publisher", pin, "--match", "unexpected"])
            self.assertEqual(selection.run(args), 1)
            self.assertIn("1 reported outside", err.getvalue())

    def test_first_matching_job_excludes_a_later_genuine_opening_and_preserves_hidden_alerts(self):
        _, package, _, index, pin = fixture()
        table = selection.prepare(package, index, pin)
        labels = ["unknown"]
        first = table.select(index, labels, [], first=True)
        result = selection.verify(first, pin, labels, first=True)
        self.assertEqual(result["firstFor"], labels)
        self.assertNotIn("unknown", result["completeFor"])
        self.assertEqual([row["id"] for row in result["rows"]], ["job-000003"])
        later = table.select(index, [], ["job-000005"])
        both = table.select(index, labels, [])
        other = table.select(index, [], ["job-000004"])
        negative = table.select(index, ["unexpected"], [], first=True)
        self.assertEqual(selection.verify(negative, pin, ["unexpected"], first=True)["selected"], 0)
        self.assertEqual(len(negative["hidden"]), 1)
        union = ["unknown", "crossing"]
        earliest = table.select(index, union, [], first=True)
        hit = selection.verify(earliest, pin, union, first=True)
        self.assertEqual(hit["rows"][0]["id"], "job-000001")
        self.assertEqual(hit["withheldViolations"], 1)
        self.assertEqual(selection.protect(hit)["keepJobs"], ["job-000001", "job-000004"])
        with self.assertRaises(ValueError):
            selection.verify(first, pin, labels)
        for matches, jobs in (([], []), (labels, ["job-000002"]), (labels * 2, [])):
            with self.assertRaises(ValueError):
                table.select(index, matches, jobs, first=True)
        forged = deepcopy(first)
        forged["hidden"][0][0] ^= 1

        def check():
            for candidate in (later, other, both, negative, forged):
                with self.assertRaises(ValueError):
                    selection.verify(candidate, pin, labels, first=True)
            with self.assertRaises(ValueError):
                selection.verify(first, pin, union, first=True)

        check()
        with patch.object(native, "library", return_value=None):
            portable = selection.prepare(package, index, pin)
            self.assertEqual(encode(portable.select(index, labels, [], first=True)), encode(first))
            self.assertEqual(encode(selection.verify(first, pin, labels, first=True)), encode(result))
            check()

    def test_teammates_can_reselect_exactly_the_requested_rows_without_the_package(self):
        history, package, private, index, pin = fixture()
        full = selection.prepare(package, index, pin)
        one = full.select(index, [], ["job-000001", "job-000004"])
        two = full.select(index, [], ["job-000002", "job-000004", "job-000005"])
        target = full.select(index, ["crossing"], [])
        opening = bundle.disclose(package, private, history, "job-000001")
        for inputs in ((one, two), (two, one, two)):
            view = selection.Disclosure(inputs[0], pin, inputs[1:])
            narrowed = view.select(["crossing"], [])
            self.assertEqual(encode(narrowed), encode(target))
            answer = selection.verify(narrowed, pin, ["crossing"], openings=[opening])
            self.assertFalse(answer["fullReportChecked"])
            self.assertEqual(answer["withheldViolations"], 1)
            for matches, jobs, first in [(["crossing"], [], True), (["unexpected"], [], False),
                                         (["open"], ["job-000005"], False), ([], ["job-000004"], False)]:
                self.assertEqual(encode(view.select(matches, jobs, first=first)),
                                 encode(full.select(index, matches, jobs, first=first)))
            with self.assertRaisesRegex(ValueError, "job-000003"):
                view.select(["unknown"], [], first=True)
        first = full.select(index, ["crossing"], [], first=True)
        with patch.object(native, "library", return_value=None):
            view = selection.Disclosure(two, pin, [one])
            self.assertEqual(encode(view.select(["crossing"], [])), encode(target))
            self.assertEqual(encode(view.select(["crossing"], [], first=True)), encode(first))
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            a, b, out = (Path(folder) / name for name in ("a", "b", "out"))
            for path, value in ((a, one), (b, two)):
                path.write_bytes(encode(value) + b"\n")
            cmd = ["select", str(b), "--publisher", pin, "--match", "crossing", "--out", str(out)]
            with self.assertRaisesRegex(ValueError, "job-000001"):
                selection.run(loop.parser().parse_args(cmd + ["--first"]))
            self.assertFalse(out.exists())
            self.assertEqual(selection.run(loop.parser().parse_args(cmd + ["--combine", str(a)])), 1)
            self.assertEqual(out.read_bytes(), encode(target) + b"\n")

    def test_every_path_must_be_valid_even_when_redundant_or_outside_the_new_query(self):
        _, package, _, index, pin = fixture()
        full = selection.prepare(package, index, pin)
        all_rows = full.select(index, ["unknown", "crossing"], ["job-000004"])
        overlap = full.select(index, [], ["job-000003"])
        for change in (lambda p: p["hidden"].pop(), lambda p: p["hidden"].reverse(),
                       lambda p: p["hidden"][0].__setitem__(0, True),
                       lambda p: p["inputs"][0][0].update(wall=360.0),
                       lambda p: p["index"]["body"].update(sourceGaps=3),
                       lambda p: p.update(extra=False)):
            bad = deepcopy(overlap)
            change(bad)
            with self.assertRaises(ValueError):
                selection.Disclosure(all_rows, pin, [bad])
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            selection.Disclosure(all_rows, fixture()[-1], [overlap])
        with self.assertRaisesRegex(ValueError, "same signed index"):
            selection.Disclosure(all_rows, pin, [dict(overlap, index=fixture()[3])])

    def test_signed_totals_must_fit_the_lengths_of_the_actual_hidden_spans(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        _, package, _, index, pin = fixture()
        full = selection.prepare(package, index, pin)
        # The only violation bit is on leaf three. Opening leaf four
        # leaves that sibling unable to account for two claimed violations.
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        signer = digest(public)
        body = dict(index["body"], publisher=public.hex(), totals=dict(index["body"]["totals"], violations=2))
        signed = dict(body=body, signature=key.sign(encode(body)).hex())
        coarse = full.select(signed, ["unexpected"], [])
        self.assertEqual(selection.verify(coarse, signer, ["unexpected"])["withheldViolations"], 2)
        precise = full.select(signed, [], ["job-000004"])
        with self.assertRaisesRegex(ValueError, "hidden evidence bounds"):
            selection.verify(precise, signer, jobs=["job-000004"])
        with self.assertRaisesRegex(ValueError, "hidden evidence bounds"):
            selection.Disclosure(coarse, signer, [precise])
        body["totals"]["violations"] = 3
        signed["signature"] = key.sign(encode(body)).hex()
        with self.assertRaisesRegex(ValueError, "publisher counts"):
            selection.verify(coarse, signer, ["unexpected"])

    def test_each_ragged_boundary_agrees_with_the_source_only_reader(self):
        for count in (1, 2, 3, 5, 8, 17, 31, 32, 33, 127, 128, 129):
            rows = [[1 << (i % 64), digest(encode(i))] for i in range(count)]
            index = merkle.Index(rows)
            with patch.object(native, "library", return_value=None):
                portable = merkle.Index(rows)
            for mask in (0, 1, 1 << 63, 2**64 - 1):
                head, chosen, proof = index.first(mask)
                self.assertEqual((head, chosen, proof), tuple(portable.first(mask)))
                self.assertEqual(chosen, [j for j, (labels, _) in enumerate(rows) if labels & mask][:1])
                kept = [[j, *rows[j]] for j in chosen]
                lost = merkle.verify_first(head, mask, kept, proof)
                with patch.object(native, "library", return_value=None):
                    self.assertEqual(merkle.verify_first(head, mask, kept, proof), lost)
                answer = root, selected, hidden = index.select(mask, [count - 1])
                self.assertEqual(answer, portable.select(mask, [count - 1]))
                shown = [[pos, *rows[pos]] for pos in selected]
                omitted = merkle.verify(root, shown, hidden)
                self.assertFalse(omitted & mask)
                with patch.object(native, "library", return_value=None):
                    self.assertEqual(omitted, merkle.verify(root, shown, hidden))


class Revisions(unittest.TestCase):
    def test_disclosed_edits_require_visible_leaves_and_checked_counts(self):
        rows = [[1 << i, digest(encode(i))] for i in range(7)]
        edits = [[1, 9, digest(b"first")], [6, 2, digest(b"last")]]
        child = [*rows[:1], edits[0][1:], *rows[2:6], edits[1][1:]]
        root, chosen, hidden = merkle.Index(rows).select(0, [1, 5, 6])
        shown = [[i, *rows[i]] for i in chosen]
        expected = merkle.Index(child).select(0, [])[0]
        for library in (native.library(), None):
            with patch.object(native, "library", return_value=library):
                view = merkle.Disclosure(root, [(shown, hidden)])
                self.assertEqual(view.revise(edits, [1] * 7), (expected, [2, 1, 1, 2, 1, 1, 0]))
                self.assertEqual(view.revise(edits, [1]), (expected, [2]))
                self.assertEqual(view.revise([]), (root, []))
                with self.assertRaises(merkle.Withheld):
                    view.revise([[0, *rows[0]]])
                for bad in [edits[::-1], edits * 2, [[True, *rows[0]]], [[7, *rows[0]]],
                            [[1, 2**64, rows[0][1]]], [[1, 1, "A" * 64]]]:
                    with self.assertRaises(ValueError):
                        view.revise(bad)
                for totals in ([True], [0], [6], [1, 0], [1, 2], [1] * 65):
                    with self.assertRaises(ValueError):
                        view.revise(edits, totals)
                self.assertEqual(view.select(0, chosen), [root, chosen, hidden])


class OrderedComparisons(unittest.TestCase):
    def test_reduction_covers_typed_inputs_and_keeps_the_first_mandatory_witness(self):
        from loop_review import corpus, runner_case

        calls = [encode(["rule", value]) for value in (0, False, 0.0, -0.0)]
        a, b, c, d = calls
        inputs = [{a, b}, {c, a}, {b, d}, {c}, {d}, set()]
        rows = dict(zip("abcdef", inputs))
        for backend in (native.library(), None):
            with patch.object(native, "library", return_value=backend):
                self.assertEqual(runner_case._cover(rows, iter(["a", "d", "f"])), (list("acdf"), {"rule": 4}))
                with self.assertRaises(ValueError):
                    runner_case._cover(rows, ["gone"])
                events = [(0, a), (5, b), (1, a), (2, b), (0, c)]
                self.assertEqual(corpus.regression(inputs, required=[3], witnesses=events),
                                 ([0, 2, 3, 5], [0, 1, 4]))
                for bad in ([(0, a), (True, a)], [(-1, a)], [(0, a), (6, a)], [(0, 0.0)]):
                    with self.assertRaises(ValueError):
                        corpus.regression(inputs, witnesses=bad)

    def test_reduction_keeps_first_differences_per_category_with_their_intact_inputs(self):
        from loop_review import control_cases

        rows = [dict(id=i, control=7, verdict="established") for i in range(3)]
        labels = [(kind, i) for i in range(3) for kind in ("history", "invariant")]
        good = dict(verdict="established", sides={})
        old = dict(verdict="open", sides={"fix": 1})
        expected = [good, old] * 3
        first = [good, old, good, dict(old, sides={"fix": True}), old, good]
        other = [good, old, good, old, good, dict(old, sides={"fix": 1.0})]
        keep, (a, b) = control_cases._select(rows, labels, expected, [first, other])
        self.assertEqual(keep, {0, 1, 2})
        self.assertEqual([a["invariant"]["call"], a["history"]["call"], b["invariant"]["call"]], [3, 4, 5])
        self.assertEqual(a["invariant"]["group"], 1)
        with self.assertRaises(ValueError):
            control_cases._select(rows, labels, expected, [other[:-1]])
        with self.assertRaises(ValueError):
            control_cases._select(rows, labels[1:], expected[1:], [])

    def test_separate_readers_find_the_same_first_difference_and_reject_later_openings(self):
        from loop_review import corpus
        basis = digest(b"recovery")
        initial = [(str(i), {"status": 0, "confirmed": True}) for i in range(18)]
        changed = initial.copy()
        changed[7] = ("7", {"status": False, "confirmed": 1})
        changed[14] = ("14", {"status": 0., "confirmed": True})

        def check():
            a = corpus.Tape(basis, initial)
            b = corpus.Tape(basis, changed)
            self.assertEqual(a.compare(a)["common"], 18)
            receipt = a.compare(b)
            self.assertEqual(receipt["common"], 7)
            self.assertFalse(corpus.verify(receipt, basis, a.root, b.root))
            self.assertNotIn(b"confirmed", encode(receipt))
            for rows in ([], initial[:1], initial[:7], initial[:-1]):
                short = corpus.Tape(basis, rows)
                self.assertEqual(short.compare(a)["common"], len(rows))
                self.assertEqual(a.compare(short)["after"], [None, []])
            for edit in (
                dict(before=receipt["after"]), dict(common=False), dict(observed=a.root),
                dict(common=14, before=a.opening(14), after=b.opening(14)),
                dict(common=17, before=a.opening(17), after=b.opening(17)),
                dict(after=[None, []]), dict(basisSha256=digest(b"other")),
            ):
                with self.assertRaises(ValueError):
                    corpus.verify(receipt | edit, basis, a.root, b.root)
            return receipt
        result = check()
        with patch.object(native, "library", return_value=None):
            self.assertEqual(encode(check()), encode(result))

    def test_eof_and_single_record_openings_reject_ambiguous_values(self):
        def check():
            row = [0, digest(b"one")]
            root = merkle.Index([row]).select(0, [])[0]
            with self.assertRaises(ValueError):
                merkle.verify_boundary(0, (root, row, []), (root, tuple(row), []))
            for other in ((root, None, None), (root + [0], None, []), (root, None, [row]),
                          ([True, root[1]], None, []), (root, None, [], [])):
                with self.assertRaises(ValueError):
                    merkle.verify_boundary(1, (root, None, []), other)
        check()
        with patch.object(native, "library", return_value=None):
            check()


class TurnUpdates(unittest.TestCase):
    def test_a_turn_is_verified_once_and_only_new_interruptions_leave_the_publisher(self):
        from loop_review import turns

        receipts, _ = turns.example()
        rows, pin = turns.history(receipts)
        for library in (native.library(), None):
            with patch.object(native, "library", return_value=library):
                log = turns.Publisher()
                packets = []
                with patch.object(turns, "inspect", wraps=turns.inspect) as verify:
                    for n, raw in enumerate(receipts):
                        self.assertEqual(log.append(n, iter([raw])), [rows[n]["gap"]])
                        packet = log.interruptions(n)
                        self.assertEqual(len(packet["selected"]), int(n == 5))
                        packets.append((packet, turns._cut(packet["root"])))
                    self.assertEqual(log.history_sha256, pin)
                    full = log.interruptions()
                    self.assertEqual(verify.call_count, len(receipts))
                self.assertEqual(turns.follow(packets)[1], full)
                full["selected"][0][1].clear()
                self.assertEqual(log.interruptions(), turns.interruptions(receipts, rows))
                hidden = [*rows[:5], dict(rows[5], status="complete"), *rows[6:]]
                with self.assertRaisesRegex(ValueError, "verified selection"):
                    turns.interruptions(receipts, hidden, since=7)

    def test_stream_refuses_a_bad_last_receipt_without_losing_the_next_batch(self):
        from io import BytesIO
        import json
        from loop_review import turns

        raw, _ = turns.example()
        receipts = [item.decode("ascii") for item in raw]

        def batch(first, items):
            return encode(dict(first=first, receipts=items)) + b"\n"

        source = b"".join([
            batch(False, receipts[:3]), batch(0, receipts[:3]), batch(2, receipts[3:]),
            batch(3, receipts[3:6] + receipts[:1]), batch(3, receipts[3:6] + ["private content"]),
            batch(3, []), batch(3, receipts[3:]), batch(8, [receipts[-1]]).rstrip(),
        ])
        expected = None
        for library in (native.library(), None):
            with patch.object(native, "library", return_value=library):
                out = BytesIO()
                self.assertEqual(turns.stream_interruptions(BytesIO(source), out), 1)
                self.assertNotIn(b"private content", out.getvalue())
                result = list(map(json.loads, out.getvalue().splitlines()))
                self.assertEqual(result[0], dict(count=0, refused=True, historySha256=None))
                prefix = turns.history(raw[:3])[1]
                self.assertEqual(result[2:6], [dict(count=3, refused=True, historySha256=prefix)] * 4)
                self.assertEqual(result[-1], dict(count=8, refused=True, historySha256=turns.history(raw)[1]))
                report, _ = turns.follow([(result[i]["packet"], result[i]["rootSha256"]) for i in (1, 6)])
                self.assertEqual(digest(encode(report)), "90e65e47de599faaf28d5a419db15bb9062f81649a7ed7c8ba90228483a515af")
                if expected is not None:
                    self.assertEqual(out.getvalue(), expected)
                expected = out.getvalue()

    def test_only_new_interruptions_travel_and_the_last_packet_reproduces_direct_extraction(self):
        from loop_review import turns
        receipts, _ = turns.example()
        rows, _ = turns.history(receipts)
        packets, start = [], 0
        for end in (3, 5, 6, 7, 8):
            packet = turns.interruptions(receipts[:end], rows[:end], start)
            self.assertEqual(len(packet["selected"]), int(end == 6))
            if end != 6:
                self.assertNotIn(b'"signature"', encode(packet))
            packets.append((packet, turns._cut(packet["root"])))
            report, combined = turns.follow(packets)
            self.assertEqual(combined, turns.interruptions(receipts[:end], rows[:end]))
            self.assertEqual(report["withheld"], end - int(end >= 6))
            with patch.object(native, "library", return_value=None):
                self.assertEqual(packet, turns.interruptions(receipts[:end], rows[:end], start))
                self.assertEqual((report, combined), turns.follow(packets))
            start = end
        self.assertEqual(report["rows"][0]["number"], 6)
        self.assertEqual(digest(encode(report)), "90e65e47de599faaf28d5a419db15bb9062f81649a7ed7c8ba90228483a515af")
        with self.assertRaises(ValueError):
            turns.follow(packets[1:])
        with self.assertRaises(ValueError):
            turns.follow(packets[:1] + packets[2:])

    def test_a_rewritten_prefix_a_hidden_interruption_and_a_retyped_node_are_rejected(self):
        from loop_review import turns
        receipts, _ = turns.example()
        rows, _ = turns.history(receipts)
        first = turns.interruptions(receipts[:3], rows[:3])
        old = first, turns._cut(first["root"])
        events = turns.interruptions(receipts, rows, 3)
        pin = turns._cut(events["root"])
        _, _, opaque = merkle.Index([turns._record(row) for row in rows]).since(3, 0)
        edited = deepcopy(events)
        edited["selected"][0][1][0]["body"]["unixNs"] += 1
        retyped = deepcopy(events)
        retyped["hidden"][0][0] = False
        wrong = turns.interruptions(receipts[1:4], rows[1:4])
        with self.assertRaisesRegex(ValueError, "verified selection"):
            turns.interruptions(receipts[::-1], rows)
        with self.assertRaisesRegex(ValueError, "verified selection"):
            turns.interruptions(receipts, [dict(rows[0], status="unconfirmed"), *rows[1:]])
        for before, packet, expected in (
                ((wrong, turns._cut(wrong["root"])), events, pin), (old, events, old[1]),
                (old, edited, pin), (old, retyped, pin), (old, events | dict(since=True), pin),
                (old, events | dict(selected=[], hidden=opaque), pin),
                (old, events | dict(hidden=events["hidden"] + events["hidden"][:1]), pin)):
            with self.assertRaises(ValueError):
                turns.follow([before, (packet, expected)])
            with patch.object(native, "library", return_value=None), self.assertRaises(ValueError):
                turns.follow([before, (packet, expected)])

    def test_unconfirmed_start_is_visible_and_a_later_close_cannot_silently_replace_it(self):
        from loop_review import turns
        receipts, _ = turns.example()
        start = receipts[0].splitlines(keepends=True)[0]
        first = turns.interruptions([start], [turns.inspect(start)])
        old = first, turns._cut(first["root"])
        report, _ = turns.follow([old])
        self.assertEqual((report["unconfirmed"], report["interrupted"]), (1, 0))
        rows, _ = turns.history(receipts)
        other = turns.interruptions(receipts, rows, 1)
        with self.assertRaises(ValueError):
            turns.follow([old, (other, turns._cut(other["root"]))])

    def test_a_failed_extension_preserves_queries_and_hidden_counts(self):
        records = [[i % 2, digest(bytes([i]))] for i in range(30)]
        for library in (native.library(), None):
            with patch.object(native, "library", return_value=library):
                prior = merkle.Index(records[:1]).select(1, [])[0]
                # A silent update can absorb an older hidden boundary.
                quiet = merkle.Disclosure(merkle.Index(records[1:2]).select(1, [])[0], [])
                root, _, hidden = merkle.Index(records[1:6]).since(1, 0)
                quiet.advance(root, 0, [], hidden)
                self.assertEqual(quiet.bounds([1]), [[1, 5]])
                view = merkle.Disclosure(prior, [])
                for n in (5, 6, 13, 16, 29, 30):
                    old = view.root
                    tree = merkle.Index(records[:n])
                    root, indices, hidden = tree.since(old[0], 1)
                    shown = [[i, *records[i]] for i in indices]
                    before = view.bounds([1])
                    with self.assertRaises(ValueError):
                        view.advance(root, 1, [], tree.since(old[0], 0)[2])
                    self.assertEqual((view.root, view.bounds([1])), (old, before))
                    view.advance(root, 1, shown, hidden)
                    self.assertEqual(view.bounds([1]), [[0, 0]])
                    self.assertEqual(view.select(1, []), tree.select(1, []))
