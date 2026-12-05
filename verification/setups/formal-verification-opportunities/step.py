#!/usr/bin/env python3
"""The steps of the setup of llm-dlc/loops/formal-verification-opportunities-brief.md: one script, a step a call.

    python3 -I verification/setups/formal-verification-opportunities/step.py CASE STEP

Run by a readiness operation (jobs/readiness.py), in its sandbox: the work tree is this repository at the commit
that holds the request, `$ITL_READINESS_OUT` is where the step writes what lasts, and the mirrors, JDKs and tool
trees are read at the paths the request names. Behind the operation's door Maven reads the settings the door laid
in the step's home (`$ITL_READINESS_MAVEN_SETTINGS`), so it fetches through the door in the fetch run and is
answered from what was staged in every run after it. Without a door it runs offline.

What a step checks it writes as a JUnit report under `$ITL_READINESS_OUT/reports/STEP/`, one test case a check,
and as JSON beside it, so that the receipt counts checks that ran and a reader sees what each found. The steps
prepare and observe inputs. They state no claim, write no assertion of the proof work and run no prover on a claim.

Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HOME = Path("~").expanduser()
MIRRORS = HOME / ".cache/in-the-loop/git-mirrors"
J21 = HOME / ".sdkman/candidates/java/21.0.13.0+9-tem"
J25 = HOME / ".sdkman/candidates/java/25.0.5.0+8-tem"
MVN = HOME / ".sdkman/candidates/maven/3.10.0/bin/mvn"
LEAN = HOME / ".elan/toolchains/leanprover--lean4---v4.36.0"
RUST = HOME / ".rustup/toolchains/stable-x86_64-unknown-linux-gnu"
CARGO_REGISTRY = HOME / ".cargo/registry"
Z3 = HOME / "tools/z3/z3-5.3.3-x64-glibc-2.39"
BITWUZLA = HOME / "tools/bitwuzla/bitwuzla-0.8.2"
KEYRING = HOME / ".cache/in-the-loop/beyond-jbmc/gnupg/pubring.kbx"
CENTRAL_SIGS = HOME / ".cache/in-the-loop/beyond-jbmc/keys/central"
ITL_MIRROR = HOME / "code/in-the-loop/.git"
OUT = Path(os.environ.get("ITL_READINESS_OUT") or "out").resolve()
REPO = Path.cwd()
DEPENDENCY_PLUGIN = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1"

# Commons IO: the repair example 341's BOM subject calls (controls/libraries.json).
IO_FIX, IO_PARENT = "4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce", "16bcc65a493123dfc1eeba7b3943a69acf03e47c"
IO_SHA256 = "a9c4200fce16a66172da44a6e7ae276099647d4d84770e15825eddcb628523a4"
EXAMPLE = "examples/341-utf8-chunk-boundaries"

# Commons Codec: the two releases, their source pins, and the JAR digests the beyond-JBMC setup checked against
# Central's checksums (llm-dlc/loops/beyond-jbmc-java-change-verification-campaign-setup.md, Released artifacts).
CODEC = {"1.14": {"commit": "af7b94750e2178b8437d9812b28e36ac87a455f2", "junit": "4.12",
                  "jar": "a128e4f93fabe5381ded64cf2873019e06030b718eb43ceeae0b0e5d17ad33e9"},
         "1.15": {"commit": "c89d2af770f05457fbefa5fb4713c888bf177fb2", "junit": "4.13",
                  "jar": "b3e9f6d63a790109bf0d056611fbed1cf69055826defeb9894a71369d246ed63"}}
CODEC_RECEIPT = "verification/beyond-jbmc/assurance/codec-sequence/receipt.json"
CODEC_CALLER = "lib/benchmark/beyond-jbmc/extended/Incremental.java"
CODEC_MODEL = "lib/benchmark/beyond-jbmc/extended/StreamHash.lean"

# lz4-java: the two release tags, and the files of the streaming XXH32 path the brief links.
LZ4 = {"1.7.1": "45639f68a3c46df4ddb17ec28ce05738272e3349", "1.8.0": "78eae489e8163e4df56735a79dd8ef9c4f4ec056"}
LZ4_FILES = ["src/build/source_templates/xxhash32_streaming.template", "src/java/net/jpountz/xxhash/AbstractStreamingXXHash32Java.java",
             "src/java/net/jpountz/xxhash/StreamingXXHash32.java", "src/java/net/jpountz/xxhash/XXHashFactory.java",
             "src/java/net/jpountz/xxhash/XXHash32.java", "src/test/net/jpountz/xxhash/XXHash32Test.java"]
XXHASH_SPEC = ("e626a72bc2321cd320e953a0ccf1584cad60f363", "doc/xxhash_spec.md")
CHECKER_BASELINE = "0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f"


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
    tail = "\n".join(text.splitlines()[-60:])
    print(tail, flush=True)
    if check and done.returncode:
        raise Stop(f"{argv[0]} exited {done.returncode}")
    return done


def jenv(jdk: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "MAVEN_OPTS")}
    env.update(JAVA_HOME=str(jdk), PATH=f"{jdk}/bin:{env.get('PATH', '/usr/bin:/bin')}")
    return env


def release_of(jdk: Path) -> str:
    for line in (jdk / "release").read_text().splitlines():
        if line.startswith("JAVA_RUNTIME_VERSION="):
            return line.split("=", 1)[1].strip('"')
    raise Stop(f"{jdk}/release names no runtime version")


def mvn(args, cwd, jdk=J21, log=None, timeout=3600):
    door = os.environ.get("ITL_READINESS_DOOR")
    settings = os.environ.get("ITL_READINESS_MAVEN_SETTINGS")
    argv = [MVN, "-B", "--no-transfer-progress", f"-Dmaven.repo.local={work() / 'm2'}"]
    argv += ["-s", settings] if settings else []
    argv += [] if door else ["-o"]
    return run(argv + list(args), cwd=cwd, env={**jenv(jdk), "MAVEN_OPTS": "-Xmx1g"}, log=log, timeout=timeout)


def work() -> Path:
    path = REPO / ".fvo-work"
    path.mkdir(exist_ok=True)
    return path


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
    done = subprocess.run(["gpgv", "--status-fd", "1", "--keyring", str(KEYRING), str(signature), str(payload)],
                          capture_output=True, text=True, env={**os.environ, "GNUPGHOME": str(work() / "gnupg-empty")})
    status = done.stdout
    for mark in ("GOODSIG", "BADSIG", "EXPKEYSIG", "REVKEYSIG", "ERRSIG", "NO_PUBKEY"):
        found = re.search(rf"^\[GNUPG:\] {mark} (\S+)(.*)$", status, re.M)
        if found:
            fpr = re.search(r"^\[GNUPG:\] VALIDSIG (\S+)", status, re.M)
            state = {"GOODSIG": "verified", "BADSIG": "failed", "ERRSIG": "not-checked", "NO_PUBKEY": "not-checked"}.get(mark, "not-checked")
            return {"state": state, "mark": mark, "key": found.group(1), "who": found.group(2).strip(),
                    **({"fingerprint": fpr.group(1)} if fpr else {})}
    return {"state": "failed", "why": (done.stderr or status).strip()[:300]}


class Report:
    """Checks, each a test case of one JUnit report, and the facts beside them as JSON."""

    def __init__(self, step: str):
        self.step, self.cases, self.facts, self.started = step, [], {}, time.time()

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.cases.append((name, bool(ok), detail))
        print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""), flush=True)
        return ok

    def write(self) -> bool:
        folder = OUT / "reports" / self.step
        folder.mkdir(parents=True, exist_ok=True)
        failed = [c for c in self.cases if not c[1]]
        rows = []
        for name, ok, detail in self.cases:
            body = "" if ok else f"<failure message={quoteattr(detail[:500])}/>"
            out = f"<system-out>{escape(detail[:2000])}</system-out>" if detail else ""
            rows.append(f'  <testcase classname={quoteattr("setup." + self.step)} name={quoteattr(name)} time="0">{body}{out}</testcase>')
        xml = (f'<?xml version="1.0" encoding="UTF-8"?>\n<testsuite name={quoteattr("setup." + self.step)} tests="{len(self.cases)}" '
               f'failures="{len(failed)}" errors="0" skipped="0" time="{time.time() - self.started:.1f}">\n' + "\n".join(rows) + "\n</testsuite>\n")
        (folder / f"TEST-setup.{self.step}.xml").write_text(xml)
        (OUT / f"{self.step}.json").write_text(json.dumps({"step": self.step, "checks": [{"name": n, "passed": o, "detail": d} for n, o, d in self.cases],
                                                           **self.facts}, indent=2) + "\n")
        return not failed


def jar_members(jar: Path, prefix: str = "") -> dict:
    with zipfile.ZipFile(jar) as z:
        return {i.filename: hashlib.sha256(z.read(i)).hexdigest() for i in sorted(z.infolist(), key=lambda i: i.filename)
                if i.filename.startswith(prefix) and not i.is_dir()}


# ---------------------------------------------------------------------------------------------------- utf8-grid

def utf8_io_jar(report: Report) -> None:
    """The Commons IO JAR example 341's BOM subject calls, built at the repair by the recipe its library catalog
    states (controls/libraries.json), and held to the digest the catalog states."""
    catalog = json.loads((REPO / EXAMPLE / "controls/libraries.json").read_text())["io-fix"]
    report.check("catalog-names-this-revision", catalog["commit"] == IO_FIX and catalog["parent"] == IO_PARENT and catalog["sha256"] == IO_SHA256)
    tree = work() / "commons-io"
    checkout(MIRRORS / "commons-io.git", IO_FIX, tree)
    argv = catalog["build"]["argv"]
    report.check("recipe-is-maven-on-jdk-21", argv[0] == "mvn" and catalog["build"]["jdk"] == "21", " ".join(argv))
    mvn([a for a in argv[1:] if a not in ("--batch-mode", "--no-transfer-progress")], cwd=tree, log=OUT / "logs/io-fix-build.log")
    jars = [p for p in sorted((tree / "target").glob("commons-io-*.jar"))
            if not re.search(r"-(sources|tests|test-sources|javadoc)\.jar$", p.name)]
    if not report.check("one-main-jar", len(jars) == 1, ", ".join(p.name for p in jars)):
        return
    kept = OUT / "io-fix" / jars[0].name
    kept.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(jars[0], kept)
    digest = sha256_file(kept)
    with zipfile.ZipFile(kept) as z:
        has_class = "org/apache/commons/io/input/BOMInputStream.class" in z.namelist()
    report.facts["ioFix"] = {"revision": IO_FIX, "parent": IO_PARENT, "jar": f"io-fix/{kept.name}", "sha256": digest, "catalogSha256": IO_SHA256,
                             "jdk": release_of(J21), "argv": argv, "entries": len(jar_members(kept))}
    report.check("bom-class-in-jar", has_class)
    report.check("jar-digest-is-the-catalogs", digest == IO_SHA256, f"built {digest}, catalog {IO_SHA256}")


def utf8_smoke(report: Report) -> None:
    """Example 341's three subjects compiled with JDK 21 in the deployment order its replay receipt records (driver,
    original, then the Commons IO JAR for the BOM subject), each driven over all 5,578 histories, read by the
    example's own oracle. The checks are the ones the brief asks of setup: the split é and the read after EOF."""
    ex = REPO / EXAMPLE
    jars = sorted((OUT / "io-fix").glob("commons-io-*.jar"))
    if not report.check("io-jar-from-previous-step", len(jars) == 1 and sha256_file(jars[0]) == IO_SHA256):
        return
    sys.path.insert(0, str(ex / "controls"))
    import oracle  # the example's own finite oracle (controls/oracle.py)
    domain = list(oracle.domain())
    split_e = next(i for i, (word, cuts) in enumerate(domain) if word == "é" and cuts == 1)
    env = jenv(J21)
    census, inputs = {}, {}
    for rev in ("stream", "separate", "bom"):
        libs = [str(jars[0])] if rev == "bom" else []
        original, driver = work() / "classes" / rev / "original", work() / "classes" / rev / "driver"
        for d in (original, driver):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
        sources = sorted(str(p) for p in [*(ex / "both/chunks").glob("*.java"), *(ex / rev / "chunks").glob("*.java")])
        run([J21 / "bin/javac", "-d", original, *(["-cp", ":".join(libs)] if libs else []), *sources], env=env)
        run([J21 / "bin/javac", "-d", driver, "-cp", ":".join([str(original), *libs]), ex / "driver/chunks/DecodeCases.java"], env=env)
        order = [str(driver), str(original), *libs]
        done = run([J21 / "bin/java", "-cp", ":".join(order), "chunks.DecodeCases"], env=env, check=False, log=OUT / f"logs/census-{rev}.stderr.log")
        lines = done.stdout.splitlines()
        (OUT / "census").mkdir(exist_ok=True)
        (OUT / "census" / f"{rev}.jsonl").write_text(done.stdout)
        census[rev] = lines
        inputs[rev] = {"exit": done.returncode, "histories": len(lines), "census": f"census/{rev}.jsonl", "sha256": sha256_file(OUT / "census" / f"{rev}.jsonl"),
                       "classpathOrder": ["driver", "original"] + (["io-fix"] if libs else []),
                       "classes": {p.relative_to(work() / "classes" / rev).as_posix(): sha256_file(p)
                                   for p in sorted((work() / "classes" / rev).rglob("*.class"))}}
        report.check(f"census-{rev}-all-5578", done.returncode == 0 and len(lines) == 5578 and
                     all(json.loads(l)["id"] == i for i, l in enumerate(lines)), f"exit {done.returncode}, {len(lines)} lines")
    for rev, expect_clean in (("stream", True), ("bom", True), ("separate", False)):
        try:
            found = oracle.problems(census[rev])
        except Exception as e:  # the oracle refuses a census out of order
            found = [[-1, f"oracle refused: {e}"]]
        report.check(f"oracle-{rev}-" + ("holds" if expect_clean else "refutes-units"), (found == []) == expect_clean, json.dumps(found)[:400])
    rows = {rev: json.loads(census[rev][split_e]) for rev in census if len(census[rev]) > split_e}
    report.check("split-e-stream-00e9", rows.get("stream", {}).get("units") == "00e9", json.dumps(rows.get("stream")))
    report.check("split-e-bom-00e9", rows.get("bom", {}).get("units") == "00e9", json.dumps(rows.get("bom")))
    report.check("split-e-separate-fffdfffd", rows.get("separate", {}).get("units") == "fffdfffd", json.dumps(rows.get("separate")))
    for rev in census:
        bad = [json.loads(l)["id"] for l in census[rev] if not json.loads(l)["eof"]]
        report.check(f"second-eof-{rev}", not bad, f"{len(bad)} histories read past EOF; first {bad[:3]}")
    # What the run compares against, held by digest: the census and receipts already in the example, and the
    # strict attempts the brief links. Read, never written.
    compared = [f"{EXAMPLE}/records/partitions.json", f"{EXAMPLE}/claims/units.json", f"{EXAMPLE}/claims/eof.json",
                f"{EXAMPLE}/claims/four-byte-units.json", f"{EXAMPLE}/claims/four-byte-eof.json", f"{EXAMPLE}/target.json",
                f"{EXAMPLE}/controls/oracle.py", f"{EXAMPLE}/controls/libraries.json", f"{EXAMPLE}/driver/chunks/DecodeCases.java",
                "verification/results/20261120-213849-341-retry-streaming-utf-8-and-bom-transf/result.json"]
    compared += sorted(p.relative_to(REPO).as_posix() for p in (REPO / EXAMPLE / "receipts").rglob("*.json"))
    compared += sorted(p.relative_to(REPO).as_posix() for p in (REPO / EXAMPLE / "records/native-selectors").rglob("*") if p.is_file())
    compared += sorted(p.relative_to(REPO).as_posix() for p in (REPO / EXAMPLE / "records/finite-proofs").rglob("*") if p.is_file())
    held = {p: sha256_file(REPO / p) for p in compared if (REPO / p).is_file()}
    report.check("comparison-inputs-present", len(held) == len(compared), f"{len(compared) - len(held)} missing: {[p for p in compared if p not in held][:5]}")
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO).stdout.strip()
    report.facts.update(splitE={"id": split_e, "word": "é", "mask": 1, "rows": rows}, subjects=inputs, jdk=release_of(J21),
                        comparisonInputs={"revision": head or "the work tree of this operation", "files": held})


