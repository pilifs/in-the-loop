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

import functools
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import sys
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

del test_formats, test_readiness   # their tests are their own: only the helpers are used here

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402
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


class TheRequestAndTheRecord(unittest.TestCase):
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

    def test_a_tasks_job_needs_its_readiness_runs_with_no_network_and_promises_its_tests(self):
        asked = request()
        with unittest.mock.patch.object(setup, "ROOT", Path("/nowhere")):
            plan = setup.planned(asked, lock())
            manifest = setup.tasks_manifest(asked, "request.json", plan)
        row, = manifest["rows"]
        job = row["override"]
        self.assertEqual((manifest["batch"], manifest["created"], row["row"], job["purpose"], job["needs"], job["environment"]),
                         ("made-up", asked["created"], "S48-landed-tests", "test", [{"readiness": plan[0]["key"]}], {"network": "none"}))
        self.assertEqual([s["promises"] for s in job["steps"]], [{"tests": {"reports": ["**/TEST-*.xml"], "min": 1}}] * 2)
        self.assertEqual(job["outputs"], ["verification/setups/made-up/out/S48/landed-tests/tests.json"])
        self.assertIn('export ITL_READINESS_OUT="$PWD/verification/setups/made-up/out/S48/landed-tests" && bash task.sh fix', job["steps"][0]["run"])

    def test_the_record_has_its_five_sections_whatever_happened_and_a_page_takes_it_whole(self):
        asked = request(replacements=[{"dead": "https://repo.gone.example/libs/", "standIn": "https://mirror.example.org/libs/", "evidence": "the project's notice of 2024"}])
        calls = [{"by": "the setup agent", "what": "S48 is set up at both pins from the module's own build.", "why": "its build configures", "case": "S48", "rely": "may"}]
        # Nothing pinned yet: the record says so, in every section.
        early = setup.record(asked, "request.json", None, {"jobs": [], "readiness": []}, calls)
        self.assertEqual((early["ready"], [w["what"] for w in early["withheld"]], early["rely"]["mayNot"][0]),
                         ([], ["the pin"], "Nothing of this setup: its inputs are not pinned."))
        page = setup.render(early)
        self.assertEqual(sorted(setup.sections(page)), sorted(name for name, _ in setup.SECTIONS))
        self.assertIn("no input lock has been composed", setup.sections(page)["withheld"])
        self.assertIn("proposes https://mirror.example.org/libs/ as the stand-in", setup.sections(page)["judgments"])
        self.assertIn("only a person adds it", setup.sections(page)["judgments"])
        # Pinned, and the one task's receipt is ready (read from the working copy).
        with tempfile.TemporaryDirectory() as root, unittest.mock.patch.object(setup, "ROOT", Path(root)):
            plan, = setup.planned(asked, lock())
            receipt = {"state": "ready", "key": plan["key"], "lock": plan["operation"]["lock"], "starts": {"fetchRun": 1, "offline": 1},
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
            self.assertTrue(any(f"revision `{PARENT}` of made-up is pinned by its id alone: its signature is not checked" in line and "FEDCBA9876543210" in line
                                for line in done["rely"]["mayNot"]))
            self.assertTrue(any("S48: S48 is set up at both pins" in line for line in done["rely"]["may"]))
            # The same task withheld: it is in that section with its stage and outcome, and nothing says it is ready.
            setup.write_json(Path(root) / readiness.FOLDER / "receipts" / f"{plan['key']}.json",
                             {"state": "failed", "key": plan["key"], "stage": "fetch", "outcome": "absent", "why": "no authorised source has g:a:1", "rounds": []})
            held = setup.record(asked, "request.json", lock(), {"jobs": [], "readiness": [{"key": plan["key"], "state": "withheld"}]}, [])
            self.assertEqual((held["ready"], [(w["stage"], w["outcome"]) for w in held["withheld"]]), ([], [("fetch", "absent")]))
            self.assertIn("S48 landed-tests: no readiness at `tests-run` (withheld at the fetch stage, absent).", held["rely"]["mayNot"])
        # A page with other sections takes the record in place of the one it had, and keeps the rest.
        before = "# Setup of made-up\n\nWhat the agent did.\n\n## Setup record\n\nan older record\n\n## After it\n\nkept\n"
        after = setup.into_page(before, setup.render(done))
        self.assertNotIn("an older record", after)
        self.assertTrue(after.startswith("# Setup of made-up\n\nWhat the agent did.\n\n## Setup record\n\n") and after.endswith("## After it\n\nkept\n"))
        self.assertEqual(sorted(setup.sections(after)), sorted(name for name, _ in setup.SECTIONS))
        self.assertIsNone(setup.sections("# A page\n\n## Setup Agent Notes\n\nfree prose\n"))
        # A section someone emptied or cut is absent from what a reader gets: it can say which.
        cut = after.replace("### What was withheld, and why\n\nNothing.", "### What was withheld, and why\n")
        self.assertNotIn("withheld", setup.sections(cut))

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
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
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


@cost("tool")
class WhatThePinJobFinds(Fixture):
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
        # A file the machine holds, with nothing else to say what it should be, is pinned by itself, and the entry says so.
        alone = self.request(tools=[{"id": "tool-3", "kind": "file", "url": self.url + "dist/elsewhere.tar.gz", "path": str(held)}])
        alone["cases"][0].pop("jdk")
        entry = self.entry(self.pin(alone), "tool:tool-3")
        self.assertEqual((entry["sha256"], entry["pinnedBy"]), (hashlib.sha256(b"another tool\n").hexdigest(), ["the file this machine holds, and nothing beside it"]))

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
    def test_a_pull_request_names_its_revision_where_the_mirror_has_its_ref_and_nowhere_else(self):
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
        jar = self.dir / "releases/made-up-1.1.jar"
        jar.parent.mkdir(exist_ok=True)
        jar.write_bytes(b"the released classes\n")
        asked = self.request()
        asked["cases"][0]["released"] = {"candidates": [
            {"coordinates": "g:made-up:1.0", "sources": sources("made-up-1.0-sources.jar", "class B { int answer() { return 41; } }\n")},
            {"coordinates": "g:made-up:1.1", "sources": sources("made-up-1.1-sources.jar", "class B { int answer() { return 42; } }\n"), "jar": str(jar)},
            {"coordinates": "g:made-up:9.9", "sources": str(self.dir / "releases/no-such-sources.jar")}]}
        said = setup.released(asked, "S48", self.dir / "scratch", [], ["127.0.0.1"])
        # The changed main source file is what is matched: the test beside it is in no release's sources artifact.
        self.assertEqual((said["state"], said["revision"], [f["path"] for f in said["files"]]),
                         ("matched", {"as": "fix", "commit": self.fix}, ["module/src/main/java/a/B.java"]))
        self.assertEqual([(c["coordinates"], c["state"], c["matched"], c["of"]) for c in said["candidates"]],
                         [("g:made-up:1.0", "no-match", 0, 1), ("g:made-up:1.1", "matched", 1, 1), ("g:made-up:9.9", "unreadable", 0, 1)])
        entry, = said["entries"]
        jar_said, = entry["jars"]
        self.assertEqual((entry["id"], entry["kind"], jar_said["sha256"], jar_said["signature"]), ("released:S48:g:made-up:1.1", "released-input", hashlib.sha256(b"the released classes\n").hexdigest(), {"state": "missing"}))
        self.assertEqual(entry["evidence"]["files"], [{"path": "module/src/main/java/a/B.java", "blob": self.git("rev-parse", f"{self.fix}:module/src/main/java/a/B.java"), "entry": "a/B.java",
                                                       "artifact": asked["cases"][0]["released"]["candidates"][1]["sources"]}])
        self.assertEqual(setup.lock_problems({"schema": setup.LOCK, "batch": "made-up", "state": "pinned", "problems": [], "entries": said["entries"]}), [])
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
                                                                                                    sources("made-up-1.2-sources.jar", "class B { int answer() { return 45; } }\n")]},
                                                      {"coordinates": "g:made-up:1.2-one-module", "sources": str(self.dir / "releases/other-1.2-sources.jar")}]}
        across = setup.released(two, "S48", self.dir / "scratch", [], ["127.0.0.1"])
        self.assertEqual([(c["coordinates"], c["state"], c["matched"], c["of"]) for c in across["candidates"]], [("g:made-up:1.2", "matched", 2, 2), ("g:made-up:1.2-one-module", "partial", 1, 2)])
        self.assertEqual(sorted((f["path"], Path(f["artifact"]).name) for f in across["entries"][0]["evidence"]["files"]),
                         [("module/src/main/java/a/B.java", "made-up-1.2-sources.jar"), ("other/src/main/java/a/C.java", "other-1.2-sources.jar")])
        self.assertIn("not built or run from this input", entry["doesNotSupport"])
        # At the parent, the older release is the one that matches: the evidence is of that revision.
        asked["cases"][0]["released"]["revision"] = "parent"
        asked["cases"][0]["released"]["files"] = ["module/src/main/java/a/B.java"]
        self.assertEqual([c["state"] for c in setup.released(asked, "S48", self.dir / "scratch", [], ["127.0.0.1"])["candidates"]], ["matched", "no-match", "unreadable"])
        # In the record: ready as a released input, and never as a build of the revision.
        pins = self.pin(asked)
        with unittest.mock.patch.object(setup, "ROOT", self.dir):
            done = setup.record(asked, "request.json", {**pins, "schema": setup.LOCK, "entries": pins["entries"] + said["entries"], "from": []}, {"jobs": [], "readiness": []}, [])
        self.assertEqual([(r["case"], r["level"], r["coordinates"]) for r in done["ready"]], [("S48", "released-input", "g:made-up:1.1")])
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
        ran = subprocess.run([sys.executable, "jobs/setup.py", *args], cwd=self.repo.dir, text=True, capture_output=True,
                             env={**os.environ, "VERIFY_REPO": str(self.repo.dir), **self.env}, timeout=300)
        if check and ran.returncode != 0:
            self.fail(f"setup.py {args} exited {ran.returncode}:\n{ran.stdout}\n{ran.stderr}")
        return ran

    def run_queue(self, message):
        self.repo.commit(message)
        return self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout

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
        self.repo.pipeline("submit", "--manifest", said["manifest"])
        out = self.run_queue("the pin job of the setup")
        pin_job, = json.loads((self.repo.dir / "verification/batches/made-up-pin.json").read_text())["rows"].values()
        self.assertIn(f"{pin_job['current']}: passed", out)
        # The lock, composed from what the job wrote (its result is not collected yet: it is read where it is).
        locked = json.loads(self.setup("lock", "request.json").stdout)
        self.assertEqual((locked["state"], locked["entries"], locked["problems"], locked["from"][0]["job"]), ("pinned", 5, [], pin_job["current"]))
        lock_file = json.loads((self.repo.dir / "verification/setups/made-up/input-lock.json").read_text())
        wrapper = next(e for e in lock_file["entries"] if e["id"] == "tool:wrapper")
        self.assertEqual((wrapper["sha256"], wrapper["wrapperOf"]["buildPins"]), (hashlib.sha256(self.tool).hexdigest(), False))
        # The task: one operation, written from the lock, and one job that needs it.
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
        self.setup("judge", "request.json", "--by", "the setup agent of the made-up run", "--what", "S48 is set up from its own build at both pins.",
                   "--why", "the build configures from what this machine holds", "--case", "S48", "--rely", "may")
        (self.repo.dir / "SETUP.md").write_text("# Setup of the made-up batch\n\nWhat the agent did.\n")
        counted = json.loads(self.setup("record", "request.json", "--into", "SETUP.md").stdout)
        self.assertEqual((counted["asked"], counted["ready"], counted["withheld"], counted["judgments"]), (1, 1, 0, 1))
        document = json.loads((self.repo.dir / "verification/setups/made-up/setup-record.json").read_text())
        ready, = document["ready"]
        self.assertEqual((ready["case"], ready["task"], ready["level"], ready["key"], ready["lock"], ready["job"]["id"], ready["job"]["status"]),
                         ("S48", "build", "builds", task["key"], operation["lock"]["entries"], consumer, "passed"))
        page = setup.sections((self.repo.dir / "SETUP.md").read_text())
        self.assertEqual(sorted(page), sorted(name for name, _ in setup.SECTIONS))
        self.assertIn(f"S48: build at `builds`, by receipt `verification/readiness/receipts/{task['key']}.json`", page["ready"])
        self.assertIn("S48 is set up from its own build at both pins. By the setup agent of the made-up run", page["judgments"])
        self.assertIn("is pinned by its id alone: its signature is missing", page["rely"])
        # Mid-proof: the domain agent's work on the same case reaches a task the setup never ran. It says the case,
        # the task and what it is missing; that is one more operation of the same request, and one more job that waits.
        again = '{"name": "read-twice", "level": "builds", "steps": [{"name": "read", "run": "bash build.sh && cp \\"$ITL_READINESS_OUT/built.txt\\" \\"$ITL_READINESS_OUT/twice.txt\\""}], ' \
                '"outputs": [{"path": "twice.txt"}], "describes": {"harness": "the second reading"}}'
        self.setup("add", "request.json", "--case", "S48", "--task", again, "--missing", "the harness's second reading, which the setup never ran",
                   "--by", "the domain agent of the made-up run")
        more = json.loads(self.setup("tasks", "request.json").stdout)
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
        self.setup("record", "request.json", "--into", "SETUP.md")
        page = setup.sections((self.repo.dir / "SETUP.md").read_text())
        self.assertIn("S48: read-twice at `builds`", page["asked"])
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
        self.assertEqual((document["ready"], document["withheld"][0]["what"]), ([], "the pin"))
        self.assertIn("is not in the mirror", document["withheld"][0]["why"])


if __name__ == "__main__":
    unittest.main()
