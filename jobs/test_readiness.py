#!/usr/bin/env python3
"""Tests of jobs/readiness.py on a made-up nested build: a stand-in for a build tool whose second stage asks for
a prerequisite nobody knew of, a repository served on this machine, and a base of prepared inputs.

  python3 jobs/test_readiness.py

Nothing leaves the machine: the repository is an HTTP server on 127.0.0.1, which the consumer, in its network
namespace, cannot reach. That it cannot is part of what the consumer checks.
"""

import contextlib
import errno
import fcntl
import functools
import hashlib
import http.server
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import readiness  # noqa: E402
import sandbox  # noqa: E402

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# The consumer: a build in two stages. The first needs a tool distribution and a BOM; the second, a nested tool,
# asks for its own module only once the first is satisfied. It refuses to pass if it can reach the repository, or
# if it can write into the prepared inputs.
BUILD = r'''
set -u
view="$FIXTURE_CACHE"
test -f "$view/downloads/tool-3.tar.gz" || { echo "the tool distribution is missing"; exit 3; }
test -f "$view/m2/g/stage-one/1.0/stage-one-1.0.pom" || { echo "> Could not find g:stage-one:1.0."; exit 1; }
test -f "$view/m2/g/nested-tool/2.0/nested-tool-2.0.jar" || { echo "[ERROR] Could not find artifact g:nested-tool:jar:2.0 in central"; exit 1; }
if python3 -c "import socket,sys; socket.create_connection(('127.0.0.1', int(sys.argv[1])), 1)" "$REPOSITORY_PORT" 2>/dev/null; then
  echo "the repository can be reached: this is not offline"; exit 9
fi
if echo tampered >> "$view/m2/g/prepared/1.0/prepared-1.0.pom" 2>/dev/null; then echo "the prepared inputs can be written"; exit 8; fi
# Prepared inputs alone: nothing the machine holds beside them (a folder of the test's that is no input stands for
# ~/.m2 and ~/.gradle), an empty /tmp, no build tool's home handed down, and the tools the operation says it reads.
test -z "${FIXTURE_NOT_AN_INPUT:-}" || test ! -e "$FIXTURE_NOT_AN_INPUT" || { echo "what is no input can be read: this is not a clean worker"; exit 10; }
test -z "$(ls -A /tmp)" && test -z "${GRADLE_USER_HOME:-}" || { echo "a /tmp or a build tool's home was inherited"; exit 10; }
test -z "${FIXTURE_TOOLCHAIN:-}" || test -f "$FIXTURE_TOOLCHAIN/jdk" || { echo "the declared toolchain cannot be read"; exit 11; }
test "$ITL_READINESS_M2" = "$view/m2" && grep -q itlReadiness "$ITL_READINESS_GRADLE_INIT" || { echo "the view's tools are not given"; exit 7; }
# What a Gradle build is given to read: the fetched modules, each whole, and nothing of the base's own.
test -f "$ITL_READINESS_FETCHED_M2/g/nested-tool/2.0/nested-tool-2.0.pom" && test -f "$ITL_READINESS_FETCHED_M2/g/nested-tool/2.0/nested-tool-2.0.jar" \
  && test ! -e "$ITL_READINESS_FETCHED_M2/g/prepared" || { echo "the fetched modules are not laid apart"; exit 6; }
cat "$view/m2/g/prepared/1.0/prepared-1.0.pom" "$view/m2/g/stage-one/1.0/stage-one-1.0.pom" "$view/m2/g/nested-tool/2.0/nested-tool-2.0.jar" > "$ITL_READINESS_OUT/built.txt"
echo built
'''


class Clock:
    """In place of `readiness.time`: only a wait moves it (each by LATE more than it asked for), never a busy machine."""

    def __init__(self, late=0.0):
        self.now, self.late = 1000.0, late

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds + self.late


class Quiet(http.server.SimpleHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        Quiet.seen.append(self.path)
        super().do_GET()


@cost("tool")
@unittest.skipUnless(sandbox.probe()["enforced"], "this host cannot take a command's network away (bubblewrap)")
class NestedBuild(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="readiness-test-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.repository, self.base, self.cwd = self.dir / "repository", self.dir / "base", self.dir / "checkout"
        self.publish("g/stage-one/1.0/stage-one-1.0.pom", b"<project><packaging>pom</packaging></project>\n")
        self.publish("g/nested-tool/2.0/nested-tool-2.0.pom",
                     b"<project><!-- do_not_remove: published-with-gradle-metadata --><artifactId>nested-tool</artifactId></project>\n")
        self.publish("g/nested-tool/2.0/nested-tool-2.0.module", b'{"formatVersion": "1.1"}\n')
        self.publish("g/nested-tool/2.0/nested-tool-2.0.jar", b"the nested tool's classes\n")
        self.tool = b"the tool distribution, version 3\n"
        self.publish("dist/tool-3.tar.gz", self.tool, checksum=False)
        prepared = self.base / "m2/g/prepared/1.0/prepared-1.0.pom"
        prepared.parent.mkdir(parents=True)
        prepared.write_text("<project>prepared by the first setup</project>\n")
        (self.base / "tools").mkdir()
        (self.base / "tools/launcher").write_text("a wrapper\n")
        self.cwd.mkdir()
        (self.cwd / "build.sh").write_text(BUILD)
        (self.dir / "toolchain").mkdir()
        (self.dir / "toolchain/jdk").write_text("a JDK\n")
        (self.dir / "not-an-input").mkdir()
        (self.dir / "not-an-input/settings.xml").write_text("what the machine holds beside the prepared inputs\n")
        inherited = {"GRADLE_USER_HOME": "/somewhere/else", **({"FIXTURE_NOT_AN_INPUT": str(self.dir / "not-an-input/settings.xml")}
                                                              if Path.home() in self.dir.parents else {})}
        patched = unittest.mock.patch.dict(os.environ, inherited)
        patched.start()
        self.addCleanup(patched.stop)
        Quiet.seen = []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.repository)))
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()   # it looks this often whether it is to stop
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"
        os.environ["REPOSITORY_PORT"] = str(self.server.server_address[1])
        self.store = readiness.Store(self.dir / "store")

    def publish(self, rel, data, checksum=True):
        path = self.repository / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if checksum:
            Path(str(path) + ".sha1").write_text(hashlib.sha1(data).hexdigest() + "\n")

    def operation(self, **over):
        operation = {
            "schema": "itl-readiness-operation/v1", "title": "Build the made-up module with its nested tool", "consumer": "T01",
            "describes": {"project": "made-up", "revision": "0123abcd", "module": "app", "task": "build", "toolchain": {"tool": "3"}},
            "level": "builds", "base": {"path": str(self.base)}, "view": {"env": "FIXTURE_CACHE"}, "layout": {"maven": "m2"},
            "repositories": [self.url],
            "pinned": [{"path": "downloads/tool-3.tar.gz", "url": self.url + "dist/tool-3.tar.gz", "sha256": hashlib.sha256(self.tool).hexdigest()}],
            "reads": [str(self.dir / "toolchain")],
            "task": {"steps": [{"name": "build", "run": "bash build.sh"}], "env": {"FIXTURE_TOOLCHAIN": str(self.dir / "toolchain")}},
            "outputs": [{"path": "built.txt"}], "rounds": 4}
        operation.update(over)
        return operation

    def resolve(self, operation=None, allow=None, n=1):
        return readiness.resolve(operation or self.operation(), self.store, self.cwd, self.dir / f"work-{n}", [self.url] if allow is None else allow,
                                 by={"job": "made-up"})

    def base_bytes(self):
        return {p.relative_to(self.base).as_posix(): p.read_bytes() for p in self.base.rglob("*") if p.is_file()}


