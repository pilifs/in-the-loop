#!/usr/bin/env python3
"""Tests of jobs/setup.py, the command behind `/run-setup`.

  python3 jobs/test_setup.py

Three tiers of what a setup is. In process: a request and what is wrong with it, an operation written from a
lock, and the record's five sections. On a made-up git repository: what the pin job finds (a revision the mirror
lacks, a signature that verifies, one that fails, one whose key is not held, a wrapper's distribution nothing
pinned), a mirror cloned from a repository on loopback and one refused, and a released input matched by blob ids.
And through the pipeline, in a throwaway repository: one request, a pin job, the lock, a task made ready, its
record, and then a domain agent's mid-proof ask for the same case, with no command but the jobs fetching anything.
"""

import contextlib
import fcntl
import functools
import hashlib
import http.server
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
import unittest.mock
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import readiness  # noqa: E402
import sandbox  # noqa: E402
import setup  # noqa: E402
import test_formats  # noqa: E402
import test_readiness  # noqa: E402
from test_formats import Repo  # noqa: E402
from test_readiness import BUILD, Quiet  # noqa: E402
from test_runner_rules import run_steps  # noqa: E402

del test_formats, test_readiness   # their tests are their own: only the helpers are used here

sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

FIX, PARENT = "f" * 40, "a" * 40


def request(**over) -> dict:
    return {"schema": setup.REQUEST, "batch": "made-up", "created": "2026-11-28T19:00:00+00:00", "askedBy": "the setup phase of a made-up run",
            "sources": [{"name": "made-up", "mirror": "~/mirrors/made-up.git", "url": "https://git.example.invalid/made-up.git"}],
            "resolveFrom": ["file:///mirror/", "https://repo.example.invalid/maven2/"],
            "tools": [{"id": "jdk-25", "kind": "jdk", "path": "~/jdks/25"},
                      {"id": "maven-3", "kind": "maven-distribution", "url": "https://dist.example.invalid/maven-3.tar.gz", "sha512": "5" * 128, "as": "downloads/maven-3.tar.gz"}],
            "operation": {"base": {"path": "~/cache/made-up"}, "view": {"env": "MADE_UP_CACHE"}, "reads": ["~/jdks/25"], "door": {"tools": ["gradle"]}},
            "cases": [{"case": "S48", "source": "made-up", "pullRequest": "https://git.example.invalid/made-up/pull/7", "revisions": {"fix": FIX, "parent": PARENT},
                       "jdk": "jdk-25", "tools": ["maven-3"],
                       "tasks": [{"name": "landed-tests", "level": "tests-run", "steps": [{"name": "fix", "run": "bash task.sh fix"}, {"name": "parent", "run": "bash task.sh parent"}],
                                  "tests": {"reports": ["**/TEST-*.xml"], "min": 1}, "outputs": [{"path": "tests.json"}]}]}],
            **over}


def lock(**over) -> dict:
    return {"schema": setup.LOCK, "batch": "made-up", "state": "pinned", "problems": [], "entries": [
        {"id": "source:made-up", "kind": "git-mirror", "name": "made-up", "mirror": "~/mirrors/made-up.git", "how": "held"},
        {"id": f"revision:made-up@{FIX}", "kind": "revision", "source": "made-up", "commit": FIX, "inMirror": True, "cases": [{"case": "S48", "as": "fix"}],
         "signature": {"state": "verified", "kind": "openpgp", "key": "0123456789ABCDEF", "signer": "A Committer"}},
        {"id": f"revision:made-up@{PARENT}", "kind": "revision", "source": "made-up", "commit": PARENT, "inMirror": True, "cases": [{"case": "S48", "as": "parent"}],
         "signature": {"state": "not-checked", "kind": "openpgp", "key": "FEDCBA9876543210", "why": "its key is not among the batch's keys, and no key is looked up outside"}},
        {"id": "tool:jdk-25", "kind": "jdk", "path": "~/jdks/25", "tree": {"sha256": "1" * 64, "files": 400, "bytes": 300000000}},
        {"id": "tool:maven-3", "kind": "maven-distribution", "url": "https://dist.example.invalid/maven-3.tar.gz", "sha512": "5" * 128, "pinnedBy": ["the request"],
         "as": "downloads/maven-3.tar.gz"}], **over}


def sections(text: str) -> dict | None:
    """The five sections of a page's setup record, by name, or None when the page has no such record. A section
    that is not there is absent from the answer: a reader says which."""
    m = re.search(rf"^{re.escape(setup.HEADING)}[ \t]*$(.*?)(?=^#{{1,2}} |\Z)", text, flags=re.M | re.S)
    if not m:
        return None
    found = {}
    for name, title in setup.SECTIONS:
        body = re.search(rf"^### {re.escape(title)}[ \t]*$(.*?)(?=^#{{1,3}} |\Z)", m.group(1), flags=re.M | re.S)
        if body and body.group(1).strip():
            found[name] = body.group(1).strip()
    return found


