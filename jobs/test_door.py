#!/usr/bin/env python3
"""Tests of a resolution's fetch run behind a door (jobs/door.py, jobs/readiness.py), on stand-in build tools.

  python3 jobs/test_door.py

The tools here resolve as real ones do: one asks for a nested tool's module only once its first stage is there, and
one walks a chain of twenty modules and names the one it lacks, one a failure (Maven's way). With a door each asks
at the address it is given and is answered once; without one each reads what its view lays, and a resolution finds
what it lacks a start at a time. Nothing leaves the machine: the repository is the HTTP server on 127.0.0.1 of
jobs/test_readiness.py, which a tool in its namespace cannot reach, and that it cannot is part of what the tool checks.
"""

import functools
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import door  # noqa: E402
import readiness  # noqa: E402
import sandbox  # noqa: E402
import test_readiness as fixture  # noqa: E402

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# A stand-in for a build tool. With a door (ITL_READINESS_DOOR) it asks there for each file and its checksum, into a
# cache in its home, which is empty at every start; without one it reads what its view lays under m2/.
TOOL = r'''
import hashlib, json, os, socket, sys, urllib.error, urllib.request
from pathlib import Path

view, out = Path(os.environ["FIXTURE_CACHE"]), Path(os.environ["ITL_READINESS_OUT"])
at = os.environ.get("ITL_READINESS_DOOR")
cache = Path.home() / ".made-up/cache"
ask = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(path, said):
    if not at:
        if not (view / "m2" / path).is_file():
            sys.exit(print(said) or 1)
        return (view / "m2" / path).read_bytes()
    try:
        data = ask.open(at + path, timeout=30).read()
        vouched = ask.open(at + path + ".sha1", timeout=30).read().split()[0].decode()
    except urllib.error.HTTPError as e:
        sys.exit(print(f"{said} (the door answered {e.code})") or 1)
    if hashlib.sha1(data).hexdigest() != vouched:
        sys.exit(print(f"{path} is not what its checksum says") or 4)
    (cache / path).parent.mkdir(parents=True, exist_ok=True)
    (cache / path).write_bytes(data)
    return data


def unreachable(address):
    try:
        socket.create_connection(address, 2).close()
        return False
    except OSError:
        return True


mode = sys.argv[1]
if os.environ.get("FIXTURE_LINGER") and os.environ.get("ITL_READINESS_PHASE") == "fetch":
    __import__("time").sleep(float(os.environ["FIXTURE_LINGER"]))      # a fetch run that takes a while
if cache.exists():
    sys.exit(print("this tool's cache outlived a start: its home is not empty") or 10)
if not unreachable(("127.0.0.1", int(os.environ["REPOSITORY_PORT"]))) or not unreachable(("1.1.1.1", 443)):
    sys.exit(print("the repository's own address can be reached: the door is not the one thing that answers") or 9)
print(f"phase={os.environ.get('ITL_READINESS_PHASE')} door={at} repository-unreachable=yes")
if mode == "nested":
    if not (view / "downloads/tool-3.tar.gz").is_file():
        sys.exit(print("the tool distribution is missing") or 3)
    if os.environ.get("FIXTURE_SETTINGS"):
        settings = Path(os.environ["ITL_READINESS_MAVEN_SETTINGS"])
        if settings != Path.home() / ".m2/settings.xml" or f"<mirrorOf>*</mirrorOf>\n      <url>{at}</url>" not in settings.read_text():
            sys.exit(print("Maven's settings in the home do not name the door") or 7)
        if sorted(p.name for p in settings.parent.iterdir()) != ["settings.xml"]:      # no repository of an earlier start beside it
            sys.exit(print("Maven's folder in the home holds more than the door's settings") or 7)
    built = get("g/stage-one/1.0/stage-one-1.0.pom", "> Could not find g:stage-one:1.0.")
    for suffix in (".pom", ".module", ".jar"):
        built += get(f"g/nested-tool/2.0/nested-tool-2.0{suffix}", "[ERROR] Could not find artifact g:nested-tool:jar:2.0 in central")
    for extra in filter(None, os.environ.get("FIXTURE_ALSO", "").split(",")):
        built += get(extra, f"> Could not find {extra}.")
    (out / "built.txt").write_bytes(built)
else:
    # One module names the next, as a dependency does; the tool learns of each only from the one before it.
    name, closure = "chain-1", []
    while name:
        pom = get(f"g/{name}/1.0/{name}-1.0.pom", f"[ERROR] Could not find artifact g:{name}:pom:1.0 in central").decode()
        closure.append(name)
        name = pom.split("<next>")[1].split("</next>")[0] if "<next>" in pom else None
    (out / "closure.txt").write_text("\n".join(closure) + "\n")
print("built")
'''

