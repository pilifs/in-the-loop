#!/usr/bin/env python3
"""Tests of what vouches for a file a door stages, and of the repositories a door answers for (jobs/door.py,
jobs/readiness.py), on the stand-in build tool and repository of jobs/test_door.py.

  python3 jobs/test_door_vouching.py

Until 2026-12-03 a door staged a file only when its repository served a `.sha1` beside it, and answered in Maven's
layout alone. Three real builds stopped on that (guided-java-pr-calibration-10): Gradle's own, whose dependency
verification asks for each `.asc`; gRPC's, whose settings name a repository that serves no checksum; and Gradle's
nightly baseline, which is in an Ivy repository. Each test here fails on the code before.
"""

import base64
import bz2
import hashlib
import http.server
import sys
import threading
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import door  # noqa: E402
import readiness  # noqa: E402
import test_door  # noqa: E402
import test_readiness as fixture  # noqa: E402

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402

# (Made up, in pieces: a signature packet's first octet and a body that is a signature of nothing.)
PACKET = bytes([0xC2, 0x0C]) + b"-".join([b"made", b"up", b"body"])


def armored(packets: bytes, name: bytes = b"SIGNATURE", headers: bytes = b"") -> bytes:
    return b"-----BEGIN PGP " + name + b"-----\n" + headers + b"\n" + base64.b64encode(packets) + b"\n=AbCd\n-----END PGP " + name + b"-----\n"


ARMOR = armored(PACKET)
JAR = "g/nested-tool/2.0/nested-tool-2.0.jar"


