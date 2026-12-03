#!/usr/bin/env python3
"""The task template of a setup: one step of a case's `landed-tests` or `exact-sources` task.

    python3 jobs/case_task.py SPEC STEP OUT

Every setup of merged pull requests used to carry its own `case_task.sh`, adapted from the one before, with the
lessons of each withheld log written into it by hand (VF-097, 2026-12-01: seven copies under verification/). This is
the one a setup starts from. `jobs/setup.py expand` writes a case's SPEC (`itl-case-task/v1`) from the request, the
machine's mirror of the repository and the repository's build profile (jobs/profiles/OWNER/REPO.json); a readiness
operation runs the step, and so does the job that consumes it.

  STEP  fix            build the case's jars at the fix and run the landed test classes there
        parent         the same at the parent, with the parent's own copies of the landed classes
        transplant     the parent with the fix's changed test files laid over it; evidence, never a gate
        source-fix, source-parent
                       the changed module compiled from its exact pinned sources, resources and version template with
                       javac alone, for a pin whose build can no longer be configured (a SNAPSHOT parent that has gone)
  OUT   reports/STEP/**/TEST-*.xml, tests-STEP.json, artifacts-STEP.json, and for Maven classpath-STEP/MODULE.txt

What the template decides, each recorded in tests-STEP.json (`decisions`) so that the setup record can say it:

- **The checkout.** The pin is fetched by its id, at depth 1, from the bare mirror into a repository of the step's
  own, and HEAD is checked to be the pin. A shared clone (`git clone --shared`) fails in the job sandbox for every
  pin no branch or tag reaches: 45 of 47 first tasks of a setup were withheld for it.
- **The landed test classes** are the changed test files that exist at the fix. At the parent the step runs the
  parent's own copies of them. Where the parent has none, or its copies run no test, the parent side is
  **build-only**, by itself: it builds the jars, and `parentSide` says which of the two it was. A class the landing
  deleted or renamed away is no landed class.
- **Byte Buddy's agent** is loaded when a test JVM starts, whenever that JVM's class path holds it (Mockito brings
  it): an older agent cannot attach to its own JVM inside the sandbox. Maven's forked JVMs get a small agent of this
  file's through JDK_JAVA_OPTIONS, which looks for `byte-buddy-agent-*.jar` on the JVM's own class path and hands it
  the instrumentation; a Gradle test task gets `-javaagent:` with the jar of its own class path. `agentPreload` says
  which JVMs loaded which jar. A build's own `argLine` is left alone.
- **A Gradle user home** is the step's own, in the scratch folder, and is kept from run to run: a resolution makes
  it forget its failed lookups between rounds (jobs/readiness.py). A job that runs on the bundle has no scratch
  folder: there the home, the unpacked distribution and the compiled agent are the step's own work and go when it
  ends, so that nothing of them stays among the job's outputs.
- **The landed test files laid on the parent** (`transplant`) are written byte for byte, as the repository holds
  them: a test resource need not be text.
- **The JDKs** are the ones the spec names, each by its release: a folder of the machine, or an archive the view
  holds as a pinned input, unpacked here and checked to be that release. A Maven build gets a `toolchains.xml` that
  offers each JDK as the version it is. A JDK offered as another version is in the spec only with the judgment that
  allowed it (`aliases`), and the record of the step repeats it.
- **The repository's build profile**: each setting the spec carries has its reason and where it was seen; one with a
  condition (`when`) is applied only where the checked-out tree meets it, and `profile` lists what was applied.

Standard library only.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import archives  # noqa: E402

SPEC = "itl-case-task/v1"
STEPS = ("fix", "parent", "transplant", "source-fix", "source-parent")
TEST_FILE = re.compile(r"^(?:(.*)/)?src/test/(?:java/)?(.+)\.java$")
TEST_NAME = re.compile(r"^(Test\w*|\w*Tests?|\w*TestCase)$")           # what Surefire's default includes take
MAIN_FILE = re.compile(r"^(?:(.*)/)?src/(?:main/)?java/(.+)\.java$")
DEFAULT_LAYOUT = (MAIN_FILE, TEST_FILE)
CHECKOUT = "each pin fetched by its id from the bare mirror into a repository of the step's own (depth 1), then checked out"
# The checks of a build that say nothing about what its jars hold or what its tests show, and that an offline run
# cannot always make (a schema read from a project's site, a baseline fetched from a repository).
MAVEN_SKIPS = ("rat", "checkstyle", "spotbugs", "pmd", "cpd", "japicmp", "maven.javadoc", "jacoco", "animal.sniffer", "cyclonedx", "spdx", "enforcer",
               "spotless.check", "spotless.apply", "revapi", "license", "forbiddenapis", "bnd.baseline", "gpg", "maven.source", "sortpom", "impsort")

# A JVM's agent that hands Byte Buddy's own agent the instrumentation at start, when the JVM's class path holds it.
# It reads the class path the JVM was given, and the Class-Path of a jar that is its only entry (Surefire's booter).
PRELOAD = r'''
import java.io.File;
import java.io.FileWriter;
import java.lang.instrument.Instrumentation;
import java.util.ArrayList;
import java.util.List;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class ItlPreload {
    public static void premain(String log, Instrumentation instrumentation) {
        try {
            String agent = find();
            if (agent == null) {
                return;
            }
            instrumentation.appendToSystemClassLoaderSearch(new JarFile(agent));
            Class<?> installer = Class.forName("net.bytebuddy.agent.Installer", true, ClassLoader.getSystemClassLoader());
            installer.getMethod("premain", String.class, Instrumentation.class).invoke(null, "", instrumentation);
            note(log, "loaded " + agent);
        } catch (Throwable problem) {
            note(log, "failed " + problem);      // a test JVM is never failed by this: it then attaches as it would have
        }
    }

    private static String find() {
        List<String> entries = new ArrayList<String>();
        for (String key : new String[] {"java.class.path", "jdk.module.path"}) {
            String value = System.getProperty(key);
            if (value != null) {
                for (String entry : value.split(File.pathSeparator)) {
                    if (!entry.isEmpty()) {
                        entries.add(entry);
                    }
                }
            }
        }
        List<String> named = new ArrayList<String>();
        for (String entry : entries) {
            File file = new File(entry);
            if (!file.isFile() || !entry.endsWith(".jar")) {
                continue;
            }
            try (JarFile jar = new JarFile(file)) {
                Manifest manifest = jar.getManifest();
                String path = manifest == null ? null : manifest.getMainAttributes().getValue("Class-Path");
                if (path != null) {
                    for (String part : path.split(" ")) {
                        if (part.isEmpty()) {
                            continue;
                        }
                        try {
                            named.add(new File(file.getParentFile().toURI().resolve(part)).getPath());      // a URL, absolute or beside the jar, decoded
                        } catch (RuntimeException odd) {
                            named.add(new File(file.getParentFile(), part).getPath());
                        }
                    }
                }
            } catch (Exception unreadable) {
                // not a jar this can read: it names nothing
            }
        }
        entries.addAll(named);
        for (String entry : entries) {
            File file = new File(entry);
            if (file.getName().startsWith("byte-buddy-agent-") && file.getName().endsWith(".jar") && file.isFile()) {
                return file.getPath();
            }
        }
        return null;
    }

    private static void note(String log, String line) {
        if (log == null || log.isEmpty()) {
            return;
        }
        try (FileWriter out = new FileWriter(log, true)) {
            out.write("jvm " + ProcessHandleId.pid() + " " + line + "\n");
        } catch (Throwable ignored) {
            // nowhere to say it (a JVM without java.management included): a test JVM never fails for this note
        }
    }

    private static final class ProcessHandleId {
        static String pid() {
            String name = java.lang.management.ManagementFactory.getRuntimeMXBean().getName();
            return name.contains("@") ? name.substring(0, name.indexOf('@')) : name;
        }
    }
}
'''

# For a Gradle build: each test task's JVMs get the agent of that task's own class path, when it holds one.
GRADLE_PRELOAD = r'''
gradle.allprojects { project ->
    project.tasks.withType(org.gradle.api.tasks.testing.Test).configureEach { task ->
        task.doFirst {
            def agent = task.classpath.files.find { it.name ==~ /byte-buddy-agent-.*\.jar/ }
            if (agent != null) {
                task.jvmArgs("-javaagent:${agent}")
                def log = System.getenv('ITL_PRELOAD_LOG')
                if (log) {
                    new File(log).append("gradle ${task.path} loaded ${agent}\n")
                }
            }
        }
    }
}
'''


class Stop(Exception):
    """The step cannot go on, and says why."""


def run(cmd, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], text=True, **kwargs)


def git(repo, *args) -> str:
    done = run(["git", "-C", repo, *args], capture_output=True)
    if done.returncode:
        raise Stop(f"git {' '.join(args[:3])} failed in {repo}: {done.stderr.strip()[-300:]}")
    return done.stdout


def git_bytes(repo, *args) -> bytes:
    """A file as the repository holds it, byte for byte: a resource need not be text, and its line ends are its own."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if done.returncode:
        raise Stop(f"git {' '.join(args[:3])} failed in {repo}: {done.stderr.decode(errors='replace').strip()[-300:]}")
    return done.stdout


