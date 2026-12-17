"""A worker receipt and a retention declaration must refer to the same occurrence."""
import unittest

from loop_review import claim_origins, claims, digest, encode, engine, files, recheck


class ClaimOrigins(unittest.TestCase):
    def test_retention_applies_only_to_the_named_receipt(self):
        source = "project/assessments/first"
        case = "project/assessments/recovery"
        path = source + "/plan-revisions/1.plan.json"
        origin = dict(assessment="first", revision=1, planSha256="a" * 64)
        attempt = dict(job="old", receiptSha256="b" * 64)
        fresh = dict(job="fresh", receiptSha256="c" * 64)
        retained = dict(attempt, retainedFrom=origin)
        plan = dict(retainedAttempt=dict(attempt, **origin, plan=path))
        publication = dict(firstReceiptPublication=dict(attempt, originalRegistration=path, planRevision=1,
                                                       planSha256=origin["planSha256"]))
        # The original first-receipt format records the link only on the review.
        for review, registration, linked in (({}, plan, retained), (publication, {}, attempt)):
            def trace(row):
                return claim_origins.registration(case, review, registration, row["job"], row)

            self.assertIsNone(trace(fresh))
            self.assertEqual(trace(linked), dict(origin, path=path, case=source))
            with self.assertRaisesRegex(ValueError, "unrelated retained registration"):
                trace(dict(linked, receiptSha256=fresh["receiptSha256"]))
            with self.assertRaisesRegex(ValueError, "unrelated retained registration"):
                trace(dict(fresh, retainedFrom=origin))
            with self.assertRaisesRegex(ValueError, "retained attempt differs"):
                trace(dict(linked, retainedFrom=dict(origin, revision=True)))
        with self.assertRaisesRegex(ValueError, "retained attempt differs"):
            claim_origins.registration(case, {}, plan, "old", attempt)


