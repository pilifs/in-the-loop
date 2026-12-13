#!/usr/bin/env python3
"""The steps of the setup of llm-dlc/loops/proof-follow-ups-brief.md: one script, a step a call.

    python3 -I verification/setups/proof-follow-ups/step.py CASE STEP

Run by a readiness operation (jobs/readiness.py), in its sandbox: the work tree is this repository at the commit
that holds the request, `$ITL_READINESS_OUT` is where the step writes what lasts, and the mirrors, JDKs and tool
trees are read at the paths the request names. Behind the operation's door Maven reads the settings the door laid
in the step's home (`$ITL_READINESS_MAVEN_SETTINGS`) and Ivy is pointed at the door's address
(`$ITL_READINESS_DOOR`) by a settings file of the step's own, so both fetch through the door in the fetch run and
are answered from what was staged in every run after it.

What a step checks it writes as a JUnit report under `$ITL_READINESS_OUT/reports/PART/`, one test case a check, and
as JSON beside it, so that the receipt counts checks that ran and a reader sees what each found. Upstream tests run
by a step keep their own reports beside them. The steps prepare and observe inputs. They state no claim, write no
assertion of the proof work, run no prover and observe none of the brief's witnesses (Codec's 16-byte boundary,
lz4's high-nibble view, Jackson's 2^53+1 and Long.MAX_VALUE+1 readbacks): those are the domain run's.

The helpers follow verification/setups/formal-verification-opportunities/step.py, whose receipts this setup reuses.

Standard library only.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HOME = Path("~").expanduser()
MIRRORS = HOME / ".cache/in-the-loop/git-mirrors"
J21 = HOME / ".sdkman/candidates/java/21.0.13.0+9-tem"
J8 = HOME / ".sdkman/candidates/java/8.0.512.0+9-tem"
MVN = HOME / ".sdkman/candidates/maven/3.10.0/bin/mvn"
KEYRING = HOME / ".cache/in-the-loop/beyond-jbmc/gnupg/pubring.kbx"
CENTRAL_SIGS = HOME / ".cache/in-the-loop/beyond-jbmc/keys/central"
OUT = Path(os.environ.get("ITL_READINESS_OUT") or "out").resolve()
REPO = Path.cwd()
HERE = "verification/setups/proof-follow-ups"
JAVA = REPO / HERE / "java"
DEPENDENCY_PLUGIN = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1"

# Commons Codec: the two releases of the stripe boundary, their source pins, the upstream repair, and the JAR
# digests the beyond-JBMC setup checked against Central's checksums and signatures
# (llm-dlc/loops/beyond-jbmc-java-change-verification-campaign-setup.md, Released artifacts).
CODEC = {"1.13": {"commit": "beafa49f88be397f89b78d125d2c7c52b0114006", "junit": "4.12",
                  "jar": "61f7a3079e92b9fdd605238d0295af5fd11ac411a0a0af48deace1f6c5ffa072"},
         "1.14": {"commit": "af7b94750e2178b8437d9812b28e36ac87a455f2", "junit": "4.12",
                  "jar": "a128e4f93fabe5381ded64cf2873019e06030b718eb43ceeae0b0e5d17ad33e9"}}
CODEC_REPAIR = "33491ff84299cc1a48031fba066e6e69f21e1861"
CODEC_MAIN = "src/main/java/org/apache/commons/codec/digest/XXHash32.java"
CODEC_TEST = "src/test/java/org/apache/commons/codec/digest/XXHash32Test.java"
SCALAR = "examples/649-lz4-streaming-xxh32/adapter/streams/Scalar32.java"

# lz4-java #181: the proposal's merge base, the mask-only intermediate revision and the submitted head; the 1.8.0
# release, whose linux/amd64 JNI library is kept beside them for comparison (each pin commits its own under
# src/resources, which the build packs, and the JNI sources, the submodule, the templates, the tests and the
# resources are the same trees at 1.8.0 and at all three pins); Ant as the release was built with, and Ivy as the
# build names it.
LZ4 = {"base": "a9c1b3a7d51115694ecee0976884f91cf9053d5a", "mask": "0c20de6d7951ca8c756ce1b4ef17ce08fa8ad15a",
       "head": "d0106013a0e28ad9b8b70216ff8939ffceddc904"}
LZ4_CHANGED = {("base", "mask"): ["net/jpountz/xxhash/StreamingXXHash32"],
               ("mask", "head"): ["net/jpountz/lz4/LZ4BlockInputStream", "net/jpountz/lz4/LZ4BlockOutputStream"]}
LZ4_RELEASE = ("1.8.0", "d74a3334fb35195009b338a951f918203d6bbca3d1d359033dc33edd1cadc9ef")
LZ4_NATIVE = "net/jpountz/util/linux/amd64/liblz4-java.so"
LZ4_TESTS = ["net.jpountz.xxhash.XXHash32Test", "net.jpountz.xxhash.XXHashFactoryTest", "net.jpountz.lz4.LZ4BlockStreamingTest"]
LZ4_SEED = "5EED0181"
# The upstream tests that fail on a side, as the first resolution at the corrected step observed them, in its fetch run
# and its offline run alike (J17): none at the base and the mask-only revision; two block-stream tests at the submitted
# head, both "Stream is corrupted" from LZ4BlockInputStream.refill. Held here so that any change shows; what they mean
# is the proof work's.
LZ4_FAILING = {"head": ["net.jpountz.lz4.LZ4BlockStreamingTest.testConcatenationOfSerializedStreams",
                        "net.jpountz.lz4.LZ4BlockStreamingTest.testDoubleClose"]}
ANT = [("org.apache.ant", "ant-launcher", "1.9.15"), ("org.apache.ant", "ant", "1.9.15"), ("org.apache.ivy", "ivy", "2.5.0")]

# Jackson Core: the two releases the brief binds (their tag commits) and the dated 2.x tip; the upstream tests run
# on the tip (the 1818 landed test, and the number tests of the getters the brief reads).
JACKSON = {"2.22.4": "822b0a05a510871cb4d836fa36142c60f4501b9a", "2.23.0": "c2c637f03b61e2e27c9525c20c3365b7737792ef"}
JACKSON_TIP = "b144204f3e9055befe003246b4c5722e5f17cc5c"
JACKSON_TIP_TESTS = ["NumberDeferredAccess1814Test", "NumberCoercionTest", "NumberOverflowTest", "NumberBigDecimalOverflow1828Test"]
JACKSON_CONTROL = "BIG_INTEGER,true,123456789012345678901234567890"
JACKSON_MAIN = "src/main/java/com/fasterxml/jackson/core/base/ParserBase.java"


class Stop(Exception):
    pass


# ------------------------------------------------------------------------------------------------------- helpers

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def run(argv, cwd=None, env=None, timeout=3600, log=None, check=True) -> subprocess.CompletedProcess:
    print("+", " ".join(str(a) for a in argv), flush=True)
    done = subprocess.run([str(a) for a in argv], cwd=cwd, env=env, timeout=timeout, capture_output=True, text=True)
    text = done.stdout + ("\n" + done.stderr if done.stderr else "")
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(text)
    print("\n".join(text.splitlines()[-60:]), flush=True)
    if check and done.returncode:
        raise Stop(f"{Path(str(argv[0])).name} exited {done.returncode}")
    return done


def jenv(jdk: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "MAVEN_OPTS", "CLASSPATH")}
    env.update(JAVA_HOME=str(jdk), PATH=f"{jdk}/bin:{env.get('PATH', '/usr/bin:/bin')}")
    return env


def release_of(jdk: Path) -> str:
    said = {}
    for line in (jdk / "release").read_text().splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            said[k] = v.strip('"')
    found = said.get("JAVA_RUNTIME_VERSION") or said.get("JAVA_VERSION")
    if not found:
        raise Stop(f"{jdk}/release names no version")
    return found


def work() -> Path:
    path = REPO / ".pfu-work"
    path.mkdir(exist_ok=True)
    return path


def door() -> str:
    url = os.environ.get("ITL_READINESS_DOOR")
    if not url:
        raise Stop("no door: this step runs in a readiness operation whose door is Maven's")
    return url.rstrip("/") + "/"


def mvn(args, cwd, jdk=J21, log=None, timeout=3600, repo=None):
    settings = os.environ.get("ITL_READINESS_MAVEN_SETTINGS")
    argv = [MVN, "-B", "--no-transfer-progress", f"-Dmaven.repo.local={repo or (work() / 'm2')}"]
    argv += ["-s", settings] if settings else ["-o"]
    return run(argv + list(args), cwd=cwd, env={**jenv(jdk), "MAVEN_OPTS": "-Xmx1g"}, log=log, timeout=timeout)


def checkout(mirror: Path, revision: str, tree: Path) -> None:
    """A pinned revision into a repository of the step's own, fetched by its id at depth 1 from the mirror: the one
    checkout that works in the sandbox (jobs/case_task.py, `checkout`)."""
    if tree.exists():
        shutil.rmtree(tree)
    run(["git", "-c", "init.defaultBranch=pin", "init", "-q", tree])
    run(["git", "-C", tree, "fetch", "-q", "--no-tags", "--depth=1",
         "--upload-pack=git -c uploadpack.allowAnySHA1InWant=true upload-pack", mirror, revision])
    run(["git", "-C", tree, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "FETCH_HEAD"])
    head = run(["git", "-C", tree, "rev-parse", "HEAD"]).stdout.strip()
    if head != revision:
        raise Stop(f"HEAD is {head}, not {revision}")


def show(mirror: Path, revision: str, path: str) -> bytes:
    done = subprocess.run(["git", "-C", str(mirror), "show", f"{revision}:{path}"], capture_output=True)
    if done.returncode:
        raise Stop(f"{path} is not at {revision} in {mirror}: {done.stderr.decode(errors='replace').strip()[:200]}")
    return done.stdout


def is_ancestor(mirror: Path, older: str, newer: str) -> bool:
    return subprocess.run(["git", "-C", str(mirror), "merge-base", "--is-ancestor", older, newer]).returncode == 0


def fetch_artifact(coordinates: str, into: Path, log: Path) -> Path:
    """One artifact of a repository, through the door (Maven's dependency plugin, no project). `coordinates` is
    group:artifact:version[:packaging[:classifier]]."""
    into.mkdir(parents=True, exist_ok=True)
    mvn([f"{DEPENDENCY_PLUGIN}:copy", f"-Dartifact={coordinates}", f"-DoutputDirectory={into}", "-Dmdep.overWriteIfNewer=true"],
        cwd=work(), log=log)
    group, artifact, version, *rest = coordinates.split(":")
    packaging = rest[0] if rest else "jar"
    classifier = f"-{rest[1]}" if len(rest) > 1 else ""
    got = into / f"{artifact}-{version}{classifier}.{packaging}"
    if not got.is_file():
        raise Stop(f"{coordinates}: the dependency plugin left no {got.name}")
    return got


def gpgv(payload: Path, signature: Path) -> dict:
    """A detached signature checked with gpgv against the one keyring the beyond-JBMC setup retained, and no other."""
    if not signature.is_file():
        return {"state": "missing"}
    empty = work() / "gnupg-empty"
    empty.mkdir(exist_ok=True)
    done = subprocess.run(["gpgv", "--status-fd", "1", "--keyring", str(KEYRING), str(signature), str(payload)],
                          capture_output=True, text=True, env={**os.environ, "GNUPGHOME": str(empty)})
    status = done.stdout
    for mark in ("GOODSIG", "BADSIG", "EXPKEYSIG", "REVKEYSIG", "ERRSIG", "NO_PUBKEY"):
        found = re.search(rf"^\[GNUPG:\] {mark} (\S+)(.*)$", status, re.M)
        if found:
            fpr = re.search(r"^\[GNUPG:\] VALIDSIG (\S+)", status, re.M)
            state = {"GOODSIG": "verified", "BADSIG": "failed", "ERRSIG": "not-checked", "NO_PUBKEY": "not-checked"}.get(mark, "not-checked")
            return {"state": state, "mark": mark, "key": found.group(1), "who": found.group(2).strip(),
                    **({"fingerprint": fpr.group(1)} if fpr else {})}
    return {"state": "failed", "why": (done.stderr or status).strip()[:300]}


def same_text(released: bytes, pinned: bytes) -> tuple[bool, str]:
    """A released sources file against the pin's: byte for byte, or with CRLF read as LF (a release made from a
    Windows checkout: Codec 1.14, formal-verification-opportunities J10). Any other difference fails."""
    lf = lambda data: data.replace(b"\r\n", b"\n")
    exact = released == pinned
    text = lf(released) == lf(pinned)
    crlf = released.count(b"\r\n")
    return exact or text, (f"{'exact' if exact else 'line endings only' if text else 'differs'}: released "
                           f"{hashlib.sha256(released).hexdigest()} ({crlf} CRLF), pin {hashlib.sha256(pinned).hexdigest()}")


def jar_members(jar: Path, prefix: str = "") -> dict:
    with zipfile.ZipFile(jar) as z:
        return {i.filename: hashlib.sha256(z.read(i)).hexdigest() for i in sorted(z.infolist(), key=lambda i: i.filename)
                if not i.is_dir() and i.filename.startswith(prefix)}


def tar_folder(folder: Path, into: Path) -> dict:
    """A folder as one tar whose bytes depend on the files alone (sorted, no times, no owners), with each file's digest."""
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    listing = {}
    into.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(into, "w", format=tarfile.PAX_FORMAT) as t:
        for p in files:
            data = p.read_bytes()
            rel = p.relative_to(folder).as_posix()
            listing[rel] = hashlib.sha256(data).hexdigest()
            info = tarfile.TarInfo(rel)
            info.size, info.mtime, info.mode, info.uid, info.gid, info.uname, info.gname = len(data), 0, 0o644, 0, 0, "", ""
            t.addfile(info, io.BytesIO(data))
    return {"file": into.relative_to(OUT).as_posix(), "sha256": sha256_file(into), "files": listing}


