#!/usr/bin/env python3
"""A review job takes an earlier attempt's JVM observations when nothing they rest on changed (project_reuse.py).

In process, on a made-up case: the JVM readbacks are a stand-in that counts its calls, the collector is a receipt
written by the test, and the worker's own path (project_worker.run_public) runs with its build and its launcher
replaced. Nothing here starts a JVM, a job or a build.

    python3 llm-dlc/tools/test_project_reuse.py
"""
import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "jobs"))
import project_reuse as reuse  # noqa: E402
import project_worker  # noqa: E402

CASE = "verification/projects/made/up/7/" + "a" * 40 + "-" + "b" * 40
URL = "https://github.com/made/up/pull/7"
REVISIONS = {"parent": "a" * 40, "fix": "b" * 40}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def put(path: Path, content) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, (dict, list)):
        content = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
    path.write_bytes(content if isinstance(content, bytes) else content.encode())
    return path


class World:
    """A checkout with one comparison, the measuring code as stand-in files, and a stand-in for the JVM."""

    def __init__(self, case: unittest.TestCase):
        self.root = Path(tempfile.mkdtemp(prefix="project-reuse-test-")).resolve()
        case.addCleanup(shutil.rmtree, self.root, True)
        self.directory = self.root / CASE
        self.public = self.directory / "public"      # the asset the plan names
        self.readbacks = 0                            # JVM histories run, counted by the stand-in
        self.outcome = "form#a"
        for name in reuse.MEASURING:
            put(self.root / name, "// the measuring code as first written: " + name)
        self.jars = {side: [{"name": "lib.jar", "sha256": sha(f"lib {side}".encode())}] for side in ("parent", "fix")}
        self.release = "JAVA_VERSION=\"21.0.13\"\n"
        put(self.directory / "plan.json", {"url": URL, "revisions": REVISIONS, "route": {"kind": "public-comparison"}})
        put(self.directory / "handoff.json", self.handoff())
        put(self.public / "caller/PublicCaller.java", "class PublicCaller {}")
        put(self.public / "adapters/qualify.py", "# the case's qualification adapter, as first written")
        put(self.public / "fixtures/page.html", "<form id=a>")
        put(self.public / "comparison.json", {
            "schema": "public-comparison/v1", "source": URL, "revisions": REVISIONS,
            "questions": [{"id": q, "basis": "the form element", "args": [q], "expected": {}} for q in ("q1", "q2")]})

    def handoff(self):
        return {"url": URL, "revisions": REVISIONS, "jdk": {"id": "tool:21", "path": str(self.root / "jdk"), "treeSha256": "7" * 64},
                "tasks": [{"task": "landed-tests", "outputs": []}]}

    def runtime(self):
        return {"cache": "prepared", "jdk": "jdk", "jdkReleaseSha256": sha(self.release.encode()),
                "sha256": {f"{side}/lib.jar": rows[0]["sha256"] for side, rows in self.jars.items()},
                "deployments": {"pins": {"classpath": {side: [f"{side}/lib.jar"] for side in self.jars},
                                         "providers": {"made.up.Form": 0}}}}

    def bound(self):
        return {"pins": {side: [{"file": f"{side}/lib.jar", "sha256": rows[0]["sha256"]}] for side, rows in self.jars.items()}}

    def measure(self, case: Path):
        """What public_comparison.replay records, with one counted readback for each history."""
        files = [p for sub in ("caller", "fixtures") for p in sorted((case / sub).rglob("*")) if p.is_file()]
        rows = []
        for name, question, side in sorted(reuse.asked(case)):
            self.readbacks += 1
            rows.append({"side": side, "id": question, "outcome": {"return": self.outcome}, "prediction": "observed only"})
        return {"schema": "public-observations/v1", "comparisonSha256": sha((case / "comparison.json").read_bytes()),
                "runtimeSha256": sha((case / "runtime.json").read_bytes()),
                "launcherSha256": sha((self.root / reuse.MEASURING[-1]).read_bytes()),
                "inputs": {p.relative_to(case).as_posix(): sha(p.read_bytes()) for p in files},
                "deployments": {"pins": {"callerClasses": {}, "observations": rows}}}

    def attempt(self, job: str, environ=None):
        """The worker's measuring step for one job, as run_public makes it, then the collector's receipt."""
        out = self.directory / "runs" / job
        out.mkdir(parents=True)
        staged = Path(tempfile.mkdtemp(dir=self.root, prefix="work-")) / "public"
        shutil.copytree(self.public, staged)
        put(staged / "runtime.json", self.runtime())
        shutil.copyfile(staged / "runtime.json", out / "runtime.json")
        result = {"schema": "project-execution/v1", "url": URL, "revisions": REVISIONS, "job": job, "rows": [],
                  "planSha256": sha((self.directory / "plan.json").read_bytes()),
                  "handoffSha256": sha((self.directory / "handoff.json").read_bytes())}
        values = reuse.fields(self.root, result, self.handoff(), sha(self.release.encode()), self.bound(), staged)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            measured, record = reuse.observed(self.root, self.directory, job, staged, out, values, lambda: self.measure(staged),
                                              why_fresh=reuse.unbound(self.runtime(), json.loads((self.directory / "plan.json").read_bytes()), environ or {}))
        self.said = said.getvalue()
        result.update(classpath=self.bound(), observations="observations.json", measurement=record)
        put(out / "execution.json", result)
        self.collect(job)
        return record

    def collect(self, job: str):
        out = self.directory / "runs" / job
        outputs = [{"path": p.relative_to(self.root).as_posix(), "sha256": sha(p.read_bytes()), "bytes": p.stat().st_size}
                   for p in sorted(out.rglob("*")) if p.is_file()]
        put(self.root / "verification/results" / job / "result.json", {"id": job, "status": "passed", "outputs": outputs})

    def record(self, job: str, name: str) -> Path:
        return self.directory / "runs" / job / name