NESTED = ["m2/g/nested-tool/2.0/nested-tool-2.0.jar", "m2/g/nested-tool/2.0/nested-tool-2.0.module", "m2/g/nested-tool/2.0/nested-tool-2.0.pom",
          "m2/g/stage-one/1.0/stage-one-1.0.pom"]


class Paths(unittest.TestCase):
    def test_a_request_is_a_path_of_a_repository_or_it_is_refused(self):
        self.assertEqual(door.clean("/g/a/1.0/a-1.0.pom?x=1"), "g/a/1.0/a-1.0.pom")
        self.assertEqual(door.clean("/g/a%20b/1.0/a.pom"), "g/a b/1.0/a.pom")
        for raw in ("/", "/g/../../etc/passwd", "/g//a", "/g/./a", "/g/%2e%2e/a", "/g\\a"):
            self.assertIsNone(door.clean(raw), raw)
        # What a repository may answer differently tomorrow is asked each time and never kept for another resolution.
        self.assertEqual([door.mutable(p) for p in ("g/a/1.0/a-1.0.pom", "g/a/maven-metadata.xml", "g/a/1.0-SNAPSHOT/a-1.0-SNAPSHOT.jar",
                                                    "g/a/1.0-SNAPSHOT/maven-metadata.xml")], [False, True, True, True])

    def test_what_prepared_inputs_hold_is_found_in_mavens_layout_and_in_a_gradle_file_store(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "m2/g/a/1.0").mkdir(parents=True)
            (root / "m2/g/a/1.0/a-1.0.pom").write_text("a")
            for content, sha1 in (("old", "0a"), ("new", "0b")):      # one folder a content, as Gradle files a changing module
                (root / f"files/org.x/b/2.0-SNAPSHOT/{sha1}").mkdir(parents=True)
                (root / f"files/org.x/b/2.0-SNAPSHOT/{sha1}/b-2.0-SNAPSHOT.jar").write_text(content)
            os.utime(root / "files/org.x/b/2.0-SNAPSHOT/0a/b-2.0-SNAPSHOT.jar", (1, 1))
            maven, gradle = {"layout": "maven", "path": str(root / "m2")}, {"layout": "gradle-files", "path": str(root / "files")}
            self.assertEqual(door.held_file(maven, "g/a/1.0/a-1.0.pom"), root / "m2/g/a/1.0/a-1.0.pom")
            self.assertIsNone(door.held_file(maven, "g/a/1.0/a-1.0.jar"))
            self.assertEqual(door.held_file(gradle, "org/x/b/2.0-SNAPSHOT/b-2.0-SNAPSHOT.jar").read_text(), "new")
            self.assertIsNone(door.held_file(gradle, "org/x/b/2.0-SNAPSHOT/b-2.0-SNAPSHOT.pom"))
            self.assertIsNone(door.held_file(gradle, "org/x/maven-metadata.xml"))
            # A closed door answers from those and from what is staged, says of itself that it is closed, and has no one to ask.
            (root / "staged/g/c/3.0").mkdir(parents=True)
            (root / "staged/g/c/3.0/c-3.0.pom").write_text("c")
            closed = door.closed([{"staged": [str(root / "staged")], "held": [maven, gradle], "log": str(root / "door.jsonl")}])
            self.assertEqual(closed.answer("/g/c/3.0/c-3.0.pom"), (200, root / "staged/g/c/3.0/c-3.0.pom"))
            self.assertEqual(closed.answer("/g/c/3.0/c-3.0.pom.sha1"), (200, hashlib.sha1(b"c").hexdigest().encode() + b"\n"))
            self.assertEqual(closed.answer("/g/a/1.0/a-1.0.pom.sha256"), (200, hashlib.sha256(b"a").hexdigest().encode() + b"\n"))
            self.assertEqual((closed.answer("/g/c/3.0/c-3.0.jar")[0], closed.answer("/g/../x")[0]), (404, 400))
            self.assertEqual(json.loads(closed.answer("/.itl-door")[1]), {"door": "closed"})
            self.assertEqual([(row["path"], row["status"], row["from"]) for row in map(json.loads, (root / "door.jsonl").read_text().splitlines())],
                             [("g/c/3.0/c-3.0.pom", 200, "staged"), ("g/a/1.0/a-1.0.pom", 200, "held"), ("g/c/3.0/c-3.0.jar", 404, "nowhere")])
            self.assertEqual(closed.summary()["served"], {"held": 1, "staged": 1, "upstream": 0})

    def test_an_operation_says_which_tools_its_door_serves_and_what_its_base_holds(self):
        operation = {"schema": readiness.OPERATION, "describes": {"x": 1}, "level": "builds", "base": {"path": "/base"}, "task": {"steps": [{"run": "true"}]}}
        good = {"tools": ["maven", "gradle"], "held": [{"layout": "gradle-files", "path": "gradle-home/caches/modules-2/files-2.1"}], "port": 18999}
        self.assertEqual(readiness.problems({**operation, "door": good}), [])
        self.assertEqual(readiness.problems({**operation, "door": {}}), [])
        self.assertNotEqual(readiness.key({**operation, "door": {}}), readiness.key(operation))      # a task behind a door is another request
        for bad in ({"tools": ["ant"]}, {"held": [{"layout": "ivy", "path": "x"}]}, {"port": "80"}, {"upstream": "https://repo.example.org/"}, ["maven"]):
            self.assertIn("`door` is", " ".join(readiness.problems({**operation, "door": bad})), bad)
        self.assertIn("stays inside it", " ".join(readiness.problems({**operation, "door": {"held": [{"layout": "maven", "path": "../m2"}]}})))
        self.assertEqual(readiness.door_of({**operation, "door": good})["url"], "http://127.0.0.1:18999/")
        self.assertEqual(readiness.home_files({**operation, "door": {"tools": ["gradle"]}}), {})
        self.assertIn("<url>http://127.0.0.1:18480/</url>", readiness.home_files({**operation, "door": {"tools": ["maven"]}})[".m2/settings.xml"])
        # A repository that is gone is asked for at its stand-in, where this machine has one, and nowhere else.
        gone = {**operation, "repositories": ["https://repo.gone.example/libs", "file:///srv/mirror/"]}
        with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_REPLACE": json.dumps({"https://repo.gone.example/libs/": "https://mirror.example.org/libs/"})}):
            self.assertEqual(readiness.sources_of(gone), [{"repository": "https://repo.gone.example/libs", "asked": "https://mirror.example.org/libs/"},
                                                           {"repository": "file:///srv/mirror/", "asked": "file:///srv/mirror/"}])
            self.assertEqual(readiness.not_allowed(gone, []), [{"url": "https://mirror.example.org/libs/", "for": "the stand-in for the repository https://repo.gone.example/libs"}])
        self.assertEqual([a["url"] for a in readiness.not_allowed(gone, [])], ["https://repo.gone.example/libs"])