def junit_counts(folder: Path) -> dict:
    tests = failures = errors = skipped = 0
    for x in folder.glob("TEST-*.xml"):
        root = ET.parse(x).getroot()
        tests += int(root.get("tests", 0))
        failures += int(root.get("failures", 0))
        errors += int(root.get("errors", 0))
        skipped += int(root.get("skipped", 0))
    return {"tests": tests, "failures": failures, "errors": errors, "skipped": skipped}


def failing_tests(folder: Path) -> list[str]:
    found = []
    for x in sorted(folder.glob("TEST-*.xml")):
        for case in ET.parse(x).getroot().iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                found.append(f"{case.get('classname')}.{case.get('name')}")
    return sorted(found)


def last_json(text: str) -> dict:
    for line in reversed(text.strip().splitlines()):
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                return {}
    return {}


class Report:
    """Checks, each a test case of one JUnit report, and the facts beside them as JSON."""

    def __init__(self, part: str):
        self.part, self.cases, self.facts, self.started = part, [], {}, time.time()

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.cases.append((name, bool(ok), detail))
        print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""), flush=True)
        return ok

    def write(self) -> bool:
        folder = OUT / "reports" / self.part
        folder.mkdir(parents=True, exist_ok=True)
        failed = [c for c in self.cases if not c[1]]
        rows = []
        for name, ok, detail in self.cases:
            body = "" if ok else f"<failure message={quoteattr(detail[:500])}/>"
            out = f"<system-out>{escape(detail[:2000])}</system-out>" if detail else ""
            rows.append(f'  <testcase classname={quoteattr("setup." + self.part)} name={quoteattr(name)} time="0">{body}{out}</testcase>')
        xml = (f'<?xml version="1.0" encoding="UTF-8"?>\n<testsuite name={quoteattr("setup." + self.part)} tests="{len(self.cases)}" '
               f'failures="{len(failed)}" errors="0" skipped="0" time="{time.time() - self.started:.1f}">\n' + "\n".join(rows) + "\n</testsuite>\n")
        (folder / f"TEST-setup.{self.part}.xml").write_text(xml)
        (OUT / f"{self.part}.json").write_text(json.dumps({"part": self.part, "checks": [{"name": n, "passed": o, "detail": d} for n, o, d in self.cases],
                                                           **self.facts}, indent=2) + "\n")
        return not failed

    def guard(self, body) -> None:
        try:
            body(self)
        except (Stop, subprocess.TimeoutExpired, OSError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError) as e:
            self.check("part-completed", False, f"{type(e).__name__}: {e}")


