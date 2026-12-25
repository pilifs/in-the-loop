"""Only compact references from the selected managed recorder may reach the writer."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.landing import commit_origin


class Managed(unittest.TestCase):
    def test_managed_capture_never_upgrades_an_attempt_to_a_call(self):
        caller = dict(version=1, basis="managed-attempt", client="codex", gap="turn-unavailable", offset=12,
                      journal="1" * 64, head="2" * 64, session="3" * 32, launch="4" * 32, start="5" * 64,
                      wrapper_session="6" * 32, attempt="7" * 32, selection="8" * 32, supplied="9" * 32, binding="a" * 32)
        for change in (dict(call="b" * 32), dict(turn="b" * 32), dict(offset=True), dict(gap="unavailable"),
                       dict(client="claude"), dict(start="short"), dict(attempt="private"), dict(label="private")):
            self.assertEqual(commit_origin.checked(caller | change), commit_origin.gap("invalid-observation"))
        env = {name: caller[field] for field, name in commit_origin.MANAGED.items()}
        env.update(ITL_EVENT_CLI="/trusted/launcher", ITL_HOOKS="off")
        actor = dict(kind="agent", client="codex")
        root = Path(__file__).resolve().parents[1]
        with (patch.dict(os.environ, env, clear=True), patch.object(commit_origin.shutil, "which", return_value="/trusted/itl"),
              patch.object(commit_origin.subprocess, "run") as run):
            run.return_value.returncode = 0
            run.return_value.stdout = json.dumps(caller).encode()
            self.assertEqual(commit_origin.observe(root, actor), caller)
            self.assertEqual(run.call_args.args[0], ["/trusted/itl", "events", "origin"])
            os.environ["ITL_EVENT_INPUT"] = "b" * 32
            self.assertEqual(commit_origin.observe(root, actor), commit_origin.gap("invalid-observation"))
            del os.environ["ITL_EVENT_INPUT"]
            self.assertEqual(commit_origin.observe(root, actor), commit_origin.gap("managed"))
            self.assertEqual(run.call_count, 2)
            os.environ.clear()
            os.environ["ITL_HOOKS"] = "off"
            self.assertEqual(commit_origin.observe(root, actor), commit_origin.gap("excluded"))