class OneRequestResolvesTheWholeTask(NestedBuild):
    def test_the_second_stage_asks_for_what_nobody_knew_of_and_the_bundle_is_published_once_it_ran_offline(self):
        before = self.base_bytes()
        receipt = self.resolve()
        self.assertEqual((receipt["state"], receipt["outcome"], len(receipt["rounds"])), ("ready", "ready", 3), receipt.get("why"))
        # Round 1 had the declared tool fetched and found the BOM missing; round 2 found the nested tool's module,
        # which no one had named; round 3 ran through.
        self.assertEqual([(r["missing"], r["result"]) for r in receipt["rounds"]],
                         [(["g:stage-one:1.0"], "failed"), (["g:nested-tool:2.0"], "failed"), ([], "passed")])
        self.assertEqual([[f["path"] for f in r["fetched"]] for r in receipt["rounds"]],
                         [["downloads/tool-3.tar.gz"], ["m2/g/stage-one/1.0/stage-one-1.0.pom"],
                          # Its POM says it was published with Gradle's metadata, which Gradle then requires: fetched with it.
                          ["m2/g/nested-tool/2.0/nested-tool-2.0.pom", "m2/g/nested-tool/2.0/nested-tool-2.0.module",
                           "m2/g/nested-tool/2.0/nested-tool-2.0.jar"]])
        self.assertEqual(receipt["fetch"]["files"], 5)
        self.assertEqual(receipt["resolvedBy"]["sourceLists"], readiness.lists_in_force([self.url], readiness.fetch_rule(), {})[1])
        # The repository is this machine's own loopback: nothing left the machine, no request took a turn, nothing to warn of.
        self.assertEqual((receipt["fetch"]["outside"], "warnings" in receipt), ({"files": 0, "bytes": 0}, False))
        # What the task reads beside its base is in the receipt: a bare path is declared, and nothing vouches for it.
        self.assertEqual(receipt["reads"], [{"path": str(self.dir / "toolchain"), "verified": False}])
        # The fetched modules are also laid apart, in the same layout, for a Gradle build's file repository.
        fetched = self.dir / "work-1/view-3/itl-readiness-fetched"
        self.assertEqual(sorted(p.relative_to(fetched).as_posix() for p in fetched.rglob("*") if p.suffix in (".pom", ".module", ".jar")),
                         ["g/nested-tool/2.0/nested-tool-2.0.jar", "g/nested-tool/2.0/nested-tool-2.0.module", "g/nested-tool/2.0/nested-tool-2.0.pom",
                          "g/stage-one/1.0/stage-one-1.0.pom"])
        # Offline was shown, not assumed: the probe saw loopback alone, and the consumer itself could not reach the repository.
        self.assertEqual((receipt["offline"]["network"]["enforced"], receipt["offline"]["network"]["probe"]["interfaces"]), (True, ["lo"]))
        self.assertEqual(receipt["offline"]["outputs"][0]["path"], "built.txt")
        # The bundle is in the store, read-only, each file with its source and what vouched for it; staging is gone.
        bundle = self.store.bundle(receipt["key"])
        by_path = {f["path"]: f for f in receipt["bundle"]["files"]}
        self.assertEqual(by_path["downloads/tool-3.tar.gz"]["verifiedBy"], "the operation's sha256")
        self.assertEqual(by_path["m2/g/stage-one/1.0/stage-one-1.0.pom"]["verifiedBy"], "the repository's sha1")
        self.assertEqual((bundle / "m2/g/nested-tool/2.0/nested-tool-2.0.jar").read_bytes(), b"the nested tool's classes\n")
        self.assertFalse(os.access(bundle / "downloads/tool-3.tar.gz", os.W_OK))
        self.assertEqual(list((self.store.root / "staging").iterdir()), [])
        self.assertEqual(self.base_bytes(), before)                     # the prepared inputs are as they were
        self.assertEqual(self.store.check(receipt["key"])["state"], "satisfied")
        # What it took on disk is measured (VF-097 items 1 and 4): the most its work folder and its staging held at a
        # sample, what they hold at the end (the staging is the bundle by then), and the bundle.
        took = receipt["disk"]
        self.assertTrue(took["peakBytes"] >= took["endBytes"] > 0 and took["bundleBytes"] > 0 and took["samples"] >= 2, took)
        self.assertEqual(took["of"], "the resolution's work folder and what it staged")

    def test_an_archive_of_the_bundle_is_recorded_with_its_entries_beside_its_bytes(self):
        """VF-097 item 14: a receipt named each archive by its bytes' digest alone, and a second build of the same
        module, which differs in its entries' times, could be bound to it by nothing."""
        import io
        import zipfile
        import archives
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as jar:
            jar.writestr("g/Tool.class", b"the nested tool's class")
            jar.writestr("META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\n")
        self.publish("g/nested-tool/2.0/nested-tool-2.0.jar", packed.getvalue())
        (self.cwd / "build.sh").write_text(BUILD + 'cp "$view/m2/g/nested-tool/2.0/nested-tool-2.0.jar" "$ITL_READINESS_OUT/built.jar"\n'
                                           + """printf '{"jars": [{"name": "built.jar", "sha256": "%s", "members": {"g/Tool.class": "%s"}}]}' """
                                           + f"{'5' * 64} {'6' * 64}" + ' > "$ITL_READINESS_OUT/inventory.json"\n')
        receipt = self.resolve(self.operation(outputs=[{"path": "built.txt"}, {"path": "built.jar"}, {"path": "inventory.json", "archives": True}]))
        self.assertEqual(receipt["state"], "ready", receipt.get("why"))
        by_path = {f["path"]: f for f in receipt["bundle"]["files"]}
        entries = archives.entries_of({"g/Tool.class": hashlib.sha256(b"the nested tool's class").hexdigest(),
                                       "META-INF/MANIFEST.MF": hashlib.sha256(b"Manifest-Version: 1.0\n").hexdigest()})
        self.assertEqual((by_path["m2/g/nested-tool/2.0/nested-tool-2.0.jar"]["entries"], entries["count"]), (entries, 2))
        # A file that is no archive has none, one that only looks like one says so, and the manifest in the bundle says the same.
        self.assertNotIn("entries", by_path["m2/g/stage-one/1.0/stage-one-1.0.pom"])
        self.assertEqual(by_path["downloads/tool-3.tar.gz"].get("entries"), None)
        manifest = json.loads((self.store.bundle(receipt["key"]) / "bundle.json").read_text())
        self.assertEqual({f["path"]: f.get("entries") for f in manifest["files"]}, {f["path"]: f.get("entries") for f in receipt["bundle"]["files"]})
        # An output that is an archive is recorded the same way; the bundle's own digest is of its files' bytes, as it was.
        self.assertEqual({o["path"]: o.get("entries") for o in receipt["offline"]["outputs"]}, {"built.txt": None, "built.jar": entries, "inventory.json": None})
        # An output that is an inventory of the archives a task built has each of them in the receipt at both levels,
        # with every entry's digest where the inventory lists them, so that a later build of the same revision is
        # bound to this one without the files themselves, and one that is not bound is told apart by its entries.
        self.assertEqual(receipt["offline"]["outputs"][2]["archives"],
                         [{"name": "built.jar", "sha256": "5" * 64, "entries": archives.entries_of({"g/Tool.class": "6" * 64}), "members": {"g/Tool.class": "6" * 64}}])
        later = {"built.jar": {"name": "built.jar", "sha256": "7" * 64, "members": {"g/Tool.class": "6" * 64, "META-INF/MANIFEST.MF": "8" * 64}}}
        said = archives.bind({row["name"]: row for row in receipt["offline"]["outputs"][2]["archives"]}, later)
        self.assertEqual((said["bound"], said["unbound"][0]["differences"]), (False, {"added": ["META-INF/MANIFEST.MF"], "removed": [], "changed": []}))
        (self.cwd / "build.sh").write_text(BUILD + 'echo "no inventory" > "$ITL_READINESS_OUT/inventory.json"\n')
        refused = self.resolve(self.operation(outputs=[{"path": "built.txt"}, {"path": "inventory.json", "archives": True}], describes={"task": "an inventory that is none"}), n=2)
        self.assertEqual((refused["state"], refused["outcome"], refused["why"]), ("failed", "output-mismatch", "inventory.json is not an inventory of archives"))
        self.assertEqual(self.store.verify(receipt["key"]), [])

    def test_an_identical_request_reuses_the_receipt_and_another_toolchain_is_another_request(self):
        with unittest.mock.patch.object(readiness, "lists_in_force", side_effect=ValueError("cannot describe the sources")) as lists:
            first = self.resolve()
            asked = len(Quiet.seen)
            again = self.resolve(self.operation(title="The same thing, asked by another case", consumer="T02"), n=2)
            lists.assert_called_once()
        self.assertNotIn("sourceLists", first["resolvedBy"])
        self.assertEqual((again.get("reused"), again["key"], len(Quiet.seen)), (True, first["key"], asked))
        other = self.operation()
        other["describes"] = {**other["describes"], "toolchain": {"tool": "4"}}
        self.assertNotEqual(readiness.key(other), first["key"])
        self.assertEqual(readiness.key(self.operation(requestedBy="someone else")), first["key"])
        steps = self.operation()
        steps["task"] = {"steps": [{"name": "build", "run": "bash build.sh --another-goal"}]}
        self.assertNotEqual(readiness.key(steps), first["key"])            # another task is another request
        # How far "ready" goes is part of what is asked: a receipt that a task graph configures (the S batch's 98 dry
        # runs all did, and 41 of its 49 builds then failed for setup reasons) answers no request to build or read,
        # and one for a build answers none for less: each level is asked for and shown by its own task.
        for level in (lv for lv in readiness.LEVELS if lv != self.operation()["level"]):
            lower = self.operation(level=level)
            self.assertNotEqual(readiness.key(lower), first["key"], level)
            self.assertEqual(self.store.check(readiness.key(lower))["state"], "waiting", level)

    def test_a_resolution_that_asks_outside_for_more_than_expected_says_so_and_is_not_stopped(self):
        # The loopback repository counted as outside, and two files as already many: the rule's numbers, not its code.
        rule = {"gap": 0, "warnFiles": 2, "local": []}
        with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_RULE": json.dumps(rule), "ITL_FETCH_QUEUE": str(self.dir / "fetch-queue.lock")}):
            receipt = self.resolve()
        self.assertEqual((receipt["state"], receipt["fetch"]["outside"]["files"], len(receipt["warnings"])), ("ready", 5, 1), receipt.get("why"))
        self.assertIn("asked repositories outside the machine for 5 file(s)", receipt["warnings"][0])
        self.assertIn("It was not stopped", receipt["warnings"][0])
        self.assertTrue((self.dir / "fetch-queue.lock").exists())          # each request took its turn in the queue it was given

    def test_two_resolutions_of_one_request_at_once_are_one_resolution_and_the_second_finds_its_receipt(self):
        receipts = [None, None]

        def one(n):
            receipts[n] = readiness.resolve(self.operation(), self.store, self.cwd, self.dir / f"work-{n + 1}", [self.url], by={"job": f"made-up-{n}"})
        threads = [threading.Thread(target=one, args=(n,)) for n in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(120)
        self.assertEqual([r["state"] for r in receipts], ["ready", "ready"], [r.get("why") for r in receipts])
        self.assertEqual(sorted(bool(r.get("reused")) for r in receipts), [False, True])      # one ran the rounds; the other waited and read its receipt
        self.assertEqual(len({r["bundle"]["digest"] for r in receipts}), 1)
        self.assertEqual(len([p for p in Quiet.seen if not p.endswith(".sha1")]), 5)        # each file was asked of the repository once
        self.assertIsNone(self.store.verify(receipts[0]["key"]) or None)

    def test_a_bundle_that_changed_since_its_receipt_is_not_handed_out_and_is_resolved_again(self):
        receipt = self.resolve()
        tampered = self.store.bundle(receipt["key"]) / "m2/g/stage-one/1.0/stage-one-1.0.pom"
        tampered.chmod(0o644)
        tampered.write_text("<project>something else</project>\n")
        said = self.store.check(receipt["key"])
        self.assertEqual(said["state"], "failed")
        self.assertIn("its bundle is not what the receipt names: m2/g/stage-one/1.0/stage-one-1.0.pom", said["why"])
        again = self.resolve(n=2)
        self.assertEqual((again["state"], again.get("reused"), [a["state"] for a in again["attempts"]]), ("ready", None, ["ready"]))
        self.assertEqual(self.store.check(receipt["key"])["state"], "satisfied")
        self.assertEqual(tampered.read_bytes(), b"<project><packaging>pom</packaging></project>\n")


class TwoResolutionsAtOnce(unittest.TestCase):
    """R2: a late failure wrote its receipt over a ready one. The lock, the store and the receipts are real, the task is played."""

    def test_the_second_finds_the_first_ones_receipt_and_another_key_does_not_wait_for_either(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("base", "checkout"):
            (folder / name).mkdir()
        store, ran, receipts = readiness.Store(folder / "store"), [], {}
        first_works, second_came, other_is_ready, first_is_ready = (threading.Event() for _ in range(4))

        def resolve(name, task="one"):
            operation = {"schema": readiness.OPERATION, "title": task, "describes": {"task": task}, "level": "builds", "base": {"path": str(folder / "base")},
                         "repositories": [], "task": {"steps": [{"name": "build", "run": "played"}]}, "outputs": [{"path": "built.txt"}]}
            receipts[name] = readiness.resolve(operation, store, folder / "checkout", folder / name, [], by={"job": name})

        def lock(file, how, flock=fcntl.flock):
            if threading.current_thread().name == "second":
                second_came.set()
            flock(file, how)

        def played(operation, view, out, cwd, log, *_, **__):
            name = threading.current_thread().name
            ran.append(name)
            log.write_text("")
            if name == "first":
                first_works.set()
                ran.append(("the second came", second_came.wait(5), "the other is ready", other_is_ready.wait(5)))
            if name == "second":      # without the lock it gets here, and fails once the first one's receipt is there
                second_came.set()
                first_is_ready.wait(5)
            else:
                (out / "built.txt").write_text("built")
            return name != "second", [{"name": "build", "run": "played", "exitCode": int(name == "second"), "logStart": 0, "logEnd": 0}], {}

        with unittest.mock.patch.object(readiness, "run_consumer", played), unittest.mock.patch.object(fcntl, "flock", lock):
            first, second = (threading.Thread(target=resolve, args=(name,), name=name) for name in ("first", "second"))
            first.start()
            first_works.wait(5)
            second.start()
            second_came.wait(5)
            resolve("other", "another")
            other_is_ready.set()
            first.join(10)
            first_is_ready.set()
            second.join(10)
        # The store keeps the first one's receipt, and the second one hands out exactly that.
        kept = store.receipt(receipts["first"]["key"])
        self.assertEqual((kept["state"], kept["resolvedBy"]["job"], kept["attempts"], store.verify(kept["key"])), ("ready", "first", [], []))
        self.assertEqual((receipts["first"], receipts["second"]), (kept, {**kept, "reused": True}))
        self.assertEqual((receipts["other"]["state"], receipts["other"]["resolvedBy"]["job"], receipts["other"]["key"] == kept["key"]), ("ready", "other", False))
        self.assertEqual(ran, ["first", "MainThread", ("the second came", True, "the other is ready", True)])


class WhatARealGraphAsksFor(NestedBuild):
    """What the S batch's first setup pass left out, in small: a module with a parent, a file beside a module's
    JAR, two pins that lack different things, and the same files needed by one case after another."""

    def script(self, text):
        (self.cwd / "build.sh").write_text('set -u\nview="$FIXTURE_CACHE"\n' + text)

    def test_a_module_comes_with_its_parents_and_a_file_the_tool_names_is_fetched_by_its_name(self):
        parent = b"<project><parent><groupId>g</groupId><artifactId>grand</artifactId><version>1</version></parent><packaging>pom</packaging></project>\n"
        self.publish("g/child/1.0/child-1.0.pom", b"<project><!-- <parent><groupId>no</groupId><artifactId>no</artifactId><version>0</version></parent> -->\n"
                     b"<parent>\n <groupId>g</groupId>\n <artifactId>parent</artifactId>\n <version>1</version>\n</parent></project>\n")
        self.publish("g/child/1.0/child-1.0.jar", b"classes\n")
        self.publish("g/child/1.0/child-1.0-linux.jar", b"a native library\n")
        self.publish("g/parent/1/parent-1.pom", parent)                 # its own parent, g:grand:1, is in no repository here
        self.script('m="$view/m2/g/child/1.0"\n'
                    'test -f "$m/child-1.0.pom" || { echo "> Could not find g:child:1.0."; exit 1; }\n'
                    'test -f "$view/m2/g/parent/1/parent-1.pom" || { echo "the parent did not come with its module"; exit 4; }\n'
                    'test -f "$m/child-1.0-linux.jar" || { echo "   > Could not find child-1.0-linux.jar (g:child:1.0)."; exit 1; }\n'
                    'echo built > "$ITL_READINESS_OUT/built.txt"\n')
        receipt = self.resolve(self.operation(pinned=[]))
        self.assertEqual((receipt["state"], [r["result"] for r in receipt["rounds"]]), ("ready", ["failed", "failed", "passed"]), receipt.get("why"))
        self.assertEqual([[(f["path"], f.get("for")) for f in r["fetched"]] for r in receipt["rounds"]],
                         [[], [("m2/g/child/1.0/child-1.0.pom", None), ("m2/g/child/1.0/child-1.0.jar", None),
                               ("m2/g/parent/1/parent-1.pom", "the parent of g:child:1.0")],
                          [("m2/g/child/1.0/child-1.0-linux.jar", None)]])
        self.assertEqual(receipt["rounds"][1]["missingFiles"], ["g:child:1.0 child-1.0-linux.jar"])
        # The parent's own parent was asked for and is nowhere: that is left to the task, which did not need it.
        self.assertIn("/g/grand/1/grand-1.pom", Quiet.seen)
        self.assertEqual(readiness.parent_of(parent.decode()), ("g", "grand", "1"))
        self.assertIsNone(readiness.parent_of("<project><parent><groupId>g</groupId><artifactId>a</artifactId><version>${revision}</version></parent></project>"))

    def test_steps_that_are_independent_each_run_and_one_round_learns_what_both_pins_lack(self):
        for pin in ("fix", "parent"):
            self.publish(f"g/{pin}-only/1.0/{pin}-only-1.0.pom", b"<project><packaging>pom</packaging></project>\n")
        self.script('test -f "$view/m2/g/$1-only/1.0/$1-only-1.0.pom" || { echo "> Could not find g:$1-only:1.0."; exit 1; }\n'
                    'echo built > "$ITL_READINESS_OUT/$1.txt"\n')
        steps = [{"name": pin, "run": f"bash build.sh {pin}"} for pin in ("fix", "parent")]
        outputs = [{"path": "fix.txt"}, {"path": "parent.txt"}]
        one_by_one = self.resolve(self.operation(pinned=[], task={"steps": steps}, outputs=outputs))
        self.assertEqual([r["missing"] for r in one_by_one["rounds"]], [["g:fix-only:1.0"], ["g:parent-only:1.0"], []])
        together = self.resolve(self.operation(pinned=[], task={"steps": steps, "independent": True}, outputs=outputs), n=2)
        self.assertEqual((together["state"], [r["missing"] for r in together["rounds"]]), ("ready", [["g:fix-only:1.0", "g:parent-only:1.0"], []]))
        self.assertEqual([s["exitCode"] for s in together["offline"]["steps"]], [0, 0])

    def test_a_file_this_runner_fetched_and_verified_is_not_asked_of_its_source_again_by_another_operation(self):
        first = self.resolve()
        asked = list(Quiet.seen)
        self.assertEqual((first["fetch"]["files"], first["fetch"]["reused"]), (5, 0))
        other = self.operation(consumer="T02")
        other["describes"] = {**other["describes"], "module": "another module that needs the same inputs"}
        second = self.resolve(other, n=2)
        self.assertNotEqual(second["key"], first["key"])
        self.assertEqual((second["state"], second["fetch"]["files"], second["fetch"]["reused"], second["fetch"]["reusedBytes"]),
                         ("ready", 5, 5, first["fetch"]["bytes"]))
        self.assertEqual(Quiet.seen, asked)                              # nothing was asked of the repository
        self.assertTrue(all(f["reused"] and f["verifiedBy"] for r in second["rounds"] for f in r["fetched"]))
        # Each bundle has bytes of its own, and the checksum beside each file as before.
        mine, theirs = (self.store.bundle(r["key"]) / "m2/g/nested-tool/2.0/nested-tool-2.0.jar" for r in (first, second))
        self.assertEqual((mine.read_bytes(), mine.stat().st_ino != theirs.stat().st_ino), (theirs.read_bytes(), True))
        self.assertEqual(Path(str(theirs) + ".sha1").read_text().split()[0], hashlib.sha1(theirs.read_bytes()).hexdigest())
        # A pooled file that is no longer the bytes recorded for it is fetched again, not handed on.
        kept, _ = self.store.pooled(self.url + "g/nested-tool/2.0/nested-tool-2.0.jar")
        kept.write_text("something else\n")
        third = self.operation(consumer="T03")
        third["describes"] = {**third["describes"], "module": "a third"}
        third = self.resolve(third, n=3)
        self.assertEqual((third["state"], third["fetch"]["reused"]), ("ready", 4))
        self.assertEqual(Quiet.seen[len(asked):], ["/g/nested-tool/2.0/nested-tool-2.0.jar", "/g/nested-tool/2.0/nested-tool-2.0.jar.sha1"])
        # A source the runner no longer authorises is not served from the pool either.
        fourth = self.operation(consumer="T04")
        fourth["describes"] = {**fourth["describes"], "module": "a fourth"}
        with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_RULE": json.dumps({"gap": 0, "local": []}),      # this repository as one outside
                                                   "ITL_FETCH_QUEUE": str(self.dir / "fetch-queue.lock")}):
            self.assertEqual(self.resolve(fourth, allow=[], n=4)["outcome"], "unauthorized-source")

    def test_what_nothing_vouches_for_is_never_published_and_a_line_read_as_a_module_no_source_has_does_not_end_the_rounds(self):
        # A parent POM with no checksum beside it: fetched to be read, never verified, so not kept, laid or published.
        self.publish("g/child/1.0/child-1.0.pom", b"<project><parent><groupId>g</groupId><artifactId>unvouched</artifactId><version>1</version></parent>"
                     b"<packaging>pom</packaging></project>\n")
        self.publish("g/unvouched/1/unvouched-1.pom", b"<project><packaging>pom</packaging></project>\n", checksum=False)
        self.script('test -f "$view/m2/g/child/1.0/child-1.0.pom" || { echo "> Could not find g:child:1.0."; echo "> Could not find g:garbled:jar:9."; exit 1; }\n'
                    'test ! -e "$view/m2/g/unvouched" || { echo "an unverified file was laid"; exit 4; }\n'
                    'echo built > "$ITL_READINESS_OUT/built.txt"\n')
        receipt = self.resolve(self.operation(pinned=[]))
        self.assertEqual((receipt["state"], [r["result"] for r in receipt["rounds"]]), ("ready", ["failed", "passed"]), receipt.get("why"))
        self.assertEqual(sorted(f["path"] for f in receipt["bundle"]["files"]), ["m2/g/child/1.0/child-1.0.pom", "m2/g/child/1.0/child-1.0.pom.sha1"])
        self.assertIn("g:garbled:9", receipt["rounds"][1]["absent"][0])       # said in the round, and the task did not need it
        # Asked for by name, the same file withholds readiness, with a name of its own.
        self.script('echo "> Could not find g:unvouched:1."; exit 1\n')
        named = self.resolve(dict(self.operation(pinned=[]), describes={"another": "operation"}), n=2)
        self.assertEqual((named["state"], named["stage"], named["outcome"]), ("failed", "fetch", "unverifiable"), named.get("why"))

    def test_at_the_level_tests_run_a_task_that_ran_through_and_shows_no_test_is_withheld(self):
        # R49 and R50 (VF-070, item 11): a job that passed 8 of 8 steps while its builds had stopped before any test.
        self.script('echo "BUILD SUCCESSFUL"; echo built > "$ITL_READINESS_OUT/built.txt"\n')
        receipt = self.resolve(self.operation(pinned=[], level="tests-run"))
        self.assertEqual((receipt["state"], receipt["stage"], receipt["outcome"]), ("failed", "level", "tests-not-shown"), receipt.get("why"))
        self.assertIn("0 test(s) executed, and the step promised at least 1", receipt["why"])
        self.assertFalse(self.store.bundle(receipt["key"]).exists())
        self.assertEqual(self.resolve(self.operation(pinned=[], level="builds"), n=2)["state"], "ready")     # as a build, it is one
        report = '<testsuite name="a.Tests"><testcase classname="a.Tests" name="one"/><testcase classname="a.Tests" name="two"/></testsuite>'
        self.script('mkdir -p "$ITL_READINESS_OUT/reports"\n'
                    f"echo '{report}' > \"$ITL_READINESS_OUT/reports/TEST-a.xml\"\n"
                    'echo built > "$ITL_READINESS_OUT/built.txt"\n')
        shown = self.resolve(self.operation(pinned=[], level="tests-run", task={"steps": [{"name": "test", "run": "bash build.sh"}],
                                                                                 "tests": {"reports": ["reports/*.xml"], "min": 2}}), n=3)
        self.assertEqual((shown["state"], shown["offline"]["evidence"]["executed"], shown["offline"]["evidence"]["suites"]), ("ready", 2, ["a.Tests"]), shown.get("why"))


    def test_allowed_parent_failures_do_not_satisfy_or_break_the_fix(self):
        self.script('mkdir -p "$ITL_READINESS_OUT/reports/$1"\n'
                    'failure=""; if [ "$1" = parent ]; then failure="<failure/>"; fi\n'
                    'echo "<testsuite><testcase name=\\"one\\">$failure</testcase></testsuite>" > "$ITL_READINESS_OUT/reports/$1/TEST-a.xml"\n')
        steps = [{"name":pin,"run":"bash build.sh "+pin} for pin in ("fix","parent")]
        def ask(pattern, n):
            operation = self.operation(pinned=[], level="tests-run", outputs=[], task={"steps":steps, "tests":{"reports":[pattern]}})
            return self.resolve(operation, n=n)
        ready = ask("reports/fix/**/TEST-*.xml", 1)
        self.assertEqual(ready["state"], "ready", ready.get("why"))
        self.assertEqual(ready["offline"]["evidence"]["executed"], 1)
        self.assertEqual(ask("reports/**/TEST-*.xml", 2)["outcome"], "tests-not-as-declared")