# ------------------------------------------------------------------------------------------------- codec-xxh32

def codec_release(report: Report, version: str) -> None:
    """One release of Commons Codec: its signed JAR and sources from Central through the door, held to the digests the
    beyond-JBMC setup checked; the XXHash32 source of the release against its pin; the JAR's whole class inventory;
    the release's own XXHash32Test run on the released JAR; and the smoke against example 649's scalar."""
    pin = CODEC[version]
    mirror = MIRRORS / "commons-codec-full.git"
    got = OUT / "codec" / version
    jar = fetch_artifact(f"commons-codec:commons-codec:{version}", got, OUT / f"logs/codec-{version}-jar.log")
    sources = fetch_artifact(f"commons-codec:commons-codec:{version}:jar:sources", got, OUT / f"logs/codec-{version}-sources.log")
    digest = sha256_file(jar)
    report.check(f"jar-{version}-digest", digest == pin["jar"], f"{digest} (expected {pin['jar']})")
    kept = CENTRAL_SIGS / f"commons-codec/commons-codec/{version}"
    sigs = {"jar": gpgv(jar, kept / f"commons-codec-{version}.jar.asc"), "sources": gpgv(sources, kept / f"commons-codec-{version}-sources.jar.asc")}
    report.check(f"jar-{version}-signature", sigs["jar"]["state"] == "verified", json.dumps(sigs["jar"]))
    report.check(f"sources-{version}-signature", sigs["sources"]["state"] != "failed", json.dumps(sigs["sources"]))
    with zipfile.ZipFile(sources) as z:
        released_source = z.read("org/apache/commons/codec/digest/XXHash32.java")
    pinned_source = show(mirror, pin["commit"], CODEC_MAIN)
    ok, detail = same_text(released_source, pinned_source)
    report.check(f"sources-{version}-xxhash32-equals-pin", ok, detail)
    repaired = is_ancestor(mirror, CODEC_REPAIR, pin["commit"])
    report.check(f"{version}-repair-{CODEC_REPAIR[:8]}-{'included' if version == '1.14' else 'absent'}",
                 repaired == (version == "1.14"), f"upstream repair is {'an' if repaired else 'not an'} ancestor of {pin['commit'][:12]}")
    inventory = jar_members(jar)
    (got / "inventory.json").write_text(json.dumps({"jar": jar.name, "sha256": digest, "entries": inventory}, indent=1) + "\n")
    subject = {k: v for k, v in inventory.items() if k.startswith("org/apache/commons/codec/digest/XXHash32")}
    report.check(f"{version}-jar-has-xxhash32", "org/apache/commons/codec/digest/XXHash32.class" in subject, json.dumps(subject))
    keep = got / "upstream"
    keep.mkdir(parents=True, exist_ok=True)
    (keep / "XXHash32.java").write_bytes(pinned_source)
    (keep / "XXHash32Test.java").write_bytes(show(mirror, pin["commit"], CODEC_TEST))

    # The release's own XXHash32Test, on the released JAR, with the test resources of its own commit.
    tree = work() / f"codec-src-{version}"
    checkout(mirror, pin["commit"], tree)
    project = work() / f"codec-test-{version}"
    shutil.rmtree(project, ignore_errors=True)
    (project / "src/test/java/org/apache/commons/codec/digest").mkdir(parents=True)
    shutil.copy2(tree / CODEC_TEST, project / CODEC_TEST)
    shutil.copytree(tree / "src/test/resources", project / "src/test/resources")
    (project / "pom.xml").write_text(f"""<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>setup.pfu</groupId><artifactId>codec-{version}-xxhash32</artifactId><version>0</version>
  <properties><maven.compiler.release>8</maven.compiler.release><project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
  <dependencies>
    <dependency><groupId>commons-codec</groupId><artifactId>commons-codec</artifactId><version>{version}</version></dependency>
    <dependency><groupId>junit</groupId><artifactId>junit</artifactId><version>{pin['junit']}</version><scope>test</scope></dependency>
  </dependencies>
  <build><plugins>
    <plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-compiler-plugin</artifactId><version>3.13.0</version></plugin>
    <plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-surefire-plugin</artifactId><version>3.5.2</version></plugin>
    <plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-resources-plugin</artifactId><version>3.3.1</version></plugin>
  </plugins></build>
</project>
""")
    done = mvn(["test", "-Dtest=XXHash32Test", "-Dsurefire.failIfNoSpecifiedTests=false"], cwd=project,
               log=OUT / f"logs/codec-{version}-test.log", timeout=1800)
    reports = OUT / "reports" / f"upstream-codec-{version}"
    reports.mkdir(parents=True, exist_ok=True)
    for x in (project / "target/surefire-reports").glob("TEST-*.xml"):
        shutil.copy2(x, reports / x.name)
    counts = junit_counts(reports)
    report.check(f"upstream-xxhash32test-{version}-ran", done.returncode == 0 and counts["tests"] > 0 and not counts["failures"] + counts["errors"],
                 json.dumps(counts))

    # The smoke: the released subject against example 649's independent scalar, on JDK 21.
    classes = work() / f"codec-smoke-{version}"
    shutil.rmtree(classes, ignore_errors=True)
    (classes / "src/streams").mkdir(parents=True)
    shutil.copy2(REPO / SCALAR, classes / "src/streams/Scalar32.java")
    shutil.copy2(JAVA / "streams/CodecXxh32Smoke.java", classes / "src/streams/CodecXxh32Smoke.java")
    env = jenv(J21)
    run([J21 / "bin/javac", "--release", "8", "-d", classes / "out", "-cp", jar,
         classes / "src/streams/Scalar32.java", classes / "src/streams/CodecXxh32Smoke.java"], env=env, log=OUT / f"logs/codec-{version}-javac.log")
    smoke = run([J21 / "bin/java", "-cp", f"{classes / 'out'}:{jar}", "streams.CodecXxh32Smoke"], env=env, check=False,
                log=OUT / f"logs/codec-{version}-smoke.log")
    seen = last_json(smoke.stdout)
    report.check(f"{version}-smoke-ran", smoke.returncode == 0 and bool(seen), f"exit {smoke.returncode}")
    for name, ok in sorted((seen.get("checks") or {}).items()):
        report.check(f"{version}-{name}", ok is True)
    subject_origin = ((seen.get("origins") or {}).get("subject") or {}).get("location", "")
    report.check(f"{version}-subject-loaded-from-released-jar", subject_origin.rstrip("/") in (jar.resolve().as_uri(), "file:" + str(jar.resolve())),
                 subject_origin)
    held = got / "classes/streams"
    held.mkdir(parents=True, exist_ok=True)
    for c in (classes / "out/streams").glob("*.class"):
        shutil.copy2(c, held / c.name)
    (got / "classes/Scalar32.java").write_bytes((REPO / SCALAR).read_bytes())
    report.facts.update(release=version, commit=pin["commit"], repairIncluded=repaired,
                        jar={"file": f"codec/{version}/{jar.name}", "sha256": digest, "entries": len(inventory), "inventory": f"codec/{version}/inventory.json"},
                        sources={"file": f"codec/{version}/{sources.name}", "sha256": sha256_file(sources)}, signatures=sigs,
                        subjectMembers=subject, upstreamTests={"class": "org.apache.commons.codec.digest.XXHash32Test", "commit": pin["commit"], **counts},
                        orderedClasspath=["smoke classes (streams.CodecXxh32Smoke, streams.Scalar32)", f"commons-codec-{version}.jar"],
                        smoke={"source": f"{HERE}/java/streams/CodecXxh32Smoke.java", "sha256": sha256_file(JAVA / "streams/CodecXxh32Smoke.java"),
                               "scalar": SCALAR, "scalarSha256": sha256_file(REPO / SCALAR), "javac": release_of(J21), "release": 8,
                               "classes": {c.name: sha256_file(c) for c in sorted(held.glob("*.class"))},
                               "java": seen.get("java"), "observed": seen.get("observed"), "origins": seen.get("origins"),
                               "leftOut": "a total of exactly 16 bytes (the 1.13 finalizer's boundary): the proof work's witness"})


