"""Tiny per-run evidence, queue projection and frozen snapshots. No live watcher or transcripts."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from factory.briefs import brief_artifacts
import brief_lifecycle as life
from factory.briefs import queue_state
from viewer_export import readers, wire
from viewer_snapshot import snapshot_cut


def at(minute):
    return f"2026-12-14T08:{minute:02}:00Z"


def turn(n, minute, usd, wait=None):
    data = dict(schema="turn-cost/v1", key=str(n), at=at(minute), turnUsd=usd,
                sessionUsd=99, session="private-session")
    if wait is not None:
        data["split"] = dict(schema="turn-split/v1", jobWaitSeconds=wait)
    return json.dumps(data) + "\n"


class Lifecycle(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.watch, self.turns = life.paths(self.root, "small")
        self.watch.parent.mkdir(parents=True)
        self.legs = [dict(started=at(m), ended=at(m+2), status=0, model="astra", effort="high")
                     for m in (2, 10)]
        self.watch.write_text(json.dumps(dict(name="small", legs=self.legs, session="private-session")))
        self.entry = dict(name="case-a", state="setup", project="verification/projects/acme/tool/p.json",
                          runs=dict(setup="small"), done=["setup-start"], added=at(1),
                          settings=dict(setup="configured", setupClient="codex", setupFirst="private-prompt"),
                          copy="briefs/accepted/case-a.md",
                          intake=dict(received=at(0), mode="manual", request="private-guidance"))
        self.queue = self.root / queue_state.QUEUE
        self.queue.write_text(json.dumps(dict(entries=[self.entry])))

    def test_only_observed_costs_and_waits_per_leg(self):
        self.turns.write_text(turn(1, 3, 1, 0) * 2 + turn(2, 11, 0.25, 5.125) + '{"tail"')
        self.entry.update(waiting=dict(run="small", legs=2), jobObservations=[
            dict(job="job-01", level="wait"), dict(job="../private"), dict(job="foreign", run="other")])
        self.queue.write_text(json.dumps(dict(entries=[self.entry])))
        case = readers.read_queue_bundle(None, self.root)["cases"][0][1]
        wire.validator().validate_element("case", case, forbid_dev_only=True)
        self.assertNotIn("private", json.dumps(case))
        self.assertEqual(case["settings"], dict(setup="configured", setupClient="codex"))
        history = case["lifecycle"]
        self.assertEqual(history, life.lifecycle(self.root, self.entry, []))
        self.assertEqual((history["submitted"], history["admission"], history["project"]),
                         (at(0), "manual", "acme/tool"))
        first, second = history["executions"]
        self.assertEqual([first["usd"], second["usd"]], [1, 0.25])
        self.assertEqual([first["waitingMs"], second["waitingMs"]], [0, 5125])
        self.assertEqual(second["jobs"], ["job-01"])
        self.assertEqual((second["status"], second["settingsSource"]), ("waiting", "recorded"))
        # No guessing about gaps or billing a single turn to both executions.
        self.turns.write_text(turn(1, 3, 1) + turn(2, 7, 9, 30))
        first, second = life.lifecycle(self.root, self.entry, [])["executions"]
        self.assertEqual((first["costSource"], first["waitingMs"]), ("partial", None))
        self.assertEqual((second["usd"], second["waitingMs"]), (None, None))

    def test_legacy_and_repeated_setup(self):
        self.watch.unlink()
        self.entry.pop("intake")
        self.entry.update(reviewNote=dict(status="waived", reason="private"))
        rows = [dict(name="case-a", action="start", time=at(1), run="older",
                     ranWith=dict(phase="setup", settings=dict(setup="old-model"))),
                dict(name="case-a", action="transition", time=at(2), before={},
                     after=dict(done=["setup-start"], runs={"setup": "small"})),
                dict(action="manual-watcher-handover", run="small", id="a")]
        data = life.lifecycle(self.root, self.entry, rows + rows[-1:])
        self.assertEqual((data["history"], data["submitted"], data["review"]), ("partial", None, "waived"))
        self.assertEqual(data["watcherInterventions"], 1)
        old, current = data["executions"]
        self.assertEqual((old["run"], old["model"], old["settingsSource"]), ("older", "old-model", "recorded"))
        self.assertEqual((current["leg"], current["started"], current["timeSource"]), (None, at(2), "journal"))
        self.assertEqual((current["model"], current["settingsSource"], current["usd"]), ("configured", "configured", None))
        self.assertEqual(life.lifecycle(self.root, {"name": "legacy"}, [])["history"], "unknown")

    def test_pending_intake_and_private_artifacts(self):
        self.entry["intake"]["pending"] = True
        self.queue.write_text(json.dumps(dict(entries=[self.entry])))
        self.assertFalse(readers.read_queue_bundle(None, self.root)["available"])
        for path in ["briefs/inbox/a.md", "briefs/artifacts/case-a/README.md", "briefs/accepted/a/../b.md",
                     "/private/notes.md", "briefs/accepted/old.intake.md", "planning/inbox/manual/a.md",
                     "planning/artifacts/case-a/README.md", "planning/accepted/old.intake.md"]:
            self.assertIsNone(readers.public_brief_path(path))
        path = readers.public_brief_path(self.entry["copy"])
        self.assertEqual(path, self.entry["copy"])
        text = ("---\nqueue.first: private\n---\n# Public title\nPublic paragraph.\n"
                "<!-- durable-brief:definition:start -->private<!-- durable-brief:definition:end -->\n"
                f"{brief_artifacts.START}\n## private heading\nprivate attachment\n{brief_artifacts.END}\n")
        brief = readers.parse_brief("case-a", path, text)
        self.assertNotIn("private", json.dumps(brief))
        self.assertIn("Public paragraph", json.dumps(brief))
        # A brief mentioning the artifact marker in prose must not crash export.
        prose = f"# Note\nDiscusses `{brief_artifacts.START}` in prose.\n"
        parsed_prose = readers.parse_brief("case-b", path, prose)
        self.assertEqual(parsed_prose["title"], "Note")
        partial = prose + f"{brief_artifacts.START}\n## private heading\nprivate attachment"
        excerpt = readers.parse_brief("case-c", path, partial)
        self.assertIn("Discusses", str(excerpt["lead"]))
        self.assertNotIn("private", json.dumps(excerpt))

    def test_a_pinned_brief_is_shown_from_its_own_place_or_not_at_all(self):
        old, new = "briefs/accepted/case-a.md", "planning/accepted/case-a.md"

        def read(texts, *paths):
            git = SimpleNamespace(sha="a" * 40, list_paths=lambda folder: [],
                                  read_many=lambda wanted: {p: texts[p] for p in wanted if p in texts})
            rows, coverage, notes = readers.read_briefs(git, [("case-a", dict(name="case-a", brief=p)) for p in paths])
            return [data["path"] for _, data in rows], coverage, len(notes)

        for pinned, other in ((old, new), (new, old)):
            self.assertEqual(read({pinned: b"# One", other: b"# Two"}, pinned), ([pinned], "complete", 0))
            self.assertEqual(read({other: b"# Two"}, pinned), ([], "unavailable", 1))
        with self.assertRaises(wire.CollisionError):
            read({old: b"# One", new: b"# Two"}, old, new)

    def test_only_changed_evidence_reopens_and_dry_runs_do_not_consume_it(self):
        index = life.History(self.root)
        before = index.case(self.entry)
        sibling = dict(self.entry, name="second", runs=dict(domain="other"))
        index.case(sibling)
        with patch.object(life, "_read_run", wraps=life._read_run) as opened:
            index.case(self.entry)
            self.assertFalse(index.changed())
            self.turns.write_text(turn(1, 3, 2.75))
            self.assertEqual(index.changed(), {"case-a"})
            cycle = index.fork()
            cycle.case(sibling)
            self.assertNotEqual(before, cycle.case(self.entry))
            opened.assert_called_once_with(self.root, "small")
            self.assertEqual(index.changed(), {"case-a"})
            self.assertFalse(cycle.changed())

    def test_early_setup_tracks_history_without_promoting_or_double_charging(self):
        legacy = readers.read_queue_bundle(None, self.root)
        self.entry["settings"]["earlySetup"] = "no"
        self.queue.write_text(json.dumps(dict(entries=[self.entry])))
        disabled = readers.read_queue_bundle(None, self.root)
        for key in ("queue", "cases"):
            self.assertEqual(legacy[key], disabled[key])
        self.entry["settings"]["earlySetup"] = "yes"
        self.turns.write_text(turn(1, 3, 1.25, 1) + turn(2, 11, 0.25, 0))
        old_watch, _ = life.paths(self.root, "old")
        old_watch.parent.mkdir(parents=True)
        old_watch.write_text(json.dumps(dict(name="old", started=at(1), ended=at(2))))
        prep = dict(state="waiting", run="small", generation="f"*32, started=at(2), jobs=["job-one", "../private"],
                    settings=dict(setup="configured", session="private"), notes="private",
                    prior=[dict(run="aborted", state="cancelled", started=at(0), cancelledAt=at(1)),
                           dict(run="old", state="stale", started=at(1), invalidatedAt=at(2),
                                settings=dict(setup="original"), reason="private")])
        self.entry.update(state="queued", runs={}, done=[], preparation=prep)
        self.queue.write_text(json.dumps(dict(entries=[self.entry],
                                              earlySetup=dict(maxEarlySetups=1, maxPreparedAhead=2,
                                                              paused=True, note="private"))))
        bundle = readers.read_queue_bundle(None, self.root)
        case, queue = bundle["cases"][0][1], bundle["queue"][1]
        for kind, row in (("case", case), ("queue", queue)):
            wire.validator().validate_element(kind, row, forbid_dev_only=True)
            self.assertNotIn("private", json.dumps(row))
            self.assertNotIn(prep["generation"], json.dumps(row))
        self.assertEqual((case["state"], case["settings"]["earlySetup"]), ("queued", "yes"))
        self.assertEqual(queue["earlySetup"], dict(maxEarlySetups=1, maxPreparedAhead=2, paused=True))
        data = case["lifecycle"]
        self.assertEqual([p["state"] for p in data["preparations"]], ["cancelled", "stale", "waiting"])
        self.assertEqual([e["run"] for e in data["executions"]], ["old", "small", "small"])
        self.assertEqual(data["executions"][-1]["status"], "waiting")
        self.assertEqual(data["executions"][-1]["jobs"], ["job-one"])
        self.assertEqual(data["executions"][0]["settingsSource"], "configured")
        self.entry.update(runs={"setup": "small"}, done=["setup-start", "setup-land"])
        prep.update(state="consumed", readyAt=at(12), foregroundAt=at(13), consumedAt=at(14))
        rows = [dict(name="case-a", action="start", time=at(13), run="small")]
        data = life.lifecycle(self.root, self.entry, rows)
        self.assertEqual(sum(e["usd"] or 0 for e in data["executions"]), 1.5)
        self.assertEqual(data["executions"][-1]["status"], "landed")
        self.assertEqual(data["preparations"][-1]["consumedAt"], at(14))
        self.entry["settings"]["earlySetup"] = "no"
        self.queue.write_text(json.dumps(dict(entries=[self.entry])))
        prior = readers.read_queue_bundle(None, self.root)["cases"][0][1]
        self.assertEqual(prior["settings"]["earlySetup"], "no")
        self.assertEqual(prior["lifecycle"]["preparations"], data["preparations"])

    def test_final_pass_keeps_its_own_run_and_domain_model_after_restart(self):
        from viewer_export import LivePublisher, LiveStore, Outbox, new_epoch
        epoch = new_epoch()
        self.watch.write_text(json.dumps(dict(name="small", legs=[dict(started=at(3))])))
        self.turns.write_text(turn(1, 4, 0.25))
        pinned = dict(client="codex", model="astra", session="private", effort="high")
        self.entry.update(state="final", runs=dict(domain="original", review="reviewer", final="small"),
                          done=["domain-start", "review-start", "final-start"],
                          settings=dict(model="changed", review="reviewer-model"),
                          ranWith=dict(final=dict(phase="final", settings=pinned)),
                          finalNote=dict(status="pending", reason="private"))
        self.queue.write_text(json.dumps(dict(entries=[self.entry])))
        case = readers.read_queue_bundle(None, self.root)["cases"][0][1]
        wire.validator().validate_element("case", case, forbid_dev_only=True)
        self.assertNotIn("private", json.dumps(case))
        last, = [e for e in case["lifecycle"]["executions"] if e["phase"] == "final"]
        self.assertEqual((last["run"], last["model"], last["usd"]), ("small", "astra", 0.25))
        for action in ("final-warning", "final-skipped"):
            events = [dict(action=action, name="case-a", time=at(5), why="private")]
            history = life.lifecycle(self.root, self.entry, events)
            self.assertIn(action, [stage["step"] for stage in history["stages"]])
            self.assertNotIn("private", str(history))
        with patch("viewer_export.ledger_reader.read_authority_snapshot") as snapshot, LiveStore(
                self.root / "store", "dev", epoch) as store:
            snapshot.return_value.ledger_path = None
            pub = LivePublisher(repo_root=self.root, watcher_root=self.root,
                                outbox=Outbox(self.root / "out", epoch), live_store=store)
            self.assertTrue(pub.reconcile_watcher_legs(now=at(4)))
            self.assertFalse(pub.reconcile_watcher_legs(now=at(5)))
            running, = pub.build_live_state(as_of=at(5))["running"]
            self.assertEqual((running["phase"], running["model"]), ("final", "astra"))
        landed_entry = dict(self.entry, state="done", done=[*self.entry["done"], "domain-land"])
        landed_final, = [e for e in life.lifecycle(self.root, landed_entry, [])["executions"] if e["phase"] == "final"]
        self.assertEqual(landed_final["status"], "landed")

    def test_early_setup_live_restart_keeps_the_foreground_turn(self):
        from viewer_export import LivePublisher, LiveStore, Outbox, new_epoch
        epoch = new_epoch()
        prep = dict(state="running", run="small", settings=dict(setup="astra"))
        self.entry.update(state="queued", runs={}, done=[], preparation=prep)
        other = dict(name="other", state="domain", runs=dict(domain="other"), done=["domain-start"])
        data = dict(entries=[other, self.entry])
        self.queue.write_text(json.dumps(data))
        with patch("viewer_export.ledger_reader.read_authority_snapshot") as snapshot, LiveStore(
                self.root / "store", "dev", epoch) as store:
            snapshot.return_value.ledger_path = None
            pub = LivePublisher(repo_root=self.root, watcher_root=self.root,
                                outbox=Outbox(self.root / "out", epoch), live_store=store)
            self.assertTrue(pub.reconcile_watcher_legs(now=at(4)))
            self.assertFalse(pub.reconcile_watcher_legs(now=at(5)))
            live = pub.build_live_state(as_of=at(5))
            self.assertEqual((live["turn"]["family"], live["queued"]), ("other", 1))
            # Both legs were observed at restart. Their stream IDs break the tie differently across epochs.
            self.assertCountEqual([(r["entry"], r["phase"]) for r in live["running"]],
                                  [("case-a", "setup"), ("other", "domain")])
            data["deadLetter"] = [data["entries"].pop()]
            self.queue.write_text(json.dumps(data))
            self.assertFalse(pub.reconcile_watcher_legs(now=at(5)))
            self.assertEqual(len(store.active_legs()), 2)
            prep.update(state="cancelled", draining=True)
            self.queue.write_text(json.dumps(data))
            self.assertFalse(pub.reconcile_watcher_legs(now=at(5)))
            self.assertEqual(len(store.active_legs()), 2)
            prep.update(state="ready", draining=False)
            self.queue.write_text(json.dumps(data))
            self.assertTrue(pub.reconcile_watcher_legs(now=at(6)))
            self.assertEqual([leg["phase"] for leg in store.active_legs()], ["domain"])

    def test_frozen_cut_replays_sanitized_evidence(self):
        # The cut must include a setup before the ordinary runs map points at it.
        self.entry.update(state="queued", runs={}, done=[],
                          preparation=dict(state="ready", run="small", started=at(2), readyAt=at(12)))
        self.queue.write_text(json.dumps(dict(entries=[self.entry])))
        self.turns.write_text(turn(1, 3, 1.25, 1))
        expected = life.lifecycle(self.root, self.entry, [])
        folder = self.root / "capture"
        frozen = folder / "watcher"
        (frozen / queue_state.QUEUE).parent.mkdir(parents=True)
        (frozen / queue_state.QUEUE).write_bytes(self.queue.read_bytes())
        cut = dict(line="a" * 40, watermarks={})
        with patch.object(readers, "GitPinned", return_value=None):
            snapshot_cut.freeze_history(SimpleNamespace(repo_root=self.root), self.root, folder, cut)
        (folder / "cut.json").write_text(json.dumps(cut))
        self.assertNotIn("private-session", (frozen / "lifecycle.json").read_text())
        self.watch.unlink()
        self.turns.unlink()
        self.assertEqual(expected, readers.read_queue_bundle(None, frozen)["cases"][0][1]["lifecycle"])
        self.assertEqual(len(cut["watermarks"]), 2)