# ------------------------------------------------------------------------------------------------- codec-stream

def codec_side(report: Report, version: str) -> None:
    """One release of Commons Codec: its signed JAR and sources from Central through the door, held to the digests
    the beyond-JBMC setup checked; the released MurmurHash3Test of its own tag run on the released JAR; the C03/C04
    caller compiled against it, with the methods it binds resolved."""
    pin = CODEC[version]
    folder = work() / f"codec-{version}"
    shutil.rmtree(folder, ignore_errors=True)
    got = OUT / "codec" / version
    jar = fetch_artifact(f"commons-codec:commons-codec:{version}", got, OUT / f"logs/codec-{version}-jar.log")
    sources = fetch_artifact(f"commons-codec:commons-codec:{version}:jar:sources", got, OUT / f"logs/codec-{version}-sources.log")
    digest = sha256_file(jar)
    report.check(f"jar-{version}-digest", digest == pin["jar"], f"{digest} (expected {pin['jar']})")
    sig = CENTRAL_SIGS / f"commons-codec/commons-codec/{version}/commons-codec-{version}.jar.asc"
    sigs = {"jar": gpgv(jar, sig), "sources": gpgv(sources, CENTRAL_SIGS / f"commons-codec/commons-codec/{version}/commons-codec-{version}-sources.jar.asc")}
    report.check(f"jar-{version}-signature", sigs["jar"]["state"] == "verified", json.dumps(sigs["jar"]))
    report.check(f"sources-{version}-signature", sigs["sources"]["state"] != "failed", json.dumps(sigs["sources"]))
    # The released test, at the release's own commit.
    mirror = MIRRORS / "commons-codec-full.git"
    test_src = "src/test/java/org/apache/commons/codec/digest/MurmurHash3Test.java"
    main_src = "src/main/java/org/apache/commons/codec/digest/MurmurHash3.java"
    (folder / "src/test/java/org/apache/commons/codec/digest").mkdir(parents=True)
    (folder / "src/main/java").mkdir(parents=True)
    (folder / test_src.replace("src/test/java/", "src/test/java/")).write_bytes(show(mirror, pin["commit"], test_src))
    shutil.copy2(REPO / CODEC_CALLER, folder / "src/main/java/Incremental.java")
    with zipfile.ZipFile(sources) as z:
        released_source = z.read("org/apache/commons/codec/digest/MurmurHash3.java")
    pinned_source = show(mirror, pin["commit"], main_src)
    # A release built from a Windows checkout ships CRLF line endings (1.14 does: J10). The text must
    # still be the pin's, character for character, once CRLF is read as LF; any other difference fails.
    def lf(data: bytes) -> bytes:
        return data.replace(b"\r\n", b"\n")
    exact = released_source == pinned_source
    same_text = lf(released_source) == lf(pinned_source)
    crlf = released_source.count(b"\r\n")
    report.check(f"sources-{version}-murmur-equals-pin", exact or same_text,
                 f"{'exact' if exact else 'line endings only' if same_text else 'differs'}: "
                 f"sources jar {hashlib.sha256(released_source).hexdigest()} "
                 f"({crlf} CRLF), pin {hashlib.sha256(pinned_source).hexdigest()}, "
                 f"LF text {hashlib.sha256(lf(released_source)).hexdigest()} vs {hashlib.sha256(lf(pinned_source)).hexdigest()}")
    keep = OUT / "codec" / version / "upstream"
    keep.mkdir(parents=True, exist_ok=True)
    (keep / "MurmurHash3Test.java").write_bytes(show(mirror, pin["commit"], test_src))
    (keep / "MurmurHash3.java").write_bytes(pinned_source)
    pom = f"""<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>setup.fvo</groupId><artifactId>codec-{version}-smoke</artifactId><version>0</version>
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
"""
    (folder / "pom.xml").write_text(pom)
    done = mvn(["test", "-Dsurefire.failIfNoSpecifiedTests=false"], cwd=folder, log=OUT / f"logs/codec-{version}-test.log", timeout=1800)
    reports = OUT / "reports" / f"upstream-{version}"
    reports.mkdir(parents=True, exist_ok=True)
    for x in (folder / "target/surefire-reports").glob("TEST-*.xml"):
        shutil.copy2(x, reports / x.name)
    report.check(f"upstream-murmurhash3test-{version}-ran", done.returncode == 0 and any(reports.glob("TEST-*.xml")))
    # The caller's classes, and the methods it binds, resolved in this release.
    caller = folder / "target/classes/Incremental.class"
    report.check(f"caller-compiles-{version}", caller.is_file())
    listing = run([J21 / "bin/javap", "-p", "-cp", jar, "org.apache.commons.codec.digest.MurmurHash3$IncrementalHash32x86",
                   "org.apache.commons.codec.digest.MurmurHash3"], env=jenv(J21), log=OUT / f"logs/javap-{version}.txt").stdout
    for member in ("public final void start(int)", "public final void add(byte[], int, int)", "public final int end()",
                   "public static int hash32x86(byte[], int, int, int)"):
        report.check(f"{version}-resolves-{member.split('(')[0].split()[-1]}", member in listing, member)
    calls = run([J21 / "bin/javap", "-c", "-p", "-cp", f"{folder / 'target/classes'}", "Incremental"], env=jenv(J21)).stdout
    report.check(f"{version}-caller-calls-incremental-and-one-shot",
                 "IncrementalHash32x86.start:(I)V" in calls and "IncrementalHash32x86.add:([BII)V" in calls and
                 "IncrementalHash32x86.end:()I" in calls and "MurmurHash3.hash32x86:([BIII)I" in calls)
    members = jar_members(jar, "org/apache/commons/codec/digest/MurmurHash3")
    report.facts.update(release=version, commit=pin["commit"], jar={"file": f"codec/{version}/{jar.name}", "sha256": digest},
                        sources={"file": f"codec/{version}/{sources.name}", "sha256": sha256_file(sources)}, signatures=sigs,
                        orderedClasspath=["caller (Incremental.class)", f"commons-codec-{version}.jar"],
                        caller={"source": CODEC_CALLER, "sourceSha256": sha256_file(REPO / CODEC_CALLER), "classSha256": sha256_file(caller) if caller.is_file() else None,
                                "javac": release_of(J21), "release": 8,
                                "historicalBytes": "not recovered: the earlier receipts name the caller's source digest, not its class bytes"},
                        murmurMembers=members, upstreamTests={"file": f"codec/{version}/upstream/MurmurHash3Test.java", "commit": pin["commit"]})
    if version == "1.15":
        receipt = json.loads((REPO / CODEC_RECEIPT).read_text())
        recorded = receipt["originalClasses"][0]["members"]
        for name, want in recorded.items():
            report.check(f"kernel-receipt-member-{name.rsplit('/', 1)[-1]}", members.get(name + ".class") == want, f"{members.get(name + '.class')} vs {want}")
    (OUT / "codec" / version / "classes").mkdir(exist_ok=True)
    if caller.is_file():
        shutil.copy2(caller, OUT / "codec" / version / "classes/Incremental.class")