def codec_both(_report: Report) -> None:
    for version in CODEC:
        part = Report(f"codec-{version}")
        part.guard(lambda r: codec_release(r, version))
        if not part.write():
            raise Stop(f"codec {version} failed")


# --------------------------------------------------------------------------------------------------- lz4-pr181

def ant_home() -> Path:
    """Ant 1.9.15 (the release's own) and Ivy 2.5.0 (the version the build names), from Central through the door."""
    home = work() / "ant"
    lib = home / "lib"
    shutil.rmtree(home, ignore_errors=True)
    lib.mkdir(parents=True)
    for group, artifact, version in ANT:
        fetch_artifact(f"{group}:{artifact}:{version}", lib, OUT / f"logs/ant-{artifact}.log")
    return home


def ivy_settings(cache: Path) -> Path:
    path = work() / "ivysettings.xml"
    path.write_text(f"""<ivysettings>
  <settings defaultResolver="door"/>
  <caches defaultCacheDir="{cache}" useOrigin="false"/>
  <resolvers>
    <ibiblio name="door" m2compatible="true" usepoms="true" root="{door()}"/>
  </resolvers>
</ivysettings>
""")
    return path


def lz4_side(report: Report, side: str, home: Path, natives: Path) -> dict:
    """One pin of lz4-java #181, built by its own Ant build without the JNI step, its generated Java sources and its
    runtime archive kept (with the JNI library the pin commits under src/resources, which the build packs), its
    upstream streaming, factory and block-stream tests run on that JAR alone, and the providers it selects recorded."""
    commit = LZ4[side]
    tree = work() / f"lz4-{side}"
    checkout(MIRRORS / "lz4-java.git", commit, tree)
    cache = work() / f"ivy-cache-{side}"
    shutil.rmtree(cache, ignore_errors=True)
    settings = ivy_settings(cache)
    env = jenv(J8)
    run([J8 / "bin/java", f"-Dant.home={home}", "-cp", home / "lib/ant-launcher-1.9.15.jar", "org.apache.tools.ant.launch.Launcher",
         "-noinput", "-buildfile", tree / "build.xml", f"-Divy.settings.file={settings}", f"-Divy.default.ivy.user.dir={work() / 'ivy-home'}",
         "-Dskip.jni=true", "-Dprop.compile.tests.classpath=compile.tests.classpath", "jar", "compile-tests"], cwd=tree, env=env, log=OUT / f"logs/lz4-{side}-ant.log", timeout=1800)
    built = tree / "dist/lz4-java.jar"
    report.check(f"{side}-jar-built", built.is_file())
    keep = OUT / "lz4" / side
    keep.mkdir(parents=True, exist_ok=True)
    jar = keep / f"lz4-java-{side}.jar"
    shutil.copy2(built, jar)
    inventory = jar_members(jar)
    (keep / "inventory.json").write_text(json.dumps({"jar": jar.name, "sha256": sha256_file(jar), "commit": commit, "entries": inventory}, indent=1) + "\n")
    # lz4-java commits its JNI libraries under src/resources, and the build's jar target packs them: the native
    # provider of each side is the pin's own committed file, held here to the pin's blob.
    with zipfile.ZipFile(jar) as z:
        packed = z.read(LZ4_NATIVE) if LZ4_NATIVE in z.namelist() else None
    committed = subprocess.run(["git", "-C", str(MIRRORS / "lz4-java.git"), "rev-parse", f"{commit}:src/resources/{LZ4_NATIVE}"],
                               capture_output=True, text=True).stdout.strip()
    blob = hashlib.sha1(b"blob %d\0" % len(packed) + packed).hexdigest() if packed is not None else None
    report.check(f"{side}-jar-native-is-the-pins-committed-file", packed is not None and blob == committed, f"jar blob {blob}, pin {committed}")
    generated = tar_folder(tree / "build/java", keep / "generated-sources.tar")
    report.check(f"{side}-generated-javasafe-streaming", any(k.endswith("StreamingXXHash32JavaSafe.java") for k in generated["files"]),
                 f"{len(generated['files'])} generated files")
    libs = sorted((tree / "lib").glob("*.jar"))
    report.check(f"{side}-test-libraries-retrieved", any("randomizedtesting-runner" in p.name for p in libs) and any(p.name.startswith("junit-") for p in libs),
                 ", ".join(p.name for p in libs))

    # The upstream tests, on JDK 8, each side's own JAR alone (its native library is its own, packed from src/resources).
    runner = work() / "runner"
    shutil.rmtree(runner, ignore_errors=True)
    runner.mkdir()
    run([J8 / "bin/javac", "-d", runner, "-cp", ":".join(map(str, libs)), JAVA / "RunJUnit.java"], env=env)
    classpath = [jar, tree / "src/test-resources", tree / "build/test-classes", *libs, runner]
    reports = OUT / "reports" / f"lz4-{side}-upstream"
    shutil.rmtree(reports, ignore_errors=True)
    tests = run([J8 / "bin/java", "-Xmx512m", "-ea:net.jpountz.lz4...", f"-Dtests.seed={LZ4_SEED}", "-cp", ":".join(map(str, classpath)),
                 "RunJUnit", reports, *LZ4_TESTS], cwd=work(), env=env, check=False, log=OUT / f"logs/lz4-{side}-tests.log", timeout=1800)
    counts = junit_counts(reports)
    failing = failing_tests(reports)
    report.check(f"{side}-upstream-tests-ran", counts["tests"] > 0 and not counts["errors"], json.dumps(counts))
    report.check(f"{side}-upstream-failures-as-first-observed", failing == sorted(LZ4_FAILING.get(side, [])),
                 f"failed: {', '.join(failing) or 'none'}; first observed: {', '.join(LZ4_FAILING.get(side, [])) or 'none'}; runner exit {tests.returncode}")

    # The providers this build selects, on JDK 21, from its own JAR.
    providers = work() / "providers"
    shutil.rmtree(providers, ignore_errors=True)
    run([J21 / "bin/javac", "--release", "8", "-d", providers, JAVA / "Lz4Providers.java"], env=jenv(J21))
    seen = {}
    for name, path in (("fromJar", [jar, providers]),):
        done = run([J21 / "bin/java", "-cp", ":".join(map(str, path)), "Lz4Providers"], env=jenv(J21), check=False,
                   log=OUT / f"logs/lz4-{side}-providers-{name}.log")
        seen[name] = last_json(done.stdout)
        report.check(f"{side}-providers-{name}-recorded", done.returncode == 0 and bool(seen[name]), f"exit {done.returncode}")
    report.check(f"{side}-native-provider-loads", seen["fromJar"].get("nativeLoaded") is True, str(seen["fromJar"].get("nativeError", "")))
    want = side == "head"
    report.check(f"{side}-drop4bits-checksum-{'present' if want else 'absent'}", seen["fromJar"].get("hasDrop4BitsChecksum") is want)
    where = ((seen["fromJar"].get("origins") or {}).get("streamingXXHash32") or {}).get("location", "")
    report.check(f"{side}-streaming-class-from-this-build", where.rstrip("/") in (jar.resolve().as_uri(), "file:" + str(jar.resolve())), where)
    facts = {"side": side, "commit": commit, "jar": {"file": f"lz4/{side}/{jar.name}", "sha256": sha256_file(jar), "entries": len(inventory),
                                                     "inventory": f"lz4/{side}/inventory.json"},
             "generatedSources": {k: v for k, v in generated.items() if k != "files"} | {"count": len(generated["files"])},
             "build": {"tool": "Ant 1.9.15 with Ivy 2.5.0 from Central through the door", "targets": ["jar", "compile-tests"], "flags": ["-Dskip.jni=true", "-Dprop.compile.tests.classpath=compile.tests.classpath"],
                       "jdk": release_of(J8), "log": f"logs/lz4-{side}-ant.log"},
             "testClasspath": [str(Path(p).name) if Path(p).suffix == ".jar" else str(p).replace(str(REPO), ".").replace(str(OUT), "$OUT") for p in classpath],
             "testLibraries": {p.name: sha256_file(p) for p in libs},
             "upstreamTests": {"classes": LZ4_TESTS, "seed": LZ4_SEED, "jdk": release_of(J8), "runner": f"{HERE}/java/RunJUnit.java", **counts,
                               "failing": failing, "reports": f"reports/lz4-{side}-upstream"},
             "providers": seen}
    (keep / "generated-sources.json").write_text(json.dumps(generated, indent=1) + "\n")
    report.facts.update(facts)
    return inventory


