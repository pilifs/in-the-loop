"""Queue occurrences share one position, source locator and digest across readers."""
import unittest
from unittest.mock import patch

from loop_review import digest, encode, files, lineage, native, round_capture, session_capture, turns
import queue_state
from viewer_snapshot import watcher_history
from viewer_snapshot.snapshot_inventory import Audit


class Tree(dict):
    """Simulate a batch reader completing in a different order from the listing."""
    sha = "a" * 40

    def list_paths(self, *prefixes):
        return list(self)

    def read_many(self, paths):
        return {p: self[p] for p in reversed(paths) if self[p] is not None}


class QueueLineage(unittest.TestCase):
    def setUp(self):
        def line(action, **fields):
            return queue_state.row_bytes(dict(action=action, name="example", time="2026-12-07T22:15:00Z", **fields))

        add = line("add")
        hold = line("hold")
        self.start = line("start", run="turn", session="child")
        bind = line("transition", operations=[dict(event="bind-run", args=dict(record="worker"))])
        self.path = queue_state.journal_name(1, self.start)
        self.tree = Tree({self.path: self.start, queue_state.JOURNAL: b"\n" + add + hold + hold,
                          queue_state.journal_name(2, bind): bind})
        self.hashes = [digest(raw) for raw in (add, hold, hold, self.start, bind)]

    def test_frozen_lines_and_sorted_appends_share_the_same_positions(self):
        starts = session_capture.project(self.tree, self.tree.sha, 4)
        self.assertEqual(starts["eventSha256"], self.hashes[:4])
        start, = starts["starts"]
        first, launch = lineage.by_run(self.tree)["single-turn"]["events"]
        self.assertEqual(first["locator"], queue_state.JOURNAL + ":2")
        for row in start, launch:
            self.assertEqual((row["sequence"], row["locator"], row["sha256"]), (4, self.path, self.hashes[3]))
        with patch.object(round_capture, "LocalTree", return_value=self.tree):
            adds, bindings, _, ordinary = round_capture._journal(self.tree.sha)
        self.assertEqual(adds["example"][::2], (1, self.hashes[0]))
        self.assertEqual(bindings["worker"][::2], (5, self.hashes[4]))
        self.assertEqual(ordinary, {start["session"]})
        with self.assertRaisesRegex(ValueError, "prefix"):
            session_capture.project(self.tree, self.tree.sha, 6)

    def test_missing_or_invalid_bytes_cannot_renumber_a_later_event(self):
        for broken, disposition in ((None, "missing"), (self.start.rstrip(), "invalid")):
            self.tree[self.path] = broken
            with self.assertRaisesRegex(ValueError, "incomplete queue journal"):
                lineage.by_run(self.tree)
            with self.assertRaisesRegex(ValueError, "incomplete queue journal"):
                session_capture.project(self.tree, self.tree.sha)
            with patch.object(round_capture, "LocalTree", return_value=self.tree):
                with self.assertRaisesRegex(ValueError, "incomplete queue journal"):
                    round_capture._journal(self.tree.sha)
            audit = Audit()
            rows, (gap,) = watcher_history._journal(self.tree, audit)
            self.assertEqual(gap["path"], self.path)
            self.assertEqual([r["action"] for r in rows], ["add", "hold", "hold", "transition"])
            source, = (s for s in audit.inputs.values() if s["locator"] == self.path)
            self.assertEqual(source["disposition"], disposition)

    def test_only_an_absent_journal_allows_legacy_jobs_without_launches(self):
        self.assertEqual(lineage.by_run(Tree()), {})
        with self.assertRaisesRegex(ValueError, "no journal evidence"):
            session_capture.project(Tree(), Tree.sha)
        self.tree[queue_state.JOURNAL] += b"[]\n"
        with self.assertRaisesRegex(ValueError, "queue.jsonl:5"):
            lineage.by_run(self.tree)

    def test_duplicate_path_is_ambiguous_even_when_the_blob_is_identical(self):
        with patch.object(self.tree, "list_paths", return_value=[*self.tree, self.path]):
            with self.assertRaisesRegex(ValueError, "duplicate journal path"):
                lineage.by_run(self.tree)