def codec_lean(report: Report) -> None:
    """The Lean model and its kernel receipt, checked again with the exact prover the receipt names."""
    receipt = json.loads((REPO / CODEC_RECEIPT).read_text())
    lean = LEAN / "bin/lean"
    report.check("prover-digest", sha256_file(lean) == receipt["proverSha256"], sha256_file(lean))
    report.check("model-digest", sha256_file(REPO / CODEC_MODEL) == receipt["modelSha256"], sha256_file(REPO / CODEC_MODEL))
    report.check("caller-digest", sha256_file(REPO / CODEC_CALLER) == receipt["callersSha256"]["extended/Incremental.java"])
    version = run([lean, "--version"], env={"PATH": f"{LEAN}/bin:/usr/bin:/bin", "HOME": str(work())}).stdout.strip()
    report.check("prover-version", "4.36.0" in version and "611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9" in version, version)
    started = time.time()
    done = run([lean, REPO / CODEC_MODEL], env={"PATH": f"{LEAN}/bin:/usr/bin:/bin", "HOME": str(work())}, check=False,
               log=OUT / "logs/lean-kernel.log", timeout=1800)
    report.check("kernel-output-as-recorded", done.returncode == 0 and done.stdout == receipt["kernelOutput"], done.stdout[-500:])
    keep = OUT / "lean"
    keep.mkdir(exist_ok=True)
    shutil.copy2(REPO / CODEC_MODEL, keep / "StreamHash.lean")
    shutil.copy2(REPO / CODEC_RECEIPT, keep / "receipt.json")
    report.facts.update(prover=version, proverPath=str(lean), proverSha256=sha256_file(lean), model=CODEC_MODEL, modelSha256=sha256_file(REPO / CODEC_MODEL),
                        receipt=CODEC_RECEIPT, receiptSha256=sha256_file(REPO / CODEC_RECEIPT), seconds=round(time.time() - started, 1),
                        claims=receipt["claims"], scope=receipt["scope"])