def lz4_all(_report: Report) -> None:
    setup = Report("lz4-toolkit")
    state = {}

    def toolkit(r: Report) -> None:
        home = ant_home()
        for p in sorted((home / "lib").glob("*.jar")):
            r.check(f"fetched-{p.name}", p.stat().st_size > 0, sha256_file(p))
        release = fetch_artifact(f"org.lz4:lz4-java:{LZ4_RELEASE[0]}", OUT / "lz4/release", OUT / "logs/lz4-release-jar.log")
        digest = sha256_file(release)
        r.check(f"release-{LZ4_RELEASE[0]}-digest", digest == LZ4_RELEASE[1], f"{digest} (the f6a03a02 bundle's)")
        natives = OUT / "lz4/natives"
        shutil.rmtree(natives, ignore_errors=True)
        with zipfile.ZipFile(release) as z:
            data = z.read(LZ4_NATIVE)
        (natives / LZ4_NATIVE).parent.mkdir(parents=True)
        (natives / LZ4_NATIVE).write_bytes(data)
        mirror = MIRRORS / "lz4-java.git"
        same = {}
        for path in ("src/jni", "src/lz4", "src/build", "src/test", "src/resources"):
            ids = {s: subprocess.run(["git", "-C", str(mirror), "rev-parse", f"{c}:{path}"], capture_output=True, text=True).stdout.strip()
                   for s, c in [("1.8.0", "78eae489e8163e4df56735a79dd8ef9c4f4ec056"), *LZ4.items()]}
            same[path] = ids
            r.check(f"{path}-same-at-1.8.0-and-every-pin", len(set(ids.values())) == 1 and all(ids.values()), json.dumps(ids))
        r.facts.update(ant={p.name: sha256_file(p) for p in sorted((home / "lib").glob("*.jar"))},
                       release={"jar": f"lz4/release/{release.name}", "sha256": digest},
                       native={"file": f"lz4/natives/{LZ4_NATIVE}", "sha256": hashlib.sha256(data).hexdigest(), "from": f"lz4-java-{LZ4_RELEASE[0]}.jar"},
                       treesCompared=same)
        state.update(home=home, natives=natives)

    setup.guard(toolkit)
    if not setup.write():
        raise Stop("the lz4 toolkit failed")
    inventories = {}
    for side in LZ4:
        part = Report(f"lz4-{side}")
        part.guard(lambda r: inventories.__setitem__(side, lz4_side(r, side, state["home"], state["natives"])))
        if not part.write():
            raise Stop(f"lz4 {side} failed")
    compare = Report("lz4-compare")

    def differences(r: Report) -> None:
        found = {}
        for (a, b), changed in LZ4_CHANGED.items():
            names = sorted(set(inventories[a]) | set(inventories[b]))
            differ = [n for n in names if inventories[a].get(n) != inventories[b].get(n) and n.endswith(".class")]
            found[f"{a}->{b}"] = differ
            outside = [n for n in differ if not any(n == c + ".class" or n.startswith(c + "$") for c in changed)]
            r.check(f"{a}-to-{b}-differs-only-in-changed-classes", bool(differ) and not outside,
                    f"differ: {', '.join(differ)}; outside the changed files: {', '.join(outside) or 'none'}")
        r.facts.update(classesThatDiffer=found, changedFiles={f"{a}->{b}": c for (a, b), c in LZ4_CHANGED.items()})

    compare.guard(differences)
    if not compare.write():
        raise Stop("lz4 comparison failed")