class BuildDiagnostics(unittest.TestCase):
    def test_step_outcomes_have_specific_first_blockers(self):
        for code, message, kind in ((137,"","out-of-memory"),(124,"","timeout"),
                (1,"[ERROR] Failed to execute goal org.apache.maven.plugins:maven-toolchains-plugin:3.2.0:toolchain","toolchain-missing"),
                *((1, "case_task: " + k + " on fix", k) for k in ("zero-tests","missing-jar","zero-changed-classes","missing-classpath"))):
            failure = readiness.consumer_failure({"exitCode":code,"name":"fix"},message)
            self.assertEqual(failure.outcome,kind)

    def test_bsd_checksums_strict_cdn_redirects_and_maven_misses(self):
        import urllib.request
        sha = "ab"*32
        self.assertEqual(readiness.checksum(f"SHA256 (x.jar) = {sha}", "sha256"),sha)
        self.assertEqual(readiness.checksum(f"SHA-256(x.jar)= {sha.upper()}", "sha256"),sha)
        self.assertIsNone(readiness.checksum(f"SHA1 (x.jar) = {sha}", "sha256"))
        self.assertIn("<requestTimeout>1800000",readiness.MAVEN_SETTINGS)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            m2 = root / ".m2/repository/g/a/1"
            m2.mkdir(parents=True)
            for name in ("a.jar", "a.jar.lastUpdated", "resolver-status.properties"):
                (m2/name).touch()
            self.assertEqual(readiness.forget_misses(root)[0]["tool"],"maven")
            self.assertEqual([p.name for p in m2.iterdir()],["a.jar"])
        hops = readiness._EveryHop(["https://github.com/adoptium/"],mode="refuse")
        req = urllib.request.Request("https://github.com/adoptium/releases/x")
        target = "https://release-assets.githubusercontent.com/test"
        self.assertEqual(hops.redirect_request(req,None,302,"Found",{},target).full_url,target)
        self.assertRaises(readiness.Withheld,hops.redirect_request,req,None,302,"Found",{},"https://unlisted.example.invalid/x")


    def test_transfer_ten_failed_steps_report_the_tool_error_and_preserve_fetch_withholds(self):
        rows = json.loads((Path(__file__).parent / "fixtures/transfer-10-setup.json").read_bytes())
        expected = [("toolchain-missing", "JDK 26"), ("maven-model", "duplicate declaration"),
                    ("maven-extension", "NullInjectedIntoNonNullable"), ("absent", "")]
        for row, (outcome, detail) in zip(rows, expected, strict=True):
            receipt = next((Path(__file__).resolve().parents[1] / "verification/results/2026/12/07" / row["job"]).glob("outputs/verification/readiness/receipts/*.json"))
            old = json.loads(receipt.read_bytes())
            self.assertEqual(old["key"], row["operation"])
            if old["stage"] == "fetch":
                self.assertEqual(old["outcome"], outcome)
                continue
            text = "\n".join([*row["diagnostic"], '{"mode":"build-only","why":"ran-nothing"}'])
            failure = readiness.consumer_failure({"name": row["step"], "exitCode": 1}, text)
            self.assertEqual(failure.outcome, outcome)
            self.assertIn(detail, failure.why)
            self.assertNotIn("ran-nothing", failure.why)
        mismatch = readiness.consumer_failure({"name": "fix", "exitCode": 1},
                                              "Apache Maven 3.8.5\n[ERROR] This plugin requires Maven version 3.9.16")
        self.assertEqual(mismatch.outcome, "build-tool-version")
        self.assertIn("requires Maven version 3.9.16 (running Maven 3.8.5)", mismatch.why)
        for text, outcome in [("[ERROR] Detected Maven Version: 3.10.0 is not in the allowed range [3.9.16]", "build-tool-version"),
                              ("javac: error: release version 26 not supported", "unsupported-release"),
                              ("* What went wrong:\nAn ordinary Gradle failure", "gradle-build"),
                              # The step names the failed test and its cause, which the build tool's own words do not (VF-140).
                              ("* What went wrong:\nThere were failing tests\ncase_task: tests-failed fix 1 of 18 test(s): g.ATest.a: java.io.IOException: gone", "tests-failed"),
                              ("[ERROR] There are test failures.\ncase_task: needs-network fix 1 test(s) that the landing changed", "needs-network")]:
            self.assertEqual(readiness.consumer_failure({"name": "fix", "exitCode": 1}, text).outcome, outcome)

    def test_build_errors_are_named_and_public_failed_receipt_preserves_why(self):
        import replay_storage
        # A build that failed: case_task returns before any line of its own (test_case_task), so the build's error is named.
        log = "\n".join([
            "[ERROR]",
            "[ERROR] -------------------------------------------------------------",
            "[ERROR] COMPILATION ERROR :",
            "[ERROR] Running NullAway in JSpecify mode requires either JDK 22+ or passing the flag -XDaddTypeAnnotationsToSymbol=true",
        ])
        failure = readiness.consumer_failure({"name": "fix", "exitCode": 1}, log)
        self.assertEqual(failure.outcome, "maven-build")
        self.assertIn("Running NullAway in JSpecify mode requires either JDK 22+", failure.why)
        gradle_log = "* What went wrong:\nExecution failed for task ':core:compileJava'.\n> Compilation failed\n* Try:\nRun with --info"
        gradle_fail = readiness.consumer_failure({"name": "fix", "exitCode": 1}, gradle_log)
        self.assertEqual(gradle_fail.outcome, "gradle-build")
        self.assertIn("Compilation failed", gradle_fail.why)
        self.assertNotIn("--info", gradle_fail.why)
        home = str(Path.home())
        failed = {"state": "failed", "why": f"missing {home}/repo/a.pom from https://example.invalid/x?sig=secret\nnext line"}
        ordinary = replay_storage.public_why(failed, "ordinary")
        self.assertIn("~/repo/a.pom", ordinary)
        self.assertNotIn(home, ordinary)
        self.assertNotIn("sig=secret", ordinary)
        self.assertNotIn("\n", ordinary)
        self.assertEqual(replay_storage.public_why({"state": "ready", "why": "internal"}, "ordinary"),
                         "Producer detail is in the verified private readiness record.")
        self.assertEqual(replay_storage.public_why(failed, "case-private"),
                         "Producer detail is in the verified private readiness record.")

    def test_a_case_task_line_after_a_build_that_ran_through_is_the_cause(self):
        # A parent step whose tests may fail: Maven reports the failed tests at error level under
        # -Dmaven.test.failure.ignore and the build succeeds; then case_task finds no changed class. Its line is the cause.
        maven = "\n".join([
            "[ERROR] Tests run: 3, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 0.2 s <<< FAILURE! - in g.ATest",
            "[ERROR] Failures:",
            "[ERROR]   ATest.fixed:12 expected: <1> but was: <2>",
            "[INFO] BUILD SUCCESS",
            "case_task: zero-changed-classes parent matched no classes for ['g/A']",
        ])
        failure = readiness.consumer_failure({"name": "parent", "exitCode": 1}, maven)
        self.assertEqual(failure.outcome, "zero-changed-classes", failure.why)
        # Gradle ends such a build in failure for the tests alone, and its jars are there to be judged.
        gradle = "\n".join(["* What went wrong:", "Execution failed for task ':test'.", "> There were failing tests.",
                             "case_task: missing-jar parent produced no JAR for ['core']"])
        self.assertEqual(readiness.consumer_failure({"name": "parent", "exitCode": 1}, gradle).outcome, "missing-jar")

    def test_a_plugin_that_a_newer_java_compiled_names_the_jdk_the_build_has_to_run_on(self):
        said = ("[ERROR] Failed to execute goal x:compile on project jimfs: Execution default-compile failed: " + "a long way of saying it, " * 40
                + "com/google/errorprone/Plugin has been compiled by a more recent version of the Java Runtime (class file version 61.0), this version")
        failure = readiness.consumer_failure({"name": "fix", "exitCode": 1}, said)
        self.assertEqual(failure.outcome, "unsupported-release")
        self.assertIn("the build requires JDK 17+ to run on", failure.why)
        rule = "[ERROR] Rule 0: RequireJavaVersion failed with message:\n[ERROR] Detected JDK version 11 is not in the allowed range [17,18)."
        failure = readiness.consumer_failure({"name": "fix", "exitCode": 1}, rule)
        self.assertEqual(failure.outcome, "maven-enforcer")
        self.assertIn("allowed range [17,18)", failure.why)

    def test_a_reopened_door_retries_only_unexpected_exits(self):
        steps = [{"name": "fix"}, {"name": "parent", "expectExit": 1}, {"name": "control", "expectExit": [1, 2]}]
        ran = [dict(step, exitCode=code) for step, code in zip(steps, (0, 1, 0))]
        self.assertEqual(readiness.retry_steps(steps, ran), [steps[2]])
        ran[0]["exitCode"], ran[2]["exitCode"] = 1, 2
        self.assertEqual(readiness.retry_steps(steps, ran), [steps[0]])
        self.assertIsNone(readiness.retry_steps(steps, ran[:2]))

    def test_a_fetch_run_that_ran_out_of_time_goes_on_to_the_offline_round(self):
        # The fetch run's clock counts what its door waited for (a download slot, a host's turn): an offline round with
        # the same limit says whether the task itself is too slow. A deterministic failure still ends the resolution.
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "consumer-fetch.log"
            log.write_text("--- fix\nDownloading https://repo.example.invalid/g/a/1/a-1.jar\n")
            record = {"exitedZero": False, "door": {"refused": [], "unverifiable": 0},
                      "steps": [{"name": "fix", "run": "build", "exitCode": 124, "logStart": 6, "logEnd": log.stat().st_size}], "log": str(log)}
            self.assertIsNone(readiness.fetch_run_failure(record))
            record["steps"][0]["exitCode"] = 137
            self.assertEqual(readiness.fetch_run_failure(record).outcome, "out-of-memory")


