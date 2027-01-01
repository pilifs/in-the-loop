#!/usr/bin/env python3
"""Tests for the reusable end-of-cycle decision rule and its external distribution."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "build/checks"))
from cost_tier import cost  # noqa: E402
from core.orchestration import bundle, cycle_cases, cycle_decision  # noqa: E402
from factory import copies  # noqa: E402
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

    # guards: esc-af8eb40f2d0446a49e1884aeb25ba4b4
    def test_legacy_host_decide_accepts_nonpositive_limit_while_policy_stays_strict(self):
        for limit in (0, -1):
            for fn in (cycle_decision.decide, host_cycle_decision.decide):
                self.assertEqual(
                    fn(committed=True, exhausted=False, stop_requested=False, response="none", unwatched=0, limit=limit),
                    {"decision": "stop", "basis": "timeout", "unwatched": 1, "disposition": "end"},
                )
                self.assertEqual(
                    fn(committed=True, exhausted=False, stop_requested=False, response="none", unwatched=4, limit=limit),
                    {"decision": "stop", "basis": "timeout", "unwatched": 5, "disposition": "end"},
                )
                self.assertEqual(
                    fn(committed=False, exhausted=False, stop_requested=False, response="", unwatched=0, limit=limit),
                    {"decision": "stop", "basis": "unavailable", "unwatched": 1, "disposition": "attention"},
                )
                self.assertEqual(
                    fn(committed=False, exhausted=False, stop_requested=False, response="continue", unwatched=2, limit=limit),
                    {"decision": "continue", "basis": "watcher", "unwatched": 0, "disposition": "continue"},
                )
                self.assertEqual(
                    fn(committed=True, exhausted=False, stop_requested=False, response="stop", unwatched=2, limit=limit),
                    {"decision": "stop", "basis": "watcher", "unwatched": 0, "disposition": "end"},
                )
                self.assertEqual(
                    fn(committed=False, exhausted=True, stop_requested=False, response="", unwatched=3, limit=limit),
                    {"decision": "not-asked", "basis": "count", "unwatched": 3, "disposition": "recheck"},
                )
        for bad_limit in (0, -1, True):
            with self.assertRaises(ValueError):
                cycle_decision.policy(limit=bad_limit)
            with self.assertRaises(ValueError):
                cycle_decision.validate_policy({"limit": bad_limit})
        with self.assertRaises(ValueError):
            cycle_decision.decide(committed=True, exhausted=False, stop_requested=False, response="none", unwatched=0, limit=True)


EXTERNAL_CHECK = r'''import importlib.util, json, sys
from pathlib import Path

dist_py, dist_cases, root = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(dist_py))
import itl_plugins

# Neither test helpers nor checkout packages nor the provider are loaded yet.
for forbidden in ("cycle_cases", "cycle_decision", "core_cycle_decision_provider", "factory", "core"):
    assert forbidden not in sys.modules, forbidden

catalog = itl_plugins.load(root)
listing = catalog.listing()
assert [row["id"] for row in listing["providers"]] == ["core.cycle-decision"]
assert catalog.check()["problems"] == []

explained = catalog.explain(interface="cycle-decision/v1", project="demo")
assert explained["id"] == "core.cycle-decision"
assert explained["settings"]["limit"]["value"] == 2
assert explained["settings"]["limit"]["source"] == "project"
assert explained["settings"]["stop_on_unavailable"]["value"] is True

provider_path = (root / "providers/cycle_decision.py").resolve()
loaded_from = []

def load_provider():
    spec = importlib.util.spec_from_file_location("core_cycle_decision_provider", provider_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    loaded_from.append(Path(mod.__file__).resolve())
    return {"evaluate": mod.evaluate}

impls = {"core.cycle-decision": itl_plugins.Implementation(load_provider, ("providers/cycle_decision.py",))}
chosen = catalog.attach(impls, interface="cycle-decision/v1", project="demo")
assert loaded_from == [provider_path]
assert "cycle_cases" not in sys.modules

obs = {
    "schema": "itl-cycle-observation/v1",
    "committed": True,
    "exhausted": False,
    "stop_requested": False,
    "response": "",
    "unwatched": 0,
}
pol = {"schema": "itl-cycle-policy/v1", **chosen.settings}
(root / "inputs").mkdir(exist_ok=True)
(root / "inputs/observation.json").write_text(json.dumps(obs, sort_keys=True))
answer = chosen.operations["evaluate"](obs, pol)
assert answer["disposition"] == "attention" and "compact" not in answer["effects"]

# Reusable contract cases stay separate until explicitly added to sys.path.
sys.path.insert(0, str(dist_cases))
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
    {"schema": "itl-cycle-policy/v1", **again.settings},
)
assert itl_plugins.fingerprint(replayed) == saved["result"]
assert loaded_from == [provider_path, provider_path]

# Control 1: editing the pinned provider file refuses replay before calling load_provider.
original_provider = provider_path.read_bytes()
provider_path.write_bytes(original_provider + b"\n# modified\n")
before_calls = len(loaded_from)
try:
    itl_plugins.replay(root, saved, impls, interface="cycle-decision/v1")
except itl_plugins.Gaps as exc:
    assert len(loaded_from) == before_calls
    assert any("providers/cycle_decision.py" in row["reason"] for row in exc.gaps), exc.gaps
else:
    raise AssertionError("expected Gaps after editing pinned provider")
provider_path.write_bytes(original_provider)

# Control 2: removing the provider fails catalog diagnostics and refuses replay without loading.
provider_path.unlink()
(root / "providers/component.toml").unlink()
after_check = itl_plugins.load(root).check()["problems"]
assert any("providers/component.toml" in line for line in after_check), after_check
after_explain = itl_plugins.load(root).explain(interface="cycle-decision/v1", project="demo")["problems"]
assert any("providers/component.toml" in line for line in after_explain), after_explain
gaps = itl_plugins.inspect(root, saved, impls, interface="cycle-decision/v1")["gaps"]
assert any("providers/cycle_decision.py" in row["reason"] for row in gaps), gaps
assert any("providers/component.toml" in row["reason"] for row in gaps), gaps
try:
    itl_plugins.replay(root, saved, impls, interface="cycle-decision/v1")
except itl_plugins.Gaps as exc:
    assert len(loaded_from) == before_calls
    print(json.dumps({"ok": True, "gap_count": len(exc.gaps)}))
else:
    raise AssertionError("expected Gaps after provider removal")
'''


class StandaloneAndDistribution(unittest.TestCase):
    # guards: esc-3219484c636640be89d49a4a99e50560
    @cost("tool")
    def test_minimal_copy_includes_runtime_cycle_rule_for_feature_loop(self):
        rule_line = next(
            line for line in (ROOT / "llm-dlc/tools/feature-loop.sh").read_text().splitlines()
            if line.startswith("CYCLE_RULE=")
        )
        with TemporaryDirectory() as tmp:
            dest = Path(tmp).resolve()
            (dest / "llm-dlc/tools").mkdir(parents=True)
            copies.bring(dest)
            self.assertTrue((dest / "factory/briefs/cycle_decision.py").is_file())
            self.assertTrue((dest / "core/orchestration/cycle_decision.py").is_file())
            self.assertFalse((dest / "core/orchestration/cycle_cases.py").exists())
            self.assertFalse((dest / "core/orchestration/test_cycle_decision.py").exists())
            loaded = subprocess.run(
                [
                    "bash", "-c",
                    rule_line
                    + '\npython3 -I -S -c "$CYCLE_RULE" no inf "" none 0 2'
                    + '\npython3 -I -S -c "$CYCLE_RULE" yes inf "" none 4 0',
                ],
                cwd=dest, capture_output=True, text=True, check=True,
            ).stdout.splitlines()
            self.assertEqual(loaded, ["stop timeout 1 attention", "stop timeout 5 end"])
            wrapper = subprocess.run(
                [
                    sys.executable, "-I", "-S", "-B", "-c",
                    "import pathlib, sys; sys.path.insert(0, sys.argv[1]); "
                    "from factory.briefs import cycle_decision as mod; "
                    "assert pathlib.Path(mod.__file__).resolve().is_relative_to(pathlib.Path(sys.argv[1]).resolve()); "
                    "print(mod.decide(committed=True, exhausted=False, stop_requested=False, response='none', unwatched=4, limit=0)['disposition'])",
                    str(dest),
                ],
                cwd=dest, env={}, capture_output=True, text=True, check=True,
            ).stdout.strip()
            self.assertEqual(wrapper, "end")

            (dest / "core/orchestration/cycle_decision.py").unlink()
            missing = subprocess.run(["bash", "-c", rule_line], cwd=dest, capture_output=True, text=True)
            self.assertEqual(missing.returncode, 1)
            self.assertIn("No such file or directory", missing.stderr)

    # guards: esc-aaedd5d977c647929c92eec26885439d
    @cost("tool")
    def test_standalone_cli_and_external_distribution_without_checkout(self):
        rule_text = (ROOT / "core/orchestration/cycle_decision.py").read_text()
        self.assertEqual(
            subprocess.run(
                [sys.executable, "-I", "-S", "-c", rule_text, "no", "inf", "", "none", "0", "2"],
                capture_output=True, text=True, check=True,
            ).stdout,
            "stop timeout 1 attention\n",
        )
        self.assertEqual(
            subprocess.run(
                [sys.executable, str(ROOT / "factory/briefs/cycle_decision.py"), "yes", "inf", "", "none", "4", "0"],
                capture_output=True, text=True, check=True,
            ).stdout,
            "stop timeout 5 end\n",
        )

        with TemporaryDirectory() as tmp:
            dist_py = Path(tmp) / "dist-py"
            root = Path(tmp) / "external-project"
            dist_py.mkdir()
            shutil.copy(ROOT / "core/engine/python/itl_plugins.py", dist_py / "itl_plugins.py")

            exported = bundle.export(root)
            self.assertEqual(exported["schema"], bundle.BUNDLE_SCHEMA)
            self.assertEqual(
                set(exported["files"]),
                {"contracts/cycle-decision.toml", "providers/component.toml", "providers/cycle_decision.py", "cases/cycle_cases.py"},
            )
            for rel, digest in exported["files"].items():
                self.assertEqual(sha256((root / rel).read_bytes()).hexdigest(), digest, rel)

            (root / ".itl").mkdir(parents=True)
            (root / ".itl/project.toml").write_text('schema = "itl-project/v1"\n[projects.demo]\n')
            (root / ".itl/plugins.toml").write_text(
                'schema = "itl-plugins/v1"\n'
                '[interfaces."cycle-decision/v1"]\n'
                'contract = "contracts/cycle-decision.toml"\n'
                '[providers."core.cycle-decision"]\n'
                'manifest = "providers/component.toml"\n'
                '[projects.demo]\n'
                'bindings = { "cycle-decision/v1" = "core.cycle-decision" }\n'
                '[projects.demo.defaults."cycle-decision/v1"]\n'
                'limit = 2\n'
                'stop_on_unavailable = true\n'
            )
            out = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", EXTERNAL_CHECK, str(dist_py), str(root / "cases"), str(root)],
                cwd=tmp, env={}, capture_output=True, text=True, check=True,
            ).stdout
            self.assertTrue(json.loads(out)["ok"])


if __name__ == "__main__":
    unittest.main()