# ------------------------------------------------------------------------------------------------- what to run

def use_layout(layout: dict | None) -> None:
    """Read changed files by a project's own source layout (a build profile's `layout`), where its production and
    test sources are not under src/main/java and src/test/java: Guava's are MODULE/src and MODULE/test."""
    global MAIN_FILE, TEST_FILE
    MAIN_FILE = re.compile(layout["main"]) if layout else DEFAULT_LAYOUT[0]
    TEST_FILE = re.compile(layout["test"]) if layout else DEFAULT_LAYOUT[1]


def test_class(path: str) -> tuple[str, str] | None:
    """A changed file as (module folder, class name) when it is a test class by where it is and how it is named."""
    m = TEST_FILE.match(path)
    if not m or not TEST_NAME.match(m.group(2).rsplit("/", 1)[-1]):
        return None
    return (m.group(1) or "."), m.group(2).replace("/", ".")


def landed(changed: list[str], at_fix: set[str]) -> list[str]:
    """The landed test files: the changed test classes that exist at the fix. One the landing deleted, or renamed
    away, is not one: Avro #3822 renamed a dormant class, and the parent's copy of the old name was run as if the
    landing had meant it (VF-097 item 10)."""
    return [f for f in changed if test_class(f) and f in at_fix]


def is_abstract(text: str, simple: str) -> bool:
    return re.search(r"\babstract\s+(?:static\s+)?class\s+" + re.escape(simple) + r"\b", text) is not None


def plan(tree: Path, files: list[str], explicit: list[str] = (), skip: list[str] = ()) -> tuple[list[tuple[str, str]], list[str]]:
    """The classes a step runs, as (module folder, class), and the landed files this tree does not hold. `files`:
    the landed test files; one the tree lacks is left out and named. An abstract class is run through its concrete
    subclasses in the same test tree, since it runs nothing by itself. `explicit` (MODULE:CLASS) replaces the landed
    classes for a case whose landing changed no test."""
    if explicit:
        chosen = [tuple(item.split(":", 1)) if ":" in item else (".", item) for item in explicit]
        return [c for c in chosen if c[1] not in skip], []
    chosen, absent, seen = [], [], set()
    for f in files:
        module, name = test_class(f)
        if not (tree / f).is_file():
            absent.append(name)
            continue
        simple = name.rsplit(".", 1)[-1]
        if not is_abstract((tree / f).read_text(errors="replace"), simple):
            chosen.append((module, name))
            continue
        root = tree / f[: len(f) - len(name.replace(".", "/") + ".java")].rstrip("/")
        texts = {p: p.read_text(errors="replace") for p in root.rglob("*.java")}
        frontier, known = [simple], {simple}
        while frontier:
            parent = frontier.pop()
            for p, text in texts.items():
                child = p.stem
                if child in known or not re.search(r"\bextends\s+(?:[\w.]+\.)?" + re.escape(parent) + r"\b", text):
                    continue
                known.add(child)
                frontier.append(child)
                if not is_abstract(text, child):
                    chosen.append((module, p.relative_to(root).with_suffix("").as_posix().replace("/", ".")))
    out = []
    for item in chosen:
        if item not in seen and item[1] not in skip:
            seen.add(item)
            out.append(item)
    return out, absent