class WhatIsWithheld(NestedBuild):
    def withheld(self, receipt, stage, outcome):
        self.assertEqual((receipt["state"], receipt["stage"], receipt["outcome"]), ("failed", stage, outcome), receipt.get("why"))
        self.assertFalse(self.store.bundle(receipt["key"]).exists())        # nothing was published
        said = self.store.check(receipt["key"])
        self.assertEqual(said["state"], "failed")
        self.assertIn(f"withheld at the {stage} stage ({outcome})", said["why"])

    def test_a_module_no_authorised_source_has_is_absent_and_names_the_stage(self):
        shutil.rmtree(self.repository / "g/stage-one")
        receipt = self.resolve()
        self.withheld(receipt, "fetch", "absent")
        self.assertIn("g:stage-one:1.0", receipt["why"])
        self.assertEqual([r["result"] for r in receipt["rounds"]], ["failed", None])      # it stopped fetching for round 2

    def test_a_tool_distribution_with_another_digest_is_refused_and_nothing_of_it_is_kept_for_use(self):
        operation = self.operation()
        operation["pinned"][0]["sha256"] = "0" * 64
        receipt = self.resolve(operation)
        self.withheld(receipt, "fetch", "digest-mismatch")
        self.assertEqual(receipt["offline"], None)                                        # the consumer never ran on it

    def test_a_repository_that_does_not_answer_on_a_cold_cache_is_unavailable_not_absent(self):
        operation = self.operation()
        operation["repositories"] = ["http://127.0.0.1:9/"]       # the discard port: nothing listens
        receipt = self.resolve(operation, allow=[self.url, "http://127.0.0.1:9/"])
        self.withheld(receipt, "fetch", "repository-unavailable")

    def test_a_tool_the_operation_says_it_reads_and_the_runner_lacks_withholds_at_the_base(self):
        receipt = self.resolve(self.operation(reads=[str(self.dir / "toolchain"), "/no/such/jdk"]))
        self.withheld(receipt, "base", "absent")
        self.assertIn("/no/such/jdk", receipt["why"])
        self.assertIn("each begins with / or ~/", " ".join(readiness.problems(self.operation(reads=["relative/jdk"]))))

    def test_what_the_task_reads_is_not_what_the_operation_names_by_its_digest_and_no_round_runs_on_it(self):
        tools = self.dir / "toolchain"
        named = readiness.read_digest(tools)[0]
        (tools / "added-since").write_text("not there when the digest was taken\n")
        receipt = self.resolve(self.operation(reads=[{"path": str(tools), "sha256": named}]))
        self.withheld(receipt, "base", "digest-mismatch")
        self.assertIn(f"the operation names {named}", receipt["why"])
        self.assertEqual((receipt["rounds"], Quiet.seen), ([], []))        # the task did not run on it, and nothing was fetched for it

    def test_a_source_the_runner_does_not_authorise_is_not_asked(self):
        # The loopback repository stands for one outside the machine here: one on the machine needs no permission (below).
        as_outside = {"ITL_FETCH_RULE": json.dumps({"gap": 0, "local": []}), "ITL_FETCH_QUEUE": str(self.dir / "fetch-queue.lock")}
        with unittest.mock.patch.dict(os.environ, as_outside):
            receipt = self.resolve(allow=["https://repo.example.invalid/"])
        self.withheld(receipt, "fetch", "unauthorized-source")
        self.assertEqual(Quiet.seen, [])
        self.assertEqual(receipt["asked"], self.url + "dist/tool-3.tar.gz")      # as data, for whoever decides whether to allow it

    def test_a_mirror_on_this_machine_needs_no_permission_and_does_not_lead_outside(self):
        # No source is allowed at all, and the repository is on this machine's loopback: resolved, with nothing asked of outside.
        receipt = self.resolve(allow=[])
        self.assertEqual((receipt["state"], receipt["fetch"]["files"], receipt["fetch"]["outside"]["files"]), ("ready", 5, 0), receipt.get("why"))
        asks = {"base": {"path": str(self.base)}, "repositories": ["file:///srv/mirror/", self.url, "https://repo.example.org/maven2/"]}
        self.assertEqual(readiness.not_allowed(asks, [], mode="refuse"), [{"url": "https://repo.example.org/maven2/", "for": "a repository"}])
        self.assertEqual(readiness.not_allowed(asks, [], mode="warn"), [])
        # A mirror here that sends the fetcher on to a host outside the machine is not followed there, allowed or not:
        # a source outside is asked by its own address, where the request takes its turn and is counted.
        class SendsOn(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", "https://repo.example.invalid/maven2" + self.path)
                self.end_headers()

            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SendsOn)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for allow in ([], ["https://repo.example.invalid/"]):
            with self.assertRaises(readiness.Withheld) as refused:
                readiness.download(f"http://127.0.0.1:{server.server_address[1]}/g/a/1/a-1.pom", self.dir / "sent-on.pom", allow)
            self.assertEqual((refused.exception.outcome, refused.exception.asked), ("unauthorized-source", None))
            self.assertIn("sends on to https://repo.example.invalid/maven2/g/a/1/a-1.pom, outside it", refused.exception.why)
            self.assertEqual(sorted(p.name for p in self.dir.iterdir() if "sent-on" in p.name), [])      # no file, and no part of one
        # A mirror here may send on to another address of this machine, and the caller can learn where the answer
        # came from: a publisher's "latest release" names the release by where it sends the request on.
        class Moves(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/releases/latest":
                    self.send_response(302)
                    self.send_header("Location", "/releases/tag/jdk-9.0.1%2B5")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.send_header("Content-Length", "4")
                    self.end_headers()
                    self.wfile.write(b"page")

            def log_message(self, *args):
                pass
        moves = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Moves)
        threading.Thread(target=moves.serve_forever, daemon=True).start()
        self.addCleanup(moves.server_close)
        self.addCleanup(moves.shutdown)
        ends = []
        readiness.download(f"http://127.0.0.1:{moves.server_address[1]}/releases/latest", self.dir / "latest.page", [], ends=ends)
        self.assertEqual((ends, (self.dir / "latest.page").read_bytes()), ([f"http://127.0.0.1:{moves.server_address[1]}/releases/tag/jdk-9.0.1%2B5"], b"page"))
        # And the other way: an address outside that redirects into this machine is not followed there.
        with self.assertRaises(readiness.Withheld):
            readiness.authorise("http://127.0.0.1:8081/internal", ["https://repo.example.org/"], local_ok=False)

    def test_a_consumer_that_fails_and_names_nothing_or_asks_again_for_what_it_was_given_ends_the_rounds(self):
        (self.cwd / "build.sh").write_text("echo 'something else went wrong'; exit 5\n")
        receipt = self.resolve()
        self.withheld(receipt, "consumer", "undiagnosed")
        self.assertIn("something else went wrong", receipt["why"])
        (self.cwd / "build.sh").write_text("echo 'Could not find g:stage-one:1.0.'; exit 1\n")   # whatever it is given
        receipt = self.resolve(dict(self.operation(), describes={"another": "operation"}), n=2)
        self.withheld(receipt, "consumer", "no-progress")
        self.assertIn("g:stage-one:1.0. The files are under m2/ in Maven's layout, and what asks now does not read them there: "
                      "Could not find g:stage-one:1.0.", receipt["why"])

    def test_an_output_that_is_not_what_was_declared_withholds_readiness_though_the_task_ran(self):
        operation = self.operation()
        operation["outputs"] = [{"path": "built.txt", "sha256": "0" * 64}, "never-written.txt"]
        receipt = self.resolve(operation)
        self.withheld(receipt, "outputs", "output-mismatch")
        self.assertIn("never-written.txt was not written", receipt["why"])