# ------------------------------------------------------------------------------------------------ jackson-2x

def jackson_smoke(report: Report, label: str, jar: Path, version: str) -> dict:
    classes = work() / f"jackson-smoke-{label}"
    shutil.rmtree(classes, ignore_errors=True)
    env = jenv(J21)
    run([J21 / "bin/javac", "--release", "8", "-d", classes, "-cp", jar, JAVA / "JacksonSmoke.java"], env=env, log=OUT / f"logs/jackson-{label}-javac.log")
    done = run([J21 / "bin/java", "-cp", f"{classes}:{jar}", "JacksonSmoke"], env=env, check=False, log=OUT / f"logs/jackson-{label}-smoke.log")
    seen = last_json(done.stdout)
    report.check(f"{label}-smoke-ran", done.returncode == 0 and bool(seen), f"exit {done.returncode}")
    report.check(f"{label}-reports-version-{version}", str(seen.get("version", "")).startswith(version), str(seen.get("version")))
    where = ((seen.get("origins") or {}).get("parserBase") or {}).get("location", "")
    report.check(f"{label}-parser-from-this-jar", where.rstrip("/") in (jar.resolve().as_uri(), "file:" + str(jar.resolve())), where)
    control = seen.get("control") or {}
    report.check(f"{label}-original-control-q3-recorded", bool(control.get("readback") or control.get("threw")),
                 f"observed {control.get('readback') or control.get('threw')}; the original review expected {JACKSON_CONTROL} on #1818's pair. "
                 "Recorded, not asserted: a release's answer to this history is an observation for the proof work")
    return {**seen, "smoke": {"source": f"{HERE}/java/JacksonSmoke.java", "sha256": sha256_file(JAVA / "JacksonSmoke.java"), "javac": release_of(J21), "release": 8,
                              "classes": {c.name: sha256_file(c) for c in sorted(classes.glob("*.class"))}},
            "orderedClasspath": ["smoke classes (JacksonSmoke)", jar.name]}