# ------------------------------------------------------------------------------------------------- xxh32-stream

def xxh32_side(report: Report, version: str) -> None:
    """One release of lz4-java: its published JAR from Central through the door, the streaming template and the
    sources of its path at the release tag, and the safe streaming XXH32 API driven on the official vector of the
    empty input, with the origin of every class on that path."""
    commit = LZ4[version]
    got = OUT / "lz4" / version
    jar = fetch_artifact(f"org.lz4:lz4-java:{version}", got, OUT / f"logs/lz4-{version}-jar.log")
    digest = sha256_file(jar)
    report.check(f"jar-{version}-fetched", digest != "", digest)
    mirror = MIRRORS / "lz4-java.git"
    sources = got / "upstream"
    sources.mkdir(parents=True, exist_ok=True)
    held = {}
    for path in LZ4_FILES:
        data = show(mirror, commit, path)
        (sources / Path(path).name).write_bytes(data)
        held[path] = hashlib.sha256(data).hexdigest()
    report.check(f"sources-{version}-at-tag", len(held) == len(LZ4_FILES))
    smoke_src = REPO / "verification/setups/formal-verification-opportunities/Xxh32Smoke.java"
    classes = work() / f"xxh32-{version}"
    shutil.rmtree(classes, ignore_errors=True)
    classes.mkdir(parents=True)
    env = jenv(J21)
    run([J21 / "bin/javac", "-d", classes, "-cp", jar, smoke_src], env=env)
    done = run([J21 / "bin/java", "-cp", f"{classes}:{jar}", "Xxh32Smoke"], env=env, check=False, log=OUT / f"logs/xxh32-{version}-smoke.log")
    try:
        seen = json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        seen = {}
    report.check(f"{version}-smoke-ran", done.returncode == 0 and bool(seen), f"exit {done.returncode}")
    for name, ok in sorted((seen.get("checks") or {}).items()):
        report.check(f"{version}-{name}", ok is True)
    jar_uri = jar.resolve().as_uri()
    for role, origin in sorted((seen.get("origins") or {}).items()):
        report.check(f"{version}-origin-{role}-is-the-released-jar", str(origin.get("location", "")).rstrip("/") in (jar_uri, "file:" + str(jar.resolve())),
                     json.dumps(origin))
    members = jar_members(jar, "net/jpountz/xxhash/")
    report.facts.update(release=version, commit=commit, jar={"file": f"lz4/{version}/{jar.name}", "sha256": digest, "entries": len(jar_members(jar))},
                        signature="not checked: no key of lz4-java's signer is among the keys a setup on this machine retained",
                        upstreamFiles=held, origins=seen.get("origins"), observed=seen.get("observed"),
                        xxhashMembers={k: v for k, v in members.items() if "XXHash32" in k or "XXHashFactory" in k or "Utils" in k},
                        smoke={"source": "verification/setups/formal-verification-opportunities/Xxh32Smoke.java", "sha256": sha256_file(smoke_src),
                               "jdk": release_of(J21)})


