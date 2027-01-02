"""Private upgrade, interrupted selection and restoration on disposable jj workspaces."""
import contextlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from factory.briefs import preparation_upgrade as upgrade
import managed_recording
from factory.landing.commit_writer import Authority
from factory.landing import writer_workspace
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost
from build.checks.own_git import setUpModule  # noqa: E402, F401
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))


def fixture_jj(folder, *args):
    subprocess.run(["jj", *args], cwd=folder, check=True, capture_output=True, timeout=10)


class Upgrade(unittest.TestCase):
    def test_changed_inputs_and_protocol_changes_refuse_selection(self):
        host = Mock()
        host.ancestor.return_value = True
        with patch.object(upgrade, "paths", return_value={"verification/jobs/one.json"}):
            with self.assertRaisesRegex(upgrade.Problem, "competing"):
                upgrade.check_files(host, "base", "old", "line", "setup.md")
        with patch.object(upgrade, "paths", return_value={"jobs/pipeline.py"}):
            with self.assertRaisesRegex(upgrade.Problem, "non-setup"):
                upgrade.check_files(host, "base", "old", "line", "setup.md")
        with patch.object(upgrade, "paths", side_effect=[{"own"}, set()]):
            with self.assertRaisesRegex(upgrade.Problem, "private setup file changed"):
                upgrade.check_candidate(host, "old", "line", "candidate", {"own"})

    @cost("tool")
    def test_preview_select_and_restore_preserve_the_private_line(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, JJ_USER="Local", JJ_EMAIL="test@example.invalid",
                                     HOME=str(tmp), JJ_CONFIG=os.devnull))
        root, folder = tmp / "source", tmp / "worker"
        root.mkdir()
        fixture_jj(root, "git", "init", "--colocate")
        (root / "brief.md").write_text("unmodified")
        fixture_jj(root, "describe", "-m", "base")
        fixture_jj(root, "new")
        base = upgrade.run_common.working_parents(root)[0]
        fixture_jj(root, "workspace", "add", "--name", "worker", "--colocate", "-r", "@-", str(folder))
        task = folder / "verification/jobs/test.json"
        task.parent.mkdir(parents=True)
        task.write_text("private")
        fixture_jj(folder, "describe", "-m", "private setup")
        fixture_jj(folder, "new")
        old = upgrade.run_common.working_parents(folder)[0]
        for rel, marker in managed_recording.TOOLS.values():
            target = root / rel
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_text(marker)
        launcher = "llm-dlc/tools/agent_client.py"
        (root / launcher).write_bytes((managed_recording.ROOT / launcher).read_bytes())
        client = root / "factory/clients/agent_client.py"
        client.parent.mkdir(parents=True)
        client.symlink_to("observed_launch")
        fixture_jj(root, "describe", "-m", "redirected client")
        fixture_jj(root, "new")
        redirected = upgrade.run_common.working_parents(root)[0]
        client.unlink()
        client.write_text("observed_launch")
        fixture_jj(root, "describe", "-m", "new toolchain")
        fixture_jj(root, "new")
        line = upgrade.run_common.working_parents(root)[0]
        host = Authority(root)
        with self.assertRaisesRegex(upgrade.Problem, "recording protocol"):
            upgrade.check_files(host, base, old, redirected, "setup.md")
        api = SimpleNamespace(read=lambda _: {}, line=lambda _: line, watcher_root=lambda _: root,
                              single_run=SimpleNamespace(setup_record=lambda _: "setup.md"),
                              person_or_watcher=lambda *_: None, handover_lock=lambda *_: contextlib.nullcontext(),
                              queue_lock=lambda *_: contextlib.nullcontext())
        self.enterContext(patch.object(host, "ref", return_value=line))
        self.enterContext(patch.object(writer_workspace, "configured", return_value=host))
        p = dict(run="test", generation="a"*32, workspace="worker", input="b"*64, base=base)
        info = dict(session="stable", setup={"record":"setup.md"}, launchIntent="one", legs=[{}])
        run = SimpleNamespace(folder=folder)
        self.enterContext(patch.object(upgrade, "stopped", return_value=(dict(copy="brief.md"), p, run, info, host)))
        args = SimpleNamespace(upgrade="task", rollback_upgrade=None, preview=True, confirm=None)
        plan = upgrade.command(api, root, args)
        self.assertEqual((plan["jobs"], plan["previous"], plan["target"]), (1, old, line))
        self.assertFalse(upgrade.receipt(root, p).exists())
        args.preview = False
        with self.assertRaisesRegex(upgrade.Problem, "preview"):
            upgrade.command(api, root, args)
        args.confirm = plan["confirm"]
        selected = upgrade.command(api, root, args)["selected"]
        self.assertEqual(upgrade.evidence_base(root, p, selected), line)
        self.assertFalse(managed_recording.capabilities(folder))
        self.assertEqual(task.read_text(), "private")
        self.assertEqual(upgrade.run_common.working_parents(root), [line])
        args.upgrade, args.rollback_upgrade, args.preview = None, "task", True
        back = upgrade.command(api, root, args)
        args.confirm, args.preview = back["confirm"], False
        info["legs"].append({})
        with self.assertRaisesRegex(upgrade.Problem, "changed"):
            upgrade.command(api, root, args)
        info["legs"].pop()
        self.assertEqual(upgrade.command(api, root, args)["selected"], old)
        self.assertEqual(upgrade.run_common.working_parents(folder), [old])
        self.assertTrue(managed_recording.capabilities(folder))
        self.assertEqual(task.read_text(), "private")
