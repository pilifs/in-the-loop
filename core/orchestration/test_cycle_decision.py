#!/usr/bin/env python3
"""Tests for the reusable end-of-cycle decision rule and its external distribution."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "lib/tools"))
from cost_tier import cost  # noqa: E402
from core.orchestration import cycle_cases, cycle_decision  # noqa: E402
from factory.briefs import cycle_decision as host_cycle_decision  # noqa: E402

REPLAYS = ROOT / "replays/cycles"


def saved_replays() -> list[tuple[str, dict]]:
    return [(path.name, json.loads(path.read_text())) for path in sorted(REPLAYS.glob("made-up-*.json"))]


class CycleDecisionRule(unittest.TestCase):
    def test_matches_saved_cycle_replays_and_host_adapter(self):
        cases = saved_replays()
        self.assertGreaterEqual(len(cases), 6)
        for name, doc in cases:
            given = doc["input"]
            start = given.get("unwatched", 0)
            rules = cycle_decision.policy(limit=given["limit"])
            core_rows = cycle_decision.replay(given["cycles"], rules=rules, unwatched=start)
            host_rows = []
            streak = start
            for cycle in given["cycles"]:
                row = host_cycle_decision.decide(unwatched=streak, limit=given["limit"], **cycle)
                host_rows.append(row)
                streak = row["unwatched"]
            core_plain = [{k: r[k] for k in ("decision", "basis", "unwatched", "disposition")} for r in core_rows]
            self.assertEqual(core_plain, doc["answer"], name)
            self.assertEqual(host_rows, doc["answer"], name)
            for row in core_rows:
                self.assertEqual(row["schema"], cycle_decision.DECISION_SCHEMA, name)
                if row["disposition"] == "attention":
                    self.assertNotIn("compact", row["effects"], name)
                    self.assertIn("preserve-context", row["effects"], name)
                else:
                    self.assertIn("compact", row["effects"], name)

    def test_saved_cycles_under_two_policies(self):
        by_id = {doc["id"]: doc["input"] for _, doc in saved_replays()}
        # Policy 1 (host default) vs Policy 2 (fail-closed on unavailable watcher).
        watcher_reset = by_id["made-up/watcher-reset"]
        host = cycle_decision.replay(watcher_reset["cycles"], rules=cycle_decision.policy(limit=watcher_reset["limit"]))
        strict = cycle_decision.replay(
            watcher_reset["cycles"],
            rules=cycle_decision.policy(limit=watcher_reset["limit"], stop_on_unavailable=True),
        )
        self.assertEqual([r["disposition"] for r in host], ["continue", "continue", "continue", "continue", "end"])
        self.assertEqual(strict[2]["basis"], "unavailable")
        self.assertEqual((strict[2]["decision"], strict[2]["disposition"]), ("stop", "attention"))
        self.assertNotIn("compact", strict[2]["effects"])
        # Non-unavailable cycles keep the same decision across both policies.
        self.assertEqual(strict[:2], host[:2])

        # Policy 1 (host default) vs Policy 2 (end cleanly on idle silence).
        idle = by_id["made-up/idle"]
        idle_host = cycle_decision.replay(idle["cycles"], rules=cycle_decision.policy(limit=idle["limit"]))[0]
        idle_end = cycle_decision.replay(
            idle["cycles"],
            rules=cycle_decision.policy(limit=idle["limit"], idle_unwatched="end"),
        )[0]
        self.assertEqual((idle_host["disposition"], "compact" in idle_host["effects"]), ("attention", False))
        self.assertEqual((idle_end["disposition"], "compact" in idle_end["effects"]), ("end", True))
        self.assertIn("summarize", idle_end["effects"])

        # Explicit count/stop commands stay identical under all policies.
        for case_id in ("made-up/command", "made-up/count", "made-up/stop"):
            given = by_id[case_id]
            for pol in (
                cycle_decision.policy(limit=given["limit"]),
                cycle_decision.policy(limit=given["limit"], idle_unwatched="end", stop_on_unavailable=True),
            ):
                got = cycle_decision.replay(given["cycles"], rules=pol, unwatched=given.get("unwatched", 0))
                plain = [{k: r[k] for k in ("decision", "basis", "unwatched", "disposition")} for r in got]
                expected = next(doc["answer"] for _, doc in saved_replays() if doc["id"] == case_id)
                self.assertEqual(plain, expected, (case_id, pol))

    def test_validation_and_reusable_contract_cases(self):
        self.assertEqual(cycle_cases.problems(cycle_decision.evaluate), [])
        broken = cycle_cases.problems(lambda obs, pol: {**cycle_decision.evaluate(obs, pol), "effects": ["compact"]})
        self.assertTrue(any("compact effect expected False" in issue for issue in broken), broken)
        for bad_policy in (
            {"schema": "other/v1", "limit": 2},
            {"limit": 0},
            {"limit": True},
            {"limit": 2, "idle_unwatched": "ignore"},
            {"limit": 2, "stop_on_unavailable": "yes"},
            {"limit": 2, "extra": 1},
        ):
            with self.assertRaises(ValueError, msg=repr(bad_policy)):
                cycle_decision.validate_policy(bad_policy)
        base_obs = cycle_decision.observation(
            committed=True, exhausted=False, stop_requested=False, response="none", unwatched=0
        )
        for bad_obs in (
            {**base_obs, "schema": "other/v1"},
            {**base_obs, "committed": 1},
            {**base_obs, "unwatched": False},
            {**base_obs, "unwatched": -1},
            {**base_obs, "response": "maybe"},
            {**base_obs, "extra": True},
        ):
            with self.assertRaises(ValueError, msg=repr(bad_obs)):
                cycle_decision.validate_observation(bad_obs)


EXTERNAL_CHECK = r'''import json, sys
from pathlib import Path

dist, root = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(dist))
import cycle_decision
import itl_plugins

# Test helpers stay outside runtime imports until explicitly requested.
assert "cycle_cases" not in sys.modules
assert "factory" not in sys.modules and "core" not in sys.modules

catalog = itl_plugins.load(root)
listing = catalog.listing()
assert [row["id"] for row in listing["providers"]] == ["core.cycle-decision"]
assert catalog.check()["problems"] == []

explained = catalog.explain(interface="cycle-decision/v1", project="demo")
assert explained["id"] == "core.cycle-decision"
assert explained["settings"]["limit"]["value"] == 2
assert explained["settings"]["limit"]["source"] == "project"
assert explained["settings"]["stop_on_unavailable"]["value"] is True

def load_provider():
    return {"evaluate": cycle_decision.evaluate}

impls = {"core.cycle-decision": itl_plugins.Implementation(load_provider, ("tools/provider.py",))}
chosen = catalog.attach(impls, interface="cycle-decision/v1", project="demo")
rules = cycle_decision.policy(**chosen.settings)
obs = cycle_decision.observation(committed=True, exhausted=False, stop_requested=False, response="", unwatched=0)
(root / "inputs").mkdir(exist_ok=True)
(root / "inputs/observation.json").write_text(json.dumps(obs, sort_keys=True))
answer = chosen.operations["evaluate"](obs, rules)
assert answer["disposition"] == "attention" and "compact" not in answer["effects"]

import cycle_cases
assert cycle_cases.problems(chosen.operations["evaluate"]) == []

saved = json.loads(json.dumps(itl_plugins.record(
    root, chosen, {"observation": "inputs/observation.json"},
    inputs=itl_plugins.digests(root, ["inputs/observation.json"]),
    result=answer,
)))
again = itl_plugins.replay(root, saved, impls, interface="cycle-decision/v1")
replayed = again.operations["evaluate"](
    json.loads((root / "inputs/observation.json").read_text()),
    cycle_decision.policy(**again.settings),
)
assert itl_plugins.fingerprint(replayed) == saved["result"]

# Remove the provider and verify both catalog diagnostics and exact-replay refusal without loading.
(root / "tools/provider.py").unlink()
(root / "tools/component.toml").unlink()
after_check = itl_plugins.load(root).check()["problems"]
assert any("tools/component.toml" in line for line in after_check), after_check
after_explain = itl_plugins.load(root).explain(interface="cycle-decision/v1", project="demo")["problems"]
assert any("tools/component.toml" in line for line in after_explain), after_explain
gaps = itl_plugins.inspect(root, saved, impls, interface="cycle-decision/v1")["gaps"]
assert any("tools/provider.py" in row["reason"] for row in gaps), gaps
assert any("tools/component.toml" in row["reason"] for row in gaps), gaps
loaded_after_removal = []
try:
    itl_plugins.replay(
        root, saved,
        {"core.cycle-decision": itl_plugins.Implementation(lambda: loaded_after_removal.append(1), ("tools/provider.py",))},
        interface="cycle-decision/v1",
    )
except itl_plugins.Gaps as exc:
    assert not loaded_after_removal
    print(json.dumps({"ok": True, "gap_count": len(exc.gaps)}))
else:
    raise AssertionError("expected Gaps after provider removal")
'''


class StandaloneAndDistribution(unittest.TestCase):
    @cost("tool")
    def test_standalone_cli_and_external_distribution_without_checkout(self):
        rule_text = (ROOT / "core/orchestration/cycle_decision.py").read_text()
        for argv, want in (
            (["no", "inf", "", "none", "0", "2"], "stop timeout 1 attention\n"),
            (["yes", "inf", "", "none", "0", "2"], "continue timeout 1 continue\n"),
            (["yes", "inf", "", "none", "1", "2"], "stop timeout 2 end\n"),
            (["no", "0", "1", "", "1", "2"], "stop asked 1 recheck\n"),
        ):
            isolated = subprocess.run(
                [sys.executable, "-I", "-S", "-c", rule_text, *argv],
                capture_output=True, text=True, check=True,
            ).stdout
            host_cli = subprocess.run(
                [sys.executable, str(ROOT / "factory/briefs/cycle_decision.py"), *argv],
                capture_output=True, text=True, check=True,
            ).stdout
            self.assertEqual(isolated, want)
            self.assertEqual(host_cli, want)

        with TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            root = Path(tmp) / "external-project"
            dist.mkdir()
            (root / ".itl").mkdir(parents=True)
            (root / "tools").mkdir(parents=True)
            for src in (
                ROOT / "core/engine/python/itl_plugins.py",
                ROOT / "core/orchestration/cycle_decision.py",
                ROOT / "core/orchestration/cycle_cases.py",
            ):
                shutil.copy(src, dist / src.name)
            shutil.copy(ROOT / "core/orchestration/cycle-decision.toml", root / "tools/cycle-decision.toml")
            shutil.copy(ROOT / "core/orchestration/cycle_decision.py", root / "tools/provider.py")
            (root / ".itl/project.toml").write_text('schema = "itl-project/v1"\n[projects.demo]\n')
            (root / ".itl/plugins.toml").write_text(
                'schema = "itl-plugins/v1"\n'
                '[interfaces."cycle-decision/v1"]\n'
                'contract = "tools/cycle-decision.toml"\n'
                '[providers."core.cycle-decision"]\n'
                'manifest = "tools/component.toml"\n'
                '[projects.demo]\n'
                'bindings = { "cycle-decision/v1" = "core.cycle-decision" }\n'
                '[projects.demo.defaults."cycle-decision/v1"]\n'
                'limit = 2\n'
                'stop_on_unavailable = true\n'
            )
            (root / "tools/component.toml").write_text(
                'schema = "itl-component/v1"\n'
                'id = "core.cycle-decision"\n'
                'version = "1.0.0"\n'
                'owner = "core"\n'
                'provides = ["cycle-decision/v1"]\n'
                'public = ["cycle_decision.evaluate"]\n'
                'effects = ["read-observations"]\n'
            )
            out = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", EXTERNAL_CHECK, str(dist), str(root)],
                cwd=tmp, env={}, capture_output=True, text=True, check=True,
            ).stdout
            self.assertTrue(json.loads(out)["ok"])


if __name__ == "__main__":
    unittest.main()