def jackson_release(report: Report, version: str, commit: str | None) -> None:
    got = OUT / "jackson" / version
    jar = fetch_artifact(f"com.fasterxml.jackson.core:jackson-core:{version}", got, OUT / f"logs/jackson-{version}-jar.log")
    sources = fetch_artifact(f"com.fasterxml.jackson.core:jackson-core:{version}:jar:sources", got, OUT / f"logs/jackson-{version}-sources.log")
    sigs = {}
    for name, path in (("jar", jar), ("sources", sources)):
        try:
            asc = fetch_artifact(f"com.fasterxml.jackson.core:jackson-core:{version}:jar.asc" + (":sources" if name == "sources" else ""), got,
                                 OUT / f"logs/jackson-{version}-{name}-asc.log")
            sigs[name] = gpgv(path, asc)
        except Stop as e:
            sigs[name] = {"state": "missing", "why": str(e)}
    report.check(f"jar-{version}-signature-not-failed", sigs["jar"]["state"] != "failed", json.dumps(sigs["jar"]))
    report.check(f"sources-{version}-signature-not-failed", sigs["sources"]["state"] != "failed", json.dumps(sigs["sources"]))
    digest = sha256_file(jar)
    inventory = jar_members(jar)
    (got / "inventory.json").write_text(json.dumps({"jar": jar.name, "sha256": digest, "entries": inventory}, indent=1) + "\n")
    report.check(f"{version}-jar-has-parserbase", "com/fasterxml/jackson/core/base/ParserBase.class" in inventory)
    if commit:
        with zipfile.ZipFile(sources) as z:
            released = z.read("com/fasterxml/jackson/core/base/ParserBase.java")
        ok, detail = same_text(released, show(MIRRORS / "jackson-core.git", commit, JACKSON_MAIN))
        report.check(f"sources-{version}-parserbase-equals-tag-commit", ok, detail)
    seen = jackson_smoke(report, f"release-{version}", jar, version)
    report.facts.update(release=version, commit=commit, jar={"file": f"jackson/{version}/{jar.name}", "sha256": digest, "entries": len(inventory),
                                                             "inventory": f"jackson/{version}/inventory.json"},
                        sources={"file": f"jackson/{version}/{sources.name}", "sha256": sha256_file(sources)}, signatures=sigs,
                        selectedClasses={k: v for k, v in inventory.items() if k.startswith("com/fasterxml/jackson/core/base/ParserBase")
                                         or k.startswith("com/fasterxml/jackson/core/json/ReaderBasedJsonParser")
                                         or k.startswith("com/fasterxml/jackson/core/io/NumberInput")},
                        observed=seen)


def jackson_newest(report: Report) -> None:
    """The newest 2.x release Central names now, read from its maven-metadata.xml through the door, and set up as
    the two named releases are when it is neither of them."""
    url = door() + "com/fasterxml/jackson/core/jackson-core/maven-metadata.xml"
    with urllib.request.urlopen(url, timeout=120) as answer:
        data = answer.read()
    (OUT / "jackson").mkdir(parents=True, exist_ok=True)
    (OUT / "jackson/maven-metadata.xml").write_bytes(data)
    root = ET.fromstring(data)
    versions = [v.text.strip() for v in root.iter("version") if v.text]
    finals = [v for v in versions if re.fullmatch(r"2\.\d+\.\d+(\.\d+)?", v)]
    key = lambda v: tuple(int(x) for x in v.split("."))
    newest = max(finals, key=key) if finals else None
    report.check("metadata-names-a-2x-release", bool(newest), f"{len(versions)} versions, newest final 2.x {newest}")
    report.facts.update(metadata={"file": "jackson/maven-metadata.xml", "sha256": hashlib.sha256(data).hexdigest(),
                                  "release": (root.findtext("versioning/release") or "").strip(), "latest": (root.findtext("versioning/latest") or "").strip(),
                                  "lastUpdated": (root.findtext("versioning/lastUpdated") or "").strip()},
                        newest2x=newest, named=sorted(JACKSON), newerThanNamed=bool(newest and key(newest) > key(max(JACKSON, key=key))))
    if newest and newest not in JACKSON:
        tag = f"refs/tags/jackson-core-{newest}"
        found = subprocess.run(["git", "-C", str(MIRRORS / "jackson-core.git"), "rev-parse", "--verify", "-q", tag + "^{commit}"],
                               capture_output=True, text=True).stdout.strip() or None
        report.facts["newestTagCommit"] = found or f"not in this machine's mirror ({tag}): the release is set up from Central alone"
        jackson_release(report, newest, found)


