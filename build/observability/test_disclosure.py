"""Live holds guard the answer even if the action itself never changes."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory.operational import disclosure as guard
import held_results as held
from records import layout, spec_digest
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

CASE = "verification/projects/tool/one"


class Disclosure(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.root / "state")}))
        (self.root / CASE).mkdir(parents=True)

    def test_policy_is_live_and_unreadable_holds_cannot_look_like_an_empty_list(self):
        with mock.patch.object(guard, "LocalTree") as tree:
            clear = guard.read(self.root)
            self.assertTrue(clear.visible("anything", "unknown"))
            tree.assert_not_called()
            self.assertEqual(guard.watch(self.root), [held.home()])
            self.assertFalse(held.home().exists())
            held.add(self.root, CASE, "private")
            path = held.home() / "H1/hold.json"
            self.assertIn(path, guard.watch(self.root))
            waiting = guard.read(self.root)
            with mock.patch.object(held.person, "at_terminal", return_value=True):
                held.decide(self.root, "H1", held.KEPT, "private")
                kept = guard.read(self.root)
                held.decide(self.root, "H1", held.CLEARED, "resolved")
            released = guard.read(self.root)
            policies = (clear, waiting, kept, released)
            self.assertEqual([p.restricted for p in policies], [False, True, True, False])
            self.assertEqual(len({p.fingerprint for p in policies}), 4)
            path.write_text("bad policy")
            with self.assertRaisesRegex(guard.Unavailable, "^policy-unavailable$"):
                guard.read(self.root)

    def test_redirected_policy_and_unsafe_case_do_not_release_an_answer(self):
        held.add(self.root, CASE, "private")
        hold = held.home() / "H1"
        path = hold / "hold.json"
        path.write_text(json.dumps(dict(json.loads(path.read_bytes()), case="a/../b")))
        with self.assertRaises(guard.Unavailable):
            guard.read(self.root)
        for link in (path, hold, held.home()):
            link.rename(link.with_name("moved"))
            link.symlink_to("missing")
            with self.assertRaises(guard.Unavailable):
                guard.read(self.root)

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                                       cwd=self.root, text=True).strip()

    def pin(self):
        self.git("add", "verification")
        rev = self.git("commit-tree", self.git("write-tree"), "-m", "fixture")
        self.git("update-ref", guard.LINE, rev)
        return rev

    def put(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value).replace("/", r"\/"))

    @cost("tool")
    def test_read_the_jobs_and_receipts_at_both_pins_and_ignore_working_files(self):
        self.git("init", "-q")
        specs = {}
        for name in ("alias", "direct", "step", "safe", "changed", "later", "conflict", "unknown", "bad", "folder"):
            specs[name] = dict(schema="itl-job/v2", id=name, case="other", outputs=[CASE + "-2/runs"])
        specs["alias"]["case"] = "one"
        specs["direct"]["outputs"] = [CASE + "/runs"]
        specs["step"]["steps"] = [{"run": "print " + CASE + "/held"}]
        del specs["unknown"]["case"]
        for name, spec in specs.items():
            self.put(layout.job_rel(name), spec)
        self.put(layout.job_rel("safe", "shards"), specs["safe"])
        self.put(layout.job_rel("conflict", "shards"), dict(specs["conflict"], case="one"))
        self.put(layout.result_rel("bad") + "/result.json", {"id": "bad"})
        (self.root / layout.result_rel("folder")).mkdir(parents=True)
        first = self.pin()
        held.add(self.root, CASE, "private")
        held.add(self.root, layout.result_rel("folder"), "private")
        before = guard.read(self.root)
        before.prepare((job, first) for job in specs)
        self.assertEqual({name for name in specs if before.visible(name, first)}, {"safe", "changed", "later"})
        self.assertFalse(before.visible("missing", first))

        self.put(layout.job_rel("changed"), dict(specs["changed"], case="renamed"))
        receipt = dict(id="later", job=dict(spec=specs["later"], sha256=spec_digest(specs["later"])),
                       outputs=[{"path": CASE + "/runs/later"}])
        self.put(layout.result_rel("later", "shards") + "/result.json", receipt)
        second = self.pin()
        self.put(layout.job_rel("safe"), dict(specs["safe"], case=CASE))
        after = guard.read(self.root)
        self.assertEqual(before.fingerprint, after.fingerprint)
        self.assertNotEqual(before.stamp, after.stamp)
        self.assertTrue(after.visible("safe", first))
        self.assertFalse(after.visible("changed", first))
        self.assertFalse(after.visible("later", first))
        self.assertFalse(after.visible("later", second))
        self.assertFalse(after.visible("safe", "0" * 40))


if __name__ == "__main__":
    unittest.main()