class ClaimBinding(unittest.TestCase):
    def setUp(self):
        self.history = dict(revision="a" * 40, jobs=[dict(id="known", purpose="test", gap="missing receipt")],
                            sourceGaps=1)
        pin = digest(encode(self.history))
        self.report = files.review(self.history, pin, dict(engine.DEFAULT))
        row = dict(case="project", id="Q1", reviewSha256=pin, gap="missing evidence")
        self.evidence = dict(schema=claims.EVIDENCE, revision=self.history["revision"], historySha256=pin,
                             inventory=[dict(case="project", sha256=pin, ids=["Q1"])], rows=[row])

    def test_unknown_citation_is_distinct_from_a_known_job_with_missing_evidence(self):
        row, = self.evidence["rows"]
        pin = row["reviewSha256"]
        sides = dict(parent=dict(outcome="matched"), fix=dict(outcome="matched"))
        row.update(job="absent", gap=None, evidenceClass="finite original JVM", tasks=[dict(job="known")],
                   revisions=dict(parent="a", fix="b"), expected=dict(parent={}, fix={}), sides=sides,
                   planSha256=pin, handoffSha256=pin, observationsSha256=pin, executionSha256=pin,
                   verdict="established", receiptSha256=pin)
        with self.assertRaisesRegex(ValueError, "Q1 cites an unknown job.*absent"):
            claims.consequences(self.report, self.evidence)
        row["job"] = "known"
        with self.assertRaisesRegex(ValueError, "missing matching collected pass"):
            claims.consequences(self.report, self.evidence)

    def test_shared_measurements_setup_and_gaps_stay_distinct_across_alternatives(self):
        from unittest.mock import patch
        from loop_review import native

        workers = dict.fromkeys(["a", "b", "c", "setup", "measure"])
        setup = dict(job="setup")
        donor = dict(job="measure")
        row = dict(job="a", tasks=[setup, setup], verdict="refuted", gap=None, measured=donor)
        rows = [row, dict(gap="missing receipt"), dict(row, job="b", verdict="established"),
                dict(job="c", tasks=[setup], verdict="established", gap=None)]

        def check():
            study = claims._Study(workers, rows)
            self.assertEqual(study.protection(set(workers) | {"uncited"}),
                             (set(workers), {"a", "setup", "measure"}))
            for changed, missing, expected, counters in (
                    ({"measure", "setup"}, {"b"}, "BUBB", (1, 1, 2)),
                    (set(), {"measure"}, "UUUA", (0, 0, 0)),
                    ({"b"}, {"setup"}, "UUBU", (0, 0, 0)),
                    ({"a"}, set(), "BUAA", (1, 0, 0)),
                    (set(), set(), "AUAA", (0, 0, 0))):
                decisions = [dict(id=job, open=job in changed, recordedRequest="old",
                                  candidateRequest="new" if job in changed else "old")
                             for job in reversed(workers) if job not in missing]
                report = dict(rows=decisions, summary=dict(open=len(changed), unexpected=0))
                states, summary = study.availability(report)
                self.assertEqual("".join(s[0].upper() for s in states), expected)
                self.assertEqual((summary["blockedRefutations"], summary["setupOnly"],
                                  summary["changedMeasurements"]), counters)

        check()
        with patch.object(native, "library", return_value=None):
            check()

    def test_qualification_forks_bind_their_parent_and_reject_mistyped_origins(self):
        saved = files.receipt(self.report)
        broken = dict(saved, reportSha256="a" * 64)
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            claims.compare_receipt(self.history, saved["historySha256"], broken, self.evidence, "original")
        for revision in (True, 0, 1.0, "1"):
            registration = dict(case="prior", revision=revision, planSha256="a" * 64,
                                path=f"prior/plan-revisions/{revision}.plan.json")
            with self.assertRaisesRegex(ValueError, "original registration"):
                claims._check_origin(dict(registration=registration), claims.REUSE)
        self.evidence["rows"][0]["gap"] = True
        with self.assertRaisesRegex(ValueError, "question evidence gap"):
            claims.compare(self.history, self.report, self.evidence, "original")

    def test_cannot_promote_a_stale_job_exception_to_its_purpose(self):
        self.report["policy"]["keepJobs"] = ["stale"]
        with self.assertRaisesRegex(ValueError, "cannot keep an unknown job.*stale"):
            claims.compare(self.history, self.report, self.evidence, "purposes")

    def test_only_bound_lineage_changes_are_reference_updates(self):
        old = dict(contextSha256="a" * 64, warning=True, run="sample")
        new = dict(old, lineage={"brief": "later"})
        self.assertEqual(recheck._change(old, new), "references")
        self.assertEqual(recheck._change(old, dict(new, warning=1)), "revised")
        self.assertEqual(recheck._change(old, dict(new, run="other")), "revised")
        self.assertEqual(recheck._change(old, dict(new, contextSha256="b" * 64)), "replaced")
        self.assertEqual(recheck._change({}, dict(lineage={"brief": "later"})), "revised")