def jackson_releases(_report: Report) -> None:
    for version, commit in JACKSON.items():
        part = Report(f"jackson-{version}")
        part.guard(lambda r: jackson_release(r, version, commit))
        if not part.write():
            raise Stop(f"jackson {version} failed")
    part = Report("jackson-newest")
    part.guard(jackson_newest)
    if not part.write():
        raise Stop("jackson newest failed")


def jackson_tip(_report: Report) -> None:
    part = Report("jackson-tip")

    def body(report: Report) -> None:
        tree = work() / "jackson-tip"
        checkout(MIRRORS / "jackson-core.git", JACKSON_TIP, tree)
        repo = work() / "m2-tip"
        shutil.rmtree(repo, ignore_errors=True)
        tests = ",".join(JACKSON_TIP_TESTS)
        done = mvn(["package", f"-Dtest={tests}", "-Dsurefire.failIfNoSpecifiedTests=false"], cwd=tree, repo=repo,
                   log=OUT / "logs/jackson-tip-package.log", timeout=3000)
        reports = OUT / "reports" / "jackson-tip-upstream"
        shutil.rmtree(reports, ignore_errors=True)
        reports.mkdir(parents=True)
        for x in (tree / "target/surefire-reports").glob("TEST-*.xml"):
            shutil.copy2(x, reports / x.name)
        counts = junit_counts(reports)
        report.check("tip-upstream-number-tests-ran", done.returncode == 0 and counts["tests"] > 0 and not counts["failures"] + counts["errors"], json.dumps(counts))
        jars = [p for p in (tree / "target").glob("jackson-core-*.jar") if not re.search(r"-(sources|javadoc|tests)\.jar$", p.name)]
        report.check("tip-jar-built", len(jars) == 1, ", ".join(p.name for p in jars))
        keep = OUT / "jackson" / "tip"
        keep.mkdir(parents=True, exist_ok=True)
        jar = keep / jars[0].name
        shutil.copy2(jars[0], jar)
        version = re.sub(r"^jackson-core-|\.jar$", "", jar.name)
        inventory = jar_members(jar)
        (keep / "inventory.json").write_text(json.dumps({"jar": jar.name, "sha256": sha256_file(jar), "commit": JACKSON_TIP, "entries": inventory}, indent=1) + "\n")
        scope = keep / "runtime-classpath.txt"
        mvn([f"{DEPENDENCY_PLUGIN}:build-classpath", "-Dmdep.includeScope=runtime", f"-Dmdep.outputFile={scope}"], cwd=tree, repo=repo,
            log=OUT / "logs/jackson-tip-classpath.log", timeout=900)
        runtime = [e for e in scope.read_text().strip().split(":") if e] if scope.is_file() else None
        report.check("tip-runtime-scope-recorded", runtime is not None, f"{len(runtime or [])} runtime dependencies")
        parents = sorted(p.name for p in (repo / "com/fasterxml/jackson/jackson-base").rglob("*.pom")) if (repo / "com/fasterxml/jackson/jackson-base").is_dir() else []
        seen = jackson_smoke(report, "tip", jar, version.replace("-SNAPSHOT", ""))
        report.facts.update(commit=JACKSON_TIP, version=version, jar={"file": f"jackson/tip/{jar.name}", "sha256": sha256_file(jar), "entries": len(inventory),
                                                                       "inventory": "jackson/tip/inventory.json"},
                            build={"tool": f"Maven 3.10.0 ({MVN.parent.parent.name}), not the wrapper's 3.9.11", "jdk": release_of(J21),
                                   "command": f"mvn package -Dtest={tests} -Dsurefire.failIfNoSpecifiedTests=false"},
                            parentPoms=parents, runtimeScope={"file": "jackson/tip/runtime-classpath.txt", "entries": runtime},
                            upstreamTests={"classes": JACKSON_TIP_TESTS, **counts}, observed=seen,
                            selectedClasses={k: v for k, v in inventory.items() if k.startswith("com/fasterxml/jackson/core/base/ParserBase")})

    part.guard(body)
    if not part.write():
        raise Stop("jackson tip failed")


STEPS = {("codec-xxh32", "both"): codec_both, ("lz4-pr181", "all"): lz4_all,
         ("jackson-2x", "releases"): jackson_releases, ("jackson-2x", "tip"): jackson_tip}


def main(argv) -> int:
    if len(argv) != 3 or (argv[1], argv[2]) not in STEPS:
        print(f"usage: step.py CASE STEP, one of: {', '.join(' '.join(k) for k in STEPS)}", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    report = Report(f"{argv[1]}-{argv[2]}")
    print(f"case={argv[1]} step={argv[2]} door={os.environ.get('ITL_READINESS_DOOR', 'none')} phase={os.environ.get('ITL_READINESS_PHASE', '')}", flush=True)
    try:
        STEPS[(argv[1], argv[2])](report)
        report.check("step-completed", True)
    except (Stop, subprocess.TimeoutExpired, OSError, KeyError, ValueError) as e:
        report.check("step-completed", False, f"{type(e).__name__}: {e}")
    ok = report.write()
    print(f"{argv[1]} {argv[2]}: {'passed' if ok else 'FAILED'}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
