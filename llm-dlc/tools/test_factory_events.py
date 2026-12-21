"""Contract checks with no queue, provider, destination or proof work."""
import json
from pathlib import Path
import unittest

import factory_events as events
from itl_events import OccurrenceConflict
import writer_events
from writer_ledger import fact_document


class History(events.Events):
    def _call(self, command, *, raw):
        assert command == "append"
        return {"added": self.append(json.loads(raw))}

    def __init__(self, root):
        self.root = root
        self.rows = {}

    def inspect(self, ref):
        return self.rows[ref]

    def lookup(self, ids):
        return {ref: self.rows[ref] for ref in ids if ref in self.rows}

    def append(self, rows):
        staged = {}
        for row in rows:
            ref = events.identity(row["source"], row["key"])
            entry = dict(row, id=ref)
            if ref not in self.rows and ref not in staged:
                staged[ref] = entry
            elif self.rows.get(ref, staged.get(ref)) != entry:
                raise OccurrenceConflict(ref)
        self.rows.update(staged)
        return list(staged)


class Integration(unittest.TestCase):
    def test_discovery_uses_native_order_when_a_selected_merge_arrives_first(self):
        import discovery_events
        base = events.ROOT / "verification/experiments/merge-intake-hardening/text"
        expected = json.loads((base / "roster.json").read_bytes())
        source = json.loads((base / "merges/770.json").read_bytes())[0]
        group = events.Group(None)
        prior = events.merge(group, source)
        pin = "8fe65add0ced1eb131881fb31996a8eb15a11815dbe831cbffdfbae3f5bd0fce"
        cut = discovery_events.restore(group, base, pin)
        history = {}
        for row in group.rows:
            ref = events.identity(row["source"], row["key"])
            self.assertEqual(history.setdefault(ref, row), row)
        rows = [dict(r, id=k) for k, r in history.items()]
        report = discovery_events.status(rows, 26426726, *expected["interval"], expected["asOf"])
        self.assertEqual(report["history"]["cut"], cut)
        for name in ("coverage", "lastCompleteFrontier", "updateWatermark", "rosterDigest", "admission"):
            self.assertEqual(report[name], expected[name])
        self.assertEqual(next(r["event"] for r in report["rows"] if r["number"] == 770), prior)
        polls = [r for r in rows if r["kind"] == "MergeReadFinished" and r["data"]["operation"] == "poll"]
        self.assertEqual([prior in r["inputs"] for r in polls], [True] * 3)
        self.assertNotIn(source["facts"]["title"], json.dumps(rows))
        self.assertNotIn(expected["actions"][0]["reason"], json.dumps(rows))
        with self.assertRaises(ValueError):
            discovery_events.restore(events.Group(None), base, "0" * 64)

    def test_discovery_pages_keep_the_legacy_cut_and_check_same_id_retries(self):
        from unittest.mock import patch
        import discovery_events as adapter
        import merge_discovery as discovery
        base = events.ROOT / "verification/experiments/merged-pr-discovery/databind"
        pin = json.loads((base / "manifest.json").read_bytes())["snapshotDigest"]
        native = discovery.Journal(Path(":memory:"), True)
        self.addCleanup(native.close)
        discovery.restore(native, base, pin)
        receipts = native.events()
        roster = json.loads((base / "roster.json").read_bytes())
        repo = roster["enrollment"]["numericId"]
        history = History(None)

        def report(cut=None):
            return adapter.status(list(history.rows.values()), repo, *roster["interval"], roster["asOf"], cut)

        group = events.Group(history)
        # Simulate an installation that already recorded this export before paging.
        with patch.object(adapter, "PAGE", 4096):
            original = adapter.restore(group, base, pin)
        group.flush()
        self.assertEqual(adapter.restore(group, base, pin), original)
        self.assertEqual(group.flush_scan(closing=2), [])
        early = adapter.snapshot(group, receipts[:64])
        group.flush()
        self.assertEqual(report()["history"]["cut"], original)
        self.assertEqual(len(report(early)["history"]["receipts"]), 64)
        # Reconstruct in the other order. A single page can end inside a poll.
        history = History(None)
        group = events.Group(history)
        self.assertEqual(adapter.snapshot(group, receipts[:64]), early)
        group.flush()
        self.assertEqual(adapter.restore(group, base, pin), original)
        self.assertEqual(len(group.rows), len(receipts) - 64 + 2)
        group.flush_scan(closing=2)
        self.assertEqual(history.rows[original]["version"], 2)
        self.assertEqual(report()["rosterDigest"], roster["rosterDigest"])
        self.assertEqual(report(early)["openReads"], [receipts[1]["cause"]])
        # The enrollment ID commits to the configuration but omits its source.
        changed = dict(receipts[0], source=dict(receipts[0]["source"], sha256="0" * 64))
        adapter.snapshot(group, [changed, *receipts[1:]])
        with self.assertRaises(OccurrenceConflict) as conflict:
            group.flush_scan()
        self.assertEqual(conflict.exception.ident, next(iter(history.rows)))
        page = history.rows[history.rows[early]["inputs"][0]]
        page["inputs"].reverse()
        with self.assertRaisesRegex(ValueError, "discovery page"):
            report()

    def test_progress_is_bounded_by_the_first_gap_and_drops_private_details(self):
        group = events.Group(None)
        records, deliveries = [], []
        for seq, state in enumerate(["done", "pending", "done"], 1):
            row = fact_document("r", "ProjectionRequested", "cost", str(seq),
                                {"handler": "test-costs", "prompt": "private draft"})
            records.append(dict(seq=seq, id=row["id"], kind=row["kind"], payload=row))
            deliveries.append(dict(event=row["id"], kind=row["kind"], consumer="cost", state=state,
                                   tries=1, detail={"reason": "private draft"}))
        writer_events.snapshot(group, records, deliveries)
        self.assertNotIn("private draft", json.dumps(group.rows))
        rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        report = writer_events.progress(rows)
        self.assertEqual(report["consumers"], [dict(consumer="cost", outstanding=1,
            observedThrough=records[2]["id"], nextOutstanding=records[1]["id"], settledThrough=records[0]["id"])])
        raw = json.dumps(report).encode()
        receipt = dict(through=3, sha256=events.digest(raw))
        self.assertEqual(writer_events.pending_counts(raw, receipt), dict(through=3, pending={"cost": 1}))
        with self.assertRaisesRegex(ValueError, "progress file"):
            writer_events.pending_counts(raw + b" ", receipt)
        with self.assertRaisesRegex(ValueError, "progress cutoff"):
            writer_events.pending_counts(raw, dict(receipt, through=2))
        self.assertIsNone(writer_events.progress(rows, "missing")["consumers"][0]["settledThrough"])
        with self.assertRaises(ValueError):
            writer_events.progress(rows[1:])
        with self.assertRaises(ValueError):
            writer_events.snapshot(group, records[::-1], deliveries)

        # The same writer can settle a delivery without appending an event.
        # A later backfill of either older scan must not reopen that work.
        journal = {row["id"]: row for row in rows}
        def observe(source, work):
            batch = events.Group(None)
            cut = writer_events.snapshot(batch, source, work)
            for row in batch.rows:
                ref = events.identity(row["source"], row["key"])
                journal.setdefault(ref, dict(row, id=ref))
            return cut

        settled = [dict(d, state="done") for d in deliveries]
        done = observe(records, settled)
        short = observe(records[:1], deliveries[:1])
        waiting = observe(records, [dict(d, state="waiting") for d in deliveries])
        self.assertEqual(observe(records, settled), done)
        history = list(journal.values())
        self.assertEqual(writer_events.progress(history), writer_events.progress(history, cut=done))
        self.assertEqual(writer_events.progress(history)["consumers"][0]["outstanding"], 0)
        self.assertEqual(writer_events.progress(history, cut=short)["through"], 1)
        self.assertEqual(writer_events.progress(history, cut=waiting)["consumers"][0]["outstanding"], 3)
        with self.assertRaisesRegex(ValueError, "DeliveriesObserved"):
            writer_events.progress(history, cut=history[0]["id"])
        # A competing snapshot adds work but lacks a previously settled delivery.
        other = observe(records, [*deliveries, dict(deliveries[0], consumer="index")])
        conflict = list(journal.values())
        with self.assertRaisesRegex(ValueError, "incompatible"):
            writer_events.progress(conflict)
        self.assertEqual(writer_events.progress(conflict, cut=other)["consumers"][0]["outstanding"], 1)
        self.assertEqual(writer_events.progress(conflict, cut=done), writer_events.progress(history))

        # A live backfill must consider earlier settlements but stop before
        # a conflicting scan, even in the same page. A manual cut is exact.
        from unittest.mock import Mock
        source = Mock()
        source.pages.return_value = [dict(events=conflict[:-2]), dict(events=conflict[-2:])]
        self.assertEqual(writer_events.read_progress(source, trigger=waiting), writer_events.progress(history))
        self.assertEqual(writer_events.read_progress(source, cut=waiting), writer_events.progress(history, cut=waiting))
        with self.assertRaisesRegex(ValueError, "missing writer refresh trigger"):
            writer_events.read_progress(source, trigger="absent")
        with self.assertRaisesRegex(ValueError, "DeliveriesObserved"):
            writer_events.read_progress(source, trigger=history[0]["id"])

    def test_refresh_keeps_private_progress_and_removes_only_its_own_failed_write(self):
        from contextlib import contextmanager
        from unittest.mock import Mock, patch
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as directory, patch.object(
                writer_events, "read_progress", return_value=dict(through=7)):
            path = Path(directory) / "progress.json"
            path.write_bytes(b"previous")
            temporary = path.with_suffix(".request")
            history = Mock()
            writer_events.refresh(history, path)
            update = history.subscribe.call_args.args[3]
            row = dict(source="writer-progress", key="scan")

            temporary.write_bytes(b"someone else")
            with self.assertRaises(FileExistsError):
                update(row, "request")
            self.assertEqual(temporary.read_bytes(), b"someone else")
            temporary.unlink()

            fdopen = os.fdopen

            @contextmanager
            def broken(fd, mode, **options):
                with fdopen(fd, mode, **options) as f:
                    f.write(b"partial")
                    yield Mock(write=Mock(side_effect=OSError("write failed")))

            for failure in (patch.object(os, "fdopen", broken),
                            patch.object(Path, "replace", side_effect=OSError("replace failed"))):
                with failure, self.assertRaises(OSError):
                    update(row, "request")
                self.assertEqual(path.read_bytes(), b"previous")
                self.assertFalse(temporary.exists())

            # A wrapper can fail on either side of acquiring the stream.
            # Closing the descriptor twice would mask the original failure.
            for after_wrap in (False, True):
                def fail(fd, mode, **options):
                    if after_wrap:
                        fdopen(fd, mode, **options).close()
                    raise RuntimeError("stream unavailable")

                with patch.object(os, "fdopen", side_effect=fail) as wrap, \
                        self.assertRaisesRegex(RuntimeError, "stream unavailable"):
                    update(row, "request")
                with self.assertRaises(OSError):
                    os.fstat(wrap.call_args.args[0])
                self.assertEqual(path.read_bytes(), b"previous")
                self.assertFalse(temporary.exists())

            with patch.object(Path, "replace", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                update(row, "request")
            self.assertEqual(path.read_bytes(), b"previous")
            self.assertFalse(temporary.exists())

            previous = os.umask(0)
            try:
                with patch.object(os, "open", wraps=os.open) as opened:
                    receipt = update(row, "request")
            finally:
                os.umask(previous)
            opened.assert_called_once_with(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(path.read_bytes()), dict(through=7))
            self.assertEqual(receipt, dict(through=7, sha256=events.digest(path.read_bytes())))
            self.assertFalse(temporary.exists())

    def test_history_reader_options_do_not_leak_into_live_commands(self):
        import argparse
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        import brief_intake
        import merge_discovery
        import rounds
        from sync_commands import writer

        intake = argparse.ArgumentParser()
        brief_intake.parser(intake.add_subparsers())

        def show_brief(options):
            args = intake.parse_args(["intake", "show", "sample", *options])
            return brief_intake.cli(None, events.ROOT, args)

        def factory(options):
            with patch("sys.argv", ["factory_events.py", *options, "show", "--offline", "copy"]):
                events.main()

        # Stop at the reader boundary. No executable is started and no live state consulted.
        class Read(Exception):
            pass

        def read(history, **kwargs):
            raise Read(history.executable, kwargs["offline"])

        self.enterContext(patch.object(events.Events, "read", read))
        self.enterContext(patch.object(events.Events, "pages", read))
        self.enterContext(patch.object(merge_discovery, "Journal", side_effect=AssertionError("live discovery")))
        self.enterContext(patch.object(rounds, "on_record", side_effect=AssertionError("live rounds")))
        for value in (None, "", "itl", "./my-itl", "/fixture/itl"):
            options = [] if value is None else ["--itl", value]
            saved = ["--history", "copy", *options]
            with self.subTest(value=value), redirect_stderr(StringIO()) as err:
                for run, args in ((merge_discovery.main, ["status", "1"]), (rounds.main, ["show"])):
                    if options:
                        with self.assertRaises(SystemExit) as refused, redirect_stderr(StringIO()) as reason:
                            run([*args, *options])
                        self.assertEqual(refused.exception.code, 2)
                        self.assertIn("--itl requires --history", reason.getvalue())
                    if value == "":
                        with self.assertRaises(SystemExit) as refused, redirect_stderr(StringIO()) as reason:
                            run([*args, *saved])
                        self.assertEqual(refused.exception.code, 2)
                        self.assertIn("--itl must not be empty", reason.getvalue())
                    else:
                        with self.assertRaises(Read) as seen:
                            run([*args, *saved])
                        self.assertEqual(seen.exception.args, ("itl" if value is None else value, Path("copy")))
                if value == "":
                    with self.assertRaises(SystemExit) as refused, redirect_stderr(StringIO()) as reason:
                        factory(options)
                    self.assertEqual(refused.exception.code, 2)
                    self.assertIn("--itl must not be empty", reason.getvalue())
                    with self.assertRaisesRegex(brief_intake.Problem, "--itl must not be empty"):
                        show_brief(saved)
                else:
                    for show, args in ((factory, options), (show_brief, saved)):
                        with self.assertRaises(Read) as seen:
                            show(args)
                        self.assertEqual(seen.exception.args, ("itl" if value is None else value, Path("copy")))
                if options:
                    with self.assertRaisesRegex(brief_intake.Problem, "--itl requires --history"):
                        show_brief(options)
                    self.assertEqual(writer.run(None, ["status", *options]), 1)
                    self.assertIn("--itl requires --history", err.getvalue())
                if value is not None and not Path(value).is_absolute():
                    self.assertEqual(writer.run(None, ["status", *saved]), 1)
                    self.assertIn("absolute path", err.getvalue())
                else:
                    with self.assertRaises(Read) as seen:
                        writer.run(None, ["status", *saved])
                    self.assertEqual(seen.exception.args, ("itl" if value is None else value, Path("copy")))

    def test_writer_status_bounds_the_scan_selection_before_reading_progress(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from sync_commands import writer

        fact = fact_document("r", "ViewPublished", "cost", "1",
                             {"handler": "test-costs", "files": {"costs.json": "pin"}})
        group = events.Group(History(None))
        cut = writer_events.snapshot(group, [dict(seq=1, id=fact["id"], kind=fact["kind"], payload=fact)], [])
        group.flush()
        rows = list(group.history.rows.values())
        head = "a" * 64
        args = ["status", "--history", "saved", "--at", head]
        out, err = StringIO(), StringIO()
        pages = [dict(events=rows[:-1]), dict(events=[]), dict(events=rows[-1:])]
        def interrupted(**options):
            yield from pages
            yield dict(events=[dict(rows[-1], id="broken", data={})])
            raise ValueError("incomplete stream")

        with patch.object(events.Events, "pages", return_value=pages) as read, redirect_stdout(out), redirect_stderr(err):
            # Saved progress can be read with just the tools, without the
            # exporter's installation or the site's editorial policy.
            with patch.dict("sys.modules", {"viewer_export": None, "viewer_export.ledger_reader": None}) as modules:
                del modules["writer_events"]
                self.assertEqual(writer.run(None, [*args, "--cut", cut]), 0)
            read.assert_called_once_with(offline=Path("saved"), at=head, sources="writer-progress",
                                         source_prefixes="writer/")
            read.return_value = pages[:-1]
            self.assertEqual(writer.run(None, args), 1)
            read.return_value = [*pages, dict(events=[dict(rows[-1], id="broken", data={})])]
            self.assertEqual(writer.run(None, args), 1)
            read.side_effect = interrupted
            self.assertEqual(writer.run(None, [*args, "--cut", cut]), 1)
            self.assertEqual(writer.run(None, args), 1)
            self.assertEqual(writer.run(None, ["status", "--at", ""]), 1)
            self.assertEqual(read.call_count, 5)
        report = json.loads(out.getvalue())
        self.assertEqual(report["through"], 1)
        self.assertEqual(report["invalidations"], [["view", "cost", dict(
            seq=1, eventId=fact["id"], handler="test-costs", revision=None, files=["costs.json"])]])
        self.assertIn("no recorded writer delivery snapshot", err.getvalue())
        self.assertIn("malformed writer scan", err.getvalue())
        self.assertEqual(err.getvalue().count("incomplete stream"), 2)
        self.assertIn("--at requires --history", err.getvalue())

    def test_writer_pages_bind_each_delivery_to_its_own_ordered_writer_events(self):
        group = events.Group(History(None))
        source = "writer/local"
        a, b = (group.add(source, name, "QueueModeChanged", dict(seq=seq, payload={}))
                for name, seq in (("a", 2), ("b", 5)))
        first, last = (dict(event=name, consumer="index", state="pending") for name in ("a", "b"))

        def page(refs, rows):
            data = dict(source=source, deliveries=rows)
            return group.add("writer-progress", events.key("page", refs, data), "DeliveryPage", data, *refs)

        def scan(refs, **changes):
            data = dict(source=source, through=5, events=2, deliveryCount=2)
            data.update(changes)
            key = events.key("pages", data, refs)
            group.rows.append(events.event("writer-progress", key, "DeliveriesObserved", data, inputs=refs, version=2))
            group.flush()
            return events.identity("writer-progress", key)

        def progress(cut=None):
            return writer_events.progress(iter(group.history.rows.values()), cut=cut)

        left, right = page([a], [first]), page([b], [last])
        good = scan([left, right])
        expected = progress()
        self.assertEqual(expected["deliveries"], [first, last])
        # Each page and the final observation have valid keys and counts.
        # Checking only the combined sets would accept these mismatches.
        for refs in ([page([a], [last]), page([b], [first])],
                     [left, page([a, b], [last])], [right, left], [page([b, a], [first, last])]):
            bad = scan(refs)
            with self.assertRaisesRegex(ValueError, "page"):
                progress(bad)
        for change in (dict(events=3), dict(deliveryCount=1), dict(through=6)):
            with self.assertRaises(ValueError):
                progress(scan([left, right], **change))
        with self.assertRaises(ValueError):
            progress()
        self.assertEqual(progress(good), expected)
        # A page checked on the previous read has to be checked again.
        group.history.rows[left]["data"]["deliveries"][0]["state"] = "done"
        with self.assertRaisesRegex(ValueError, "delivery page"):
            progress(good)

    def test_large_scan_advances_only_on_its_final_observation(self):
        class Journal(History):
            def __init__(self):
                self.by_id = {}
                self.stop = False

            def append(self, rows):
                if self.stop and rows[-1]["kind"] == "DeliveriesObserved":
                    raise InterruptedError()
                added = []
                for row in rows:
                    ref = events.identity(row["source"], row["key"])
                    if ref not in self.by_id:
                        self.by_id[ref] = dict(row, id=ref)
                        added.append(ref)
                return added

        history = Journal()
        group = events.Group(history)
        records, deliveries = [], []
        for seq in range(1, 4097):
            item = fact_document("local", "ProjectionRequested", "cost", str(seq), {"handler": "test-costs"})
            records.append(dict(seq=seq, id=item["id"], kind=item["kind"], payload=item))
            for consumer in ("index", "page"):
                state = "pending" if consumer == "page" and seq == 300 else "done"
                deliveries.append(dict(event=item["id"], kind=item["kind"], consumer=consumer, state=state, tries=1))
        writer_events.snapshot(group, records[:1], deliveries[:2])
        group.flush()
        writer_events.snapshot(group, records, deliveries)
        self.assertEqual(group.rows[-1]["version"], 2)
        history.stop = True
        with self.assertRaises(InterruptedError):
            writer_events.flush_scan(group)
        self.assertEqual(len(history.by_id), 4096)
        self.assertEqual(writer_events.progress(list(history.by_id.values()))["through"], 1)
        history.stop = False
        writer_events.flush_scan(group)
        rows = list(history.by_id.values())
        pages = [r for r in rows if r["kind"] == "DeliveryPage"]
        self.assertEqual(rows[-1]["inputs"], [p["id"] for p in pages])
        report = writer_events.progress(rows)
        self.assertEqual(report["deliveries"], deliveries)
        self.assertEqual(report["consumers"][1]["settledThrough"], records[298]["id"])
        self.assertEqual(report["consumers"][1]["nextOutstanding"], records[299]["id"])
        with self.assertRaisesRegex(ValueError, "delivery page"):
            writer_events.progress([r for r in rows if r != pages[0]])
        deliveries[599]["state"] = "done"
        writer_events.snapshot(group, records, deliveries)
        self.assertEqual(len(writer_events.flush_scan(group)), 2)
        updated = list(history.by_id.values())
        self.assertEqual(writer_events.progress(updated[:-1]), report)
        from unittest.mock import patch
        with patch.object(writer_events, "key", wraps=events.key) as check:
            self.assertEqual(writer_events.progress(updated)["consumers"][1]["outstanding"], 0)
        # The two observations share all but one of their 16 pages.
        self.assertEqual(sum(c.args[0] == "page" for c in check.call_args_list), len(pages) + 1)
        self.assertEqual(sum(c.args[0] == "pages" for c in check.call_args_list), 2)
        # Read the earlier paged selection even when the newer scan arrived first.
        reverse = updated[:-3] + updated[-2:] + updated[-3:-2]
        self.assertEqual(writer_events.progress(reverse, cut=rows[-1]["id"]), report)
        self.assertEqual(writer_events.progress(reverse), writer_events.progress(updated))

    def test_shared_checker_and_open_formal_claim_remain_distinct(self):
        root = Path(__file__).resolve().parents[2]
        for path in ("apache/commons-io/879", "fasterxml/jackson-core/1693"):
            case = events.Java(root, next((root / "verification/projects" / path).glob("*-*")))
            group = events.Group(None)
            case.register(group)
            self.assertFalse(any(r["kind"] == "ClaimReviewed" for r in group.rows))
            case.collect(group)
            answers = {(r["data"]["claim"], r["data"]["side"]): r["data"]
                       for r in group.rows if r["kind"] == "ClaimReviewed"}
            self.assertEqual(len(case.jobs), 1)
            if path.endswith("879"):
                self.assertEqual(answers["bytes", "parent"]["conclusion"], "refuted")
                self.assertEqual(answers["bytes", "fix"]["conclusion"], "established")
                self.assertEqual(len([r for r in group.rows if r["kind"] == "CheckerExecuted"]), 6)
            else:
                result = answers["owned-input-first-byte", "parent"]
                self.assertEqual(result["conclusion"], "refuted by original JVM")
                self.assertEqual(result["formalConclusion"], "open")
                self.assertTrue(result["checkerBlocker"])
                self.assertNotIn("witnesses", result)

    def test_review_inputs_and_judgments_can_arrive_after_the_writer(self):
        import claim_events
        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        group = events.Group(None)
        case.register(group)
        answers = case.collect(group)
        rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        result, = [r for r in rows if r["kind"] == "JobCollected"]
        job, receipt = result["data"]["job"], result["key"]
        spec = dict(receipt=receipt, source=result["data"]["sourceCommit"])
        request = dict(attempt="one", submission="review/test", before="tip", after="tip", candidate="tip", tree="t")
        published = dict(aggregate="review/" + case.path, revision="tip", submission=request["submission"],
                         receipts={job: spec}, files={"review.json": case.review_pin})
        def scan(**change):
            writer = events.Group(None)
            records = []
            for number, (kind, fields) in enumerate([("SubmissionRecorded", request), ("SubmissionSatisfied", request),
                                                      ("ViewPublished", dict(published, **change))], 1):
                item = dict(id=str(number), kind=kind)
                records.append(dict(**item, seq=number, payload=dict(repository="local", **item, **fields)))
            writer_events.observe_records(writer, records)
            return [dict(r, id=events.identity(r["source"], r["key"])) for r in writer.rows]

        def collected(history):
            group, = events.job_activity(history, job)[1]
            entry, = group["results"]
            return entry

        writer = scan()
        accepted = writer[-1]
        frozen = accepted["inputs"].copy()
        view, = writer_events.submissions(writer)[0]["result"]["reviews"]
        self.assertEqual(view["judgments"], [])
        self.assertIsNone(view["receipts"][0]["result"])
        selected, = collected(writer + [result])["acceptedReviews"]
        self.assertEqual(selected["judgments"], [])
        early = collected([r for r in rows if r["kind"] != "ClaimReviewed"])
        self.assertEqual(len(early["outputs"]), 6)
        self.assertNotIn("judgments", early)
        self.assertNotIn("acceptedReviews", early)
        for ordered in (rows + writer, writer + rows):
            matched = collected(ordered)
            self.assertEqual(matched["outputs"], early["outputs"])
            self.assertEqual([j["inputs"] for j in matched["judgments"]], [[a["event"]] for a in early["outputs"]])
            self.assertEqual(matched["acceptedReviews"], [dict(selected, judgments=answers)])
            view, = writer_events.submissions(ordered)[0]["result"]["reviews"]
            self.assertEqual(view["judgments"], answers)
            self.assertEqual(view["receipts"][0]["result"], result["id"])
            plan, = claim_events.claims(ordered, "bytes")
            for side in plan["claims"][0]["reviews"]:
                self.assertEqual(side["acceptedReviews"], [accepted["id"]])
        self.assertEqual(accepted["inputs"], frozen)
        for different in ([job], {job: dict(spec, receipt="older")}, {job: dict(spec, source="other")}):
            self.assertNotIn("acceptedReviews", collected(scan(receipts=different) + rows))
        for other in (scan(aggregate="review/another"), scan(files={"review.json": "earlier"})):
            self.assertEqual(collected(other + rows)["acceptedReviews"][0]["judgments"], [])
            plan, = claim_events.claims(other + rows, "bytes")
            self.assertNotIn("acceptedReviews", plan["claims"][0]["reviews"][0])
        # A receipt for another version of the same job cannot supply this execution.
        older = dict(result, key="older", id=events.identity(result["source"], "older"),
                     data=dict(result["data"], receiptSha256="older"))
        changed = [dict(r, inputs=[r["inputs"][0], older["id"], *r["inputs"][2:]])
                   if r["kind"] == "CheckerExecuted" else r for r in rows]
        with self.assertRaisesRegex(ValueError, "different evidence"):
            collected([older] + changed)

    def test_partial_views_drop_unreadable_links_and_their_dependent_judgments(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import claim_events
        import client_events

        group = events.Group(None)
        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        case.register(group)
        selection = group.add(client_events.SOURCE, "turn", "ContextSelected",
                              dict(session="test", invocation="step", attempt=0), "step")
        group.add(case.source, events.key("PlanChecked", "step", case.registration), "PlanChecked",
                  dict(invocation="step", planSha256=case.force["planSha256"]), case.registration, "step", selection)
        answers = case.collect(group)
        result, = [r for r in group.rows if r["kind"] == "JobCollected"]
        job = result["data"]["job"]
        request = dict(attempt="a", submission="sub", before="tip", after="tip", candidate="tip", tree="t")
        accepted = group.add("writer/r", "sub", "SubmissionSatisfied", dict(payload=dict(request, repository="r")))
        view = dict(repository="r", aggregate="review/" + case.path, revision="tip", submission="sub",
                    files={"review.json": case.review_pin},
                    receipts={job: dict(receipt=result["key"], source=result["data"]["sourceCommit"])})
        group.add("writer/r", "good", "ViewPublished", dict(payload=view), accepted)
        rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        worker = next(r for r in rows if r["kind"] == "CheckerExecuted")
        copy = dict(worker, key="wrong", id=events.identity(case.source, "wrong"))
        # A bad manifest on the right repository must not reappear as a
        # legacy unpinned review, even with the exact submission as input.
        bad = dict(rows[-1], id=events.identity("writer/r", "bad"), key="bad",
                   data=dict(payload=dict(view, files=["private"])))
        other = dict(rows[-1], id=events.identity("writer/other", "good"), source="writer/other")
        extra = [copy, bad, other]
        mixed = rows[:-1] + extra + rows[-1:]
        for reader in (events.job_activity, writer_events.submissions, claim_events.claims):
            with self.assertRaises((AttributeError, ValueError)):
                reader(mixed)
            skipped = []
            self.assertEqual(reader(mixed, on_gap=skipped.append), reader(rows))
            self.assertCountEqual(skipped, extra)
        for action in ("jobs", "claims", "turns", "legs", "submissions"):
            with patch("sys.argv", ["factory_events.py", action, "--json"]), \
                    patch.object(events.Events, "read", return_value=mixed), \
                    redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                events.main()
            self.assertIsInstance(json.loads(out.getvalue()), list)
            self.assertNotIn("private", out.getvalue() + err.getvalue())
            self.assertCountEqual(err.getvalue().splitlines(),
                                  [f'ITL history gap · skipped {r["id"]} {r["source"]} {r["kind"]}' for r in extra])

        # The worker is now the only input of this side besides its claim.
        # Keep the receipt, registration and independent sides in all views.
        side, = [r for r in rows if r["id"] in answers and worker["id"] in r["inputs"]]
        changed = [dict(r, inputs=[r["inputs"][0], copy["id"]]) if r == side else r for r in rows]
        changed.insert(changed.index(worker), copy)
        expected = [r for r in rows if r != side]
        for reader in (events.job_activity, writer_events.submissions, claim_events.claims):
            skipped = []
            self.assertEqual(reader(changed, on_gap=skipped.append), reader(expected))
            self.assertEqual([r["id"] for r in skipped], [copy["id"], side["id"]])
            missing = [dict(r, inputs=r["inputs"][:1]) if r == side else r for r in rows]
            skipped = []
            self.assertEqual(reader(missing, on_gap=skipped.append), reader(expected))
            self.assertEqual([r["id"] for r in skipped], [side["id"]])

    def test_collected_attempts_keep_their_ids_as_each_side_is_reviewed(self):
        import claim_events
        from unittest.mock import patch
        root = events.ROOT
        case = next((root / "verification/projects/apache/commons-text/770").glob("*/assessments/packaged-caller-qualification"))
        initial, fetched, reviewed = (events.Group(None) for _ in range(3))
        job = next(case.glob("runs/*219cf136")).name
        read = Path.read_bytes

        def before_review(path):
            if path == case / "review.json":
                self.fail("unexpected review read")
            return read(path)

        with patch.object(Path, "read_bytes", before_review):
            names = events.Java(root, case, plan_only=True).register(initial)
            self.assertEqual({r["kind"] for r in initial.rows}, {"PlanRecorded", "ClaimRegistered"})
            stage = events.Java(root, case)
            self.assertEqual(stage.register(fetched), names)
            stage.execution(fetched, job)
            self.assertFalse(any(r["kind"] == "ClaimReviewed" for r in fetched.rows))
            with self.assertRaisesRegex(ValueError, "no collected execution"):
                stage.execution(events.Group(None), "20261130-001416-pr-commons-io-879-0f-review-d861f463")
        stage.register(reviewed)
        stage.collect(reviewed)
        self.assertTrue(all(r in reviewed.rows for r in [*initial.rows, *fetched.rows]))
        rows = {events.identity(r["source"], r["key"]): r for r in reviewed.rows}
        records = [dict(r, id=k) for k, r in rows.items()]
        report, = claim_events.claims(records)
        finite, = claim_events.claims(records, "q1")
        self.assertEqual(len(finite["executions"]), 1)
        self.assertNotEqual(finite["executions"][0]["job"], job)
        claim, = [c for c in report["claims"] if c["claim"] == "accent-score-is-zero"]
        self.assertEqual([s["formalConclusion"] for s in claim["reviews"]], ["refuted", "established"])
        caller_job, = events.job_activity(records, job)[1]
        selected = caller_job["results"][0]["judgments"]
        self.assertEqual([(j["role"], j["status"]) for j in selected], [("caller", "refuted"), ("caller", "established")])
        self.assertEqual([j["via"] for j in selected], [s["qualification"]["event"] for s in claim["reviews"]])
        for side in claim["reviews"]:
            q = side["qualification"]
            self.assertIn(q["event"], side["inputs"])
            native, caller = [rows[i]["data"] for i in q["inputs"]]
            self.assertEqual({caller["side"], native["side"]}, {side["side"]})
            self.assertEqual(caller["job"], job)
            self.assertNotEqual(native["job"], job)
            self.assertEqual(q["job"], job)
            self.assertIn(caller["execution"], q["receipt"])
        # The native side is yielded before the caller is checked. A bad
        # caller must leave neither a side nor a partial citation on a job.
        parent, fix = claim["reviews"]
        wrong = [dict(r, inputs=[r["inputs"][0], fix["qualification"]["inputs"][1]])
                 if r["id"] == parent["qualification"]["event"] else r for r in records]
        gaps = []
        self.assertEqual(events.job_activity(wrong, on_gap=gaps.append),
                         events.job_activity([r for r in records if r["id"] != parent["event"]]))
        self.assertEqual([r["id"] for r in gaps], [parent["event"]])
        original = stage.report
        answer = next(c for c in original["claims"] if c["id"] == claim["claim"])["sides"]["parent"]
        answer["targetQualification"]["job"] = native["job"]
        with patch.object(Path, "read_bytes", lambda p: json.dumps(original).encode() if p == case / "review.json" else read(p)):
            with self.assertRaisesRegex(ValueError, "reviewed caller scope"):
                stage.collect(events.Group(None))

    def test_paired_review_follows_its_own_attempt_and_qualifies_the_exact_pair(self):
        import claim_events
        from unittest.mock import patch
        root = events.ROOT
        directory = next((root / "verification/projects/fasterxml/jackson-core/1825").glob(
            "*/assessments/pool-link-coverage-2"))
        case = events.Java(root, directory)
        group = events.Group(None)
        case.register(group)
        conclusions = case.collect(group)
        rows = {events.identity(r["source"], r["key"]): r for r in group.rows}
        records = [dict(r, id=k) for k, r in rows.items()]
        plan, = [p for p in claim_events.claims(records, "q1") if p["planSha256"] == case.force["planSha256"]]
        claim, = plan["claims"]
        pair, = claim["pairs"]
        self.assertIn(pair["event"], conclusions)
        self.assertEqual(pair["status"], "established")
        self.assertEqual(pair["inputs"][0], claim["event"])
        self.assertEqual([rows[i]["data"]["side"] for i in pair["inputs"][1:]], ["parent", "fix"])
        for ref in pair["inputs"][1:]:
            self.assertEqual(rows[ref]["data"]["job"], pair["job"])
            self.assertEqual(rows[ref]["data"]["kind"], "finite")
        for side in claim["reviews"]:
            self.assertNotEqual(rows[side["inputs"][1]]["data"]["job"], pair["job"])
        paired, = events.job_activity(records, pair["job"])[1]
        judgment, = [j for j in paired["results"][0]["judgments"] if j["claim"] == "q1"]
        self.assertEqual((judgment["role"], judgment["inputs"]), ("pair", pair["inputs"][1:]))
        import java_readback
        pins = {a["job"]: dict(job=a["job"], receipt=a["receiptSha256"], sourceCommit=a["sourceCommit"])
                for a in case.report["attempts"]}
        rev = "c"*40
        projected = [dict(row, revision=rev, ref=events.key(rev, row))
                     for row in java_readback._project(root, case.path, pins)]
        self.assertTrue(any(j["role"] == "pair" and "side" not in j
                            for row in projected for j in row["judgments"]))
        java_readback.validate(dict(results=list(pins.values()), sources=[dict(ref=rev, status="admitted tree")],
                                    javaReadback=projected))
        published = dict(id="accepted", kind="ViewPublished", repository="local", aggregate="review/" + case.path,
                         files={"review.json": case.review_pin})
        linked = writer_events.evidence_links(records, [dict(payload=published)])
        self.assertEqual(linked["accepted"], conclusions)
        self.assertEqual(pair["receiptSha256"], events.digest((directory / pair["receipt"]).read_bytes()))
        read = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: b"{}" if p == directory / pair["receipt"] else read(p)):
            with self.assertRaises(ValueError):
                case.collect(events.Group(None))
        for change in (dict(status="open"), dict(receipt=pair["changePlan"]), dict(job="other")):
            report = json.loads(read(directory / "review.json"))
            next(c for c in report["claims"] if c["id"] == "q1")["paired"].update(change)
            with patch.object(Path, "read_bytes", lambda p: json.dumps(report).encode() if p == directory / "review.json" else read(p)):
                with self.assertRaisesRegex(ValueError, "paired review"):
                    case.collect(events.Group(None))

    def test_qualified_pairs_keep_open_predictions_distinct_from_side_outcomes(self):
        import claim_events
        from unittest.mock import patch
        for path, name, status in (("apache/avro/3726", "q4", "open"), ("junit-team/junit-framework/6281", "q1", "refuted"),
                                   ("google/guava/8919", "q1", "established")):
            folder = events.ROOT / "verification/projects" / path
            case = events.Java(events.ROOT, next(folder.glob("*-*")))
            group = events.Group(None)
            case.register(group)
            with patch("subprocess.run", side_effect=AssertionError("external command")):
                case.collect(group)
            rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
            item, = [c for plan in claim_events.claims(rows, name) for c in plan["claims"] if c["pairs"]]
            pair, = item["pairs"]
            self.assertEqual(pair["status"], status)
            if status == "open":
                self.assertEqual(pair["stoppedAt"], "parent prediction")
                self.assertNotIn("firstOperation", pair)
                self.assertEqual([s["conclusion"] for s in item["reviews"]], ["unexpected difference", "matched"])
            if path.endswith("8919"):
                stop, = [r for r in rows if r["kind"] == "EarlierExecution"]
                self.assertEqual(stop["data"]["count"], 0)
                self.assertNotIn(stop["id"], pair["inputs"])

    def test_two_retained_reviews_select_one_original_execution_before_its_revision(self):
        import claim_events
        from unittest.mock import patch
        root = events.ROOT
        folder = next(root.glob("verification/projects/junit-team/junit-framework/6261/*/assessments"))
        rows = {}
        for name in ("writer03-original-review", "writer03-checkpoint-recovery"):
            case = events.Java(root, folder / name)
            group = events.Group(None)
            with patch("subprocess.run", side_effect=AssertionError("external command")):
                case.register(group)
                case.collect(group)
            for row in group.rows:
                ident = events.identity(row["source"], row["key"])
                entry = dict(row, id=ident)
                self.assertEqual(entry, rows.setdefault(ident, entry))
            report = case.report
            report["claims"][0]["sides"]["parent"]["conclusion"] = "open"
            with self.assertRaisesRegex(ValueError, "original observations"):
                case.collect(events.Group(None), pinned_review=json.dumps(report).encode())
        original, = [r for r in rows.values() if r["kind"] == "ExecutionRecorded"]
        self.assertTrue(original["source"].endswith("/schedule-cover-1"))
        plans = claim_events.claims(rows.values(), "T6.8")
        copies = [p for p in plans if not p["case"].endswith("/schedule-cover-1")]
        self.assertEqual(len(copies), 2)
        job, = events.job_activity(rows.values(), original["data"]["job"])[1]
        result, = job["results"]
        self.assertEqual(len(result["plans"]), 1)
        self.assertEqual(len(result["judgments"]), 2 * len(result["outputs"]))
        self.assertEqual({j["case"] for j in result["judgments"]}, {p["case"] for p in copies})
        for plan in copies:
            self.assertFalse(plan["executions"])
            for side in plan["claims"][0]["reviews"]:
                retained = side["retained"]
                self.assertEqual(retained["origin"]["revision"], 1)
                self.assertEqual(retained["origin"]["planSha256"], original["data"]["planSha256"])
                self.assertIn(original["id"], rows[retained["event"]]["inputs"])
                self.assertEqual(side["conclusion"], "open")
                self.assertIn("linkToSpecial", side["blocker"])
        # A retained copy must agree with the original collector.
        target = case.directory / "runs" / original["data"]["job"] / "observations.json"
        read = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: b"{}" if p == target else read(p)):
            with self.assertRaisesRegex(ValueError, "retained copy"):
                case.collect(events.Group(None))

    def test_reused_measurements_and_withheld_questions_follow_different_receipts(self):
        import claim_events
        from unittest.mock import patch
        root = events.ROOT
        directory = next(root.glob("verification/projects/apache/commons-collections/701/*/assessments/commission05-first"))
        case = events.Java(root, directory)
        group = events.Group(None)
        with patch("subprocess.run", side_effect=AssertionError("external command")):
            case.register(group)
            case.collect(group)
        rows = {events.identity(r["source"], r["key"]): r for r in group.rows}
        plans = claim_events.claims([dict(r, id=k) for k, r in rows.items()])
        plan, = [p for p in plans if p["planSha256"] == case.force["planSha256"]]
        first, second = case.report["attempts"]
        jobs = {g["job"]: g["results"][0] for g in events.job_activity([dict(r, id=k) for k, r in rows.items()])[1]}
        self.assertNotIn("judgments", jobs[first["job"]])
        self.assertEqual(sum(j["role"] == "admission" for j in jobs[second["job"]]["judgments"]), 4)
        reused = [a for c in plan["claims"] for a in c["attempts"] if "measurement" in a]
        self.assertEqual(len(reused), 12)
        for attempt in reused:
            measurement = attempt["measurement"]
            self.assertEqual(measurement["job"], second["job"])
            self.assertEqual(measurement["measuredBy"], first["job"])
            self.assertIn(measurement["event"], rows[attempt["event"]]["inputs"])
            self.assertIn(case.jobs[first["job"]], rows[measurement["event"]]["inputs"])
        original, = jobs[first["job"]]["measurementsUsedBy"]
        consumer, = jobs[second["job"]]["measurementsFrom"]
        self.assertEqual((original["event"], consumer["event"]), (measurement["event"],) * 2)
        self.assertEqual((original["result"], consumer["result"]), (case.jobs[second["job"]], case.jobs[first["job"]]))
        for job, expected in jobs.items():
            focused, = events.job_activity([dict(r, id=k) for k, r in rows.items()], job)[1]
            self.assertEqual(focused["results"], [expected])
        changed = [dict(r, id=k, data=dict(r["data"], receiptSha256="other")) if r["kind"] == "MeasurementReused"
                   else dict(r, id=k) for k, r in rows.items()]
        with self.assertRaisesRegex(ValueError, "measurement reuse"):
            events.job_activity(changed)
        aggregate, = [c for c in plan["claims"] if c["claim"] == "Q1"]
        for side in aggregate["reviews"]:
            census = side["population"]
            self.assertIn(census["event"], side["inputs"])
            job_side, = [j for j in jobs[second["job"]]["judgments"] if j["event"] == side["event"]]
            self.assertEqual(job_side["population"], dict(event=census["event"], control="Q3",
                             controlEvent=census["controlEvent"], selectors=[s["event"] for s in census["selectors"]]))
            self.assertEqual(census["predicted"], census["observed"])
            self.assertEqual(census["observed"], side["side"] == "fix")
            self.assertEqual(census["control"], "Q3")
            self.assertEqual([(v["selector"], v["question"]) for v in census["selectors"]],
                             [("0", "Q1"), ("1", "Q2")])
            for ref in [census["controlEvent"], *(v["event"] for v in census["selectors"])]:
                self.assertIn(ref, rows[census["event"]]["inputs"])
                self.assertEqual(rows[ref]["data"]["job"], second["job"])
                self.assertEqual(rows[ref]["data"]["side"], side["side"])
        decisions = [s for c in plan["claims"] for s in c["reviews"] if "admission" in s]
        self.assertEqual(len(decisions), 4)
        for side in decisions:
            registration, blocked, decision = side["inputs"]
            self.assertEqual(side["admission"]["event"], decision)
            self.assertEqual(rows[blocked]["data"]["job"], second["job"])
            self.assertEqual(rows[blocked]["inputs"][0], registration)
            self.assertEqual(rows[decision]["inputs"], [blocked])
        for reason, change in (
            ("measurement reuse", lambda r: r["attempts"][1].pop("reusedObservations")),
            ("admission receipt", lambda r: r["claims"][-1]["sides"]["fix"].update(admissionReceipt="missing")),
            ("finite observation", lambda r: r["claims"][1]["sides"]["parent"].update(conclusion="open")),
            ("selector population", lambda r: r["finiteDomains"][0]["sides"]["fix"].update(count=0)),
            ("control cites", lambda r: r["claims"][2]["sides"]["fix"].update(
                receipt="runs/" + first["job"] + "/observations.json")),
        ):
            report = json.loads((directory / "review.json").read_bytes())
            change(report)
            with self.assertRaisesRegex(ValueError, reason):
                case.collect(events.Group(None), pinned_review=json.dumps(report).encode())

    def test_reassessment_keeps_prior_sides_fresh_check_and_later_formal_result_distinct(self):
        import claim_events
        from unittest.mock import patch
        root = events.ROOT
        base = next((root / "verification/projects/google/guava/8921").glob("*-*"))
        group = events.Group(None)
        read = Path.read_bytes
        # This fixture has the same historical bytes. Keep the unit check independent
        # of Git and require the importer to use the selected edition for review.
        def pinned(repo, commit, paths):
            self.assertEqual(repo, root)
            self.assertEqual(commit, ref["commit"])
            return {path: read(root / path) for path in paths}

        def checkout(path):
            if path == base / "review.json":
                self.fail("opened the current review instead of the selected edition")
            return read(path)

        ref = json.loads(read(base / "assessments/routing-1/plan.json"))["reuse"]
        with patch("reassessment_events.pinned", pinned), patch.object(Path, "read_bytes", checkout):
            for name in ("routing-1", "cold-start-1"):
                case = events.Java(root, base / "assessments" / name)
                case.register(group)
                conclusions = case.collect(group)
        rows = {events.identity(r["source"], r["key"]): r for r in group.rows}
        records = [dict(r, id=k) for k, r in rows.items()]
        routed, old, later = claim_events.claims(records, "bounded-chains")
        self.assertEqual([s["formalConclusion"] for s in old["claims"][0]["reviews"]], ["open", "established"])
        first, last = [p["claims"][0]["reassessments"][0] for p in (routed, later)]
        self.assertEqual(first["sides"], last["sides"])
        for side in first["sides"].values():
            path = base / "assessments/routing-1" / side["receipt"]
            self.assertEqual(events.digest(path.read_bytes()), side["receiptSha256"])
        self.assertEqual(first["reuse"], ref)
        self.assertEqual((first["verdict"], last["verdict"]), ("open", "established"))
        self.assertNotIn("replacement", first)
        self.assertEqual(last["formal"], dict(parent="established", fix="established"))
        self.assertEqual(rows[last["replacement"]]["kind"], "ColdStartReviewed")
        self.assertEqual(len(rows[last["replacement"]]["inputs"]), 2)
        self.assertNotIn("freshObservation", first)
        q1 = claim_events.claims(records, "q1")[0]["claims"][0]["reassessments"][0]
        measured = q1["freshObservation"]
        self.assertEqual(measured["status"], "matched")
        self.assertEqual(rows[measured["event"]]["kind"], "MeasurementRecorded")
        self.assertIn(measured["event"], q1["inputs"])
        jobs = {g["job"]: g["results"][0] for g in events.job_activity(records)[1]}
        self.assertIn(q1["event"], [j["event"] for j in jobs[measured["job"]]["judgments"]])
        cold, = jobs[rows[last["replacement"]]["data"]["job"]]["judgments"]
        self.assertEqual((cold["role"], cold["event"], cold["status"]), ("inspection", last["event"], "established"))
        self.assertNotIn("observed", q1["sides"]["parent"])
        published = dict(id="accepted", kind="ViewPublished", repository="local", aggregate="review/" + case.path,
                         files={"review.json": case.review_pin})
        self.assertEqual(writer_events.evidence_links(records, [dict(payload=published)])["accepted"], conclusions)
        view = events.event("writer/local", published["id"], "ViewPublished", dict(payload=published))
        edition, = writer_events.review_editions(records + [dict(view, id="view")]).values()
        self.assertEqual(edition["judgments"], conclusions)
        self.assertIn(last["event"], conclusions)
        self.assertNotIn(first["event"], conclusions)
        review = case.directory / "review.json"
        report = json.loads(read(review))
        report["bytecodeInspection"]["targetResults"]["parent"]["bounds"]["unwind"] += 1
        with patch("reassessment_events.pinned", pinned), patch.object(
                Path, "read_bytes", lambda p: json.dumps(report).encode() if p == review else checkout(p)):
            with self.assertRaisesRegex(ValueError, "cold-start target"):
                case.collect(events.Group(None))

    def test_reassessment_checks_original_edition_attempts_and_fresh_measurements(self):
        import reassessment_events
        from unittest.mock import patch
        root = events.ROOT
        base = next((root / "verification/projects/apache/kafka/24438").glob("*-*"))
        case = events.Java(root, base / "assessments/routing-1")
        case.register(events.Group(None))
        read = Path.read_bytes
        review = case.directory / "review.json"
        with patch("loop_review.pinned.LocalTree") as tree:
            with self.assertRaisesRegex(ValueError, "full prior commit"):
                reassessment_events.pinned(root, "HEAD", [])
            tree.assert_not_called()
        def selected(repo, commit, paths):
            return {p: read(repo / p) for p in paths}
        def wrong(repo, commit, paths):
            return {p: read(repo / p) + b" " if p.endswith("/review.json") else read(repo / p) for p in paths}
        with patch("reassessment_events.pinned", wrong):
            with self.assertRaisesRegex(ValueError, "selected edition"):
                case.collect(events.Group(None))
        for change in (
            lambda r: r["priorAttempts"][0].update(receiptSha256="0"*64),
            lambda r: r["claims"][0]["sides"]["fix"].update(outcome="open"),
            lambda r: r["claims"][0]["freshObservation"].update(control="missing"),
            lambda r: r["claims"][0].update(verdict="refuted"),
            lambda r: r["attempts"][0].update(receiptSha256="0"*64),
        ):
            report = json.loads(read(review))
            change(report)
            with patch("reassessment_events.pinned", selected), patch.object(
                    Path, "read_bytes", lambda p: json.dumps(report).encode() if p == review else read(p)):
                with self.assertRaisesRegex(ValueError, "prior attempts|selected Java evidence|collector receipt"):
                    case.collect(events.Group(None))

        # Re-pin a local fixture to its current review so the test needs no Git.
        # The registry cannot inherit the detector's equally valid subject.
        directory = next((root / "verification/projects/apache/tika/3543").glob("*/assessments/packaging-1"))
        plan, review, handoff = [json.loads(read(directory / n)) for n in ("plan.json", "review.json", "handoff.json")]
        prior_pin = events.digest(read(directory.parents[1] / "review.json"))
        for doc in (plan, review, handoff):
            doc["reuse"]["reviewSha256"] = prior_pin
        first, second = plan["claims"][:2]
        self.assertNotEqual(first["subjectId"], second["subjectId"])
        first["subjectId"] = second["subjectId"]
        review["claims"][0].update(events.fields(review["claims"][1], "subject evidenceClass"))
        changed = {directory / "plan.json": json.dumps(plan).encode(),
                   directory / "handoff.json": json.dumps(handoff).encode()}
        review["planSha256"] = events.digest(changed[directory / "plan.json"])
        changed[directory / "review.json"] = json.dumps(review).encode()
        with patch("reassessment_events.pinned", selected), patch.object(
                Path, "read_bytes", lambda p: changed[p] if p in changed else read(p)):
            case = events.Java(root, directory)
            group = events.Group(None)
            case.register(group)
            with self.assertRaisesRegex(ValueError, "subjects"):
                case.collect(group)

    def test_current_formal_stop_is_separate_from_the_earlier_checker_gap(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import claim_events
        folder = events.ROOT / "verification/projects/fasterxml/jackson-core/1772"
        case = events.Java(events.ROOT, next(folder.glob("*/assessments/empty-builder-registered")))
        group = events.Group(None)
        case.register(group)
        case.collect(group)
        rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        plans = claim_events.claims(rows)
        fix, = [s for p in plans for c in p["claims"] for s in c["reviews"]
                if s["side"] == "fix" and s.get("qualification")]
        self.assertEqual(fix["formalConclusion"], "open")
        self.assertEqual(fix["qualification"]["status"], "unresolved")
        # Both runs report the same gap here. Distinguish their text to check precedence.
        fix["checkerBlocker"] = "earlier native gap"
        with redirect_stdout(StringIO()) as text:
            claim_events.describe_side(fix)
        self.assertIn("outOfBoundsCheckFromIndexSize", text.getvalue())
        self.assertNotIn(fix["checkerBlocker"], text.getvalue())

    def test_only_completed_admission_and_no_inline_prompts(self):
        import durable_brief
        import queue_settings
        root = Path(__file__).resolve().parents[2]
        settings = {**queue_settings.DEFAULTS, "kind": "product", "setup": "none",
                    "prompt": "aspirational-product", "first": "private instructions for {brief}"}
        doc = durable_brief.build(brief_id="local-demo", body="private brief body",
                                  flat_settings=settings, origins={k: "entry" for k in settings}, root=root)
        text = durable_brief.render(doc)
        self.assertIn("private instructions", text)
        record = dict(action="add", name="local-demo", revision=1,
                      definitionSha256=doc["definitionSha256"], reason="private reason")
        receipt = dict(name=record["name"], definitionSha256=record["definitionSha256"],
                       admitted=True, commit="1"*40)
        group = events.Group(None)
        with self.assertRaises(ValueError):
            events.admission(group, record, text, None, {"pending": True})
        events.admission(group, record, text, None, receipt)
        self.assertEqual(len(group.rows), 1)
        self.assertEqual(group.rows[0]["data"]["commit"], receipt["commit"])
        self.assertNotIn("private", json.dumps(group.rows))

    def test_brief_receipt_recovery_respects_the_first_admission_and_its_original_citations(self):
        import os
        from unittest.mock import Mock, patch
        import durable_brief
        import intake_events
        import queue_settings
        import queue_state

        name = "local-demo"
        settings = dict(queue_settings.DEFAULTS, kind="product", setup="none", prompt="aspirational-product")
        doc = durable_brief.build(brief_id=name, body="fixture", flat_settings=settings,
                                  origins={k: "entry" for k in settings}, root=events.ROOT)
        text = durable_brief.render(doc)
        pin = doc["definitionSha256"]
        decision = dict(action="add", name=name, revision=1, definitionSha256=pin, time="2026-12-20T00:00:00Z")
        raw = queue_state.row_bytes(decision)
        path = queue_state.journal_name(1800000000000000, raw)
        receipt = dict(name=name, definitionSha256=pin, admitted=True, commit="1"*40, copy=f"briefs/accepted/{name}.md")
        files = {receipt["copy"]: text.encode(), path: raw}

        def tree(root, revision):
            t = Mock(sha=revision)
            t.regular_paths.side_effect = lambda paths: set(paths) <= files.keys()
            t.list_paths.return_value = [path]
            t.read_many.side_effect = lambda paths: {p: files[p] for p in paths}
            return t

        def restore(history, saved=receipt):
            group = events.Group(history)
            intake_events.restore(group, events.ROOT, name, saved)
            return group.flush()

        self.enterContext(patch.object(intake_events, "local_tree", tree))
        admission = events.identity("intake", pin)
        reference = events.identity("queue-journal", path)
        for first in ("record", "restore"):
            for invocation in ("", "invocation"):
                history = History(None)
                env = dict(ITL_EVENT_CLI="/fixture/itl", ITL_EVENT_INVOCATION=invocation,
                           ITL_EVENT_INPUT="", ITL_EVENT_START="")
                with (self.subTest(first=first, invocation=invocation), patch.dict(os.environ, env),
                      patch.object(intake_events.factory_launch, "destination", return_value=history)):
                    if first == "record":
                        intake_events.record(events.ROOT, receipt, [path])
                    else:
                        self.assertEqual(restore(history), [reference, admission])
                    before = json.dumps(history.rows)
                    self.assertEqual(restore(history), [])
                    # A later live observation cannot attach its invocation to a
                    # receipt that was already imported without caller evidence.
                    if invocation and first == "restore":
                        with self.assertRaises(OccurrenceConflict):
                            intake_events.record(events.ROOT, receipt, [path])
                    else:
                        intake_events.record(events.ROOT, receipt, [path])
                    self.assertEqual(restore(history), [])
                    report, = intake_events.briefs(history.rows.values())
                    refs = [reference, invocation] if first == "record" and invocation else [reference]
                    self.assertEqual(report["admission"], dict(commit=receipt["commit"], event=admission,
                                                               inputs=refs, discoveries=[]))
                    with self.assertRaises(OccurrenceConflict):
                        restore(history, dict(receipt, commit="2"*40))
                    with self.assertRaises(ValueError):
                        restore(history, dict(receipt, admitted=False))
                    self.assertEqual(json.dumps(history.rows), before)

        # The original adapter recorded the decision's time on the admission
        # itself. Preserve those bytes and the old reader's interpretation.
        old = History(None)
        group = events.Group(old)
        events.admission(group, decision, text, None, receipt)
        self.assertEqual(group.flush(), [admission])
        with self.assertRaises(OccurrenceConflict):
            restore(old)
        self.assertEqual(list(old.rows), [admission])
        self.assertEqual(old.rows[admission]["occurred"], decision["time"])
        report, = intake_events.briefs(old.rows.values())
        self.assertIsNone(report["decision"])
        self.assertEqual(report["admission"]["event"], admission)

    def test_launch_follows_the_reservation_and_keeps_controller_identity(self):
        records = []
        for seq, kind in enumerate(("ContinueRun", "LaunchAgentLeg", "AgentLegStarted", "AgentLegEnded"), 1):
            p = fact_document("repo", kind, "run/a", "reservation", {"run": "a", "leg": "2"})
            if seq == 1:
                p["command"] = "reservation"
            records.append(dict(seq=seq, kind=kind, id=p["id"], payload=p))
        group = events.Group(None)
        writer_events.snapshot(group, records, [])
        ids = [events.identity(r["source"], r["key"]) for r in group.rows]
        self.assertEqual(group.rows[1]["inputs"], ids[:1])
        self.assertEqual(group.rows[2]["inputs"], ids[:2])
        self.assertEqual(group.rows[3]["inputs"], [ids[0], ids[2]])

    def test_claude_confirmation_requires_the_selected_session_and_observed_stdout(self):
        import os
        import tempfile
        from unittest.mock import patch
        import claude_events
        import client_events

        step = "1" * 32
        private = "private instruction --session-id text --permission-mode auto"
        argv = ["claude", "-p", private, "--resume", "wanted", "--model", "model", "--effort", "high"]
        self.assertEqual(claude_events.permission_mode(argv), "unknown")
        argv.extend(["--autocompact", "450k", "--disallowedTools", "Agent", "Task",
                     "--permission-mode", "auto", "--output-format", "stream-json", "--verbose"])
        self.assertEqual(claude_events.permission_mode([*argv, "--permission-mode", "other"]), "unknown")
        self.assertEqual(claude_events.permission_mode(
            ["claude", "-p", private, "--permission-mode", "dontAsk", "--model", "model", "--effort", "high",
             "--permission-mode", "auto", "--output-format", "stream-json", "--verbose"]), "unknown")
        self.assertEqual(claude_events.permission_mode(
            ["claude", "-p", private, "--resume", "wanted", "--model", "model", "--effort", "high",
             "--autocompact", "--permission-mode", "auto", "--output-format", "stream-json", "--verbose"]), "unknown")
        with tempfile.TemporaryDirectory() as tmp:
            history = History(Path(tmp))
            path = history.root / "turn"
            marker = history.root / "invocation"
            with (patch.dict(os.environ, {"ITL_EVENT_INVOCATION": step}, clear=True),
                  patch.object(client_events.Events, "launched", return_value=(history, step)),
                  patch("signal.signal"), patch("os.execvp", side_effect=SystemExit) as execute):
                with self.assertRaises(SystemExit):
                    claude_events.launch(2, "summary", argv, marker)
                execute.assert_called_once_with("claude", argv)
                self.assertEqual(marker.read_text(), step)
                selection = os.environ["ITL_EVENT_INPUT"]
            pending, = client_events.turns(history.rows.values())
            self.assertEqual(pending["streamStatus"], "awaiting-verification")
            self.assertEqual(pending["policy"]["permissionMode"], "auto")
            self.assertEqual(pending["policy"]["journalAccess"], "unknown")
            self.assertIsNone(pending["policy"]["journalGranted"])
            import evidence_tags
            policy = history.rows[pending["policy"]["event"]]
            self.assertEqual(evidence_tags._default(policy), "claude-permission-auto")
            self.assertIsNone(evidence_tags._default(dict(policy, data=dict(policy["data"], journalGranted=True))))
            submitted, = history.append([events.event("jobs/batch", "key", "BatchSubmitted", {}, inputs=[selection])])

            def stream(session):
                return b"".join(json.dumps(r).encode() + b"\n" for r in [
                    dict(type="system", subtype="init", session_id="wanted", parent_tool_use_id="child"),
                    dict(type="system", subtype="init", session_id=session),
                    dict(type="result", subtype="error", result=private)])

            path.write_bytes(stream("wanted"))
            data = dict(basis="stdout", sha256=events.digest(path.read_bytes()), outcome="failed")
            source = client_events.STREAM
            root, = history.append([events.event(source, step, "TurnObserved", data, inputs=[step])])
            # A matching name and basis in an application payload are insufficient.
            with self.assertRaisesRegex(ValueError, "observed stdout"):
                claude_events.confirm(history, step, 0, path)
            self.assertIsNone(evidence_tags._default(history.rows[root]))
            history.rows[root]["stdout"] = step
            self.assertEqual(evidence_tags._default(history.rows[root]), "claude-stream-observed")
            path.write_bytes(stream("different"))
            with self.assertRaisesRegex(ValueError, "different bytes"):
                claude_events.confirm(history, step, 0, path)
            data["sha256"] = events.digest(path.read_bytes())
            with self.assertRaisesRegex(ValueError, "unexpected Claude session"):
                claude_events.confirm(history, step, 0, path)
            path.write_bytes(stream("wanted"))
            data["sha256"] = events.digest(path.read_bytes())
            tool = dict(tool="file_read")
            start, = history.append([events.event(source, "open", "ToolStarted", tool, inputs=[root])])
            close, = history.append([events.event(source, "close", "ToolFinished", dict(tool, status="completed"),
                                                 inputs=[root, start])])
            history.rows[start]["stdout"] = history.rows[close]["stdout"] = step
            history.append([events.event(source, "other", "ToolStarted", tool, inputs=[root])])
            before, = client_events.turns(history.rows.values())
            self.assertEqual((before["resume"], before["submissions"], before["thread"], before["tools"]),
                             ("wanted", [submitted], None, []))
            self.assertIsNone(before["supplied"])
            self.assertIsNone(before["result"])
            self.assertEqual(before["streamStatus"], "awaiting-confirmation")
            supplied, binding, result = claude_events.confirm(history, step, 0, path)
            self.assertEqual(claude_events.confirm(history, step, 0, path), [])
            after, = client_events.turns(history.rows.values())
            self.assertEqual((after["client"], after["purpose"], after["number"]), ("claude", "summary", 2))
            self.assertEqual(after["streamStatus"], "verified")
            self.assertEqual((after["supplied"], after["binding"], after["thread"]), (supplied, binding, "wanted"))
            self.assertEqual(after["result"], dict(event=result, outcome="error_during_execution", loopStatus=0))
            self.assertEqual(after["tools"], [dict(tool, start=start, finish=close, exit=None, status="completed")])
            self.assertEqual(after["promptSha256"], events.digest(private.encode()))
            self.assertNotIn(private, json.dumps(history.rows))
            # A continuation has its own outcome, but cannot duplicate
            # the invocation, the submission or the bound client result.
            data["turns"] = [dict(initLine=2, resultLine=5, outcome="completed"),
                             dict(initLine=8, resultLine=9, outcome="failed")]
            continued, = client_events.turns(history.rows.values())
            self.assertEqual(continued["result"].pop("providerTurns"), data["turns"])
            self.assertEqual(continued, after)
            history.rows[root]["kind"] = "TurnImported"
            self.assertEqual(client_events.turns(history.rows.values()),
                             [dict(before, streamStatus="awaiting-verification")])
            failure, = history.append([events.event(source, step + "/stdout", "ToolCaptureFailed", {}, inputs=[step])])
            self.assertEqual(client_events.turns(history.rows.values())[0]["streamStatus"], "awaiting-verification")
            history.rows[failure]["stdout"] = step
            failed, = client_events.turns(history.rows.values())
            self.assertEqual((failed["streamStatus"], failed["captureFailure"]), ("capture-failed", failure))
            self.assertFalse(failed["tools"])

    def test_foreign_launch_keeps_only_the_observed_local_inputs(self):
        import os
        from unittest.mock import patch
        import factory_launch
        from itl_events import LaunchUnavailable

        stored = History(events.ROOT)
        decision, = stored.append([events.event("local", "decision", "Reviewed", {})])
        subject = events.event("local", "confirm", "Confirmed", {}, inputs=[decision])
        bound = History(events.ROOT)
        bound.executable = stored.executable = "/unused"
        env = dict(ITL_EVENT_INVOCATION="step", ITL_EVENT_INPUT="context", ITL_EVENT_START="pin")
        with patch.dict(os.environ, env, clear=True), patch.object(events.Events, "launched", return_value=(bound, "step")), \
                patch("sys.stderr.write") as warning, patch.object(bound, "append", side_effect=LaunchUnavailable) as guarded:
            receipt, gap = factory_launch.observe(stored, [subject], invocation="step")
            self.assertEqual(guarded.call_args.args[0][0]["inputs"], [decision, "step", "context"])
            self.assertEqual(stored.rows[receipt]["inputs"], [decision])
            self.assertEqual(stored.rows[gap]["inputs"], [receipt])
            self.assertEqual(stored.rows[gap]["kind"], "LaunchUnconfirmed")
            self.assertIn("without attribution", str(warning.call_args_list))
            self.assertEqual(factory_launch.observe(stored, [subject], invocation="step"), [])
            guarded.side_effect = ValueError("unconfirmed write")
            with self.assertRaisesRegex(ValueError, "unconfirmed write"):
                factory_launch.observe(stored, [dict(subject, key="new")], invocation="step")
            self.assertEqual(len(stored.rows), 3)

    def test_turn_without_a_local_wrapper_still_owns_its_selection(self):
        import os
        from unittest.mock import patch
        import client_events
        import claim_events
        from itl_events import LaunchUnavailable

        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        journal = History(events.ROOT)
        launch = History(events.ROOT)
        launch.executable = "/unused"
        env = dict(ITL_EVENT_CLI="/unused", ITL_EVENT_INVOCATION="foreign", ITL_EVENT_INPUT="elsewhere",
                   ITL_EVENT_START="start")
        given = dict(model="model", effort="high", resumed=None, prompt={"sha256": "a"*64}, started="now")
        with patch.object(launch, "append", side_effect=LaunchUnavailable), \
                patch.object(client_events, "Events") as client, patch("sys.stderr.write"):
            client.launched.return_value = launch, "foreign"
            client.return_value = journal
            recorder = client_events.Recording(env, events.ROOT, "session", 1, given)
            self.assertEqual(env, dict(ITL_EVENT_CLI="/unused", ITL_EVENT_INPUT=recorder.selection))
            recorder.supplied()
            recorder.binding("thread")
            recorder.finished(0, "success")
        with patch.dict(os.environ, env, clear=True), patch.object(claim_events, "Events", return_value=journal):
            args = events.ROOT, case.directory, case.force["planSha256"], "PlanChecked"
            claim_events.record(*args)
            self.assertEqual(claim_events.record(*args), [])
        rows = list(journal.rows.values())
        turn, = events.job_activity(rows)[0]
        self.assertIsNone(turn["invocation"])
        self.assertEqual((turn["launch"], turn["inputs"], turn["thread"]), ("unconfirmed", [], "thread"))
        action, = claim_events.claims(rows)[0]["actions"]
        self.assertEqual(turn["planActions"][0]["event"], action["event"])
        self.assertEqual(action["selection"], recorder.selection)
        self.assertIsNone(action["invocation"])
        self.assertNotIn("elsewhere", json.dumps(rows))
        self.assertNotIn("foreign", json.dumps(rows))
        for update in (dict(inputs=["step"]), dict(source=client_events.CLAUDE), dict(key="other/selection"),
                       dict(data=dict(rows[0]["data"], legBinding="other"))):
            with self.assertRaises(ValueError):
                client_events.turns([dict(rows[0], **update)])

    def test_controller_receipts_and_client_results_have_separate_owners(self):
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        import client_events
        import run_events
        from writer_ledger import Ledger

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            history = History(root)
            authority = SimpleNamespace(directory=root, baseline=lambda: {"repository": "r"})
            brief = dict(briefId="case", revision=2, definitionSha256="pin", digest="copy", prompt="private")
            state = dict(folder=str(root), memberGeneration=3, session="same",
                         queue=dict(phase="domain", entry="case", definitionSha256="pin"))
            run = SimpleNamespace(name="work", read=lambda: state)
            admitted, = history.append([events.event("intake", "pin", "BriefAdmitted",
                dict(brief="case", revision=2, definitionSha256="pin", name="case"))])
            dependency = None
            turns = []
            for command in ("one", "two", "pending"):
                state["launchIntent"] = command
                payload = dict(run="work", leg="retry", phase="domain", parent="base", entry="case",
                               memberGeneration=3, dependency=dependency, brief=brief, envelope="private")
                reservation = dict(run="work", leg="retry", parent="base", reservation=command)
                with Ledger(root / "events.sqlite") as ledger:
                    ledger.issue("r", command, "ContinueRun", "run/work", payload, ["launch"])
                    ledger.fact("r", "LaunchAgentLeg", "run/work", command, reservation)
                    if command == "pending":
                        with self.assertRaisesRegex(ValueError, "launch receipts"):
                            run_events.record(authority, run, command, history)
                        break
                    ledger.fact("r", "AgentLegStarted", "run/work", command, dict(reservation, pid=47111))
                state["queue"]["briefRevision"] = 1
                with self.assertRaisesRegex(ValueError, "selection changed"):
                    run_events.record(authority, run, command, history)
                state["queue"]["briefRevision"] = 2
                binding = run_events.record(authority, run, command, history)
                self.assertEqual(binding, run_events.record(authority, run, command, history))
                turns.append(dict(run="work", phase="domain", session="same", selection=command,
                                  inputs=[binding], legBinding=binding, result=dict(outcome="success")))
                with Ledger(root / "events.sqlite") as ledger:
                    dependency = ledger.fact("r", "AgentLegEnded", "run/work", command,
                        dict(run="work", leg="retry", status=1, outcome="failed"))["id"]
                run_events.record(authority, run, command, history, ended=True)
            with patch.object(client_events.Events, "launched", return_value=(history, "step")):
                given = dict(prompt=dict(sha256="pin"), model="model", effort="high", resumed=None)
                with self.assertRaisesRegex(ValueError, "exit already observed"):
                    client_events.Recording({"ITL_EVENT_LEG": binding}, root, "same", 3, given)
            with Ledger(root / "events.sqlite") as ledger:
                records, deliveries = ledger.scan_events(), ledger.status()
            for expected in (3, 0):
                group = events.Group(history)
                writer_events.snapshot(group, records, deliveries)
                self.assertEqual(len(group.flush()), expected)
            rows = list(history.rows.values())
            self.assertNotIn("private", json.dumps(rows))
            self.assertNotIn('"pid"', json.dumps(rows))
            labels = dict(run="work", phase="domain", session="same", selection="unlinked")
            first, second, pending = run_events.legs(rows, [*turns, labels])
            self.assertEqual([t["selection"] for t in first["turns"]], ["one"])
            self.assertEqual([t["selection"] for t in second["turns"]], ["two"])
            self.assertEqual(first["admission"], admitted)
            self.assertEqual(first["end"]["outcome"], "failed")
            self.assertEqual(first["turns"][0]["result"]["outcome"], "success")
            self.assertEqual(second["predecessor"], first["end"]["event"])
            self.assertTrue(pending["reservation"])
            self.assertIsNone(pending["start"])
            self.assertIsNone(pending["session"])
            with self.assertRaisesRegex(ValueError, "different controller"):
                run_events.legs(rows, [dict(turns[0], inputs=[second["binding"]])])
            with self.assertRaisesRegex(ValueError, "different controller"):
                run_events.legs(rows, [dict(turns[0], session="other")])
            rows[0]["data"]["revision"] = 1
            with self.assertRaisesRegex(ValueError, "unexpected input"):
                run_events.legs(rows, turns)
            # The broken admission was checked after the session and launch.
            # No part of that binding may leak onto the leg in a partial report.
            gaps = []
            partial = run_events.legs(rows, [], on_gap=gaps.append)
            self.assertEqual([leg["end"] for leg in partial], [first["end"], second["end"], None])
            self.assertTrue(all(leg["session"] is None and leg["binding"] is None for leg in partial))
            self.assertEqual([row["id"] for row in gaps], [first["binding"], second["binding"]])

    def test_brief_and_controller_gaps_preserve_independent_history(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import intake_events
        import run_events

        group = events.Group(None)
        selected = dict(run="run", leg="leg")
        group.add("writer/local", run_events.position("local", "run", "one", "ContinueRun"), "ContinueRun",
                  dict(payload=dict(repository="local", aggregate="run/run", command="one", generation=1,
                                    payload=selected)))
        group.add("intake", "legacy", "BriefAdmitted", dict(name="saved", revision=1, commit="1"*40))
        controller = [
            group.add("writer/local", "bad", "LaunchAgentLeg", dict(detail="private")),
            group.add("writer/local", "missing", "ContinueRun", dict(payload=None)),
            group.add("writer-run/local", "broken", "AgentLegBound", {}),
        ]
        controller.append(group.add("agent-client/codex", "selection", "ContextSelected",
                                    dict(attempt="one", invocation="step", session="work", run="run",
                                         legBinding=controller[-1]), "step", controller[-1]))
        intake = [
            group.add("intake", "incomplete", "BriefAdmitted", dict(name="private", revision=1)),
            group.add("queue-journal", "bad", "BriefDecisionRecorded",
                      dict(name="private", revision=1, action="add", definitionSha256="pin", settings={})),
        ]
        intake.append(group.add("intake", "pin", "BriefAdmitted",
                                dict(name="private", revision=1, definitionSha256="pin", commit="a"*40), intake[-1]))
        rows = [dict(row, id=events.identity(row["source"], row["key"])) for row in group.rows]
        with self.assertRaises(KeyError):
            intake_events.briefs(rows)
        with self.assertRaises(KeyError):
            run_events.legs(rows, [])
        for action, gaps in (("legs", controller), ("briefs", intake)):
            for args in ([], ["--json"]):
                def read(observations):
                    with patch("sys.argv", ["factory_events.py", action, *args]), \
                            patch.object(events.Events, "read", return_value=observations), \
                            redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                        events.main()
                    return out.getvalue(), err.getvalue()

                expected, _ = read(rows[:2])
                result, warnings = read(rows)
                self.assertEqual(result, expected)
                self.assertNotIn("private", warnings)
                self.assertEqual(warnings.splitlines(), [
                    f"ITL history gap · skipped {r['id']} {r['source']} {r['kind']}" for r in rows if r["id"] in gaps])

    def test_pending_receipt_keeps_a_registered_side_open_without_an_execution(self):
        import claim_events
        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        pending = [dict(job=job, state="waiting", blocker="waiting for input") for job in ("a", "b")]
        sides = {side: dict(conclusion="open", kind="open", blocker=reason)
                 for side, reason in (("parent", "waiting for input"), ("fix", "declared scope"))}
        for attempts in (pending[:1], pending, pending[::-1]):
            waiting = dict(url=case.pair["url"], revisions=case.plan["revisions"],
                           attempts=attempts, claims=[dict(id="bytes", sides=sides)])
            history = History(None)
            group = claim_events.JavaGroup(history)
            case.register(group)
            case.collect(group, pinned_review=json.dumps(waiting).encode())
            gaps = [r for r in group.rows if r["kind"] == "AttemptPending"]
            self.assertEqual([r["data"]["job"] for r in gaps], [a["job"] for a in attempts])
            registered = case.claims[case.force["planSha256"], "bytes"]
            for row in group.rows[-2:]:
                self.assertEqual(row["kind"], "ClaimReviewed")
                self.assertEqual(row["inputs"], [registered])
                self.assertEqual(row["data"]["blocker"], sides[row["data"]["side"]]["blocker"])

            # The previous importer added exactly the last pending job. No
            # other attempt is interchangeable, even with the same reason.
            proposal = list(group.rows)
            refs = [events.identity(r["source"], r["key"]) for r in gaps]
            for ref in refs:
                history.rows.clear()
                history.append([dict(r, inputs=[registered, ref]) if r["kind"] == "ClaimReviewed" else r
                                for r in group.rows])
                if ref != refs[-1]:
                    with self.assertRaises(OccurrenceConflict):
                        group.flush()
                else:
                    self.assertEqual(group.flush(), [])

            # A later schema cannot supply or displace a v1 citation.
            future = events.event(case.source, events.key(case.review_pin, "future"),
                                  "ExecutionUnavailable", dict(job="future"), version=2)
            proposal.insert(-2, future)
            future_id = events.identity(case.source, future["key"])
            history.append([future])
            group.rows.extend(proposal)
            self.assertEqual(group.flush(), [])
            for batch in (proposal, [r for r in proposal if r not in gaps]):
                history.rows.clear()
                history.append([dict(r, inputs=[registered, future_id]) if r["kind"] == "ClaimReviewed" else r
                                for r in batch])
                group.rows = list(batch)
                with self.assertRaises(OccurrenceConflict):
                    group.flush()

    def test_open_guava_sides_keep_their_reason_without_inheriting_an_unavailable_job(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import claim_events
        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/google/guava/8921/*-*")))
        history = History(None)
        group = claim_events.JavaGroup(history)
        case.register(group)
        case.collect(group)
        current = list(group.rows)
        gap, = [r for r in current if r["kind"] == "ExecutionUnavailable"]
        self.assertTrue(gap["data"]["job"].endswith("0aba2d51"))
        unavailable = events.identity(gap["source"], gap["key"])
        registered = case.claims[case.force["planSha256"], "general"]
        sides = [r for r in current if r["kind"] == "ClaimReviewed" and r["data"]["claim"] == "general"]
        self.assertEqual({r["data"]["side"] for r in sides}, {"parent", "fix"})
        for row in sides:
            self.assertEqual(row["inputs"], [registered])
            self.assertEqual(row["data"]["conclusion"], "open")
            self.assertIn("do not exhaust", row["data"]["blocker"])
        group.flush()
        group.rows.extend(current)
        self.assertEqual(group.flush(), [])
        jobs = events.job_activity(history.rows.values())[1]
        self.assertTrue(any(result.get("judgments") for job in jobs for result in job["results"]))
        self.assertFalse(any(j["claim"] == "general" for job in jobs for r in job["results"]
                             for j in r.get("judgments", [])))

        # Reopen the old cut and retry against it. Raw inputs remain
        # inspectable. The projection marks the old citation explicitly.
        history.rows.clear()
        history.append([dict(r, inputs=[registered, unavailable]) if r in sides else r for r in current])
        original = json.dumps(history.rows)
        group.rows.extend(current)
        self.assertEqual(group.flush(), [])
        plan, = [p for p in claim_events.claims(history.rows.values(), "general")
                 if p["planSha256"] == case.force["planSha256"]]
        reviews = plan["claims"][0]["reviews"]
        self.assertEqual(len(reviews), 2)
        for side in reviews:
            self.assertEqual(side["inputs"], [registered])
            self.assertEqual(side["unconfirmedAttempt"], unavailable)
        self.assertEqual(events.job_activity(history.rows.values())[1], jobs)
        with patch("sys.argv", ["factory_events.py", "claims", "general", "--offline", "copy", "--at", "cut"]), \
                patch.object(events.Events, "read", return_value=list(history.rows.values())) as read, \
                redirect_stdout(StringIO()) as out:
            events.main()
        read.assert_called_once_with(offline=Path("copy"), at="cut", focus=None)
        self.assertEqual(out.getvalue().count("unconfirmed attempt link " + unavailable), 2)
        self.assertEqual(json.dumps(history.rows), original)
        for row, change in ((gap, dict(receiptSha256="changed")), (sides[0], dict(blocker="changed")),
                            (sides[1], dict(claim="other")), (sides[1], dict(receipt="wrong"))):
            group.rows = [dict(r, data=dict(r["data"], **change)) if r is row else r for r in current]
            with self.assertRaises(OccurrenceConflict):
                group.flush()
        self.assertEqual(json.dumps(history.rows), original)

    def test_plan_actions_are_scoped_to_the_checking_attempt_and_its_revision(self):
        from unittest.mock import patch
        import claim_events
        import client_events
        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        journal = History(events.ROOT)
        group = events.Group(journal)
        case.register(group)
        pin = case.force["planSha256"]

        def select(attempt, invocation):
            return group.add(client_events.SOURCE, attempt, "ContextSelected",
                             dict(session="same", invocation=invocation, attempt=attempt), invocation)

        first, second, other = select("first", "one"), select("second", "one"), select("third", "two")
        # Prior to per-attempt keys the wrapper had room for just one action.
        old = group.add(case.source, events.key("PlanChecked", "one", case.registration), "PlanChecked",
                        dict(invocation="one", planSha256=pin), case.registration, "one", first)
        group.flush()
        def check(context):
            with patch.dict("os.environ", ITL_EVENT_CLI="/unused", ITL_EVENT_INVOCATION="one", ITL_EVENT_INPUT=context), \
                    patch.object(claim_events, "Events", return_value=journal):
                return claim_events.record(events.ROOT, case.directory, pin, "PlanChecked")

        self.assertEqual(check(first), [])
        new, = check(second)
        self.assertEqual(check(second), [])
        self.assertEqual(check(first), [])
        self.assertEqual(len(check(other)), 1)  # explicit input from a different invocation
        self.assertEqual(len(check("")), 1)     # wrapper alone
        self.assertEqual(check(""), [])
        rows = list(journal.rows.values())
        a, b, c = events.job_activity(rows)[0]
        self.assertEqual([x["event"] for t in (a, b) for x in t["planActions"]], [old, new])
        self.assertNotIn("planActions", c)
        self.assertFalse(a["planActions"][0]["executions"])
        self.assertEqual([r.get("selection") for r in claim_events.claims(rows)[0]["actions"]],
                         [first, second, None, None])
        case.collect(group)
        group.flush()
        rows = list(journal.rows.values())
        a, b, c = events.job_activity(rows)[0]
        self.assertEqual(a["jobs"], [])
        action, = a["planActions"]
        self.assertEqual(action["claims"], b["planActions"][0]["claims"])
        self.assertEqual([j["status"] for j in action["claims"][0]["judgments"]], ["refuted", "established"])
        self.assertEqual([r["job"] for r in action["executions"]], list(case.jobs))
        for change in (dict(data=dict(invocation="one", planSha256="another")),
                       dict(inputs=[case.registration, "one", first])):
            with self.assertRaisesRegex(ValueError, "plan action"):
                events.job_activity([dict(row, **change) if row["id"] == new else row for row in rows])

    def test_focused_turn_and_leg_read_only_their_cases_registrations(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import client_events
        import run_events

        history = History(None)
        group = events.Group(history)
        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        case.register(group)
        selected = dict(run="work", leg="one")
        request = group.add("writer/r", run_events.position("r", "work", "c", "ContinueRun"), "ContinueRun",
                            dict(payload=dict(repository="r", aggregate="run/work", command="c",
                                              generation=1, payload=selected)))
        receipt = dict(selected, repository="r", aggregate="run/work", cause="c", reservation="c", parent="base")
        launch = group.add("writer/r", run_events.position("r", "work", "c", "LaunchAgentLeg"),
                           "LaunchAgentLeg", dict(payload=receipt), request)
        start = group.add("writer/r", run_events.position("r", "work", "c", "AgentLegStarted"),
                          "AgentLegStarted", dict(payload=receipt), request, launch)
        binding = group.add("writer-run/r", "c", "AgentLegBound",
                            dict(selected, repository="r", command="c", session="test", parent="base",
                                 brief={}, memberGeneration=1), start)
        selection = group.add(client_events.SOURCE, "turn", "ContextSelected",
                              dict(session="test", invocation="step", attempt="a", run="work", legBinding=binding),
                              "step", binding)
        action = group.add(case.source, events.key("PlanChecked", "step", case.registration), "PlanChecked",
                           dict(invocation="step", planSha256=case.force["planSha256"]), case.registration, "step", selection)
        job = "job"
        group.add("collector/job", "pin", "JobCollected", dict(
            job=job, receiptSha256="pin", status="passed", attempt=dict(id="checked"), sourceCommit="base",
            spec="original", batch=None, needs=[], supersedes=None, startedAt="then"))
        group.flush()
        rows = list(history.rows.values())
        foreign = dict(history.rows[case.registration], source="java/other", key="other", data=dict(case="other"),
                       id=events.identity("java/other", "other"))
        damaged = [dict(r, data=dict(case=case.path)) if r["id"] == case.registration else r for r in rows]

        # A turn naming the run without its binding cannot supply a plan
        # to this leg, even if the invocation also matches.
        history.append([foreign])
        outsider = group.add(client_events.SOURCE, "other-turn", "ContextSelected",
                             dict(session="other", invocation="step", attempt="b", run="work"), "step")
        group.add("java/other", events.key("PlanChecked", "step", foreign["id"]), "PlanChecked",
                  dict(invocation="step", planSha256="different"), foreign["id"], "step", outsider)
        additions = list(group.rows)
        group.flush()
        self.assertEqual(history.append(additions), [])
        with self.assertRaises(OccurrenceConflict):
            history.append([dict(additions[-1], inputs=[foreign["id"], "step", selection])])
        unrelated = list(history.rows.values())
        execution = dict(foreign, kind="ExecutionRecorded", data=dict(planSha256=[]))

        def read(observations, command, *names):
            with patch("sys.argv", ["factory_events.py", command, *names, "--json"]), \
                    patch.object(events.Events, "read", return_value=observations), \
                    redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                events.main()
            self.assertEqual(err.getvalue(), "")
            return json.loads(out.getvalue())

        for command, name in (("turns", "test"), ("legs", "work"), ("jobs", job)):
            expected = read(rows, command, name)
            with self.assertRaises(SystemExit):
                read(damaged, command, name)
            with self.assertRaises(SystemExit):
                read(rows + [dict(foreign, source=case.source, id=events.identity(case.source, "other"),
                                  data=dict(case=case.path))], command, name)
            if command == "jobs":
                # The job reader still validates registrations across cases.
                for broken in (foreign, execution):
                    with self.assertRaises(SystemExit):
                        read(rows + [broken], command, name)
            else:
                turn, = expected if command == "turns" else expected[0]["turns"]
                self.assertEqual(turn["planActions"][0]["event"], action)
                self.assertEqual(read(rows + [foreign], command, name), expected)
                self.assertEqual(read(unrelated, command, name), expected)
                self.assertEqual(read(rows + [execution], command, name), expected)
                with self.assertRaises(SystemExit):
                    read(unrelated, command)
                with self.assertRaises(SystemExit):
                    read(rows + [dict(execution, source=case.source, id=events.identity(case.source, "other"))],
                         command, name)
        with self.assertRaises((KeyError, ValueError)):
            events.job_activity(rows + [foreign])

    def test_legacy_result_conflicts_withhold_the_binding_and_dependent_captures_in_both_orders(self):
        import client_events

        history = History(None)
        group = events.Group(history)
        context = dict(invocation="step", session="work", promptSha256="pin")
        supplied = group.add("agent", "prompt", "ContextSupplied", context, "step")
        answers = [group.add("agent-client", thread, "ClientAttempt",
                             dict(context, attempts=n, thread=thread, resumed=bool(n), outcome={"exit": n}), supplied)
                   for n, thread in enumerate(("first", "second", "third"))]
        detail = dict(session="work", bytes=10, lines=1, generation=1, sha256="cut", sourceEnd=10)
        cuts = [group.add("capture", str(i), "SessionCaptured", detail, ref) for i, ref in enumerate(answers)]
        recent = client_events.SOURCE
        selection = group.add(recent, "selected", "ContextSelected", dict(context, attempt="new"), "step")
        delivery = group.add(recent, "supplied", "ContextSupplied", dict(attempt="new"), selection)
        binding = group.add(recent, "bound", "ThreadBound", dict(attempt="new", thread="new"), delivery)
        result = group.add(recent, "done", "ClientAttempt", dict(attempt="new", outcome="success"), binding)
        cut = group.add("capture", "verified", "SessionCaptured", dict(detail, session="new"))
        link = group.add("capture", "link", "CaptureLinked", dict(basis="declared"), result, cut)
        group.flush()
        rows = history.rows
        modern = [rows[i] for i in (selection, delivery, binding, result, cut, link)]
        expected, = client_events.turns(modern)
        self.assertEqual(expected["captures"], [cut])
        for a, b in ((0, 1), (1, 0)):
            first = rows[answers[a]]
            before = [rows[supplied], first, dict(first), rows[cuts[a]]]
            single, = client_events.turns(before)
            self.assertEqual(single["result"]["event"], answers[a])
            self.assertEqual(single["captures"], [cuts[a]])
            # One capture is visible before the second result arrives. A later
            # capture for either result and another result cannot end the ambiguity.
            after = before + modern + [rows[answers[b]], rows[cuts[b]], rows[answers[2]], rows[cuts[2]]]
            with self.assertRaisesRegex(ValueError, "invalid client observation"):
                client_events.turns(after)
            gaps = []
            old, other = client_events.turns(iter(after), on_gap=gaps.append)
            self.assertCountEqual([row["id"] for row in gaps], answers)
            self.assertEqual(old["supplied"], supplied)
            for key in ("result", "thread", "number", "resume"):
                self.assertIsNone(old[key])
            self.assertEqual(old["captures"], [])
            self.assertEqual(other, expected)

    def test_historical_client_attempts_keep_their_types_and_reject_ambiguous_labels(self):
        import client_events
        group = events.Group(History(None))
        source = client_events.SOURCE
        context = dict(invocation="step", session="work")
        selections = [group.add(source, str(i), "ContextSelected", dict(context, attempt=a), "step")
                      for i, a in enumerate((0, "0", False, ""))]
        group.add(source, "wrong", "ContextSupplied", dict(attempt="0"), selections[0])
        delivered = [group.add(source, f"correct-{i}", "ContextSupplied", dict(attempt=a), selections[i])
                     for i, a in enumerate((0, "0"))]
        group.flush()
        gaps = []
        reports = client_events.turns(group.history.rows.values(), on_gap=gaps.append)
        self.assertEqual([(type(r["attempt"]), r["attempt"], r["supplied"]) for r in reports],
                         [(int, 0, delivered[0]), (str, "0", delivered[1])])
        self.assertEqual([r["id"] for r in gaps], selections[2:])

    def test_commit_turns_select_only_active_steps_at_the_same_journal_head(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import client_events
        journal = History(events.ROOT)
        group = events.Group(journal)
        for attempt, step in enumerate(("early", "early", "later", "withdrawn")):
            group.add(client_events.SOURCE, str(attempt), "ContextSelected",
                      dict(session="factory", invocation=step, attempt=attempt), step)
        group.add("agent", "legacy", "ContextSupplied", dict(session="factory", invocation="early"), "later")
        group.flush()
        whole = dict(id="all", scope="session", session="local", withdrawn_by=None)
        exact = dict(whole, id="one", scope="invocation", invocation="early")
        dropped = dict(exact, id="two", invocation="withdrawn", withdrawn_by="correction")
        commit = dict(commit="resolved", head="linked", assertions=[whole, dropped, exact])

        def run(*args):
            with patch("sys.argv", ["factory_events.py", "turns", "--commit", "HEAD", "--json", *args]), \
                    patch.object(events.Events, "contributions", return_value=commit) as why, \
                    patch.object(events.Events, "read", return_value=list(journal.rows.values())) as read, \
                    redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
                events.main()
                why.assert_called_once_with("HEAD", offline=None, at=None)
                read.assert_called_once_with(offline=None, at="linked", focus=None)
                return json.loads(out.getvalue())

        turns = run()
        self.assertEqual([r["attempt"] for r in turns], [0, 1])
        self.assertEqual(turns, run("factory", "--invocation", "early"))
        for turn in turns:
            self.assertEqual(turn["contribution"], dict(commit="resolved", head="linked",
                                                        assertion="one", session="local"))
        for args in (["wrong"], [""], ["--invocation", "later"], ["--invocation", "withdrawn"]):
            with self.assertRaises(SystemExit):
                run(*args)
        commit["assertions"].remove(exact)
        with self.assertRaises(SystemExit):
            run()

    def test_jobs_follow_explicit_turn_inputs_and_the_returned_rows_in_order(self):
        import client_events
        group = events.Group(None)
        def view():
            return events.job_activity([dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows])
        def select(attempt):
            return group.add(client_events.SOURCE, attempt, "ContextSelected",
                             dict(session="one", run="client", invocation="wrapper", attempt=attempt), "wrapper")
        def request(attempt, *inputs):
            return group.add("jobs/batch", attempt, "BatchSubmitted",
                             dict(run="manifest", request="same", attempt=attempt, batch="batch"), *inputs)
        def resolve(ref, job, work):
            return group.add("jobs/batch", ref + "/" + job, "JobResolved", dict(
                row=job, batch="batch", file_action="map-only", requested=dict(job="old", work="old"),
                returned=dict(job=job, work=work)), ref)
        selection = select("first")
        # The result of an earlier execution arrives before a subsequent reuse.
        receipt = group.add("collector/b", "pin", "JobCollected", dict(
            job="b", receiptSha256="pin", status="passed", attempt=dict(id="checked"), sourceCommit="base",
            spec="original", batch=dict(id="batch", row="b", work="match"), needs=[], supersedes=None,
            startedAt="then"))
        early = request("a", "wrapper", selection)
        resolve(early, "a", "other")
        resolve(early, "b", "match")
        first, = view()[0]
        self.assertIsNone(first["supplied"])
        self.assertEqual([j["job"] for j in first["jobs"]], ["a", "b"])
        self.assertEqual(first["jobs"][1]["results"], [
            dict(event=receipt, status="passed", attempt=dict(id="checked"))])
        supplied = group.add(client_events.SOURCE, "argv", "ContextSupplied", dict(attempt="first"), selection)
        again = request("b", selection, supplied)
        resolve(again, "b", "changed")
        select("second")  # same wrapper and session
        resolve(request("c", "wrapper"), "b", "match")
        (first, second), (b, a) = view()
        self.assertEqual(first["submissions"], [early, again])
        self.assertEqual([j["submission"] for j in first["jobs"]], [early, early, again])
        self.assertEqual(first["jobs"][-1]["results"], [])
        self.assertEqual(second["jobs"], [])
        self.assertEqual(a["requests"][0]["run"], "manifest")
        self.assertEqual(a["requests"][0]["turns"][0]["run"], "client")
        self.assertEqual([len(r["turns"]) for r in b["requests"]], [1, 1, 0])
        self.assertEqual([r["results"] for r in b["requests"]], [[receipt], [], [receipt]])

    def test_unreadable_client_and_request_rows_are_named_gaps_in_all_three_views(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import client_events

        group = events.Group(None)
        client = client_events.SOURCE
        select = group.add(client, "selection", "ContextSelected",
                           dict(invocation="step", session="work", attempt=0, planActions=["untrusted"]), "step")
        supplied = group.add(client, "supplied", "ContextSupplied", dict(attempt=0), select)
        tool = dict(attempt=0, tool="file_change")
        start = group.add(client, "start", "ToolStarted", tool, supplied)
        broken = group.add("jobs/direct", "broken", "JobSubmitted",
                           dict(job="one", work="id", attempt="a", request="r", resultInputs=[{}]), select)
        bad = [
            group.add(client, "wrong", "ToolFinished", dict(tool, status=["private"]), supplied, start),
            group.add(client_events.AGY, "short", "ToolStarted", {}, supplied),
            group.add(client_events.CLAUDE, "broken", "ContextSelected", dict(attempt="a"), "step"),
            group.add("jobs/direct", "request", "JobSubmitted", {}, select),
            group.add("jobs/direct", "no-job", "JobResolved", dict(returned=dict(work="private"))),
            broken,
            group.add("jobs/direct", "result", "JobResolved",
                      dict(file_action="write", returned=dict(job="one", work="id")), broken),
            group.add("capture", "broken", "SessionCaptured", dict(session="work")),
            group.add("agent", "empty", "ContextSupplied", {}, "step"),
            group.add("agent-client", "empty", "ClientAttempt", {}, supplied),
        ]
        end = group.add(client, "end", "ToolFinished", dict(tool, status="completed"), supplied, start)
        request = group.add("jobs/batch", "one", "BatchSubmitted", dict(request="logical", attempt="one", batch="b"), select)
        result = dict(row="r", batch="b", file_action="reuse", returned=dict(job="one", work="id"))
        for key, change in (("batch", dict(batch="other")), ("row", dict(row={})),
                            ("requested", dict(requested={"work": "private"})), ("pins", dict(resultInputs=[{}]))):
            bad.append(group.add("jobs/batch", key, "JobResolved", dict(result, **change), request))
        resolved = group.add("jobs/batch", "ok", "JobResolved", result, request)
        group.add(client, "exit", "ClientAttempt", dict(attempt=0, outcome="success"), supplied)
        group.add(client, "future", "ContextSelected", {}, "step")
        group.rows[-1]["version"] = 2
        rows = [dict(r, id=events.identity(r["source"], r["key"]), offset=i) for i, r in enumerate(group.rows)]
        clean = [r for r in rows if r["id"] not in bad]
        with self.assertRaises(ValueError):
            events.job_activity(rows)
        expected = events.job_activity(clean)
        gaps = []
        actual = events.job_activity(rows, on_gap=gaps.append)
        self.assertEqual(actual, expected)
        self.assertCountEqual([r["id"] for r in gaps], bad)
        turn, = actual[0]
        self.assertEqual(turn["submissions"], [request])
        self.assertEqual(turn["jobs"][0]["event"], resolved)
        self.assertEqual([(t["start"], t["finish"]) for t in turn["tools"]], [(start, end)])
        self.assertEqual(turn["result"]["outcome"], "success")

        def read(action, *options):
            with patch("sys.argv", ["factory_events.py", action, *options]), \
                    patch.object(events.Events, "read", return_value=rows), \
                    redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
                events.main()
            self.assertNotIn("private", out.getvalue() + err.getvalue())
            self.assertNotIn("untrusted", out.getvalue())
            if action != "show":
                self.assertEqual(len(err.getvalue().splitlines()), len(bad))
                for row in gaps:
                    self.assertIn(" ".join(row[k] for k in ("id", "source", "kind")), err.getvalue())
            return out.getvalue()

        for action, data in zip(("turns", "jobs", "legs"), (*expected, [])):
            self.assertEqual(json.loads(read(action, "--json")), data)
            self.assertTrue(read(action))
        overview = read("show")
        for ref in bad:
            self.assertIn(ref, overview)

    def test_collector_matches_returned_work_even_when_a_request_arrives_later(self):
        import job_events
        import batch
        from unittest.mock import patch
        import tempfile
        from types import SimpleNamespace

        class Journal(History):
            def __init__(self):
                super().__init__(None)

            def read(self):
                return list(self.rows.values())

            def view(self, job):
                group, = job_events.progress(self.rows.values(), job)
                return group

        history = Journal()
        spec = dict(id="used", steps=[dict(run="private command")],
                    batch=dict(id="comparison", row="one"))
        work_pin = spec["batch"]["work"] = batch.work_identity(spec)
        receipt = dict(id="used", job=dict(spec=spec, sha256=job_events.spec_digest(spec)),
                       timing=dict(queue=dict(admittedAt="t1")), startedAt="t2", finishedAt="t3",
                       collected=dict(at="t4"), status="passed", attention=["private note"],
                       attempt=dict(id="execution", number=2, previous="earlier"), sourceCommit="a"*40)
        report = dict(collected=[dict(id="used")], uncommitted=[dict(id="used")], already=[])
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", ITL_EVENT_INPUT="", ITL_EVENT_INVOCATION=""), \
                patch.object(job_events, "destination", return_value=history):
            layout = SimpleNamespace(find_result=lambda root, job: root)
            raw = json.dumps(receipt).encode()
            (Path(folder) / "result.json").write_bytes(raw)
            job_events.append_collection(history, list(job_events.collection(Path(folder), report, layout)))
            self.assertFalse(history.view("used")["requests"])
            job_events.append_collection(history, list(job_events.collection(Path(folder), report, layout)))
            self.assertEqual(len(history.rows), 3)
            job_events.direct(Path(folder), spec, "reuse", work_pin)
            job_events.direct(Path(folder), dict(spec, needs=["other"]), "resubmit", "other")
        with self.assertRaises(ValueError):
            list(job_events.receipt_events("different", raw))
        with self.assertRaises(ValueError):
            list(job_events.receipt_events("used", raw.replace(b"private command", b"other command")))
        for token, work in (("a", work_pin), ("b", "unrelated")):
            history.append([
                events.event("jobs/batch", token, "BatchSubmitted", dict(request="logical", attempt=token, batch="comparison")),
                events.event("jobs/batch", token+"/one", "JobResolved",
                    dict(batch="comparison", row="one", requested=dict(job="original", work="first"),
                         returned=dict(job="used", work=work), file_action="map-only"),
                    inputs=[events.identity("jobs/batch", token)])])
        group = history.view("used")
        result, = group["results"]
        self.assertEqual([result[k] for k in ("admittedAt", "startedAt", "finishedAt", "collectedAt")],
                         ["t1", "t2", "t3", "t4"])
        self.assertEqual(result["attempt"]["previous"], "earlier")
        self.assertNotIn("private", json.dumps(history.rows))
        matched = [result["event"]]
        self.assertEqual([r["results"] for r in group["requests"]], [matched, [], matched, []])
        self.assertEqual(group["requests"][2]["requested"]["job"], "original")
        # The earliest demo supplied resolution IDs directly on admission.
        legacy = Journal()
        legacy.append([row for row in history.read() if row["source"] == "jobs/batch"])
        admission, finished, stored = job_events.receipt_events("used", raw)
        original = dict(admission, inputs=[group["requests"][2]["event"]])
        legacy.append([original, finished])
        before = legacy.read()
        self.assertEqual(len(job_events.append_collection(legacy, [admission, finished, stored])), 1)
        self.assertEqual(legacy.read()[:len(before)], before)
        self.assertEqual(job_events.append_collection(legacy, [admission, finished, stored]), [])
        with self.assertRaises(OccurrenceConflict):
            job_events.append_collection(legacy, [dict(admission, occurred="different")])
        # A citation of a resolution for a different job cannot be carried over.
        legacy.rows[original["inputs"][0]]["data"]["returned"]["job"] = "other"
        with self.assertRaises(OccurrenceConflict):
            job_events.append_collection(legacy, [admission])

    def test_reimport_preserves_old_claim_and_collector_inputs_together(self):
        from unittest.mock import patch
        import claim_events
        case = events.Java(events.ROOT, next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        history = History(None)
        group = claim_events.JavaGroup(history)
        case.register(group)
        case.collect(group)
        job, = case.jobs
        old = events.Group(history)
        resolved = old.add("jobs/direct", "request", "JobResolved", dict(returned=dict(job=job)))
        setup = next(r for r in group.rows if r["kind"] == "SetupAvailable")
        handoff = old.add(case.source, setup["key"], setup["kind"], setup["data"])
        for r in group.rows:
            if r["kind"] == "ClaimRegistered":
                old.rows.append(dict(r, inputs=[handoff]))
            elif r["kind"] == "JobCollected":
                old.rows.append(dict(r, inputs=[resolved]))
            elif r["kind"] == "CheckerExecuted":
                old.rows.append(dict(r, inputs=r["inputs"][:2]))
        before = old.flush()
        original = list(group.rows)
        with patch.object(history, "lookup", wraps=history.lookup) as lookup:
            added = group.flush()
            self.assertEqual({ref for call in lookup.call_args_list for ref in call.args[0]},
                             set(before) | {events.identity(r["source"], r["key"]) for r in original
                                            if r["kind"] == "ClaimReviewed"})
            self.assertEqual(len(added), len(original) + 1 - len(before))
            self.assertEqual(group.rows, [])
            group.rows.extend(original)
            self.assertEqual(group.flush(), [])
            self.assertEqual(list(history.rows), before + added)
            self.assertEqual(history.rows[case.jobs[job]]["inputs"], [resolved])

        # A changed result is never an input migration. Preserve the caller's
        # proposed inputs even when the old registration also needs adjustment.
        row = next(r for r in original if r["kind"] == "JobCollected")
        group.rows = [original[0], dict(row, occurred="changed")]
        proposal = json.dumps(group.rows)
        with self.assertRaises(OccurrenceConflict):
            group.flush()
        self.assertEqual(json.dumps(group.rows), proposal)
        worker = next(r for r in original if r["kind"] == "CheckerExecuted")
        group.rows = [dict(worker, inputs=worker["inputs"][:2] + [resolved])]
        with self.assertRaises(OccurrenceConflict):
            group.flush()
        with patch.object(history, "lookup") as lookup, patch.object(
                history, "append", side_effect=ValueError("conflicting occurrence in storage")) as append:
            with self.assertRaisesRegex(ValueError, "storage"):
                group.flush()
            append.assert_called_once()
            lookup.assert_not_called()

    def test_conflicting_factory_import_points_to_the_private_event(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        from project_evidence import JobOutput
        job = "20261130-001416-pr-commons-io-879-0f-review-d861f463"
        group = events.Group(None)
        events.job_result(group, JobOutput(events.ROOT, job))
        receipt = next(row for row in group.rows if row["kind"] == "JobCollected")
        history = History(None)
        ref, = history.append([dict(receipt, occurred="private clock")])
        case = next(events.ROOT.glob("verification/projects/apache/commons-io/879/*-*"))
        for args in (["import-job", job, "--root", str(events.ROOT)],
                     ["import-java", str(case), "--job", job]):
            with patch("sys.argv", ["factory_events.py", *args]), patch.object(events, "Events", return_value=history), \
                    redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit) as stop:
                events.main()
            self.assertEqual(stop.exception.code, 5)
            self.assertEqual(out.getvalue(), "")
            self.assertIn(args[0], err.getvalue())
            self.assertIn("itl events inspect " + ref, err.getvalue())
            self.assertNotIn("private clock", err.getvalue())
            self.assertEqual(list(history.rows), [ref])

    def test_writer_matches_exact_receipt_and_accepted_review_bytes_only(self):
        from unittest.mock import Mock
        group = events.Group(None)
        receipt = group.add("collector/job", "pin", "JobCollected", dict(job="job", receiptSha256="pin"))
        answer = group.add("java/path", "side", "ClaimReviewed", dict(reviewSha256="edition"))
        group.add("java/path", "other", "ClaimReviewed", dict(reviewSha256="old"))
        rows = [dict(row, id=events.identity(row["source"], row["key"])) for row in group.rows]
        def record(ident, kind, **payload):
            return dict(payload=dict(id=ident, kind=kind, repository="r", **payload))
        records = [record("ok", "JobReceiptObserved", job="job", receipt="pin"),
                   record("wrong", "JobReceiptObserved", job="job", receipt="other"),
                   record("case", "ReviewEvidenceAvailable", job="job", receipt="pin"),
                   record("view", "ViewPublished", aggregate="review/path", files={"review.json": "edition"}),
                   record("different", "ViewPublished", aggregate="review/else", files={"review.json": "edition"})]
        self.assertEqual(writer_events.evidence_links(rows, records),
                         {"ok": [receipt], "case": [receipt], "view": [answer]})
        rows.append(dict(events.event("writer/r", "ok", "JobReceiptObserved", {}), id="prior"))
        self.assertEqual(writer_events.evidence_links(rows, records)["ok"], [])
        source = Mock()
        source.read.side_effect = lambda *, source_prefixes: [r for r in rows if r["source"].startswith(source_prefixes)]
        self.assertEqual(writer_events.read_evidence_links(source, records, []), writer_events.evidence_links(rows, records))

        plan = group.add("java/path", "revision", "PlanRecorded", dict(case="path", planSha256="plan"))
        rows = [dict(row, id=events.identity(row["source"], row["key"])) for row in group.rows]
        evidence = record("evidence", "ReviewEvidenceAvailable", job="job", case="path",
                          aggregate="review/path", receipt="pin")
        request = record("command", "PrepareReview", aggregate="review/path", command="chosen", generation=2,
                         payload=dict(source="cut", receipts=["job"], plan="plan"))
        detail = dict(reviewCommand="chosen", source="cut", generation=2, reason="private advice")
        done = dict(event="evidence", consumer="review-intake", state="done", detail=detail)
        def inputs(delivery, scan=(evidence, request)):
            return writer_events.evidence_links(rows, scan, [delivery])["command"]
        self.assertEqual(inputs(done), [plan, events.identity("writer/r", "evidence")])
        for changed in (dict(source="different"), dict(generation=1), dict(reviewCommand="other"),
                        dict(state="covered")):
            self.assertEqual(inputs(dict(done, detail={**detail, **changed})), [plan])
        self.assertEqual(inputs(dict(done, state="waiting")), [plan])
        self.assertEqual(inputs(done, [request, evidence]), [plan])
        rows.append(dict(events.event("writer/r", "command", "PrepareReview", {}), id="prior"))
        self.assertEqual(inputs(done), [])

    def test_only_landed_receipts_and_the_specific_submission_feed_a_review(self):
        group = events.Group(None)
        first = group.add("collector/job", "pin", "JobCollected", dict(job="job", receiptSha256="pin"))
        group.add("collector/job", "old", "JobCollected", dict(job="job", receiptSha256="old"))
        def history():
            return [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        records = []
        def add(ident, kind, **fields):
            payload = dict(repository="r", id=ident, kind=kind, **fields)
            records.append(dict(seq=len(records)+1, id=ident, kind=kind, payload=payload))
        start = dict(attempt="one", submission="collect", before="base", candidate="tip", tree="t")
        add("a", "SubmissionRecorded", **start, selection={"folder": "private"})
        add("b", "SubmissionRecorded", **dict(start, attempt="other"))
        add("land", "CommitLanded", **start, after="tip", state="accepted")
        reuse = dict(start, before="tip", attempt="two", submission="review/batch")
        add("c", "SubmissionRecorded", **reuse)
        add("sat", "SubmissionSatisfied", **reuse, after="tip", state="satisfied")
        add("view", "ViewPublished", aggregate="review/case", revision="tip", submission="review/batch")
        add("wrong", "ViewPublished", aggregate="review/case", revision="tip", submission="other")
        detail = dict(jobReceipts={"job": "pin", "another": "pin"}, revision="tip")
        ack = dict(event="land", kind="CommitLanded", consumer="notify", tries=1, state="done", detail=detail)
        for changed in (dict(state="pending"), dict(event="sat"), dict(consumer="other"),
                        dict(detail=dict(detail, revision="base")), dict(detail=dict(detail, jobReceipts={"job": "new"}))):
            self.assertFalse(writer_events.evidence_links(history(), records, [dict(ack, **changed)]))
        links = writer_events.evidence_links(history(), records, [ack])
        self.assertEqual(links, {"land": [first]})
        writer_events.snapshot(group, records, [ack], links=links)
        rows = history()
        self.assertNotIn("private", json.dumps(rows))
        landed, other, satisfied = writer_events.submissions(rows)
        self.assertIsNone(other["result"])
        self.assertEqual(landed["result"]["receipts"], [dict(job="job", receipt="pin", event=first)])
        self.assertEqual(landed["result"]["reviews"], [])
        self.assertEqual(satisfied["result"]["receipts"], [])
        self.assertEqual(satisfied["result"]["reviews"], [dict(case="case", event=events.identity("writer/r", "view"))])
        self.assertEqual(next(r for r in rows if r["key"] == "wrong")["inputs"], [])
        self.assertEqual(writer_events.evidence_links(rows, records, [])["land"], [first, landed["request"]])

        # The first import preceded notification. A later observation
        # identifies the receipt without rewriting the landing's inputs.
        early = [dict(r, inputs=[landed["request"]]) if r["key"] == "land" else r for r in rows]
        self.assertEqual(writer_events.submissions(early)[0]["result"]["receipts"], [])
        add("observed", "JobReceiptObserved", job="job", receipt="pin", revision="tip")
        retry = events.Group(None)
        links = writer_events.evidence_links(early, records, [ack])
        self.assertEqual(links["land"], [landed["request"]])
        writer_events.snapshot(retry, records, [ack], links=links)
        observed = next(r for r in retry.rows if r["key"] == "observed")
        self.assertEqual(writer_events.submissions(early + [observed]), [landed, other, satisfied])
        # Even without an original collector link, notify's exact receipt
        # identity can be resolved when its bytes appear at a later cut.
        landing = landed["result"]["event"]
        payload = dict(observed["data"]["payload"], aggregate="job/job", cause="pin")
        late = dict(observed, inputs=[landing], data=dict(payload=payload))
        self.assertEqual(writer_events.submissions(early[2:] + [late])[0]["result"]["receipts"], [])
        self.assertEqual(writer_events.submissions(early[2:] + [late] + early[:2]), [landed, other, satisfied])
        payload["cause"] = "other"
        self.assertEqual(writer_events.submissions(early + [late])[0]["result"]["receipts"], [])

    def test_retained_wave_links_discovery_admission_launch_and_each_reviewed_side(self):
        from unittest.mock import patch
        import workflow_events
        import merge_intake
        folder = events.ROOT / "verification/projects/apache/commons-text/770"
        case = events.Java(events.ROOT, next(folder.glob("*/assessments/packaged-caller-qualification")))
        group = events.Group(None)
        with patch.object(merge_intake, "live_gate", side_effect=AssertionError("live state")), \
                patch("subprocess.run", side_effect=AssertionError("external command")):
            handle = workflow_events.observe(group, case)
        rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        report, = workflow_events.cases(rows)
        self.assertEqual(report["event"], handle)
        observed = next(r for r in rows if r["id"] == report["discovery"])
        self.assertEqual(observed["key"], case.pair["mergeIntake"]["observation"])
        self.assertTrue(any(ref["key"].startswith("details/") for ref in observed["data"]["source"]))
        admitted = report["admission"]
        self.assertEqual(admitted["entry"], case.pair["entry"])
        self.assertEqual(admitted["requestedSettings"]["domain"]["session"], "fresh")
        self.assertEqual(admitted["settings"]["domain"]["session"], "new")
        self.assertEqual([s["stage"] for s in report["phases"]], ["generate", "setup", "domain"])
        phase = report["phases"][-1]
        self.assertTrue(phase["finished"])
        self.assertEqual(phase["invocation"]["client"], "codex")
        self.assertEqual(phase["handoffSha256"], case.handoff_pin)
        inputs = next(r["inputs"] for r in rows if r["id"] == phase["event"])
        for task in case.handoff["tasks"]:
            ref = events.identity("collector/" + task["job"], task["jobReceiptSha256"])
            self.assertIn(ref, inputs)
        self.assertEqual(len(report["sides"]), 18)
        for r in rows:
            if r["kind"] in ("MergeObserved", "RoundMemberAdmitted", "PhaseStarted", "PhaseInputsChecked"):
                self.assertFalse({"reason", "by", "prompt", "title", "profile", "question"} & r["data"].keys())
        self.assertNotIn('"prompt"', json.dumps(admitted))
        case.pair["mergeIntake"]["observation"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "delegated comparison"):
            workflow_events.observe(events.Group(None), case)

    def test_refused_membership_is_not_an_admission_even_with_a_comparison(self):
        import workflow_events
        folder = events.ROOT / "verification/projects/fasterxml/jackson-core/1807"
        case = events.Java(events.ROOT, next(folder.glob("*-*")))
        group = events.Group(None)
        with self.assertRaisesRegex(ValueError, "no matching admitted membership"):
            workflow_events.observe(group, case)
        # Group.flush is the only write boundary.
        self.assertFalse(any(r["kind"] == "RoundMemberAdmitted" for r in group.rows))

    def test_source_only_handoff_checks_the_review_of_the_existing_owner(self):
        import workflow_events
        folder = events.ROOT / "verification/projects/fasterxml/jackson-core/1807"
        case = events.Java(events.ROOT, next(folder.glob("*/assessments/intake-07-source-handoff")))
        group = events.Group(None)
        workflow_events.observe(group, case)
        report, = workflow_events.cases([dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows])
        self.assertEqual(report["phases"], [])
        self.assertEqual(report["sides"], [])
        linked = report["admission"]["existing"]
        self.assertEqual(linked["newStarts"], 0)
        self.assertEqual(linked["reviewSha256"], case.review_pin)
        case.review_pin = "0" * 64
        with self.assertRaisesRegex(ValueError, "source handoff"):
            workflow_events.source_review(case, workflow_events.membership(case)[0])

    def test_restoring_frozen_input_adds_a_check_without_replacing_a_phase_start(self):
        from unittest.mock import patch
        import workflow_events
        folder = events.ROOT / "verification/projects/apache/commons-text/770"
        case = events.Java(events.ROOT, next(folder.glob("*/assessments/packaged-caller-qualification")))
        before, after = events.Group(None), events.Group(None)
        glob = Path.glob
        def without_brief(path, pattern):
            return (p for p in glob(path, pattern) if p.name != "brief.md")
        with patch.object(Path, "glob", without_brief):
            workflow_events.observe(before, case)
        workflow_events.observe(after, case)
        def index(group):
            return {events.identity(r["source"], r["key"]): r for r in group.rows}
        first, second = index(before), index(after)
        self.assertEqual([r for r in first.values() if r["kind"] == "PhaseStarted"],
                         [r for r in second.values() if r["kind"] == "PhaseStarted"])
        for ident in first.keys() & second.keys():
            self.assertEqual(first[ident], second[ident])
        self.assertTrue(any(r["data"].get("gap") == "missing frozen brief" for r in first.values()))
        self.assertFalse(any(r["data"].get("gap") for r in second.values()))

    def test_historical_handoff_is_selected_by_exact_path_and_launch_digest(self):
        from unittest.mock import Mock
        import workflow_events
        folder = events.ROOT / "verification/projects/apache/commons-text/770"
        case = events.Java(events.ROOT, next(folder.glob("*/assessments/packaged-caller-qualification")))
        raw = (case.directory / "handoff.json").read_bytes()
        original = events.digest(raw)
        case.handoff_pin = events.digest(raw + b"\n")
        tree = Mock()
        tree.version.return_value = ("1" * 40, raw)
        group = events.Group(None)
        case.register(group)
        workflow_events.launches(group, case, "membership", tree)
        tree.version.assert_called_once_with(case.path + "/handoff.json", original)
        phase, = [r for r in group.rows if r["kind"] == "PhaseInputsChecked" and r["data"]["stage"] == "domain"]
        self.assertEqual(phase["data"]["handoffRevision"], "1" * 40)
        self.assertIn(events.identity(case.source, original), phase["inputs"])
        self.assertNotIn(case.setup, phase["inputs"])
        tree.version.return_value = ("1" * 40, raw + b"\n")
        with self.assertRaisesRegex(ValueError, "digest differs"):
            workflow_events.launches(events.Group(None), case, "membership", tree)

    def test_historical_brief_keeps_the_pinned_choice_and_only_matching_phase_starts(self):
        import intake_events
        import queue_state
        from unittest.mock import Mock
        source = "briefs/accepted/maintenance-operations.md"
        folder = queue_state.JOURNAL_DIR + "/2026-12-15/"
        files = [source, *(folder + p for p in ["20261215T160624.002825Z-2d6f5406b490.json",
                                               "20261215T175652.897403Z-9e6e239e9af9.json",
                                               "20261215T180316.390511Z-6aa456437556.json",
                                               "20261215T190148.009208Z-1bce598c5f85.json"])]
        contents = {p: (events.ROOT / p).read_bytes() for p in files}
        tree = Mock(sha="a" * 40)
        tree.regular_paths.return_value = {source}
        tree.list_paths.return_value = files[1:]
        tree.read_many.side_effect = lambda paths: {p: contents[p] for p in paths}
        def observe():
            group = events.Group(None)
            intake_events.observe(group, tree, "maintenance-operations")
            rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
            report, = intake_events.briefs(rows)
            return report
        report = observe()
        self.assertIsNone(report["admission"])
        self.assertEqual(report["revision"], 3)
        self.assertEqual(report["settings"]["session"], "previous")
        self.assertEqual(report["origins"]["effort"], "review override")
        self.assertEqual([r["phase"] for r in report["starts"]], ["domain", "final"])
        self.assertEqual(report["starts"][1]["settings"]["session"], "fixed")
        self.assertNotIn(json.loads(contents[files[-1]])["session"], str(report))
        self.assertNotIn("prompt", report["starts"][0]["settings"])
        self.assertEqual(report["history"][0]["starts"], [r["event"] for r in report["starts"]])
        contents[files[2]] += b" "
        with self.assertRaisesRegex(ValueError, "journal bytes"):
            observe()

    def test_a_start_cannot_borrow_the_digest_of_another_brief(self):
        import intake_events
        import queue_state
        from unittest.mock import Mock
        source = "briefs/accepted/maintenance-operations.md"
        folder = events.ROOT / queue_state.JOURNAL_DIR / "2026-12-15"
        decided = folder / "20261215T175652.897403Z-9e6e239e9af9.json"
        start = json.loads((folder / "20261215T180316.390511Z-6aa456437556.json").read_bytes())
        start["ranWith"]["entry"] = "different"
        raw = queue_state.row_bytes(start)
        inputs = {decided.relative_to(events.ROOT).as_posix(): decided.read_bytes(),
                  queue_state.journal_name(1800000000000000, raw): raw}
        tree = Mock()
        tree.list_paths.return_value = list(inputs)
        tree.read_many.side_effect = [{source: (events.ROOT / source).read_bytes()}, inputs]
        with self.assertRaisesRegex(ValueError, "start does not match"):
            intake_events.observe(events.Group(None), tree, "maintenance-operations")

    def test_only_a_matching_receipt_reports_the_complete_selected_output(self):
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        from commit_writer import key
        from publication_guard import POLICY
        from publication_guard.vault import Renderer
        from writer_ledger import Ledger

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "ledger"
        writer = SimpleNamespace(baseline=lambda: {"repository": "repo"}, ledger=lambda: Ledger(path))
        renderer = Renderer()
        history = []
        guard = SimpleNamespace(authority=writer, history=lambda: history,
                                state=lambda db: dict(verifier=renderer.verifier, policy=POLICY, baseline="initial"))
        complete = {"summary": events.digest(b"public"), "other": events.digest(b"also public")}
        def change(generation, unit, state, outputs):
            decision = dict(unit=unit, state=state, outputs=outputs, policy=POLICY, inputs={"confirmation/c": "rev2"})
            record = dict(generation=generation, unit=unit, decision=decision, action="assess", at="t",
                          reason="private reason")
            history.append(record)
            db.fact("repo", "DisclosureChanged", "public", key(record), dict(generation=generation))

        def deliver(outputs, generation=3):
            body = dict(schema="itl-release/1", policy=POLICY, generation=generation, destination="viewer/local",
                        commit="initial" if generation == 1 else "public", outputs=outputs,
                        dependencies=key([] if generation == 1 else ["u"]), writer=1)
            receipt = dict(body=body, signature=renderer.sign(body), deliveredAt="later")
            db.db.execute("INSERT INTO disclosure_receipts VALUES (?,?)", (key(body), json.dumps(receipt)))
            db.fact("repo", "DisclosureDelivered", "public", key(body), dict(generation=generation, receipt=key(body)))
            return receipt

        with writer.ledger() as db:
            db.db.execute("CREATE TABLE disclosure_receipts(id TEXT PRIMARY KEY, body TEXT NOT NULL)")
            deliver({"first": events.digest(b"baseline")}, generation=1)
            change(2, "u", "clear", complete)
            change(3, "p", "pending", {"private name": events.digest(b"held")})
            db.fact("repo", "DisclosureProjected", "public", "cut", dict(
                generation=3, selected=["u"], public="public", private="private"))
            deliver({"summary": complete["summary"]})
            receipt = deliver(complete)
            checkpoint = dict(generation=4, action="checkpoint", unit=None, at="t4")
            history.append(checkpoint)
            db.fact("repo", "DisclosureChanged", "public", key(checkpoint), dict(generation=4))
            deliver(complete, generation=4)
            change(5, "u", "held", complete)
            records = db.scan_events()
        source = SimpleNamespace(read=lambda *, sources: [])
        group = events.Group(source)
        group.add("findings", "rev1", "FindingAssessed", {"action": "hold"})
        chosen = group.add("findings", "rev2", "FindingAssessed", {"action": "hold"})
        links = writer_events.disclosure(group, guard)
        writer_events.snapshot(group, records, [], links=links)
        self.assertNotIn("private name", json.dumps(group.rows))
        self.assertNotIn("private reason", json.dumps(group.rows))
        self.assertNotIn("signature", json.dumps(group.rows))
        rows = [dict(r, id=events.identity(r["source"], r["key"])) for r in group.rows]
        with patch.object(Ledger, "__init__", side_effect=AssertionError("opened ledger")):
            report = writer_events.releases(rows)
        filters = events.report_filters("releases")
        self.assertNotIn("kinds", filters)
        selected = [r for r in rows if r["source"] in filters["sources"]
                    or r["source"].startswith(filters["source_prefixes"])]
        self.assertEqual(writer_events.releases(selected), report)
        wrong = [dict(r, kind="Unconfirmed") if r["kind"] == "EvidenceDelivered" else r for r in selected]
        with self.assertRaisesRegex(ValueError, "destination generation"):
            writer_events.releases(wrong)
        initial, clear, pending, selection, partial, full, saved, carried, held = report
        self.assertEqual(initial["basis"], "baseline")
        self.assertIsNone(initial["selection"])
        self.assertEqual(initial["exactDecisions"], [])
        self.assertEqual(carried["selection"], selection["event"])
        self.assertEqual(carried["checkpoint"], saved["event"])
        self.assertEqual(carried["exactDecisions"], [clear["decision"]])
        self.assertEqual([r["state"] for r in (clear, pending, held)], ["clear", "pending", "held"])
        self.assertEqual(clear["assessments"], [dict(event=chosen, basis="confirmation", action="hold")])
        self.assertEqual(selection["selected"], {"u": clear["decision"]})
        self.assertEqual(partial["exactDecisions"], [])
        self.assertEqual(full["exactDecisions"], [clear["decision"]])
        self.assertEqual(full["selection"], selection["event"])
        self.assertNotIn("private", json.dumps(report))
        self.assertNotIn("summary", json.dumps(report))
        # A writer scan without the guard still reports its own selections
        # and acknowledgements. It cannot name the destination or assessment.
        scan = events.Group(None)
        writer_events.snapshot(scan, records, [])
        bare = writer_events.releases([dict(r, id=events.identity(r["source"], r["key"])) for r in scan.rows])
        self.assertNotIn("decision", bare[1])
        self.assertEqual(bare[3]["selected"], {"u": None})
        self.assertEqual(bare[5]["receipt"], full["receipt"])
        self.assertNotIn("destination", bare[5])
        selected = next(r for r in rows if r["kind"] == "DisclosureProjected")
        selected["data"]["payload"]["selected"] = ["p"]
        with self.assertRaisesRegex(ValueError, "selection disagree"):
            writer_events.releases(rows)
        receipt["signature"] = ""
        with writer.ledger() as db:
            db.db.execute("UPDATE disclosure_receipts SET body=? WHERE id=?",
                          (json.dumps(receipt), key(receipt["body"])))
        with self.assertRaisesRegex(ValueError, "invalid disclosure authorization"):
            writer_events.disclosure(events.Group(source), guard)