class Submissions(unittest.TestCase):
    def setUp(self):
        from loop_review import turn_protocol as protocol

        receipts, self.proposal = turns.example()
        self.rows, self.pin = turns.history(receipts)
        self.jobs = []
        # Use the verified stream outcomes on synthetic launch coordinates.
        # Preserve which runs are shared, including across sessions.
        runs = {}
        for n, row in enumerate(self.rows, 1):
            launch = row["request"]["launch"]
            run = runs.setdefault(launch["run"], f"private-run-{n}")
            launch.update(run=protocol.identity("run", run), leg=2, cycle=n)
            row["before"] = protocol.request_id(row["signer"], row["request"])
            self.jobs.append(dict(id=f"private-name-{n}", run=run, status="passed",
                                  submissionTurn=dict(leg=2, cycle=n, sessionSha256=digest(encode(row["thread"]))),
                                  submissionThreadSha256=row["thread"]))

    def review(self, jobs, proposal=None):
        raw = files.frame(dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=1, jobs=jobs))
        return turns.compare(self.rows, self.pin, proposal, survey=True,
                             jobs=(files.Embedded(raw), raw[:64].decode()))["jobs"]

    def test_lost_submitting_context_is_counted_once_per_job_and_only_from_a_supported_baseline(self):
        self.jobs.append(dict(self.jobs[1], id="private-name-9", status="failed"))
        self.jobs[0].pop("status")
        self.jobs[0]["gap"] = "missing receipt"
        proposal = [self.proposal, dict(at=5, prompt=digest(b"shadowed"))]
        result = self.review(self.jobs, proposal)
        self.assertEqual(result["summary"], dict(total=9, retained=3, unsupported=2, lost=4, lostPasses=3,
                                                linked=9, missingResults=1, sourceGaps=1))
        self.assertEqual(result["unlinked"], {})
        self.assertEqual([r["job"] for r in result["rows"] if r["cause"] == 2], [2, 3, 5, 9])
        self.assertEqual(result["survey"][1], dict(lost=4, lostPasses=3))
        self.assertEqual(result["survey"][5], dict(lost=0, lostPasses=0))
        self.assertNotIn(b"private-", encode(result))
        with patch.object(native, "library", return_value=None):
            self.assertEqual(self.review(self.jobs, proposal), result)
        for n, expected in enumerate(result["survey"], 1):
            if expected["lost"]:
                single = self.review(self.jobs, dict(at=n, prompt=digest(b"change")))["summary"]
                self.assertEqual({k: single[k] for k in expected}, expected)

    def test_a_summary_cannot_submit_and_no_conflicting_or_unconfirmed_identity_can_link(self):
        from loop_review import turn_protocol as protocol

        first, second, third = self.rows[:3]
        second["request"]["launch"] = dict(first["request"]["launch"])
        third["request"]["launch"]["kind"] = "summary"
        for row in (second, third):
            row["before"] = protocol.request_id(row["signer"], row["request"])
        self.jobs[3].pop("submissionThreadSha256")
        self.jobs[4]["submissionThreadSha256"] = digest(b"other thread")
        self.jobs[4]["submissionTurn"]["sessionSha256"] = digest(b"other session")
        self.jobs[5].pop("submissionThreadSha256")
        self.jobs[5].pop("submissionTurn")
        result = self.review(self.jobs)
        self.assertEqual(result["unlinked"], {"ambiguous cycle": [1], "cycle absent": [2, 3],
                                              "missing thread commitment": [4], "different thread": [5],
                                              "no recorded turn": [6]})
        with patch.object(native, "library", return_value=None):
            self.assertEqual(self.review(self.jobs), result)

    def test_coordinated_alternatives_count_each_link_once_and_keep_missing_evidence_visible(self):
        self.jobs += [dict(self.jobs[4], id="private-name-9", status="failed"), dict(id="z", gap="missing receipt")]
        raw = files.frame(dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=1, jobs=self.jobs))
        jobs = (files.Embedded(raw), raw[:64].decode())
        choices = [None, [self.proposal, dict(self.proposal, at=5)], dict(self.proposal, at=6)]
        # The synthetic cycle assignments in setUp stand in for the importer.
        with patch.object(turns, "history", return_value=(self.rows, self.pin)):
            history = turns.SignedTurns([])
            with patch.object(files, "load", wraps=files.load) as read:
                sweep = history.sweep(choices, jobs=jobs)
                self.assertEqual(read.call_count, 1)
            with patch.object(native, "library", return_value=None):
                self.assertEqual(turns.SignedTurns([]).sweep(choices, jobs=jobs), sweep)
        self.assertEqual(sweep["jobs"]["summary"], dict(total=10, linked=9, retained=7, lost=0, lostPasses=0,
                                                       unsupported=2, missingResults=1, sourceGaps=1))
        self.assertEqual(sweep["jobs"]["unlinked"], {"no recorded turn": [10]})
        self.assertNotIn(b"private-", encode(sweep))
        self.assertEqual([(c["lostJobs"], c["lostPasses"]) for c in sweep["choices"]], [(0, 0), (4, 3), (0, 0)])
        for choice in sweep["choices"]:
            report = history.select(choices, choice["number"], jobs=jobs, expect_sweep=digest(encode(sweep)))
            self.assertEqual(history.compare(choice["proposal"], jobs=jobs), report)
            report["jobs"]["historySha256"] = digest(b"other")
            with self.assertRaises(ValueError):
                turns.check_choice(sweep, choice["number"], report)
        with self.assertRaises(ValueError):
            history.sweep(choices, jobs=(jobs[0], digest(b"unrelated")))

    def test_a_late_run_only_receipt_retracts_all_and_only_possible_competitors(self):
        from copy import deepcopy
        from loop_review import turn_protocol as protocol

        rows = deepcopy(self.rows)
        key = rows[1]["request"]["launch"]["run"]
        rows[5]["request"]["launch"] = dict(run=key, kind="run")
        rows[5]["before"] = protocol.request_id(rows[5]["signer"], rows[5]["request"])
        jobs = [self.jobs[1], dict(self.jobs[1], id="second", status="failed")]
        # A fully named occurrence in an unrelated run stays available.
        jobs.append(dict(self.jobs[0], id="third", run="other-run"))
        rows[0]["request"]["launch"]["run"] = protocol.identity("run", "other-run")
        rows[0]["before"] = protocol.request_id(rows[0]["signer"], rows[0]["request"])
        raw = files.frame(dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=0, jobs=jobs))
        capture = files.Embedded(raw), raw[:64].decode()
        menu = [None, self.proposal] * 33
        receipts = [str(i).encode() for i in range(len(rows))]
        for lib in (native.library(), None):
            with patch.object(native, "library", return_value=lib), patch.object(
                    turns, "inspect", side_effect=lambda raw: rows[int(raw)]):
                watch = turns.SignedTurns(receipts[:5]).watch(menu, jobs=capture)
                before = watch.sweep()
                self.assertEqual(before["choices"][1]["lostJobs"], 2)
                with self.assertRaises(ValueError):
                    watch.append(5, receipts[5:] + receipts[:1])
                self.assertEqual(watch.sweep(), before)
                watch.append(5, receipts[5:])
                full = turns.SignedTurns(receipts)
                after = watch.sweep()
                self.assertEqual(after, full.sweep(menu, jobs=capture))
                self.assertEqual(after, full.watch(menu, jobs=capture).sweep())
                self.assertEqual(after["choices"][1]["lostJobs"], 0)
                self.assertEqual(after["jobs"]["unlinked"], {"ambiguous cycle": [1, 2]})
                self.assertEqual(after["jobs"]["summary"]["linked"], 1)
                report = full.compare(self.proposal, survey=True, jobs=capture)
                self.assertEqual(report["jobs"]["unlinked"], after["jobs"]["unlinked"])

    def test_late_competitor_retracts_submission_losses_without_rolling_back_the_edit(self):
        from copy import deepcopy
        from loop_review import turn_protocol as protocol
        from io import BytesIO

        rows = deepcopy(self.rows)
        source = rows[1]["request"]["launch"]
        rows[3]["request"]["launch"] = dict(source, kind="summary")
        rows[6]["request"]["launch"] = dict(source)
        for row in rows:
            row["before"] = protocol.request_id(row["signer"], row["request"])
        jobs = [self.jobs[1], dict(self.jobs[1], id="second", status="failed"), dict(id="z", gap="no receipt")]
        raw = files.frame(dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=0, jobs=jobs))
        capture = (files.Embedded(raw), raw[:64].decode())
        menu = [None, self.proposal] * 33
        # Supply the same verified events as setUp, on controlled launch coordinates.
        receipts = [str(i).encode() for i in range(len(rows))]
        for lib in (native.library(), None):
            with patch.object(native, "library", return_value=lib), patch.object(
                    turns, "inspect", side_effect=lambda raw: rows[int(raw)]):
                parent = turns.SignedTurns(receipts[:2])
                before = parent.sweep(menu, jobs=capture)
                with patch.object(files, "load", wraps=files.load) as read:
                    watch = parent.watch(menu, jobs=capture)
                    watch.sweep()["jobs"]["unlinked"].clear()
                    self.assertEqual(watch.sweep(), before)
                    with self.assertRaises(ValueError):
                        watch.append(2, receipts[2:] + receipts[:1])
                    self.assertEqual(watch.sweep(), before)
                    watch.append(2, receipts[2:6])
                    self.assertEqual(read.call_count, 1)
                middle = watch.sweep()
                self.assertEqual(middle, turns.SignedTurns(receipts[:6]).sweep(menu, jobs=capture))
                self.assertEqual(middle["choices"][1]["lostJobs"], 2)
                self.assertEqual(middle["choices"][1]["lostPasses"], 1)
                out = BytesIO()
                no_jobs = turns.SignedTurns(receipts[:6]).sweep(menu)
                for expected in (no_jobs, middle):
                    request = dict(first=6, parentSha256=digest(encode(expected)), receipts=["6", "7"])
                    self.assertEqual(turns.stream_sweep(watch, BytesIO(encode(request) + b"\n"), out),
                                     int(expected is no_jobs))
                after = watch.sweep()
                self.assertEqual(after, turns.SignedTurns(receipts).sweep(menu, jobs=capture))
                self.assertEqual(after["jobs"]["unlinked"], {"no recorded turn": [3], "ambiguous cycle": [1, 2]})
                self.assertEqual(after["choices"][1]["lostJobs"], 0)
                self.assertEqual(after["choices"][1]["first"], 2)
                self.assertNotIn(b"private-", out.getvalue())

    def test_an_unavailable_engine_is_not_recorded_as_missing_job_evidence(self):
        from loop_review import capture
        with patch.object(native, "library", side_effect=ValueError("stale engine")):
            with self.assertRaisesRegex(ValueError, "stale engine"):
                capture.capture(Tree())

    def test_a_malformed_capture_cannot_become_a_turn_link(self):
        first = self.jobs[0]
        for broken in (dict(run=None), dict(submissionThreadSha256=False),
                       *(dict(withheld=value) for value in (0, None, "", [], True)),
                       *(dict(submissionTurn=dict(first["submissionTurn"], **edit)) for edit in
                         (dict(cycle=True), dict(leg=2.0), dict(leg=0), dict(sessionSha256=None)))):
            with self.assertRaises(ValueError):
                self.review([dict(first, **broken)])
        for jobs in ([], [first, first], self.jobs[::-1]):
            with self.assertRaises(ValueError):
                self.review(jobs)
        for changed in (dict(submissionThreadSha256=digest(b"other")),
                        dict(submissionTurn=dict(first["submissionTurn"], sessionSha256=digest(b"other")))):
            with self.assertRaisesRegex(ValueError, "session and thread"):
                self.review([first, dict(first, id="second", **changed)])


if __name__ == "__main__":
    unittest.main()
