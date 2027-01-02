"""Managed recording controls in an isolated operator home."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import managed_recording as m

sys.path.append(str(m.ROOT / "engine/python"))
import factory_launch


class Recording(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, "home", return_value=self.temp))
        self.root = self.temp / "integration"
        self.root.mkdir()
        self.bin = self.temp / "itl"
        self.bin.write_bytes(b"fixture")
        self.bin.chmod(0o700)
        self.directory = m.private(m.home(self.root), create=True)
        m.private(self.directory / "attempts", create=True)
        self.config = dict(root=str(self.root), schema=m.SCHEMA, enabled=True, required=True, keeper=True,
                           binary=str(self.bin), sha256=m.pin(self.bin), journalWrite=False, attempts=True,
                           briefs=["chosen"], preparations=["setup"], all=False)
        self.owner = dict(entry="setup", earlySetup=dict(run="private", generation="a"*32, family="setup"))
        self.ambient = dict(ITL_EVENT_INVOCATION="stale", ITL_EVENT_CLI="stale", ITL_EVENT_LEGS="stale",
                            AGENT_CLIENT_ITL_JOURNAL_WRITE="stale", ITL_EVENT_INPUT="stale", PATH="/bin")

    def save(self, **extra):
        m.write(self.directory / "policy.json", {**self.config, **extra})

    def select(self, queue=None, **opts):
        return m.select(self.root, queue, environ=self.ambient, **opts)

    def test_explicit_selection_covers_continuations_without_borrowing_parent_context(self):
        self.assertEqual(self.select().env, self.ambient)
        self.save()
        for target in (self.owner, dict(entry="chosen")):
            got = self.select(target, folder=m.ROOT)
            got.require()
            self.assertEqual(got.env["ITL_EVENT_LEGS"], str(self.bin))
            self.assertTrue(got.describe()["roster"])
            self.assertEqual(got.describe()["workerFeatures"], dict.fromkeys(m.FEATURES, True))
            for k in ("ITL_EVENT_CLI", "ITL_EVENT_INVOCATION", "ITL_EVENT_INPUT", m.GRANT):
                self.assertNotIn(k, got.env)
        self.assertEqual(self.select(dict(entry="setup")).env, {"PATH": "/bin"})
        env = self.select(keeper=True).env
        self.assertEqual(env["ITL_EVENT_CLI"], str(self.bin))
        self.assertNotIn("ITL_EVENT_LEGS", env)
        self.assertNotIn("ITL_EVENT_INVOCATION", env)
        self.save(enabled=False)
        self.assertEqual(self.select(self.owner).env, {"PATH": "/bin"})

    def test_old_worker_is_visible_and_a_required_recording_stops_before_dispatch(self):
        self.save(required=False)
        selected = self.select(self.owner, folder=self.root)
        self.assertIn("loop", selected.gap)
        selected.require()
        self.save()
        with self.assertRaises(m.Problem):
            self.select(self.owner, folder=self.root).require()
        # A review can inherit a domain head that predates optional features.
        for rel, marker in m.TOOLS.values():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(marker)
        old = self.select(dict(entry="chosen", phase="review"), folder=self.root)
        old.require()
        self.assertEqual(old.describe()["workerFeatures"], dict.fromkeys(m.FEATURES, False))
        loop = m.TOOLS["compactions"][0]
        for rel in ("llm-dlc/tools/loop-common.sh", loop, m.RECORDERS[loop]):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((m.ROOT / rel).read_bytes())
        mixed = self.select(self.owner, folder=self.root)
        mixed.require()
        self.assertEqual({k for k, v in mixed.features.items() if v}, {"loopResults", "claudeProgress"})
        self.assertFalse(any(old.features.values()))
        link = self.root / "llm-dlc/tools/loop-common.sh"
        link.unlink()
        link.symlink_to(m.ROOT / "llm-dlc/tools/loop-common.sh")
        self.assertFalse(any(m.worker_features(self.root).values()))
        self.save(journalWrite=True)
        self.assertEqual(self.select(self.owner).env[m.GRANT], str(self.bin))
        self.bin.write_bytes(b"changed")
        self.assertNotIn("ITL_EVENT_LEGS", self.select(self.owner).env)
        with self.assertRaises(m.Problem):
            self.select(self.owner).require()

    def test_recording_checks_the_launcher_and_each_declared_tool_path(self):
        for rel, marker in m.TOOLS.values():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(marker)
        launcher = self.root / "llm-dlc/tools/agent_client.py"
        client = self.root / "factory/clients/agent_client.py"
        self.assertEqual(m.capabilities(self.root), [])  # legacy worker
        launcher.write_bytes((m.ROOT / "llm-dlc/tools/agent_client.py").read_bytes())
        self.assertEqual(m.capabilities(self.root), ["clients"])
        client.parent.mkdir(parents=True)
        client.symlink_to(m.ROOT / "factory/clients/agent_client.py")
        self.assertEqual(m.capabilities(self.root), ["clients"])
        client.unlink()
        client.write_text("observed_launch")
        self.assertEqual(m.capabilities(self.root), [])
        moved = self.root / m.CLIENT_PLACE
        moved.parent.mkdir(parents=True)
        for place, text, missing in ((m.CLIENT_PLACE, "observed_launch", []), (m.CLIENT_PLACE, "", ["clients"]),
                                     ("build/elsewhere/agent_client.py", "observed_launch", ["clients"])):
            with self.subTest(place=place, text=text):
                client.write_text(f'"""Moved to {place}. This file keeps the old name working."""\n')
                moved.write_text(text)
                self.assertEqual(m.capabilities(self.root), missing)
        client.write_text("observed_launch")
        rel, marker = m.TOOLS["compactions"]
        target = self.root / m.RECORDERS[rel]
        target.parent.mkdir(parents=True, exist_ok=True)
        (self.root / rel).write_text(f'"""Moved to {m.RECORDERS[rel]}. This file keeps the old name working."""\n')
        self.assertEqual(m.capabilities(self.root), ["compactions"])
        target.write_text(marker + ' "LoopTurnResult"')
        (launcher.parent / "loop-common.sh").write_text("recording.result(")
        self.assertEqual(m.capabilities(self.root), [])
        self.assertTrue(m.worker_features(self.root)["loopResults"])
        self.assertIn(m.RECORDERS[rel], m.WORKER_SOURCES)
        (self.root / rel).write_text('"""Moved to unrelated.py."""\n')
        self.assertEqual(m.capabilities(self.root), ["compactions"])
        self.assertFalse(m.worker_features(self.root)["loopResults"])
        (self.root / rel).write_text(marker)
        for name in ("jobs", "batch", "attempts", "events"):
            with self.subTest(name=name):
                path = self.root / m.TOOLS[name][0]
                other = launcher.parent / path.name
                path.rename(other)
                self.assertEqual(m.capabilities(self.root), [name])
                other.rename(path)
        launcher.unlink()
        self.assertEqual(m.capabilities(self.root), ["clients"])
        launcher.symlink_to(m.ROOT / "llm-dlc/tools/agent_client.py")
        self.assertEqual(m.capabilities(self.root), ["clients"])

    def test_a_redirected_policy_cannot_set_a_recorder(self):
        self.save()
        (self.directory / "policy.json").rename(self.temp / "old")
        (self.directory / "policy.json").symlink_to(self.temp / "old")
        self.assertEqual(self.select(self.owner).gap, "unreadable-policy")
        self.assertNotIn("ITL_EVENT_LEGS", self.select(self.owner).env)

    def test_keeper_applies_selected_environment_to_resolution_and_collection(self):
        from factory.briefs import queue_keeping
        self.save()
        with patch.object(queue_keeping.subprocess, "run") as call:
            for verb in ("resolve", "collect"):
                queue_keeping.pipeline(self.root, verb)
                self.assertEqual(call.call_args.kwargs["env"]["ITL_EVENT_CLI"], str(self.bin))
        self.assertFalse(m.home(self.root / "other").exists())


    def test_registered_stream_keeps_the_original_cut_when_the_worker_is_retired(self):
        from types import SimpleNamespace
        import recording_archive as archive
        worker = self.temp / "worker"
        worker.mkdir()
        (worker / ".git").touch()
        owner = SimpleNamespace(root=self.root, name="worker", folder=worker,
                                read=lambda: dict(queue=self.owner, session="one"))
        controller = dict(run="worker", session="one", entry="setup")
        history = SimpleNamespace(executable=str(self.bin), inspect=lambda *a, **kw: {"data":controller},
                                  changes=lambda **kw: {"head":"f"*64}, read=lambda **kw: [])
        path = archive.begin(owner, history, "b"*32, None, m.Selection({}))
        cut = dict(copy="first", head="1"*64, throughUTC=archive.now())
        with patch.object(archive, "Events", return_value=history), patch.object(archive, "_capture", return_value=cut):
            archive.seal(self.root, path, ended=True)
            cut.update(head="f"*64, copy="retirement")
            archive.preserve(self.root, worker)
        row = m.read(path)
        self.assertEqual((row["copy"], row["retirement"]["copy"], row["selections"]), ("first", "retirement", 0))
        (worker / ".git").rename(worker / "old")
        (worker / ".git").touch()
        with self.assertRaisesRegex(ValueError, "replaced"):
            archive.seal(self.root, path)

    def test_missing_or_corrupt_cut_cannot_approve_retirement(self):
        import recording_archive as archive
        from unittest.mock import Mock
        worker = self.temp / "worker"
        worker.mkdir()
        (worker / ".git").touch()
        path = self.directory / "legs" / ("a"*32 + ".json")
        m.write(path, dict(schema="managed-leg/v1", binding=path.stem, stream=archive.attempt_roster.stream_id(worker),
                           folder=str(worker), binary=str(self.bin), sha256=m.pin(self.bin), utc="today",
                           head="1"*64, copy=str(self.temp/"foreign")))
        history = Mock()
        history.changes.return_value = {"head":"1"*64}
        with patch.object(archive, "Events", return_value=history), self.assertRaises(ValueError):
            archive.preserve(self.root, worker)


class AgentsOwnTools(unittest.TestCase):
    """What an agent starts records for its session, without a wrapper around the command."""

    def test_only_a_recorded_agent_adds_a_recorder_and_a_chosen_one_stays(self):
        def joined(answer, path="/tools/itl", output=b"a" * 32 + b"\n", **env):
            with patch.dict(os.environ, env, clear=True), patch("shutil.which", return_value=path), \
                    patch("subprocess.run", return_value=Mock(returncode=answer, stdout=output)) as asked:
                factory_launch.join("/project")
                return dict(os.environ), asked.call_count
        self.assertEqual(joined(0), (dict(ITL_EVENT_CLI="/tools/itl", ITL_EVENT_ATTEMPTS="1"), 1))
        self.assertEqual(joined(2), ({}, 1))
        self.assertEqual(joined(0, ITL_EVENT_INPUT="chosen"), (dict(ITL_EVENT_INPUT="chosen"), 0))

        for path in ["./itl", "/project/bin/itl"]:
            self.assertEqual(joined(0, path=path), ({}, 0))
        for output in (b"", b"unknown command", b"a" * 31):
            self.assertEqual(joined(0, output=output), ({}, 1))
        for env in ({"ITL_HOOKS": "off"}, {"ITL_UNDER_TEST": "1"}):
            self.assertEqual(joined(0, **env), (env, 0))

    def test_the_runner_is_read_behind_its_old_name_and_only_at_its_own_place(self):
        sources = {rel: marker.encode() for rel, marker in m.TOOLS.values()}
        sources["jobs/batch.py"] = b'#!/usr/bin/env python3\n"""Moved to build/jobs/batch.py. This file keeps the old name working."""\n'
        asked = lambda: m.missing_tools(lambda rel: sources.get(rel, b""))
        self.assertEqual(asked(), ["batch"])    # the old name leads to nothing
        sources["build/jobs/batch.py"] = b"observe_batch"
        self.assertEqual(asked(), [])
        sources["jobs/batch.py"] = sources["jobs/batch.py"].replace(b"build/jobs/batch", b"build/jobs/other")
        self.assertEqual(asked(), ["batch"])
        self.assertLessEqual({"build/jobs/pipeline.py", "build/jobs/batch.py", "build/jobs/attempt_roster.py"}, set(m.WORKER_SOURCES))

    def test_every_tool_asks_before_it_starts_and_the_runner_belongs_to_nobody(self):
        class Asked(Exception):
            pass

        for command in ("jobs/pipeline.py submit", "jobs/pipeline.py run", "verification/pipeline.py submit",
                        "verification/pipeline.py run", "llm-dlc/tools/sync.py commit",
                        "llm-dlc/tools/brief_queue.py intake", "llm-dlc/tools/project_plan.py", "llm-dlc/tools/merge_discovery.py",
                        "lib/tools/test_costs.py"):
            tool, *arguments = command.split()
            # With --help, a tool that forgets to ask still starts nothing here.
            with self.subTest(command), patch.dict(os.environ), patch.object(sys, "argv", [tool, *arguments, "--help"]), \
                    patch.object(sys, "path", [str((m.ROOT / tool).parent), *sys.path]), \
                    patch.object(factory_launch, "join", side_effect=Asked) as join:
                os.environ.pop("ITL_HOOKS", None)
                with self.assertRaises(Asked):
                    runpy.run_path(str(m.ROOT / tool), run_name="__main__")
                join.assert_called_once_with(m.ROOT)
                self.assertEqual(os.environ.get("ITL_HOOKS"), "off" if arguments == ["run"] else None)
                if tool != "llm-dlc/tools/sync.py":  # that one could take a lock here
                    # A copy without the recorder prints its help all the same.
                    with patch.dict(sys.modules, factory_launch=None), redirect_stdout(StringIO()), redirect_stderr(StringIO()), \
                            self.assertRaises(SystemExit):
                        runpy.run_path(str(m.ROOT / tool), run_name="__main__")