def xxh32_spec(report: Report) -> None:
    commit, path = XXHASH_SPEC
    data = show(MIRRORS / "xxHash.git", commit, path)
    keep = OUT / "spec"
    keep.mkdir(parents=True, exist_ok=True)
    (keep / "xxhash_spec.md").write_bytes(data)
    text = data.decode("utf-8", errors="replace")
    report.check("spec-has-xxh32-description", "XXH32 Algorithm Description" in text)
    report.facts.update(spec={"repository": "https://github.com/Cyan4973/xxHash", "commit": commit, "path": path, "file": "spec/xxhash_spec.md",
                              "sha256": hashlib.sha256(data).hexdigest()})


# ----------------------------------------------------------------------------------------------- matched-checker

def checker_build(report: Report) -> None:
    """The baseline checker, built from the pinned commit of this repository with the pinned Rust toolchain and the
    crates already on this machine, and the identities of every tool a matched pair holds fixed."""
    tree = work() / "baseline"
    checkout(ITL_MIRROR, CHECKER_BASELINE, tree)
    cargo_home = work() / "cargo-home"
    shutil.rmtree(cargo_home, ignore_errors=True)
    cargo_home.mkdir(parents=True)
    shutil.copytree(CARGO_REGISTRY, cargo_home / "registry", symlinks=True)
    env = {k: v for k, v in os.environ.items() if k not in ("RUSTFLAGS", "CARGO_HOME", "RUSTUP_HOME", "RUSTUP_TOOLCHAIN")}
    env.update(CARGO_HOME=str(cargo_home), CARGO_TARGET_DIR=str(work() / "target"), PATH=f"{RUST}/bin:/usr/bin:/bin",
               CARGO_NET_OFFLINE="true")
    started = time.time()
    run([RUST / "bin/cargo", "build", "--release", "--locked", "--offline", "--bin", "jvmcontract"], cwd=tree / "lib", env=env,
        log=OUT / "logs/cargo-build-release.log", timeout=3000)
    seconds = round(time.time() - started, 1)
    binary = work() / "target/release/jvmcontract"
    report.check("checker-built", binary.is_file())
    keep = OUT / "checker"
    keep.mkdir(parents=True, exist_ok=True)
    shutil.copy2(binary, keep / "jvmcontract")
    helped = run([keep / "jvmcontract", "--version"], env=env, check=False).stdout.strip()
    report.check("checker-runs", bool(helped), helped)
    lock = (tree / "lib/Cargo.lock").read_text()
    cadical = re.search(r'name = "cadical"\nversion = "([^"]+)"', lock)
    cadical_sys = re.search(r'name = "cadical-sys"\nversion = "([^"]+)"', lock)
    models = sorted(p for p in (tree / "lib/models").rglob("*") if p.is_file())
    models_digest = hashlib.sha256("".join(f"{p.relative_to(tree / 'lib/models').as_posix()}\0{sha256_file(p)}\n" for p in models).encode()).hexdigest()
    lib_tree = run(["git", "-C", tree, "rev-parse", f"{CHECKER_BASELINE}:lib"]).stdout.strip()
    tools = {}
    for name, path in (("jdk-21.0.13+9 lib/modules", J21 / "lib/modules"), ("jdk-25.0.5+8 lib/modules", J25 / "lib/modules"),
                       ("z3 5.3.3", Z3 / "bin/z3"), ("bitwuzla 0.8.2 libbitwuzla", next(iter(sorted(BITWUZLA.rglob("libbitwuzla.so*"))), None)),
                       ("jbmc /usr/bin/jbmc", Path("/usr/bin/jbmc")), ("jbmc core-models /usr/lib/core-models.jar", Path("/usr/lib/core-models.jar"))):
        tools[name] = {"path": str(path), "sha256": sha256_file(path)} if path and Path(path).is_file() else {"path": str(path), "unavailable": True}
    report.check("jdk-21-is-21.0.13+9", release_of(J21) == "21.0.13+9-LTS", release_of(J21))
    report.check("jdk-21-modules-as-historical", tools["jdk-21.0.13+9 lib/modules"].get("sha256") == "a5fd7c311fbd96adcbd43757dbb94461e14df353b6ae9f5c029c45805a39782c")
    report.check("jdk-25-modules-as-historical", tools["jdk-25.0.5+8 lib/modules"].get("sha256") == "f5463cffa81c51b3c13f57e2c23eacceab2b12e842069acf2facd5485f63bc85")
    rustc = run([RUST / "bin/rustc", "-V"], env=env).stdout.strip()
    z3v = run([Z3 / "bin/z3", "--version"], check=False).stdout.strip()
    report.facts.update(baseline={"commit": CHECKER_BASELINE, "libTree": lib_tree}, binary={"file": "checker/jvmcontract", "sha256": sha256_file(keep / "jvmcontract"),
                        "version": helped, "buildSeconds": seconds,
                        "command": "cargo build --release --locked --offline --bin jvmcontract (in lib/, CARGO_HOME a copy of ~/.cargo/registry)"},
                        compiler={"rustc": rustc, "toolchain": str(RUST)}, solver={"bundled": "CaDiCaL", "crate": cadical.group(1) if cadical else None,
                                                                                   "sysCrate": cadical_sys.group(1) if cadical_sys else None, "z3": z3v},
                        models={"folder": "lib/models", "files": len(models), "sha256": models_digest}, tools=tools,
                        historical={"jdk": "Temurin 21.0.13+9 (the Codec C03/C04 receipts and example 341's binding); Temurin 25.0.5+8 is the "
                                           "historical benchmark profile (lib/benchmark/results.json environment)",
                                    "jbmc": "6.11.0, Ubuntu 24.04 package at /usr/bin/jbmc"})