class AnOperation(unittest.TestCase):
    def test_what_is_wrong_with_one_is_said(self):
        said = readiness.problems({"schema": "itl-readiness-operation/v1", "level": "ready", "pinned": [{"path": "x"}], "consumer": "T01"})
        self.assertEqual(len(said), 5)
        self.assertIn("level 'ready' is not one of configures, resolves, builds, tests-run, readable", said)

    def test_a_view_lays_files_over_a_base_and_leaves_paths_out_without_touching_it(self):
        with tempfile.TemporaryDirectory() as d:
            base, extra, dest = Path(d) / "base", Path(d) / "extra", Path(d) / "view"
            for rel in ("m2/a/a.pom", "m2/b/b.pom", "big/cache/blob", "downloads/old.tar"):
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                (base / rel).write_text(rel)
            extra.mkdir()
            (extra / "new.pom").write_text("new")
            links = lambda view: sorted(p.relative_to(view).as_posix() for p in view.rglob("*") if p.is_symlink())
            readiness.overlay(base, ["m2/b", "downloads/old.tar", "scratch/"], {"m2/c/c.pom": extra / "new.pom"}, dest)
            # A folder on the way to something laid over or left out is made; everything else is one link.
            self.assertEqual(links(dest), ["big", "m2/a", "m2/c/c.pom"])
            self.assertEqual(((dest / "m2/c/c.pom").read_text(), (dest / "m2/a/a.pom").read_text(), (dest / "big/cache/blob").read_text()),
                             ("new", "m2/a/a.pom", "big/cache/blob"))
            self.assertFalse((dest / "m2/b").exists() or (dest / "downloads/old.tar").exists())
            self.assertEqual(list((dest / "scratch").iterdir()), [])     # left out, with an empty folder of the view's own
            self.assertTrue((base / "m2/b/b.pom").exists())              # the base is as it was
            # A folder a tool walks is laid file by file: a walk does not follow a linked folder.
            walked = Path(d) / "walked"
            readiness.overlay(base, ["m2/b"], {"m2/c/c.pom": extra / "new.pom"}, walked, walk=["m2"])
            self.assertEqual(links(walked), ["big", "downloads", "m2/a/a.pom", "m2/c/c.pom"])

    def test_an_earlier_state_of_a_base_is_what_was_written_by_a_time(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "base"
            early, late = 1_700_000_000, 1_700_009_000
            for rel, when in (("cache/files/g/first/1/aa/first-1.pom", early), ("cache/files/g/first/1/bb/first-1.jar", late),
                              ("cache/files/g/second/2/cc/second-2.pom", late), ("cache/files/h/third/3/dd/third-3.pom", late),
                              ("cache/records/g/first/1/descriptor.bin", early), ("cache/index.bin", late), ("other/new.txt", late)):
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                (base / rel).write_text(rel)
                os.utime(base / rel, (when, when))
            operation = {"base": {"path": str(base), "without": ["tmp/"], "asOf": {"time": "2023-11-14T23:00:00+00:00", "by": "mtime", "under": ["cache/files", "cache/records", "cache/none"]}}}
            # A folder written whole after the time is left out as one path; beside an older file, only the newer one.
            self.assertEqual(readiness.left_out(operation), ["tmp/", "cache/files/g/first/1/bb", "cache/files/g/second", "cache/files/h"])
            view = readiness.overlay(base, readiness.left_out(operation), {}, Path(d) / "view")
            self.assertEqual(sorted((Path(folder) / name).relative_to(view).as_posix() for folder, _, names in os.walk(view, followlinks=True) for name in names),
                             ["cache/files/g/first/1/aa/first-1.pom", "cache/index.bin", "cache/records/g/first/1/descriptor.bin", "other/new.txt"])
            # Everything under a folder written after the time: the folder stays, empty.
            later = {"base": {"path": str(base), "asOf": {"time": "2023-11-14T20:00:00Z", "by": "mtime", "under": ["cache/files"]}}}
            self.assertEqual(readiness.left_out(later), ["cache/files/g", "cache/files/h"])
            # By default a file's time is the later of its content's and its entry's: Maven gives a downloaded file its
            # repository's last-modified time, years back, and these files, set back just now, count as written now.
            by_entry = {"base": {"path": str(base), "asOf": {"time": "2023-11-14T23:00:00Z", "under": ["cache/files", "cache/records"]}}}
            self.assertEqual(readiness.left_out(by_entry), ["cache/files/g", "cache/files/h", "cache/records/g"])
            # A receipt remembers what its base was laid without, and a view laid later is compared with it.
            receipt = {"operation": operation, "base": {"asOf": {"time": "t", "leftOut": 3, "digest": readiness.laid_without(operation)["digest"]}}}
            self.assertIsNone(readiness.drift(receipt))
            os.utime(base / "cache/files/g/first/1/aa/first-1.pom", (late, late))
            self.assertIn("leaves out 2 path(s) now and left out 3 when it was resolved", readiness.drift(receipt))
        said = readiness.problems({"schema": "itl-readiness-operation/v1", "level": "builds", "describes": {"x": 1}, "task": {"steps": [{"run": "true"}]},
                                   "base": {"path": "/base", "without": ["../outside/", "/etc"], "asOf": {"time": "2026-11-27 09:00", "under": ["cache"]}},
                                   "pinned": [{"path": "../../x", "url": "u", "sha256": "0"}]})
        self.assertEqual(len(said), 4, said)
        self.assertIn("a path is relative to the base and stays inside it: './m2//x'",
                      readiness.problems({"base": {"path": "/base", "without": ["./m2//x"]}}))
        # The same request, whatever the prose and the budget of rounds; another earlier state is another.
        asked = lambda **base: readiness.key({"describes": {"x": 1}, "rounds": base.pop("rounds", 5), "base": {"path": "/base", **base}})
        self.assertEqual(asked(why="as it was", rounds=5), asked(why="as it was, said better", rounds=14))
        self.assertNotEqual(asked(without=["a"]), asked(without=["b"]))
        self.assertIn("base.asOf needs a `time` with its zone (2026-11-27T09:00:00Z) and the folders `under` which it holds", said)
        self.assertIn("a path is relative to the base and stays inside it: '../outside/'", said)

    def test_a_read_with_a_digest_is_read_in_full_against_it_and_a_bare_path_is_only_declared(self):
        sha = lambda data: hashlib.sha256(data).hexdigest()         # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "repository"
            (folder / "g/a/1").mkdir(parents=True)
            (folder / "g/a/1/a-1.pom").write_bytes(b"<project/>")
            (folder / "g/a/1/a-1.jar").write_bytes(b"jar")
            os.symlink("a-1.jar", folder / "g/a/1/a-latest.jar")
            named, files, size = readiness.read_digest(folder)
            # As a bundle's digest is made: the files by their paths, each with its own digest; a link by where it points.
            self.assertEqual(named, sha(json.dumps([["g/a/1/a-1.jar", sha(b"jar")], ["g/a/1/a-1.pom", sha(b"<project/>")],
                                                    ["g/a/1/a-latest.jar", "link:a-1.jar"]]).encode()))
            self.assertEqual((files, size), (3, 13))
            pom = folder / "g/a/1/a-1.pom"
            operation = {"reads": [str(pom.parent), {"path": str(folder), "sha256": named}, {"path": str(pom), "sha256": sha(b"<project/>")}]}
            self.assertEqual(readiness.check_reads(operation),
                             [{"path": str(pom.parent), "verified": False},
                              {"path": str(folder), "verified": True, "sha256": named, "files": 3, "bytes": 13},
                              {"path": str(pom), "verified": True, "sha256": sha(b"<project/>"), "files": 1, "bytes": 10}])
            pom.write_bytes(b"<project>changed</project>")
            with self.assertRaises(readiness.Withheld) as refused:
                readiness.check_reads(operation)
            self.assertEqual((refused.exception.stage, refused.exception.outcome), ("base", "digest-mismatch"))
            self.assertIn(f"the operation names {named}", refused.exception.why)
        written = {"schema": "itl-readiness-operation/v1", "level": "builds", "describes": {"x": 1}, "task": {"steps": [{"run": "true"}]}, "base": {"path": "/base"}}
        self.assertEqual(readiness.problems({**written, "reads": ["/jdk", {"path": "~/inputs", "sha256": "0" * 64}]}), [])
        for wrong in ({"path": "/jdk", "sha256": "abc"}, {"path": "inputs", "sha256": "0" * 64}, {"path": "/jdk"}, {"path": "/jdk", "sha256": "0" * 64, "more": 1}):
            self.assertIn("with the digest it must have", " ".join(readiness.problems({**written, "reads": [wrong]})), wrong)

    def test_what_an_operation_asks_to_fetch_from_is_known_before_any_of_it_is_fetched(self):
        repo, other = "https://repo.example.org/maven2/", "https://other.example.org/releases/"
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "base"
            (base / "downloads").mkdir(parents=True)
            (base / "downloads/held.tar.gz").write_text("in the base")
            (base / "downloads/left-out.tar.gz").write_text("in the base, and left out of the view")
            operation = {"base": {"path": str(base), "without": ["downloads/left-out.tar.gz"]}, "repositories": [repo, other],
                         "pinned": [{"path": "downloads/held.tar.gz", "url": "https://dist.example.org/held.tar.gz", "sha256": "0"},
                                    {"path": "downloads/left-out.tar.gz", "url": "https://dist.example.org/a/left-out.tar.gz", "sha256": "0"},
                                    {"path": "downloads/absent.tar.gz", "url": repo + "x/absent.tar.gz", "sha256": "0"}]}
            # A pinned input the view will have is not fetched, so its source is not asked for.
            self.assertEqual([a["url"] for a in readiness.asks_of(operation)],
                             [repo, other, "https://dist.example.org/a/left-out.tar.gz", repo + "x/absent.tar.gz"])
            self.assertEqual(readiness.not_allowed(operation, [repo], mode="refuse"),
                             [{"url": other, "for": "a repository"},
                              {"url": "https://dist.example.org/a/left-out.tar.gz", "for": "the pinned input downloads/left-out.tar.gz"}])
            # A source is a folder: the host's root allows what is under it, and a file is allowed by the folder it is in.
            self.assertEqual(readiness.not_allowed(operation, ["https://repo.example.org/", other, "https://dist.example.org/a/"], mode="refuse"), [])
            self.assertEqual(len(readiness.not_allowed(operation, [], mode="refuse")), 4)
            # Under "warn" (the default) no https source holds a request back: each is fetched, warned and proposed.
            self.assertEqual(readiness.not_allowed(operation, []), [])
            # The operation's own word decides for it, under either rule; a source that is not https always waits.
            strict = {**operation, "fetch": {"unlisted": "refuse"}}
            self.assertEqual(len(readiness.not_allowed(strict, [])), 4)
            plain = {**operation, "repositories": ["http://plain.example.org/maven2/"], "pinned": []}
            self.assertEqual(readiness.not_allowed(plain, []), [{"url": "http://plain.example.org/maven2/", "for": "a repository"}])
        with self.assertRaises(readiness.Withheld) as refused:
            readiness.authorise("https://elsewhere.example.org/x.jar", [repo], mode="refuse")
        self.assertEqual((refused.exception.outcome, refused.exception.asked), ("unauthorized-source", "https://elsewhere.example.org/x.jar"))
        self.assertIn("is refuse", refused.exception.why)

    def test_a_file_nothing_vouches_for_is_set_aside_on_another_drive_than_the_store(self):
        """U18 of setup-three-builds-trial, 2026-12-24: the store was on the home drive and the job's work folder on another."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            store, work = root / "store", root / "work"
            (root / "repository").mkdir()
            (root / "repository/a.pom").write_bytes(b"the bytes")

            def within_a_drive(move):
                def moved(source, target, *args, **more):
                    if (work in Path(source).parents) != (work in Path(target).parents):
                        raise OSError(errno.EXDEV, "Invalid cross-device link", str(source), None, str(target))
                    return move(source, target, *args, **more)
                return moved
            with unittest.mock.patch.object(os, "rename", within_a_drive(os.rename)), \
                    unittest.mock.patch.object(os, "replace", within_a_drive(os.replace)), self.assertRaises(readiness.Withheld) as refused:
                readiness.fetch_file((root / "repository/a.pom").as_uri(), store / "staging", "m2/a.pom", [], aside=work / "unverified")
            self.assertEqual((refused.exception.outcome, refused.exception.kept.read_bytes()), ("unverifiable", b"the bytes"))
            self.assertEqual([p for p in store.rglob("*") if p.is_file()], [])

    def test_requests_to_outside_take_turns_in_one_queue_and_keep_their_distance_to_a_host(self):
        self.assertEqual([readiness.outside(u) for u in ("file:///srv/mirror/a.pom", "http://127.0.0.1:8081/a.pom", "https://repo.maven.apache.org/maven2/a.pom")],
                         [False, False, True])
        seen, gap = [], 0.15
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, {
                "ITL_FETCH_QUEUE": str(Path(d) / "queue.lock"), "ITL_FETCH_RULE": json.dumps({"gap": gap, "local": []})}):
            def ask(url):
                with readiness.turn(url):
                    entered = time.monotonic()
                    time.sleep(0.05)                 # the request itself
                    seen.append((entered, time.monotonic(), urlsplit(url).hostname))
            threads = [threading.Thread(target=ask, args=(url,)) for url in ("http://one.example/a", "http://one.example/b", "http://two.example/c", "http://one.example/d")]
            for t in threads:
                t.start()
            for t in threads:
                t.join(30)
        seen.sort()
        self.assertEqual(len(seen), 4)
        one = [row for row in seen if row[2] == "one.example"]
        self.assertTrue(all(later[0] - earlier[1] >= gap - 0.02 for earlier, later in zip(one, one[1:])), one)

        # Hold one host's only slot. Ask the kernel which turns can start without waiting
        # instead of giving a second thread half a second to finish and release its files.
        flock = readiness.fcntl.flock
        def try_lock(file, flags):
            return flock(file, flags | readiness.fcntl.LOCK_NB)

        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, {
                "ITL_FETCH_QUEUE": str(Path(d) / "queue"), "ITL_FETCH_RULE": json.dumps({"perHost": 1, "gap": 0, "local": []})}):
            with readiness.turn("https://a.invalid/x"), unittest.mock.patch.object(readiness.fcntl, "flock", try_lock):
                with self.assertRaises(BlockingIOError), readiness.turn("https://a.invalid/again"):
                    pass
                with readiness.turn("https://b.invalid/y"):
                    pass

        # A busy machine can only make the distances above longer. That a turn waits no longer than its own host needs,
        # and another host's not at all, is for a clock that only the waits themselves move.
        clock, starts = Clock(), []
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.object(readiness, "time", clock), \
                unittest.mock.patch.object(readiness.fcntl, "flock", try_lock), unittest.mock.patch.dict(os.environ, {
                "ITL_FETCH_QUEUE": str(Path(d) / "queue.lock"), "ITL_FETCH_RULE": json.dumps({"gap": gap, "local": []})}):
            for n in range(3):
                with readiness.turn(f"http://one.example/{n}"):
                    starts.append(clock.now)
                    with readiness.turn(f"http://other-{n}.example/"):
                        self.assertEqual(clock.now, starts[-1])
                    clock.sleep(0.05)                # the request itself
        for n, at in enumerate(starts):
            self.assertAlmostEqual(at - starts[0], n * (0.05 + gap), places=6)

    def test_every_request_to_outside_takes_its_turn_whichever_file_it_is_for(self):
        """The control the review of 2026-11-28 found vacuous: a test saw that the queue's file was there, and no
        more. Here three files are asked of one host, and each waits the rule's distance after the one before."""
        with tempfile.TemporaryDirectory() as d:
            root, gap = Path(d), 0.25
            (root / "repository").mkdir()
            for name in ("a.pom", "b.pom", "c.pom"):
                (root / "repository" / name).write_text(name)
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root / "repository")))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            url = f"http://127.0.0.1:{server.server_address[1]}/"
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_QUEUE": str(root / "queue.lock"), "ITL_FETCH_RULE": json.dumps({"gap": gap, "local": []})}):
                started = time.monotonic()
                for name in ("a.pom", "b.pom", "c.pom"):
                    readiness.download(url + name, root / "got" / name, [url])
                took = time.monotonic() - started
                last = json.loads((root / "queue.lock").read_text())["127.0.0.1"]
            self.assertGreaterEqual(took, 2 * gap - 0.02)
            self.assertLess(abs(time.time() - last), 5)      # when the host was last asked, for whoever asks it next
            # A mirror on the machine takes no turn: the same three files at once, and the queue is not touched.
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_QUEUE": str(root / "other.lock"), "ITL_FETCH_RULE": json.dumps({"gap": 5})}):
                started = time.monotonic()
                for name in ("a.pom", "b.pom", "c.pom"):
                    readiness.download(url + name, root / "again" / name, [])
            self.assertLess(time.monotonic() - started, 8)
            self.assertFalse((root / "other.lock").exists())

    def test_an_answer_the_client_has_no_name_for_is_a_repository_that_could_not_be_asked_and_leaves_no_part_of_a_file(self):
        """Review of 2026-11-28: an answer cut short, a status line that is none and an address with a space in it
        each ended the resolver with a traceback, and the first left a `.part` file where files are published from."""
        class Broken(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if "cut-short" in self.path:
                    self.send_response(200)
                    self.send_header("Content-Length", "1000")
                    self.end_headers()
                    self.wfile.write(b"ten bytes.")
                else:
                    self.wfile.write(b"this is no status line at all\r\n\r\n")
                self.wfile.flush()
                self.connection.shutdown(socket.SHUT_RDWR)

            def log_message(self, *args):
                pass
        with tempfile.TemporaryDirectory() as d:
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Broken)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            url = f"http://127.0.0.1:{server.server_address[1]}/"
            for name in ("cut-short.jar", "no-status.jar", "a name with a space.jar"):
                with self.assertRaises(readiness.Withheld) as refused:
                    readiness.download(url + name, Path(d) / "got" / "file.jar", [])
                self.assertEqual(refused.exception.outcome, "repository-unavailable", name)
                self.assertEqual(list((Path(d) / "got").iterdir()), [], name)

    def test_a_file_is_in_staging_only_once_its_repository_has_vouched_for_it(self):
        """Review of 2026-11-28: a download was moved into staging and checked afterwards, and an open door serves
        from staging. Here the repository looks, each time it is asked for a checksum, at what staging holds."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            staging, seen = root / "staging/k", []
            (root / "repository/g/a/1").mkdir(parents=True)
            for name, vouched in (("a-1.jar", b"the bytes"), ("b-1.jar", b"other bytes"), ("c-1.jar", None)):
                (root / "repository/g/a/1" / name).write_bytes(b"the bytes")
                if vouched:
                    (root / "repository/g/a/1" / (name + ".sha1")).write_text(hashlib.sha1(vouched).hexdigest() + "\n")

            class Looks(Quiet):
                def do_GET(self):
                    if self.path.endswith(".sha1"):
                        seen.append(sorted(p.relative_to(staging).as_posix() for p in staging.rglob("*") if p.is_file()))
                    super().do_GET()
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Looks, directory=str(root / "repository")))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            url = f"http://127.0.0.1:{server.server_address[1]}/g/a/1/"
            staging.mkdir(parents=True)
            got = readiness.fetch_file(url + "a-1.jar", staging, "m2/g/a/1/a-1.jar", [])
            self.assertEqual((got["bytes"], got["verifiedBy"]), (9, "the repository's sha1"))
            for name, outcome in (("b-1.jar", "digest-mismatch"), ("c-1.jar", "unverifiable")):
                with self.assertRaises(readiness.Withheld) as refused:
                    readiness.fetch_file(url + name, staging, f"m2/g/a/1/{name}", [], aside=root / "aside")
                self.assertEqual(refused.exception.outcome, outcome)
            # While each checksum was asked for, staging held the verified file and its checksum, and nothing else.
            self.assertEqual(seen, [[], ["m2/g/a/1/a-1.jar", "m2/g/a/1/a-1.jar.sha1"], ["m2/g/a/1/a-1.jar", "m2/g/a/1/a-1.jar.sha1"]])
            self.assertEqual(sorted(p.relative_to(staging).as_posix() for p in staging.rglob("*") if p.is_file()), ["m2/g/a/1/a-1.jar", "m2/g/a/1/a-1.jar.sha1"])
            self.assertEqual([p for p in readiness.incoming(staging).rglob("*") if p.is_file()], [])      # nothing waits there either
            self.assertEqual((root / "aside/m2/g/a/1/c-1.jar").read_bytes(), b"the bytes")      # for a door to hand to the tool that asked, and never staged
            # A pinned input the same: in staging only as the bytes the operation pins.
            pin = {"path": "downloads/a.jar", "url": url + "a-1.jar", "sha256": hashlib.sha256(b"other bytes").hexdigest()}
            with self.assertRaises(readiness.Withheld):
                readiness.fetch_pinned(pin, staging, [])
            self.assertFalse((staging / "downloads/a.jar").exists())
            self.assertEqual(readiness.fetch_pinned({**pin, "sha256": hashlib.sha256(b"the bytes").hexdigest()}, staging, [])["bytes"], 9)
            self.assertEqual((staging / "downloads/a.jar").read_bytes(), b"the bytes")

    def test_a_repository_that_says_not_now_is_asked_once_more_and_never_a_third_time(self):
        asked = []

        class NotNow(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                asked.append(self.path)
                if self.path == "/busy.pom" or asked.count(self.path) == 1:      # busy.pom: always; the others: the first time
                    self.send_response(429 if self.path != "/later.jar" else 503)
                    self.send_header("Retry-After", "0")
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Length", "5")
                self.end_headers()
                self.wfile.write(b"bytes")

            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), NotNow)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual((readiness.download(url + "once.pom", Path(d) / "once.pom", [url]), asked), (5, ["/once.pom", "/once.pom"]))
            self.assertEqual(readiness.download(url + "later.jar", Path(d) / "later.jar", [url]), 5)
            with self.assertRaises(readiness.Withheld) as refused:
                readiness.download(url + "busy.pom", Path(d) / "busy.pom", [url])
            self.assertEqual((refused.exception.outcome, asked.count("/busy.pom")), ("repository-unavailable", 2))
            self.assertIn("HTTP 429, twice", refused.exception.why)
            self.assertFalse((Path(d) / "busy.pom").exists())

    def test_a_source_is_allowed_by_its_parts_and_a_line_that_names_no_module_is_not_one(self):
        allow = ["https://repo.example.org/maven2"]
        # A folder of this machine and its loopback are no one else's to allow: the list is about what is asked of others.
        for url in ("https://repo.example.org/maven2/g/a/1/a-1.pom", "file:///mirror/g/a/1/a-1.pom", "http://127.0.0.1:8081/g/a/1/a-1.pom"):
            readiness.authorise(url, allow)
        # Outside the folder, and https: refused under "refuse", and under "warn" (the default) fetched and noted.
        unlisted = ("https://repo.example.org.evil.example/maven2/g/a-1.pom", "https://repo.example.org/maven2-other/a.pom",
                    "https://repo.example.org:8443/maven2/a.pom")
        for url in unlisted:
            with self.assertRaises(readiness.Withheld, msg=url):
                readiness.authorise(url, allow, mode="refuse")
            self.assertEqual(readiness.authorise(url, allow, mode="warn"), "unlisted", url)
        # What no mode allows: a user part, a source outside the list that is not https, and a path that leads out.
        for url in ("https://repo.example.org@evil.example/maven2/a.pom", "https://repo.example.org/maven2/../secret", "http://repo.example.org/maven2/a.pom",
                    # A path that leads out however it is written: as a server reads it, and as one that decodes twice would.
                    "https://repo.example.org/maven2/%2e%2e/secret", "https://repo.example.org/maven2/%2E%2E/secret",
                    "https://repo.example.org/maven2/%252e%252e/secret", "https://repo.example.org/maven2/g%5C..%5Csecret",
                    # And in a folder of this machine too, which needs no permission: a file's path is built from what a tool asked for.
                    "file:///mirror/g/../../etc/passwd", "file:///mirror/g/%2e%2e/secret", "http://127.0.0.1:8081/g/../admin"):
            for mode in ("warn", "refuse"):
                with self.assertRaises(readiness.Withheld, msg=(url, mode)):
                    readiness.authorise(url, allow, mode=mode)
        readiness.authorise("https://repo.example.org/maven2/jdk-17.0.9%2B9/a.tar.gz", allow)      # an encoded `+` is a name, and stays one
        log = """> Could not find g:a:.
