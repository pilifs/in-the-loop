"""Claim coverage on invented sources and receipts, without running a solver, test client or service."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import claim_strategy as strategies, guard_evidence, guard_links  # noqa: E402
from factory import run as cli  # noqa: E402
from factory.commands import tests  # noqa: E402


class Claims(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(tests, "ROOT", self.root))
        self.folder = self.root / strategies.FOLDER
        self.folder.mkdir(parents=True)

    def write(self, file, value):
        path = self.root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value))

    def lookup(self, query, first):
        answer = tests.strategy(query)
        self.assertEqual(answer.code, 0)
        for full in (False, True):
            self.assertEqual(cli.render(answer, full=full).splitlines()[0], first)
        return json.loads(cli.render(answer, as_json=True))

    def test_one_test_can_check_two_claims_and_a_shared_exception_does_not_classify_its_neighbors(self):
        names = ["Read.test_one", "Read.test_two", "Read.test_legacy"]
        self.write("test_read.py", "class Read(unittest.TestCase):\n" + "".join(f"    def {n.split('.')[1]}(self): pass\n" for n in names))
        self.write("lib/tests/costs.json", dict(python=[dict(file="test_read.py", name=n, tier="unit") for n in names], rust=[]))
        one, two, other = [f"test_read.py::{n}" for n in names]
        claim = dict(strategy="deterministic test", claim="Reject invalid inputs", tests=[one, two],
                     reason="Check combinations", alternative=other, exceptions={two: {"claim": "Reject duplicates"}})
        group = dict(id="read", behavior="Read input", paths=["reader.py"], blocker="Missing the event before the read",
                     claims=[claim, dict(strategy="real boundary", tests=[one], claim="Open once", reason="Observe a read",
                                         alternative=two, shrink="Pass bytes into the parser")])
        self.write(self.folder / "read.json", group)
        data = tests.strategy("test_read.py").data
        self.assertEqual(data["legacy"], [dict(selector=other, tier="unit")])
        resolved = data["strategies"][0]["claims"]
        self.assertEqual([c["claim"] for c in resolved], ["Reject invalid inputs", "Reject duplicates", "Open once"])
        empty = dict(guardHealth="no linked guards", guards=[], issues=[], records=[], strategies=[], unreviewed=0, legacy=[])
        header = "Guard health  no linked guards · 0 unreviewed tests in scope"
        one_legacy = "Guard health  no linked guards · 1 unreviewed tests in scope"
        for query in (one, "read", "reader.py"):
            self.assertEqual(self.lookup(query, header), dict(empty, strategies=data["strategies"]))
        self.assertEqual(sum(c["selector"] == one for c in resolved), 2)
        self.assertEqual(self.lookup(other, one_legacy), dict(empty, unreviewed=1, legacy=data["legacy"]))
        self.assertEqual(self.lookup(None, one_legacy), dict(empty, unreviewed=1, strategies=data["strategies"]))
        record = dict(id="esc-" + "a"*32, paths=["other/source.py"], stage="review", symptom="Missed",
                      evidence="sample.md", next="Check it")
        self.write(self.folder.parent / (record["id"] + ".json"), record)
        self.assertEqual(self.lookup(record["id"], header), dict(empty, records=[record]))
        self.assertEqual(self.lookup("./other/", header), dict(empty, records=[record]))
        for query in ("test_read.py::Read.test_ona", "misspelled.py", "./missing/"):
            with self.subTest(query=query):
                self.assertEqual(self.lookup(query, "No match in escape records, strategies or the test inventory."), empty)
        with self.assertRaisesRegex(ValueError, "missing strategy"):
            strategies.catalog(self.root, [{"strategy": [], "id": "bad"}])
        self.write(self.folder / "read.json", dict(group, paths=["../other"]))
        with self.assertRaises(tests.Refused):
            tests.strategy("misspelled.py")
        with self.assertRaisesRegex(ValueError, "strategy"):
            strategies.catalog(self.root, [])
        for change in [dict(reason=""), dict(alternative=""), dict(alternative=one), dict(alternative="missing"),
                       dict(tier="unit"), dict(exceptions={other: {}})]:
            self.write(self.folder / "read.json", {**group, "claims": [{**claim, **change}]})
            with self.assertRaises(ValueError):
                strategies.catalog(self.root, [])

    def test_saved_ids_and_production_rule_must_resolve_without_loading_the_component(self):
        self.write("reader.py", "def decide(data): return True")
        self.write("replays/demo/component.py", "raise AssertionError('never import for discovery')")
        self.write("replays/demo/a.json", {"id": "made-up/a", "input": {}, "answer": True})
        claim = dict(strategy="replay", tests=["replay:demo:made-up/a"], rule="reader.py::decide",
                     origin="synthetic", expected="Empty is okay", claim="Accept the empty input")
        group = dict(id="example", behavior="Read", paths=["reader.py"], claims=[claim])
        self.write(self.folder / "example.json", group)
        log = dict(id="one", strategy="example", guards=[{"selector": "replays/demo/a.json"}])
        self.assertIn("example", strategies.catalog(self.root, [log], {}))
        with self.assertRaises(tests.Refused):
            tests.strategy("missing.py")  # No inventory yet.
        self.write("lib/tests/costs.json", dict(python=[], rust=[]))
        direct = self.lookup(claim["tests"][0], "Guard health  no linked guards · 0 unreviewed tests in scope")
        self.assertEqual(direct["strategies"][0]["id"], "example")
        self.assertEqual(self.lookup("./replays/demo/", "Guard health  no linked guards · 0 unreviewed tests in scope"), direct)
        self.write("reader.py", "def renamed(data): return True")
        self.assertTrue(guard_links.validate(self.root, ["reader.py"], []))
        (self.root / "reader.py").unlink()
        self.assertNotIn(str(self.root), str(guard_links.validate(self.root, ["reader.py"], [])))
        self.write("reader.py", "def decide(data): return True")
        for change in (dict(rule="reader.py::missing"), dict(origin="observed"), dict(expected=""), dict(tests=["replay:demo:missing"])):
            self.write(self.folder / "example.json", {**group, "claims": [{**claim, **change}]})
            with self.assertRaises(ValueError):
                strategies.catalog(self.root, [log], {})
        self.write(self.folder / "example.json", group)
        self.write("replays/demo/b.json", {"id": "made-up/a"})
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            strategies.catalog(self.root, [], {})

    def test_a_default_proxy_and_a_saved_jvm_call_leave_live_conformance_unverified(self):
        # Use the reviewed selectors but only synthetic Rust declarations and private attempt data.
        group = json.loads((ROOT / strategies.FOLDER / "checker-conformance.json").read_bytes())
        self.write(self.folder / "checker-conformance.json", group)
        inventory, sources = [], {}
        for claim, tier, pending in zip(group["claims"], ("proof", "proof", "tool"), (False, True, False), strict=True):
            file, name = claim["tests"][0].split("::")
            inventory.append(dict(file=file, name=name, tier=tier, retier="pending" if pending else None))
            sources[file] = sources.get(file, "") + f"#[test]\nfn {name}() {{}}\n"
            self.write(file, sources[file])
        inventory[0]["ignored"] = "cost:proof: made up; proxy: " + inventory[1]["name"]
        self.write("lib/tests/costs.json", dict(python=[], rust=inventory))
        data = tests.strategy(group["claims"][0]["tests"][0]).data
        live, proxy, saved = data["strategies"][0]["claims"]
        self.assertEqual(live["execution"], "unverified")
        folder = self.root / ("a" * 32)
        doc = dict(id=folder.name, schema="test-run/v1", result="clean-pass", tree="b"*40, endTree="b"*40,
                   treeVerified=True, rustTargets=[], attempts=[])
        for n, guard in enumerate([proxy, saved], 1):
            target, name = guard["target"], guard["name"]
            ref = dict(target=target, number=1, log=str(n)*32 + "/output.log")
            doc["attempts"].append(ref)
            doc["rustTargets"].append(target)
            self.write(folder / (str(n)*32) / "attempt.json", dict(ref, run=doc["id"], build=False, complete=True,
                       profile={"JVMCONTRACT_TEST_TIER": "tool"}, planned=[name], cases=[dict(name=name, status="passed")],
                       exit=0, executed=1, failed=0, errors=0, skipped=0))
        self.assertEqual([guard_evidence.assess(folder, doc, c, doc["tree"], self.root) for c in (proxy, saved, live)],
                         ["matched", "matched", "left out"])
        self.assertTrue(strategies.matches(dict(id="lib", paths=[], claims=[
            dict(file="lib/src/foo.rs", target="lib/src/lib.rs", selector="lib/src/lib.rs::foo::bar")]), "lib/src/lib.rs"))
        self.write("lib/tests/namesake.rs", sources[proxy["file"]])
        inventory.append(dict(inventory[1], file="lib/tests/namesake.rs"))
        self.write("lib/tests/costs.json", dict(python=[], rust=inventory))
        group["claims"][0]["alternative"] = "lib/tests/namesake.rs::" + proxy["name"]
        self.write(self.folder / "checker-conformance.json", group)
        with self.assertRaisesRegex(ValueError, "proxy"):
            strategies.catalog(self.root, [])
        group["claims"][0]["alternative"] = saved["selector"]
        self.write(self.folder / "checker-conformance.json", group)
        with self.assertRaisesRegex(ValueError, "proxy"):
            strategies.catalog(self.root, [])


if __name__ == "__main__":
    unittest.main()