# ------------------------------------------------------------------------------------------------------ dispatch

STEPS = {("utf8-grid", "io-jar"): utf8_io_jar, ("utf8-grid", "smoke"): utf8_smoke,
         ("codec-stream", "side-1.14"): lambda r: codec_side(r, "1.14"), ("codec-stream", "side-1.15"): lambda r: codec_side(r, "1.15"),
         ("codec-stream", "lean"): codec_lean,
         ("xxh32-stream", "spec"): xxh32_spec,
         ("xxh32-stream", "side-1.7.1"): lambda r: xxh32_side(r, "1.7.1"), ("xxh32-stream", "side-1.8.0"): lambda r: xxh32_side(r, "1.8.0"),
         ("matched-checker", "build"): checker_build}


def main(argv) -> int:
    if len(argv) != 3 or (argv[1], argv[2]) not in STEPS:
        print(f"usage: step.py CASE STEP, one of: {', '.join(' '.join(k) for k in STEPS)}", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    report = Report(argv[2])
    print(f"case={argv[1]} step={argv[2]} door={os.environ.get('ITL_READINESS_DOOR', 'none')} phase={os.environ.get('ITL_READINESS_PHASE', '')}", flush=True)
    try:
        STEPS[(argv[1], argv[2])](report)
    except (Stop, subprocess.TimeoutExpired, OSError, KeyError, ValueError) as e:
        report.check("step-completed", False, f"{type(e).__name__}: {e}")
    ok = report.write()
    print(f"{argv[1]} {argv[2]}: {'passed' if ok else 'FAILED'} ({sum(c[1] for c in report.cases)}/{len(report.cases)} checks)", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