class AnEarlierAttemptsObservations(unittest.TestCase):
    def setUp(self):
        self.w = World(self)
        self.first = self.w.attempt("20261204-000001-review-aaaa")
        self.assertEqual(self.w.readbacks, 4)          # two histories on two sides
        self.assertNotIn("reused", self.first)

    def again(self, job="20261204-000002-review-bbbb", **kw):
        before = self.w.readbacks
        record = self.w.attempt(job, **kw)
        return record, self.w.readbacks - before

    def why(self, record):
        return [(n.get("why"), n.get("differs")) for n in record.get("measuredAnew", [])]

    def test_an_adapter_only_repair_takes_the_earlier_observations_and_runs_no_jvm_readback(self):
        put(self.w.public / "adapters/qualify.py", "# the adapter, repaired: it loads its helper by path now")
        record, ran = self.again()
        self.assertEqual(ran, 0)
        self.assertEqual(record["key"], self.first["key"])
        self.assertEqual(record["reused"]["from"], "20261204-000001-review-aaaa")
        self.assertEqual(record["reused"]["measuredBy"], "20261204-000001-review-aaaa")
        self.assertEqual(record["reused"]["records"], self.first["records"])
        self.assertEqual(record["reused"]["receiptSha256"],
                         sha((self.w.root / "verification/results/20261204-000001-review-aaaa/result.json").read_bytes()))
        for name in reuse.RECORDS:   # the new attempt holds the same bytes, as records of its own
            self.assertEqual(self.w.record("20261204-000002-review-bbbb", name).read_bytes(),
                             self.w.record("20261204-000001-review-aaaa", name).read_bytes())
        self.assertNotIn("measuredAnew", record)
        self.assertIn("observations taken from 20261204-000001-review-aaaa", self.w.said)   # the job's log says it

    def test_a_changed_classpath_forces_new_measurements_and_says_which_fields_differ(self):
        self.w.jars["fix"][0]["sha256"] = sha(b"lib fix, built from another tree")
        record, ran = self.again()
        self.assertEqual(ran, 4)
        self.assertNotIn("reused", record)
        (why, differs), = self.why(record)
        self.assertEqual(why, "it measured on something else")
        # The class path, and what follows from it: the launch manifest's digests and where the class loads from.
        self.assertEqual(differs, ["orderedClasspaths", "runtime", "classOrigins"])

    def test_a_changed_class_path_order_alone_forces_new_measurements(self):
        self.w.jars = {side: rows + [{"name": "dep.jar", "sha256": sha(b"dep")}] for side, rows in self.w.jars.items()}
        runtime, bound = self.w.runtime, self.w.bound

        def two(order):
            def made():
                document = runtime()
                document["sha256"].update({f"{s}/dep.jar": sha(b"dep") for s in ("parent", "fix")})
                for side in ("parent", "fix"):
                    document["deployments"]["pins"]["classpath"][side] = [f"{side}/{n}.jar" for n in order]
                document["deployments"]["pins"]["providers"] = {"made.up.Form": order.index("lib")}
                return document
            return made, lambda: {"pins": {s: [{"file": f, "sha256": made()["sha256"][f]} for f in made()["deployments"]["pins"]["classpath"][s]]
                                           for s in ("parent", "fix")}}
        self.w.runtime, self.w.bound = two(["lib", "dep"])
        self.again("20261204-000002-review-bbbb")
        self.w.runtime, self.w.bound = two(["dep", "lib"])
        record, ran = self.again("20261204-000003-review-cccc")
        self.assertEqual(ran, 4)
        self.assertIn("orderedClasspaths", [d for _, differs in self.why(record) for d in differs or []])

    def test_a_changed_input_forces_new_measurements(self):
        for change in (lambda: put(self.w.public / "fixtures/page.html", "<form id=b>"),
                       lambda: put(self.w.public / "comparison.json", {
                           **json.loads((self.w.public / "comparison.json").read_bytes()),
                           "questions": [{"id": q, "basis": "the form element", "args": [q, "strict"], "expected": {}} for q in ("q1", "q2")]})):
            with self.subTest():
                world = self.w = World(self)
                world.attempt("20261204-000001-review-aaaa")
                change()
                record, ran = self.again()
                self.assertEqual(ran, 4)
                self.assertEqual(self.why(record), [("it measured on something else", ["inputs"])])

    def test_each_thing_the_key_reads_forces_new_measurements_and_says_which_fields_it_moved(self):
        # Not every field can move alone: the JDK's release is part of the runtime, and the class origins are derived
        # from the runtime and the class paths, so a change to either shows in `runtime` too. What the test holds is
        # that each change is seen and which fields it moves, not that the fields are independent.
        def plan(w):
            put(w.directory / "plan.json", {"url": URL, "revisions": REVISIONS, "route": {"kind": "public-comparison", "note": "revised"}})

        def handoff(w):
            put(w.directory / "handoff.json", {**w.handoff(), "tasks": [{"task": "landed-tests", "outputs": [], "job": "another"}]})

        def jdk(w):
            w.release = "JAVA_VERSION=\"21.0.14\"\n"

        def caller(w):
            put(w.public / "caller/PublicCaller.java", "class PublicCaller { int more; }")

        def origins(w):
            made = w.runtime
            w.runtime = lambda: {**made(), "deployments": {"pins": {**made()["deployments"]["pins"], "providers": {"made.up.Other": 0}}}}

        def measuring(w):
            put(w.root / reuse.MEASURING[2], "// the public comparison, changed")

        def disassembly(w):
            # What writes a caller's invocation sites into the observations, and what that imports.
            put(w.root / "examples/tools/targets/upgrade_claims.py", "# the disassembly of a caller, changed")
        self.assertLessEqual({"examples/tools/targets/upgrade_claims.py", "examples/tools/targets/runtime_jar.py"}, set(reuse.MEASURING))
        for change, differs in ((plan, ["plan"]), (handoff, ["handoff"]), (jdk, ["jdk", "runtime"]), (caller, ["caller"]),
                                (origins, ["runtime", "classOrigins"]), (measuring, ["measurement"]), (disassembly, ["measurement"])):
            with self.subTest(change.__name__):
                world = self.w = World(self)
                world.attempt("20261204-000001-review-aaaa")
                change(world)
                record, ran = self.again()
                self.assertEqual(ran, 4)
                self.assertEqual(self.why(record), [("it measured on something else", differs)])

    def test_a_tampered_observation_record_forces_new_measurements(self):
        path = self.w.record("20261204-000001-review-aaaa", "observations.json")
        put(path, path.read_bytes().replace(b"form#a", b"form#b"))
        record, ran = self.again()
        self.assertEqual(ran, 4)
        (why, _), = self.why(record)
        self.assertIn("no collected receipt vouches for its records", why)
        self.assertIn(b"form#a", self.w.record("20261204-000002-review-bbbb", "observations.json").read_bytes())

    def test_a_record_changed_together_with_its_receipt_is_still_not_the_one_the_execution_recorded(self):
        path = self.w.record("20261204-000001-review-aaaa", "observations.json")
        put(path, path.read_bytes().replace(b"form#a", b"form#b"))
        receipt = self.w.root / "verification/results/20261204-000001-review-aaaa/result.json"
        document = json.loads(receipt.read_bytes())
        for row in document["outputs"]:
            if row["path"].endswith("/observations.json"):
                row.update(sha256=sha(path.read_bytes()), bytes=path.stat().st_size)
        put(receipt, document)
        record, ran = self.again()
        self.assertEqual(ran, 4)
        self.assertEqual(self.why(record), [("its records are not the ones its execution recorded", None)])

    def test_records_that_do_not_bear_the_key_out_are_not_taken(self):
        # Every digest agrees with every other, and the observations are not one for each history asked.
        job = "20261204-000001-review-aaaa"
        observations = json.loads(self.w.record(job, "observations.json").read_bytes())
        observations["deployments"]["pins"]["observations"].pop()
        put(self.w.record(job, "observations.json"), observations)
        execution = json.loads(self.w.record(job, "execution.json").read_bytes())
        execution["measurement"]["records"]["observations.json"] = sha(self.w.record(job, "observations.json").read_bytes())
        put(self.w.record(job, "execution.json"), execution)
        self.w.collect(job)
        record, ran = self.again()
        self.assertEqual(ran, 4)
        self.assertEqual(self.why(record), [("its observations are not one for each history asked", None)])

        # A retained empty result can have consistent digests and still supply no evidence.
        path = self.w.public / "comparison.json"
        comparison = json.loads(path.read_bytes())
        put(path, {**comparison, "questions": []})
        self.w.attempt("20261204-000003-empty-first")
        record, ran = self.again("20261204-000004-empty-repeat")
        self.assertEqual(ran, 0)
        self.assertNotIn("reused", record)
        self.assertIn(("no registered JVM histories to reuse", None), self.why(record))

    def test_an_attempt_no_receipt_is_collected_for_is_not_taken(self):
        shutil.rmtree(self.w.root / "verification/results/20261204-000001-review-aaaa")
        record, ran = self.again()
        self.assertEqual(ran, 4)
        self.assertIn("no collected receipt vouches for its execution record", self.why(record)[0][0])

    def test_an_attempt_that_stopped_or_recorded_no_key_is_not_taken(self):
        job = "20261204-000001-review-aaaa"
        for change, why in ((lambda e: e.update(blocker="public parent q6: made.up.Form did not load"), "it stopped before its observations were recorded"),
                            (lambda e: e.pop("measurement"), "it records no measurement key")):
            with self.subTest(why):
                world = self.w = World(self)
                world.attempt(job)
                execution = json.loads(world.record(job, "execution.json").read_bytes())
                change(execution)
                put(world.record(job, "execution.json"), execution)
                world.collect(job)
                record, ran = self.again()
                self.assertEqual(ran, 4)
                self.assertEqual(self.why(record), [(why, None)])

    def test_two_earlier_attempts_that_disagree_under_one_key_are_not_taken(self):
        self.w.outcome = "form#b"     # the same histories on the same bytes, and another answer: a flake
        second, ran = self.again("20261204-000002-review-bbbb", environ={reuse.FRESH: "1"})
        self.assertEqual((ran, second["key"]), (4, self.first["key"]))
        record, ran = self.again("20261204-000003-review-cccc")
        self.assertEqual(ran, 4)
        note = record["measuredAnew"][-1]
        self.assertEqual(note["why"], "earlier attempts with this key recorded different observations")
        self.assertEqual(note["jobs"], ["20261204-000001-review-aaaa", "20261204-000002-review-bbbb"])

    def test_an_attempt_that_took_its_observations_can_be_taken_in_turn_and_names_who_measured(self):
        self.again("20261204-000002-review-bbbb")
        shutil.rmtree(self.w.root / "verification/results/20261204-000001-review-aaaa")   # only the copy is vouched for now
        record, ran = self.again("20261204-000003-review-cccc")
        self.assertEqual(ran, 0)
        self.assertEqual((record["reused"]["from"], record["reused"]["measuredBy"]),
                         ("20261204-000002-review-bbbb", "20261204-000001-review-aaaa"))

    def test_a_service_a_discovery_route_and_the_switch_always_measure(self):
        runtime = self.w.runtime()
        self.assertIsNone(reuse.unbound(runtime, {"route": {}}, {}))
        self.assertIsNone(reuse.unbound(runtime, {"route": {}}, {reuse.FRESH: "0"}))
        self.assertIn("asked for", reuse.unbound(runtime, {"route": {}}, {reuse.FRESH: "1"}))
        self.assertIn("discovers", reuse.unbound(runtime, {"route": {"discovery": True}}, {}))
        # A fixture that runs a tool of this machine (`jq`, found on /usr/bin): named, and no digest of the key holds it.
        self.assertIn("tools of this machine (jq)", reuse.unbound({**runtime, "fixtureTools": ["jq"]}, {"route": {}}, {}))
        runtime["deployments"]["pins"]["service"] = "postgres"
        self.assertIn("service", reuse.unbound(runtime, {"route": {}}, {}))
        record, ran = self.again(environ={reuse.FRESH: "1"})
        self.assertEqual(ran, 4)
        self.assertEqual(self.why(record), [(f"new measurements were asked for ({reuse.FRESH})", None)])

    def test_the_publisher_checks_a_reuse_against_the_earlier_attempts_collected_records(self):
        record, _ = self.again()
        job = "20261204-000002-review-bbbb"
        execution = json.loads(self.w.record(job, "execution.json").read_bytes())
        took = reuse.checked_reuse(self.w.root, self.w.directory, job, execution)
        self.assertEqual(took, {"from": "20261204-000001-review-aaaa", "measuredBy": "20261204-000001-review-aaaa",
                                "key": record["key"], "records": record["records"]})
        first = json.loads(self.w.record("20261204-000001-review-aaaa", "execution.json").read_bytes())
        self.assertIsNone(reuse.checked_reuse(self.w.root, self.w.directory, "20261204-000001-review-aaaa", first))
        path = self.w.record(job, "observations.json")
        put(path, path.read_bytes().replace(b"form#a", b"form#b"))   # the new attempt's copy is no longer the record taken
        with self.assertRaisesRegex(ValueError, "observations.json is not the record of 20261204-000001-review-aaaa"):
            reuse.checked_reuse(self.w.root, self.w.directory, job, execution)

    def test_the_fields_of_an_attempt_from_before_the_rule_are_read_from_its_records(self):
        job = "20261204-000001-review-aaaa"
        execution = json.loads(self.w.record(job, "execution.json").read_bytes())
        execution.pop("measurement")
        got = reuse.derived(execution, json.loads(self.w.record(job, "observations.json").read_bytes()),
                            self.w.record(job, "runtime.json").read_bytes())
        staged = self.w.root / "again"
        shutil.copytree(self.w.public, staged)
        put(staged / "runtime.json", self.w.runtime())
        now = reuse.fields(self.w.root, execution, self.w.handoff(), sha(self.w.release.encode()), self.w.bound(), staged)
        for name in ("plan", "handoff", "orderedClasspaths", "caller", "inputs", "runtime", "classOrigins"):
            self.assertEqual(got[name], now[name], name)
        self.assertEqual(got["jdk"]["releaseSha256"], now["jdk"]["releaseSha256"])