@cost("tool")
class BehindADoor(fixture.NestedBuild):
    def setUp(self):
        super().setUp()
        (self.cwd / "tool.py").write_text(TOOL)

    def task(self, mode="nested", **env):
        return {"steps": [{"name": "build", "run": f"python3 tool.py {mode}"}], "env": {k: str(v) for k, v in env.items()}}

    def as_outside(self, **rule):
        """The loopback repository counted as one outside the machine, so that the rules for outside are the ones exercised."""
        return unittest.mock.patch.dict(os.environ, {"ITL_FETCH_RULE": json.dumps({"gap": 0, "local": [], **rule}),
                                                     "ITL_FETCH_QUEUE": str(self.dir / "fetch-queue.lock")})

    def nothing_published(self, receipt):
        self.assertIsNone(receipt["bundle"])
        self.assertFalse((self.store.root / "bundles").exists())
        self.assertEqual(self.store.check(receipt["key"])["state"], "failed")

    def test_the_nested_build_is_ready_after_one_fetch_run_and_one_offline_run_where_rounds_take_three(self):
        before = self.base_bytes()
        receipt = self.resolve(self.operation(door={}, task=self.task()))
        self.assertEqual((receipt["state"], receipt["starts"], len(receipt["rounds"])), ("ready", {"fetchRun": 1, "offline": 1}, 1), receipt.get("why"))
        # The fetch run: the tool asked at the door for what it needed, the second stage's module included, which
        # nobody had named, and the door fetched each from the repository against the repository's own checksum.
        run = receipt["fetchRun"]
        self.assertEqual((run["exitedZero"], run["door"]["served"], run["door"]["refused"], run["door"]["unverifiable"]),
                         (True, {"held": 0, "staged": 0, "upstream": 4}, [], []))
        self.assertEqual(sorted((f["path"], f["phase"], f["verifiedBy"]) for f in run["fetched"]),
                         [("downloads/tool-3.tar.gz", "pinned", "the operation's sha256"), *((path, "the fetch run", "the repository's sha1") for path in NESTED)])
        self.assertEqual((run["upstream"]["asked"], run["upstream"]["fetched"], run["upstream"]["outside"]), (4, 4, []))
        # The door was the one thing that answered there, shown from inside: loopback alone, no public address, and
        # the tool itself could not reach the repository the door asked.
        self.assertEqual(run["network"]["door"], {"state": "open", "address": "http://127.0.0.1:18480/", "enforced": True,
                                                  "probe": run["network"]["door"]["probe"]})
        self.assertEqual((run["network"]["door"]["probe"]["interfaces"], run["network"]["door"]["probe"]["door"]), (["lo"], "open"))
        self.assertNotEqual(run["network"]["door"]["probe"]["connect"], "connected")
        self.assertIn("phase=fetch door=http://127.0.0.1:18480/ repository-unreachable=yes", (self.dir / "work-1/consumer-fetch.log").read_text())
        # The offline run: the same tool, the same address, a door with no one to ask. It asked for the same four
        # files and was answered from what was staged; nothing was fetched for it, and it is what made this ready.
        self.assertEqual(receipt["rounds"][0], {"n": 1, "fetched": [], "missing": [], "result": "passed", "offlineSeconds": receipt["rounds"][0]["offlineSeconds"],
                                                "door": {"paths": 4, "held": 0, "staged": 4, "notFound": 0}})
        self.assertEqual((receipt["offline"]["network"]["door"]["state"], receipt["offline"]["network"]["door"]["enforced"],
                          receipt["offline"]["network"]["enforced"]), ("closed", True, True))
        self.assertIn("phase=offline door=http://127.0.0.1:18480/ repository-unreachable=yes", (self.dir / "work-1/consumer-1.log").read_text())
        # The repository was asked once for each file and its checksum, by the door; the offline run asked it nothing.
        self.assertEqual(sorted(fixture.Quiet.seen), sorted(["/dist/tool-3.tar.gz", *(f"/{p[3:]}{s}" for p in NESTED for s in ("", ".sha1"))]))
        # The bundle says which phase brought each file; the tool's own cache of the fetch run is gone, and the base is as it was.
        by_path = {f["path"]: f for f in receipt["bundle"]["files"]}
        self.assertEqual({by_path[p]["phase"] for p in NESTED}, {"the fetch run"})
        self.assertEqual((receipt["fetch"]["files"], receipt["fetch"]["outside"]), (5, {"files": 0, "bytes": 0}))
        self.assertFalse((self.dir / "work-1/scratch-fetch").exists() or (self.dir / "work-1/out-fetch").exists())
        self.assertEqual(self.base_bytes(), before)
        self.assertEqual(self.store.check(receipt["key"])["state"], "satisfied")
        # The same tool with no door reads what its view lays, and a resolution learns what it lacks a start at a time.
        by_rounds = self.resolve(self.operation(task=self.task()), n=2)
        self.assertEqual((by_rounds["state"], by_rounds["starts"]), ("ready", {"fetchRun": 0, "offline": 3}), by_rounds.get("why"))

    def test_a_tool_that_names_one_artifact_a_failure_is_ready_in_two_starts_where_rounds_take_twenty_one(self):
        for n in range(1, 21):
            more = f"<next>chain-{n + 1}</next>" if n < 20 else ""
            self.publish(f"g/chain-{n}/1.0/chain-{n}-1.0.pom", f"<project><packaging>pom</packaging>{more}</project>\n".encode())
        chain = dict(pinned=[], outputs=[{"path": "closure.txt"}], rounds=25)
        receipt = self.resolve(self.operation(door={}, task=self.task("chain"), **chain))
        self.assertEqual((receipt["state"], receipt["starts"]), ("ready", {"fetchRun": 1, "offline": 1}), receipt.get("why"))
        self.assertEqual((receipt["fetchRun"]["door"]["served"]["upstream"], receipt["rounds"][0]["door"]), (20, {"paths": 20, "held": 0, "staged": 20, "notFound": 0}))
        self.assertEqual((self.dir / "work-1/out-1/closure.txt").read_text().split(), [f"chain-{n}" for n in range(1, 21)])
        by_rounds = self.resolve(self.operation(task=self.task("chain"), **chain), n=2)
        self.assertEqual((by_rounds["state"], by_rounds["starts"]), ("ready", {"fetchRun": 0, "offline": 21}), by_rounds.get("why"))
        self.assertEqual([r["missing"] for r in by_rounds["rounds"]], [*([f"g:chain-{n}:1.0"] for n in range(1, 21)), []])

    def test_a_source_the_machine_may_not_ask_is_refused_at_the_door_named_and_nothing_is_published(self):
        with self.as_outside():      # the pinned tool's folder is allowed, and the repository's modules are not
            receipt = self.resolve(self.operation(door={}, task=self.task()), allow=[self.url + "dist/"])
        refused = self.url + "g/stage-one/1.0/stage-one-1.0.pom"
        self.assertEqual((receipt["state"], receipt["stage"], receipt["outcome"], receipt["asked"]), ("failed", "fetch", "unauthorized-source", refused), receipt.get("why"))
        self.assertEqual(receipt["fetchRun"]["door"]["refused"], [{"path": "g/stage-one/1.0/stage-one-1.0.pom", "outcome": "unauthorized-source", "asked": refused,
                                                                    "why": receipt["why"]}])
        self.assertIn("the door answered 403", (self.dir / "work-1/consumer-fetch.log").read_text())
        self.assertEqual((fixture.Quiet.seen, receipt["rounds"]), (["/dist/tool-3.tar.gz"], []))      # not asked, and no offline run was started on it
        self.nothing_published(receipt)

    def test_a_file_that_is_not_what_its_repository_says_is_not_served_and_nothing_is_published(self):
        (self.repository / "g/nested-tool/2.0/nested-tool-2.0.jar.sha1").write_text(hashlib.sha1(b"other bytes").hexdigest() + "\n")
        receipt = self.resolve(self.operation(door={}, task=self.task()))
        self.assertEqual((receipt["state"], receipt["stage"], receipt["outcome"]), ("failed", "fetch", "digest-mismatch"), receipt.get("why"))
        self.assertIn("nested-tool-2.0.jar is not what the repository's own .sha1 says", receipt["why"])
        self.assertIn("the door answered 502", (self.dir / "work-1/consumer-fetch.log").read_text())
        self.assertEqual(receipt["rounds"], [])
        failed = next((self.store.root / "failed").iterdir())      # what the failed resolution staged: the files that were verified, and not this one
        self.assertFalse((failed / "m2/g/nested-tool/2.0/nested-tool-2.0.jar").exists())
        self.nothing_published(receipt)

    def test_a_fetch_run_that_brings_nothing_the_task_needs_decides_nothing_and_the_rounds_go_on(self):
        # A task whose tool has no way to the door (the build of jobs/test_readiness.py, which reads its view alone).
        receipt = self.resolve(self.operation(door={}))
        run = receipt["fetchRun"]
        self.assertEqual((run["exitedZero"], run["door"]["paths"], [f["path"] for f in run["fetched"]]), (False, 0, ["downloads/tool-3.tar.gz"]))
        self.assertEqual((receipt["state"], receipt["starts"]), ("ready", {"fetchRun": 1, "offline": 3}), receipt.get("why"))
        self.assertEqual([(r["missing"], r["result"], r["door"]["paths"]) for r in receipt["rounds"]],
                         [(["g:stage-one:1.0"], "failed", 0), (["g:nested-tool:2.0"], "failed", 0), ([], "passed", 0)])
        self.assertEqual({f["phase"] for r in receipt["rounds"] for f in r["fetched"]}, {"before round 2", "before round 3"})

    def test_a_file_nothing_vouches_for_reaches_the_tool_in_the_fetch_run_and_is_never_published(self):
        self.publish("g/unsigned/1.0/unsigned-1.0.pom", b"<project>with no checksum beside it</project>\n", checksum=False)
        receipt = self.resolve(self.operation(door={}, task=self.task(FIXTURE_ALSO="g/unsigned/1.0/unsigned-1.0.pom")))
        run = receipt["fetchRun"]
        self.assertEqual((run["exitedZero"], run["door"]["unverifiable"]), (True, ["g/unsigned/1.0/unsigned-1.0.pom"]))
        self.assertNotIn("m2/g/unsigned/1.0/unsigned-1.0.pom", [f["path"] for f in run["fetched"]])
        # The offline run did not have it: its door said so by path, the repository was asked for exactly that, and
        # the answer is the one a round gives: nothing vouches for it.
        self.assertEqual((receipt["state"], receipt["stage"], receipt["outcome"], receipt["rounds"][0]["door"]["notFound"]), ("failed", "fetch", "unverifiable", 1))
        self.nothing_published(receipt)

    def test_a_mirror_that_sends_the_door_on_to_a_host_that_is_not_allowed_is_not_followed(self):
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
        receipt = self.resolve(self.operation(door={}, task=self.task(), repositories=[f"http://127.0.0.1:{server.server_address[1]}/"]))
        self.assertEqual((receipt["state"], receipt["outcome"], receipt["asked"]),
                         ("failed", "unauthorized-source", "https://repo.example.invalid/maven2/g/stage-one/1.0/stage-one-1.0.pom"), receipt.get("why"))
        self.nothing_published(receipt)

    def test_what_a_door_asks_outside_takes_its_turn_is_counted_and_listed_and_warns_above_the_ceiling(self):
        with self.as_outside(warnFiles=2):
            receipt = self.resolve(self.operation(door={}, task=self.task()))
        self.assertEqual((receipt["state"], receipt["fetch"]["outside"]["files"], len(receipt["warnings"])), ("ready", 5, 1), receipt.get("why"))
        listed = receipt["fetchRun"]["upstream"]["outside"]
        self.assertEqual(sorted(a["url"] for a in listed), sorted(self.url + p[3:] for p in NESTED))
        self.assertTrue(all(a["outcome"] == "fetched" and a["bytes"] > 0 and "seconds" in a for a in listed))
        self.assertTrue((self.dir / "fetch-queue.lock").exists())

    def test_fetch_slots_are_how_many_fetch_runs_that_may_ask_outside_go_on_at_once(self):
        """Review finding B13: a slot was a whole job in one runner's scheduler. It is a fetch run, for the machine."""
        import threading
        import time

        def two_at_once(slots):
            store = readiness.Store(self.dir / f"store-{slots}")
            receipts = {}

            def one(name):
                operation = self.operation(door={}, task=self.task(FIXTURE_LINGER=1.5), consumer=name)
                operation["describes"] = {**operation["describes"], "module": name}       # two requests, not one asked twice
                receipts[name] = readiness.resolve(operation, store, self.cwd, self.dir / f"work-{slots}-{name}", [self.url], by={"job": name})
            with self.as_outside(slots=slots):
                threads = [threading.Thread(target=one, args=(name,)) for name in ("first", "second")]
                for t in threads:
                    t.start()
                    time.sleep(0.3)
                for t in threads:
                    t.join()
            self.assertEqual({r["state"] for r in receipts.values()}, {"ready"}, [r.get("why") for r in receipts.values()])
            return sorted((r["fetchRun"]["slot"]["slot"], r["fetchRun"]["slot"]["of"], r["fetchRun"]["slot"]["waitedSeconds"] >= 1) for r in receipts.values())
        self.assertEqual(two_at_once(1), [(1, 1, False), (1, 1, True)])       # the second waited for the first one's fetch run to end
        self.assertEqual(two_at_once(2), [(1, 2, False), (2, 2, False)])      # side by side
        # A fetch run whose every source is on the machine takes none.
        self.assertIsNone(self.resolve(self.operation(door={}, task=self.task()))["fetchRun"]["slot"])

    def test_what_the_base_holds_is_served_as_it_is_and_only_the_rest_is_fetched_and_staged(self):
        pom = (self.repository / "g/stage-one/1.0/stage-one-1.0.pom").read_bytes()
        filed = self.base / "files/g/stage-one/1.0" / hashlib.sha1(pom).hexdigest()      # as a Gradle cache files it
        filed.mkdir(parents=True)
        (filed / "stage-one-1.0.pom").write_bytes(pom)
        receipt = self.resolve(self.operation(door={"held": [{"layout": "gradle-files", "path": "files"}]}, task=self.task()))
        self.assertEqual((receipt["state"], receipt["starts"]), ("ready", {"fetchRun": 1, "offline": 1}), receipt.get("why"))
        self.assertEqual(receipt["fetchRun"]["door"]["served"], {"held": 1, "staged": 0, "upstream": 3})
        self.assertEqual(receipt["rounds"][0]["door"], {"paths": 4, "held": 1, "staged": 3, "notFound": 0})
        self.assertNotIn("/g/stage-one/1.0/stage-one-1.0.pom", fixture.Quiet.seen)
        self.assertEqual(sorted(f["path"] for f in receipt["bundle"]["files"] if f["path"].startswith("m2/g/") and not f["path"].endswith(".sha1")), NESTED[:3])

    def test_a_maven_is_pointed_at_the_door_by_settings_in_its_home_in_both_runs_and_a_door_may_listen_elsewhere(self):
        receipt = self.resolve(self.operation(door={"tools": ["maven"], "port": 18999}, task=self.task(FIXTURE_SETTINGS=1)))
        self.assertEqual((receipt["state"], receipt["starts"], receipt["fetchRun"]["exitedZero"]), ("ready", {"fetchRun": 1, "offline": 1}, True), receipt.get("why"))
        self.assertEqual(receipt["offline"]["network"]["door"]["address"], "http://127.0.0.1:18999/")

    def test_a_repository_that_is_gone_is_asked_for_at_its_stand_in_and_the_receipt_says_so(self):
        gone = "https://repo.gone.example/libs/"
        with unittest.mock.patch.dict(os.environ, {"ITL_FETCH_REPLACE": json.dumps({gone: self.url})}):
            receipt = self.resolve(self.operation(door={}, task=self.task(), repositories=[gone]))
        self.assertEqual((receipt["state"], receipt["replaced"]), ("ready", [{"repository": gone, "by": self.url}]), receipt.get("why"))
        self.assertEqual({f["source"] for f in receipt["fetchRun"]["fetched"] if f["phase"] == "the fetch run"}, {self.url + p[3:] for p in NESTED})


if __name__ == "__main__":
    unittest.main()