[ERROR] Failure to find org.x:lib:jar:tests:1.0 in https://repo.example.org/maven2 was cached in the local repository
[ERROR] Could not find artifact org.x:dist:tar.gz:bin:2.0 in central
> Plugin [id: 'com.example.conventions', version: '1.4'] was not found in any of the following sources:"""
        self.assertEqual(readiness.missing_coordinates(log), [("com.example.conventions", "com.example.conventions.gradle.plugin", "1.4"),
                                                              ("org.x", "dist", "2.0"), ("org.x", "lib", "1.0")])
        self.assertEqual(readiness.missing_files(log), [("org.x", "dist", "2.0", "dist-2.0-bin.tar.gz"), ("org.x", "lib", "1.0", "lib-1.0-tests.jar")])

    def test_a_file_of_a_module_that_a_tool_names_is_read_with_its_module(self):
        log = """   > Could not find netty-transport-native-epoll-4.2.9.Final-linux-x86_64.jar (io.netty:netty-transport-native-epoll:4.2.9.Final).
     Searched in the following locations:
         file:/view/itl-readiness-fetched/io/netty/netty-transport-native-epoll/4.2.9.Final/netty-transport-native-epoll-4.2.9.Final-linux-x86_64.jar
   > Could not download spring-core-7.0.0-SNAPSHOT-test-fixtures.jar (org.springframework:spring-core:7.0.0-SNAPSHOT): No cached version available for offline mode
> Could not find g:stage-one:1.0."""
        self.assertEqual(readiness.missing_files(log),
                         [("io.netty", "netty-transport-native-epoll", "4.2.9.Final", "netty-transport-native-epoll-4.2.9.Final-linux-x86_64.jar"),
                          ("org.springframework", "spring-core", "7.0.0-SNAPSHOT", "spring-core-7.0.0-SNAPSHOT-test-fixtures.jar")])

    def test_what_a_build_tool_says_it_lacks_is_read_as_coordinates(self):
        log = """> Could not find g:stage-one:1.0.