class TheWorkersOwnPath(unittest.TestCase):
    """project_worker.run_public, with its build, its class-path check and its launcher replaced."""

    def setUp(self):
        self.w = World(self)
        put(self.w.root / "jdk/release", self.w.release)
        put(self.w.public / "runtime.json", self.w.runtime())
        self.launches = 0

    def replay(self, case, record=False, authored=False):
        self.launches += 1
        return self.w.measure(case)

    def run_public(self, job):
        w = self.w
        out = w.directory / "runs" / job
        out.mkdir(parents=True)
        work = Path(tempfile.mkdtemp(dir=w.root, prefix="work-"))
        kept = work / "jars"
        for side in w.jars:
            put(kept / side / "lib.jar", f"lib {side}")
        result = {"schema": "project-execution/v1", "url": URL, "revisions": REVISIONS, "job": job, "rows": [],
                  "planSha256": sha((w.directory / "plan.json").read_bytes()),
                  "handoffSha256": sha((w.directory / "handoff.json").read_bytes())}
        plan = {"url": URL, "revisions": REVISIONS, "route": {"kind": "public-comparison", "provider": "made.up.Form"}}
        handoff = w.handoff()
        with unittest.mock.patch.object(project_worker, "ROOT", w.root), \
                unittest.mock.patch.object(project_worker, "original_jars", lambda handoff, task: json.loads(json.dumps(w.jars))), \
                unittest.mock.patch.object(project_worker, "rebuilt", lambda handoff, task, work, fresh=False: (kept, json.loads(json.dumps(w.jars)), [])), \
                unittest.mock.patch.object(project_worker.public_comparison, "replay", self.replay), \
                unittest.mock.patch.dict(project_worker.os.environ, {reuse.FRESH: ""}):
            with contextlib.redirect_stdout(io.StringIO()):
                project_worker.run_public(plan, handoff, handoff["tasks"][0], w.public, out, work, result)
        put(out / "execution.json", result)
        w.collect(job)
        return result

    def test_a_second_job_after_an_adapter_only_repair_launches_nothing_and_records_what_it_took(self):
        first = self.run_public("20261204-000001-review-aaaa")
        self.assertEqual((self.launches, self.w.readbacks), (1, 4))
        self.assertNotIn("reused", first["measurement"])
        put(self.w.public / "adapters/qualify.py", "# the adapter, repaired")
        second = self.run_public("20261204-000002-review-bbbb")
        self.assertEqual((self.launches, self.w.readbacks), (1, 4))
        self.assertEqual(second["measurement"]["reused"]["from"], "20261204-000001-review-aaaa")
        self.assertEqual(second["rows"], first["rows"])          # the same finite rows, from the same observations
        self.assertEqual(len(second["rows"]), 4)
        self.assertEqual(second["classpath"], first["classpath"])
        # A changed caller is measured again.
        put(self.w.public / "caller/PublicCaller.java", "class PublicCaller { int more; }")
        third = self.run_public("20261204-000003-review-cccc")
        self.assertEqual((self.launches, self.w.readbacks), (2, 8))
        self.assertEqual([n["differs"] for n in third["measurement"]["measuredAnew"]], [["caller"], ["caller"]])


if __name__ == "__main__":
    unittest.main()