class WhatADoorIsToldAndSays(unittest.TestCase):
    OPERATION = {"schema": readiness.OPERATION, "describes": {"x": 1}, "level": "builds", "base": {"path": "/base"}, "task": {"steps": [{"run": "true"}]}}

    def test_an_ivy_repositorys_path_names_the_one_address_it_stands_for(self):
        self.assertEqual(door.ivy_address(".itl-ivy/https/services.example.org/dists/tool-9-bin.zip"), "https://services.example.org/dists/tool-9-bin.zip")
        # As Gradle joins a pattern that begins with a slash to an address that has no path.
        self.assertEqual(door.clean("/.itl-ivy/https/services.example.org//dists/tool-9-bin.zip"), ".itl-ivy/https/services.example.org/dists/tool-9-bin.zip")
        for other in ("g/a/1.0/a-1.0.pom", ".itl-ivy/ftp/host/x", ".itl-ivy/https/host", ".itl-ivy/https//x"):
            self.assertIsNone(door.ivy_address(other), other)
        self.assertEqual([door.signature(p) for p in ("g/a/1/a-1.jar.asc", "g/a/1/a-1.jar", "g/a/1/a-1.asc.jar")], [True, False, False])

    def test_an_operation_names_its_pins_its_ivy_repositories_and_a_tree_beside_its_base(self):
        sha = "ab" * 32
        good = {"tools": ["gradle"], "pins": [{"path": "com/x/r8/8.1/r8-8.1.pom", "sha256": sha}, {"url": "https://dist.example.org/n/tool-9-bin.zip", "sha512": sha * 2}],
                "ivy": ["https://dist.example.org/"], "held": [{"layout": "maven", "read": "/srv/produced/tree", "owns": True}]}
        operation = {**self.OPERATION, "reads": [{"path": "/srv/produced/tree", "sha256": sha}], "door": good}
        self.assertEqual(readiness.problems(operation), [])
        self.assertEqual(readiness.door_of(operation)["ivy"], ["https://dist.example.org/"])
        self.assertEqual(readiness.held_of(Path("/view"), operation), [{"layout": "maven", "path": "/srv/produced/tree", "owns": True}])
        self.assertIn({"url": "https://dist.example.org/", "for": "an Ivy repository"}, readiness.asks_of({**operation, "repositories": []}))
        self.assertNotEqual(readiness.key(operation), readiness.key({**operation, "door": {**good, "pins": good["pins"][:1]}}))      # a pin is part of what is asked
        for bad in ({"pins": [{"path": "../x.pom", "sha256": sha}]}, {"pins": [{"path": "x.pom", "sha256": "abc"}]}, {"pins": [{"path": "x.pom"}]},
                    {"pins": [{"path": "x.pom", "url": "https://h/x.pom", "sha256": sha}]}, {"ivy": ["ftp://dist.example.org/"]}, {"ivy": "https://dist.example.org/"}):
            self.assertIn("`door.", " ".join(readiness.problems({**self.OPERATION, "door": bad})), bad)
        # A tree beside the base is one of the operation's reads, with its digest: a folder nothing pins is not served as an input.
        for reads in ([], ["/srv/produced/tree"], [{"path": "/srv/elsewhere", "sha256": sha}]):
            self.assertIn("`door` is", " ".join(readiness.problems({**operation, "reads": reads})), reads)

    def test_a_repository_that_says_what_it_holds_is_asked_for_those_groups_alone(self):
        """Gradle #39630 asks CHAMP's repository for `io.usethesource` alone (a content filter); the door, which
        stands for every repository of the build, asked it for everything."""
        central, champ, google = "https://repo.example.org/maven2/", "https://releases.example.io/maven/", "https://dl.example.com/maven2"
        said = [{"repository": champ, "groups": ["io.usethesource"], "absent": [403]}, {"repository": google, "groups": ["com.android.tools", "com.android.databinding", "org.gradle:gradle-tooling-api"]}]
        operation = {**self.OPERATION, "repositories": [central, champ, google], "door": {"tools": ["gradle"], "content": said}}
        self.assertEqual(readiness.problems(operation), [])
        content = readiness.door_of(operation)["content"]
        self.assertEqual(content[champ], {"under": ["io/usethesource/"], "absent": [403]})
        every = [central, champ, google]
        for path, asked in (("io/usethesource/capsule/0.7.1/capsule-0.7.1.pom", [central, champ]), ("com/android/tools/r8/8.5.35/r8-8.5.35.pom", [central, google]),
                            ("com/android/tools/build/aapt2/9/aapt2-9.pom", [central, google]),        # a group under one it names
                            ("io/usethesourcex/a/1/a-1.pom", [central]), ("org/gradle/gradle-tooling-api/9.0/gradle-tooling-api-9.0.pom", [central, google]),    # one module of a group
                            ("org/gradle/gradle-tooling-api-builders/9.0/x.pom", [central]), ("org/gradle/kotlin/kotlin-dsl/6.7.11/kotlin-dsl-6.7.11.jar", [central])):
            self.assertEqual(readiness.holding(every, path, content), asked, path)
        self.assertEqual(readiness.holding(every, "any/path", {}), every)
        self.assertNotEqual(readiness.key(operation), readiness.key({**operation, "door": {"tools": ["gradle"]}}))      # it is part of what is asked
        # Its refusal reads as "not here" only for a status it names, from an address of its own.
        refused = readiness.Withheld("fetch", "repository-unavailable", "HTTP 403")
        refused.status = 403
        self.assertTrue(readiness.lacks(refused, champ + "io/usethesource/x.pom", content))
        self.assertFalse(readiness.lacks(refused, google + "/com/android/tools/x.pom", content))
        self.assertFalse(readiness.lacks(refused, central + "x.pom", content))
        refused.status = 500
        self.assertFalse(readiness.lacks(refused, champ + "io/usethesource/x.pom", content))
        for bad in ([{"repository": "https://elsewhere.example.org/", "groups": ["g"]}], [{"repository": champ, "groups": []}], [{"repository": champ, "groups": ["../x"]}],
                    [{"repository": champ, "groups": ["g"], "absent": [503]}], [{"repository": champ}], "io.usethesource"):
            self.assertIn("`door.content`", " ".join(readiness.problems({**operation, "door": {"tools": ["gradle"], "content": bad}})), bad)

    def test_a_signature_has_a_signatures_shape_or_is_not_staged_as_one(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.asc"
            # The forms repositories serve under `.asc`: armored as a signature; armored as a message with the signature
            # inside a compressed-data packet (as Bouncy Castle writes one: old format, of no stated length, stored or
            # deflated); and the packets themselves, in the new format or the old.
            old_format = bytes([0x89, 0x00, 0x0C]) + PACKET[2:]
            wrapped = [bytes([0xA3, 0]) + old_format, bytes([0xA3, 1]) + zlib.compress(old_format, wbits=-15), bytes([0xA3, 2]) + zlib.compress(PACKET),
                       bytes([0xC8, 0x40, 3]) + bz2.compress(PACKET)]
            for one in (ARMOR, armored(PACKET, b"MESSAGE", b"Version: BCPG v1.79\n"), ARMOR.replace(b"\n", b"\r\n"), PACKET, old_format,
                        *(armored(w, b"MESSAGE", b"Version: BCPG v1.79\n") for w in wrapped), wrapped[0]):
                path.write_bytes(one)
                self.assertIsNone(readiness.signature_shape(path), one[:40])
            for wrong, why in ((b"#!/bin/sh\necho not a signature\n", "does not begin with an OpenPGP packet"), (ARMOR + b"x" * readiness.SIGNATURE_LIMIT, "at most"),
                               (b"\xff\xfe binary", "not a signature packet (tag 63)"), (b"", "does not begin with an OpenPGP packet"),
                               (armored(bytes([0xC1, 0x0C]) + PACKET[2:], b"MESSAGE"), "not a signature packet (tag 1)"),      # an encrypted message is not one
                               (armored(bytes([0xA3, 1]) + zlib.compress(bytes([0xCB, 0x0C]) + PACKET[2:], wbits=-15), b"MESSAGE"), "inside its compressed data is not a signature packet (tag 11)"),
                               (bytes([0xA3, 2]) + b"not deflated", "compressed-data packet cannot be read"), (bytes([0xA3, 9]) + PACKET, "compressed-data packet cannot be read"),
                               (armored(PACKET).replace(base64.b64encode(PACKET), b"not base64 at all!"), "does not hold base64"),
                               (b"-----BEGIN PGP PUBLIC KEY BLOCK-----\n\n" + base64.b64encode(PACKET) + b"\n-----END PGP PUBLIC KEY BLOCK-----\n", "does not begin with an OpenPGP packet")):
                path.write_bytes(wrong)
                self.assertIn(why, readiness.signature_shape(path) or "taken as a signature", wrong[:40])

    def test_gradles_init_script_points_ivy_repositories_and_the_settings_scripts_own_class_path_at_the_door(self):
        """What the script does is shown by a real Gradle (9.9.2, against a loopback server that logs what it is asked,
        2026-12-03): an Ivy repository at https://HOST with the pattern /dists/[module]-[revision]-bin.zip asks
        /.itl-ivy/https/HOST/dists/..., and a `buildscript` class path of the settings script asks the door for its
        module where it had asked its own repository, past the door (gRPC's r8). Here: that the script still says both."""
        script = readiness.GRADLE_INIT
        self.assertIn("repository instanceof org.gradle.api.artifacts.repositories.IvyArtifactRepository", script)
        self.assertIn("new URI(door + '.itl-ivy/' + at.scheme + '/' + at.rawAuthority + (at.rawPath ?: ''))", script)
        self.assertIn("through(settings.buildscript.repositories)", script)
        self.assertEqual(door.clean("/" + ".itl-ivy/https/services.example.org" + "/dists/tool-9-bin.zip"), f"{door.IVY}/https/services.example.org/dists/tool-9-bin.zip")

    def test_a_tree_that_owns_its_folders_answers_alone_for_them(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "tree"
            (tree / "g/rebuilt/1.0-SNAPSHOT").mkdir(parents=True)
            (tree / "g/rebuilt/1.0-SNAPSHOT/rebuilt-1.0-SNAPSHOT.pom").write_text("<project>rebuilt here</project>\n")
            asked = []
            the_door = door.Door(staged=[], held=[{"layout": "maven", "path": str(tree), "owns": True}], upstream=lambda path: asked.append(path) or {"status": "absent"})
            self.assertEqual(the_door.find("g/rebuilt/1.0-SNAPSHOT/rebuilt-1.0-SNAPSHOT.pom")["from"], "held")
            # The index of a snapshot's builds, which a rebuilt one does not have: not here, and no repository is asked
            # (one that still serves some build of that version would hand the tool another input).
            self.assertEqual((the_door.find("g/rebuilt/1.0-SNAPSHOT/maven-metadata.xml")["status"], asked), (404, []))
            the_door.find("g/rebuilt/maven-metadata.xml")
            self.assertEqual(asked.pop(), "g/rebuilt/maven-metadata.xml")
            the_door.find("g/other/1.0/other-1.0.pom")
            self.assertEqual(asked, ["g/other/1.0/other-1.0.pom"])      # a folder the tree does not have is the repositories' to answer


class Vouched(fixture.NestedBuild):
    """A resolution behind a door, on the stand-in tool of jobs/test_door.py (its own tests are not run again here)."""
    task = test_door.BehindADoor.task
    nothing_published = test_door.BehindADoor.nothing_published

    def setUp(self):
        super().setUp()
        (self.cwd / "tool.py").write_text(test_door.TOOL)

    def also(self, *paths, **door_spec):
        self.asked = getattr(self, "asked", 0) + 1      # each resolution in a work folder of its own
        return self.resolve(self.operation(door=door_spec, task=self.task(FIXTURE_ALSO=",".join(paths))), n=self.asked)

    def staged(self, receipt, path):
        return next(f for f in receipt["bundle"]["files"] if f["path"] == f"m2/{path}")

    def test_a_signature_its_repository_serves_with_no_checksum_is_staged_for_the_build_to_check_and_its_digest_recorded(self):
        self.publish(JAR + ".asc", ARMOR, checksum=False)
        receipt = self.also(JAR + ".asc")
        self.assertEqual((receipt["state"], receipt["starts"]), ("ready", {"fetchRun": 1, "offline": 1}), receipt.get("why"))
        row = self.staged(receipt, JAR + ".asc")
        self.assertEqual((row["verifiedBy"], row["sha256"]), (readiness.BY_SIGNATURE, hashlib.sha256(ARMOR).hexdigest()))
        self.assertEqual(receipt["fetchRun"]["door"]["unverifiable"], [])
        # Asked for its `.sha1` alone, once: no question for a `.sha256` or `.sha512` of each of a build's signatures.
        self.assertEqual([p for p in fixture.Quiet.seen if ".asc" in p], [f"/{JAR}.asc", f"/{JAR}.asc.sha1"])

    def test_what_is_served_as_a_signature_and_is_not_one_is_never_staged(self):
        self.publish(JAR + ".asc", b"#!/bin/sh\necho anything at all\n", checksum=False)
        receipt = self.also(JAR + ".asc")
        self.assertEqual((receipt["state"], receipt["stage"], receipt["outcome"]), ("failed", "fetch", "unverifiable"))
        self.assertIn("served as a signature, and it is not an OpenPGP signature", receipt["why"])
        self.nothing_published(receipt)

    def test_a_file_with_a_sha256_beside_it_alone_is_vouched_for_by_that_and_the_sidecar_is_staged(self):
        data = b"a distribution its publisher serves with a .sha256 alone\n"
        self.publish("dists/tool-9.9-bin.zip", data, checksum=False)
        (self.repository / "dists/tool-9.9-bin.zip.sha256").write_text(hashlib.sha256(data).hexdigest() + "\n")
        receipt = self.also("dists/tool-9.9-bin.zip")
        self.assertEqual(receipt["state"], "ready", receipt.get("why"))
        self.assertEqual(self.staged(receipt, "dists/tool-9.9-bin.zip")["verifiedBy"], "the repository's sha256")
        self.assertEqual(Path(receipt["bundle"]["path"], "m2/dists/tool-9.9-bin.zip.sha256").read_text().split(), [hashlib.sha256(data).hexdigest()])
        # And one that is not what its .sha256 says is refused, as with a .sha1.
        (self.repository / "dists/other-1-bin.zip").write_bytes(b"changed on the way\n")
        (self.repository / "dists/other-1-bin.zip.sha256").write_text("0" * 64 + "\n")
        self.store = readiness.Store(self.dir / "store-2")
        refused = self.also("dists/other-1-bin.zip")
        self.assertEqual((refused["state"], refused["outcome"]), ("failed", "digest-mismatch"))

    def test_a_file_with_no_checksum_is_taken_by_the_digest_the_operation_pins_and_by_no_other(self):
        pom = b"<project>served by a repository with no checksum beside it</project>\n"
        self.publish("com/x/r8/8.1/r8-8.1.pom", pom, checksum=False)
        unpinned = self.also("com/x/r8/8.1/r8-8.1.pom")
        # Unpinned, it is withheld as before, and the reason names the digest a profile would pin.
        self.assertEqual((unpinned["state"], unpinned["outcome"]), ("failed", "unverifiable"))
        self.assertIn(hashlib.sha256(pom).hexdigest(), unpinned["why"])
        self.assertIn("door.pins", unpinned["why"])
        # Every such file of the resolution is in its receipt with its digest, so one withheld resolution is enough to pin them all.
        self.assertEqual(unpinned["unvouched"], [{"path": "com/x/r8/8.1/r8-8.1.pom", "url": self.url + "com/x/r8/8.1/r8-8.1.pom", "bytes": len(pom), "sha256": hashlib.sha256(pom).hexdigest()}])
        pinned = self.also("com/x/r8/8.1/r8-8.1.pom", pins=[{"path": "com/x/r8/8.1/r8-8.1.pom", "sha256": hashlib.sha256(pom).hexdigest()}])
        self.assertEqual(pinned["state"], "ready", pinned.get("why"))
        self.assertEqual(self.staged(pinned, "com/x/r8/8.1/r8-8.1.pom")["verifiedBy"], "the operation's sha256")
        wrong = self.also("com/x/r8/8.1/r8-8.1.pom", pins=[{"path": "com/x/r8/8.1/r8-8.1.pom", "sha256": "1" * 64}])
        self.assertEqual((wrong["state"], wrong["outcome"]), ("failed", "digest-mismatch"))
        self.assertIn("door.pins", wrong["why"])

    def test_a_published_checksum_of_an_empty_file_is_called_broken_and_still_vouches_for_nothing(self):
        """Maven Central has one for apache-resource-bundles 2, which stopped two setups of Avro on 2026-12-23."""
        pom = b"<project>whole, and its checksum was taken before it was written</project>\n"
        self.publish("com/x/bundles/2/bundles-2.pom", pom, checksum=False)
        (self.repository / "com/x/bundles/2/bundles-2.pom.sha1").write_text(hashlib.sha1(b"").hexdigest())
        refused = self.also("com/x/bundles/2/bundles-2.pom")
        self.assertEqual((refused["state"], refused["outcome"]), ("failed", "digest-mismatch"))
        self.assertIn("the published checksum is broken", refused["why"])
        self.assertIn(hashlib.sha256(pom).hexdigest(), refused["why"])

    def test_a_module_a_round_names_by_its_coordinates_is_taken_by_the_operations_pin_too(self):
        """gRPC #13083's first replay: the tool asked its own repository past the door, a round read the module's
        coordinates from its log, and the fetch by coordinates knew no pin."""
        pom = b"<project><packaging>pom</packaging><!-- served with no checksum beside it --></project>\n"
        self.publish("com/x/r8/8.1/r8-8.1.pom", pom, checksum=False)
        staging = self.dir / "staging-by-coordinates"
        with self.assertRaises(readiness.Withheld) as unpinned:
            readiness.fetch_coordinate(("com.x", "r8", "8.1"), [self.url], staging, "m2", [self.url], self.store)
        self.assertEqual(unpinned.exception.outcome, "unverifiable")
        got = readiness.fetch_coordinate(("com.x", "r8", "8.1"), [self.url], staging, "m2", [self.url], self.store,
                                         {"com/x/r8/8.1/r8-8.1.pom": {"path": "com/x/r8/8.1/r8-8.1.pom", "sha256": hashlib.sha256(pom).hexdigest()}})
        self.assertEqual([(f["path"], f["verifiedBy"]) for f in got], [("m2/com/x/r8/8.1/r8-8.1.pom", "the operation's sha256")])

    def test_a_repository_is_not_asked_outside_what_it_holds_and_its_403_for_a_file_it_lacks_reads_as_absent(self):
        asked = []

        class Forbids(http.server.BaseHTTPRequestHandler):       # as a bucket that may not be listed answers for a key it lacks
            def do_GET(self):
                asked.append(self.path)
                self.send_response(403)
                self.send_header("Content-Length", "0")
                self.end_headers()
            do_HEAD = do_GET

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Forbids)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        bucket = f"http://127.0.0.1:{server.server_address[1]}/"
        repositories, staging = [bucket, self.url], self.dir / "staging-content"
        fetch = lambda coordinate, content=None: readiness.fetch_coordinate(coordinate, repositories, staging, "m2", repositories, self.store, None, content)   # noqa: E731
        # As it was: a module no repository has reads as a repository that could not be asked, whatever the module.
        with self.assertRaises(readiness.Withheld) as before:
            fetch(("org.plugins", "marker", "1.0"))
        self.assertEqual((before.exception.outcome, len(asked)), ("repository-unavailable", 1))
        operation = {"repositories": repositories, "door": {"tools": [], "content": [{"repository": bucket, "groups": ["io.held"], "absent": [403]}]}}
        content = readiness.door_of(operation)["content"]
        del asked[:]
        with self.assertRaises(readiness.Withheld) as outside:
            fetch(("org.plugins", "marker", "1.0"), content)
        self.assertEqual((outside.exception.outcome, asked), ("absent", []))                  # the bucket is not asked at all
        with self.assertRaises(readiness.Withheld) as inside:
            fetch(("io.held.sub", "lib", "2.0"), content)
        self.assertEqual((inside.exception.outcome, asked), ("absent", ["/io/held/sub/lib/2.0/lib-2.0.pom"]))
        self.assertIn("HTTP 403", inside.exception.why)                                        # and the reason keeps what it answered
        # A repository that names no such status is still one that could not be asked.
        unnamed = readiness.door_of({**operation, "door": {"tools": [], "content": [{"repository": bucket, "groups": ["io.held"]}]}})["content"]
        with self.assertRaises(readiness.Withheld) as still:
            fetch(("io.held.sub", "lib", "2.0"), unnamed)
        self.assertEqual(still.exception.outcome, "repository-unavailable")
        # What the main repository has is taken from it, the bucket's refusal on the way notwithstanding.
        pom = b"<project><packaging>pom</packaging></project>\n"
        self.publish("io/held/tool/1.0/tool-1.0.pom", pom)
        self.assertEqual([f["source"] for f in fetch(("io.held", "tool", "1.0"), content)], [self.url + "io/held/tool/1.0/tool-1.0.pom"])

    def test_an_ivy_repositorys_file_is_asked_of_that_repository_alone_when_the_operation_names_it(self):
        data = b"a nightly distribution, in an Ivy repository\n"
        self.publish("ivy/dists-snapshots/tool-9.9.0-20261024023353-bin.zip", data, checksum=False)
        (self.repository / "ivy/dists-snapshots/tool-9.9.0-20261024023353-bin.zip.sha256").write_text(hashlib.sha256(data).hexdigest() + "\n")
        host = self.url.removeprefix("http://").rstrip("/")
        # As the build tool asks once its Ivy repository is pointed at the door: under the folder that names the repository.
        path = f".itl-ivy/http/{host}/ivy/dists-snapshots/tool-9.9.0-20261024023353-bin.zip"
        unnamed = self.also(path)
        self.assertEqual((unnamed["state"], unnamed["stage"], unnamed["outcome"]), ("failed", "fetch", "unnamed-repository"))
        self.assertIn(f"{self.url}ivy/dists-snapshots/tool-9.9.0-20261024023353-bin.zip", unnamed["why"])
        self.assertIn("door.ivy", unnamed["why"])
        self.assertNotIn("/ivy/dists-snapshots/tool-9.9.0-20261024023353-bin.zip", fixture.Quiet.seen)      # nobody was asked
        named = self.also(path, ivy=[self.url + "ivy/"])
        self.assertEqual((named["state"], named["starts"]), ("ready", {"fetchRun": 1, "offline": 1}), named.get("why"))
        row = self.staged(named, path)
        self.assertEqual((row["verifiedBy"], row["source"]), ("the repository's sha256", f"{self.url}ivy/dists-snapshots/tool-9.9.0-20261024023353-bin.zip"))
        # The Maven repositories were not asked for an Ivy repository's path.
        self.assertEqual([p for p in fixture.Quiet.seen if ".itl-ivy" in p], [])

    def test_a_prepared_tree_beside_the_base_is_served_ahead_of_every_repository_for_the_folders_it_has(self):
        tree = self.dir / "produced/tree"
        (tree / "g/stage-one/1.0").mkdir(parents=True)
        (tree / "g/stage-one/1.0/stage-one-1.0.pom").write_text("<project>rebuilt here, not the repository's</project>\n")
        digest = readiness.read_digest(tree)[0]
        receipt = self.resolve(self.operation(reads=[str(self.dir / "toolchain"), {"path": str(tree), "sha256": digest}],
                                              door={"held": [{"layout": "maven", "read": str(tree), "owns": True}]},
                                              task=self.task(FIXTURE_OPTIONAL="g/stage-one/1.0/maven-metadata.xml")))
        self.assertEqual((receipt["state"], receipt["starts"]), ("ready", {"fetchRun": 1, "offline": 1}), receipt.get("why"))
        self.assertEqual(receipt["fetchRun"]["door"]["served"]["held"], 1)
        self.assertEqual([p for p in fixture.Quiet.seen if "stage-one" in p], [])      # neither its file nor the index it lacks was asked of a repository
        self.assertEqual((self.cwd / "..").resolve(), self.dir)
        self.assertNotIn("m2/g/stage-one/1.0/stage-one-1.0.pom", [f["path"] for f in receipt["bundle"]["files"]])

    def test_a_folder_a_task_made_for_another_to_read_is_kept_by_its_digest_once_the_task_is_ready(self):
        (self.cwd / "make.sh").write_text('mkdir -p "$ITL_READINESS_OUT/made/g/rebuilt/1.0-SNAPSHOT" && '
                                          'echo "<project>rebuilt</project>" > "$ITL_READINESS_OUT/made/g/rebuilt/1.0-SNAPSHOT/rebuilt-1.0-SNAPSHOT.pom"\n')
        task = {"steps": [{"name": "build", "run": "python3 tool.py nested"}, {"name": "make", "run": "bash make.sh"}], "env": {}}
        receipt = self.resolve(self.operation(door={}, task=task, outputs=[{"path": "built.txt"}, {"path": "made", "tree": True}]))
        self.assertEqual(receipt["state"], "ready", receipt.get("why"))
        tree = next(row["tree"] for row in receipt["offline"]["outputs"] if row.get("tree"))
        kept = Path(tree["kept"])
        self.assertEqual((kept, tree["files"]), (self.store.produced(tree["sha256"]), 1))
        self.assertEqual(readiness.read_digest(kept)[0], tree["sha256"])
        self.assertEqual(oct((kept / "g/rebuilt/1.0-SNAPSHOT/rebuilt-1.0-SNAPSHOT.pom").stat().st_mode & 0o777), "0o444")
        # A task that leaves no such folder is not ready: the tree another task would read is part of what it promised.
        self.store = readiness.Store(self.dir / "store-2")
        missing = self.resolve(self.operation(door={}, task=self.task(), outputs=[{"path": "built.txt"}, {"path": "made", "tree": True}]), n=2)
        self.assertEqual((missing["state"], missing["stage"], missing["outcome"]), ("failed", "outputs", "output-mismatch"))


if __name__ == "__main__":
    unittest.main()