def parent_side(step: str, landed_files: list[str], chosen: list, ran: int | None) -> dict | None:
    """What the parent side of a case is, for its record: `tests` when the parent's own copies of the landed classes
    ran, else `build-only` with which of the two reasons it was. Decided here and not set by hand (VF-097 item 10:
    jackson-core #1636's class has no test at the parent, Avro #3822's is not there)."""
    if step != "parent":
        return None
    if not chosen:
        return {"mode": "build-only", "why": "absent", "said": "the parent holds none of the landed test classes" if landed_files else "the landing changed no test class"}
    if ran == 0:
        return {"mode": "build-only", "why": "ran-nothing", "said": "the parent's copies of the landed test classes ran no test"}
    return {"mode": "tests", "ran": ran} if ran is not None else {"mode": "tests"}


def modules_of(changed: list[str]) -> tuple[list[str], list[str]]:
    """The modules whose production code the landing changed, and the changed production classes by their path."""
    found = [MAIN_FILE.match(f) for f in changed]
    found = [m for f, m in zip(changed, found) if m and "/src/test/" not in "/" + f and not TEST_FILE.match(f)]
    return sorted({m.group(1) or "." for m in found}), [m.group(2) for m in found]


# ------------------------------------------------------------------------------------------------- the profile

def applies(setting: dict, tree: Path) -> str | None:
    """Why a profile's setting does not apply to this tree, or None when it does. `when`: the paths the tree must
    hold (`pathExists`) and must not (`pathAbsent`)."""
    when = setting.get("when") or {}
    for path in when.get("pathExists") or []:
        if not (tree / path).exists():
            return f"the tree has no {path}"
    for path in when.get("pathAbsent") or []:
        if (tree / path).exists():
            return f"the tree has {path}"
    return None


def settled(settings: list[dict], tree: Path) -> tuple[dict, list[dict]]:
    """A spec's profile settings as one set of values for this tree, and what became of each. Lists add up (flags,
    modules, commands to prepare with), a mapping is merged, anything else is the last one said."""
    values: dict = {}
    said = []
    for setting in settings:
        why_not = applies(setting, tree)
        said.append({"id": setting.get("id"), "applied": why_not is None, **({"why": why_not} if why_not else {})})
        if why_not:
            continue
        for key, value in (setting.get("set") or {}).items():
            if isinstance(value, list):
                values[key] = [*values.get(key, []), *value]
            elif isinstance(value, dict):
                values[key] = {**values.get(key, {}), **value}
            else:
                values[key] = value
    return values, said


# ------------------------------------------------------------------------------------------------- the JDKs

def release_of(home: Path) -> dict:
    """What a JDK says it is, from its `release` file."""
    said = {}
    try:
        for line in (home / "release").read_text(errors="replace").splitlines():
            key, _, value = line.partition("=")
            said[key.strip()] = value.strip().strip('"')
    except OSError:
        pass
    return {"version": said.get("JAVA_RUNTIME_VERSION") or said.get("JAVA_VERSION"), "feature": feature_of(said.get("JAVA_VERSION") or ""),
            "implementor": said.get("IMPLEMENTOR")}


def feature_of(version: str) -> int | None:
    m = re.match(r"(?:1\.)?(\d+)", version or "")
    return int(m.group(1)) if m else None


def jdk_home(entry: dict, view: Path | None, scratch: Path) -> Path:
    """Where a JDK of the spec is: a folder of the machine, or an archive of the view (a pinned input, held to its
    digest by the resolution that staged it), unpacked once into the scratch folder. Either is checked to be the
    release the spec names, where it names one: a JDK that is another release is not used in its place."""
    if entry.get("path"):
        home = Path(os.path.expanduser(entry["path"]))
    else:
        if view is None:
            raise Stop(f"the JDK {entry.get('id')} is an archive of the view, and the step has no view")
        archive = view / entry["archive"]
        if not archive.is_file():
            raise Stop(f"the JDK {entry.get('id')} is not pinned at {entry['archive']} in the view ({view})")
        into = scratch / "jdks" / re.sub(r"[^A-Za-z0-9._+-]", "_", Path(entry["archive"]).name)
        if not list(into.glob("*/release")) and not (into / "release").is_file():
            shutil.rmtree(into, ignore_errors=True)
            into.mkdir(parents=True)
            with tarfile.open(archive) as packed:
                packed.extractall(into, filter="tar")
        home = into if (into / "release").is_file() else next((p.parent for p in sorted(into.glob("*/release"))), into)
    if not (home / "bin/java").is_file():
        raise Stop(f"the JDK {entry.get('id')} is not at {home}")
    said = release_of(home)
    if entry.get("version") and str(said["version"]).removesuffix("-LTS") != entry["version"].removesuffix("-LTS"):
        raise Stop(f"the JDK at {home} is {said['version']}, not the {entry['version']} the spec names for {entry.get('id')}")
    if entry.get("feature") and said["feature"] != int(entry["feature"]):
        raise Stop(f"the JDK at {home} is a JDK {said['feature']}, not the {entry['feature']} the spec names for {entry.get('id')}")
    return home


def toolchains_xml(homes: dict[str, Path], releases: dict[str, dict], aliases: list[dict]) -> str:
    """Maven's toolchains: each JDK offered as the version it is. One offered as another version is an alias the
    spec carries with its judgment; nothing else puts a JDK under a number that is not its own (VF-097 item 13: a
    setup's file offered Temurin 25 as the 27 Guava's build selects)."""
    rows = [(str(releases[i]["feature"]), homes[i]) for i in homes]
    rows += [(str(a["offeredAs"]), homes[a["jdk"]]) for a in aliases if a.get("jdk") in homes]
    body = "".join(f"<toolchain><type>jdk</type><provides><version>{version}</version><vendor>temurin</vendor></provides>"
                   f"<configuration><jdkHome>{home}</jdkHome></configuration></toolchain>\n" for version, home in rows)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<toolchains>\n{body}</toolchains>\n'