> Could not download activemq-bom-6.1.8.pom (org.apache.activemq:activemq-bom:6.1.8): No cached version available for offline mode
[ERROR] Could not find artifact g:nested-tool:jar:2.0 in central (https://repo.example.invalid)
   > Could not find plexus-utils-3.6.0.jar (org.codehaus.plexus:plexus-utils:3.6.0).
   > No cached version of com.example:lib:3.1 available for offline mode.
Cannot access central in offline mode and the artifact org.x:y:pom:4 has not been downloaded from it before."""
        self.assertEqual(readiness.missing_coordinates(log),
                         [("com.example", "lib", "3.1"), ("g", "nested-tool", "2.0"), ("g", "stage-one", "1.0"),
                          ("org.apache.activemq", "activemq-bom", "6.1.8"), ("org.codehaus.plexus", "plexus-utils", "3.6.0"),
                          ("org.x", "y", "4")])


class TheJudgmentRule(unittest.TestCase):
    """A source outside the list (the user, 2026-11-29): under "warn" an https one is fetched, noted for its receipt
    and proposed; under "refuse" it is withheld; and what no mode allows stays refused."""

    def setUp(self):
        # Put back afterwards. Cleared alone, it broke whichever test followed a redirect next.
        self.enterContext(unittest.mock.patch.dict(readiness.NOTICED, {"unlisted": {}, "redirects": [], "mode": "warn"}, clear=True))

    def test_an_unlisted_request_is_noted_by_the_folder_that_would_allow_it(self):
        allow = ["https://repo.maven.apache.org/maven2/"]
        for _ in range(2):
            self.assertEqual(readiness.authorise("https://maven.aliyun.com/repository/public/g/a/1/a-1.pom", allow, note=True), "unlisted")
        self.assertEqual(readiness.authorise("https://repo.maven.apache.org/maven2/g/a/1/a-1.pom", allow, note=True), "listed")
        self.assertEqual(readiness.authorise("https://github.com/someone/thing.git", allow), "unlisted")      # a question: not noted
        self.assertEqual(readiness.NOTICED["unlisted"], {"https://maven.aliyun.com/repository/": {
            "folder": "https://maven.aliyun.com/repository/", "first": "https://maven.aliyun.com/repository/public/g/a/1/a-1.pom", "requests": 2}})
        self.assertEqual(readiness.folder_of("https://github.com/spring-projects/spring-boot.git"), "https://github.com/spring-projects/")
        self.assertIn("sources allow FOLDER", readiness.unlisted_warning(list(readiness.NOTICED["unlisted"].values())))
        # The rule's own mode comes from the runner, and a word it does not know is not taken.
        for said, mode in (({"unlisted": "refuse"}, "refuse"), ({"unlisted": "sometimes"}, "warn"), ({}, "warn")):
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_RULE": json.dumps(said)}):
                self.assertEqual(readiness.fetch_rule()["unlisted"], mode)
        operation = {"schema": readiness.OPERATION, "describes": {"x": 1}, "level": "builds", "base": {"path": "/base"}, "task": {"steps": [{"run": "true"}]}}
        self.assertEqual(readiness.problems({**operation, "fetch": {"unlisted": "refuse"}}), [])
        self.assertIn("`fetch.unlisted`", " ".join(readiness.problems({**operation, "fetch": {"unlisted": "maybe"}})))
        self.assertEqual(readiness.unlisted_mode({**operation, "fetch": {"unlisted": "refuse"}}), "refuse")

    def test_a_listed_source_may_send_a_request_on_to_its_storage_and_never_into_this_machine(self):
        import urllib.request
        asked = urllib.request.Request("https://repo.spring.io/milestone/org/x/1/x-1.jar")
        listed = ["https://repo.spring.io/"]
        storage = "https://bucket.s3.amazonaws.com/milestone/org/x/1/x-1.jar?X-Amz-Signature=secret"
        sent = readiness._EveryHop(listed, mode="warn").redirect_request(asked, None, 302, "Found", {}, storage)
        self.assertEqual(sent.full_url, storage)
        self.assertEqual(readiness.NOTICED["redirects"], [{"from": "https://repo.spring.io/milestone/org/x/1/x-1.jar",
                                                           "to": "https://bucket.s3.amazonaws.com/milestone/org/x/1/x-1.jar?…", "code": 302}])
        self.assertEqual(readiness.NOTICED["unlisted"], {}, "a hop the listed source chose is noted, not warned")
        with self.assertRaises(readiness.Withheld):          # under "refuse" a hop goes only where the list allows
            readiness._EveryHop(listed, mode="refuse").redirect_request(asked, None, 302, "Found", {}, storage)
        for into in ("http://127.0.0.1:8080/admin", "https://localhost/x", "file:///etc/passwd", "http://elsewhere.example.org/x.jar",
                     "https://10.0.0.5/x.jar", "https://169.254.169.254/latest/meta-data", "https://[fd00::1]/x", "https://api.localhost/x",
                     "https://bucket.s3.amazonaws.com/a/%2e%2e/b"):
            with self.assertRaises(readiness.Withheld, msg=into):
                readiness._EveryHop(listed, mode="warn").redirect_request(asked, None, 302, "Found", {}, into)
        mirror = urllib.request.Request("http://127.0.0.1:8081/g/a/1/a-1.pom")       # a mirror here never sends a request outside
        with self.assertRaises(readiness.Withheld):
            readiness._EveryHop([], from_local=True, mode="warn").redirect_request(mirror, None, 302, "Found", {}, storage)

    def test_no_url_the_fetcher_records_keeps_its_query(self):
        # VF-088: a storage host's presigned URL carries its credentials in the query, and refusals, receipts and logs are published.
        signed = "https://bucket.s3.example.invalid/m/x.jar?X-Amz-Credential=MADEUP%2F1&X-Amz-Signature=madeup0123456789#part"
        refused = readiness.Withheld("fetch", "unauthorized-source", f"https://repo.example.org/m/x.jar sends on to {signed}, which is not allowed", asked=signed)
        for text in (refused.why, str(refused), refused.asked):
            self.assertNotIn("MADEUP", text)
            self.assertNotIn("madeup0123", text)
        self.assertEqual(refused.asked, "https://bucket.s3.example.invalid/m/x.jar?…")
        self.assertIn("x.jar?…, which is not allowed", refused.why)
        self.assertEqual(readiness.shown("https://repo.example.org/m/x.jar"), "https://repo.example.org/m/x.jar")
        import urllib.request
        readiness._EveryHop(["https://repo.example.org/"], mode="warn").redirect_request(
            urllib.request.Request("https://repo.example.org/m/x.jar?a=1"), None, 302, "Found", {}, signed)
        self.assertEqual(readiness.NOTICED["redirects"][-1], {"from": "https://repo.example.org/m/x.jar?…", "to": "https://bucket.s3.example.invalid/m/x.jar?…", "code": 302})
        readiness.authorise(signed, [], note=True)
        self.assertEqual(readiness.NOTICED["unlisted"]["https://bucket.s3.example.invalid/m/"]["first"], "https://bucket.s3.example.invalid/m/x.jar?…")

    def test_a_receipt_written_before_the_fix_is_shown_without_its_query(self):
        # VF-088: an old receipt's reason holds a redirect's signed URL; what the scheduler and status print does not.
        old = {"state": "failed", "stage": "fetch", "outcome": "unauthorized-source",
               "why": "https://repo.example.org/m/x.jar sends on to https://b.s3.example.invalid/x.jar?" + "X-Amz-" + "Signature=" + "madeup" + "0123456789, refused"}
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.object(readiness.Store, "receipt", return_value=old):
            said = readiness.Store(Path(d)).check("k" * 64)["why"]
        self.assertNotIn("madeup0123", said)
        self.assertIn("x.jar?…, refused", said)

    def test_what_was_fetched_from_outside_the_list_is_proposed_until_a_person_allows_it(self):
        import pipeline
        with tempfile.TemporaryDirectory() as d:
            receipts = Path(d) / "receipts"
            receipts.mkdir()
            row = lambda folder, n: {"folder": folder, "first": folder + "g/a/1/a-1.pom", "requests": n}      # noqa: E731
            (receipts / "a.json").write_text(json.dumps({"key": "a" * 64, "at": "2026-11-29T10:00:00+00:00",
                                                         "fetch": {"unlisted": [row("https://maven.aliyun.com/repository/", 3)]}}))
            (receipts / "b.json").write_text(json.dumps({"key": "b" * 64, "at": "2026-11-29T11:00:00+00:00",
                                                         "fetch": {"unlisted": [row("https://maven.aliyun.com/repository/", 2),
                                                                                row("https://repo.example.org/", 1)]}}))
            (receipts / "broken.json").write_text("{")
            config = {"runner": {"fetch_allow": ["https://repo.example.org/"], "fetch_local": ["127.0.0.1"], "readiness_dir": d}}
            proposed = [r for r in pipeline.proposed_sources(config) if r["folder"].startswith("https://maven.aliyun.com/")]
            self.assertEqual(proposed, [{"folder": "https://maven.aliyun.com/repository/", "first": "https://maven.aliyun.com/repository/g/a/1/a-1.pom",
                                         "requests": 5, "resolutions": ["a" * 12, "b" * 12], "last": "2026-11-29T11:00:00+00:00"}])
            self.assertFalse(any(r["folder"] == "https://repo.example.org/" for r in pipeline.proposed_sources(config)), "allowed since: not proposed")


class NegativeCacheAndRoutingTest(unittest.TestCase):
    def test_repositories_for_path_skips_release_only_for_snapshots_and_snapshot_only_for_releases(self):
        repositories = [
            "file:///srv/mirror/",
            "https://repo.maven.apache.org/maven2/",
            "https://plugins.gradle.org/m2/",
            "https://repo.spring.io/milestone/",
            "https://repo.spring.io/snapshot/",
            "https://central.sonatype.com/repository/maven-snapshots/",
            "https://dl.google.com/dl/android/maven2/",
        ]
        # Snapshot artifacts and snapshot metadata never hit release-only repositories.
        for snap in (
            "org/springframework/spring-core/7.0.0-SNAPSHOT/spring-core-7.0.0-SNAPSHOT.pom",
            "org/springframework/spring-core/7.0.0-SNAPSHOT/spring-core-7.0.0-20261214.120000-3.jar",
            "org/springframework/spring-core/7.0.0-SNAPSHOT/maven-metadata.xml",
        ):
            self.assertEqual(
                readiness.repositories_for_path(snap, repositories),
                ["file:///srv/mirror/", "https://repo.spring.io/snapshot/", "https://central.sonatype.com/repository/maven-snapshots/"],
                snap,
            )
        # Immutable release/milestone artifacts skip snapshot-only repositories.
        for rel in (
            "org/springframework/spring-core/7.0.0-M1/spring-core-7.0.0-M1.pom",
            "org/junit/junit-bom/5.11.0/junit-bom-5.11.0.pom",
        ):
            self.assertEqual(
                readiness.repositories_for_path(rel, repositories),
                [
                    "file:///srv/mirror/",
                    "https://repo.maven.apache.org/maven2/",
                    "https://plugins.gradle.org/m2/",
                    "https://repo.spring.io/milestone/",
                    "https://dl.google.com/dl/android/maven2/",
                ],
                rel,
            )
        # Module-level maven-metadata.xml still queries both release and snapshot upstreams ahead of file://.
        meta = readiness.repositories_for_path("org/springframework/spring-core/maven-metadata.xml", repositories)
        self.assertEqual(meta[-1], "file:///srv/mirror/")
        self.assertEqual(set(meta), set(repositories))

    def test_store_negative_miss_cache_records_expires_and_clears_on_pool(self):
        url = "https://repo.maven.apache.org/maven2/g/missing/1.0/missing-1.0.module"
        with tempfile.TemporaryDirectory() as d:
            store = readiness.Store(Path(d))
            self.assertIsNone(store.absent(url, ttl=60))
            store.note_absent(url, 404)
            hit = store.absent(url, ttl=60)
            self.assertIsNotNone(hit)
            self.assertEqual((hit["url"], hit["status"]), (url, 404))
            self.assertIsNone(store.absent(url, ttl=0))
            # Expired record is ignored.
            record_path = store._absent_at(url)
            expired = {**json.loads(record_path.read_text()), "seenAt": time.time() - 120}
            record_path.write_text(json.dumps(expired))
            self.assertIsNone(store.absent(url, ttl=60))
            # Successful pooling clears any negative-miss record for that URL.
            store.note_absent(url, 404)
            sample = Path(d) / "sample.bin"
            sample.write_bytes(b"ok\n")
            store.pool(url, sample, "the repository's sha1")
            self.assertIsNone(store.absent(url, ttl=60))

    def test_fetch_file_caches_immutable_outside_404_and_never_caches_mutable_local_or_server_errors(self):
        seen = []
        body = b"artifact bytes\n"
        sha256 = hashlib.sha256(body).hexdigest()

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                if self.path == "/g/sha256/1.0/sha256-1.0.jar":
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/g/sha256/1.0/sha256-1.0.jar.sha256":
                    data = (sha256 + "\n").encode()
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                elif self.path.startswith("/g/flaky/"):
                    self.send_response(503)
                    self.send_header("Retry-After", "0")
                    self.end_headers()
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_address[1]}/"

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            store = readiness.Store(root / "store")
            staging = root / "staging"
            staging.mkdir()
            as_outside = {"ITL_FETCH_RULE": json.dumps({"gap": 0, "local": [], "absentTtl": 3600}),
                          "ITL_FETCH_QUEUE": str(root / "fetch-queue.lock")}
            with unittest.mock.patch.dict(os.environ, as_outside):
                # Immutable outside 404 is cached on first miss and skipped on second call.
                missing = base + "g/opt/1.0/opt-1.0.module"
                with self.assertRaises(readiness.Withheld) as first:
                    readiness.fetch_file(missing, staging, "m2/g/opt/1.0/opt-1.0.module", [base], store)
                self.assertEqual((first.exception.outcome, first.exception.cached), ("absent", False))
                with self.assertRaises(readiness.Withheld) as second:
                    readiness.fetch_file(missing, staging, "m2/g/opt/1.0/opt-1.0.module", [base], store)
                self.assertEqual((second.exception.outcome, second.exception.cached), ("absent", True))
                self.assertEqual(seen.count("/g/opt/1.0/opt-1.0.module"), 1)

                # Mutable paths (snapshots/metadata) are never negative-cached.
                snap = base + "g/snap/1.0-SNAPSHOT/snap-1.0-SNAPSHOT.pom"
                for _ in range(2):
                    with self.assertRaises(readiness.Withheld) as err:
                        readiness.fetch_file(snap, staging, "m2/g/snap/1.0-SNAPSHOT/snap-1.0-SNAPSHOT.pom", [base], store, changing=True)
                    self.assertEqual((err.exception.outcome, err.exception.cached), ("absent", False))
                self.assertEqual(seen.count("/g/snap/1.0-SNAPSHOT/snap-1.0-SNAPSHOT.pom"), 2)

                # Transient 503 errors are never negative-cached.
                flaky = base + "g/flaky/1.0/flaky-1.0.pom"
                with self.assertRaises(readiness.Withheld) as err:
                    readiness.fetch_file(flaky, staging, "m2/g/flaky/1.0/flaky-1.0.pom", [base], store)
                self.assertEqual(err.exception.outcome, "repository-unavailable")
                self.assertIsNone(store.absent(flaky))

                # Missing .sha1 sidecar on a .sha256-vouched immutable file is negative-cached.
                sha256_url = base + "g/sha256/1.0/sha256-1.0.jar"
                got = readiness.fetch_file(sha256_url, staging, "m2/g/sha256/1.0/sha256-1.0.jar", [base], store)
                self.assertEqual(got["verifiedBy"], "the repository's sha256")
                self.assertIsNotNone(store.absent(sha256_url + ".sha1"))

            # Local repositories (not outside) are never negative-cached.
            local_only = {"ITL_FETCH_RULE": json.dumps({"gap": 0, "local": ["127.0.0.1"], "absentTtl": 3600}),
                          "ITL_FETCH_QUEUE": str(root / "fetch-queue.lock")}
            with unittest.mock.patch.dict(os.environ, local_only):
                local_missing = base + "g/local/1.0/local-1.0.module"
                for _ in range(2):
                    with self.assertRaises(readiness.Withheld) as err:
                        readiness.fetch_file(local_missing, staging, "m2/g/local/1.0/local-1.0.module", [base], store)
                    self.assertEqual((err.exception.outcome, err.exception.cached), ("absent", False))
                self.assertIsNone(store.absent(local_missing))
                self.assertEqual(seen.count("/g/local/1.0/local-1.0.module"), 2)


class DynamicHostConcurrencyTest(unittest.TestCase):
    def test_host_policy_distinguishes_cdns_non_cdns_and_explicit_overrides(self):
        with tempfile.TemporaryDirectory() as d:
            queue = Path(d) / "queue.lock"
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_QUEUE": str(queue), "ITL_FETCH_RULE": "{}"}):
                self.assertEqual(readiness.host_policy("repo.maven.apache.org"), (6, 0.0))
                self.assertEqual(readiness.host_policy("repo.spring.io"), (6, 0.0))
                self.assertEqual(readiness.host_policy("custom.internal.example"), (1, 0.2))
            overrides = {
                "perHost": 2,
                "cdnPerHost": 4,
                "cdnGap": 0.05,
                "hostLimits": {"repo.spring.io": 3, "custom.internal.example": 5},
                "hostGaps": {"repo.spring.io": 0.1, "custom.internal.example": 0.0},
            }
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_QUEUE": str(queue), "ITL_FETCH_RULE": json.dumps(overrides)}):
                self.assertEqual(readiness.host_policy("repo.maven.apache.org"), (4, 0.05))
                self.assertEqual(readiness.host_policy("repo.spring.io"), (3, 0.1))
                self.assertEqual(readiness.host_policy("custom.internal.example"), (5, 0.0))
                self.assertEqual(readiness.host_policy("other.example"), (2, 0.2))
            # Invalid/boolean values are ignored rather than corrupting the policy.
            bad = {"perHost": True, "cdnPerHost": 0, "hostLimits": {"a.example": True}, "hostGaps": {"a.example": -1}}
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_QUEUE": str(queue), "ITL_FETCH_RULE": json.dumps(bad)}):
                rule = readiness.fetch_rule()
                self.assertEqual((rule["perHost"], rule["cdnPerHost"], rule["hostLimits"], rule["hostGaps"]), (1, 6, {}, {}))

    def test_turn_bounds_cdn_and_custom_host_concurrency_and_respects_per_host_gap(self):
        with tempfile.TemporaryDirectory() as d:
            queue = Path(d) / "queue.lock"
            rule = {"gap": 0.0, "perHost": 1, "cdnPerHost": 6, "cdnGap": 0.0, "local": [],
                    "hostLimits": {"paced.example": 2}, "hostGaps": {"paced.example": 0.08}}
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_QUEUE": str(queue), "ITL_FETCH_RULE": json.dumps(rule)}):
                # CDN host allows up to 6 concurrent requests across threads.
                lock = threading.Lock()
                active, peak = [0], [0]

                def work(url, hold):
                    with readiness.turn(url):
                        with lock:
                            active[0] += 1
                            peak[0] = max(peak[0], active[0])
                        time.sleep(hold)
                        with lock:
                            active[0] -= 1

                started = time.monotonic()
                threads = [threading.Thread(target=work, args=(f"https://repo.maven.apache.org/maven2/f{i}", 0.18)) for i in range(9)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join(30)
                elapsed = time.monotonic() - started
                self.assertGreaterEqual(peak[0], 3, "CDN host should run multiple requests concurrently")
                self.assertLessEqual(peak[0], 6, "CDN host must not exceed cdnPerHost=6")
                self.assertLess(elapsed, 5.0, f"9 requests at 0.18s each with limit 6 should finish quickly, took {elapsed:.2f}s")

                # Non-CDN host stays strictly serialized at perHost=1.
                active[0] = peak[0] = 0
                threads = [threading.Thread(target=work, args=(f"https://plain.example/f{i}", 0.06)) for i in range(3)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join(30)
                self.assertEqual(peak[0], 1)

                # Custom host with limit=2 and gap=0.08 permits two active requests and spaces reservations.
                starts = []
                active[0] = peak[0] = 0

                def paced(url):
                    with readiness.turn(url):
                        with lock:
                            active[0] += 1
                            peak[0] = max(peak[0], active[0])
                            starts.append(time.monotonic())
                        time.sleep(0.05)
                        with lock:
                            active[0] -= 1

                began = time.monotonic()
                threads = [threading.Thread(target=paced, args=(f"https://paced.example/f{i}",)) for i in range(4)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join(30)
                starts.sort()
                self.assertEqual(len(starts), len(threads))
                self.assertLessEqual(peak[0], 2)
                # Counted from the beginning: a thread that wakes up late on a busy machine is nearer to the next one.
                self.assertTrue(all(at - began >= 0.08 * n - 0.01 for n, at in enumerate(starts)), (began, starts))

    def test_a_request_that_wakes_up_late_still_keeps_its_distance_to_the_next_one(self):
        """With two slots the next request's time was reserved from the plan of the one before, not from its start."""
        gap = 0.08
        for limit, late in ((2, 0.0), (2, 0.09), (2, 5.0), (3, 0.09)):
            with self.subTest(limit=limit, late=late), tempfile.TemporaryDirectory() as d:
                clock, starts = Clock(late), []
                with unittest.mock.patch.object(readiness, "fetch_queue", return_value=Path(d) / "queue"), \
                        unittest.mock.patch.object(readiness, "host_policy", return_value=(limit, gap)), \
                        unittest.mock.patch.object(readiness, "time", clock):
                    with readiness.turn("https://paced.example/a"):
                        starts.append(clock.now)
                    with contextlib.ExitStack() as held:
                        for n in range(limit):
                            held.enter_context(readiness.turn(f"https://paced.example/{n}"))
                            starts.append(clock.now)
                    self.assertTrue(all(b - a >= gap - 1e-6 for a, b in zip(starts, starts[1:])), starts)
                    # A clock that was set back holds nobody up.
                    clock.now, clock.late = 500.0, 0.0
                    with readiness.turn("https://paced.example/b"):
                        self.assertLess(clock.now, 600.0)

    def test_http_429_and_503_trigger_shared_dynamic_backoff_and_clean_recovery(self):
        calls = [0]

        class ThrottleOnce(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                calls[0] += 1
                if self.path == "/rate-limit" and calls[0] == 1:
                    self.send_response(429)
                    self.send_header("Retry-After", "0")
                    self.end_headers()
                    return
                body = b"ok\n"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ThrottleOnce)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_address[1]}/"

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            queue = root / "queue.lock"
            rule = {"gap": 0.0, "cdnPerHost": 6, "cdnGap": 0.0, "cdnHosts": ["127.0.0.1"], "local": []}
            with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_QUEUE": str(queue), "ITL_FETCH_RULE": json.dumps(rule)}):
                self.assertEqual(readiness.host_policy("127.0.0.1"), (6, 0.0))
                # First request receives 429, records machine-wide throttle, retries and succeeds.
                readiness.download(base + "rate-limit", root / "out" / "f1", [base])
                self.assertEqual(calls[0], 2)
                limit, gap = readiness.host_policy("127.0.0.1")
                self.assertEqual(limit, 1)
                self.assertGreaterEqual(gap, readiness.BACKOFF_GAP_MIN)

                # Simulate 503 halving from 6 -> 3 -> 1 on another CDN host.
                readiness.note_host_throttle("cdn.example", 503, 1.0, rule={**readiness.fetch_rule(), "cdnHosts": ["cdn.example"]}, queue_path=queue)
                self.assertEqual(readiness.host_policy("cdn.example", rule={**readiness.fetch_rule(), "cdnHosts": ["cdn.example"]}, queue_path=queue)[0], 3)
                readiness.note_host_throttle("cdn.example", 503, 1.0, rule={**readiness.fetch_rule(), "cdnHosts": ["cdn.example"]}, queue_path=queue)
                self.assertEqual(readiness.host_policy("cdn.example", rule={**readiness.fetch_rule(), "cdnHosts": ["cdn.example"]}, queue_path=queue)[0], 1)

                # Expire cooldown on 127.0.0.1 and verify clean responses ramp concurrency smoothly back to 6.
                hosts_file = readiness._hosts_file(queue)
                state = json.loads(hosts_file.read_text())
                state["127.0.0.1"]["until"] = time.time() - 1.0
                hosts_file.write_text(json.dumps(state))
                self.assertEqual(readiness.host_policy("127.0.0.1"), (1, 0.0))
                for _ in range(readiness.BACKOFF_RECOVER_CLEAN):
                    readiness.note_host_ok("127.0.0.1")
                self.assertEqual(readiness.host_policy("127.0.0.1"), (2, 0.0))
                for _ in range(readiness.BACKOFF_RECOVER_CLEAN * 4):
                    readiness.note_host_ok("127.0.0.1")
                self.assertEqual(readiness.host_policy("127.0.0.1"), (6, 0.0))
                self.assertNotIn("127.0.0.1", json.loads(hosts_file.read_text()))


