"""End-to-end contracts shared by the in-process engine and the portable reader."""
from random import Random
import unittest
from unittest import mock

from loop_review import dependencies, digest, encode, native, path_graph, turn_protocol, turns


class ReviewEngine(unittest.TestCase):
    def test_engine_recovery_builds_only_the_reader_in_its_selected_target(self):
        import os
        import shlex
        from pathlib import Path

        with mock.patch.dict(os.environ, ITL_ENGINE="rust", CARGO_TARGET_DIR="other"), \
                mock.patch.object(Path, "is_file", return_value=False), \
                self.assertRaisesRegex(ValueError, "missing engine") as missing:
            native.library.__wrapped__()
        with mock.patch.dict(os.environ, ITL_ENGINE="auto", CARGO_TARGET_DIR="other"), \
                mock.patch.object(Path, "exists", return_value=True), \
                mock.patch.object(Path, "is_file", return_value=True), \
                mock.patch("ctypes.CDLL") as load, mock.patch.object(native, "_sources", return_value="new"), \
                self.assertRaisesRegex(ValueError, "stale engine") as stale:
            load.return_value.itl_sources_v1.return_value = b"old"
            native.library.__wrapped__()
        for error, target in ((missing, []), (stale, ["--target-dir", "engine/target"])):
            words = shlex.split(str(error.exception).partition("cargo build ")[2])
            self.assertCountEqual(words, ["--locked", "--offline", "--release", "--manifest-path",
                                          "engine/Cargo.toml", "-p", "itl-bridge", *target])
            self.assertEqual(words[words.index("-p") + 1], "itl-bridge")
            self.assertEqual(words[words.index("--manifest-path") + 1], "engine/Cargo.toml")

    def test_explicit_rust_target_and_bounded_batches_on_small_inventories(self):
        import os
        from pathlib import Path

        mode = os.environ.get("ITL_ENGINE")
        if mode in ("rust", "python"):
            self.assertEqual(native.library() is not None, mode == "rust")
        with mock.patch.dict(os.environ, CARGO_TARGET_DIR="/build"):
            self.assertEqual(native._target("rust"), Path("/build"))
            self.assertEqual(native._target("auto"), native.ROOT / "engine/target")
        with mock.patch.dict(os.environ, CARGO_TARGET_DIR="other"):
            self.assertEqual(native._target("rust"), native.ROOT / "other")
        with self.assertRaisesRegex(ValueError, "immutable"):
            native.header(1)
        with self.assertRaisesRegex(ValueError, "immutable"):
            native.read(bytearray(), "Groups")
        graph = mock.Mock()
        graph._query.side_effect = lambda op: op["Impacts"][-1]
        edits = list(range(8193))
        answers = native.Graph.impacts(graph, mock.Mock(), [], [0], [], [], edits)
        self.assertEqual(list(answers), edits)
        self.assertEqual([len(call.args[0]["Impacts"][-1]) for call in graph._query.call_args_list],
                         [4096, 4096, 1])

    def test_the_same_projection_can_gain_supplemental_paths(self):
        # The supplemental inventory has its own positions, even if the
        # upstream worker topology and first few references did not change.
        graph = dependencies.Index({"read": dict(needs=["setup"]), "unrelated": dict(needs=[]),
                                    "setup": dict(needs=[])})
        questions = [dict(needs=["read"])]
        self.assertEqual(graph.consumers(["setup"], questions), {"setup": [0]})
        questions.extend(dict(needs=["setup"]) for _ in range(38))
        self.assertEqual(graph.consumers(["setup", "setup"], questions)["setup"], list(range(39)))
        self.assertEqual(graph.sweep([["setup"], ["read"], ["unrelated"], []], questions),
                         [list(range(39)), [0], [], []])
        with mock.patch.object(native, "PAIR_LIMIT", 2):
            self.assertEqual(graph.sweep([["read"], ["setup"], [], ["read"]], questions),
                             [[0], list(range(39)), [], [0]])
            self.assertEqual(graph.consumers(["read", "unrelated", "setup"], questions)["setup"], list(range(39)))
        self.assertEqual(graph.routes(["setup"], questions[:2]), [["setup", "read"], ["setup"]])
        with self.assertRaisesRegex(ValueError, "unknown dependency"):
            graph.sweep([["missing"]], questions)
        with self.assertRaisesRegex(ValueError, "unknown dependency"):
            path_graph.consequences(dict(nodes={}, questions=[dict(needs=["absent"])]), dependencies.Index({}), {})
        with self.assertRaises(ValueError):
            dependencies.Index({"job": dict(needs=["job"])})

    def test_retained_projections_bind_exact_inputs_even_across_empty_and_reordered_outputs(self):
        nodes = {"job/root": dict(needs=[], gap=None), "job/read": dict(needs=["job/root"], gap=None),
                 "phase/return": dict(needs=[], gap="missing")}
        a, b = dict(needs=["job/read", "phase/return"]), dict(needs=["job/root"])
        index = dependencies.Index(nodes)
        with mock.patch.object(native, "PAIR_LIMIT", 3):
            left = path_graph.project(nodes, [a, b, dict(needs=[])], index)
            right = path_graph.project(nodes, [b, a], index)
            both = ["job/root", "job/read", "phase/return"]
            self.assertEqual(left.consumers(both), dict(zip(both, [[0, 1], [0], [0]])))
            self.assertEqual(right.consumers(both), dict(zip(both, [[0, 1], [1], [1]])))
            self.assertEqual(left.trial([])[1]["states"], "UAU")
            self.assertEqual(right.trial(["job/read"])[1]["states"], "AB")
            self.assertEqual(left.trial(both)[1]["states"], "BBU")
            with self.assertRaises(ValueError):
                left.trial(["job/root", "unknown"])
            self.assertEqual(left.trial([])[1]["states"], "UAU")

    def test_a_prepared_input_change_reaches_two_more_questions_through_the_same_receipt(self):
        from loop_review import finite_paths

        sha = digest(b"receipt")
        nodes = {"job/" + key: dict(kind="job", gap=None, wall=1, status="passed",
                                    receiptSha256=sha, needs=[] if key == "setup" else ["job/setup"])
                 for key in ("measure", "setup", "other")}
        q = dict(case="pr", id="original", reviewSha256=sha, needs=["job/measure"], verdict="established")
        base = dict(nodes=nodes, questions=[q], questionsTotal=4)
        task = dict(job="setup", task="prepare", receiptSha256=sha)
        links = [dict(index=i, job="other", receiptSha256=sha, planSha256=sha, executionSha256=sha,
                      observationsSha256=sha, handoffSha256=sha, tasks=[task]) for i in (2, 3)]
        records = [dict(item, case="pr", id=str(i), statement="check", evidenceClass="published test oracle",
                        reviewSha256=sha, verdict="established") for i, item in enumerate(links)]
        evidence = dict(records=records, publisherSha256=sha, linksSha256=digest(encode(links)))
        additions = finite_paths.supplement(base, evidence)
        wide = path_graph.Study(dict(base, questions=[q, *additions.values()]))
        self.assertEqual(wide.compare({"job/setup": {}})["summary"]["questions"]["blocked"], 3)
        self.assertEqual(wide.compare({"job/other": {}})["states"], ["available", "blocked", "blocked"])
        self.assertEqual(wide.compare({})["summary"]["questions"]["unknown"], 1)
        self.assertEqual(wide.projection.consumers(["job/setup"]), {"job/setup": [0, 1, 2]})
        self.assertEqual(path_graph.Study(base).compare({"job/setup": {}})["states"], ["blocked"])
        for edit in (dict(id="original"), dict(index=True), dict(job="absent"), dict(reviewSha256="f"*64),
                     dict(tasks=[]), dict(tasks=[dict(task, receiptSha256="e"*64)])):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                finite_paths.supplement(base, dict(evidence, records=[dict(records[0], **edit), records[1]]))
        with self.assertRaises(ValueError):
            finite_paths.supplement(base, dict(evidence, records=records[1:]))

    def test_page_command_opens_all_pinned_paths_without_weakening_explicit_requirements(self):
        from argparse import ArgumentParser
        from loop_review import files, paths

        parser = ArgumentParser()
        paths.arguments(parser)
        history = dict(revision="b"*40, schema=files.HISTORY, jobs=[], sourceGaps=0)
        sha = digest(encode(history))

        def load(schema, shared, *flags):
            proof = dict(historySha256=sha)
            if shared:
                proof["session"] = []
            data = dict(schema=schema, proof=proof)
            args = parser.parse_args(["jobs", "--evidence", "paths", digest(encode(data)), *flags])
            args.evidence[0] = files.Embedded(files.frame(data))
            args.history = files.Embedded(files.frame(history))
            self.assertEqual(paths._inputs(args), (history, sha, data, digest(encode(data))))

        load(path_graph.EXPANDED, True, "--rounds")
        load(path_graph.EXPANDED, True)
        load(path_graph.EXPANDED, False)
        load(path_graph.ORIGINAL, True, "--rounds")
        with self.assertRaisesRegex(ValueError, "--finite"):
            load(path_graph.ORIGINAL, False, "--finite")
        with self.assertRaisesRegex(ValueError, "--rounds"):
            load(path_graph.EXPANDED, False, "--rounds")
        with self.assertRaisesRegex(ValueError, "--rounds"):
            load(path_graph.ORIGINAL, True)

    def test_generated_edits_match_forward_reverse_and_scalar_replay(self):
        random = Random(410)
        keys = list(range(94))
        nodes = {k: dict(needs=random.sample(range(k), min(k, random.randrange(5))))
                 for k in random.sample(keys, len(keys))}
        graph = dependencies.Index(nodes)
        with mock.patch.object(native, "library", return_value=None):
            reference = dependencies.Index(nodes)
        self.assertEqual(list(graph), list(reference))
        questions = [dict(needs=random.sample(keys, random.randrange(4))) for _ in range(129)]
        users = graph.consumers(keys, questions)
        self.assertEqual(users, reference.consumers(keys, questions))
        edits = [random.sample(keys, random.randrange(6)) for _ in range(131)]
        reached = graph.sweep(edits, questions)
        self.assertEqual(reached, reference.sweep(edits, questions))
        for changed, hits in zip(edits, reached, strict=True):
            self.assertEqual(hits, sorted({i for k in changed for i in users[k]}))
            marks = dict(graph.propagate(changed, [13, 31]))
            self.assertEqual(marks, dict(reference.propagate(changed, [13, 31])))
            causes = graph.explain(changed, [13, 31])
            self.assertEqual(causes, reference.explain(changed, [13, 31]))
            self.assertEqual(set(causes), {k for k, mask in marks.items() if mask & 1})
            for k, cause in causes.items():
                self.assertIn(cause.source, changed)
                self.assertEqual(cause.via != k, bool(marks[k] & 256))
                if cause.via != k:
                    self.assertIn(cause.via, nodes[k]["needs"])
            self.assertEqual(hits, [i for i, q in enumerate(questions) if any(marks[k] & 1 for k in q["needs"])])
        self.assertEqual(graph.routes([2, 7], questions), reference.routes([2, 7], questions))

    def test_stream_keeps_the_first_interruption_and_only_a_supported_reply(self):
        a, b = digest(b"thread"), digest(b"answer")
        request = dict(resume=a)
        prefix = [["thread", a], ["start"]]
        finish = [["message", b], ["complete"]]
        for events in ([], prefix, prefix + finish, prefix + finish + [["error"]],
                       prefix + [["begin", a], ["end", a]] + finish, prefix + [["begin", a]] + finish,
                       prefix + [["message", b], ["item"], ["complete"]],
                       prefix + [["failed"], ["invalid"]], prefix + [["end", a]] + finish,
                       prefix + [["begin", a], ["begin", a]] + finish, [["thread", b], ["start"]] + finish):
            for code in (0, 1):
                result = dict(events=events, stream=b, answer=b, exit=code, success=True, elapsedNs=12)
                self.assertEqual(turn_protocol.assess(request, result), turn_protocol._portable(request, result))
        for event in (["begin"], ["thread", "wrong"], [], ["start", a], ["missing"]):
            with self.assertRaises(ValueError):
                turn_protocol.assess(request, dict(result, events=[event]))

    def test_coordinated_turn_edits_keep_one_request_per_supported_context(self):
        receipts, a = turns.example()
        rows, pin = turns.history(receipts)
        b = dict(at=4, prompt=digest(b"second"))
        blocked = dict(at=5, prompt=digest(b"third"))
        proposal = [a, b, blocked]
        self.assertEqual(turns.combine(receipts, b, [(receipts, a), (receipts, [b, blocked])]), proposal)
        raw = turns.pack(receipts, proposal)
        self.assertEqual(turns.unpack(raw, digest(raw)), (receipts, proposal))
        self.assertEqual(digest(turns.pack(receipts, a)), turns.EXAMPLE)

        def replay(items):
            report = turns.compare(rows, pin, items, survey=True)
            trace, journal = turns.journal(report)
            return report, trace, bytes(journal)

        report, trace, original = replay(proposal)
        self.assertEqual(report["schema"], "factory-turn-review/v2")
        self.assertEqual([r["outcome"] for r in report["rows"]],
                         ["recorded", "fresh", "dependent", "fresh", "dependent", "unknown", "dependent", "dependent"])
        self.assertEqual([r["blockedBy"] for r in report["rows"]], [None, None, 2, None, 2, None, 6, 4])
        self.assertEqual(trace["requests"], [[i, report["rows"][i]["after"]] for i in (1, 3)])
        self.assertIsNone(report["rows"][4]["after"])
        self.assertIsNone(report["rows"][4]["historicalReply"])
        _, without, raw_journal = replay([a, b])
        self.assertEqual((raw_journal, without["afterState"], without["requests"]),
                         (original, trace["afterState"], trace["requests"]))
        self.assertEqual([i for i, pair in enumerate(zip(trace["receipts"], without["receipts"]), 1)
                          if pair[0] != pair[1]], [5])
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(replay(proposal), (report, trace, original))
        with self.assertRaisesRegex(ValueError, "conflicting"):
            turns.combine(receipts, proposal, [(receipts, dict(a, prompt=b["prompt"]))])
        with self.assertRaisesRegex(ValueError, "same ordered"):
            turns.combine(receipts, a, [(receipts[::-1], b)])
        with self.assertRaisesRegex(ValueError, "earlier gap"):
            turns.compare(rows, pin, [a, dict(b, at=7)])

    def test_retained_turn_index_matches_every_edit_subset_and_no_op(self):
        receipts, _ = turns.example()
        rows, pin = turns.history(receipts)
        forks = turns.Forks(rows)
        available = [1, 2, 3, 4, 5, 6, 8]
        original = list(turns.portable_decisions(turns.project(rows, None)))
        for mask in range(1, 1 << len(available)):
            group = [dict(at=n, prompt=digest(encode(n))) for j, n in enumerate(available) if mask & (1 << j)]
            proposal = group if len(group) > 1 else group[0]
            tape = list(turns.project(rows, proposal))
            actual = forks.changes(proposal)
            expected = [dict(number=i + 1, outcome=d, blockedBy=k, after=tape[i][4] if d == "fresh" else None)
                        for i, (d, k) in enumerate(turns.portable_decisions(tape)) if original[i] != (d, k)]
            self.assertEqual(actual, expected)
        same = [dict(at=n, prompt=rows[n-1]["request"]["prompt"]) for n in available]
        self.assertEqual(forks.changes(same, audit=True), [])
        self.assertEqual(turns.compare(rows, pin, same, survey=True)["summary"]["recorded"], 6)
        self.assertEqual(forks.changes(group), expected)
        rows[0]["request"]["prompt"] = digest(b"mutated")
        self.assertEqual(forks.changes(same, audit=True), [])
        with self.assertRaisesRegex(ValueError, "original request"):
            turns.Forks(rows)

    def test_a_sweep_reuses_the_signed_parent_and_matches_every_selected_replay(self):
        receipts, a = turns.example()
        history = turns.SignedTurns(receipts)
        b = dict(a, at=4)
        blocked = dict(a, at=5)
        interrupted = dict(a, at=6)
        same = dict(at=1, prompt=history.turn(1)["request"]["prompt"])
        proposals = [None, a, [a, b, blocked], [same, interrupted], blocked, same] * 22
        with mock.patch.object(turns, "Forks", wraps=turns.Forks) as build:
            result = history.sweep(proposals)
            self.assertEqual(result["baseline"], history.compare()["summary"])
            self.assertEqual(history.survey(), history.compare(a, survey=True)["survey"])
            self.assertEqual([r["number"] for r in history.changes(a)], [2, 3, 5])
            for row, proposal in zip(result["choices"], proposals, strict=True):
                report = history.compare(proposal)
                turns.check_choice(result, row["number"], report)
            with self.assertRaises(ValueError):
                turns.check_choice(result, 1, dict(history.compare(), historySha256=digest(b"other")))
            for bad in (True, 0, 1.0, len(proposals) + 1):
                with self.assertRaises(ValueError):
                    history.select(proposals, bad)
                self.assertEqual(row["proposal"], proposal)
            self.assertEqual(build.call_count, 1)
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(turns.SignedTurns(receipts).sweep(proposals), result)
        saved = encode(result)
        for invalid in ([], [None] * 4097, [a] * 64 + [dict(a, at=7)], [[a, a]], [[b, a]]):
            with self.assertRaises(ValueError):
                history.sweep(invalid)
        self.assertEqual(encode(history.sweep(proposals)), saved)
        result["choices"][1]["proposal"].clear()
        result["baseline"].clear()
        self.assertEqual(result["choices"][7]["proposal"], a)
        self.assertEqual(encode(history.sweep(proposals)), saved)

    def test_turn_sweep_selects_only_reviewed_edits_and_rejects_a_stale_pin_before_writing(self):
        import argparse
        import json
        from io import StringIO
        from loop_review import files

        parser = argparse.ArgumentParser()
        turns.arguments(parser)
        args = parser.parse_args(["--example", "--json"])
        args.sweep = files.Embedded(b'[[],[2]]')

        def invoke():
            with mock.patch("sys.addaudithook"), mock.patch("sys.stdout", new_callable=StringIO) as stream:
                self.assertEqual(turns.run(args, None), 0)
                return json.loads(stream.getvalue())

        sweep = invoke()
        args.expect_sweep = sweep.pop("sweepSha256")
        self.assertEqual(args.expect_sweep, digest(encode(sweep)))
        args.select = 2
        with mock.patch.object(files, "put") as write, mock.patch("sys.stderr"):
            args.share = "fork.loop"
            report = invoke()
            self.assertEqual(digest(encode(report)), "75d8595de052c5e16864a7de513c3386d0589fda0462da1c571b663f37ce809e")
            self.assertEqual(digest(write.call_args.args[1]), turns.EXAMPLE)
            write.reset_mock()
            for bad in (b'[]', b'[[2],[]]', b'[[1]]', b'[[2,2]]', b'[[2.0]]', b'[[true]]'):
                args.sweep = files.Embedded(bad)
                with self.assertRaises(ValueError):
                    invoke()
            args.sweep = files.Embedded(b'[[],[2]]')
            args.select = 0
            with self.assertRaises(ValueError):
                invoke()
            args.select = 2
            with mock.patch.object(turns.SignedTurns, "compare", return_value=dict(
                    report, summary=dict(report["summary"], fresh=True))):
                with self.assertRaisesRegex(ValueError, "full replay"):
                    invoke()
            write.assert_not_called()

    def test_turn_packets_reject_unordered_retyped_and_ambiguous_edits(self):
        import json

        receipts, a = turns.example()
        b = dict(a, at=4)
        packet = json.loads(turns.pack(receipts, [a, b]))
        for bad in ([], [a], [b, a], [a, a], [a, dict(b, at=4.0)], [a, dict(b, prompt=None)],
                    [a, dict(b, at=9)], [a, dict(b, extra=1)], [a, []], [dict(a, at=True), b],
                    [dict(a, at=0), b], [None, b], a, None, 3):
            raw = encode(dict(packet, proposal=bad)) + b"\n"
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                turns.unpack(raw, digest(raw))
        raw = encode(dict(packet, schema=turns.FORK)) + b"\n"
        with self.assertRaises(ValueError):
            turns.unpack(raw, digest(raw))
        with self.assertRaises(ValueError):
            turns.unpack(raw, digest(b"another fork"))

    def test_prompt_survey_uses_only_original_supported_replies(self):
        receipts, proposal = turns.example()
        rows, pin = turns.history(receipts)
        report = turns.compare(rows, pin, proposal, survey=True)
        expected = [[1, 2, 3, 5], [2, 3, 5], [3, 5], [4, 8], [5], [], [], [8]]
        self.assertEqual(report["survey"], dict(supported=6, lostReplies=expected))
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(report, turns.compare(rows, pin, proposal, survey=True))
        for n, lost in enumerate(expected, 1):
            if lost:
                branch = turns.compare(rows, pin, dict(at=n, prompt=digest(b"independent edit")))
                self.assertEqual(branch["summary"]["recorded"], 6 - len(lost))
        with self.assertRaisesRegex(ValueError, "2048"):
            turns.prompt_survey([None] * 2049)

    def test_survey_matches_scalar_replay_across_late_joins_gaps_and_interruptions(self):
        rng = Random(1909)
        request, answer = digest(b"request"), digest(b"answer")
        for count in (0, 1, 32, 67, 135):
            tape = [(rng.randrange(17), rng.choice([None, *range(17, 56)]),
                     rng.randrange(55) == 0, request, request, None if rng.randrange(40) == 0 else answer)
                    for _ in range(count)]
            fast = turns.prompt_survey(tape)
            with mock.patch.object(native, "library", return_value=None):
                self.assertEqual(fast, turns.prompt_survey(tape))

    def test_all_ordered_subsets_keep_signed_but_unusable_replies_out_of_the_survey(self):
        receipts, _ = turns.example()
        checked = {raw: turns.inspect(raw) for raw in receipts}
        positions = supported = excluded = 0
        # Hold the authenticated records fixed while varying disclosure.
        # The adapter must re-evaluate the links for every selection.
        with mock.patch.object(turns, "inspect", new=checked.__getitem__):
            for mask in range(1, 1 << len(receipts)):
                group = [raw for i, raw in enumerate(receipts) if mask & (1 << i)]
                rows, pin = turns.history(group)
                report = turns.compare(rows, pin, survey=True)
                with mock.patch.object(native, "library", return_value=None):
                    reference = turns.compare(*turns.history(group), survey=True)
                self.assertEqual(report, reference)
                for row, lost in zip(report["rows"], report["survey"]["lostReplies"], strict=True):
                    positions += 1
                    supported += bool(lost)
                    excluded += bool(row["reply"] and not lost)
                    self.assertEqual(bool(lost), row["historicalReply"] is not None)
        self.assertEqual((positions, supported, excluded), (1024, 432, 464))

    def test_signed_prompt_fork_reproduces_with_or_without_native_code(self):
        receipts, proposal = turns.example()
        rows, pin = turns.history(receipts)
        report = turns.compare(rows, pin, proposal)
        self.assertEqual(digest(encode(report)), "75d8595de052c5e16864a7de513c3386d0589fda0462da1c571b663f37ce809e")
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(report, turns.compare(*turns.history(receipts), proposal))
        self.assertEqual([r["number"] for r in report["rows"] if r["historicalReply"]], [1, 4, 8])
        with self.assertRaisesRegex(ValueError, "earlier gap"):
            turns.compare(rows, pin, dict(proposal, at=7))

    def test_inbox_edits_cannot_replace_a_committed_effect_or_its_acknowledgement(self):
        from loop_review import outbox

        row = dict(id="run", evidence=dict(commitment=digest(b"input")),
                   delivery=dict(open=False, before=True, after=False))
        report = dict(rows=[row], inbox=dict(linked=1), summary=dict(violations=0))
        plan = outbox.plan(report, 1)
        journal = outbox.Journal(plan)
        original = journal.head
        altered = journal.proposal()
        altered["requests"][0]["flagged"] = True
        plan["requests"][0]["flagged"] = True
        journal.plan["requests"][0]["flagged"] = True
        with self.assertRaisesRegex(ValueError, "unexpected event"):
            journal.apply(altered)
        self.assertEqual((journal.head, journal.pending, journal.events), (original, [], []))

        request = journal.proposal()
        journal.apply(request)
        cut = journal.packet({})
        recovered = outbox.Journal(journal.plan, cut["events"])
        for event in (request, journal.events[0], cut["events"][0]):
            event["requests"][0]["flagged"] = True
        journal.pending[0]["flagged"] = True
        self.assertFalse(journal.pending[0]["flagged"])
        self.assertEqual(journal.packet({}), recovered.packet({}))
        self.assertEqual(journal.head, digest(encode(journal.events[0])))

        outputs = journal.expected()
        observed = outputs.copy()
        ack = journal.proposal(observed)
        observed.clear()
        journal.apply(ack)
        ack["acknowledge"].clear()
        journal.delivered.clear()
        journal.packet(outputs)["events"][1]["acknowledge"].clear()
        result = outbox.verify(report, journal.packet(outputs))
        self.assertEqual((result["acknowledged"], result["flagged"]), (1, 0))

    def test_reconcile_every_cut_of_a_delivery_with_an_uneven_final_batch(self):
        from loop_review import outbox

        rows = [dict(id=str(n), evidence=dict(commitment=digest(encode(n))),
                     delivery=dict(open=False, before=False, after=n % 2 == 0)) for n in range(5)]
        report = dict(rows=rows, inbox=dict(linked=5), summary=dict(violations=0))
        with self.assertRaisesRegex(ValueError, "duplicate inbox effect"):
            outbox.plan(dict(report, rows=[*rows, rows[0]]), 2)
        journal = outbox.Journal(outbox.plan(report, 2))
        outputs = {}

        def check():
            packet = journal.packet(outputs)
            result = outbox.verify(report, packet)
            with mock.patch.object(native, "library", return_value=None):
                self.assertEqual(result, outbox.verify(report, packet))
            return result

        self.assertEqual(check()["pending"], 0)
        with self.assertRaises(ValueError):
            outbox.verify(report, dict(journal.packet({}), events={}))
        while journal.done < len(rows):
            journal.apply(journal.proposal())
            check()
            batch = journal.expected()
            for key, sha in batch.items():
                outputs[key] = sha
                result = check()
                self.assertEqual(result["acknowledged"], journal.done)
                self.assertFalse(result["complete"])
                self.assertEqual(result["pending"], len(batch))
            journal.apply(journal.proposal(batch))
            check()
        self.assertEqual((check()["flagged"], check()["complete"]), (3, True))
        wrong = journal.packet(outputs)
        wrong["outputs"][key] = digest(b"other")
        with self.assertRaisesRegex(ValueError, "missing|conflicting"):
            outbox.verify(report, wrong)
        start = journal.events[0]
        for event in (dict(start, position=True), dict(start, previous=digest(b"other")),
                      dict(start, requests=start["requests"][::-1]),
                      dict(start, requests=[dict(start["requests"][0], flagged=1), start["requests"][1]])):
            packet = dict(journal.packet(outputs), events=[event], head=digest(encode(event)), outputs={})
            with self.assertRaises(ValueError):
                outbox.verify(report, packet)

    def test_recovery_proposals_match_the_independent_reader_including_sparse_outputs(self):
        from loop_review import outbox

        report = outbox._generated()
        for width in (1, 16, 64):
            selected = outbox.plan(report, width)
            engine = outbox.Journal(selected)
            reference = outbox.Journal(selected, reference=True)
            outputs = {}
            while engine.done < len(selected["requests"]):
                issue = engine.proposal()
                self.assertEqual(issue, reference.proposal())
                for owner in (engine, reference):
                    with self.assertRaisesRegex(ValueError, "before a request"):
                        owner.proposal({})
                    owner.apply(issue)
                observed = engine.expected()
                outputs.update(list(observed.items())[1::2])
                self.assertEqual(engine.packet(outputs), reference.packet(outputs))
                with self.assertRaisesRegex(ValueError, "sink differs"):
                    engine.proposal({})
                with self.assertRaisesRegex(ValueError, "conflicting"):
                    engine.reconcile(dict(outputs, unsolicited=digest(b"extra")))
                outputs.update(observed)
                ack = engine.proposal(observed)
                self.assertEqual(ack, reference.proposal(observed))
                engine.apply(ack)
                reference.apply(ack)
            self.assertEqual(engine.packet(outputs), reference.packet(outputs))

    def test_simulation_rechecks_the_exact_interruption_before_export(self):
        from loop_review import outbox

        report = outbox._generated()
        selected = outbox.plan(report, 16)
        reference = outbox.Journal(selected, reference=True)
        events = []
        while reference.done < len(selected["requests"]):
            issue = reference.proposal()
            reference.apply(issue)
            events.append(dict(run=0, input=dict(Issue=outbox.items(issue["requests"]))))
            ack = reference.proposal(reference.expected())
            reference.apply(ack)
            events.append(dict(run=0, input=dict(Acknowledge=ack["acknowledge"])))
        partial = dict(outbox.items(selected["requests"][:37]))
        result = dict(interrupted=5, visible=partial, head=dict(next=len(events)), events=events)
        with mock.patch.object(native, "library", return_value=True), mock.patch.object(
                native, "query", return_value=dict(Ok=result)):
            with self.assertRaisesRegex(ValueError, "missed"):
                outbox.simulate(report, 42, 1, 16)
            events[-1]["run"] = 1
            with self.assertRaisesRegex(ValueError, "differs"):
                outbox.simulate(report, 42, 1, 16)
        if native.library():
            info, before, after = outbox.simulate(report, 42, 10, 16)
            self.assertEqual(info["focus"], "example-037")
            self.assertEqual(info["counts"]["lost"] + info["counts"]["absent"], 20)
            self.assertEqual(outbox.verify(report, before)["acknowledged"], 32)
            self.assertEqual(after, reference.packet(reference.delivered))

    def test_minimum_uses_union_costs_and_stable_ties_against_all_subsets(self):
        from itertools import combinations
        from loop_review import scope_minimum

        random = Random(408)
        for _ in range(100):
            ids = random.sample(range(300), random.randrange(1, 9))
            weights = {i: random.randrange(5) for i in ids}

            def domain():
                return {i: set(random.sample(range(10), random.randrange(6))) for i in ids}

            hits, primary, extra, reach = domain(), domain(), domain(), domain()

            def union(domain, choice):
                return set().union(*(domain[i] for i in choice))

            def score(choice):
                return (*(len(union(d, choice)) for d in (primary, extra, reach)),
                        sum(weights[i] for i in choice), len(choice), choice)

            target = union(hits, ids)
            feasible = (c for n in range(len(ids) + 1) for c in combinations(sorted(ids), n)
                        if union(hits, c) == target)
            expected = min(feasible, key=score)
            kwargs = dict(outcomes=primary, extra=extra, reach=reach)
            self.assertEqual(scope_minimum.cover(hits, weights, **kwargs), expected)
            self.assertEqual(scope_minimum._portable(hits, weights, **kwargs), expected)

    def test_compressed_samples_match_the_original_runner_in_one_batch(self):
        from loop_review import rules

        histories, expected = [], []
        for i in range(96):
            live = rules.StepProgress(i % 9, 17, 1 + i % 5)
            preview = rules.StepProgress(0, 17, live.stall_window)
            stop = earlier = None
            for t in range(i % 20):
                def measurement():
                    return (None if t % 7 == 0 else t // (1 + i % 6), 2 * (t // (1 + i % 8)))

                stop = live.stop(t, measurement)
                earlier = earlier or preview.stop(t, measurement)
                if stop:
                    break
            for pair in ([(live, stop)], [(live, stop), (preview, earlier)]):
                histories.append((17, live.stall_window, [(arm.timeout, arm.journal()) for arm, _ in pair]))
                expected.append([dict(stoppedFor=decision, overranTimeout=arm.overran) for arm, decision in pair])
        self.assertEqual(rules.replay_many(histories), expected)
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(rules.replay_many(histories), expected)

    def test_timeout_records_reject_missing_ambiguous_and_unbounded_values(self):
        from loop_review import rules

        valid = dict(schema=rules.JOURNAL, lastPoll=2, samples=[[2, None, 0]], truncated=False)
        for trace in (None, {}, dict(valid, lastPoll=False), dict(valid, truncated=0), dict(valid, samples=None),
                      dict(valid, lastPoll=None), dict(valid, samples=[[2, 1]]), dict(valid, samples=[[2, 0, True]]),
                      dict(valid, samples=[[2, False, 0]]), dict(valid, samples=[[2, None, -1]]),
                      dict(valid, samples=[[2, 0, 0]] * 513), dict(valid, samples=[])):
            with self.assertRaises(ValueError):
                rules.replay(1, 4, 2, trace)
        earlier = dict(valid, samples=[[2, 0, 0]])
        with self.assertRaises(ValueError):
            rules.replay_many([(4, 2, [(1, valid), (0, earlier)])])
        with self.assertRaises(ValueError):
            rules.replay_many([(4, 2, [(1, earlier), (0, dict(earlier, samples=[[2, 0., 0]]))])])
        self.assertEqual(rules.replay(1, 4, 2, valid), dict(stoppedFor=None, overranTimeout=True))

        # The early arm hit the 512-sample diagnostic limit. The final live
        # reading proves there had to be one further measurement on that arm.
        live = dict(valid, lastPoll=513, samples=[[t, None, 0] for t in range(2, 514)])
        early = dict(valid, lastPoll=513, samples=[[t, None, 0] for t in range(1, 513)])
        case = [(600, 1, [(1, live), (0, early)])]
        with self.assertRaises(ValueError):
            rules.replay_many(case)
        with mock.patch.object(native, "library", return_value=None), self.assertRaises(ValueError):
            rules.replay_many(case)

        # No raw input can extend the preview past the authoritative stop.
        from loop_review import files
        step = dict(timeout=1, wall=6, journal=dict(valid, lastPoll=4, samples=[[2, 1, 0], [4, 1, 0]]),
                    overranTimeout=True, stoppedFor="stalled")
        step["preview"] = dict(timeout=0, overranTimeout=True, stoppedFor="stalled",
                               journal=dict(valid, lastPoll=5, samples=[[1, 0, 0], [3, 1, 0], [5, 1, 0]]))
        raw = dict(schema=files.HISTORY, revision="a" * 40, jobs=[dict(ceiling=9, stall=2, steps=[step])])
        with self.assertRaises(ValueError):
            files.load(files.Embedded(files.frame(raw)))

    def test_standalone_journals_must_fit_the_step_clock_and_have_boolean_flags(self):
        from loop_review import engine, files, projection, rules

        trace = dict(schema=rules.JOURNAL, samples=[], lastPoll=1.001, truncated=False)
        step = dict(index=1, explicit=None, wall=1, timeout=300, journal=trace, overranTimeout=False, stoppedFor=None)
        commitment = digest(b"test")

        def job(item):
            return dict(id="test", status="passed", purpose="test", steps=[item], estimate=1, timeout=300,
                        explicit=None, stall=30, ceiling=900, ratio=1, warning=False, wall=1, contextSha256=commitment)

        def load(item):
            data = dict(schema=files.HISTORY, revision="a" * 40, jobs=[job(item)], sourceGaps=0)
            return files.load(files.Embedded(files.frame(data)))

        for bad in (dict(step, wall=True), dict(step, overranTimeout=0), dict(step, stoppedFor=False),
                    dict(step, journal=[]), dict(step, journal={"truncated": 1}),
                    dict(step, journal=dict(trace, lastPoll=1.002)),
                    dict(step, journal=dict(trace, samples=[[2, None, 0]]))):
            for read in (load, lambda item: projection.project(job(item), 1, commitment)):
                with self.subTest(step=bad), self.assertRaises(ValueError):
                    read(bad)

        # An absent estimate prevents a budget check. Even a warning-only
        # reader must refuse an impossible clock before selecting a policy.
        incomplete = dict(step, journal=dict(trace, lastPoll=301), wall=302)
        raw = dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=0,
                   jobs=[dict(job(incomplete), estimate=None)])
        with self.assertRaises(ValueError):
            files.load(files.Embedded(files.frame(raw)))

        def review(item):
            return engine.review(*load(item), engine.DEFAULT)["summary"]

        self.assertEqual(review(step)["journals"], 1)
        self.assertEqual(review(dict(step, journal={"truncated": True}))["journals"], 0)
        self.assertEqual(review(dict(step, journal=None))["journals"], 0)
        for absent in ("estimate", "timeout"):
            for flags in ({}, dict(overranTimeout=True), dict(stoppedFor="stalled")):
                raw["jobs"] = [dict(job(dict(step, **flags)), **{absent: None})]
                policy = dict(engine.DEFAULT, warning=.5, allow=["test"])
                if flags:
                    with self.assertRaisesRegex(ValueError, "baseline violation"):
                        files.review(raw, commitment, policy)
                else:
                    self.assertEqual(files.review(raw, commitment, policy)["summary"]["intended"], 1)
        mismatch = review(dict(step, overranTimeout=True))
        self.assertEqual((mismatch["violations"], mismatch["journals"]), (1, 0))

    def test_capture_checks_complete_journals_in_one_batch_and_detaches_samples(self):
        from loop_review import capture, projection, rules

        trace = dict(schema=rules.JOURNAL, samples=[[301, 7, 12]], lastPoll=301, truncated=False)
        spec = dict(steps=[dict(run="step")] * 6)
        steps = [dict(index=i + 1, run="step", wallSeconds=302, timeoutSeconds=300, status="passed",
                      timeoutJournal=trace, overranTimeout=True, stoppedFor=None) for i in range(6)]
        receipt = dict(steps=steps, runner=dict(maxTimeoutSeconds=900, stallWindowSeconds=30),
                       estimate=dict(durationSeconds=10), limits=dict(timeoutSeconds=300))
        with mock.patch.object(rules, "replay_many", wraps=rules.replay_many) as batch:
            captured = capture._observations(spec, receipt)
            self.assertEqual(batch.call_count, 1)
            self.assertEqual(len(batch.call_args.args[0]), 6)
            job = dict(captured, id="one", status="passed", purpose="test", ceiling=900, stall=30, wall=1812,
                       ratio=181.2, warning=True, contextSha256=digest(b"context"))
            shared = projection.project(job, 1, digest(b"commitment"))
            self.assertEqual(batch.call_count, 2)
        for invalid in (False, 0., True, 1., -1):
            with self.assertRaisesRegex(ValueError, "position"):
                capture._observations(spec, dict(receipt, steps=[dict(steps[0], index=invalid)]))
        trace["samples"][0][1] = 42
        captured["steps"][0]["journal"]["samples"].clear()
        self.assertEqual(captured["steps"][1]["journal"]["samples"], [[301, 7, 12]])
        self.assertEqual(shared["steps"][0]["journal"]["samples"], [[301, 7, 12]])
        # A truncated preview cannot excuse a missing live measurement.
        # Put the bad row after a full bridge batch.
        valid = captured["steps"][1]
        missing = dict(valid, journal=dict(valid["journal"], samples=[]),
                       preview=dict(timeout=0, journal={"truncated": True}))
        with self.assertRaises(ValueError):
            rules.check_recordings((s, 900, 30) for s in [valid] * 128 + [missing])
        steps[-1]["wallSeconds"] = 300
        with self.assertRaisesRegex(ValueError, "poll outside"):
            capture._observations(spec, receipt)

    def test_a_normalized_zero_bypasses_the_raw_step_rule_only_for_the_observed_occurrence(self):
        from loop_review import capture, engine, impact, implementation, rules

        job = dict(steps=[dict(run="a", timeout="0s"), dict(run="b", timeout=0)])
        receipt = dict(estimate=dict(durationSeconds=100), limits=dict(timeoutSeconds=400),
                       steps=[dict(index=i, status="passed", run=run, timeoutSeconds=limit, wallSeconds=0)
                              for i, run, limit in [(1, "a", 0), (2, "b", 400)]])
        fact = dict(capture._observations(job, receipt), id="test", ratio=0, warning=False, purpose="test",
                    ceiling=500, contextSha256=digest(b"example"), wall=0, status="passed")
        self.assertEqual([s["explicit"] for s in fact["steps"]], [0., None])
        history = dict(jobs=[fact], sourceGaps=0, revision="a" * 40)
        report = engine.review(history, None, engine.DEFAULT)
        self.assertFalse(report["summary"]["violations"])
        self.assertEqual([s["after"] for s in report["rows"][0]["steps"]], [0, 400])
        self.assertEqual(rules.time_v1.step_limit(400, {"timeout": 0}), 400)
        with mock.patch("runner_time.budget", lambda p, k, e, x, c: p.job_limit(e, {} if x is None else {"timeout": x}, c)), \
                mock.patch("runner_time.warning", lambda p, k, r: p.warn(r)):
            result, rounds = impact.compare(history, None, None, {}, implementation.answer)
        self.assertNotIn(encode((400, 0.0)), [encode(x) for x in implementation.questions(
            engine.review(history, None, dict(engine.DEFAULT, warning=3)))["steps"]])
        self.assertTrue(rounds[1]["steps"])
        self.assertEqual(result["summary"]["preserved"], 1)
        self.assertFalse(result["impact"]["controls"])

    def test_an_embedded_basis_must_be_one_complete_object(self):
        header = dict(schema="envelope", revision="a" * 40)
        body = encode(dict(header, items=[dict(key='quote " brace }'), None, 4.0]))
        self.assertEqual(native.header(body), header)
        for raw in (body[:-1], body + b",{}", body + b"{}", b"null", b"[]"):
            with self.assertRaises(ValueError):
                native.header(raw)

    def test_restricted_budgets_match_full_replay_including_receipt_types(self):
        from loop_review import budget_forks, engine, files

        random = Random(231)
        jobs = [dict(id="absent", gap="missing receipt")]
        for i in range(60):
            estimate = random.choice([0, 75, 100., 150, 225, 101.25])
            explicit = random.choice([None, None, 350., 0.])
            fact = dict(id=f"job-{i:02}", contextSha256=digest(encode(i)), purpose=["test", "build", "verify"][i % 3],
                        estimate=estimate, explicit=explicit, ceiling=800, wall=random.choice([None, 1, .3756]),
                        ratio=3.0, warning=True, status="failed" if i % 4 else "passed")
            fact["timeout"] = before = engine.limit(fact, engine.DEFAULT)
            fact["steps"] = [dict(index=n, explicit=limit, wall=random.choice([None, before, 320, 300]),
                                  timeout=before if limit is None else min(float(limit), before))
                             for n, limit in enumerate((None, 0., 475), 1)]
            if i % 11 == 0:
                fact["ratio"] = None
            if i % 17 == 0:
                fact["ceiling"] = None
            jobs.append(fact)
        history = dict(jobs=jobs, revision="1" * 40, sourceGaps=2)
        policy = dict(engine.DEFAULT, multiplier=2., floor=300., keepJobs=["job-02"], allow=["test"])
        original = files.review(history, "pin", policy)
        forks = budget_forks.Forks(history, "pin", files.receipt(original))
        if native.library():
            self.assertIsNotNone(forks.index)
        for _ in range(20):
            named = {r["id"] for r in random.sample(jobs, 12)}
            proposal = dict(policy, keepJobs=sorted(named | {"job-02"}),
                            keep=sorted(random.sample(["build", "test", "verify"], random.randrange(4))))
            actual = forks(proposal)
            self.assertEqual(encode(actual), encode(forks.full(proposal)))
            self.assertEqual(encode(actual[1]), encode(files.receipt(actual[0])))
            self.assertEqual(encode(forks(proposal, receipt=False)), encode(forks.full(proposal, receipt=False)))
        for wider in (dict(policy, keepJobs=[]), dict(policy, floor=300), dict(policy, warning=3)):
            self.assertEqual(encode(forks(wider)), encode(forks.full(wider)))
        with self.assertRaises(ValueError):
            forks(dict(policy, keepJobs=["absent-name"]))
        self.assertEqual(encode(original), encode(files.review(history, "pin", policy)))

    def test_inherited_exceptions_keep_signed_zero_requests_in_summary(self):
        from loop_review import budget_forks, engine, files

        first = dict(id="a", purpose="verify", estimate=150, ceiling=0, timeout=-0.0, ratio=2, warning=False,
                     contextSha256="1" * 64, explicit=None, status="passed", wall=2, steps=[])
        second = dict(first, id="b", purpose="test", ceiling=1000, timeout=600)
        history = dict(jobs=[first, second], revision="1" * 40, sourceGaps=0)
        for exceptions in (dict(keepJobs=["a"]), dict(keep=["verify"])):
            policy = dict(engine.DEFAULT, multiplier=2, **exceptions)
            saved = files.receipt(files.review(history, "pin", policy))
            forks = budget_forks.Forks(history, "pin", saved)
            child = dict(policy, keepJobs=["a", "b"])
            actual = forks(child)
            self.assertEqual(encode(actual), encode(forks.full(child)))
            self.assertTrue(actual[0]["rows"][0]["open"])
            self.assertEqual(actual[1]["summary"]["open"], 1)
            self.assertEqual(actual[1]["summary"]["firstUnexpected"], "a")

    def test_direct_stream_decoding_checks_arity_and_every_digest_nibble(self):
        a = "0123456789abcdef" * 4
        b = a[::-1]
        request = dict(resume=a)
        start = [["thread", a], ["start"]]
        finish = [["message", b], ["complete"]]

        def close(events):
            return dict(events=events, answer=b, success=True)

        def assess(events):
            return turn_protocol.assess(request, dict(close(events), stream=a, elapsedNs=10, exit=0))

        events = start + [["begin", b], ["item"], ["end", b]] + finish
        result = assess(events)
        self.assertEqual((result["thread"], result["reply"], result["tools"]), (a, b, 1))
        for i in range(len(a)):
            for bad in ("F", "z", "0" if a[i] != "0" else "f"):
                edited = a[:i] + bad + a[i+1:]
                if bad in ("F", "z"):
                    with self.assertRaises(ValueError):
                        assess([["thread", edited], *events[1:]])
                else:
                    changed = assess([["thread", edited], *events[1:]])
                    self.assertEqual((changed["thread"], changed["reply"]), (edited, None))
        for invalid in (["begin", None], ["invalid", None], ["start", a], ["thread", a, b],
                        ["item", 0], ["end", "é" * 32], ["close"], {}, "message"):
            with self.assertRaises(ValueError):
                assess(events + [invalid])

        full = start + [["item"]] * (turn_protocol.LIMIT - 4) + finish
        self.assertEqual(assess(full)["status"], "complete")
        with self.assertRaises(ValueError):
            assess(full + [["item"]])
        if native.library():
            with self.assertRaises(ValueError):
                native.query({"Stream": dict(close(full + [["item"]]), resume=a)})

    def test_prompt_journal_rebuilds_the_same_bytes_across_edits_and_readers(self):
        from io import BytesIO
        from loop_review import turn_journal

        raw, edit = turns.example()
        rows, sha = turns.history(raw)

        def replay(proposal):
            report = turns.compare(rows, sha, proposal)
            trace, journal = turns.journal(report)
            report["journal"] = trace
            return digest(encode(report)), trace, bytes(journal)

        _, base, original = replay(None)
        saved = replay(edit)
        pin, fork, journal = saved
        self.assertEqual(pin, "db5adc3190d110a19a261789937cd4cd1ec252ce4fb7a794bce77916f4d507ed")
        self.assertEqual(fork["sha256"], "10583132e537cb0b88dcc3eb0da6c83dfc2851883563b5cbd2118d50725968a4")
        self.assertEqual((journal, base["head"], base["beforeState"]), (original, fork["head"], fork["beforeState"]))
        self.assertNotEqual(fork["beforeState"], fork["afterState"])
        self.assertEqual([i for i, (a, b) in enumerate(fork["receipts"], 1) if a != b], [2, 3, 5])
        self.assertEqual(fork["requests"], [[1, turns.compare(rows, sha, edit)["rows"][1]["after"]]])
        self.assertNotIn(edit["prompt"].encode(), journal)
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(saved, replay(edit))
        for altered in [journal[:-1], journal+b"X", journal[:400]+bytes([journal[400] ^ 1])+journal[401:]]:
            source = mock.Mock()
            source.open.return_value = BytesIO(altered)
            with self.assertRaisesRegex(ValueError, "journal"):
                turn_journal.verify(source, journal)

    def test_late_prompt_restarts_with_the_actual_blocked_context_and_checks_the_cold_decision(self):
        from loop_review import turn_journal

        key, edit, reply = digest(b"original"), digest(b"edited"), digest(b"reply")
        tape = [(i, None, i % 13 == 0, key, key, reply) for i in range(520)]
        tape[257] = (257, 700, False, key, edit, reply)
        tape[510] = (0, 700, False, key, key, reply)
        tape[519] = (519, 700, False, key, key, reply)
        rows = [dict(outcome=d, blockedBy=k, historicalReply=reply if d == "recorded" else None)
                for d, k in turns.portable_decisions(tape)]
        report = dict(rows=rows, historySha256=digest(b"selection"), proposal=dict(at=258))
        checked = turn_journal.rebuild(report, tape, turns.portable_decisions)
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(checked, turn_journal.rebuild(report, tape, turns.portable_decisions))
        self.assertEqual(checked[0]["requests"], [[257, edit]])
        self.assertEqual(rows[-1]["blockedBy"], 1)
        rows[-1]["blockedBy"] = 258
        with self.assertRaisesRegex(ValueError, "turn 520"):
            turn_journal.rebuild(report, tape, turns.portable_decisions)
        with self.assertRaisesRegex(ValueError, "16384"):
            turn_journal.rebuild(report, [None] * 16_385, turns.portable_decisions)