# ------------------------------------------------------------------------------------------------- the agent

def preload_agent(java_home: Path, scratch: Path) -> Path | None:
    """The agent of this file, compiled once into the scratch folder: the jar a test JVM is started with."""
    folder = scratch / "itl-preload"
    jar = folder / "itl-preload.jar"
    if jar.is_file():
        return jar
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "classes").mkdir(parents=True)
    (folder / "ItlPreload.java").write_text(PRELOAD)
    (folder / "manifest.txt").write_text("Premain-Class: ItlPreload\nCan-Redefine-Classes: true\nCan-Retransform-Classes: true\n"
                                         "Can-Set-Native-Method-Prefix: true\n")
    for release in (["--release", "8"], ["--release", "11"], ["--release", "17"], []):      # as old as a forked test JVM may be, as far as this javac can still say so
        done = run([java_home / "bin/javac", *release, "-nowarn", "-d", folder / "classes", folder / "ItlPreload.java"], capture_output=True)
        if done.returncode == 0:
            break
    else:
        print(f"the agent that preloads Byte Buddy's did not compile, so nothing is preloaded: {done.stderr.strip()[-300:]}")
        return None
    packed = folder / "packing.jar"
    if run([java_home / "bin/jar", "cfm", packed, folder / "manifest.txt", "-C", folder / "classes", "."], capture_output=True).returncode:
        return None
    os.replace(packed, jar)
    return jar


def preloads(log: Path) -> dict:
    """What the JVMs of a step said of the agent: how many loaded Byte Buddy's, and which jars."""
    try:
        lines = log.read_text(errors="replace").splitlines()
    except OSError:
        lines = []
    loaded = [line.split(" loaded ", 1)[1] for line in lines if " loaded " in line]
    failed = [line.split(" failed ", 1)[1] for line in lines if " failed " in line]
    jars = sorted(set(loaded))
    return {"jvms": len(loaded), "agents": [{"jar": Path(j).name, "sha256": archives.identity(Path(j))["sha256"] if Path(j).is_file() else None} for j in jars],
            **({"failed": failed[:5]} if failed else {})}


# ------------------------------------------------------------------------------------------------- the step