class DownloadPhaseCapacityTest(unittest.TestCase):
    def test_download_phase_acquires_on_first_outside_miss_once_and_releases_before_offline_build(self):
        import contextlib
        import assembly_capacity

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            state = root / "state"
            claims = state / "claims"
            claims.mkdir(parents=True)
            assembly_capacity.configure(state, {
                "cpus": 8, "memoryGiB": 16, "memoryFloorGiB": 0, "downloads": 5, "spoolGiB": 16,
                "sessionSpoolGiB": 1, "proofReserveCPUs": 1, "proofReserveGiB": 2,
            })
            claim_path = claims / "job-res-1"
            claim_path.write_text(json.dumps({
                "pid": os.getpid(), "generation": "gen-1",
                "resources": assembly_capacity.demand(2, 1 << 30, download=0, spool=1 << 20),
            }))
            env = {
                "ITL_DOWNLOAD_STATE": str(state),
                "ITL_DOWNLOAD_CLAIM": "gen-1",
                "VERIFY_JOB_ID": "job-res-1",
                "ITL_FETCH_QUEUE": str(root / "queue.lock"),
                "ITL_FETCH_RULE": json.dumps({"gap": 0, "local": ["127.0.0.1"], "slots": 5}),
            }
            entered = []
            real_on_miss = assembly_capacity.on_miss

            @contextlib.contextmanager
            def spy_on_miss(*args):
                entered.append(args)
                with real_on_miss(*args) as waited:
                    yield waited

            with unittest.mock.patch.dict(os.environ, env), \
                 unittest.mock.patch.object(assembly_capacity, "on_miss", side_effect=spy_on_miss):
                # Local-only phase takes 0 download slots.
                with readiness.download_phase() as local_phase:
                    with readiness.download_capacity("http://127.0.0.1:8080/a.pom"):
                        self.assertEqual(json.loads(claim_path.read_text())["resources"]["downloads"], 0)
                self.assertIsNone(local_phase.slot)
                self.assertEqual(len(entered), 0)
                self.assertEqual(json.loads(claim_path.read_text())["resources"]["downloads"], 0)

                # Outside fetch phase acquires on_miss once across multiple downloads and releases on phase exit.
                with readiness.download_phase() as outside_phase:
                    with readiness.download_capacity("https://repo.maven.apache.org/maven2/a.pom"):
                        self.assertEqual(json.loads(claim_path.read_text())["resources"]["downloads"], 1)
                    # Between requests inside the same fetch phase, the slot stays held without thrashing.
                    self.assertEqual(json.loads(claim_path.read_text())["resources"]["downloads"], 1)
                    with readiness.download_capacity("https://repo.maven.apache.org/maven2/b.pom"):
                        self.assertEqual(json.loads(claim_path.read_text())["resources"]["downloads"], 1)
                self.assertEqual((outside_phase.slot["slot"], outside_phase.slot["of"]), (1, 5))
                self.assertEqual(len(entered), 1)
                # Released immediately when the fetch phase exits (before offline build/test rounds).
                self.assertEqual(json.loads(claim_path.read_text())["resources"]["downloads"], 0)

    def test_check_outputs_optional_tree_accepts_empty_and_retains_populated_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / "out"
            out.mkdir()
            op = {"outputs": [{"path": "artifacts", "tree": True, "optional": True}]}
            # Empty / absent optional tree passes without error.
            rows, wrong = readiness.check_outputs(op, out, root)
            self.assertEqual(wrong, [])
            self.assertEqual(rows, [{"path": "artifacts", "sha256": None}])
            # Populated optional tree records its tree digest and Store.produce keeps it read-only.
            jar = out / "artifacts/fix/app.jar"
            jar.parent.mkdir(parents=True)
            jar.write_bytes(b"jar-bytes")
            rows, wrong = readiness.check_outputs(op, out, root)
            self.assertEqual(wrong, [])
            tree = rows[0]["tree"]
            self.assertEqual(tree["files"], 1)
            store = readiness.Store(root / "store")
            kept = store.produce(out / "artifacts", tree["sha256"])
            self.assertEqual((kept / "fix/app.jar").read_bytes(), b"jar-bytes")
            self.assertEqual(readiness.read_digest(kept)[0], tree["sha256"])

    def test_check_outputs_and_consumer_failure_audit_runtime_retention(self):
        stopped = {"name": "fix", "exitCode": 1}
        self.assertEqual(readiness.consumer_failure(stopped, "case_task: missing-runtime-module fix produced 0 JARs").outcome, "missing-runtime-module")
        self.assertEqual(readiness.consumer_failure(stopped, "case_task: missing-retained-bytes fix missing runtime/abc").outcome, "missing-retained-bytes")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / "out"
            (out / "artifacts/fix").mkdir(parents=True)
            sha = "a" * 64
            (out / "artifacts-fix.json").write_text(json.dumps({
                "step": "fix",
                "jars": [{"name": "app.jar", "sha256": sha, "members": {"g/A.class": sha}}],
                "runtime": {
                    "empty-mod": {"own": [], "entries": []},
                    "app": {"own": ["app.jar"], "entries": [
                        {"kind": "project", "jar": "missing-sib.jar", "sha256": sha},
                        {"kind": "file", "file": "local.jar", "sha256": sha},
                    ]},
                },
            }))
            _, wrong = readiness.check_outputs({"outputs": [{"path": "artifacts-fix.json", "archives": True}]}, out, root)
            joined = "\n".join(wrong)
            self.assertIn("missing-runtime-module", joined)
            self.assertIn("missing-sib.jar", joined)
            self.assertIn("local.jar", joined)

    def test_snapshot_drift_extracts_timestamped_snapshots_and_computes_drift_days(self):
        import datetime as dt
        self.assertIsNone(readiness.snapshot_drift([{"path": "m2/org/junit/junit-bom/5.11.0/junit-bom-5.11.0.pom"}]))
        fix_ts = dt.datetime(2026, 12, 1, 0, 0, 0, tzinfo=dt.timezone.utc).timestamp()
        files = [
            {"path": "m2/org/springframework/spring-core/7.0.0-SNAPSHOT/spring-core-7.0.0-20261211.000000-4.jar"},
            {"path": "m2/org/springframework/spring-core/7.0.0-SNAPSHOT/spring-core-7.0.0-20261211.000000-4.pom"},
            {"path": "m2/org/springframework/spring-beans/7.0.0-SNAPSHOT/spring-beans-7.0.0-20261204.120000-2.jar"},
        ]
        drift = readiness.snapshot_drift(files, fix_commit_time=fix_ts)
        self.assertEqual((drift["count"], drift["maxDriftDays"]), (2, 10.0))
        self.assertEqual(drift["earliest"], "2026-12-04T12:00:00+00:00")
        self.assertEqual(drift["latest"], "2026-12-11T00:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