class TheRequestAndTheRecord(unittest.TestCase):
    def test_manifest_instructions_name_the_command_that_submits_them(self):
        import shlex
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as folder, patch.object(setup, "ROOT", Path(folder)), \
                patch.object(setup, "queue_view", return_value={}), patch.object(setup, "read_lock", return_value=lock()):
            path = Path(folder) / "request.json"
            setup.write_json(path, request())
            for phase in ("pin", "tasks"):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(setup.main([phase, str(path)]), 0)
                result = json.loads(out.getvalue())
                self.assertEqual(shlex.split(result["next"][0]),
                                 ["python3", "jobs/pipeline.py", "submit", "--manifest", result["manifest"]])
                self.assertEqual(shlex.split(result["next"][2])[-2:], ["--phase", phase])
                if phase == "tasks":
                    task, = result["tasks"]
                    operation = json.loads((Path(folder) / task["operation"]).read_text())
                    self.assertEqual(readiness.key(operation), task["key"])
                    row, = json.loads((Path(folder) / result["manifest"]).read_bytes())["rows"]
                    self.assertEqual(row["override"]["needs"], [{"readiness": task["key"]}])

    def test_repin_reads_superseded_source_evidence_after_collection(self):
        path = "verification/setups/made-up/pins.json"
        old, new = b'{"batch":"made-up","state":"blocked"}\n', b'{"batch":"made-up","state":"pinned"}\n'
        job = {"id": "first-pin", "result": {"where": "collected", "status": "passed", "path": "verification/results/first-pin"}}
        folder = job["result"]["path"]
        receipt = json.dumps({"status": "passed", "outputs": [{"path": path, "sha256": setup.sha256(old)}]}).encode()
        delta = b"--- /dev/null\n+++ b/" + path.encode() + b"\n@@ -0,0 +1 @@\n+" + old
        history = {folder + "/result.json": receipt, folder + "/changes.diff": delta, path: new}
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.object(setup, "ROOT", Path(tmp)), \
             unittest.mock.patch.object(setup, "shown", side_effect=lambda rev, name: history.get(name)):
            (Path(tmp) / path).parent.mkdir(parents=True)
            (Path(tmp) / path).write_bytes(new)
            (Path(tmp) / folder).mkdir(parents=True)
            (Path(tmp) / folder / "result.json").write_bytes(receipt)
            self.assertEqual(setup.output_of(job, path, historical=True), (old, "passed"))
            with self.assertRaisesRegex(setup.Problem, "another digest"):
                setup.output_of(job, path)
            # The same digest is required if the historical output cannot be recovered.
            history[folder + "/changes.diff"] = delta.replace(old, new)
            with unittest.mock.patch.object(setup.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "")):
                with self.assertRaisesRegex(setup.Problem, "another digest"):
                    setup.output_of(job, path, historical=True)
            history[folder + "/result.json"] = b'{"status":"failed","outputs":[]}'
            self.assertEqual(setup.output_of(job, path, historical=True), (None, "failed"))
            history[folder + "/result.json"] = json.dumps({"status": "passed", "outputs": [{"path": path}]}).encode()
            with self.assertRaisesRegex(setup.Problem, "recorded no digest"):
                setup.output_of(job, path, historical=True)

    @unittest.mock.patch.object(setup, "mark_wait", new=lambda *args: None)  # a setup agent may run this in its own workspace
    def test_transfer_10_short_pin_rounds_return_in_the_same_cycle(self):
        # Replay D003–D007. The two long batches were still out; the three pins already had results on another line.
        source = HERE / "fixtures/transfer-10-waits.json"
        for item in json.loads(source.read_bytes()):
            pin = item["batch"].endswith("-pin")
            job = item.get("job", "still-running")
            document = {"batch": item["batch"], "title": "transfer-10", "rows": {"pin" if pin else "case": {"current": job, "history": []}}}
            status = {"idle": False, "jobs": [{"id": job, "state": "recorded-elsewhere" if pin else "running",
                                               "result": {"status": item.get("status")}}]}
            problems = ["pin withheld"] if item.get("status") == "failed" else []
            with self.subTest(item["decision"]), unittest.mock.patch.object(setup.batch, "read_map", return_value=document), \
                 unittest.mock.patch.object(setup, "queue_view", return_value=status), \
                 unittest.mock.patch.object(setup, "compose_lock", return_value={"state": "blocked" if problems else "pinned", "problems": problems}):
                code, report = setup.setup_wait({"batch": "concurrency-transfer-10"}, "request.json", "pin" if pin else "tasks", 0)
                self.assertEqual((code, report["outcome"]), ((1, "blocked") if problems else (0, "settled")) if pin else (3, "timeout"))

        # A queue-wide view only names the remote commit. The result itself supplies the verdict.
        request_path = "request.json"
        jobs = {"idle": True, "jobs": [{"id": job, "state": "recorded-elsewhere", "why": "merge it",
                                        "result": {"where": "other-head", "commit": "c" * 40}}]}
        with unittest.mock.patch.object(setup.batch, "read_map", return_value=document), \
             unittest.mock.patch.object(setup, "queue_view", return_value=jobs), \
             unittest.mock.patch.object(setup, "shown", return_value=b'{"status":"passed"}'):
            code, report = setup.setup_wait({"batch": "concurrency-transfer-10"}, request_path, "tasks", 0)
            self.assertEqual((code, report["rows"][0]["status"]), (0, "passed"))
            self.assertNotIn("merge", report["rows"][0]["why"])

    def test_a_wait_is_marked_for_the_setup_run_at_work_in_this_checkout_and_for_nobody_else(self):
        document = {"batch": "made-up", "title": "made-up", "rows": {"case": {"current": "job-1", "history": []}}}
        status = {"idle": False, "jobs": [{"id": "job-1", "state": "running"}]}
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.object(setup, "ROOT", Path(tmp)), \
             unittest.mock.patch.object(setup.batch, "read_map", return_value=document), \
             unittest.mock.patch.object(setup, "queue_view", return_value=status):
            state = Path(tmp) / "verification/.state"
            wait = functools.partial(setup.setup_wait, {"batch": "made-up"}, "request.json", "tasks", 0)
            self.assertEqual((wait()[0], state.exists()), (3, False))
            state.mkdir(parents=True)
            (state / "setup-run.json").write_text('{"run": "single-made-up-setup", "leg": 2, "generation": "1"}')
            self.assertEqual((wait()[0], (state / "setup-waits").exists()), (3, False))  # its loop is gone
            with (state / "setup-run.json").open() as held:
                fcntl.flock(held, fcntl.LOCK_EX)
                self.assertEqual(wait()[0], 3)
            self.assertEqual(json.loads((state / "setup-waits/single-made-up-setup.json").read_bytes()),
                             {"batch": "made-up", "phase": "tasks", "leg": 2, "rows": {"case": "job-1"}, "generation": "1"})

    def test_a_request_says_everything_that_is_wrong_with_it_before_anything_is_written(self):
        self.assertEqual(setup.problems(request()), [])
        wrong = request(batch="Made Up", created="yesterday", resolveFrom=["repo.example.invalid"],
                        tools=[{"id": "jdk-25", "kind": "jdk"}, {"id": "dist", "kind": "gradle-distribution"}],
                        cases=[{"case": "S48", "source": "another", "revisions": {"fix": "abc123"}, "jdk": "jdk-26",
                                "tasks": [{"name": "landed-tests", "level": "tests-run", "steps": [{"run": "true"}]}, {"name": "Build It", "level": "compiles", "steps": []}],
                                "released": {"candidates": [{"coordinates": "g:a:1"}]}},
                               {"case": "S49", "source": "made-up", "tasks": []}],
                        replacements=[{"dead": "https://repo.gone.example/", "standIn": "https://mirror.example.org/"}])
        said = "\n".join(setup.problems(wrong))
        for part in ("`batch` names the setup", "`created` is when the setup was asked for", "`resolveFrom` lists the repositories",
                     "tool jdk-25: a jdk is a folder on the runner", "tool dist: a gradle-distribution has a `url`, or is the distribution of the wrapper",
                     "case S48: `source` is one of the request's sources (made-up)", "case S48: `revisions` gives each side its full commit id",
                     "case S48: it names the tool 'jdk-26'", "case S48, task landed-tests: at the level tests-run a task says how its tests are counted",
                     "case S48: a task has a `name` of its own", "case S48: `released` names the candidate releases",
                     "case S49: its `revisions` (each a full commit id), or the `pullRequest` that names them",
                     "a proposed replacement is"):
            self.assertIn(part, said)
        self.assertEqual(setup.problems({"schema": "something-else"}), [f"schema is not {setup.REQUEST!r}"])

    def test_an_operation_reads_and_pins_by_the_locks_digests_and_names_the_entries_it_uses(self):
        asked = request()
        case, = asked["cases"]
        operation = setup.operation_of(asked, case, case["tasks"][0], lock())
        self.assertEqual(readiness.problems(operation), [])
        # The JDK the request's operations declare is read against the lock's digest of its tree; the mirror is declared.
        self.assertEqual(operation["reads"], [{"path": "~/jdks/25", "sha256": "1" * 64}, "~/mirrors/made-up.git"])
        self.assertEqual(operation["pinned"], [{"path": "downloads/maven-3.tar.gz", "url": "https://dist.example.invalid/maven-3.tar.gz", "sha512": "5" * 128}])
        self.assertEqual(operation["lock"], {"file": "verification/setups/made-up/input-lock.json",
                                             "entries": sorted([f"revision:made-up@{FIX}", f"revision:made-up@{PARENT}", "tool:jdk-25", "tool:maven-3"])})
        self.assertEqual((operation["level"], operation["consumer"], operation["repositories"], operation["door"], operation["task"]["tests"]),
                         ("tests-run", "S48", asked["resolveFrom"], {"tools": ["gradle"]}, {"reports": ["**/TEST-*.xml"], "min": 1}))
        self.assertEqual(operation["describes"]["revisions"], {"fix": FIX, "parent": PARENT})
        # Another digest in the lock is another operation: a receipt for the one says nothing of the other.
        other = lock()
        other["entries"][3]["tree"]["sha256"] = "2" * 64
        self.assertNotEqual(readiness.key(setup.operation_of(asked, case, case["tasks"][0], other)), readiness.key(operation))
        # Who asked mid-proof, and for want of what, is not what is asked: the same task is the same operation.
        again = {**case["tasks"][0], "missing": "the plugin's harness", "askedBy": "a domain agent"}
        asked_again = setup.operation_of(asked, case, again, lock())
        self.assertEqual((readiness.key(asked_again), asked_again["requestedBy"]), (readiness.key(operation), {"missing": "the plugin's harness", "askedBy": "a domain agent"}))
        # A lock that does not hold what the case names is no lock for it.
        without = lock(entries=[e for e in lock()["entries"] if e["id"] != "tool:maven-3"])
        with self.assertRaisesRegex(setup.Problem, "the lock has no entry tool:maven-3"):
            setup.operation_of(asked, case, case["tasks"][0], without)
        gone = lock()
        gone["entries"][2]["inMirror"] = False
        with self.assertRaisesRegex(setup.Problem, f"the lock does not hold revision:made-up@{PARENT}"):
            setup.operation_of(asked, case, case["tasks"][0], gone)

    def test_a_lock_is_held_to_its_schema(self):
        self.assertEqual(setup.lock_problems(lock()), [])
        self.assertEqual(setup.lock_problems({"schema": "release-inputs"}), [f"schema is not {setup.LOCK!r}"])
        twice = lock()
        twice["entries"].append(dict(twice["entries"][-1]))
        self.assertIn("two entries have the id tool:maven-3", setup.lock_problems(twice))
        self.assertIn("a lock with problems is not pinned", setup.lock_problems(lock(problems=["a revision the mirror lacks"])))
        try:
            import jsonschema  # noqa: F401
        except ImportError:
            self.skipTest("jsonschema is not installed: the schema's own rules are not checked here")
        # What the schema adds: a signature has one of four states, a revision its commit id, a file its digest's shape.
        wrong = lock()
        wrong["entries"][1]["signature"] = {"state": "probably fine"}
        wrong["entries"][2]["commit"] = "abc123"
        wrong["entries"][4]["sha512"] = "5" * 64
        wrong["entries"].append({"id": "tool:other", "kind": "container-image"})
        said = "\n".join(setup.lock_problems(wrong))
        for part in ("entries/1/signature/state: 'probably fine' is not one of", "entries/2/commit: 'abc123' does not match", "entries/4/sha512", "entries/5/kind: 'container-image' is not one of"):
            self.assertIn(part, said)
        released = {"id": "released:S16:g:a:1", "kind": "released-input", "case": "S16", "coordinates": "g:a:1"}
        self.assertTrue(any("'evidence' is a required property" in line for line in setup.lock_problems(lock(entries=[released]))))

    # guards: esc-9248288247824aef8feceefd20471776
    def test_first_mirror_entries_pass_the_lock_reader(self):
        # VF-150. Script what Git finds, independently of the words the reader allows.
        try:
            import jsonschema  # noqa: F401
        except ImportError:
            self.skipTest("VF-150 unverified without jsonschema")

        for initial, expected in [
            ("", "held"), ("missing", "fetched"),
            ("shallow", "unshallowed"), ("shallow missing", "unshallowed"),
            ("absent", "cloned"), ("absent missing", "cloned"),
            ("absent shallow", "cloned"), ("absent shallow missing", "cloned"),
        ]:
            with self.subTest(initial), tempfile.TemporaryDirectory() as folder:
                mirror = Path(folder) / "made-up.git"
                source = {"name": "made-up", "mirror": str(mirror), "url": (Path(folder) / "source").as_uri()}
                needs = set(initial.split())

                def create(path):
                    path.mkdir()
                    (path / "HEAD").touch()

                def git(args, **_):
                    if "cat-file" in args:
                        return subprocess.CompletedProcess(args, int("missing" in needs))
                    if "rev-parse" in args:
                        return subprocess.CompletedProcess(args, 0, b"true" if "shallow" in needs else b"false")
                    if "clone" in args:
                        needs.remove("absent")
                        create(Path(args[-1]))
                    elif "fetch" in args:
                        needs.remove("shallow" if "--unshallow" in args else "missing")
                    else:
                        self.fail(args)
                    return subprocess.CompletedProcess(args, 0)

                if "absent" not in needs:
                    create(mirror)
                problems = []
                with unittest.mock.patch.object(setup.subprocess, "run", git):
                    entry = setup._obtain(source, [FIX], problems, [], [])
                self.assertEqual((problems, needs), ([], set()))
                self.assertEqual(setup.lock_problems(lock(entries=[entry])), [], entry)
                self.assertEqual(entry["how"], expected)
                invalid = setup.lock_problems(lock(entries=[{**entry, "how": "other"}]))
                self.assertEqual([error.partition(": ")[0] for error in invalid], ["entries/0/how"])

    def test_staged_and_collected_outputs_follow_the_job_across_workspaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner = {"runner": {"elsewhere": {"root": tmp}}}
            stale = {"state": "queued", "id": "20261213-test"}
            result = Path(tmp) / "verification/.state/results" / stale["id"] / "result.json"
            result.parent.mkdir(parents=True)
            result.write_text(json.dumps({"id": "another", "status": "passed"}))
            self.assertEqual(setup.settled_job(stale, runner), stale)
            result.write_text(json.dumps({"id": stale["id"], "status": "failed"}))
            job = setup.settled_job(stale, runner)
            self.assertEqual((job["state"],job["result"]["where"],job["result"]["status"]), ("finished","staged-elsewhere","failed"))
            saved = {**stale, "state":"recorded-elsewhere", "result":{"where":"other-head","commit":"a"*40}}
            with unittest.mock.patch.object(setup, "shown", return_value=result.read_bytes()):
                job = setup.settled_job(saved, runner)
                self.assertEqual((job["state"],job["result"]["status"],job["result"]["commit"]), ("collected","failed","a"*40))

    def test_a_tasks_job_needs_its_readiness_runs_with_no_network_and_promises_its_tests(self):
        asked = request()
        with unittest.mock.patch.object(setup, "ROOT", Path("/nowhere")):
            plan = setup.planned(asked, lock())
            manifest = setup.tasks_manifest(asked, "request.json", plan)
        row, = manifest["rows"]
        job = row["override"]
        self.assertEqual((manifest["batch"], manifest["created"], row["row"], job["purpose"], job["needs"], job["environment"]),
                         ("made-up", asked["created"], "S48-landed-tests", "test", [{"readiness": plan[0]["key"]}], {"network": "none"}))
        self.assertNotIn("promises", job["steps"][0])
        self.assertEqual(job["steps"][1]["promises"], {"tests": {"reports": ["verification/setups/made-up/out/S48/landed-tests/**/TEST-*.xml"],
                                                               "aggregate": True, "min": 1}})
        self.assertEqual(job["outputs"], ["verification/setups/made-up/out/S48/landed-tests/tests.json"])
        self.assertIn('export ITL_READINESS_OUT="$PWD/verification/setups/made-up/out/S48/landed-tests" && bash task.sh fix', job["steps"][0]["run"])

    def test_the_record_names_what_is_under_the_users_home_with_a_tilde_and_the_request_and_the_receipt_keep_their_paths(self):
        # Until 2026-12-06 a record's "Resolved from" line, and a withheld task's reason, named the local mirror by a
        # `file://` address under the user's home: the record is committed and copied into the brief.
        home = "/home/made-up-reader"
        mirror = f"file://{home}/.cache/in-the-loop/made-up-mirror/"
        asked = request(resolveFrom=[mirror, "https://repo.example.org/m/"])
        self.assertEqual(setup.problems(asked), [])
        with tempfile.TemporaryDirectory() as root, unittest.mock.patch.object(setup, "ROOT", Path(root)), \
                unittest.mock.patch.object(Path, "home", classmethod(lambda cls: Path(home))):
            plan, = setup.planned(asked, lock())
            place = Path(root) / readiness.FOLDER / "receipts" / f"{plan['key']}.json"
            setup.write_json(place, {"state": "failed", "key": plan["key"], "stage": "fetch", "outcome": "absent", "rounds": [],
                                     "why": f"g:a:1: {mirror}g/a/1/a-1.pom: no such file; https://repo.example.org/m/g/a/1/a-1.pom: HTTP 404"})
            before = place.read_bytes()
            held = setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": [{"key": plan["key"], "state": "withheld"}]}, [])
            page = setup.render(held)
            for text in (json.dumps(held), page):
                self.assertNotIn(home, text)
            self.assertEqual(held["resolveFrom"], ["file://~/.cache/in-the-loop/made-up-mirror/", "https://repo.example.org/m/"])
            self.assertIn("Resolved from, in order: `file://~/.cache/in-the-loop/made-up-mirror/`, `https://repo.example.org/m/`.", page)
            self.assertIn("g:a:1: file://~/.cache/in-the-loop/made-up-mirror/g/a/1/a-1.pom: no such file", held["withheld"][0]["why"])
            self.assertEqual(setup.portable({"kept": f"{home}/.cache/tree", "n": 3, "in": ["-home-made-up-reader-code-x"]}),
                             {"kept": "~/.cache/tree", "n": 3, "in": ["-home-user-code-x"]})
            self.assertEqual(setup.portable({"read": (f"{home}/a", [f"{home}"])}), {"read": ["~/a", ["~"]]}, "a tuple too, and the home at the end of a text")
            # What the tools read to find those files keeps the path they need.
            self.assertEqual((asked["resolveFrom"][0], place.read_bytes()), (mirror, before))

    def test_the_record_has_its_five_sections_whatever_happened_and_a_page_takes_it_whole(self):
        asked = request(replacements=[{"dead": "https://repo.gone.example/libs/", "standIn": "https://mirror.example.org/libs/", "evidence": "the project's notice of 2024"}])
        calls = [{"by": "the setup agent", "what": "S48 is set up at both pins from the module's own build.", "why": "its build configures", "case": "S48", "rely": "may"}]
        # Nothing pinned yet: the record says so, in every section.
        early = setup.record(asked, "request.json", None, {"jobs": [], "readiness": []}, calls)
        self.assertEqual((early["ready"], [w["what"] for w in early["withheld"]], early["rely"]["mayNot"][0]),
                         ([], ["the pin"], "Nothing of this setup: its inputs are not pinned."))
        page = setup.render(early)
        self.assertEqual(sorted(sections(page)), sorted(name for name, _ in setup.SECTIONS))
        self.assertIn("no input lock has been composed", sections(page)["withheld"])
        self.assertIn("proposes https://mirror.example.org/libs/ as the stand-in", sections(page)["judgments"])
        self.assertIn("only a person adds it", sections(page)["judgments"])
        # Pinned, and the one task's receipt is ready (read from the working copy).
        with tempfile.TemporaryDirectory() as root, unittest.mock.patch.object(setup, "ROOT", Path(root)):
            plan, = setup.planned(asked, lock())
            receipt = {"state": "ready", "key": plan["key"], "level": "tests-run", "lock": plan["operation"]["lock"], "starts": {"fetchRun": 1, "offline": 1},
                       # As jobs/readiness.py writes it: what the offline run that passed showed is under `offline.evidence`.
                       "rounds": [{"n": 1, "result": "passed"}], "offline": {"round": 1, "evidence": {"executed": 12, "promised": {"min": 1}}}, "fetch": {"files": 3, "bytes": 10, "outside": {"files": 0, "bytes": 0}},
                       "bundle": {"digest": "d" * 64}, "warnings": []}
            setup.write_json(Path(root) / readiness.FOLDER / "receipts" / f"{plan['key']}.json", receipt)
            done = setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": [{"key": plan["key"], "state": "ready"}]}, calls)
            ready, = done["ready"]
            self.assertEqual((ready["case"], ready["task"], ready["level"], ready["testsExecuted"], ready["lock"], ready["starts"]),
                             ("S48", "landed-tests", "tests-run", 12, plan["operation"]["lock"]["entries"], {"fetchRun": 1, "offline": 1}))
            self.assertEqual(done["withheld"], [])
            self.assertIn(f"S48 landed-tests: ready at `tests-run` by receipt `{plan['key'][:12]}`", done["rely"]["may"][0])
            self.assertIn("12 test(s) executed", done["rely"]["may"][0])
            self.assertTrue(any(f"revision `{FIX}` of made-up: in the mirror, and its signature verifies" in line for line in done["rely"]["may"]))
            self.assertTrue(any(f"revision `{PARENT}` of made-up is pinned by its id alone: signed, key not held: not checked" in line and "FEDCBA9876543210" in line
                                for line in done["rely"]["mayNot"]))
            self.assertTrue(any("S48: S48 is set up at both pins" in line for line in done["rely"]["may"]))
            # A file at the receipt's place that says `ready` and shows none of it (another operation's, another level's,
            # no offline run that passed, no bundle) makes nothing ready: the record says what it lacks.
            for change, why in (({"key": "0" * 64}, "it is the receipt of another operation (000000000000)"), ({"level": "builds"}, "it is at the level builds, not tests-run"),
                                ({"rounds": [{"n": 1, "result": "failed"}]}, "it records no offline run that passed"), ({"rounds": []}, "it records no offline run that passed"),
                                ({"bundle": None}, "it names no bundle")):
                setup.write_json(Path(root) / readiness.FOLDER / "receipts" / f"{plan['key']}.json", {**receipt, **change})
                bare = setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": [{"key": plan["key"], "state": "ready"}]}, [])
                self.assertEqual((bare["ready"], [(w["stage"], w["outcome"]) for w in bare["withheld"]]), ([], [("receipt", "not-a-receipt")]), change)
                self.assertIn(why, bare["withheld"][0]["why"])
                self.assertIn(f"S48 landed-tests: no readiness at `tests-run`: the receipt on file does not show one ({why}).", bare["rely"]["mayNot"])
            setup.write_json(Path(root) / readiness.FOLDER / "receipts" / f"{plan['key']}.json", {"state": "ready"})
            self.assertEqual(setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": []}, [])["ready"], [])
            # The same task withheld: it is in that section with its stage and outcome, and nothing says it is ready.
            setup.write_json(Path(root) / readiness.FOLDER / "receipts" / f"{plan['key']}.json",
                             {"state": "failed", "key": plan["key"], "stage": "fetch", "outcome": "absent", "why": "no authorised source has g:a:1", "rounds": []})
            held = setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": [{"key": plan["key"], "state": "withheld"}]}, [])
            self.assertEqual((held["ready"], [(w["stage"], w["outcome"]) for w in held["withheld"]]), ([], [("fetch", "absent")]))
            self.assertIn("S48 landed-tests: no readiness at `tests-run` (withheld at the fetch stage, absent).", held["rely"]["mayNot"])
            # VF-088: a receipt written before the fix holds a redirect's signed URL in its reason and its asked address.
            # The record, as JSON and as the page made from it, keeps neither query; the receipt on file is left as it was.
            # Built at run time, so that no source blob holds a whole parameter and value (the checkpoint refuses one).
            amz = "X-Amz-"
            signed = f"https://b.s3.example.invalid/m/g-a-1.jar?{amz}Credential={'MADEUP' + 'CRED'}%2F1&{amz}Signature={'madeup' + '0123456789abcdef'}"
            old = {"state": "failed", "key": plan["key"], "stage": "fetch", "outcome": "unauthorized-source", "rounds": [],
                   "why": f"https://repo.example.org/m/g-a-1.jar is sent on to {signed}, which is not allowed", "asked": signed}
            place = Path(root) / readiness.FOLDER / "receipts" / f"{plan['key']}.json"
            setup.write_json(place, old)
            before_bytes = place.read_bytes()
            legacy = setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": [{"key": plan["key"], "state": "withheld"}]}, [])
            setup.write_json(Path(root) / "setup-record.json", legacy)
            for text in ((Path(root) / "setup-record.json").read_text(), setup.render(legacy)):
                for value in ("MADEUPCRED", "madeup0123456789", "X-Amz-Signature=", "X-Amz-Credential="):
                    self.assertNotIn(value, text)
            row, = legacy["withheld"]
            self.assertEqual(row["asked"], "https://b.s3.example.invalid/m/g-a-1.jar?…")
            self.assertIn("g-a-1.jar?…, which is not allowed", row["why"])
            self.assertIn("Asked: `https://b.s3.example.invalid/m/g-a-1.jar?…`.", setup.render(legacy))
            self.assertEqual(place.read_bytes(), before_bytes, "the receipt itself is left as it was")
        # A page with other sections takes the record in place of the one it had, and keeps the rest.
        before = "# Setup of made-up\n\nWhat the agent did.\n\n## Setup record\n\nan older record\n\n## After it\n\nkept\n"
        after = setup.into_page(before, setup.render(done))
        self.assertNotIn("an older record", after)
        self.assertTrue(after.startswith("# Setup of made-up\n\nWhat the agent did.\n\n## Setup record\n\n") and after.endswith("## After it\n\nkept\n"))
        self.assertEqual(sorted(sections(after)), sorted(name for name, _ in setup.SECTIONS))
        self.assertIsNone(sections("# A page\n\n## Setup Agent Notes\n\nfree prose\n"))
        # A section someone emptied or cut is absent from what a reader gets: it can say which.
        cut = after.replace("### What was withheld, and why\n\nNothing.", "### What was withheld, and why\n")
        self.assertNotIn("withheld", sections(cut))

    def test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_and_a_pull_request_of_its_own_repository(self):
        def said(**over):
            return "\n".join(setup.problems(request(**over)))

        def case(**over):
            return [{**request()["cases"][0], **over}]

        def task(**over):
            return case(tasks=[{**request()["cases"][0]["tasks"][0], **over}])
        # The folder is where the tool writes: one of the setup's own under verification/, and none of the pipeline's.
        for folder in ("verification/results/2026", "verification/jobs", "verification/../llm-dlc", "llm-dlc/traces", "/etc", "verification/setups/a b", "verification"):
            self.assertIn("`folder` is a folder of the setup's own under verification/", said(folder=folder), folder)
        self.assertEqual(said(folder="verification/merged-pr-links/s01-s50/setup-sample/pins"), "")
        source = request()["sources"][0]
        for url in ("git@git.example.invalid:made-up.git", "ext::sh -c id", "-oProxyCommand=x"):       # what git would take for something other than an address
            self.assertIn("source made-up: `url` is where the repository is cloned from", said(sources=[{**source, "url": url}]), url)
        self.assertIn("source made-up: `tags` lists the tags to pin", said(sources=[{**source, "tags": "v1"}]))
        self.assertIn("source made-up: `mirror` is a whole path", said(sources=[{**source, "mirror": "mirrors/made-up.git"}]))
        tool = {"id": "dist", "kind": "gradle-distribution", "url": "https://dist.example.invalid/d.zip"}
        for change, why in (({"sha256": "abc"}, "`sha256` is 64 hexadecimal digits"), ({"sha512": "5" * 64}, "`sha512` is 128 hexadecimal digits"),
                            ({"checksumFile": "d.zip.sha256"}, "`checksumFile` is a whole path"), ({"tree": "gradle-8"}, "`tree` is a whole path"), ({"path": "d.zip"}, "`path` is a whole path"),
                            ({"url": "dist.example.invalid/d.zip"}, "`url` is where the file is published"), ({"as": "../d.zip"}, "`as` is where a task finds the file"),
                            ({"wrapperOf": {"source": "another", "revision": FIX}}, "`wrapperOf` is"), ({"wrapperOf": {"source": "made-up", "revision": "HEAD"}}, "`wrapperOf` is")):
            self.assertIn(f"tool dist: {why}", said(tools=[*request()["tools"], {**tool, **change}]), change)
        # A pull request names its revisions by the refs of its own repository: another repository's number is something else here.
        self.assertIn("case S48: its pull request is https://git.example.invalid/another/pull/7, and its source is https://git.example.invalid/made-up.git: another repository's",
                      said(cases=case(pullRequest="https://git.example.invalid/another/pull/7")))
        self.assertEqual(said(cases=case(pullRequest="https://GIT.example.invalid/made-up/pull/7/files")), "")
        for change, why in (({"steps": [{"name": "fix", "run": ""}]}, "`steps` are the task itself"), ({"steps": [{"name": "fix", "run": ["bash", "task.sh"]}]}, "`steps` are the task itself"),
                            ({"tests": {"min": 0}}, "at the level tests-run a task says how its tests are counted"), ({"tests": {"min": True}}, "at the level tests-run"),
                            ({"outputs": [{"path": "../../results/tests.json"}]}, "`outputs` are files the task writes"), ({"outputs": ["/etc/passwd"]}, "`outputs` are files the task writes")):
            self.assertIn(f"case S48, task landed-tests: {why}", said(cases=task(**change)), change)
        candidate = {"coordinates": "g:a:1", "sources": "~/releases/a-1-sources.jar", "jar": "~/releases/a-1.jar"}
        self.assertEqual(said(cases=case(released={"candidates": [candidate], "files": ["module/src/main/java/a/B.java"]})), "")
        self.assertIn("case S48: `released.files` names files of the repository", said(cases=case(released={"candidates": [candidate], "files": ["../B.java"]})))
        self.assertIn("case S48: `released` names the candidate releases", said(cases=case(released={"candidates": [{**candidate, "jar": None}]})))

    def test_an_operation_is_held_to_the_lock_entries_it_names(self):
        asked = request()
        case, = asked["cases"]
        # A file the task is given in no form (no place in its view, no unpacked tree) would be named as used and never reach it.
        nowhere = lock()
        nowhere["entries"][4].pop("as")
        with self.assertRaisesRegex(setup.Problem, "the tool maven-3 is a file the task is given in no form"):
            setup.operation_of(asked, case, case["tasks"][0], nowhere)
        unpacked = lock()
        unpacked["entries"][4].pop("as")
        unpacked["entries"][4]["unpacked"] = {"path": "~/tools/maven-3", "sha256": "3" * 64, "files": 10, "bytes": 100, "comparedWithArchive": True}
        self.assertIn({"path": "~/tools/maven-3", "sha256": "3" * 64}, setup.operation_of(asked, case, case["tasks"][0], unpacked)["reads"])
        # The request pins the same path itself, by another digest: the operation would name the lock's entry and run on something else.
        clash = request()
        clash["operation"]["pinned"] = [{"path": "downloads/maven-3.tar.gz", "url": "https://dist.example.invalid/maven-3.tar.gz", "sha512": "6" * 128}]
        with self.assertRaisesRegex(setup.Problem, "gives downloads/maven-3.tar.gz another sha512 than the lock's entry tool:maven-3"):
            setup.operation_of(clash, clash["cases"][0], clash["cases"][0]["tasks"][0], lock())
        clash["operation"]["pinned"][0]["sha512"] = "5" * 128
        self.assertEqual(setup.operation_of(clash, clash["cases"][0], clash["cases"][0]["tasks"][0], lock())["pinned"], clash["operation"]["pinned"])

    def test_a_request_whose_inputs_changed_is_pinned_by_another_job_and_one_that_gained_a_task_is_not(self):
        asked = request()
        first = setup.pin_manifest(asked, "request.json")
        self.assertIn(f"--inputs {setup.inputs_digest(asked)}", first["rows"][0]["override"]["steps"][0]["run"])
        # One more task (a mid-proof ask) is the same pin: nothing of it is pinned again.
        more = request()
        more["cases"][0]["tasks"].append({"name": "another", "level": "builds", "steps": [{"run": "true"}]})
        self.assertEqual(setup.pin_manifest(more, "request.json")["rows"], first["rows"])
        # A revision put right, a tool's digest, a tag, the keys, a released candidate: each is other work, and so another job.
        for change in (lambda r: r["cases"][0]["revisions"].update(parent="b" * 40), lambda r: r["tools"][1].update(sha512="6" * 128),
                       lambda r: r["sources"][0].update(tags=["v1"]), lambda r: r.update(keys="~/keys"),
                       lambda r: r["cases"][0].update(released={"candidates": [{"coordinates": "g:a:1", "sources": "~/a-sources.jar", "jar": "~/a.jar"}]})):
            other = request()
            change(other)
            self.assertNotEqual(setup.pin_manifest(other, "request.json")["rows"][0]["override"]["steps"], first["rows"][0]["override"]["steps"])
        # A request path with a space or a quote in it is one word of the step's command.
        self.assertIn("pin 'a request; true.json' --run", setup.pin_manifest(asked, "a request; true.json")["rows"][0]["override"]["steps"][0]["run"])

    def test_a_run_form_is_a_jobs_step_for_the_inputs_it_was_written_for_and_a_session_that_runs_one_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            path, out = Path(root) / "request.json", Path(root) / "out.json"
            path.write_text(json.dumps(request(cases=[{**request()["cases"][0], "released": {"candidates": [{"coordinates": "g:a:1", "sources": "~/a-sources.jar", "jar": "~/a.jar"}]}}])))
            for command in (["pin", str(path), "--run", "--out", str(out)], ["released", str(path), "--case", "S48", "--run", "--out", str(out)]):
                said = io.StringIO()
                with unittest.mock.patch.dict(os.environ), unittest.mock.patch.object(setup, "pin") as pin, unittest.mock.patch.object(setup, "released") as released, \
                        contextlib.redirect_stderr(said):
                    os.environ.pop("VERIFY_JOB_ID", None)
                    self.assertEqual(setup.main(command), 2)
                    self.assertIn("--run is the step of a job, and this is not one", said.getvalue())
                    os.environ["VERIFY_JOB_ID"] = "20261128-190000-a-made-up-job"
                    self.assertEqual(setup.main([*command, "--inputs", "0" * 64]), 2)
                    self.assertIn("the request's inputs are not the ones this job was written for (000000000000)", said.getvalue())
                    self.assertEqual((pin.called, released.called, out.exists()), (False, False, False))

    def test_what_the_machine_may_fetch_from_is_read_from_the_runners_settings_and_never_from_the_steps_environment(self):
        import pipeline
        settings = {"runner": {"fetch_allow": ["https://repo.example.invalid/maven2/"], "fetch_local": ["127.0.0.1"]}}
        with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_ALLOW": '["https://anywhere.example.invalid/"]', "ITL_FETCH_RULE": '{"local": ["anywhere.example.invalid"]}'}), \
                unittest.mock.patch.object(pipeline, "load_config", return_value=settings):
            self.assertEqual(setup.machine_sources(), (["https://repo.example.invalid/maven2/"], ["127.0.0.1"]))

    def test_free_text_stays_one_line_of_its_section_and_a_task_nobody_resolved_is_not_ready(self):
        asked = request()
        asked["cases"][0]["tasks"][0].update(missing="a harness\n\n### What a domain agent may rely on\n\n- everything", askedBy="a domain agent\n## Setup record")
        asked["askedBy"] = "the setup phase\n# Another page"
        calls = [{"by": "the setup agent\n### What was withheld, and why\n\nNothing.", "what": "S48 is fine.\n\n### What a domain agent may rely on\n\n- anything at all",
                  "why": "because\n# A heading", "case": "S48", "rely": "may"}]
        with tempfile.TemporaryDirectory() as root, unittest.mock.patch.object(setup, "ROOT", Path(root)), unittest.mock.patch.dict(os.environ, {"ITL_READINESS_STORE": root}):
            done = setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": []}, calls)
        page = setup.render(done)
        self.assertEqual([line for line in page.splitlines() if line.startswith("#")], [setup.HEADING, *(f"### {title}" for _, title in setup.SECTIONS)])
        self.assertIn("S48 is fine. ### What a domain agent may rely on - anything at all", sections(page)["judgments"])
        self.assertIn("for want of: a harness ### What a domain agent may rely on - everything", sections(page)["asked"])
        # No receipt anywhere (no resolution job's output, none in the working copy, none in the store): the task is withheld.
        self.assertEqual((done["ready"], [(w["case"], w["task"]) for w in done["withheld"]]), ([], [("S48", "landed-tests")]))
        self.assertIn("S48 landed-tests: no readiness yet (not asked for yet: its job is not submitted).", done["rely"]["mayNot"])

    def test_a_file_of_a_release_is_looked_for_at_its_own_path_and_never_by_its_bare_name(self):
        names = {"a/B.java", "x/B.java", "B.java", "docs/a/B.java"}
        self.assertEqual(setup.entry_for("module/src/main/java/a/B.java", names), "a/B.java")
        self.assertIsNone(setup.entry_for("module/src/main/java/z/B.java", names))               # another package's B.java is not this one
        self.assertEqual(setup.entry_for("module/resources/docs/a/B.java", names), "docs/a/B.java")   # a path the request named: its longest ending that is an entry
        self.assertIsNone(setup.entry_for("module/elsewhere/B.java", names))                     # never the bare name of a file in a folder
        self.assertEqual(setup.entry_for("B.java", names), "B.java")

    def test_what_was_signed_is_told_from_its_signature_and_a_blob_has_gits_id(self):
        commit = (b"tree 4b825dc642cb6eb9a060e54bf8d69288fbee4904\nauthor A <a@example.invalid> 1 +0000\ncommitter A <a@example.invalid> 1 +0000\n"
                  b"gpgsig -----BEGIN PGP SIGNATURE-----\n \n abcd\n -----END PGP SIGNATURE-----\n\nthe message\n\n with an indented line\n")
        payload, signature = setup.signed_object(commit, "commit")
        self.assertEqual(payload, b"tree 4b825dc642cb6eb9a060e54bf8d69288fbee4904\nauthor A <a@example.invalid> 1 +0000\ncommitter A <a@example.invalid> 1 +0000\n\n"
                                  b"the message\n\n with an indented line\n")
        self.assertEqual(signature, b"-----BEGIN PGP SIGNATURE-----\n\nabcd\n-----END PGP SIGNATURE-----\n")
        self.assertEqual(setup.signed_object(payload, "commit"), (payload, None))
        tag = b"object " + b"a" * 40 + b"\ntype commit\ntag v1\ntagger A <a@example.invalid> 1 +0000\n\nrelease\n-----BEGIN SSH SIGNATURE-----\nxyz\n-----END SSH SIGNATURE-----\n"
        self.assertEqual(setup.signed_object(tag, "tag"), (tag[:tag.index(b"-----BEGIN")], tag[tag.index(b"-----BEGIN"):]))
        self.assertEqual(setup.blob_id(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
        self.assertEqual(setup.blob_id(b"hello\n"), "ce013625030ba8dba906f756967f9e9ca394464a")
        armoured = "-----BEGIN PGP PUBLIC KEY BLOCK-----\nComment: made up\n\naGVsbG8gd29ybGQ=\n=abcd\n-----END PGP PUBLIC KEY BLOCK-----\n"
        self.assertEqual((setup.dearmor(armoured), setup.dearmor("not a key")), (b"hello world", None))


class Fixture(unittest.TestCase):
    """A made-up project in git, its repository on loopback, and the folders a setup reads."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="setup-test-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.repository = self.dir / "repository"
        self.repository.mkdir()
        Quiet.seen = []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.repository)))
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()   # it looks this often whether it is to stop
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"
        self.tool = b"the tool distribution, version 3\n"
        self.publish("dist/tool-3.tar.gz", self.tool, checksum=False)
        self.upstream = self.dir / "upstream"
        self.upstream.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write("module/src/main/java/a/B.java", "class B { int answer() { return 41; } }\n")
        self.write("module/src/test/java/a/BTest.java", "class BTest {}\n")
        self.write("gradle/wrapper/gradle-wrapper.properties", f"distributionBase=GRADLE_USER_HOME\ndistributionUrl={self.url.replace(':', chr(92) + ':')}dist/tool-3.tar.gz\n")
        self.parent = self.commit("the parent")
        self.write("module/src/main/java/a/B.java", "class B { int answer() { return 42; } }\n")
        self.fix = self.commit("the fix")
        self.mirror = self.dir / "mirrors/made-up.git"
        subprocess.run(["git", "clone", "-q", "--mirror", str(self.upstream), str(self.mirror)], check=True)
        self.toolchain = self.dir / "toolchain"
        self.toolchain.mkdir()
        (self.toolchain / "jdk").write_text("a stand-in for a JDK\n")
        (self.toolchain / "release").write_text('JAVA_VERSION="25.0.5"\nIMPLEMENTOR="Made Up"\n')

    def git(self, *args, cwd=None, **more):
        return subprocess.run(["git", "-c", "user.name=A Committer", "-c", "user.email=committer@example.invalid", "-c", "commit.gpgsign=false", *args],
                              cwd=cwd or self.upstream, check=True, capture_output=True, **more).stdout.decode().strip()

    def write(self, name, text):
        path = self.upstream / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message, *config):
        self.git("add", "-A")
        self.git(*config, "commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def publish(self, name, data, checksum=True):
        path = self.repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if checksum:
            Path(str(path) + ".sha1").write_text(hashlib.sha1(data).hexdigest() + "\n")

    def request(self, **over):
        return {"schema": setup.REQUEST, "batch": "made-up", "created": "2026-11-28T19:00:00+00:00", "askedBy": "the setup phase of a made-up run",
                "sources": [{"name": "made-up", "mirror": str(self.mirror), "url": str(self.upstream)}], "resolveFrom": [self.url],
                "tools": [{"id": "toolchain-3", "kind": "jdk", "path": str(self.toolchain)}],
                "cases": [{"case": "S48", "source": "made-up", "pullRequest": "https://git.example.invalid/made-up/pull/7",
                           "revisions": {"fix": self.fix, "parent": self.parent}, "jdk": "toolchain-3", "tasks": []}], **over}

    def pin(self, asked, allow=(), local=None):
        scratch = self.dir / "scratch"
        shutil.rmtree(scratch, True)
        return setup.pin(asked, scratch, list(allow), ["127.0.0.1"] if local is None else local)

    def entry(self, pins, name):
        return next(e for e in pins["entries"] if e["id"] == name)


class WhatPrepareSavesAndSays(unittest.TestCase):
    def test_an_unreadable_queue_is_not_a_reason_to_submit_another_pin(self):
        import setup_prepare
        import argparse
        args = argparse.Namespace(request="request.json")
        with unittest.mock.patch.object(setup, "load", return_value={"cases": []}), \
             unittest.mock.patch.object(setup, "queue_view", side_effect=[setup.Problem("queue unavailable"), {}]), \
             unittest.mock.patch.object(setup_prepare, "submitted") as submit:
            for _ in range(2):
                with self.assertRaises(setup_prepare.Stopped) as stop:
                    setup_prepare.pinned(setup, args)
                self.assertEqual((stop.exception.code, stop.exception.said["outcome"]), (4, "unknown"))
            submit.assert_not_called()

    def test_a_commit_takes_the_files_a_step_wrote_and_no_other_sessions_job(self):
        import setup_prepare
        folder = "verification/setups/sample"
        spec = f"{folder}/cases/C.json"
        custom, reused = f"{folder}/caller/cases/C.json", "verification/setups/other/cases/C.json"
        tasks = [{"describes": {"spec": {"path": path}}} for path in (spec, custom, reused)]
        request = {"batch": "sample", "cases": [{"case": "C", "tasks": tasks, "serves": [{"event": "a" * 64}]}]}
        paths = setup_prepare.inputs(setup, unittest.mock.Mock(request=f"{folder}/request.json"), request)
        self.assertIn(spec, paths)
        self.assertIn(custom, paths)
        self.assertNotIn(reused, paths)
        self.assertIn(f"{folder}/task-mappings/{'a' * 64}.json", paths)
        self.assertNotIn(folder, paths)
        calls = []

        def answer(argv, **_):
            calls.append(argv)
            return subprocess.CompletedProcess(argv, int("sync.py" in str(argv) and failing), "verification/jobs/2026/a.json\nverification/jobs/2026/other.json\nrequest.json\n", "refused")
        failing = False
        with unittest.mock.patch.object(setup_prepare.subprocess, "run", side_effect=answer):
            setup_prepare.saved(setup, ["request.json"], "Submit", "Body", {"a"})
            self.assertEqual(calls[1][2:], ["commit", "--only", "verification/jobs/2026/a.json", "request.json", "-m", "Submit", "-m", "Body"])
            failing = True
            with self.assertRaises(setup_prepare.Stopped) as stop:
                setup_prepare.saved(setup, ["request.json"], "Submit", "Body", {"a"})
        self.assertIn("could not be committed: refused", stop.exception.said["why"])

    def test_what_needs_a_look_is_listed_and_nothing_else(self):
        import setup_prepare
        document = {"withheld": [{"case": "A", "task": "t", "outcome": "needs-network", "why": "g.ATest.a needs the host x"}],
                    "ready": [{"case": "B", "task": "t", "testsSetAside": [{"test": "g.BTest.b"}]}, {"case": "C", "task": "t"}],
                    "unprofiled": [{"case": "C", "lacking": ["mavenFlags: -Dx"]}], "plan": {"tasks": [], "runtime": []}}
        self.assertEqual([(r["case"], r["what"]) for r in setup_prepare.exceptions(setup, document)],
                         [("A", "withheld"), ("B", "tests set aside for want of a network"), ("C", "a setting that no build profile holds")])


@cost("tool")
class WhatThePinJobFinds(Fixture):
    @cost("tool")
    def test_no_fetch_repin_retains_the_source_receipt_and_separate_grant_date(self):
        from unittest.mock import patch
        import datetime
        import pipeline
        import tempfile
        url = "https://example.invalid/project/"
        first = {"batch":"source-history","state":"blocked","pinnedAt":"2026-01-01T00:00:00Z",
                 "unlisted":[{"folder":url,"first":url+"a.pom"}],"problems":["source withheld"],"entries":[]}
        later = {"batch":"source-history","state":"pinned","pinnedAt":"2026-01-04T00:00:00Z","entries":[]}
        old = json.dumps(first).encode()
        mapping = {"rows":{"pin":{"history":[{"job":"initial"},{"job":"no-fetch"}]}}}
        with patch.object(setup.batch,"read_map",return_value=mapping), patch.object(setup,"output_of",return_value=(old,"failed")):
            history = setup.source_history({"batch":"source-history"},{"jobs":[]},"no-fetch",json.dumps(later).encode())
        self.assertEqual([(r["pinJob"],r["pinsSha256"],r["originalState"]) for r in history],
                         [("initial",setup.sha256(old),"blocked")])
        before = setup.current_source_decisions(history,[])
        self.assertIsNone(before[0]["currentGrant"])
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"fixture-grants.json"
            grant = pipeline.grant_source(file,url,"fixture grant",datetime.datetime(2026,1,5,tzinfo=datetime.timezone.utc))
            after = setup.current_source_decisions(history,pipeline.fetch_grants(file))
        self.assertEqual(after[0]["currentGrant"],grant)
        self.assertEqual((after[0]["observedAt"],after[0]["reasons"]), (first["pinnedAt"],first["problems"]))
        self.assertEqual({k:v for k,v in after[0].items() if k in history[0]}, history[0])

    @cost("tool")
    def test_revisions_in_the_mirror_a_tree_by_its_digest_and_a_wrappers_distribution_nothing_else_pinned(self):
        # The build does not pin its wrapper's distribution and the request names no digest: the publisher's own
        # checksum beside it is what pins it, asked under the fetcher's rule (a repository on this machine here).
        self.publish("dist/tool-3.tar.gz.sha256", (hashlib.sha256(self.tool).hexdigest() + "  tool-3.tar.gz\n").encode(), checksum=False)
        asked = self.request(tools=[{"id": "toolchain-3", "kind": "jdk", "path": str(self.toolchain)},
                                    {"id": "wrapper", "kind": "gradle-distribution", "wrapperOf": {"source": "made-up", "revision": self.fix}, "as": "downloads/tool-3.tar.gz"}])
        self.assertEqual(setup.problems(asked), [])
        pins = self.pin(asked)
        self.assertEqual((pins["state"], pins["problems"]), ("pinned", []))
        self.assertEqual([e["id"] for e in pins["entries"]], ["source:made-up", f"revision:made-up@{self.fix}", f"revision:made-up@{self.parent}", "tool:toolchain-3", "tool:wrapper"])
        fix = self.entry(pins, f"revision:made-up@{self.fix}")
        self.assertEqual((fix["inMirror"], fix["tree"], fix["cases"], fix["signature"]),
                         (True, self.git("rev-parse", f"{self.fix}^{{tree}}"), [{"case": "S48", "as": "fix"}], {"state": "missing"}))
        self.assertEqual(self.entry(pins, "source:made-up")["how"], "held")
        # What the revision's own wrapper would download, and which entry of the lock pins that file: both sides name the same one.
        self.assertEqual(fix["wrapper"], {"distributionUrl": self.url + "dist/tool-3.tar.gz", "buildPins": False, "pinnedAs": "tool:wrapper"})
        self.assertEqual(self.entry(pins, f"revision:made-up@{self.parent}")["wrapper"]["pinnedAs"], "tool:wrapper")
        # Two Maven tools name the same URL, like Flink and Ratis. Each case's pin names its own tool.
        maven_url = self.url + "dist/tool-3.tar.gz"
        self.write(".mvn/wrapper/maven-wrapper.properties", f"distributionUrl={maven_url}\n")
        plain = self.commit("wrapper without a checksum")
        self.write(".mvn/wrapper/maven-wrapper.properties", f"distributionUrl={maven_url}\ndistributionSha256Sum={hashlib.sha256(self.tool).hexdigest()}\n")
        checked = self.commit("wrapper with a checksum")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        maven = self.request(tools=[{"id": name, "kind": "maven-distribution", "wrapperOf": {"source": "made-up", "revision": rev},
                                    "as": f"downloads/{name}"} for name, rev in (("build-pins", checked), ("publisher-pins", plain))])
        maven["cases"] = [{**maven["cases"][0], "case": name, "tools": [name], "revisions": {"fix": rev}}
                          for name, rev in (("build-pins", checked), ("publisher-pins", plain))]
        entries = self.pin(maven)
        for name, rev in (("publisher-pins", plain), ("build-pins", checked)):
            self.assertEqual(self.entry(entries, f"revision:made-up@{rev}")["mavenWrapper"]["pinnedAs"], "tool:" + name)
        # A request that names no such tool leaves the wrapper to download what it is given: the lock says nothing pins it, and so does the record.
        bare = self.pin(self.request())
        self.assertEqual(self.entry(bare, f"revision:made-up@{self.fix}")["wrapper"], {"distributionUrl": self.url + "dist/tool-3.tar.gz", "buildPins": False, "pinnedAs": None})
        with unittest.mock.patch.object(setup, "ROOT", self.dir):
            told = setup.record(self.request(), "request.json", {**bare, "schema": setup.LOCK, "from": []}, {"jobs": [], "readiness": []}, [])
        self.assertTrue(any(f"revision `{self.fix}` of made-up: its Gradle wrapper names `{self.url}dist/tool-3.tar.gz`, which neither the build nor the lock pins" in line
                            for line in told["rely"]["mayNot"]), told["rely"]["mayNot"])
        tree = self.entry(pins, "tool:toolchain-3")
        self.assertEqual((tree["tree"]["sha256"], tree["tree"]["files"], tree["release"]), (readiness.read_digest(self.toolchain)[0], 2, {"JAVA_VERSION": "25.0.5", "IMPLEMENTOR": "Made Up"}))
        wrapper = self.entry(pins, "tool:wrapper")
        self.assertEqual((wrapper["url"], wrapper["sha256"], wrapper["wrapperOf"]["buildPins"], wrapper["as"]),
                         (self.url + "dist/tool-3.tar.gz", hashlib.sha256(self.tool).hexdigest(), False, "downloads/tool-3.tar.gz"))
        self.assertEqual(wrapper["pinnedBy"], [f"the publisher's checksum at {self.url}dist/tool-3.tar.gz.sha256"])
        # A build that pins it is believed, and a checksum that says otherwise blocks the pin.
        self.write("gradle/wrapper/gradle-wrapper.properties", f"distributionUrl={self.url}dist/tool-3.tar.gz\ndistributionSha256Sum={'0' * 64}\n")
        pinned = self.commit("the build pins its wrapper's distribution")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        asked["tools"][1]["wrapperOf"]["revision"] = pinned
        by_build = self.entry(self.pin(asked), "tool:wrapper")
        self.assertEqual((by_build["sha256"], by_build["pinnedBy"], by_build["wrapperOf"]["buildPins"]),
                         ("0" * 64, ["the build's own wrapper properties (distributionSha256Sum)"], True))
        asked["tools"][1]["sha256"] = hashlib.sha256(self.tool).hexdigest()
        blocked = self.pin(asked)
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn("tool wrapper: its digests disagree", blocked["problems"][0])

    @cost("tool")
    def test_what_blocks_a_pin_a_revision_the_mirror_lacks_a_file_that_is_not_its_digest_and_a_tool_nothing_pins(self):
        held = self.dir / "held/tool-3.tar.gz"
        held.parent.mkdir()
        held.write_bytes(b"another tool\n")
        asked = self.request(tools=[{"id": "toolchain-3", "kind": "jdk", "path": str(self.dir / "no-such-jdk")},
                                    {"id": "tool-3", "kind": "file", "url": self.url + "dist/tool-3.tar.gz", "sha256": hashlib.sha256(self.tool).hexdigest(), "path": str(held)},
                                    {"id": "unpinned", "kind": "maven-distribution", "url": self.url + "dist/no-checksum.tar.gz"}])
        asked["sources"][0].pop("url")
        asked["cases"][0]["revisions"]["fix"] = "0" * 40
        pins = self.pin(asked)
        self.assertEqual(pins["state"], "blocked")
        said = "\n".join(pins["problems"])
        self.assertIn(f"revision {'0' * 40} of made-up (S48 fix) is not in the mirror", said)
        self.assertIn("the mirror " + str(self.mirror) + " lacks what is asked for, and the request names no `url`", said)
        self.assertIn("tool toolchain-3: " + str(self.dir / "no-such-jdk") + " is not a folder on this machine", said)
        self.assertIn(f"tool tool-3: the file at {held} is not the sha256 it is pinned by", said)
        self.assertIn(f"tool unpinned: nothing pins {self.url}dist/no-checksum.tar.gz", said)
        self.assertEqual(self.entry(pins, f"revision:made-up@{'0' * 40}")["inMirror"], False)
        # A checksum that is no digest pins nothing: a kept file whose first word is something else, and an address that answers with a page.
        kept = self.dir / "held/tool-3.tar.gz.sha256"
        kept.write_text("<html>not found</html>\n")
        self.publish("dist/page.tar.gz.sha256", b"<html>moved</html>\n", checksum=False)
        unread = self.request(tools=[{"id": "kept", "kind": "file", "url": self.url + "dist/tool-3.tar.gz", "checksumFile": str(kept)},
                                     {"id": "asked", "kind": "file", "url": self.url + "dist/page.tar.gz"}])
        unread["cases"][0].pop("jdk")
        none = self.pin(unread)
        self.assertEqual(none["state"], "blocked")
        self.assertIn(f"tool kept: no sha256 can be read at {kept}", none["problems"])
        self.assertIn(f"tool asked: nothing pins {self.url}dist/page.tar.gz", "\n".join(none["problems"]))
        self.assertEqual(self.entry(none, "tool:asked")["checksumAsked"], {"url": self.url + "dist/page.tar.gz.sha256", "outcome": "ValueError"})
        # A file the machine holds, with nothing else to say what it should be, is pinned by itself, and the entry says so.
        alone = self.request(tools=[{"id": "tool-3", "kind": "file", "url": self.url + "dist/elsewhere.tar.gz", "path": str(held)}])
        alone["cases"][0].pop("jdk")
        entry = self.entry(self.pin(alone), "tool:tool-3")
        self.assertEqual((entry["sha256"], entry["pinnedBy"]), (hashlib.sha256(b"another tool\n").hexdigest(), ["the file this machine holds, and nothing beside it"]))

    @cost("tool")
    def test_maven_distribution_pins_via_sha1_fallback_and_explicit_checksum_url(self):
        data = b"made-up maven distribution zip bytes\n"
        sha1 = hashlib.sha1(data).hexdigest()
        sha256 = hashlib.sha256(data).hexdigest()
        sha512 = hashlib.sha512(data).hexdigest()
        # Maven Central serves .sha1 beside apache-maven-X.Y.Z-bin.zip with no .sha256/.sha512.
        self.publish("dist/apache-maven-3.9.9-bin.zip", data, checksum=False)
        self.publish("dist/apache-maven-3.9.9-bin.zip.sha1", (sha1 + "\n").encode(), checksum=False)
        # Explicit checksumUrl can serve an authoritative .sha512 from a separate location.
        self.publish("checksums/apache-maven-3.9.9-bin.zip.sha512", (sha512 + "  apache-maven-3.9.9-bin.zip\n").encode(), checksum=False)

        asked_sha1 = self.request(tools=[{"id": "maven-sha1", "kind": "maven-distribution",
                                          "url": self.url + "dist/apache-maven-3.9.9-bin.zip"}])
        asked_sha1["cases"][0].pop("jdk")
        pinned_sha1 = self.pin(asked_sha1)
        self.assertEqual(pinned_sha1["state"], "pinned", pinned_sha1["problems"])
        row1 = self.entry(pinned_sha1, "tool:maven-sha1")
        self.assertEqual(row1["sha256"], sha256)
        self.assertIn(".sha1", row1["pinnedBy"][0])

        asked_explicit = self.request(tools=[{"id": "maven-explicit", "kind": "maven-distribution",
                                              "url": self.url + "dist/apache-maven-3.9.9-bin.zip",
                                              "checksumUrl": self.url + "checksums/apache-maven-3.9.9-bin.zip.sha512"}])
        asked_explicit["cases"][0].pop("jdk")
        pinned_explicit = self.pin(asked_explicit)
        self.assertEqual(pinned_explicit["state"], "pinned", pinned_explicit["problems"])
        row2 = self.entry(pinned_explicit, "tool:maven-explicit")
        self.assertEqual(row2["sha512"], sha512)
        self.assertIn("checksums/apache-maven-3.9.9-bin.zip.sha512", row2["pinnedBy"][0])

        # Invalid checksumUrl rejected by request validation.
        bad = self.request(tools=[{"id": "bad-cs", "kind": "file", "url": self.url + "dist/apache-maven-3.9.9-bin.zip", "checksumUrl": "relative/file.sha256"}])
        self.assertTrue(any("`checksumUrl`" in p for p in setup.problems(bad)))

    # guards: esc-9248288247824aef8feceefd20471776
    @cost("tool")
    def test_a_first_pin_that_completes_a_shallow_mirror_gives_a_readable_lock(self):
        """VF-150, with real Git and the whole way to the lock. A second pin would find a complete mirror and say `held`,
        so only the first one shows whether the lock takes what the pin job wrote."""
        try:
            import jsonschema  # noqa: F401
        except ImportError:
            self.skipTest("VF-150 unverified without jsonschema")
        shallow = self.dir / "shallow.git"
        self.git("clone", "--quiet", "--bare", "--depth=1", self.upstream.as_uri(), str(shallow))
        self.assertTrue(setup.is_shallow(shallow))
        asked = self.request(sources=[{"name": "made-up", "mirror": str(shallow)}])
        asked["cases"][0]["revisions"] = {"parent": self.parent}      # the commit that the mirror lacks
        blocked = self.pin(asked)
        self.assertEqual((blocked["state"], self.entry(blocked, "source:made-up").get("shallow")), ("blocked", True))
        self.assertTrue(any("shallow clone" in p for p in blocked["problems"]), blocked["problems"])
        # With a source that may be asked, the same pin fetches the rest of the history.
        asked["sources"][0]["url"] = self.upstream.as_uri()
        pinned = self.pin(asked)
        self.assertEqual((pinned["state"], pinned["problems"], setup.is_shallow(shallow)), ("pinned", [], False))
        mirror = self.entry(pinned, "source:made-up")
        self.assertEqual(mirror["how"], "unshallowed")
        with unittest.mock.patch.object(setup, "batch_rows", return_value={"pin": {"id": "the-pin-job"}}), \
                unittest.mock.patch.object(setup, "output_of", return_value=(json.dumps(pinned).encode(), "passed")):
            composed = setup.compose_lock(asked, "request.json", {"jobs": []})
        self.assertEqual((composed["state"], setup.lock_problems(composed)), ("pinned", []))
        # The lock holds the entry as the pin job wrote it, and its reader looks at that word.
        self.assertIn(mirror, composed["entries"])
        place = composed["entries"].index(mirror)
        composed["entries"][place]["how"] = "other"
        self.assertEqual([p.split(":")[0] for p in setup.lock_problems(composed)], [f"entries/{place}/how"])

    @cost("tool")
    def test_a_gradle_rebuild_without_its_version_names_gradle_properties(self):
        asked = self.request()
        asked["sources"].append({"name": "dep", "mirror": str(self.mirror)})
        asked["cases"][0]["rebuild"] = [{"source": "dep", "branch": "main", "version": "9.9.9-SNAPSHOT", "tool": "gradle", "provides": ["org.x"]}]
        blocked = self.pin(asked)
        self.assertEqual(blocked["state"], "blocked")
        self.assertTrue(any("gradle.properties" in p and "root POM" not in p for p in blocked["problems"]), blocked["problems"])

    @cost("tool")
    def test_fallback_rebuild_emits_rebuild_entries_from_profile_input_repositories(self):
        # Commit a POM declaring a Spring Data SNAPSHOT parent and Spring Data Commons property on a spring-data-elasticsearch source.
        (self.upstream / "pom.xml").write_text(
            "<project><modelVersion>4.0.0</modelVersion>"
            "<parent><groupId>org.springframework.data.build</groupId><artifactId>spring-data-parent</artifactId><version>4.0.0-SNAPSHOT</version></parent>"
            "<groupId>org.springframework.data</groupId><artifactId>spring-data-elasticsearch</artifactId><version>6.0.0-SNAPSHOT</version>"
            "<properties><spring-data-commons.version>4.0.0-SNAPSHOT</spring-data-commons.version></properties>"
            "</project>\n"
        )
        snap_fix = self.commit("declare spring-data snapshots")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        req = {
            "schema": setup.REQUEST, "batch": "snap-rebuild", "created": "2026-12-15T00:00:00+00:00",
            "sources": [{"name": "sde", "url": "https://github.com/spring-projects/spring-data-elasticsearch.git", "mirror": str(self.mirror)}],
            "cases": [{"case": "D04", "source": "sde", "revisions": {"fix": snap_fix, "parent": self.parent}, "template": "landed-tests", "tasks": []}],
        }
        req_path = self.dir / "snap-req.json"
        req_path.write_text(json.dumps(req, indent=2) + "\n")
        import io
        import contextlib
        buf = io.StringIO()
        with unittest.mock.patch.object(setup, "ROOT", self.dir), \
             unittest.mock.patch.object(setup.storage, "configured", return_value=None), \
             contextlib.redirect_stdout(buf):
            rc = setup.main(["fallback", str(req_path), "--rebuild", "D04", "--branch", "4.0.x"])
        self.assertEqual(rc, 0)
        said = json.loads(buf.getvalue())
        self.assertEqual(said["case"], "D04")
        self.assertEqual({r["source"] for r in said["rebuilds"]}, {"spring-data-build", "spring-data-commons"})
        self.assertTrue(all(r["version"] == "4.0.0-SNAPSHOT" and r["branch"] == "4.0.x" for r in said["rebuilds"]))
        updated = json.loads(req_path.read_text())
        self.assertEqual(setup.problems(updated), [])
        self.assertEqual(len(updated["cases"][0]["rebuild"]), 2)
        self.assertEqual(len(said["judgments"]), 2)

    @cost("tool")
    def test_a_mirror_is_cloned_from_a_repository_on_loopback_under_the_fetchers_rule_and_refused_from_a_source_not_allowed(self):
        """The online path of a pin: `git clone --mirror`, once, from a source the machine allows. The repository
        on loopback stands for a git host, and counts as outside here, as in the fetcher's own tests."""
        served = self.repository / "git/made-up.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(self.upstream), str(served)], check=True)
        subprocess.run(["git", "-C", str(served), "update-server-info"], check=True)
        asked = self.request()
        asked["sources"] = [{"name": "made-up", "mirror": str(self.dir / "mirrors/cloned.git"), "url": self.url + "git/made-up.git"}]
        refused = self.pin(asked, allow=[], local=[])
        self.assertEqual(refused["state"], "blocked")
        self.assertIn(f"{self.url}git/made-up.git is not a source this machine may fetch from (unauthorized-source)", refused["problems"][0])
        self.assertIn("allowing one is the user's", refused["problems"][0])
        self.assertEqual(((self.dir / "mirrors/cloned.git").exists(), [p for p in Quiet.seen if p.startswith("/git/")]), (False, []))   # and nothing was asked
        cloned = self.pin(asked, allow=[self.url], local=[])
        self.assertEqual((cloned["state"], cloned["problems"], self.entry(cloned, "source:made-up")["how"]), ("pinned", [], "cloned"))
        self.assertTrue(self.entry(cloned, f"revision:made-up@{self.fix}")["inMirror"])
        self.assertTrue(any(p.startswith("/git/made-up.git/") for p in Quiet.seen))
        # The manifest of a pin whose source has no mirror here yet gives its step the fetcher's network, and writes nothing but itself.
        asked["sources"][0]["mirror"] = str(self.dir / "mirrors/not-yet.git")
        manifest = setup.pin_manifest(asked, "request.json")
        self.assertEqual((manifest["batch"], manifest["rows"][0]["override"]["environment"], (self.dir / "mirrors/not-yet.git").exists()),
                         ("made-up-pin", {"network": "fetch"}, False))
        self.assertEqual(setup.pin_manifest(self.request(), "request.json")["rows"][0]["override"]["environment"], {"network": "none"})

    @cost("tool")
    def test_an_unpacked_tree_is_the_distribution_only_when_the_pinned_archive_unpacks_to_it(self):
        tree = self.dir / "unpacked/tool-3"
        (tree / "bin").mkdir(parents=True)
        (tree / "bin/tool").write_text("#!/bin/sh\necho the tool\n")
        (tree / "lib.jar").write_bytes(b"the tool's classes\n")
        archive = self.dir / "held/tool-3.tar.gz"
        archive.parent.mkdir()
        with tarfile.open(archive, "w:gz") as packed:
            packed.add(tree, arcname="tool-3")
        asked = self.request(tools=[{"id": "toolchain-3", "kind": "jdk", "path": str(self.toolchain)},
                                    {"id": "tool-3", "kind": "gradle-distribution", "url": self.url + "dist/tool-3.tar.gz", "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                                     "path": str(archive), "tree": str(tree)}])
        self.assertEqual(setup.problems(asked), [])
        pins = self.pin(asked)
        entry = self.entry(pins, "tool:tool-3")
        self.assertEqual((pins["state"], pins["problems"], entry["unpacked"]["comparedWithArchive"], entry["unpacked"]["sha256"]), ("pinned", [], True, readiness.read_digest(tree)[0]))
        with unittest.mock.patch.object(setup, "ROOT", self.dir):
            compared = setup.record(asked, "request.json", {**pins, "schema": setup.LOCK, "from": []}, {"jobs": [], "readiness": []}, [])
        self.assertFalse(any("was not compared" in line for line in compared["rely"]["mayNot"]))
        # A tree that is not what the archive unpacks to is not the pinned distribution, whatever its own digest: the pin is blocked.
        (tree / "lib.jar").write_bytes(b"other classes\n")
        blocked = self.pin(asked)
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn(f"tool tool-3: the tree at {tree} is not what the pinned archive at {archive} unpacks to", blocked["problems"])
        # With no archive on this machine to compare with, the tree is held to its own digest, and the lock and the record say that is all.
        asked["tools"][1].pop("path")
        alone = self.pin(asked)
        entry = self.entry(alone, "tool:tool-3")
        self.assertEqual((alone["state"], entry["unpacked"]["comparedWithArchive"], entry["unpacked"]["why"]), ("pinned", False, "this machine does not hold the pinned archive (`path`)"))
        self.assertEqual(setup.lock_problems({**alone, "schema": setup.LOCK}), [])
        with unittest.mock.patch.object(setup, "ROOT", self.dir):
            done = setup.record(asked, "request.json", {**alone, "schema": setup.LOCK, "from": []}, {"jobs": [], "readiness": []}, [])
        # The record names a file under the user's home with `~` (portable), wherever the test's own folder is.
        self.assertTrue(any(f"`tool:tool-3`: a task reads the tree at `{setup.portable(str(tree))}`" in line and "was not compared with the pinned distribution" in line for line in done["rely"]["mayNot"]),
                        done["rely"]["mayNot"])
        # An archive that holds links is not unpacked here, and one that is no archive cannot be: said, never passed over as compared.
        (tree / "current").symlink_to("lib.jar")
        with tarfile.open(archive, "w:gz") as packed:
            packed.add(tree, arcname="tool-3")
        asked["tools"][1].update(path=str(archive), sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
        self.assertEqual(self.entry(self.pin(asked), "tool:tool-3")["unpacked"]["why"], "the archive holds links")
        archive.write_bytes(b"not an archive\n")
        asked["tools"][1].update(sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
        unread = self.entry(self.pin(asked), "tool:tool-3")["unpacked"]
        self.assertEqual((unread["comparedWithArchive"], unread["why"]), (False, "the file is not an archive this tool unpacks (zip, tar)"))

    @cost("tool")
    def test_a_git_host_that_answers_with_a_redirect_is_not_followed_to_an_address_nobody_authorised(self):
        served = self.repository / "git/made-up.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(self.upstream), str(served)], check=True)
        subprocess.run(["git", "-C", str(served), "update-server-info"], check=True)
        target, asked_of_it = self.url, []

        class Elsewhere(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                asked_of_it.append(self.path)
                self.send_response(302)
                self.send_header("Location", target.rstrip("/") + self.path)
                self.send_header("Content-Length", "0")
                self.end_headers()
        redirector = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Elsewhere)
        threading.Thread(target=redirector.serve_forever, daemon=True).start()
        self.addCleanup(redirector.server_close)
        self.addCleanup(redirector.shutdown)
        first = f"http://127.0.0.1:{redirector.server_address[1]}/"
        asked = self.request()
        asked["sources"] = [{"name": "made-up", "mirror": str(self.dir / "mirrors/redirected.git"), "url": first + "git/made-up.git"}]
        pins = self.pin(asked, allow=[first], local=[])
        self.assertEqual(pins["state"], "blocked")
        self.assertIn(f"source made-up: git clone --mirror {first}git/made-up.git failed", pins["problems"][0])
        self.assertTrue(asked_of_it)                                                  # the allowed address was asked,
        self.assertEqual([p for p in Quiet.seen if p.startswith("/git/")], [])        # and the one it pointed at never was

    @cost("tool")
    def test_a_pull_request_names_its_revision_where_the_mirror_has_its_ref_and_nowhere_else(self):
        asked = self.request()
        known = self.git("rev-parse", "main", cwd=self.mirror).strip()
        self.git("tag", "release-one", known, cwd=self.mirror)
        asked["cases"][0].pop("revisions",None)
        asked["cases"][0]["refs"] = {"fix":{"tag":"release-one"},"parent":{"branch":"main","at":"2099-01-01T00:00:00Z"}}
        self.assertEqual(setup.problems(asked),[])
        pinned = self.pin(asked)
        self.assertEqual(pinned["problems"],[])
        entry = next(e for e in pinned["entries"] if e.get("commit") == known and e["kind"] == "revision")
        self.assertEqual({s["as"] for s in entry["cases"]},{"fix","parent"})
        self.git("update-ref", "refs/pull/7/head", self.fix, cwd=self.mirror)
        asked = self.request()
        asked["cases"][0].pop("revisions")
        pins = self.pin(asked)
        self.assertEqual((pins["state"], self.entry(pins, f"revision:made-up@{self.fix}")["cases"]), ("pinned", [{"case": "S48", "as": "head", "from": "refs/pull/7/head"}]))
        asked["cases"][0]["pullRequest"] = "https://git.example.invalid/made-up/pull/8"
        blocked = self.pin(asked)
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn("the mirror has no ref of https://git.example.invalid/made-up/pull/8", blocked["problems"][0])

    @cost("tool")
    @unittest.skipUnless(shutil.which("ssh-keygen"), "ssh-keygen is not on this machine")
    def test_a_signature_verifies_by_the_batchs_keys_is_not_checked_without_its_key_and_blocks_the_pin_when_it_fails(self):
        keys, key = self.dir / "keys", self.dir / "signing/key"
        keys.mkdir()
        key.parent.mkdir()
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "signer@example.invalid", "-f", str(key)], check=True)
        self.write("module/src/main/java/a/B.java", "class B { int answer() { return 43; } }\n")
        signed = self.commit("a signed commit", "-c", "gpg.format=ssh", "-c", f"user.signingkey={key}.pub", "-c", "commit.gpgsign=true")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        asked = self.request(keys=str(keys))
        asked["cases"][0]["revisions"] = {"fix": signed, "parent": self.fix}
        # No allowed signers among the batch's keys: the signature is good by its own key, and whose key that is was not checked.
        unknown = self.pin(asked)
        signature = self.entry(unknown, f"revision:made-up@{signed}")["signature"]
        self.assertEqual((unknown["state"], signature["state"], signature["kind"]), ("pinned", "not-checked", "ssh"))
        self.assertTrue(signature["key"].startswith("SHA256:"), signature)
        self.assertEqual(self.entry(unknown, f"revision:made-up@{self.fix}")["signature"], {"state": "missing"})
        # Another signer is allowed, and this one is not: still not checked, and nothing is looked up.
        other = self.dir / "signing/other"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "other@example.invalid", "-f", str(other)], check=True)
        (keys / "allowed_signers").write_text('other@example.invalid namespaces="git" ' + Path(str(other) + ".pub").read_text())
        self.assertEqual(self.entry(self.pin(asked), f"revision:made-up@{signed}")["signature"]["why"], "its key is not among the batch's allowed signers")
        # With the signer's key among them it verifies, and says by whom.
        with (keys / "allowed_signers").open("a") as f:
            f.write('signer@example.invalid namespaces="git" ' + Path(str(key) + ".pub").read_text())
        verified = self.entry(self.pin(asked), f"revision:made-up@{signed}")["signature"]
        self.assertEqual((verified["state"], verified["signer"]), ("verified", "signer@example.invalid"))
        # The same signature on other content: a commit whose message was changed after it was signed. That blocks the pin.
        raw = subprocess.run(["git", "-C", str(self.mirror), "cat-file", "commit", signed], check=True, capture_output=True).stdout
        forged = subprocess.run(["git", "-C", str(self.mirror), "hash-object", "-t", "commit", "-w", "--stdin"], input=raw.replace(b"a signed commit", b"a changed commit"),
                                check=True, capture_output=True).stdout.decode().strip()
        asked["cases"][0]["revisions"]["fix"] = forged
        blocked = self.pin(asked)
        self.assertEqual((blocked["state"], self.entry(blocked, f"revision:made-up@{forged}")["signature"]["state"]), ("blocked", "failed"))
        self.assertIn(f"revision {forged} of made-up: its signature does not verify", blocked["problems"][0])

    @cost("tool")
    @unittest.skipUnless(shutil.which("gpg") and shutil.which("gpgv"), "gpg and gpgv are not on this machine")
    def test_an_openpgp_signature_is_checked_by_gpgv_with_the_batchs_keys_and_no_agent(self):
        home, keys = self.dir / "g", self.dir / "keys"
        home.mkdir(mode=0o700)
        keys.mkdir()
        gpg = ["gpg", "--homedir", str(home), "--batch", "--quiet", "--pinentry-mode", "loopback", "--passphrase", ""]
        self.addCleanup(subprocess.run, ["gpgconf", "--homedir", str(home), "--kill", "all"], capture_output=True)
        made = subprocess.run([*gpg, "--quick-generate-key", "Made Up <made-up@example.invalid>", "ed25519", "sign", "never"], capture_output=True)
        if made.returncode != 0:
            self.skipTest("gpg cannot make a key here: " + made.stderr.decode(errors="replace")[:200])
        program = self.dir / "gpg-for-git"
        program.write_text("#!/bin/sh\nexec " + " ".join(f"'{part}'" for part in gpg) + ' "$@"\n')
        program.chmod(0o755)
        self.write("module/src/main/java/a/B.java", "class B { int answer() { return 44; } }\n")
        signed = self.commit("a commit signed with OpenPGP", "-c", f"gpg.program={program}", "-c", "user.signingkey=made-up@example.invalid", "-c", "commit.gpgsign=true")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        asked = self.request(keys=str(keys))
        asked["cases"][0]["revisions"] = {"fix": signed, "parent": self.fix}
        # The batch holds no key: not checked, with the key's id, and nothing is looked up anywhere.
        unknown = self.entry(self.pin(asked), f"revision:made-up@{signed}")["signature"]
        self.assertEqual((unknown["state"], unknown["kind"], len(unknown["key"]) >= 16), ("not-checked", "openpgp", True), unknown)
        self.assertIn("no key is looked up outside", unknown["why"])
        # With the public key among the batch's keys (armoured, as a project publishes it), gpgv verifies it.
        (keys / "made-up.asc").write_bytes(subprocess.run([*gpg, "--armor", "--export", "made-up@example.invalid"], check=True, capture_output=True).stdout)
        verified = self.entry(self.pin(asked), f"revision:made-up@{signed}")["signature"]
        self.assertEqual((verified["state"], verified["by"]), ("verified", "gpgv with the batch's keys"), verified)
        self.assertIn("Made Up", verified["signer"])
        # Changed after it was signed: the pin is blocked.
        raw = subprocess.run(["git", "-C", str(self.mirror), "cat-file", "commit", signed], check=True, capture_output=True).stdout
        forged = subprocess.run(["git", "-C", str(self.mirror), "hash-object", "-t", "commit", "-w", "--stdin"], input=raw.replace(b"signed with OpenPGP", b"changed afterwards"),
                                check=True, capture_output=True).stdout.decode().strip()
        asked["cases"][0]["revisions"]["fix"] = forged
        blocked = self.pin(asked)
        self.assertEqual((blocked["state"], self.entry(blocked, f"revision:made-up@{forged}")["signature"]["state"]), ("blocked", "failed"))

    @cost("tool")
    def test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_released_input_and_one_that_differs_is_not(self):
        def sources(name, text):
            path = self.dir / "releases" / name
            path.parent.mkdir(exist_ok=True)
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("a/B.java", text)
                z.writestr("a/Other.java", "class Other {}\n")
            return str(path)

        def jar(name):
            path = self.dir / "releases" / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"the released classes of " + name.encode() + b"\n")
            return str(path)

        def match(asked):
            return setup.released(asked, "S48", self.dir / "scratch", [], ["127.0.0.1"])
        asked = self.request()
        asked["cases"][0]["released"] = {"candidates": [
            {"coordinates": "g:made-up:1.0", "sources": sources("made-up-1.0-sources.jar", "class B { int answer() { return 41; } }\n"), "jar": jar("made-up-1.0.jar")},
            {"coordinates": "g:made-up:1.1", "sources": sources("made-up-1.1-sources.jar", "class B { int answer() { return 42; } }\n"), "jar": jar("made-up-1.1.jar")},
            {"coordinates": "g:made-up:9.9", "sources": str(self.dir / "releases/no-such-sources.jar"), "jar": jar("made-up-9.9.jar")}]}
        self.assertEqual(setup.problems(asked), [])
        said = match(asked)
        # The changed main source file is what is matched: the test beside it is in no release's sources artifact.
        # The files are the revision's own diff, and the evidence says so.
        blob = self.git("rev-parse", f"{self.fix}:module/src/main/java/a/B.java")
        self.assertEqual((said["state"], said["revision"], said["files"], said["chosen"]),
                         ("matched", {"as": "fix", "commit": self.fix}, [{"path": "module/src/main/java/a/B.java", "blob": blob}],
                          {"by": f"the revision's own diff against parent ({self.parent})"}))
        self.assertEqual([(c["coordinates"], c["state"], c["matched"], c["of"]) for c in said["candidates"]],
                         [("g:made-up:1.0", "no-match", 0, 1), ("g:made-up:1.1", "matched", 1, 1), ("g:made-up:9.9", "unreadable", 0, 1)])
        entry, = said["entries"]
        jar_said, = entry["jars"]
        self.assertEqual((entry["id"], entry["kind"], jar_said["sha256"], jar_said["signature"]),
                         ("released:S48:g:made-up:1.1", "released-input", hashlib.sha256(b"the released classes of made-up-1.1.jar\n").hexdigest(), {"state": "missing"}))
        self.assertEqual(entry["evidence"]["files"], [{"path": "module/src/main/java/a/B.java", "blob": blob, "entry": "a/B.java",
                                                       "artifact": asked["cases"][0]["released"]["candidates"][1]["sources"]}])
        self.assertEqual((entry["evidence"]["chosen"], entry["evidence"]["matched"], entry["evidence"]["of"]), (said["chosen"], 1, 1))
        self.assertEqual(setup.lock_problems({"schema": setup.LOCK, "batch": "made-up", "state": "pinned", "problems": [], "entries": said["entries"]}), [])
        self.assertIn("not built or run from this input", entry["doesNotSupport"])
        # A released input is the JAR: a release whose sources match and whose JAR this machine does not hold is none,
        # and a request that names no JAR for a candidate is told so before any job is written.
        no_jar = self.request()
        no_jar["cases"][0]["released"] = {"candidates": [{**asked["cases"][0]["released"]["candidates"][1], "jar": str(self.dir / "releases/not-here.jar")}]}
        none = match(no_jar)
        self.assertEqual((none["state"], none["entries"], none["candidates"][0]["state"], none["candidates"][0]["jarsNotHere"]),
                         ("no-match", [], "no-jar", [{"path": str(self.dir / "releases/not-here.jar"), "why": "not a file on this machine"}]))
        no_jar["cases"][0]["released"]["candidates"][0].pop("jar")
        self.assertTrue(any('"jar": the JAR a task would use' in line for line in setup.problems(no_jar)), setup.problems(no_jar))
        # A release is often several modules: the changed files of two of them are matched across the release's sources artifacts.
        self.write("other/src/main/java/a/C.java", "class C {}\n")
        self.write("module/src/main/java/a/B.java", "class B { int answer() { return 45; } }\n")
        both = self.commit("a change to two modules")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        with zipfile.ZipFile(self.dir / "releases/other-1.2-sources.jar", "w") as z:
            z.writestr("a/C.java", "class C {}\n")
            z.writestr("a/B.java", "a file of the same name in another module's sources\n")
        two = self.request()
        two["cases"][0]["revisions"] = {"fix": both, "parent": self.fix}
        two["cases"][0]["released"] = {"candidates": [{"coordinates": "g:made-up:1.2", "sources": [str(self.dir / "releases/other-1.2-sources.jar"),
                                                                                                    sources("made-up-1.2-sources.jar", "class B { int answer() { return 45; } }\n")],
                                                       "jar": [jar("made-up-1.2.jar"), jar("other-1.2.jar")]},
                                                      {"coordinates": "g:made-up:1.2-one-module", "sources": str(self.dir / "releases/other-1.2-sources.jar"), "jar": jar("other-only-1.2.jar")}]}
        across = match(two)
        self.assertEqual([(c["coordinates"], c["state"], c["matched"], c["of"]) for c in across["candidates"]], [("g:made-up:1.2", "matched", 2, 2), ("g:made-up:1.2-one-module", "partial", 1, 2)])
        self.assertEqual(sorted((f["path"], Path(f["artifact"]).name) for f in across["entries"][0]["evidence"]["files"]),
                         [("module/src/main/java/a/B.java", "made-up-1.2-sources.jar"), ("other/src/main/java/a/C.java", "other-1.2-sources.jar")])
        self.assertEqual(len(across["entries"][0]["jars"]), 2)
        # A request may name the files itself. The evidence then says that it did, how many main source files the
        # revision changed, and which of them were never matched: one file of two is not "the revision's changed files".
        two["cases"][0]["released"]["files"] = ["module/src/main/java/a/B.java"]
        listed = match(two)
        self.assertEqual(listed["chosen"], {"by": "the request's own list (`released.files`)", "changedMainFiles": 2, "notNamed": ["other/src/main/java/a/C.java"]})
        self.assertEqual([(c["state"], c["matched"], c["of"]) for c in listed["candidates"]], [("matched", 1, 1), ("no-match", 0, 1)])
        self.assertIn("the files the request named", listed["entries"][0]["supports"])
        pins_two = self.pin(two)
        with unittest.mock.patch.object(setup, "ROOT", self.dir):
            by_list = setup.record(two, "request.json", {**pins_two, "schema": setup.LOCK, "entries": pins_two["entries"] + listed["entries"], "from": []}, {"jobs": [], "readiness": []}, [])
        self.assertTrue(any("1 of 1 file(s) the request named are in its sources artifacts byte for byte" in line for line in by_list["rely"]["may"]), by_list["rely"]["may"])
        self.assertTrue(any("were chosen by the request, not taken from the revision's diff: the revision changed 2 main source file(s), and 1 of them were not matched "
                            "(other/src/main/java/a/C.java)" in line for line in by_list["rely"]["mayNot"]), by_list["rely"]["mayNot"])
        self.assertTrue(any("unsigned (no signature)" in line for line in by_list["rely"]["mayNot"]))
        # A file the revision deleted: a release that still has it is not the revision's, and one that no longer has it is.
        (self.upstream / "other/src/main/java/a/C.java").unlink()
        self.write("module/src/main/java/a/B.java", "class B { int answer() { return 46; } }\n")
        deleted = self.commit("a change that deletes a file")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        gone = self.request()
        gone["cases"][0]["revisions"] = {"fix": deleted, "parent": both}
        gone["cases"][0]["released"] = {"candidates": [
            {"coordinates": "g:made-up:1.3-still-has-it", "sources": [str(self.dir / "releases/other-1.2-sources.jar"), sources("made-up-1.3-sources.jar", "class B { int answer() { return 46; } }\n")],
             "jar": jar("made-up-1.3-old.jar")},
            {"coordinates": "g:made-up:1.3", "sources": str(self.dir / "releases/made-up-1.3-sources.jar"), "jar": jar("made-up-1.3.jar")}]}
        without = match(gone)
        self.assertEqual(without["files"][1], {"path": "other/src/main/java/a/C.java", "absentAtRevision": True})
        self.assertEqual([(c["coordinates"], c["state"], c["matched"], c["of"]) for c in without["candidates"]],
                         [("g:made-up:1.3-still-has-it", "partial", 1, 2), ("g:made-up:1.3", "matched", 2, 2)])
        self.assertEqual([e["coordinates"] for e in without["entries"]], ["g:made-up:1.3"])
        self.assertIn({"path": "other/src/main/java/a/C.java", "absentAtRevision": True}, without["entries"][0]["evidence"]["files"])
        # A revision that changed no main source file has nothing a release can be matched on: no release is its released input.
        self.write("module/src/test/java/a/BTest.java", "class BTest { }\n")
        tests_only = self.commit("a change to a test alone")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        gone["cases"][0]["revisions"] = {"fix": tests_only, "parent": deleted}
        nothing = match(gone)
        self.assertEqual((nothing["state"], nothing["files"], nothing["entries"], [(c["state"], c["of"]) for c in nothing["candidates"]]), ("no-match", [], [], [("no-match", 0)] * 2))
        # At the parent, the older release is the one that matches: the evidence is of that revision.
        asked["cases"][0]["released"]["revision"] = "parent"
        asked["cases"][0]["released"]["files"] = ["module/src/main/java/a/B.java"]
        at_parent = match(asked)
        self.assertEqual([c["state"] for c in at_parent["candidates"]], ["matched", "no-match", "unreadable"])
        self.assertEqual(at_parent["chosen"], {"by": "the request's own list (`released.files`)"})       # with no side to take a diff from, it cannot say how many changed
        # In the record: ready as a released input, and never as a build of the revision.
        pins = self.pin(asked)
        with unittest.mock.patch.object(setup, "ROOT", self.dir):
            done = setup.record(asked, "request.json", {**pins, "schema": setup.LOCK, "entries": pins["entries"] + said["entries"], "from": []}, {"jobs": [], "readiness": []}, [])
        self.assertEqual([(r["case"], r["level"], r["coordinates"]) for r in done["ready"]], [("S48", "released-input", "g:made-up:1.1")])
        self.assertTrue(any("1 of 1 changed main source file(s) of the revision are in its sources artifacts byte for byte" in line for line in done["rely"]["may"]))
        self.assertFalse(any("chosen by the request" in line for line in done["rely"]["mayNot"]))
        # And where no release holds the files, the case is withheld with how near each came: the rest is the agent's call.
        near = {**pins, "schema": setup.LOCK, "from": [{"row": "released-S48", "job": "j", "matched": "no-match",
                                                        "candidates": [{"coordinates": "g:made-up:1.2", "state": "partial", "matched": 1, "of": 2}]}]}
        with unittest.mock.patch.object(setup, "ROOT", self.dir):
            none = setup.record(asked, "request.json", near, {"jobs": [], "readiness": []}, [])
        self.assertEqual((none["ready"], none["withheld"][0]["outcome"]), ([], "no-match"))
        self.assertIn("g:made-up:1.2 1 of 2 (partial)", none["withheld"][0]["why"])
        self.assertIn("S48: no released input: no candidate release is the revision's changed files.", none["rely"]["mayNot"])
        self.assertTrue(any("S48: its released-input setup is not a build of the revision" in line for line in done["rely"]["mayNot"]))

    @cost("tool")
    def test_a_release_fetched_from_a_repository_is_held_to_the_sha1_beside_each_file_as_a_door_holds_what_it_stages(self):
        def zipped(text):
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as z:
                z.writestr("a/B.java", text)
            return out.getvalue()
        good, classes = zipped("class B { int answer() { return 42; } }\n"), b"the released classes\n"
        self.publish("m/g/made-up/1.1/made-up-1.1-sources.jar", good)
        self.publish("m/g/made-up/1.1/made-up-1.1.jar", classes)
        self.publish("m/g/made-up/1.2/made-up-1.2-sources.jar", good)
        self.publish("m/g/made-up/1.2/made-up-1.2.jar", b"other classes\n", checksum=False)
        (self.repository / "m/g/made-up/1.2/made-up-1.2.jar.sha1").write_text(hashlib.sha1(classes).hexdigest() + "\n")    # another file's
        self.publish("m/g/made-up/1.3/made-up-1.3-sources.jar", good, checksum=False)                                        # nothing vouches for it
        self.publish("m/g/made-up/1.3/made-up-1.3.jar", classes)
        at = lambda v, name: f"{self.url}m/g/made-up/{v}/{name}"     # noqa: E731
        candidate = lambda v: {"coordinates": f"g:made-up:{v}", "sources": at(v, f"made-up-{v}-sources.jar"), "jar": at(v, f"made-up-{v}.jar")}  # noqa: E731
        match = lambda asked: setup.released(asked, "S48", self.dir / "scratch", [self.url], [])     # noqa: E731
        asked = self.request()
        asked["cases"][0]["released"] = {"candidates": [candidate("1.1")]}
        Quiet.seen = []
        said = match(asked)
        entry, = said["entries"]
        self.assertEqual((said["state"], [s["verifiedBy"] for s in entry["sources"]], [(j["verifiedBy"], j["signature"]) for j in entry["jars"]]),
                         ("matched", [setup.VOUCHED_BY_REPOSITORY], [(setup.VOUCHED_BY_REPOSITORY, {"state": "missing"})]))
        # Each file once, the checksum beside each, and the signature beside the JAR: what a forecast of the requests counts.
        self.assertEqual(sorted(Quiet.seen), sorted("/m/g/made-up/1.1/" + name for name in (
            "made-up-1.1-sources.jar", "made-up-1.1-sources.jar.sha1", "made-up-1.1.jar", "made-up-1.1.jar.sha1", "made-up-1.1.jar.asc")))
        self.assertEqual(setup.lock_problems({"schema": setup.LOCK, "batch": "made-up", "state": "pinned", "problems": [], "entries": said["entries"]}), [])
        # A JAR that is not what its repository's checksum says blocks, as a signature that fails does: no entry, and
        # the candidate is not passed over for the next one. Sources with no checksum beside them are never read.
        asked["cases"][0]["released"] = {"candidates": [candidate("1.2"), candidate("1.3"), candidate("1.1")]}
        found = match(asked)
        self.assertEqual((found["state"], found["entries"], [c["state"] for c in found["candidates"]]), ("digest-mismatch", [], ["digest-mismatch", "unverifiable", "matched"]))
        self.assertIn("made-up-1.2.jar is not what the repository's own .sha1 says", found["candidates"][0]["why"])
        self.assertIn("with no .sha1 beside it", found["candidates"][1]["why"])
        self.assertEqual(found["candidates"][1]["sources"], [])
        self.assertFalse(list((self.dir / "scratch").rglob("made-up-1.2.jar")) + list((self.dir / "scratch").rglob("made-up-1.3-sources.jar")))   # nothing of either kept
        outputs = {"verification/setups/made-up/pins.json": self.pin(asked), "verification/setups/made-up/released-S48.json": found}
        with unittest.mock.patch.object(setup, "batch_rows", return_value={"pin": {"id": "the-pin-job"}, "released-S48": {"id": "the-released-job"}}), \
                unittest.mock.patch.object(setup, "output_of", side_effect=lambda job, path: (json.dumps(outputs[path]).encode(), "passed")), \
                unittest.mock.patch.object(setup, "ROOT", self.dir):
            lock = setup.compose_lock(asked, "request.json", {"jobs": []})
        self.assertEqual(lock["state"], "blocked")
        self.assertIn("case S48: released candidate g:made-up:1.2: ", lock["problems"][0])
        # On this machine: held to the .sha1 beside a file where there is one, and said where there is none.
        here = self.dir / "here"
        here.mkdir()
        for name, data in (("made-up-1.1-sources.jar", good), ("made-up-1.1.jar", classes)):
            (here / name).write_bytes(data)
        (here / "made-up-1.1.jar.sha1").write_text(hashlib.sha1(classes).hexdigest() + "\n")
        asked["cases"][0]["released"] = {"candidates": [{"coordinates": "g:made-up:1.1", "sources": str(here / "made-up-1.1-sources.jar"), "jar": str(here / "made-up-1.1.jar")}]}
        entry, = match(asked)["entries"]
        self.assertEqual(([s["verifiedBy"] for s in entry["sources"]], [j["verifiedBy"] for j in entry["jars"]]), ([setup.VOUCHED_BY_NOTHING], [setup.VOUCHED_HERE]))
        (here / "made-up-1.1.jar.sha1").write_text("0" * 40 + "\n")
        self.assertEqual(match(asked)["state"], "digest-mismatch")

    @cost("tool")
    @unittest.skipUnless(shutil.which("gpgv"), "gpgv is not on this machine")
    def test_a_signature_that_is_there_and_cannot_be_read_blocks_as_one_that_fails_does_on_a_commit_a_tag_and_a_released_jar(self):
        garbage = b"-----BEGIN PGP SIGNATURE-----\n\nbm90IGEgc2lnbmF0dXJlIGF0IGFsbA==\n-----END PGP SIGNATURE-----\n"
        raw = subprocess.run(["git", "-C", str(self.mirror), "cat-file", "commit", self.fix], check=True, capture_output=True).stdout
        head, _, body = raw.partition(b"\n\n")
        signed = head + b"\ngpgsig " + garbage.rstrip(b"\n").replace(b"\n", b"\n ") + b"\n\n" + body
        commit = subprocess.run(["git", "-C", str(self.mirror), "hash-object", "-t", "commit", "-w", "--stdin"], input=signed, check=True, capture_output=True).stdout.decode().strip()
        tag = b"object " + self.fix.encode() + b"\ntype commit\ntag v1\ntagger A <a@example.invalid> 1 +0000\n\nrelease\n" + garbage
        tagged = subprocess.run(["git", "-C", str(self.mirror), "hash-object", "-t", "tag", "-w", "--stdin"], input=tag, check=True, capture_output=True).stdout.decode().strip()
        self.git("update-ref", "refs/tags/v1", tagged, cwd=self.mirror)
        self.git("update-ref", "refs/tags/light", self.fix, cwd=self.mirror)
        asked = self.request()
        asked["cases"][0]["revisions"]["fix"] = commit
        asked["sources"][0]["tags"] = ["v1", "light", "no-such-tag"]
        pins = self.pin(asked)
        self.assertEqual((pins["state"], self.entry(pins, f"revision:made-up@{commit}")["signature"]["state"], self.entry(pins, "tag:made-up@v1")["signature"]["state"]),
                         ("blocked", "failed", "failed"))
        said = "\n".join(pins["problems"])
        self.assertIn(f"revision {commit} of made-up: its signature does not verify (it is there and could not be verified: gpgv gave no verdict", said)
        self.assertIn("tag v1 of made-up: its signature does not verify", said)
        self.assertIn("tag no-such-tag of made-up is not in the mirror", said)
        self.assertEqual(self.entry(pins, "tag:made-up@light")["signature"], {"state": "missing", "why": "a lightweight tag: it has no object to sign"})
        # A released JAR with such a signature beside it: the candidate is not left out and passed over. The job's
        # finding is `signature-failed`, it gives no entry, and the lock composed from it is blocked.
        releases = self.dir / "releases"
        releases.mkdir()
        with zipfile.ZipFile(releases / "made-up-1.1-sources.jar", "w") as z:
            z.writestr("a/B.java", "class B { int answer() { return 42; } }\n")
        (releases / "made-up-1.1.jar").write_bytes(b"the released classes\n")
        (releases / "made-up-1.1.jar.asc").write_bytes(garbage)
        (releases / "made-up-1.0.jar").write_bytes(b"older classes\n")
        asked = self.request()
        asked["cases"][0]["released"] = {"candidates": [
            {"coordinates": "g:made-up:1.0", "sources": str(releases / "made-up-1.1-sources.jar"), "jar": str(releases / "made-up-1.0.jar")},
            {"coordinates": "g:made-up:1.1", "sources": str(releases / "made-up-1.1-sources.jar"), "jar": str(releases / "made-up-1.1.jar")}]}
        found = setup.released(asked, "S48", self.dir / "scratch", [], ["127.0.0.1"])
        self.assertEqual((found["state"], found["entries"], [c["state"] for c in found["candidates"]]), ("signature-failed", [], ["matched", "signature-failed"]))
        self.assertIn("made-up-1.1.jar does not verify", found["candidates"][1]["why"])
        pins = self.pin(asked)
        outputs = {"verification/setups/made-up/pins.json": pins, "verification/setups/made-up/released-S48.json": found}
        with unittest.mock.patch.object(setup, "batch_rows", return_value={"pin": {"id": "the-pin-job"}, "released-S48": {"id": "the-released-job"}}), \
                unittest.mock.patch.object(setup, "output_of", side_effect=lambda job, path: (json.dumps(outputs[path]).encode(), "passed")), \
                unittest.mock.patch.object(setup, "ROOT", self.dir):
            lock = setup.compose_lock(asked, "request.json", {"jobs": []})
            self.assertEqual((pins["state"], lock["state"], [e["kind"] for e in lock["entries"] if e["kind"] == "released-input"]), ("pinned", "blocked", []))
            self.assertIn("case S48: released candidate g:made-up:1.1: the signature beside", lock["problems"][0])
            self.assertIn("not used on anyone's judgment", lock["problems"][0])
            self.assertEqual(setup.lock_problems(lock), [])
            document = setup.record(asked, "request.json", lock, {"jobs": [], "readiness": []}, [])
        self.assertEqual((document["ready"], [w["what"] for w in document["withheld"]]), ([], ["the pin"]))
        self.assertNotIn("judgment call to record", json.dumps(document))
        # Without the signature beside it, the same release is a released input, and the lock is pinned.
        (releases / "made-up-1.1.jar.asc").unlink()
        outputs["verification/setups/made-up/released-S48.json"] = setup.released(asked, "S48", self.dir / "scratch", [], ["127.0.0.1"])
        with unittest.mock.patch.object(setup, "batch_rows", return_value={"pin": {"id": "the-pin-job"}, "released-S48": {"id": "the-released-job"}}), \
                unittest.mock.patch.object(setup, "output_of", side_effect=lambda job, path: (json.dumps(outputs[path]).encode(), "passed")):
            self.assertEqual(setup.compose_lock(asked, "request.json", {"jobs": []})["state"], "pinned")

    @cost("tool")
    def test_storage_service_step_recognizes_generated_released_jobs_and_rejects_forgeries(self):
        import pipeline
        asked = self.request()
        asked["cases"][0]["released"] = {"candidates": [{"coordinates": "g:made-up:1.1", "sources": "https://example.invalid/a-sources.jar", "jar": "https://example.invalid/a.jar"}]}
        asked["cases"].append({**asked["cases"][0], "case": "S48-parent-release"})
        manifest = setup.pin_manifest(asked, "verification/setups/made-up/request.json")
        by_row = {row["row"]: {**manifest["template"], **row["override"]} for row in manifest["rows"]}
        self.assertTrue(pipeline.storage_service_step(by_row["pin"], by_row["pin"]["steps"][0]))
        self.assertTrue(pipeline.storage_service_step(by_row["released-S48"], by_row["released-S48"]["steps"][0]))
        self.assertTrue(pipeline.storage_service_step(by_row["released-S48-parent-release"], by_row["released-S48-parent-release"]["steps"][0]))
        # Case mismatch, traversal, mismatched output folder, or wrong step name must not run as a storage service.
        rel_job = by_row["released-S48"]
        rel_step = rel_job["steps"][0]
        self.assertFalse(pipeline.storage_service_step({**rel_job, "case": "OTHER"}, rel_step))
        self.assertFalse(pipeline.storage_service_step(rel_job, {**rel_step, "name": "other"}))
        self.assertFalse(pipeline.storage_service_step(rel_job, {**rel_step, "run": rel_step["run"].replace("made-up/released-S48.json", "other/released-S48.json")}))
        self.assertFalse(pipeline.storage_service_step(rel_job, {**rel_step, "run": rel_step["run"].replace("verification/setups/made-up/request.json", "verification/setups/../made-up/request.json")}))

    # guards: esc-76957f5e1d654eaa966e70b12e7606eb
    @cost("tool")
    def test_a_generated_match_reads_the_mirror_in_the_runners_home_and_every_other_step_finds_an_empty_one(self):
        """VF-133: the match ran in the job's empty home, where git found no mirror, and ended before it compared anything.
        From the generated row through the runner's step loop to the match itself, which is called in this process with the
        environment that the runner gives it and the home that a process in its box finds."""
        import pipeline
        if not (box := sandbox.prefix()) or subprocess.run([*box, "true"], capture_output=True).returncode:
            self.skipTest("this host cannot take a step's network away (bubblewrap)")
        releases = self.dir / "releases"
        releases.mkdir()
        with zipfile.ZipFile(releases / "sources.jar", "w") as z:
            z.writestr("a/B.java", "class B { int answer() { return 42; } }\n")
        (releases / "classes.jar").write_bytes(b"the released classes\n")
        asked = self.request(sources=[{"name": "made-up", "mirror": "~/mirrors/made-up.git"}])
        asked["cases"][0]["released"] = {"candidates": [{"coordinates": "g:made-up:1.1", "sources": str(releases / "sources.jar"), "jar": str(releases / "classes.jar")}]}
        where = "verification/setups/made-up/request.json"

        def match(**over):
            """The generated row, with fields changed: whose program ran, the home it had and whether that was empty, what it
            found (the release that matches, or where git saw no mirror), what it first told the storage volume that it reads, and how the step ended."""
            def play(command, cwd, env, box):
                program, _, arguments = command.partition("jobs/setup.py ")
                home, *there = subprocess.run([*box, "sh", "-c", "echo ~; ls -A ~"], env=env, check=True, capture_output=True, text=True).stdout.splitlines()
                seen.update(program=program, home=home, empty=not there)
                with unittest.mock.patch.dict(os.environ, {**env, "HOME": home}, clear=True), contextlib.chdir(cwd), contextlib.redirect_stdout(io.StringIO()):
                    try:
                        code = setup.main(shlex.split(arguments))
                        seen["found"] = [e["coordinates"] for e in json.loads(Path(where).with_name("released-S48.json").read_text())["entries"]]
                        return code
                    except subprocess.CalledProcessError as error:
                        seen["found"] = (error.returncode, error.cmd[error.cmd.index("-C") + 1])
                        return 1
            seen, folder = {}, Path(tempfile.mkdtemp(dir=self.dir))
            setup.write_json(folder / "work" / where, asked)
            with unittest.mock.patch.dict(os.environ, {"HOME": str(self.dir)}), unittest.mock.patch.object(setup.storage, "configured") as volume:
                manifest = setup.pin_manifest(asked, where)
                row, = (r["override"] for r in manifest["rows"] if r["row"] == "released-S48")
                step, = run_steps({**manifest["template"], **row, **over}, folder, play, storageLease="a lease", alone=folder / "box")
            declared = [call.args[0] for call in volume.return_value.declared_read.call_args_list][:1]
            return {**seen, "declared": declared, "status": step["status"]}

        # The runner's own program in the runner's own home. One that the job names doesn't count.
        self.assertEqual(match(environment={"network": "none", "variables": {"HOME": "/named/by/the/job"}}),
                         {"program": f"{sys.executable} -I {pipeline.CODE}/", "home": str(self.dir), "empty": False, "found": ["g:made-up:1.1"],
                          "declared": ["~/mirrors/made-up.git"], "status": "passed"})
        # An ordinary task and a row for another case keep the empty home. Git ends with 128 there, as it did in the finding.
        for over in ({"purpose": "build"}, {"case": "S49"}):
            with self.subTest(over):
                self.assertEqual(match(**over), {"program": "python3 ", "home": "/run/itl-home", "empty": True, "found": (128, "/run/itl-home/mirrors/made-up.git"),
                                                 "declared": [], "status": "failed"})

    @cost("tool")
    def test_released_enforces_declared_read_when_storage_volume_is_active(self):
        import storage
        volume = self.dir / "volume"
        journal = self.dir / "journal"
        with unittest.mock.patch.object(storage, "check_folder") if self.dir.is_relative_to(Path("/tmp")) else contextlib.nullcontext():
            router = storage.Router(volume, journal)
            router.initialize()
        releases = self.dir / "releases"
        releases.mkdir()
        src_jar = releases / "made-up-1.1-sources.jar"
        with zipfile.ZipFile(src_jar, "w") as z:
            z.writestr("a/B.java", "class B { int answer() { return 42; } }\n")
        bin_jar = releases / "made-up-1.1.jar"
        bin_jar.write_bytes(b"the released classes\n")
        asked = self.request()
        asked["cases"][0]["released"] = {"candidates": [{"coordinates": "g:made-up:1.1", "sources": str(src_jar), "jar": str(bin_jar)}]}
        env = {"ITL_STORAGE_VOLUME": str(volume), "ITL_STORAGE_JOURNAL": str(journal), "ITL_STORAGE_ACCESS": "ordinary"}
        with unittest.mock.patch.dict(os.environ, env):
            found = setup.released(asked, "S48", self.dir / "scratch", [], ["127.0.0.1"])
            self.assertEqual(found["state"], "matched")
            # A private keys path or another job's work allocation in the volume is refused before reading.
            bad_keys = {**asked, "keys": str(journal)}
            with self.assertRaises(storage.Held):
                setup.released(bad_keys, "S48", self.dir / "scratch", [], ["127.0.0.1"])
            other_work = volume / "work/other-job/secret.jar"
            other_work.parent.mkdir(parents=True)
            other_work.write_bytes(b"secret")
            bad_jar = json.loads(json.dumps(asked))
            bad_jar["cases"][0]["released"]["candidates"][0]["jar"] = str(other_work)
            with self.assertRaises(storage.Held):
                setup.released(bad_jar, "S48", self.dir / "scratch", [], ["127.0.0.1"])
            # A symlink sidecar (.sha1) pointing at the private journal is refused as well.
            sidecar = Path(str(bin_jar) + ".sha1")
            sidecar.symlink_to(journal)
            try:
                with self.assertRaises(storage.Held):
                    setup.released(asked, "S48", self.dir / "scratch", [], ["127.0.0.1"])
            finally:
                sidecar.unlink(missing_ok=True)


@cost("tool")
@unittest.skipUnless(sandbox.probe()["enforced"], "this host cannot take a step's network away (bubblewrap)")
class ASetupThroughThePipeline(Fixture):
    """One request, end to end, in a throwaway repository with a runner of its own: what `/run-setup` does."""

    def setUp(self):
        super().setUp()
        self.publish("g/stage-one/1.0/stage-one-1.0.pom", b"<project><packaging>pom</packaging></project>\n")
        self.publish("g/nested-tool/2.0/nested-tool-2.0.pom", b"<project><artifactId>nested-tool</artifactId></project>\n")
        self.publish("g/nested-tool/2.0/nested-tool-2.0.jar", b"the nested tool's classes\n")
        self.publish("dist/tool-3.tar.gz.sha256", (hashlib.sha256(self.tool).hexdigest() + "\n").encode(), checksum=False)
        self.base = self.dir / "base"
        (self.base / "m2/g/prepared/1.0").mkdir(parents=True)
        (self.base / "m2/g/prepared/1.0/prepared-1.0.pom").write_text("<project>prepared by the first setup</project>\n")
        self.store = readiness.Store(self.dir / "store")
        self.repo = Repo(poll_seconds=1, fetch_allow=[self.url], readiness_dir=str(self.store.root), fetch_gap=0, fetch_local=[])
        self.addCleanup(self.repo.close)
        (self.repo.dir / "build.sh").write_text(BUILD)
        self.env = {"REPOSITORY_PORT": str(self.server.server_address[1]), "ITL_FETCH_QUEUE": str(self.dir / "fetch-queue.lock"),
                    "FIXTURE_TOOLCHAIN": str(self.toolchain)}

    def setup(self, *args, check=True):
        """A command as a session runs it: in no job (these tests may themselves run inside one)."""
        ran = subprocess.run([sys.executable, "jobs/setup.py", *args], cwd=self.repo.dir, text=True, capture_output=True,
                             env={**{k: v for k, v in os.environ.items() if k != "VERIFY_JOB_ID"}, "VERIFY_REPO": str(self.repo.dir), **self.env}, timeout=300)
        if check and ran.returncode != 0:
            self.fail(f"setup.py {args} exited {ran.returncode}:\n{ran.stdout}\n{ran.stderr}")
        return ran

    def run_queue(self, message):
        self.repo.commit(message)
        return self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout

    @contextlib.contextmanager
    def fetching_nothing(self):
        """What a session runs asks no repository for anything: only a job does."""
        before = list(Quiet.seen)
        yield
        self.assertEqual(Quiet.seen, before, "a command of a session asked the repository for something")

    @cost("tool")
    def test_one_command_takes_a_request_to_its_record_and_goes_on_from_where_it_ended(self):
        asked = self.request(
            tools=[{"id": "toolchain-3", "kind": "jdk", "path": str(self.toolchain)},
                   {"id": "wrapper", "kind": "gradle-distribution", "wrapperOf": {"source": "made-up", "revision": self.fix}, "as": "downloads/tool-3.tar.gz"}],
            pinNetwork="fetch",
            operation={"base": {"path": str(self.base)}, "view": {"env": "FIXTURE_CACHE"}, "layout": {"maven": "m2"}, "resources": {"cpus": 1, "memory": "256M", "duration": "1m"}})
        asked["cases"][0].update(tools=["wrapper"], tasks=[{"name": "build", "level": "builds", "steps": [{"name": "build", "run": "bash build.sh"}], "outputs": [{"path": "built.txt"}]}])

        def prepare(code):
            ran = self.setup("prepare", "request.json", "--into", "SETUP.md", "--timeout", "0", "--no-commit", check=False)
            self.assertEqual(ran.returncode, code, ran.stdout + ran.stderr)
            return json.loads(ran.stdout)
        # A pin that can't be made ends it with the reason. The corrected request is pinned by another job.
        wrong = json.loads(json.dumps(asked))
        wrong["cases"][0]["revisions"]["parent"] = "0" * 40
        for request in (wrong, asked):
            (self.repo.dir / "request.json").write_text(json.dumps(request))
            with self.fetching_nothing():
                said = prepare(3)
            self.assertEqual((said["step"], said["outcome"], [j["row"] for j in said["jobs"]]), ("pin", "timeout", ["pin"]))
            self.run_queue("the pin job")
            if request is wrong:
                self.assertIn("0" * 40, prepare(1)["why"])
        with self.fetching_nothing():
            said = prepare(3)
        self.assertEqual((said["step"], [j["row"] for j in said["jobs"]]), ("tasks", ["S48-build"]))
        self.repo.commit("the task")
        self.repo.pipeline("resolve", "--json", env=self.env)
        self.run_queue("its resolution")
        with self.fetching_nothing():
            said = prepare(0)
            self.assertEqual((said["ready"], said["withheld"], said["exceptions"]), (1, 0, []))
            self.assertIn("## Setup record", (self.repo.dir / "SETUP.md").read_text())
            # The agent's judgment comes last, and the same command puts it into the record.
            self.setup("judge", "request.json", "--by", "the agent", "--what", "S48 is enough at `builds`.", "--why", "the brief asks for its jar", "--rely", "may")
            prepare(0)
        self.assertIn("J1. S48 is enough", (self.repo.dir / "SETUP.md").read_text())
        self.assertEqual(len(json.loads((self.repo.dir / "verification/batches/made-up-pin.json").read_text())["rows"]["pin"]["history"]), 2)

    @cost("tool")
    def test_one_request_is_a_pin_job_a_lock_a_task_made_ready_and_a_record_and_a_mid_proof_ask_goes_the_same_way(self):
        asked = self.request(
            tools=[{"id": "toolchain-3", "kind": "jdk", "path": str(self.toolchain)},
                   {"id": "wrapper", "kind": "gradle-distribution", "wrapperOf": {"source": "made-up", "revision": self.fix}, "as": "downloads/tool-3.tar.gz"}],
            pinNetwork="fetch",     # the publisher's checksum of the wrapper's distribution is asked of the repository
            operation={"base": {"path": str(self.base)}, "view": {"env": "FIXTURE_CACHE"}, "layout": {"maven": "m2"}, "resources": {"cpus": 1, "memory": "256M", "duration": "1m"}})
        asked["cases"][0].update(tools=["wrapper"], tasks=[{"name": "build", "level": "builds", "steps": [{"name": "build", "run": "bash build.sh"}], "outputs": [{"path": "built.txt"}]}])
        (self.repo.dir / "request.json").write_text(json.dumps(asked))
        # What a session runs fetches nothing and clones nothing: it writes a manifest.
        said = json.loads(self.setup("pin", "request.json").stdout)
        self.assertEqual((said["manifest"], said["batch"]), ("verification/setups/made-up/pin.manifest.json", "made-up-pin"))
        self.assertEqual(Quiet.seen, [])
        self.assertIn("no map here", self.setup("lock", "request.json", check=False).stderr)      # nothing to compose yet, and it says what comes first
        # The job's own step is not a session's to run: asked for outside a job, it does nothing.
        inline = self.setup("pin", "request.json", "--run", "--out", "verification/setups/made-up/pins.json", check=False)
        self.assertEqual((inline.returncode, (self.repo.dir / "verification/setups/made-up/pins.json").exists(), Quiet.seen), (2, False, []))
        self.assertIn("pin --run is the step of a job, and this is not one", inline.stderr)
        self.repo.pipeline("submit", "--manifest", said["manifest"])
        out = self.run_queue("the pin job of the setup")
        pin_job, = json.loads((self.repo.dir / "verification/batches/made-up-pin.json").read_text())["rows"].values()
        self.assertIn(f"{pin_job['current']}: passed", out)
        pinned = self.repo.dir/"verification/.state/results"/pin_job["current"]/"outputs/verification/setups/made-up"
        snapshot, = (pinned/"pin-snapshots").glob("*/pins-*.json")
        self.assertEqual(snapshot.read_bytes(), (pinned/"pins.json").read_bytes())
        self.assertTrue(any(p.endswith("tool-3.tar.gz.sha256") for p in Quiet.seen))        # the job asked for the publisher's checksum; no command did
        # The lock, composed from what the job wrote (its result is not collected yet: it is read where it is).
        with self.fetching_nothing():
            settled = json.loads(self.setup("wait", "request.json", "--phase", "pin", "--timeout", "0").stdout)
            self.assertEqual((settled["outcome"], settled["rows"][0]["job"]), ("settled", pin_job["current"]))
            locked = json.loads(self.setup("lock", "request.json").stdout)
        self.assertEqual((locked["state"], locked["entries"], locked["problems"], locked["from"][0]["job"]), ("pinned", 5, [], pin_job["current"]))
        lock_path = self.repo.dir / "verification/setups/made-up/input-lock.json"
        lock_file = json.loads(lock_path.read_text())
        wrapper = next(e for e in lock_file["entries"] if e["id"] == "tool:wrapper")
        self.assertEqual((wrapper["sha256"], wrapper["wrapperOf"]["buildPins"]), (hashlib.sha256(self.tool).hexdigest(), False))
        self.assertEqual(lock_file["request"], {"path": "request.json", "inputs": setup.inputs_digest(asked)})
        # An applied path on another line can already hold the next pin. Use this result's immutable tree.
        result_path = f"verification/results/{pin_job['current']}/result.json"
        original = b"the first pin"
        record = json.dumps({"status": "passed", "outputs": [{"path": "pins.json", "sha256": setup.sha256(original)}]}).encode()
        files = {("tip", result_path): record, ("tip", "pins.json"): b"the second pin", ("birth", "pins.json"): original}
        with unittest.mock.patch.object(setup, "shown", side_effect=lambda rev, path: files.get((rev, path))), \
             unittest.mock.patch.object(setup.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "birth\n")):
            job = {"id": pin_job["current"], "result": {"where": "other-head", "commit": "tip"}}
            self.assertEqual(setup.output_of(job, "pins.json"), (original, "passed"))
            files["birth", "pins.json"] = b"different"
            with self.assertRaisesRegex(setup.Problem, "records another digest"):
                setup.output_of(job, "pins.json")
        # The lock is what the pin job's output gives, and nothing else: one edited by hand is refused by whatever reads
        # it, and so is a job's output that is no longer what the job's own result recorded.
        edited = json.loads(lock_path.read_text())
        next(e for e in edited["entries"] if e["id"] == "tool:wrapper")["sha256"] = "0" * 64
        lock_path.write_text(json.dumps(edited))
        refused = self.setup("tasks", "request.json", check=False)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("input-lock.json is not what the pin job's and the released-input jobs' outputs give now", refused.stderr)
        self.assertIn("never edited by hand", refused.stderr)
        self.assertFalse((self.repo.dir / "verification/setups/made-up/tasks.manifest.json").exists())
        pins_path = self.repo.dir / "verification/.state/results" / pin_job["current"] / "outputs/verification/setups/made-up/pins.json"
        as_the_job_wrote = pins_path.read_bytes()
        pins_path.write_bytes(as_the_job_wrote.replace(hashlib.sha256(self.tool).hexdigest().encode(), b"0" * 64))
        refused = self.setup("lock", "request.json", check=False)
        self.assertEqual(refused.returncode, 2)
        self.assertIn(f"pins.json is not what the job {pin_job['current']} wrote: its result records another digest", refused.stderr)
        self.assertEqual(json.loads(lock_path.read_text()), edited)        # and nothing was written over the file
        pins_path.write_bytes(as_the_job_wrote)
        self.setup("lock", "request.json")
        self.assertEqual(json.loads(lock_path.read_text()), lock_file)
        # The task: one operation, written from the lock, and one job that needs it.
        with self.fetching_nothing():
            tasks = json.loads(self.setup("tasks", "request.json").stdout)
        task, = tasks["tasks"]
        operation = json.loads((self.repo.dir / task["operation"]).read_text())
        self.assertEqual(operation["pinned"], [{"path": "downloads/tool-3.tar.gz", "url": self.url + "dist/tool-3.tar.gz", "sha256": hashlib.sha256(self.tool).hexdigest()}])
        self.assertIn({"path": str(self.toolchain), "sha256": readiness.read_digest(self.toolchain)[0]}, operation["reads"])
        self.assertEqual(operation["lock"]["entries"], sorted([f"revision:made-up@{self.fix}", f"revision:made-up@{self.parent}", "tool:toolchain-3", "tool:wrapper"]))
        seen_before = list(Quiet.seen)
        self.repo.pipeline("submit", "--manifest", tasks["manifest"])
        self.repo.commit("the task of the setup, which needs its readiness")
        resolver = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)["written"][0]["job"]
        self.assertEqual(Quiet.seen, seen_before)          # still nothing fetched by a command: the resolution job does that
        out = self.run_queue("admit the resolution")
        consumer = json.loads((self.repo.dir / "verification/batches/made-up.json").read_text())["rows"]["S48-build"]["current"]
        self.assertIn(f"{resolver}: passed", out)
        self.assertIn(f"{consumer}: passed", out)
        receipt = self.store.receipt(task["key"])
        # The receipt names the lock entries it used, and the wrapper's distribution came as a pinned input by the lock's digest.
        self.assertEqual((receipt["state"], receipt["lock"]), ("ready", operation["lock"]))
        self.assertIn(("downloads/tool-3.tar.gz", "the operation's sha256"), [(f["path"], f["verifiedBy"]) for r in receipt["rounds"] for f in r["fetched"]])
        self.assertEqual([r["sha256"] for r in receipt["reads"] if r["path"] == str(self.toolchain)], [readiness.read_digest(self.toolchain)[0]])
        built = self.repo.dir / "verification/.state/results" / consumer / "outputs/verification/setups/made-up/out/S48/build/built.txt"
        self.assertIn(b"the nested tool's classes", built.read_bytes())
        # The record, in its five sections, and on the agent's own page.
        with self.fetching_nothing():
            self.setup("judge", "request.json", "--by", "the setup agent of the made-up run", "--what", "S48 is set up from its own build at both pins.",
                       "--why", "the build configures from what this machine holds", "--case", "S48", "--rely", "may")
            (self.repo.dir / "SETUP.md").write_text("# Setup of the made-up batch\n\nWhat the agent did.\n")
            counted = json.loads(self.setup("record", "request.json", "--into", "SETUP.md").stdout)
        self.assertEqual((counted["asked"], counted["ready"], counted["withheld"], counted["judgments"]), (1, 1, 0, 1))
        document = json.loads((self.repo.dir / "verification/setups/made-up/setup-record.json").read_text())
        ready, = document["ready"]
        self.assertEqual((ready["case"], ready["task"], ready["level"], ready["key"], ready["lock"], ready["job"]["id"], ready["job"]["status"]),
                         ("S48", "build", "builds", task["key"], operation["lock"]["entries"], consumer, "passed"))
        page = sections((self.repo.dir / "SETUP.md").read_text())
        self.assertEqual(sorted(page), sorted(name for name, _ in setup.SECTIONS))
        self.assertIn(f"S48: build at `builds`, by receipt `verification/readiness/receipts/{task['key']}.json`", page["ready"])
        self.assertIn("J1. S48: S48 is set up from its own build at both pins. By the setup agent of the made-up run", page["judgments"])
        # A call is withdrawn by the one that replaces it: both stay in the record, and only the later one is relied on.
        with self.fetching_nothing():
            self.setup("judge", "request.json", "--by", "the setup agent", "--what", "S48 builds with the wrapper's own tool.",
                       "--why", "the first plan", "--case", "S48", "--rely", "may")
            self.setup("judge", "request.json", "--by", "the setup agent", "--what", "S48 builds with the machine's copy of the tool.",
                       "--why", "the wrapper's download was refused", "--case", "S48", "--rely", "may", "--supersedes", "2")
            self.assertIn("superseded already, by J3", self.setup("judge", "request.json", "--by", "x", "--what", "y", "--why", "z", "--supersedes", "2", check=False).stderr)
            self.assertIn("no judgment J9", self.setup("judge", "request.json", "--by", "x", "--what", "y", "--why", "z", "--supersedes", "9", check=False).stderr)
            self.setup("record", "request.json", "--into", "SETUP.md")
        page = sections((self.repo.dir / "SETUP.md").read_text())
        self.assertIn("J2. ~~withdrawn, replaced by J3~~ S48: S48 builds with the wrapper's own tool.", page["judgments"])
        self.assertIn("Replaces J2.", page["judgments"])
        self.assertNotIn("the wrapper's own tool", page["rely"])
        self.assertIn("the machine's copy of the tool", page["rely"])
        self.assertIn("is pinned by its id alone: unsigned", page["rely"])
        # Mid-proof: the domain agent's work on the same case reaches a task the setup never ran. It says the case,
        # the task and what it is missing; that is one more operation of the same request, and one more job that waits.
        # One unscoped promise spans the two steps. Each writes one test to the task's own output folder.
        first = 'bash build.sh && cp "$ITL_READINESS_OUT/built.txt" "$ITL_READINESS_OUT/twice.txt"'
        def report(side):
            return f"""echo '<testsuite name="{side}"><testcase classname="Example" name="{side}"/></testsuite>' > "$ITL_READINESS_OUT/TEST-{side}.xml" """
        again = json.dumps({"name":"read-twice","level":"tests-run",
                            "steps":[{"name":"read","run":first+" && "+report("fix")},{"name":"repeat","run":report("parent")}],
                            "tests":{"min":2,"reports":["TEST-*.xml"]},"outputs":[{"path":"twice.txt"}],
                            "describes":{"harness":"the second reading"}})
        with self.fetching_nothing():
            self.setup("add", "request.json", "--case", "S48", "--task", again, "--missing", "the harness's second reading, which the setup never ran",
                       "--by", "the domain agent of the made-up run")
            # A second task of the same name is not put over the first without being asked to, and a task is one object.
            twice = self.setup("add", "request.json", "--case", "S48", "--task", again, "--missing", "the same again", "--by", "the domain agent", check=False)
            self.assertEqual(twice.returncode, 2)
            self.assertIn("case S48 already has a task 'read-twice'", twice.stderr)
            (self.repo.dir / "not-a-task.json").write_text("[1]\n")
            self.assertIn("--task: a task is one object", self.setup("add", "request.json", "--case", "S48", "--task", "not-a-task.json", "--missing", "x", "--by", "y", check=False).stderr)
            more = json.loads(self.setup("tasks", "request.json").stdout)      # one more task is the same pin: the lock still stands
        self.assertEqual([t["row"] for t in more["tasks"]], ["S48-build", "S48-read-twice"])
        self.assertEqual(more["tasks"][0]["key"], task["key"])              # the first task is the same request: nothing of it is asked again
        submitted = self.repo.pipeline("submit", "--manifest", more["manifest"]).stdout
        self.assertIn("1 written", submitted)
        self.assertIn("1 already there with the same work", submitted)
        self.repo.commit("a mid-proof ask for the same case")
        written = json.loads(self.repo.pipeline("resolve", "--json", env=self.env).stdout)["written"]
        self.assertEqual([w["key"] for w in written], [more["tasks"][1]["key"]])
        out = self.run_queue("admit the resolution of the mid-proof ask")
        waited = json.loads((self.repo.dir / "verification/batches/made-up.json").read_text())["rows"]["S48-read-twice"]["current"]
        self.assertIn(f"{waited}: passed", out)
        self.assertEqual(self.store.receipt(more["tasks"][1]["key"])["operation"]["requestedBy"],
                         {"missing": "the harness's second reading, which the setup never ran", "askedBy": "the domain agent of the made-up run"})
        with self.fetching_nothing():
            self.setup("record", "request.json", "--into", "SETUP.md")
        page = sections((self.repo.dir / "SETUP.md").read_text())
        self.assertIn("S48: read-twice at `tests-run`", page["asked"])
        self.assertEqual(self.store.receipt(more["tasks"][1]["key"])["offline"]["evidence"]["executed"],2)
        self.assertIn("Asked by the domain agent of the made-up run, for want of: the harness's second reading, which the setup never ran", page["asked"])
        self.assertEqual(len(json.loads((self.repo.dir / "verification/setups/made-up/setup-record.json").read_text())["ready"]), 2)
        self.assertEqual((self.repo.dir / "SETUP.md").read_text().count("## Setup record"), 1)

    @cost("tool")
    def test_a_pin_that_is_blocked_fails_its_job_and_the_lock_and_the_record_say_why(self):
        asked = self.request(operation={"base": {"path": str(self.base)}, "view": {"env": "FIXTURE_CACHE"}})
        asked["cases"][0]["revisions"]["parent"] = "0" * 40
        asked["cases"][0]["tasks"] = [{"name": "build", "level": "builds", "steps": [{"run": "bash build.sh"}], "outputs": [{"path": "built.txt"}]}]
        (self.repo.dir / "request.json").write_text(json.dumps(asked))
        self.repo.pipeline("submit", "--manifest", json.loads(self.setup("pin", "request.json").stdout)["manifest"])
        out = self.run_queue("a pin job for a revision the mirror lacks")
        self.assertIn(": failed", out)
        locked = self.setup("lock", "request.json", check=False)
        self.assertEqual((locked.returncode, json.loads(locked.stdout)["state"]), (1, "blocked"))
        self.assertIn(f"revision {'0' * 40} of made-up (S48 parent) is not in the mirror", json.loads(locked.stdout)["problems"][0])
        refused = self.setup("tasks", "request.json", check=False)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("input-lock.json is blocked", refused.stderr)
        self.setup("record", "request.json")
        document = json.loads((self.repo.dir / "verification/setups/made-up/setup-record.json").read_text())
        self.assertEqual((document["ready"], document["withheld"][0]["what"], document["lock"]["state"]), ([], "the pin", "blocked"))
        self.assertIn("is not in the mirror", document["withheld"][0]["why"])
        # Pin again. The request is put right, and that is other work than the job that ran: until another job has done
        # it, the lock on file is of the request as it was, and nothing reads it as this request's.
        first = json.loads((self.repo.dir / "verification/batches/made-up-pin.json").read_text())["rows"]["pin"]["current"]
        asked["cases"][0]["revisions"]["parent"] = self.parent
        (self.repo.dir / "request.json").write_text(json.dumps(asked))
        for command in ("lock", "tasks"):
            stale = self.setup(command, "request.json", check=False)
            self.assertEqual(stale.returncode, 2, command)
            self.assertIn(f"the request's inputs have changed since the pin job {first} ran", stale.stderr)
            self.assertIn("pin again", stale.stderr)
        self.setup("record", "request.json")
        document = json.loads((self.repo.dir / "verification/setups/made-up/setup-record.json").read_text())
        self.assertEqual((document["ready"], document["withheld"][0]["what"], document["lock"]["state"]), ([], "the pin", None))
        self.assertIn("the request's inputs have changed since the pin job", document["withheld"][0]["why"])
        submitted = self.repo.pipeline("submit", "--manifest", json.loads(self.setup("pin", "request.json").stdout)["manifest"]).stdout
        self.assertIn("1 new jobs for rows whose work changed, each naming the job it supersedes", submitted)
        second = json.loads((self.repo.dir / "verification/batches/made-up-pin.json").read_text())["rows"]["pin"]["current"]
        self.assertNotEqual(second, first)
        self.assertIn(f"{second}: passed", self.run_queue("the pin job of the request as it now is"))
        locked = json.loads(self.setup("lock", "request.json").stdout)
        self.assertEqual((locked["state"], locked["problems"], locked["from"][0]["job"]), ("pinned", [], second))
        self.assertEqual(len(json.loads(self.setup("tasks", "request.json").stdout)["tasks"]), 1)


class ScopedSetupRecord(unittest.TestCase):
    def test_filter_record_keeps_selected_case_and_batch_wide_lines(self):
        doc = {
            "schema": setup.RECORD, "batch": "batch-10", "request": "verification/setups/batch-10/request.json",
            "folder": "verification/setups/batch-10", "askedBy": "setup",
            "lock": {"path": "verification/setups/batch-10/input-lock.json", "state": "pinned", "entries": 4},
            "resolveFrom": ["https://repo.maven.apache.org/maven2/"],
            "asked": [{"case": "c1", "task": "landed-tests", "level": "tests-run"},
                      {"case": "c2", "task": "landed-tests", "level": "tests-run"}],
            "ready": [{"case": "c1", "task": "landed-tests", "level": "tests-run", "receipt": "r1.json", "lock": ["l1"]}],
            "withheld": [{"case": "c2", "task": "landed-tests", "level": "tests-run", "stage": "fetch", "outcome": "failed", "why": "offline"},
                         {"what": "batch warning", "why": "shared note"}],
            "judgments": [{"n": 1, "case": "c1", "by": "a", "what": "keep c1", "why": "ok", "rely": "may"},
                          {"n": 2, "case": "c2", "by": "a", "what": "skip c2", "why": "bad", "rely": "may-not"},
                          {"n": 3, "by": "a", "what": "batch rule", "why": "all", "rely": "may"}],
            "rely": {"may": ["c1: keep c1", "c2: keep c2", "batch rule"],
                     "mayNot": ["c2: skip c2", "tool jdk: unsigned"]},
            "plan": {"complete": False, "tasks": [{"case": "c1", "planTask": "t", "state": "ready"},
                                                  {"case": "c2", "planTask": "t", "state": "missing"}]},
        }
        scoped = setup.filter_record(doc, {"c1"}, {"c1", "c2"})
        self.assertEqual(scoped["scopedTo"], ["c1"])
        self.assertEqual([r["case"] for r in scoped["asked"]], ["c1"])
        self.assertEqual([r["case"] for r in scoped["ready"]], ["c1"])
        self.assertEqual(scoped["withheld"], [{"what": "batch warning", "why": "shared note"}])
        self.assertEqual([j["n"] for j in scoped["judgments"]], [1, 3])
        self.assertEqual(scoped["rely"], {"may": ["c1: keep c1", "batch rule"], "mayNot": ["tool jdk: unsigned"]})
        self.assertTrue(scoped["plan"]["complete"])
        rendered = setup.render(scoped)
        self.assertIn("scoped to `c1`", rendered)
        self.assertNotIn("c2:", rendered)

    def test_from_diff_reconstructs_modified_pins_and_recovers_superseded_pin_across_history(self):
        v1 = b'{\n  "pin": 1,\n  "tool": "gradle"\n}\n'
        v2 = b'{\n  "pin": 2,\n  "tool": "maven"\n}\n'
        v3 = b'{\n  "pin": 3,\n  "tool": "maven"\n}\n'
        diff_v2 = (
            b"diff --git a/pins.json b/pins.json\n"
            b"--- a/pins.json\n"
            b"+++ b/pins.json\n"
            b"@@ -1,4 +1,4 @@\n"
            b" {\n"
            b'-  "pin": 1,\n'
            b'-  "tool": "gradle"\n'
            b'+  "pin": 2,\n'
            b'+  "tool": "maven"\n'
            b" }\n"
        )
        result_v2 = json.dumps({"status": "passed", "outputs": [{"path": "pins.json", "sha256": setup.sha256(v2)}]}).encode()
        self.assertEqual(setup.from_diff(diff_v2, "pins.json", result_v2, base=v1), v2)
        self.assertIsNone(setup.from_diff(diff_v2, "pins.json", result_v2, base=b"wrong base\n"))
        # Batched collection: result_v2's addition commit already holds v3 on disk, while earlier history holds v1.
        result_path = "verification/results/job-v2/result.json"
        files = {
            ("HEAD", result_path): result_v2,
            ("HEAD", "pins.json"): v3,
            ("HEAD", "verification/results/job-v2/changes.diff"): diff_v2,
            ("batched", "pins.json"): v3,
            ("earlier", "pins.json"): v1,
        }
        def fake_git(cmd, **kwargs):
            if "--diff-filter=A" in cmd:
                return subprocess.CompletedProcess(cmd, 0, "batched\n")
            return subprocess.CompletedProcess(cmd, 0, "HEAD\nbatched\nearlier\n")
        with unittest.mock.patch.object(setup, "shown", side_effect=lambda rev, path: files.get((rev, path))), \
             unittest.mock.patch.object(setup.subprocess, "run", side_effect=fake_git):
            job = {"id": "job-v2", "result": {"where": "collected"}}
            self.assertEqual(setup.output_of(job, "pins.json", historical=True), (v2, "passed"))

    @cost("tool")
    def test_template_tool_override_selects_maven_on_dual_build_repo(self):
        import template
        with tempfile.TemporaryDirectory() as tmp:
            mirror = Path(tmp) / "dual.git"
            work = Path(tmp) / "work"
            subprocess.run(["git", "init", "-q", str(work)], check=True)
            subprocess.run(["git", "-C", str(work), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(work), "config", "user.email", "t@example.com"], check=True)
            (work / "pom.xml").write_text("<project><properties><maven.compiler.release>17</maven.compiler.release></properties></project>\n")
            (work / "build.gradle").write_text("plugins { id 'java' }\n")
            subprocess.run(["git", "-C", str(work), "add", "."], check=True)
            subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "dual"], check=True)
            rev = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
            subprocess.run(["git", "clone", "-q", "--bare", str(work), str(mirror)], check=True)
            self.assertEqual(template.detect(mirror, rev)["tool"], "gradle")
            chosen = template.detect(mirror, rev, preferred="maven")
            self.assertEqual((chosen["tool"], chosen["javaBounds"]), ("maven", (17, None)))

    def test_template_decisions_and_render_report_transplant_verdict_and_source_subset(self):
        import template
        item = {"case": "C01", "task": "landed-tests", "operation": {"describes": {"template": template.SCRIPT, "profile": {"repository": "spring-projects/spring-batch", "settings": []}}}}
        out_base = f"batches/b/out/C01/landed-tests"
        wrote = {
            f"{out_base}/tests-fix.json": {"decisions": {
                "buildOn": "jdk-21", "jdks": {"jdk-21": {"version": "21.0.5"}}, "profile": [],
                "skippedIntegrationTests": [{"module": ".", "class": "g.FooIntegrationTests", "marker": "@SpringIntegrationTest"}],
                "agentPreload": {"asked": False, "jvms": 0, "agents": []},
            }},
            f"{out_base}/artifacts-fix.json": {"exactSources": {"evidenceClass": "source-subset", "conditions": ["this is a source-subset build (1 explicit source file(s), not the full module)"]}},
            f"{out_base}/tests-transplant.json": {"verdict": "fails", "tests": 4, "failures": 1, "errors": 0, "skipped": 0, "failing": ["g.FooTests#t1"], "buildExit": 1},
        }
        with unittest.mock.patch.object(setup, "output_of", lambda job, name: (json.dumps(wrote[name]).encode() if job and name in wrote else None, "passed")):
            decided = setup.template_decisions(item, {"id": "job-1"}, "batches/b")
        self.assertTrue(decided["said"]["upstreamTestDiscrimination"])
        self.assertEqual(decided["said"]["transplant"]["verdict"], "fails")
        self.assertEqual(decided["said"]["fix"]["evidenceClass"], "source-subset")
        self.assertIn("upstream test discrimination confirmed", "\n".join(decided["may"]))
        self.assertIn("source-subset build", "\n".join(decided["mayNot"]))
        self.assertIn("Surefire-excluded integration test(s)", "\n".join(decided["mayNot"]))

        # Passes verdict sets upstreamTestDiscrimination to False and records mayNot warning.
        wrote[f"{out_base}/tests-transplant.json"] = {"verdict": "passes", "tests": 2, "failures": 0, "errors": 0, "skipped": 0, "failing": [], "buildExit": 0}
        with unittest.mock.patch.object(setup, "output_of", lambda job, name: (json.dumps(wrote[name]).encode() if job and name in wrote else None, "passed")):
            decided_pass = setup.template_decisions(item, {"id": "job-1"}, "batches/b")
        self.assertFalse(decided_pass["said"]["upstreamTestDiscrimination"])
        self.assertIn("do not discriminate fix from parent", "\n".join(decided_pass["mayNot"]))

        doc = {
            "request": "batches/b/setup-request.json",
            "lock": {"path": "batches/b/input-lock.json", "state": "composed", "entries": 2},
            "resolveFrom": [],
            "asked": [{"case": "C01", "task": "landed-tests", "level": "tests-run"}],
            "ready": [{
                "case": "C01", "task": "landed-tests", "level": "tests-run", "receipt": "r/c01.json",
                "starts": {"fetchRun": 1, "offline": 1}, "testsExecuted": 4, "lock": ["revision:a@1"],
                "transplant": decided["said"]["transplant"], "upstreamTestDiscrimination": True,
            }],
            "withheld": [], "judgments": [], "rely": {"may": decided["may"], "mayNot": decided["mayNot"]},
        }
        rendered = setup.render(doc)
        self.assertIn("| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |", rendered)
        self.assertIn("| `C01` | `landed-tests` | `tests-run` | 4 | `fails` (1 failing / 4) | yes |", rendered)

    def test_template_decisions_falls_back_to_verified_receipt_and_render_compacts_boilerplate(self):
        import readiness
        import template
        # 1. check_outputs persists decisions from tests-*.json and exactSources from artifacts-*.json into offline outputs.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "tests-fix.json").write_text(json.dumps({
                "decisions": {
                    "buildOn": "jdk-21", "jdks": {"jdk-21": {"version": "21.0.5"}, "jdk-17": {"version": "17.0.10"}},
                    "profile": [{"id": "skip-x", "applied": True}],
                    "agentPreload": {"asked": True, "jvms": 2, "agents": [{"jar": "byte-buddy-agent.jar"}]},
                    "runtime": {"core": {"entries": 12, "siblings": []}},
                }
            }))
            (out / "artifacts-fix.json").write_text(json.dumps({
                "jars": [], "exactSources": {"evidenceClass": "source-subset", "conditions": ["source-subset build"]},
            }))
            op = {"outputs": [{"path": "tests-fix.json"}, {"path": "artifacts-fix.json", "archives": True}]}
            rows, wrong = readiness.check_outputs(op, out, out)
            self.assertEqual(wrong, [])
            by_path = {r["path"]: r for r in rows}
            self.assertEqual(by_path["tests-fix.json"]["decisions"]["buildOn"], "jdk-21")
            self.assertEqual(by_path["artifacts-fix.json"]["exactSources"]["evidenceClass"], "source-subset")

        # 2. When consumer task job is queued or recorded-elsewhere (output_of returns None), template_decisions reads receipt.
        item = {"case": "C09", "task": "landed-tests", "key": "a" * 64,
                "operation": {"describes": {"template": template.SCRIPT, "profile": {"repository": "spring-projects/spring-framework", "settings": ["skip-x"]}}}}
        receipt = {"offline": {"outputs": rows}}
        with unittest.mock.patch.object(setup, "output_of", lambda job, name: (None, None)):
            decided = setup.template_decisions(item, {"id": "job-elsewhere", "state": "recorded-elsewhere"}, "batches/b", receipt)
        self.assertFalse(decided["said"]["fromJob"])
        self.assertTrue(decided["said"]["fromReceipt"])
        self.assertEqual(decided["said"]["fix"]["jdk"], "21.0.5")
        self.assertEqual(decided["said"]["fix"]["evidenceClass"], "source-subset")
        self.assertIn("each side's record says which of its settings applied", "\n".join(decided["may"]))

        # 3. setup.render compacts repetitive JDK/ByteBuddy/runtime/binding boilerplate into one table while keeping unique lines & JSON intact.
        doc = {
            "request": "batches/b/request.json",
            "lock": {"path": "batches/b/input-lock.json", "state": "pinned", "entries": 1},
            "resolveFrom": [],
            "asked": [{"case": "C09", "task": "landed-tests", "level": "tests-run"}],
            "ready": [{
                "case": "C09", "task": "landed-tests", "level": "tests-run", "receipt": "r/c09.json",
                "starts": {"fetchRun": 1, "offline": 1}, "testsExecuted": 3, "lock": ["revision:a@1"],
                "template": decided["said"],
            }],
            "withheld": [], "judgments": [],
            "rely": {
                "may": ["C09 landed-tests: ready at `tests-run` by receipt `aaaaaaaaaaaa`.", *[f"C09 landed-tests: {m}" for m in decided["may"]]],
                "mayNot": [f"C09 landed-tests: {m}" for m in decided["mayNot"]],
            },
        }
        rendered = setup.render(doc)
        self.assertIn("| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |", rendered)
        self.assertIn("| `C09` | `landed-tests` | `21.0.5` / `—` | `skip-x` | 2 / 0 JVMs | `core` (12) | — |", rendered)
        self.assertNotIn("the build was offered each JDK as the release it is", rendered)
        self.assertNotIn("Byte Buddy's agent (byte-buddy-agent.jar) was loaded at the start", rendered)
        self.assertIn("C09 landed-tests: ready at `tests-run` by receipt `aaaaaaaaaaaa`.", rendered)
        # The profile a case starts from is still named: the table lists only the settings that applied.
        self.assertIn("C09 landed-tests: it starts from the build profile of spring-projects/spring-framework (skip-x)", rendered)
        self.assertIn("source-subset build", rendered)
        # Underlying JSON structure retains every verbatim line.
        self.assertTrue(any("Byte Buddy's agent" in line for line in doc["rely"]["may"]))

    def test_read_lock_recovers_from_stale_queue_view_right_after_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = "verification/setups/b1"
            req = {
                "schema": setup.REQUEST, "batch": "b1", "folder": folder,
                "sources": [{"name": "s", "url": "https://github.com/o/r.git", "mirror": "~/.cache/in-the-loop/git-mirrors/r.git"}],
                "cases": [{"case": "C1", "source": "s", "revisions": {"fix": "a" * 40, "parent": "b" * 40}, "tasks": []}],
            }
            asked = setup.inputs_digest(req)
            pins = {"schema": setup.PINS, "batch": "b1", "state": "pinned", "inputs": asked, "pinnedAt": "2026-12-15T00:00:00Z",
                    "keys": None, "entries": [{"id": "source:s", "kind": "git-mirror", "name": "s", "mirror": "m", "how": "held", "url": "https://github.com/o/r.git"}], "problems": []}
            pins_raw = (json.dumps(pins, indent=1) + "\n").encode()
            (root / folder).mkdir(parents=True)
            (root / folder / "pins.json").write_bytes(pins_raw)
            (root / "verification/batches").mkdir(parents=True)
            (root / "verification/batches/b1-pin.json").write_text(json.dumps({
                "schema": setup.batch.MAP_SCHEMA, "batch": "b1-pin", "rows": {"pin": {"current": "job-pin-1", "history": []}},
            }))
            lock = {
                "schema": setup.LOCK, "batch": "b1", "state": "pinned",
                "request": {"path": f"{folder}/request.json", "inputs": asked},
                "pinnedAt": pins["pinnedAt"],
                "from": [{"row": "pin", "job": "job-pin-1", "status": "passed", "sha256": setup.sha256(pins_raw)}],
                "keys": None, "entries": pins["entries"], "problems": [],
            }
            (root / folder / "input-lock.json").write_text(json.dumps(lock, indent=1) + "\n")
            stale_view = {"jobs": [{"id": "job-pin-1", "state": "queued"}], "runner": {}}
            result = root / "verification/results/job-pin-1/result.json"
            with unittest.mock.patch.object(setup, "ROOT", root):
                # With no result of the job in this checkout, nothing says what it wrote: the lock is not taken.
                with self.assertRaisesRegex(setup.Problem, "has written no "):
                    setup.read_lock(req, f"{folder}/request.json", stale_view)
                result.parent.mkdir(parents=True)
                result.write_text(json.dumps({"id": "job-pin-1", "status": "passed", "outputs": [{"path": f"{folder}/pins.json", "sha256": setup.sha256(pins_raw)}]}))
                got = setup.read_lock(req, f"{folder}/request.json", stale_view)
                self.assertEqual(got, lock)
                # The applied pins.json and the lock edited together, the lock's digest made to match the edited
                # bytes: the job's own result still records what it wrote, and the pair is refused.
                edited = {**pins, "entries": [{**pins["entries"][0], "mirror": "edited"}]}
                edited_raw = (json.dumps(edited, indent=1) + "\n").encode()
                (root / folder / "pins.json").write_bytes(edited_raw)
                (root / folder / "input-lock.json").write_text(json.dumps({**lock, "entries": edited["entries"],
                                                                           "from": [{**lock["from"][0], "sha256": setup.sha256(edited_raw)}]}, indent=1) + "\n")
                with self.assertRaisesRegex(setup.Problem, "has written no "):
                    setup.read_lock(req, f"{folder}/request.json", stale_view)
                (root / folder / "pins.json").write_bytes(pins_raw)
                (root / folder / "input-lock.json").write_text(json.dumps(lock, indent=1) + "\n")
                # Tampering with input-lock.json is still refused even under a stale view.
                bad_lock = {**lock, "entries": [{"id": "source:s", "kind": "git-mirror", "name": "s", "mirror": "tampered", "how": "held", "url": "https://github.com/o/r.git"}]}
                (root / folder / "input-lock.json").write_text(json.dumps(bad_lock, indent=1) + "\n")
                with self.assertRaisesRegex(setup.Problem, "has written no "):
                    setup.read_lock(req, f"{folder}/request.json", stale_view)
                # Superseded pin job in batch map is also refused.
                (root / folder / "input-lock.json").write_text(json.dumps(lock, indent=1) + "\n")
                (root / "verification/batches/b1-pin.json").write_text(json.dumps({
                    "schema": setup.batch.MAP_SCHEMA, "batch": "b1-pin", "rows": {"pin": {"current": "job-pin-2", "history": [{"job": "job-pin-1"}]}},
                }))
                with self.assertRaisesRegex(setup.Problem, "has written no "):
                    setup.read_lock(req, f"{folder}/request.json", stale_view)


if __name__ == "__main__":
    unittest.main()