class SignedRecords(unittest.TestCase):
    def test_a_signed_turn_cannot_reassign_a_known_parent_across_a_gap(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from loop_review import exchange, native, turn_protocol as protocol, turns

        first = turns.example()[0][0]
        row = turns.inspect(first)

        def start(path, session, attempt, parent):
            with exchange.journal(path, protocol.FRAME) as (key, publish):
                request = dict(row["request"], session=session, attempt=attempt, parent=parent,
                               resume=row["thread"] if attempt > 1 else None)
                publish(dict(request=request, before=protocol.request_id(key, request)))
            return path.read_bytes()

        with TemporaryDirectory() as folder:
            path = Path(folder)
            session = row["request"]["session"]
            other = start(path / "other", digest(b"other"), 1, None)
            third = start(path / "gap", session, 3, digest(b"omitted"))
            bad = [start(path / str(n), session, 3, digest(parent)) for n, parent in enumerate((first, other))]

        def check():
            rows, _ = turns.history([first, other, third])
            self.assertEqual([row["gap"] for row in rows], [False, False, True])
            for selection in ([first, bad[0]], [other, bad[1]], [bad[1], other]):
                with self.assertRaisesRegex(ValueError, "parent receipt"):
                    turns.history(selection)

        check()
        with patch.object(native, "library", return_value=None):
            check()

    def test_signed_forks_cannot_change_origin_or_form_a_cycle_even_in_partial_disclosure(self):
        import json
        from loop_review import exchange, merkle, native, turn_protocol as protocol, turns
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        initial = turns.example()[0][0]
        parent = turns.inspect(initial)
        template = parent["request"]
        a, b, c = (digest(encode(["session", n])) for n in range(3))
        frames = []

        def start(session, origin, *, previous=None, attempt=1, thread=None):
            path = Path(folder) / str(len(frames))
            with exchange.journal(path, protocol.FRAME) as (key, publish):
                request = dict(template, launch=None, session=session, attempt=attempt, forkOf=origin,
                               resume=thread or digest(encode(["thread", session])),
                               parent=digest(previous) if previous else None)
                publish(dict(request=request, before=protocol.request_id(key, request)))
            frames.append(path.read_bytes())
            return frames[-1]

        with TemporaryDirectory() as folder:
            first = start(a, b)
            second = start(b, c)
            cycle = start(c, a)
            repeated = start(a, b, previous=first, attempt=2)
            changed = start(a, c, previous=first, attempt=2)
            detached = start(a, None, attempt=4)
            acquired = start(template["session"], b, previous=initial, attempt=2, thread=parent["thread"])
            switched = start(template["session"], None, attempt=3)
            self_fork = start(c, c)
            with self.assertRaisesRegex(ValueError, "fork origin"):
                turns.inspect(self_fork)

        # Each disclosed start has a valid signature and position. Even
        # a fresh trusted root cannot resolve the contradictory ancestry.
        selected = [first, second, cycle]
        records = [[1, digest(raw)] for raw in selected]
        root, ids, hidden = merkle.Index(records).select(1, [])
        packet = dict(schema=turns.INTERRUPTIONS, root=root, since=0, hidden=hidden,
                      selected=[[i, [json.loads(selected[i])]] for i in ids])
        for lib in (native.library(), None):
            with patch.object(native, "library", return_value=lib):
                base = turns.SignedTurns([initial, first])
                watch = base.watch([None])
                before = watch.sweep()
                for suffix in ([self_fork], [second, cycle], [changed], [detached], [acquired], [switched]):
                    for indexed in [False, True]:
                        with self.assertRaises(ValueError):
                            turns.SignedTurns([initial, first, *suffix], interruptions=indexed)
                    with self.assertRaises(ValueError):
                        watch.append(2, suffix)
                    self.assertEqual(watch.sweep(), before)
                with self.assertRaisesRegex(ValueError, "fork origin"):
                    turns.follow([(packet, turns._cut(root))])
                self.assertEqual(watch.append(2, [second, repeated]), [True, False])
                history = turns.SignedTurns([initial, first, second, repeated])
                self.assertEqual(history.sweep([None]), watch.sweep())
                self.assertEqual([r["outcome"] for r in history.compare()["rows"]],
                                 ["recorded", "unknown", "unknown", "dependent"])

    def test_one_encoding_covers_the_signature_and_the_whole_canonical_line(self):
        from loop_review import turns, witness
        raw = turns.example()[0][0]
        kind, pin, events = witness.open_frames(raw)
        expected = list(events)
        self.assertEqual(len(expected), 2)
        self.assertEqual(list(witness.open_frames(raw, pin, kind)[2]), expected)
        for bad in (raw[:-1], raw + b"\n", raw.replace(b'{"body":', b'{ "body":', 1),
                    raw.replace(b'"sequence":0', b'"sequence":0,"sequence":0', 1),
                    raw.replace(b'"sequence":0', b'"sequence":false', 1),
                    raw.replace(b'\n', b'\r\n'), raw + raw, raw.replace(b'"signature":', b'"other":', 1)):
            with self.assertRaises(ValueError):
                list(witness.open_frames(bad, pin, kind)[2])
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            witness.open_frames(raw, digest(b"different"))
        with self.assertRaises(ValueError):
            witness.open_frames(raw, pin, "another stream")

    def test_missing_and_oversized_completions_are_distinct(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from loop_review import exchange

        with TemporaryDirectory() as root, patch.object(exchange, "MAX_ANSWER", 4):
            path = Path(root) / "answer"
            self.assertEqual(exchange._answer(path), ("missing", 0, None))
            path.write_bytes(b"1234")
            self.assertEqual(exchange._answer(path), ("returned", 0, b"1234"))
            path.write_bytes(b"12345")
            self.assertEqual(exchange._answer(path), ("invalid", 0, None))
            link = path.with_name("link")
            link.symlink_to(path)
            self.assertEqual(exchange._answer(link), ("invalid", 0, None))

    def test_the_signed_bytes_are_the_only_encoding_and_the_directory_is_synced_first(self):
        import os
        import stat
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from loop_review import exchange, witness

        class Changing(dict):
            reads = 0

            def items(self):
                self.reads += 1
                return dict(snapshot=self.reads).items()

        original, syncs = os.fsync, []

        def synced(fd):
            syncs.append("directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file")
            original(fd)

        with TemporaryDirectory() as root, patch.object(os, "fsync", synced):
            path = Path(root) / "events"
            source = Changing(snapshot=0)
            with exchange.journal(path, witness.FRAME) as (pin, publish):
                self.assertEqual(syncs, ["directory"])
                publish(source)
                publish(dict(signed=True))
                self.assertEqual(syncs, ["directory", "file", "file"])
            self.assertEqual(source.reads, 1)
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            records = list(witness.open_frames(path.read_bytes(), pin, witness.FRAME)[2])
            self.assertEqual([r[1] for r in records], [dict(snapshot=1), dict(signed=True)])
            with self.assertRaisesRegex(ValueError, "closed"):
                publish({})
            with self.assertRaises(FileExistsError), exchange.journal(path, witness.FRAME):
                self.fail("creation overwrote a record")

    def test_a_failed_sync_cannot_authorize_a_later_record(self):
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from loop_review import exchange, witness

        with TemporaryDirectory() as root:
            path = Path(root) / "registration"
            with patch.object(os, "fsync", side_effect=OSError("directory")), self.assertRaisesRegex(OSError, "directory"):
                with exchange.journal(path, witness.FRAME):
                    self.fail("released a writer before syncing its directory")
            path = Path(root) / "interrupted"
            with exchange.journal(path, witness.FRAME) as (pin, publish):
                publish(dict(attempts=1))
                registered = publish.link
                with patch.object(os, "fsync", side_effect=OSError("lost acknowledgement")):
                    with self.assertRaisesRegex(OSError, "lost acknowledgement"):
                        publish(dict(start=1))
                prefix = path.read_bytes()
                self.assertEqual(publish.link, registered)
                with self.assertRaisesRegex(ValueError, "uncertain"):
                    publish(dict(completed=True))
                self.assertEqual(path.read_bytes(), prefix)
                # Bytes can already be present despite the error. This
                # prefix is inspectable, but cannot establish a completion.
                records = list(witness.open_frames(prefix, pin, witness.FRAME)[2])
                self.assertEqual([r[1] for r in records], [dict(attempts=1), dict(start=1)])

    def test_short_writes_preserve_the_signature_and_zero_progress_stops_the_writer(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from loop_review import exchange, witness

        def limited(*args, **kwargs):
            raw = open(*args, **kwargs)
            write = raw.write
            raw.write = lambda data: write(data[:width])
            return raw

        with TemporaryDirectory() as root, patch.object(exchange, "open", limited, create=True):
            path = Path(root) / "events"
            with exchange.journal(path, witness.FRAME) as (pin, publish):
                width = 7
                publish(dict(ready=True))
                width = 0
                with self.assertRaisesRegex(OSError, "incomplete"):
                    publish(dict(start=1))
                width = 7
                with self.assertRaisesRegex(ValueError, "uncertain"):
                    publish(dict(start=1))
            records = list(witness.open_frames(path.read_bytes(), pin, witness.FRAME)[2])
            self.assertEqual([r[1] for r in records], [dict(ready=True)])
