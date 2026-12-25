"""Disclosure from a private producer through an actual local checkpoint."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from factory.landing import commit_writer
from test_checkpoint import Sandbox

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class PrivateHistory(Sandbox):
    @cost("tool")
    def test_ordinary_checkpoint_would_include_an_unqualified_intermediate_commit(self):
        self.bootstrapped()
        marker = "synthetic-private-" + "before-review"
        path = "verification/projects/synthetic/plan.json"
        private = self.commit("Draft plan", {path: json.dumps({"claim": marker})})
        end = self.commit("Replace plan", {path: "{}"})
        status, _, err = self.run_checkpoint("--rev", end)
        self.assertEqual(status, 0, err)
        old = subprocess.check_output(["git", "-C", self.remote, "show", "develop~1:" + path])
        self.assertIn(marker.encode(), old)
        self.assertNotEqual(private, end)


class Guarded(Sandbox):
    def setUp(self):
        super().setUp()
        import publication_guard
        self.base = self.bootstrapped()
        self.a = commit_writer.Authority(self.root)
        self.a.initialize(self.base, "synthetic-disclosure")
        with self.a.ledger() as ledger:
            self.a.reconcile(ledger)
        self.g = self.enterContext(publication_guard.rehearsal(self.a, self.base))

    @cost("tool")
    def test_local_hold_impact_uses_only_the_authorized_public_selection(self):
        import hold_impact

        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.root.parent / "xdg")}))
        def git(*args):
            return subprocess.check_output(["git", "-C", self.root, *args])
        for branch in ("develop", "main"):
            git("update-ref", f"refs/remotes/origin/{branch}", self.base)
        before = git("show-ref")
        with mock.patch.object(commit_writer.Authority, "transaction", side_effect=AssertionError("changed refs")), \
                mock.patch.object(commit_writer.Authority, "ledger", side_effect=AssertionError("opened a writable ledger")):
            report = hold_impact.report(self.root, compare=True)
            self.assertEqual(report["checkpoint"]["selection"], "public")
            with self.assertRaisesRegex(hold_impact.Unavailable, "public selection"):
                hold_impact.report(self.root, compare=True, rev="HEAD")
            self.assertEqual(git("show-ref"), before)
        self.admit({"fixture": "unprojected"})
        with self.assertRaisesRegex(hold_impact.Unavailable, "public selection"):
            hold_impact.report(self.root, compare=True)
        self.assertEqual(hold_impact.report(self.root)["checkpoint"]["state"], "stale")

    def admit(self, files=None):
        pin = self.commit("Unapproved description", files)
        old = self.a.ref(commit_writer.LINE)
        request = self.a.request("fixture/" + pin, old, pin, producer="synthetic")
        receipt = self.a.admit(request["attempt"], lambda *_: {"changedPaths": request["paths"], "bindings": []})
        self.assertEqual(receipt["state"], "accepted")
        with self.a.ledger() as ledger:
            self.a.reconcile(ledger)
        return pin

    def source(self, pin, *, path="doc.md", data=b"visible", decision="clear", dependencies=(), scope=None):
        return self.g.register(scope or path, producer="source", pin=pin, kind="source",
                               inputs={path: hashlib.sha256(data).hexdigest()}, outputs={path: data},
                               contributors=["author"], answers={"author": decision}, dependencies=dependencies)

    def decide(self, unit, action, **kw):
        with mock.patch("factory.base.person.at_terminal", return_value=True):
            self.g.decide(unit, action, generation=self.g.view()["generation"], reason="synthetic", **kw)

    @cost("tool")
    def test_private_history_and_shared_transcript_stay_out_of_public_clone(self):
        marker = "private-shared-marker"
        draft = self.admit({"doc.md": "visible", "opaque": marker})
        private = self.admit({"opaque": "new"})
        self.source(draft)
        public = self.g.project()["commit"]
        self.assertNotIn(public, [draft, private, self.base])
        self.assertEqual(self.a.ref(public + "^"), self.base)
        self.assertEqual(self.a.ref(commit_writer.LINE), private)
        self.assertEqual(self.a.call("show", public + ":doc.md"), b"visible")
        self.assertEqual(self.run_checkpoint("--rev", private)[0], 1)
        import checkpoint
        from factory.older import sync
        with self.assertRaisesRegex(ValueError, "authorized public"):
            checkpoint.reviewable(sync.services(), None, private)
        self.assertEqual(checkpoint.reviewable(sync.services(), None, "public"), ({}, []))
        status, out, err = self.run_checkpoint("--rev", "public")
        self.assertEqual(status, 0, err + out)
        self.assertEqual(self.remote_ref(), public)
        self.assertTrue(self.g.view()["paths"]["doc.md"]["gitAvailable"])
        self.assertEqual(self.run_checkpoint("--rev", "public")[0], 0)
        clone = Path(self.tmp.name) / "reader"
        subprocess.run(["git", "clone", "-q", "--no-local", "-b", "develop", self.remote, clone], check=True)
        self.assertEqual((clone / "doc.md").read_bytes(), b"visible")
        self.assertFalse((clone / "opaque").exists())
        for pin in (private, draft):
            self.assertNotEqual(subprocess.run(["git", "-C", clone, "cat-file", "-e", pin], capture_output=True).returncode, 0)

    @cost("tool")
    def test_freshness_replay_and_permanent_withdrawal(self):
        import publication_guard
        pin = self.admit({"doc.md": "visible", "copy": "visible"})
        u = self.source(pin)
        self.source(pin, path="copy", dependencies=[u])
        view = self.g.project()
        data = {"segment": b"visible"}
        dest = "viewer/test"
        signed = self.g.authorize(dest, data, generation=view["generation"], commit=view["commit"])
        release = mock.Mock()
        for destination, outputs in [(dest, {"segment": b"changed"}), ("viewer/other", data)]:
            with self.assertRaises(ValueError):
                self.g.egress(signed, destination, outputs, release)
        with self.assertRaises(ValueError):
            self.g.egress({**signed, "signature": "ff" * 64}, dest, data, release)
        release.assert_not_called()
        with self.assertRaises(ValueError):
            with mock.patch("factory.base.person.at_terminal", return_value=False):
                self.g.decide(u, "release", generation=1, reason="test")
        self.decide(u, "coordinate", follow_up="2027-01-01")
        with self.assertRaises(ValueError):
            self.g.egress(signed, dest, data, release)
        self.assertEqual(self.g.project()["commit"], self.base)
        self.source(pin)
        resumed = publication_guard.current(self.root / "lib")
        self.assertEqual(resumed.project()["paths"], {})
        self.decide(u, "release")
        view = resumed.project()
        self.assertEqual(set(view["paths"]), {"doc.md", "copy"})
        signed = resumed.authorize(dest, data, generation=view["generation"], commit=view["commit"])
        for _ in range(2):
            resumed.egress(signed, dest, data, release)
        release.assert_called_once()
        self.decide(u, "withdraw")
        self.assertEqual(self.g.project()["paths"], {})
        with self.assertRaisesRegex(ValueError, "withdrawal"):
            self.decide(u, "release")
        self.g.pause()
        self.assertFalse(self.g.view()["active"])
        self.assertTrue(publication_guard.protected(self.root))

    @cost("tool")
    def test_a_killed_git_blocks_neither_the_next_landing_nor_the_guard(self):
        self.source(self.admit({"doc.md": "visible"}))
        hook = self.root / ".git/hooks/reference-transaction"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text('#!/bin/sh\n[ "$1" = prepared ] && grep -q refs/itl/writer/v1/public && kill -9 $PPID\nexit 0\n')
        hook.chmod(0o755)
        with mock.patch.object(commit_writer, "LEFT_OVER", 0):
            with self.assertRaisesRegex(commit_writer.WriterError, "exit status -9"):
                self.g.project()
            hook.unlink()
            self.admit({"next.md": "x"})
            self.assertTrue(self.g.project()["active"])

    @cost("tool")
    def test_exact_commit_requires_explicit_metadata_and_all_paths(self):
        pin = self.admit({"doc.md": "visible"})
        self.source(pin)
        raw = self.a.call("cat-file", "commit", pin)
        self.g.register("header", producer="writer_commit", pin=pin, kind="commit",
                        inputs={"commit": hashlib.sha256(raw).hexdigest()}, outputs={"commit": raw},
                        contributors=["author"], answers={"author": "clear"})
        self.assertEqual(self.g.project()["commit"], pin)

    @cost("tool")
    def test_damaged_package_isolated_from_unrelated_clearance(self):
        pin = self.admit({"doc.md": "visible", "second": "visible"})
        u = self.source(pin)
        self.source(pin, path="second")
        self.assertEqual(len(self.g.project()["paths"]), 2)
        with mock.patch.object(self.g, "open", side_effect=AssertionError("reopened unchanged bytes")):
            self.g.project()
        sealed = self.g.packages / u
        data = sealed.read_bytes()
        self.assertNotIn(b"visible", data)
        sealed.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        self.assertEqual(set(self.g.project()["paths"]), {"second"})
        self.assertEqual(self.g.view()["commit"], self.g.project()["commit"])
        # Vault rejects non-hex unit names and symlinks; tree refuses blob-over-directory replacement.
        from publication_guard import projection
        with self.assertRaisesRegex(ValueError, "unit identity"):
            self.g.renderer().open(self.g.packages, "../escape")
        link = self.g.packages / ("a" * 64)
        link.symlink_to(sealed)
        with self.assertRaisesRegex(ValueError, "damaged"):
            self.g.renderer().open(self.g.packages, "a" * 64)
        dir_pin = self.admit({"sub/file.txt": "nested"})
        with self.assertRaisesRegex(ValueError, "directory"):
            projection.tree(self.a, dir_pin, {"sub": b"100644 blob " + ("0" * 40).encode()})


    @cost("tool")
    def test_missing_contributor_preemptive_concern_and_repeated_delivery(self):
        import disclosure
        pin = self.admit({"doc.md": "visible"})
        self.g.concern("doc.md", "check other evidence", cause="first")
        uid = self.source(pin, decision="pending")
        self.assertEqual(self.g.worklist()[0]["state"], "held")
        with self.assertRaisesRegex(ValueError, "missing"):
            self.decide(uid, "release")
        self.source(pin)
        self.assertEqual(self.g.project()["commit"], self.base)
        with mock.patch("factory.base.person.at_terminal", return_value=True):
            folder = Path(self.tmp.name) / "preview"
            preview = disclosure.run(self.root, ["preview", uid, "--to", str(folder)])
            self.assertEqual((folder / "doc.md").read_bytes(), b"visible")
            self.assertEqual(preview["state"], "held")
            args = ["release", uid, "--generation", str(preview["generation"]), "--reason", "synthetic"]
            disclosure.run(self.root, args)
            with self.assertRaisesRegex(ValueError, "stale"):
                disclosure.run(self.root, args)
        self.g.concern("doc.md", "check other evidence", cause="first")
        self.assertIn("doc.md", self.g.project()["paths"])
        self.g.concern("doc.md", "prohibited", withdrawn=True)
        self.assertEqual(self.g.project()["commit"], self.base)

    @cost("tool")
    def test_trace_needs_its_own_permit_and_revocation_fences_old_delivery(self):
        import gzip
        from factory.older import sync
        import trace_uploader
        text = b"synthetic trace"
        sha = hashlib.sha256(text).hexdigest()
        addr = "raw-traces/exercise/" + sha + ".jsonl.gz"
        folder = Path(self.tmp.name) / "cdn"
        data = gzip.compress(text, mtime=0)
        path = Path(self.tmp.name) / "object.gz"
        path.write_bytes(data)
        with mock.patch.object(sync, "cdn_folder", return_value=folder):
            def permit(content):
                self.g.register("cut", producer="trace", pin=self.base, inputs={"cut": sha}, outputs={addr: content},
                                contributors=["exercise"], answers={"exercise": "clear"}, kind="trace")
                return self.g.project()

            # No private payload work until this address has its own release decision.
            with self.assertRaisesRegex(ValueError, "clearance"):
                trace_uploader.put_log(sync.services(), addr, path.with_name("absent.gz"), client=None)
            corrupt = Path(self.tmp.name) / "corrupt.gz"
            corrupt.write_bytes(b"not-a-gzip-stream")
            permit(corrupt.read_bytes())
            with self.assertRaisesRegex(ValueError, "corrupt or invalid gzip"):
                trace_uploader.put_log(sync.services(), addr, corrupt, client=None)
            with self.assertRaisesRegex(ValueError, "clearance"):
                trace_uploader.put_log(sync.services(), addr, path, client=None)
            view = permit(data)
            signed = self.g.authorize("viewer/test", {"one": b"safe"}, generation=view["generation"],
                                      commit=view["commit"])
            trace_uploader.put_log(sync.services(), addr, path, client=None)
            self.assertEqual((folder / addr).read_bytes(), data)
            self.a.set_mode("paused")
            self.a.set_mode("active")
            with self.assertRaises(ValueError):
                self.g.egress(signed, "viewer/test", {"one": b"safe"}, self.fail)


    @cost("tool")
    def test_no_stale_send_or_reactivation_by_an_interrupted_ack(self):
        from publication_guard.gates import acknowledge
        pin = self.admit({"doc.md": "visible"})
        uid = self.source(pin)
        view = self.g.project()
        signed = self.g.authorize("viewer/test", {"one": b"safe"}, generation=view["generation"],
                                  commit=view["commit"])
        self.admit({"doc.md": "late"})
        with self.assertRaises(ValueError):
            self.g.egress(signed, "viewer/test", {"one": b"safe"}, self.fail)
        self.decide(uid, "hold")
        acknowledge(self.g, self.base, view["commit"])
        self.assertFalse(self.g.view()["active"])
        held = next(r for r in self.g.worklist() if r["unit"] == uid)
        self.assertTrue(held["priorExposure"])
        self.assertEqual(self.g.project()["paths"], {})

    @cost("tool")
    def test_restore_paused_needs_separate_custody_and_keeps_both_heads(self):
        import os
        import publication_guard
        from factory.services import writer_recovery
        pin = self.admit({"doc.md": "visible", "sibling": "visible"})
        unit = self.source(pin)
        self.source(pin, path="sibling", decision="doubt")
        public = self.g.project()["commit"]
        self.a.set_mode("paused")
        backup = Path(self.tmp.name) / "private-backup"
        writer_recovery.backup(self.a, backup)
        dest = Path(self.tmp.name) / "restore"
        subprocess.run(["git", "init", "-q", dest], check=True)
        cold = commit_writer.Authority(dest)
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(dest.parent / "cold-archive")}):
            writer_recovery.restore(cold, backup)
        restored = publication_guard.current(dest)
        self.assertEqual(cold.ref(commit_writer.LINE), pin)
        self.assertFalse(restored.view()["active"])
        self.assertEqual(restored.view()["commit"], public)
        row = next(r for r in restored.worklist() if r["unit"] == unit)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            restored.open(row)
        with restored.custody(self.g.renderer()):
            self.assertEqual(restored.open(row), {"doc.md": b"visible"})
        self.assertIn("held", {r["state"] for r in restored.worklist()})

    @cost("tool")
    def test_three_cases_share_one_session_and_only_cleared_content_leaves(self):
        import gzip
        from time import perf_counter
        import finding_disclosure
        from test_finding_disclosure import example
        from viewer_export import disclosure, wire

        destination = Path(self.tmp.name) / "viewer"
        timings = {}

        def measure(label, action):
            start = perf_counter()
            result = action()
            timings[label] = round(perf_counter() - start, 4)
            return result

        def publish(phase, expected):
            result = disclosure.rehearsal(destination, self.root, phase=phase)
            seed = wire.load_seed_dir(Path(result["snapshot"]))
            self.assertEqual(seed.source["sha"], self.base)
            keys = {r.key for r in seed.rows if r.type == "change"}
            self.assertEqual(keys, {f"pr:github.com/acme/widgets#{n}" for n in expected})
            for folder in (Path(result["snapshot"]), Path(result["outbox"])):
                contents = b"".join(p.read_bytes() for p in folder.rglob("*") if p.is_file())
                for marker in (b"mixed-session-only", b"private-note", b"private-metric", b"draft-queue"):
                    self.assertNotIn(marker, contents)
                if 3 not in expected:
                    self.assertNotIn(b"GuardMarker_3", contents)

        measure("firstLiveAndSnapshot", lambda: publish("domain", set()))
        cases = []
        for n in (1, 2, 3):
            folder, manifest, snapshot, confirmation = example(
                self.root, pr=n, refuted=n != 1, marker="GuardMarker_" + str(n))
            initial = finding_disclosure.assess(self.root, folder, manifest, snapshot)
            self.assertEqual(bool(initial.triggers), n != 1)
            answer = initial.template()
            answer.update(decision="doubt" if n == 3 else "clear", reason="Synthetic safety answer",
                          checks=dict.fromkeys(answer["checks"], "clear"))
            cases.append(finding_disclosure.assess(self.root, folder, manifest, snapshot, answer, confirmation))

        private = measure("privateAdmission", lambda: self.admit({
            "llm-dlc/loops/queue-journal/synthetic.json": '"draft-queue"',
            "generated/private.txt": "GuardMarker_3", "notes.md": "private-note",
            "derived/metrics.json": '"private-metric"'}))
        def qualify():
            units = [item.register(self.g, private) for item in cases]
            raw = b"mixed-session-only GuardMarker_1 GuardMarker_2 GuardMarker_3"
            sha = hashlib.sha256(raw).hexdigest()
            self.g.register("mixed", producer="trace", pin=private, inputs={"cut": sha},
                            outputs={"raw-traces/synthetic/" + sha + ".jsonl.gz": gzip.compress(raw, mtime=0)},
                            contributors=["trace"], answers={"trace": "pending"}, dependencies=units, kind="trace")
            self.g.project()
            return units
        units = measure("qualificationToProjection", qualify)
        measure("projectionToOutboxWithIndependentSnapshot", lambda: publish("review", {1, 2}))
        self.assertEqual({r["state"] for r in self.g.worklist()}, {"held", "pending", "clear"})
        self.assertIn("generated/private.txt", self.g.outstanding()["unassigned"])
        self.assertNotIn("GuardMarker_3", self.a.call("log", "--format=%B", "-p", self.g.view()["commit"]).decode())
        measure("selectedRelease", lambda: self.decide(units[2], "release"))
        measure("releaseToOutboxWithIndependentSnapshot", lambda: (self.g.project(), publish(None, {1, 2, 3})))
        self.assertEqual(self.a.ref(commit_writer.LINE), private)
        self.assertEqual(len([r for r in self.g.worklist() if r["state"] == "pending"]), 1)
        gen = self.g.view()["generation"]
        measure("duplicateAnswer", lambda: cases[0].register(self.g, private))
        self.assertEqual(self.g.view()["generation"], gen)
        if getattr(self, "export_to", None):
            # An opt-in copy of the authorized batches for the other repository's local collector.
            # Keep the key, writer, raw inputs, queues, private stage and per-snapshot audit local.
            import shutil
            result, output, error = measure("localCheckpoint", lambda: self.run_checkpoint("--rev", "public"))
            self.assertEqual(result, 0, error + output)
            linked = measure("linkUpdate", lambda: disclosure.rehearsal(destination, self.root, phase=None))
            self.assertEqual(linked["records"]["status"], "emitted")
            self.decide(units[2], "withdraw")
            self.g.project()
            dropped = measure("withdrawalUpdate", lambda: disclosure.rehearsal(destination, self.root, phase=None))
            self.assertNotIn(b"GuardMarker_3", (Path(dropped["snapshot"]) / "rows.ndjson").read_bytes())
            epoch = dropped["epoch"]
            ready = Path(dropped["outbox"]) / epoch / "ready"
            shutil.copytree(ready, self.export_to / epoch / "ready")
        self.measurements = timings


class ProtectedPromotion(unittest.TestCase):
    @cost("tool")
    def test_private_writer_receipt_and_public_promotion_are_independent(self):
        from publication_guard import rehearsal
        from test_writer_workflows import Outage
        host = Outage(self, baseline_files={"doc.md": "Public fixture"})
        with rehearsal(host.authority, host.base) as guard:
            _, receipt, _ = host.producer("independent", host.base)
            pin = receipt["after"]
            data = b"independent\n"
            selection = dict(pin=pin, approved={"independent.txt": hashlib.sha256(data).hexdigest()},
                             answer="clear", reason="Independent contributor's ordinary documentation")
            with self.assertRaisesRegex(ValueError, "producer"):
                guard.independent_source(receipt["submission"], producer="someone-else", **selection)
            guard.independent_source(receipt["submission"], producer=receipt["producer"], **selection)
            head = guard.project()["commit"]
            self.assertNotEqual(head, pin)
            status, out, err = host.fixture.run_checkpoint("--rev", "public")
            self.assertEqual(status, 0, err + out)
            self.assertEqual(host.fixture.run_release("--rev", pin)[0], 1)
            code, out, err = host.fixture.run_release("--rev", "public-develop")
            self.assertEqual(code, 0, err + out)
            self.assertEqual(subprocess.check_output(
                ["git", "-C", host.fixture.remote, "rev-parse", "refs/heads/main"], text=True).strip(), head)
            self.assertEqual(host.fixture.remote_tag(head)[0], head)
            self.assertEqual(host.fixture.puts, [])
            self.assertEqual(host.authority.ref(commit_writer.LINE), pin)


def replay():
    """Run the shared-session regression and retain only its authorized batches on private scratch."""
    import os
    import tempfile
    cache = Path.home() / ".cache/in-the-loop"
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = Path(tempfile.mkdtemp(prefix="local-publication-", dir=cache))
    exercise = Guarded("test_three_cases_share_one_session_and_only_cleared_content_leaves")
    exercise.export_to = target
    with mock.patch.dict(os.environ, {"TMPDIR": str(cache)}), mock.patch.object(tempfile, "tempdir", str(cache)):
        exercise.debug()
    print(json.dumps({"outbox": str(target), "seconds": exercise.measurements}, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--rehearse"]:
        replay()
    else:
        unittest.main()