def checkout(mirror: str, revision: str, tree: Path) -> None:
    """One pinned revision into a repository of the step's own: fetched by its id, at depth 1, from the bare mirror.
    The mirror's upload-pack is told to serve any commit id, since a pin is often reachable from no branch or tag
    there (a pin job fetched it by id)."""
    git(mirror, "cat-file", "-e", f"{revision}^{{commit}}")
    done = run(["git", "-c", "init.defaultBranch=pin", "init", "-q", tree], capture_output=True)
    for cmd in (["fetch", "-q", "--no-tags", "--depth=1", "--upload-pack=git -c uploadpack.allowAnySHA1InWant=true upload-pack", mirror, revision],
                ["-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "FETCH_HEAD"]):
        if done.returncode == 0:
            done = run(["git", "-C", tree, *cmd], capture_output=True)
    if done.returncode:
        raise Stop(f"checkout of {revision} failed ({done.stderr.strip()[-300:]}); in the mirror it is a "
                   f"{run(['git', '-C', mirror, 'cat-file', '-t', revision], capture_output=True).stdout.strip()}")
    if git(tree, "rev-parse", "HEAD").strip() != revision:
        raise Stop(f"HEAD is not {revision}")


def counted(folder: Path) -> tuple[dict, list[str]]:
    counts, failing = {"reports": 0, "tests": 0, "failures": 0, "errors": 0, "skipped": 0}, []
    for path in sorted(glob.glob(str(folder / "**/TEST-*.xml"), recursive=True)):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            continue
        counts["reports"] += 1
        for key in ("tests", "failures", "errors", "skipped"):
            counts[key] += int(root.get(key, 0))
        for case in root.iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                failing.append(f"{case.get('classname')}.{case.get('name')}")
    return counts, sorted(failing)


def inventory(case: str, step: str, revision: str, keep: Path, prefixes: list[str], how: str) -> dict:
    """The archives a step kept, each at both levels (its bytes, its entries: jobs/archives.py) with every entry's
    digest, so that a later build of the same revision can be bound to it by what it holds, and the classes compiled
    from the revision's changed production files."""
    rows = []
    for jar in sorted(keep.glob("*.jar")):
        read = archives.identity(jar, with_members=True)
        listed = read.get("members") or {}
        changed = {name: digest for name, digest in sorted(listed.items())
                   if name.endswith(".class") and any(name[:-6] == p or name[:-6].startswith(p + "$") for p in prefixes)}
        rows.append({"name": jar.name, "bytes": read["bytes"], "sha256": read["sha256"], "entries": read["entries"], "members": listed, "changedClasses": changed})
    return {"case": case, "step": step, "revision": revision, "how": how, "jars": rows, "changedSources": prefixes}


def binding_control(kept: dict, keep: Path, work: Path) -> dict | None:
    """The control of the entry-level comparison, on one archive this step kept: packed again with other times and
    in another order it is bound at the level of its entries, and with one changed class (or, where it holds none
    of the landing's, its first entry) it is not bound, and the difference names that entry alone. Two builds of one
    revision are compared so (VF-097 item 14); this shows on this very archive that the comparison still tells a
    different class apart. None where the step kept no archive."""
    row = next((j for j in kept["jars"] if j["changedClasses"]), None) or next((j for j in kept["jars"] if j.get("members")), None)
    if row is None:
        return None
    victim = next(iter(row["changedClasses"]), None) or next(name for name in sorted(row["members"]) if not name.endswith("/"))
    folder = work / "binding-control"
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(keep / row["name"]) as source:
        contents = [(info.filename, source.read(info)) for info in source.infolist()]
    for name, changed in (("repacked.jar", False), ("changed.jar", True)):
        with zipfile.ZipFile(folder / name, "w", zipfile.ZIP_DEFLATED) as target:
            for entry, data in reversed(contents):
                target.writestr(zipfile.ZipInfo(entry, (2001, 2, 3, 4, 5, 6)), data + b"\0" if changed and entry == victim else data)
    repacked, changed = (archives.identity(folder / name, with_members=True) for name in ("repacked.jar", "changed.jar"))
    differs = archives.differences(row["members"], changed.get("members") or {})
    shutil.rmtree(folder, ignore_errors=True)
    return {"archive": row["name"], "entry": victim, "repacked": archives.bound(row, repacked), "changed": archives.bound(row, changed), "differences": differs,
            "holds": archives.bound(row, repacked) == "entries" and archives.bound(row, changed) is None and differs == {"added": [], "removed": [], "changed": [victim]}}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3 or argv[1] not in STEPS:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    spec = json.loads(Path(argv[0]).read_text())
    if spec.get("schema") != SPEC:
        print(f"{argv[0]} is not a case's spec ({SPEC})", file=sys.stderr)
        return 2
    use_layout(spec.get("layout"))
    try:
        return step_of(spec, argv[1], Path(argv[2]))
    except Stop as e:
        print(f"case_task: {e}")
        return 2


def step_of(spec: dict, step: str, out: Path) -> int:
    case = spec["case"]
    out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    mirror = os.path.expanduser(spec["mirror"])
    side = "fix" if step in ("fix", "source-fix") else "parent"
    revision = spec["revisions"][side]
    view = Path(v) if (v := os.environ.get(spec.get("viewEnv") or "ITL_READINESS_VIEW") or os.environ.get("ITL_READINESS_VIEW")) else None
    # A resolution gives its steps a scratch folder that lasts from round to round: the unpacked distribution, the
    # Gradle home and the compiled agent are kept there. A job that runs on the bundle has none, and there they are
    # the step's own work, which goes when the step ends, and never stay in the folder of its outputs.
    lasting = os.environ.get("ITL_READINESS_SCRATCH")
    work = Path(tempfile.mkdtemp(prefix=f".build-{case}-{step}-", dir=lasting or out))
    scratch = Path(lasting) if lasting else work
    try:
        return built(spec, step, side, revision, mirror, view, scratch, work, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def built(spec, step, side, revision, mirror, view, scratch, work, out) -> int:
    case, tool = spec["case"], spec["tool"]
    tree = work / "tree"
    checkout(mirror, revision, tree)
    base = (spec.get("base") or "").strip("/")
    inside = (lambda f: f[len(base) + 1:] if base and f.startswith(base + "/") else (None if base else f))
    changed = [g for f in git(mirror, "diff", "--no-renames", "--name-only", spec["revisions"]["parent"], spec["revisions"]["fix"]).split() if (g := inside(f))]
    at_fix = {g for f in git(mirror, "ls-tree", "-r", "--name-only", spec["revisions"]["fix"]).split() if (g := inside(f))}
    root = tree / base if base else tree
    values, profile = settled(spec.get("settings") or [], root)
    if step.startswith("source-"):
        return from_sources(spec, step, revision, mirror, view, scratch, work, out, root, changed, values, profile)
    files = landed(changed, at_fix)
    if step == "transplant":
        for f in [f for f in changed if "/src/test/" in "/" + f or TEST_FILE.match(f)]:
            target = root / f
            if f in at_fix:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(git_bytes(mirror, "show", f"{spec['revisions']['fix']}:{(base + '/' if base else '') + f}"))
                print(f"transplanted {f}")
            else:
                target.unlink(missing_ok=True)
                print(f"removed {f} (deleted by the landing)")
    chosen, absent = plan(root, files, spec.get("tests") or [], spec.get("skipTests") or [])
    main_modules, main_classes = modules_of(changed)
    jar_modules = spec.get("jarModules") or main_modules
    test_modules = sorted({m for m, _ in chosen})
    allow_failures = step == "transplant" or (step == "parent" and spec.get("parentFailures") == "allowed")
    # The JDKs, each by its release, and the one the build tool runs on.
    homes = {j["id"]: jdk_home(j, view, scratch) for j in spec["jdks"]}
    releases = {i: release_of(home) for i, home in homes.items()}
    java_home = homes[spec["jdk"]]
    print(f"case={case} step={step} revision={revision} tool={tool} door={os.environ.get('ITL_READINESS_DOOR', 'none')} phase={os.environ.get('ITL_READINESS_PHASE', '')}")
    print(f"jdks: {', '.join(f'{i}={r['version']}' for i, r in releases.items())}; the build runs on {spec['jdk']}")
    print(f"main modules: {' '.join(main_modules)}; landed test classes at this pin: {' '.join(c for _, c in chosen)}" + (f"; not at this pin: {' '.join(absent)}" if absent else ""))
    for row in profile:
        print(f"profile setting {row['id']}: " + ("applied" if row["applied"] else f"not applied ({row['why']})"))
    env = {**os.environ, **{k: str(v) for k, v in (values.get("env") or {}).items()}, "JAVA_HOME": str(java_home), "PATH": f"{java_home}/bin:{os.environ.get('PATH', '')}"}
    for argv in values.get("prepare") or []:      # what the project's own wrapper script does before a build, which the step does in its place
        done = run([a.replace("{java}", str(java_home / "bin/java")) for a in argv], cwd=root, env=env)
        if done.returncode:
            raise Stop(f"a step of the profile's preparation failed: {' '.join(argv)[:200]}")
    preload_log = work / "preload.log"
    env["ITL_PRELOAD_LOG"] = str(preload_log)
    wanted = bool(chosen) and values.get("agentPreload", "auto") != "off"
    door = os.environ.get("ITL_READINESS_DOOR")
    if tool == "maven":
        maven = Path(os.path.expanduser(spec["maven"]))
        chains = work / "toolchains.xml"
        chains.write_text(toolchains_xml(homes, releases, spec.get("aliases") or []))
        # A plugin that reads the home's toolchains and not Maven's own manager (Guava's toolchains-maven-plugin,
        # which downloads a JDK it does not find there) is given the same file. Only in the empty home of prepared
        # inputs, and never over a file that is there: a person's home is not this step's to write.
        home_chains = Path.home() / ".m2/toolchains.xml"
        if view is not None and not home_chains.exists():
            home_chains.parent.mkdir(parents=True, exist_ok=True)
            home_chains.write_text(chains.read_text())
        if wanted and (agent := preload_agent(java_home, scratch)):
            env["JDK_JAVA_OPTIONS"] = f"{env.get('JDK_JAVA_OPTIONS', '')} -javaagent:{agent}={preload_log}".strip()
        modules = sorted({m for m in [*jar_modules, *test_modules, *(values.get("alsoModules") or [])] if m != "."})
        selection = [f"-Dtest={','.join(f'{c},{c}$*' for _, c in chosen)}", "-Dsurefire.failIfNoSpecifiedTests=false"] if chosen else ["-DskipTests"]
        classpath = [] if step == "transplant" else ["dependency:build-classpath", "-Dmdep.includeScope=runtime", "-Dmdep.outputFile=target/itl-runtime-classpath.txt"]
        cmd = [maven / "bin/mvn", "-B", "-e", "--no-transfer-progress", *([] if door else ["-o"]),
               *(["-Dmaven.test.failure.ignore=true"] if allow_failures else []), *(["-pl", ",".join(modules), "-am"] if modules else []),
               "--global-toolchains", chains, "--toolchains", chains, *(f"-D{name}.skip=true" for name in MAVEN_SKIPS),
               *(values.get("mavenFlags") or []), *selection, "package", *classpath]
        env["MAVEN_OPTS"] = env.get("MAVEN_OPTS") or "-Xmx2g"
        jar_dir = "target"
    else:
        props = (root / "gradle/wrapper/gradle-wrapper.properties").read_text() if (root / "gradle/wrapper/gradle-wrapper.properties").is_file() else ""
        named = re.search(r"^distributionUrl=.*gradle-(.+)-(bin|all)\.zip", props, re.M)
        if not named:
            raise Stop(f"no Gradle wrapper version at {revision}")
        version, kind = named.groups()
        packed = (view / f"downloads/gradle-{version}-{kind}.zip") if view else None
        if packed is None or not packed.is_file():
            raise Stop(f"Gradle {version} is not pinned at downloads/gradle-{version}-{kind}.zip in the view ({view})")
        dist = scratch / f"gradle-dist-{version}"
        if not (dist / f"gradle-{version}/bin/gradle").is_file():
            unpacking = work / f"gradle-dist-{version}"       # whole or not at all: a run that is stopped leaves no half of it
            with zipfile.ZipFile(packed) as z:
                z.extractall(unpacking)
            for tool_file in (unpacking / f"gradle-{version}/bin").iterdir():
                tool_file.chmod(0o755)
            if unpacking != dist:
                shutil.rmtree(dist, ignore_errors=True)
                os.replace(unpacking, dist)
        # The step's own home, kept from run to run: a resolution clears its failed lookups between rounds.
        env["GRADLE_USER_HOME"] = str(scratch / f"gradle-home-{case}-{step}")
        Path(env["GRADLE_USER_HOME"]).mkdir(parents=True, exist_ok=True)
        if values.get("gradleTmp") == "project":
            (root / ".gradle/tmp").mkdir(parents=True, exist_ok=True)
            env["GRADLE_OPTS"] = f"{env.get('GRADLE_OPTS', '')} -Djava.io.tmpdir={root / '.gradle/tmp'}".strip()
        for i, home in homes.items():
            env[f"JDK{releases[i]['feature']}"] = env[f"JAVA{releases[i]['feature']}_HOME"] = str(home)
        inits = [os.environ["ITL_READINESS_GRADLE_INIT"]] if os.environ.get("ITL_READINESS_GRADLE_INIT") else []
        if wanted:
            (work / "preload.init.gradle").write_text(GRADLE_PRELOAD)
            inits.append(str(work / "preload.init.gradle"))
        tasks, previous = [], None
        for module, name in sorted(chosen):
            path = ":" + module.replace("/", ":") if module != "." else ""
            if path != previous:
                tasks.append(f"{path}:test")
                previous = path
            tasks += ["--tests", name]
        if step != "transplant":
            tasks += [(":" + m.replace("/", ":") if m != "." else "") + ":jar" for m in jar_modules]
        cmd = [dist / f"gradle-{version}/bin/gradle", *([] if door else ["--offline"]), *(a for init in inits for a in ("-I", init)),
               "--no-daemon", "--console=plain", "--max-workers=4", "--no-build-cache", "-Dorg.gradle.caching=false", "--no-configuration-cache", "--no-scan",
               "-Pkotlin.compiler.execution.strategy=in-process", "-Porg.gradle.java.installations.auto-detect=false",
               "-Porg.gradle.java.installations.auto-download=false", f"-Porg.gradle.java.installations.paths={','.join(str(h) for h in homes.values())}",
               f"-Dmaven.repo.local={work / 'mavenlocal-empty'}", *(values.get("gradleFlags") or []), "--continue", *tasks]
        # (--continue: a task that fails does not stop the others, so a round of a resolution asks its door for
        # everything the build can reach and not for the first thing it lacks. The build still fails when one did.)
        jar_dir = "build/libs"
    print("build: " + " ".join(str(c) for c in cmd)[:4000])
    sys.stdout.flush()
    code = run(cmd, cwd=root, env=env).returncode
    print(f"build-exit={code}")
    reports = out / "reports" / step
    shutil.rmtree(reports, ignore_errors=True)
    reports.mkdir(parents=True)
    for pattern in ("**/target/surefire-reports/TEST-*.xml", "**/build/test-results/test/TEST-*.xml"):
        for report in root.glob(pattern):
            into = reports / report.parent.relative_to(root).as_posix().replace("/", "_")
            into.mkdir(parents=True, exist_ok=True)
            shutil.copy(report, into)
    counts, failing = counted(reports)
    ran = counts["tests"] - counts["skipped"]
    keep = None
    if step != "transplant":
        keep = Path(os.environ.get("CASE_JARS_TO") or out / "artifacts") / step
        shutil.rmtree(keep, ignore_errors=True)
        keep.mkdir(parents=True)
        for module in jar_modules:
            for jar in sorted((root / module / jar_dir).glob("*.jar")):
                if not jar.name.endswith(("-sources.jar", "-javadoc.jar", "-tests.jar", "-test.jar", "-test-fixtures.jar")) and not jar.name.startswith("original-"):
                    shutil.copy(jar, keep)
            listed = root / module / "target/itl-runtime-classpath.txt"
            if tool == "maven" and listed.is_file():
                (out / f"classpath-{step}").mkdir(exist_ok=True)
                text = listed.read_text().replace(str(Path.home() / ".m2/repository"), "$M2").replace(os.environ.get("ITL_READINESS_M2") or "/nonexistent", "$M2")
                (out / f"classpath-{step}" / (module.replace("/", "_") + ".txt")).write_text(text)
    parent = parent_side(step, files, chosen, ran)
    record = {"case": case, "step": step, "revision": revision, "buildExit": code, "landedClasses": [c for _, c in chosen], **counts, "failing": failing,
              "decisions": {"checkout": CHECKOUT, "jdks": releases, "buildOn": spec["jdk"], "profile": profile,
                            **({"aliases": spec["aliases"]} if spec.get("aliases") else {}),
                            **({"parentSide": parent} if parent else {}),
                            **({"notAtThisPin": absent} if absent else {}),
                            **({"gradleHome": "the step's own, " + ("kept from run to run" if scratch != work else "removed with the step")} if tool == "gradle" else {}),
                            "agentPreload": {"asked": wanted, **preloads(preload_log)}}}
    if step == "transplant":
        record["verdict"] = "fails" if failing else ("passes" if ran and code == 0 else "does-not-build")
    (out / f"tests-{step}.json").write_text(json.dumps(record, sort_keys=True) + "\n")
    print(json.dumps(record, sort_keys=True))
    kept = None
    if keep is not None:
        kept = inventory(case, step, revision, keep, main_classes, f"{tool} on {releases[spec['jdk']]['version']}")
        control = binding_control(kept, keep, work)
        if control:
            kept["bindingControl"] = control
            print(f"binding control on {control['archive']}: packed again it is bound at the level of its {control['repacked']}; with {control['entry']} changed it is "
                  + ("not bound" if control["changed"] is None else f"STILL BOUND ({control['changed']})"))
        (out / f"artifacts-{step}.json").write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n")
        print(f"{len(kept['jars'])} jar(s) kept; changed classes found: {sum(len(j['changedClasses']) for j in kept['jars'])}")
        if control and not control["holds"]:
            return 1                                   # a comparison that cannot tell a changed class apart binds nothing
    if step == "transplant":
        return 0                                       # evidence, not a gate: the verdict says what happened
    if chosen and not ran and not (parent and parent["mode"] == "build-only"):
        return 1                                       # landed classes were asked for and the build ran none
    # A kept jar must hold the classes compiled from the changed production files; a landing that changed none
    # (a test alone) must leave the jars it was asked to keep, if any.
    has_jars = any(j["changedClasses"] for j in kept["jars"]) if main_classes else (bool(kept["jars"]) or not jar_modules)
    # (Gradle ends a build with a failed test in failure whatever else it built; where failures are allowed, the
    # tests that ran and the jars that are there decide.)
    whole = code == 0 or (allow_failures and bool(failing) and bool(ran))
    return 0 if whole and (not failing or allow_failures) and has_jars else 1


# ------------------------------------------------------------------------------------------------- exact sources

def pom_of(path: Path) -> dict:
    """What a POM says of its own module, read without its parent: its coordinates (a module that names none takes
    its parent's group and version, as Maven does), its properties, and its dependencies that are not for tests."""
    root = ET.parse(path).getroot()
    ns = root.tag[: root.tag.index("}") + 1] if root.tag.startswith("{") else ""
    text = lambda node, name: (node.findtext(ns + name) or "").strip() if node is not None else ""      # noqa: E731
    parent = root.find(ns + "parent")
    properties = {p.tag[len(ns):]: (p.text or "").strip() for p in root.findall(ns + "properties/*")}
    coordinates = {"groupId": text(root, "groupId") or text(parent, "groupId"), "artifactId": text(root, "artifactId"),
                   "version": text(root, "version") or text(parent, "version")}
    properties.update({"project.version": coordinates["version"], "project.groupId": coordinates["groupId"], "project.artifactId": coordinates["artifactId"]})

    def filled(value: str) -> str:
        for _ in range(5):
            value = re.sub(r"\$\{([^}]+)\}", lambda m: properties.get(m.group(1), m.group(0)), value)
        return value

    dependencies = []
    for d in root.findall(ns + "dependencies/*"):
        if text(d, "scope") in ("test", "system") or text(d, "optional") == "true":
            continue
        dependencies.append({"groupId": filled(text(d, "groupId")), "artifactId": text(d, "artifactId"), "version": filled(text(d, "version")),
                             "scope": text(d, "scope") or "compile"})
    return {**coordinates, "parent": {k: text(parent, k) for k in ("groupId", "artifactId", "version")} if parent is not None else None,
            "properties": properties, "dependencies": dependencies}


def from_sources(spec, step, revision, mirror, view, scratch, work, out, root, changed, values, profile) -> int:
    """The changed module compiled from its exact pinned sources with javac alone: every Java file under its source
    root but `module-info.java`, its resources, a version template filled from the POM's own coordinates where the
    profile names one, against the dependencies the module's own POM declares with a version it can state itself.
    For a pin whose build cannot be configured because a parent POM has gone: the project-depth run built the two
    Jackson Core class paths so by hand (VF-097 item 12). What it is not is recorded with it (`conditions`): the
    project's build did not run, so no plugin of it did (no shading, no annotation processing, no generated source
    but the version template), and a dependency whose version only the parent states is not on the class path."""
    case = spec["case"]
    homes = {j["id"]: jdk_home(j, view, scratch) for j in spec["jdks"]}
    java_home = homes[spec["jdk"]]
    main_modules, main_classes = modules_of(changed)
    if len(main_modules) != 1:
        raise Stop(f"an exact-sources build is of one module, and the landing changed production code in {len(main_modules)}: {' '.join(main_modules)}")
    module = root / main_modules[0]
    pom = pom_of(module / "pom.xml")
    release = values.get("javacRelease") or next((pom["properties"][k] for k in ("maven.compiler.release", "javac.target.version", "maven.compiler.target")
                                                  if re.fullmatch(r"\d+", pom["properties"].get(k, ""))), None)
    stated = [d for d in pom["dependencies"] if d["version"] and "${" not in d["version"] and not d["version"].endswith("-SNAPSHOT")]
    unstated = [f"{d['groupId']}:{d['artifactId']}:{d['version'] or '(no version)'}" for d in pom["dependencies"] if d not in stated]
    stated += [dict(zip(("groupId", "artifactId", "version"), c.split(":")), scope="compile") for c in values.get("sourceDependencies") or []]
    jars = work / "dependencies"
    jars.mkdir()
    if stated:
        # The declared dependencies alone, through a POM of the step's own that has no parent: Maven resolves them
        # at the door as any build's, and nothing of the project's build is read.
        rows = "".join(f"<dependency><groupId>{d['groupId']}</groupId><artifactId>{d['artifactId']}</artifactId><version>{d['version']}</version></dependency>" for d in stated)
        (work / "resolve").mkdir()
        (work / "resolve/pom.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>'
            f"<groupId>itl.exact-sources</groupId><artifactId>resolve</artifactId><version>1</version><packaging>pom</packaging><dependencies>{rows}</dependencies></project>\n")
        env = {**os.environ, "JAVA_HOME": str(java_home), "PATH": f"{java_home}/bin:{os.environ.get('PATH', '')}"}
        done = run([Path(os.path.expanduser(spec["maven"])) / "bin/mvn", "-B", "-e", "--no-transfer-progress", *([] if os.environ.get("ITL_READINESS_DOOR") else ["-o"]),
                    "org.apache.maven.plugins:maven-dependency-plugin:3.9.0:copy-dependencies", f"-DoutputDirectory={jars}", "-DincludeScope=runtime"], cwd=work / "resolve", env=env)
        if done.returncode:
            return 1
    sources = [p for p in sorted((module / "src/main/java").rglob("*.java")) if p.name != "module-info.java"]
    generated = work / "generated"
    template = values.get("sourceTemplate")
    made = []
    if template:
        for raw in sorted((module / "src/main/java").rglob("*" + template["suffix"])):
            relative = raw.relative_to(module / "src/main/java")
            tokens = {"package": relative.parent.as_posix().replace("/", "."), "version": pom["version"], "groupId": pom["groupId"], "artifactId": pom["artifactId"]}
            text = raw.read_text()
            for token, value in template["tokens"].items():
                text = text.replace(token, value.format(**tokens))
            target = generated / relative.as_posix()[: -len(template["suffix"])]
            target = target.with_suffix(".java") if target.suffix != ".java" else target
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            made.append(target)
    classes = work / "classes"
    classes.mkdir()
    (work / "sources.txt").write_text("\n".join(str(p) for p in [*sources, *made]) + "\n")
    cmd = [java_home / "bin/javac", *(["--release", str(release)] if release else []), "-proc:none", "-g", "-parameters", "-nowarn", "-encoding", "UTF-8",
           "-d", classes, *(["-cp", os.pathsep.join(str(j) for j in sorted(jars.glob("*.jar")))] if any(jars.glob("*.jar")) else []), f"@{work / 'sources.txt'}"]
    print("javac: " + " ".join(str(c) for c in cmd)[:2000])
    sys.stdout.flush()
    code = run(cmd, cwd=module).returncode
    print(f"build-exit={code}")
    if (module / "src/main/resources").is_dir():
        shutil.copytree(module / "src/main/resources", classes, dirs_exist_ok=True)
    side = "fix" if step == "source-fix" else "parent"
    keep = Path(os.environ.get("CASE_JARS_TO") or out / "artifacts") / side
    shutil.rmtree(keep, ignore_errors=True)
    keep.mkdir(parents=True)
    if code == 0:
        with zipfile.ZipFile(keep / f"{case}-exact.jar", "w", zipfile.ZIP_DEFLATED) as jar:
            for path in sorted(classes.rglob("*")):
                if path.is_file():
                    jar.writestr(zipfile.ZipInfo(path.relative_to(classes).as_posix(), (1980, 1, 1, 0, 0, 0)), path.read_bytes())
        for dependency in sorted(jars.glob("*.jar")):
            shutil.copy(dependency, keep)
    kept = inventory(case, side, revision, keep, main_classes, f"javac of {release_of(java_home)['version']}" + (f", --release {release}" if release else ""))
    kept["exactSources"] = {
        "module": main_modules[0], "coordinates": {k: pom[k] for k in ("groupId", "artifactId", "version")}, "sources": len(sources),
        "generated": [p.relative_to(generated).as_posix() for p in made], "dependencies": [f"{d['groupId']}:{d['artifactId']}:{d['version']}" for d in stated],
        "conditions": ["the project's own build did not run: its parent POM is not read, and no plugin of it ran (no shading or relocation, no annotation "
                       "processing, no generated source but the version template)",
                       *([f"not on the class path, because the module's own POM states no version for them: {', '.join(unstated)}"] if unstated else []),
                       "the archive is this step's own packing of the compiled classes and the module's resources, not the artifact the project publishes"]}
    kept["profile"] = profile
    (out / f"artifacts-{side}.json").write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n")
    found = sum(len(j["changedClasses"]) for j in kept["jars"])
    print(f"{len(sources)} source file(s), {len(made)} generated; changed classes found: {found}")
    return 0 if code == 0 and found else 1


if __name__ == "__main__":
    sys.exit(main())
