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
        resolve-fix, resolve-parent
                       ask for what the Gradle build of that side needs, and build nothing: for a resolution's fetch run
        verify         read back what a resolution built and kept, against its own inventory, and build nothing
        source-fix, source-parent
                       the changed module compiled from its exact pinned sources, resources and version template with
                       javac alone, for a pin whose build can no longer be configured (a SNAPSHOT parent that has gone)
  OUT   reports/STEP/**/TEST-*.xml, tests-STEP.json, artifacts-STEP.json, and for Maven classpath-STEP/MODULE.txt
        (artifacts-STEP.json holds, for a case that asks for it, each kept module's resolved runtime scope: `runtime`)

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
- **A prepared file** is a file a task of the build fetches by itself, outside dependency resolution, where no door
  answers (VF-097 item 15). The view holds it, pinned by its checksum; the step lays it at the paths the profile
  states, or serves it on loopback and gives every JVM an agent that opens that address where the task opens the
  one it was written with. The task runs as written. `prepared` says what was laid and how often the build asked;
  a setting that is a prepared file's alternative (`when.withoutPrepared`: leaving the task out) applies only to a
  case that says it goes without the file.
- **The runtime closure**, for a case whose brief names a runtime observation (`runtime` in the spec): each kept
  module's resolved runtime scope is recorded in the inventory, its sibling modules' jars at the same pin are kept
  beside its own, and local file dependencies are kept under runtime/ by digest. Repository dependencies
  are named by their coordinates with the digest of the bytes the build read.
  A caller's class path is made from that and the receipt that records it (jobs/classpath.py), not by hand.
- **The spec the operation describes** is the spec the step reads: where a resolution or a job names its operation
  (`ITL_READINESS_KEY`), the step holds the file to the digest that operation states, and stops on another.

Standard library only.
"""
from __future__ import annotations

import glob
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import archives  # noqa: E402
import network_tests  # noqa: E402
from jdk import matches_release, parse_jdk_release

SPEC = "itl-case-task/v1"
STEPS = ("fix", "parent", "transplant", "resolve-fix", "resolve-parent", "verify", "source-fix", "source-parent")
RECORDS = "records"      # beside the archives a resolution keeps: what each step wrote of them, for `verify`
TEST_FILE = re.compile(r"^(?:(.*)/)?src/test/(?:java/)?(.+)\.java$")
TEST_NAME = re.compile(r"^(Test\w*|\w*Tests?|\w*TestCase)$")           # what Surefire's default includes take
MAIN_FILE = re.compile(r"^(?:(.*)/)?src/(?:main/)?java(?:[1-9][0-9]*)?/(.+)\.java$")
MAIN_RESOURCE = re.compile(r"^(?:(.*)/)?src/main/resources/.+$")        # a file a module's jar packs: the jar changed with it
DEFAULT_LAYOUT = (MAIN_FILE, TEST_FILE)
DEFAULT_NAME = TEST_NAME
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

# A JVM's agent that answers the build's own download of a prepared file. A task that opens an address by itself,
# outside dependency resolution, is seen by no door (Caffeine's `downloadCaffeine` opens Maven Central with
# `URI.toURL().openStream()`: VF-097 item 15). The step serves the pinned file on loopback and names, in a file, each
# address it stands for; this provider gives the JVM an https handler that opens the loopback address for those and
# hands every other address to the JDK's own handler. The task runs as written, against bytes held to their digest.
PREPARED = r"""
import java.io.FileWriter;
import java.io.IOException;
import java.lang.instrument.Instrumentation;
import java.net.Proxy;
import java.net.URL;
import java.net.URLConnection;
import java.net.URLStreamHandler;
import java.net.spi.URLStreamHandlerProvider;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

public final class ItlPrepared extends URLStreamHandlerProvider {
    private static volatile Map<String, String> served = Collections.emptyMap();
    private static volatile String log = "";
    private static volatile URLStreamHandler builtin;

    public static void premain(String map, Instrumentation instrumentation) {
        try {
            Map<String, String> read = new HashMap<String, String>();
            for (String line : Files.readAllLines(Paths.get(map), StandardCharsets.UTF_8)) {
                String[] parts = line.split("\t");
                if (parts.length == 2 && parts[0].equals("log")) {
                    log = parts[1];
                } else if (parts.length == 2) {
                    read.put(parts[0], parts[1]);
                }
            }
            try {
                // The JDK's own https handler, for every address that is not a prepared file's: its package is
                // opened to this agent alone, which is what an agent's instrumentation is for.
                Module base = Object.class.getModule();
                Map<String, Set<Module>> mine = Collections.singletonMap("sun.net.www.protocol.https", Collections.singleton(ItlPrepared.class.getModule()));
                instrumentation.redefineModule(base, Collections.<Module>emptySet(), mine, mine, Collections.<Class<?>>emptySet(),
                                               Collections.<Class<?>, java.util.List<Class<?>>>emptyMap());
                builtin = (URLStreamHandler) Class.forName("sun.net.www.protocol.https.Handler").getDeclaredConstructor().newInstance();
            } catch (Throwable closed) {
                note("no handler of the JDK's own for other addresses: " + closed);
            }
            served = read;
        } catch (Throwable problem) {
            note("failed " + problem);
        }
    }

    @Override
    public URLStreamHandler createURLStreamHandler(String protocol) {
        if (!"https".equals(protocol) || served.isEmpty()) {
            return null;
        }
        return new URLStreamHandler() {
            @Override
            protected URLConnection openConnection(URL url) throws IOException {
                return open(url, null);
            }

            @Override
            protected URLConnection openConnection(URL url, Proxy proxy) throws IOException {
                return open(url, proxy);
            }
        };
    }

    @SuppressWarnings("deprecation")
    private static URLConnection open(URL url, Proxy proxy) throws IOException {
        String asked = url.toExternalForm();
        String where = served.get(asked);
        if (where != null) {
            note("opened " + asked);
            return new URL(where).openConnection(Proxy.NO_PROXY);
        }
        if (builtin == null) {
            throw new IOException(asked + " is not a prepared file of this step, and the JDK's own handler could not be reached");
        }
        URL plain = new URL(null, asked, builtin);
        return proxy == null ? plain.openConnection() : plain.openConnection(proxy);
    }

    private static void note(String line) {
        if (log.isEmpty()) {
            return;
        }
        try (FileWriter out = new FileWriter(log, true)) {
            out.write("jvm " + ProcessHandle.current().pid() + " " + line + "\n");
        } catch (Throwable ignored) {
            // nowhere to say it: a build is never failed by this note
        }
    }
}
"""

# For a Gradle build: what each module's runtime class path resolved to, one line an artifact (a sibling project's
# jar, a module of a repository, a file), written by a task of the step's own that the module's jars are built for.
GRADLE_RUNTIME = r"""
gradle.allprojects { project ->
    project.plugins.withId('java') {
        project.tasks.register('itlRuntimeClasspath') { task ->
            def scope = project.configurations.getByName('runtimeClasspath')
            task.inputs.files(scope)
            task.doLast {
                def lines = []
                scope.incoming.artifacts.artifacts.each { artifact ->
                    def id = artifact.id.componentIdentifier
                    if (id instanceof org.gradle.api.artifacts.component.ProjectComponentIdentifier) {
                        lines << "project\t${id.projectPath}\t${artifact.file}"
                    } else if (id instanceof org.gradle.api.artifacts.component.ModuleComponentIdentifier) {
                        lines << "module\t${id.group}:${id.module}:${id.version}\t${artifact.file}"
                    } else {
                        lines << "file\t\t${artifact.file}"
                    }
                }
                def into = new File(System.getenv('ITL_RUNTIME_OUT'))
                into.mkdirs()
                new File(into, (project.path == ':' ? '_' : project.path.replace(':', '_')) + '.txt').text = lines.join('\n') + (lines ? '\n' : '')
            }
        }
    }
}
"""


# Every task of the build is there and none runs. Each project then asks for the files its own tasks would read, which
# resolves the configurations behind them, from inside the project as Gradle wants it. A task whose inputs can't be
# told before another has run says so, and the rounds that follow find what it lacks.
GRADLE_RESOLVE = r"""
def asked = java.util.Collections.synchronizedMap([:])
gradle.allprojects { project ->
    project.tasks.register('itlResolve') { task ->
        def path = project.path
        task.doLast {
            asked.getOrDefault(path, []).each { other ->
                try { other.inputs.files.files.size() }
                catch (Throwable e) { println "resolve: ${other.path}: ${e.message?.readLines()?.find()}" }
            }
        }
    }
}
if (gradle.parent == null) {
    gradle.taskGraph.whenReady { graph ->
        graph.allTasks.findAll { it.name != 'itlResolve' }.each { task ->
            asked.computeIfAbsent(task.project.path) { [] } << task
            task.enabled = false
        }
    }
}
"""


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
    global MAIN_FILE, TEST_FILE, TEST_NAME
    MAIN_FILE = re.compile(layout["main"]) if layout else DEFAULT_LAYOUT[0]
    TEST_FILE = re.compile(layout["test"]) if layout else DEFAULT_LAYOUT[1]
    TEST_NAME = re.compile(layout["names"]) if layout and layout.get("names") else DEFAULT_NAME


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


def _strip_java_comments(text: str) -> str:
    """Remove // and /* ... */ comments so integration-test marker checks ignore commented-out annotations."""
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)


def surefire_excluded_groups(pom_text: str) -> set[str]:
    """The `<excludedGroups>` tag names a POM (root or module) configures for Surefire. Its `<excludes>` patterns are
    not read: the step names the classes it runs with `-Dtest`, which overrides them, so Surefire runs a landed
    class an `<excludes>` pattern matches. A tag filter is not overridden, and leaves such a class with no test."""
    if not pom_text or "maven-surefire-plugin" not in pom_text:
        return set()
    groups: set[str] = set()
    for block in re.findall(r"<plugin\b[^>]*>.*?</plugin>", pom_text, flags=re.S):
        if not re.search(r"<artifactId>\s*maven-surefire-plugin\s*</artifactId>", block):
            continue
        for grp_block in re.findall(r"<excludedGroups>\s*([^<]+?)\s*</excludedGroups>", block, flags=re.S):
            for grp in re.split(r"[,|\s]+", grp_block.strip()):
                if grp:
                    groups.add(grp.strip().lower())
    return groups


def integration_test_marker(path: str, text: str, pom_text: str = "") -> str | None:
    """Return the integration-test marker explaining why a test class is excluded from ordinary unit runs, or None.

    Recognizes `@SpringIntegrationTest`, `@Tag("integration-test")` / `@Tag("integration")`, and a tag the root or
    module POM's Surefire `<excludedGroups>` names. (Not a Surefire `<excludes>` pattern: see
    `surefire_excluded_groups`.)
    """
    code = _strip_java_comments(text or "")
    if re.search(r"@(?:[\w.]+\.)?SpringIntegrationTest\b", code):
        return "@SpringIntegrationTest"
    tags = [m.group(1) for m in re.finditer(r"@(?:[\w.]+\.)?Tag\s*\(\s*\"([^\"]+)\"\s*\)", code)]
    for tag in tags:
        if tag.strip().lower() in ("integration", "integration-test", "integration-tests", "integration_test", "integration_tests"):
            return f'@Tag("{tag}")'
    excluded_groups = surefire_excluded_groups(pom_text)
    for tag in tags:
        if tag.strip().lower() in excluded_groups:
            return f'surefire-excluded-group:{tag}'
    return None


def _pom_text_for_module(tree: Path, module: str, cache: dict[str, str]) -> str:
    if module in cache:
        return cache[module]
    parts = []
    root_pom = tree / "pom.xml"
    if root_pom.is_file():
        parts.append(root_pom.read_text(errors="replace"))
    if module and module != ".":
        mod_pom = tree / module / "pom.xml"
        if mod_pom.is_file():
            parts.append(mod_pom.read_text(errors="replace"))
    cache[module] = "\n".join(parts)
    return cache[module]


def plan(tree: Path, files: list[str], explicit: list[str] = (), skip: list[str] = (),
         include_integration: bool = False, skipped_integration: list[dict] | None = None) -> tuple[list[tuple[str, str]], list[str]]:
    """The classes a step runs, as (module folder, class), and the landed files this tree does not hold. `files`:
    the landed test files; one the tree lacks is left out and named. An abstract class is run through its concrete
    subclasses in the same test tree, since it runs nothing by itself. `explicit` (MODULE:CLASS) replaces the landed
    classes for a case whose landing changed no test. Integration tests (`integration_test_marker`) are skipped
    unless `explicit` or `include_integration` (`failsafe`) is set."""
    if explicit:
        chosen = [tuple(item.split(":", 1)) if ":" in item else (".", item) for item in explicit]
        return [c for c in chosen if c[1] not in skip], []
    chosen, absent, seen = [], [], set()
    pom_cache: dict[str, str] = {}
    for f in files:
        module, name = test_class(f)
        if not (tree / f).is_file():
            absent.append(name)
            continue
        text = (tree / f).read_text(errors="replace")
        pom_text = "" if include_integration else _pom_text_for_module(tree, module, pom_cache)
        simple = name.rsplit(".", 1)[-1]
        if not is_abstract(text, simple):
            marker = None if include_integration else integration_test_marker(f, text, pom_text)
            if marker:
                if skipped_integration is not None:
                    skipped_integration.append({"module": module, "class": name, "path": f, "marker": marker})
                continue
            chosen.append((module, name))
            continue
        suffix = Path(f).suffix                                  # .java, or a profile's layout's (.groovy for a Spock specification)
        root = tree / f[: len(f) - len(name.replace(".", "/") + suffix)].rstrip("/")
        texts = {p: p.read_text(errors="replace") for p in root.rglob("*" + suffix)}
        frontier, known = [simple], {simple}
        while frontier:
            parent = frontier.pop()
            for p, ctext in texts.items():
                child = p.stem
                if child in known or not re.search(r"\bextends\s+(?:[\w.]+\.)?" + re.escape(parent) + r"\b", ctext):
                    continue
                known.add(child)
                frontier.append(child)
                if not is_abstract(ctext, child):
                    sub_rel = p.relative_to(tree).as_posix()
                    sub_name = p.relative_to(root).with_suffix("").as_posix().replace("/", ".")
                    marker = None if include_integration else integration_test_marker(sub_rel, ctext, pom_text)
                    if marker:
                        if skipped_integration is not None:
                            skipped_integration.append({"module": module, "class": sub_name, "path": sub_rel, "marker": marker})
                        continue
                    chosen.append((module, sub_name))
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


def modules_of(changed: list[str], resources: bool = False) -> tuple[list[str], list[str]]:
    """The modules whose production code the landing changed, and the changed production classes by their path. With
    `resources`, a module whose jar the landing changed by a packed resource alone is one too: Tika #3543 changed
    tika-core by its MIME registry (src/main/resources/.../tika-mimetypes.xml), and a step that read production
    classes alone neither kept that jar nor recorded its runtime scope."""
    found = [MAIN_FILE.match(f) for f in changed]
    found = [m for f, m in zip(changed, found) if m and "/src/test/" not in "/" + f and not TEST_FILE.match(f)]
    packed = [m for m in map(MAIN_RESOURCE.match, changed) if m] if resources else []
    return sorted({m.group(1) or "." for m in [*found, *packed]}), [m.group(2) for m in found]


def _pom_modules(pom: Path) -> list[str]:
    """Direct `<module>` entries declared at top level or in an `<activeByDefault>true</activeByDefault>`
    profile of POM, falling back to comment-stripped regex if XML parsing fails."""
    try:
        text = pom.read_text(errors="replace")
    except OSError:
        return []
    local = lambda tag: tag.rsplit("}", 1)[-1]  # noqa: E731
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        clean = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        return [raw.strip() for block in re.findall(r"<modules\b[^>]*>(.*?)</modules>", clean, re.S)
                for raw in re.findall(r"<module\b[^>]*>(.*?)</module>", block, re.S) if raw.strip()]
    out = []
    for child in root:
        name = local(child.tag)
        if name == "modules":
            out.extend((m.text or "").strip() for m in child if local(m.tag) == "module" and (m.text or "").strip())
        elif name == "profiles":
            for prof in child:
                if local(prof.tag) != "profile":
                    continue
                act = next((c for c in prof if local(c.tag) == "activation"), None)
                active = act is not None and any(
                    local(a.tag) == "activeByDefault" and (a.text or "").strip().lower() == "true"
                    for a in act
                )
                if active:
                    for mblock in prof:
                        if local(mblock.tag) == "modules":
                            out.extend((m.text or "").strip() for m in mblock if local(m.tag) == "module" and (m.text or "").strip())
    return out


def maven_reactor_modules(root: Path) -> set[str] | None:
    """Module folders (relative POSIX paths, plus `.` for the root) declared in the Maven reactor starting at
    `root/pom.xml`, walking `<modules>` recursively. Returns None when `root/pom.xml` is absent."""
    pom = root / "pom.xml"
    if not pom.is_file():
        return None
    found: set[str] = {"."}
    pending = [Path(".")]
    seen: set[Path] = set()
    while pending:
        rel = pending.pop()
        if rel in seen:
            continue
        seen.add(rel)
        p = (root / rel / "pom.xml") if rel != Path(".") else pom
        if not p.is_file():
            continue
        for raw in _pom_modules(p):
            entry = raw.strip().strip("/")
            if not entry or "${" in entry:
                continue
            child = Path(os.path.normpath((rel / entry).as_posix()))
            if child.is_absolute() or child.parts[:1] == ("..",):
                continue
            name = "." if child == Path(".") else child.as_posix()
            if (root / child / "pom.xml").is_file() or (root / child).is_dir():
                found.add(name)
                pending.append(child)
    return found


def filter_reactor_modules(root: Path, main_modules: list[str], chosen: list[tuple[str, str]],
                           *, explicit_jars: bool = False, explicit_tests: bool = False) -> tuple[list[str], list[tuple[str, str]], list[str]]:
    """Intersect auto-detected Maven modules and test classes with the reactor declared by `root/pom.xml`
    so standalone subprojects (such as Jackson Core #1775's `jmh/pom.xml`) are never passed to `-pl`.
    Returns `(filtered_main_modules, filtered_chosen, ignored_modules)`."""
    reactor = maven_reactor_modules(root)
    if reactor is None:
        return main_modules, chosen, []
    ignored: set[str] = set()
    if not explicit_jars:
        kept_main = [m for m in main_modules if m in reactor]
        ignored.update(m for m in main_modules if m not in reactor)
        main_modules = kept_main
    if not explicit_tests:
        kept_chosen = [(m, c) for m, c in chosen if m in reactor]
        ignored.update(m for m, _ in chosen if m not in reactor)
        chosen = kept_chosen
    return main_modules, chosen, sorted(ignored)


def maven_pl_modules(jar_modules: list[str], test_modules: list[str], also_modules: list[str] = ()) -> list[str]:
    """The `-pl` argument list for Maven: empty when only the root module `.` is built (so Maven builds the
    root directly), or the sorted module set including `.` when both root and a submodule are targeted."""
    all_modules = {m for m in [*jar_modules, *test_modules, *also_modules] if m}
    return sorted(all_modules) if any(m != "." for m in all_modules) else []


# ------------------------------------------------------------------------------------------------- the profile

def applies(setting: dict, tree: Path, given: set | frozenset = frozenset(), branch="", jdk=None) -> str | None:
    """Why a profile's setting does not apply to this tree, or None when it does. `when`: the paths the tree must
    hold (`pathExists`) and must not (`pathAbsent`), and the prepared files the step must be without
    (`withoutPrepared`: the setting is their recorded alternative, as leaving a download out is to answering it)."""
    when = setting.get("when") or {}
    if set(when) & {"branchMatches","pomMatches","gradleMatches","jdkFeature"}:
        import template
        def local(path):
            return (tree/path).read_text(errors="replace") if (tree/path).is_file() else ""
        if not template.matches_build(when, local, branch, jdk):
            return "the pinned build does not match the profile condition"
    for name in when.get("withoutPrepared") or []:
        if name in given:
            return f"the step is given the prepared file {name}, and this is its alternative"
    for path in when.get("pathExists") or []:
        if not (tree / path).exists():
            return f"the tree has no {path}"
    for path in when.get("pathAbsent") or []:
        if (tree / path).exists():
            return f"the tree has {path}"
    return None


def settled(settings: list[dict], tree: Path, given: set | frozenset = frozenset(), branch="", jdk=None) -> tuple[dict, list[dict]]:
    """A spec's profile settings as one set of values for this tree, and what became of each. Lists add up (flags,
    modules, commands to prepare with), a mapping is merged, anything else is the last one said."""
    values: dict = {}
    said = []
    for setting in settings:
        why_not = applies(setting, tree, given, branch, jdk)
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


# What turns a build's own verification of its inputs off, as a flag of its tool: Gradle's dependency verification
# (checksums and signatures of every dependency, gradle/verification-metadata.xml) and Maven's checksum policy.
VERIFICATION_OFF = re.compile(r"--dependency-verification=(off|lenient)$|-Dorg\.gradle\.dependency\.verification=(off|lenient)$|--lax-checksums$|-c$")


def verification_off(settings: list[dict], said: list[dict]) -> dict | None:
    """The flags among the applied settings that turn the project's own verification of its inputs off, and the
    settings that set them: a fact about the build that ran, which the setup record and the review that uses the
    setup repeat (guided-java-pr-calibration-10 J11 ran Gradle's build so, and only its setup record said it)."""
    applied = {row["id"] for row in said if row.get("applied")}
    flags, by = [], []
    for setting in settings:
        if setting.get("id") not in applied:
            continue
        given = [*((setting.get("set") or {}).get("gradleFlags") or []), *((setting.get("set") or {}).get("mavenFlags") or [])]
        # (`--dependency-verification off`, in two words, is the same flag.)
        joined = [f"{a}={b}" if a == "--dependency-verification" else a for a, b in zip(given, [*given[1:], ""])]
        found = [flag for flag in joined if isinstance(flag, str) and VERIFICATION_OFF.match(flag)]
        if found:
            flags += found
            by.append(setting["id"])
    return {"flags": flags, "by": by} if flags else None


def tree_state(tree: Path) -> dict:
    """The files of a checked-out tree that are not as its commit has them, by path: what `git status` says."""
    lines = [line for line in git(tree, "status", "--porcelain", "--untracked-files=all", "-z").split("\0") if line]
    return {line[3:]: line[:2] for line in lines}


def edits_since(tree: Path, before: dict) -> dict:
    """What a profile's preparation changed in the tree: the files of the commit it modified or deleted, and the
    files it created. A build that ran on a tree whose own files differ from the pin's is a fact the record and the
    review state (gRPC #13083 was built with a line of its settings.gradle deleted: J13)."""
    after = tree_state(tree)
    changed = sorted(path for path, state in after.items() if before.get(path) != state)
    return {"modified": [p for p in changed if after[p] != "??"], "created": [p for p in changed if after[p] == "??"]}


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
    return parse_jdk_release(version)


def maven_home(spec: dict, side: str, view: Path | None, scratch: Path, work: Path) -> Path:
    """Use this revision's pinned distribution, or the tree of a wrapperless or older filed spec."""
    selected = spec.get("mavenBySide", {}).get(side)
    if selected is None or "path" in selected:
        return Path(os.path.expanduser(spec["maven"] if selected is None else selected["path"]))
    if view is None:
        raise Stop("the pinned Maven distribution needs its prepared view")
    archive = view / selected["archive"]
    version = selected["version"]
    directory = "apache-maven-" + version
    destination = scratch / archive.parent.name / directory
    if not (destination / "bin/mvn").is_file():
        staging = work / "extract-maven"
        staging.mkdir()
        if archive.suffix == ".zip":
            with zipfile.ZipFile(archive) as packed:
                for info in packed.infolist():
                    if Path(info.filename).parts[:1] != (directory,) or ".." in Path(info.filename).parts or info.external_attr >> 28 == 10:
                        raise Stop("invalid path or link in the Maven distribution")
                packed.extractall(staging)
        else:
            with tarfile.open(archive) as packed:
                if any(Path(m.name).parts[:1] != (directory,) or ".." in Path(m.name).parts or not (m.isfile() or m.isdir())
                       for m in packed.getmembers()):
                    raise Stop("invalid path or link in the Maven distribution")
                packed.extractall(staging, filter="data")
        tree = staging / directory
        executable = tree / "bin/mvn"
        if not executable.is_file() or not (tree / "lib" / f"maven-core-{version}.jar").is_file():
            raise Stop(f"the pinned archive does not contain Maven {version}")
        executable.chmod(0o755)
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.rename(tree, destination)
    return destination


def installed_jdk(entry):
    """A promoted distribution is an ordinary declared read, checked by the runner against its tree."""
    key = os.environ.get("ITL_READINESS_KEY")
    if not key or not re.fullmatch(r"[0-9a-f]{64}", key):
        return None
    path = Path("verification/readiness") / f"{key}.json"
    if not path.is_file():
        return None
    operation = json.loads(path.read_bytes())
    lock = operation.get("lock", {})
    if "tool:" + entry["id"] not in lock.get("entries", []):
        return None
    for tool in json.loads(Path(lock["file"]).read_bytes())["entries"]:
        if (tool["id"] == "tool:" + entry["id"] and tool.get("distribution")
                and {"path": tool["path"], "sha256": tool["tree"]["sha256"]} in operation["reads"]):
            return Path(tool["path"]).expanduser()
    return None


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
        if not archive.is_file() and (installed := installed_jdk(entry)):
            return jdk_home({**entry, "path": str(installed)}, view, scratch)
        if not archive.is_file():
            raise Stop(f"the JDK {entry.get('id')} is not pinned at {entry['archive']} in the view ({view})")
        into = scratch / "jdks" / re.sub(r"[^A-Za-z0-9._+-]", "_", Path(entry["archive"]).name)
        if not list(into.glob("*/release")) and not (into / "release").is_file():
            shutil.rmtree(into, ignore_errors=True)
            into.mkdir(parents=True)
            with tarfile.open(archive) as packed:
                packed.extractall(into, filter="data")
        home = into if (into / "release").is_file() else next((p.parent for p in sorted(into.glob("*/release"))), into)
    if not (home / "bin/java").is_file():
        raise Stop(f"the JDK {entry.get('id')} is not at {home}")
    said = release_of(home)
    if entry.get("version") and not matches_release(said["version"], entry["version"]):
        raise Stop(f"the JDK at {home} is {said['version']}, not the {entry['version']} the spec names for {entry.get('id')}")
    if entry.get("feature") and said["feature"] != int(entry["feature"]):
        raise Stop(f"the JDK at {home} is a JDK {said['feature']}, not the {entry['feature']} the spec names for {entry.get('id')}")
    return home


def toolchains_xml(homes: dict[str, Path], releases: dict[str, dict], aliases: list[dict]) -> str:
    """Maven's toolchains: each JDK offered as the version it is. One offered as another version is an alias the
    spec carries with its judgment; nothing else puts a JDK under a number that is not its own (VF-097 item 13: a
    setup's file offered Temurin 25 as the 27 Guava's build selects)."""
    rows = [(str(releases[i]["feature"]), homes[i]) for i in homes]
    rows.extend(("1.8", homes[i]) for i in homes if releases[i]["feature"] == 8)
    vendors = {homes[i]: releases[i].get("implementor") or releases[i].get("vendor") for i in homes}
    def vendor(home):
        value = vendors.get(home)
        if value == "Eclipse Adoptium":
            value = "temurin"
        return f"<vendor>{escape(value)}</vendor>" if value else ""
    rows += [(str(a["offeredAs"]), homes[a["jdk"]]) for a in aliases if a.get("jdk") in homes]
    body = "".join(f"<toolchain><type>jdk</type><provides><version>{version}</version>{vendor(home)}</provides>"
                   f"<configuration><jdkHome>{escape(str(home))}</jdkHome></configuration></toolchain>\n" for version, home in rows)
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


# ------------------------------------------------------------------------------------------------- prepared files

def agent_option(env, java_home, option):
    name = "JAVA_TOOL_OPTIONS" if release_of(java_home)["feature"] == 8 else "JDK_JAVA_OPTIONS"
    env[name] = f"{env.get(name, '')} {option}".strip()


def prepared_source(legacy):
    if not legacy:
        return PREPARED
    # JDK 8 predates both modules and the service-provider interface for URL handlers.
    text = PREPARED.replace("import java.net.spi.URLStreamHandlerProvider;", "import java.net.URLStreamHandlerFactory;")
    text = text.replace("extends URLStreamHandlerProvider", "implements URLStreamHandlerFactory")
    text = text[:text.index("                Module base")] + text[text.index("                builtin ="):]
    return text.replace("served = read;", "served = read; URL.setURLStreamHandlerFactory(new ItlPrepared());").replace(
        "ProcessHandle.current().pid()", "java.lang.management.ManagementFactory.getRuntimeMXBean().getName()")


def prepared_agent(java_home: Path, scratch: Path) -> Path | None:
    """The agent that answers a build's own download of a prepared file, compiled once into the scratch folder."""
    legacy = release_of(java_home)["feature"] == 8
    folder = scratch / ("itl-prepared-8" if legacy else "itl-prepared")
    jar = folder / "itl-prepared.jar"
    if jar.is_file():
        return jar
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "classes/META-INF/services").mkdir(parents=True)
    (folder / "ItlPrepared.java").write_text(prepared_source(legacy))
    if not legacy:
        (folder / "classes/META-INF/services/java.net.spi.URLStreamHandlerProvider").write_text("ItlPrepared\n")
    (folder / "manifest.txt").write_text("Premain-Class: ItlPrepared\n")
    for release in (["--release", "11"], ["--release", "17"], []):
        done = run([java_home / "bin/javac", *release, "-nowarn", "-d", folder / "classes", folder / "ItlPrepared.java"], capture_output=True)
        if done.returncode == 0:
            break
    else:
        print(f"the agent that answers a build's own download did not compile: {done.stderr.strip()[-300:]}")
        return None
    packed = folder / "packing.jar"
    if run([java_home / "bin/jar", "cfm", packed, folder / "manifest.txt", "-C", folder / "classes", "."], capture_output=True).returncode:
        return None
    os.replace(packed, jar)
    return jar


def serve(files: list[tuple[str, Path]]):
    """The prepared files on loopback, each under its number: the server, and the addresses asked of it, as they
    were asked. Loopback is all a step's network holds, and the files are the view's, held to their digests."""
    asked: list[str] = []

    class Answer(http.server.BaseHTTPRequestHandler):
        def do_GET(self, body: bool = True):      # noqa: N802
            try:
                address, path = files[int(self.path.strip("/").split("/")[0])]
                data = path.read_bytes()
            except (ValueError, IndexError, OSError):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if body:
                self.wfile.write(data)
                asked.append(address)

        def do_HEAD(self):      # noqa: N802
            self.do_GET(body=False)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, asked


def lay_prepared(rows: list[dict], view: Path | None, root: Path, java_home: Path, scratch: Path, work: Path, env: dict):
    """A side's prepared files, each where the build's own task finds it: laid at the paths the profile states, or
    answered on loopback at the address the task opens (the step's server, and an agent that every JVM the `java`
    launcher starts is given through JDK_JAVA_OPTIONS). Returns what was done with each, the server to close, and
    the addresses asked of it."""
    said, files = [], []
    for row in rows:
        if view is None or not (view / row["path"]).is_file():
            raise Stop(f"the prepared file {row['id']} is not pinned at {row['path']} in the view ({view})")
        held = view / row["path"]
        entry = {"id": row["id"], "opens": row["opens"], "from": row.get("from"), "sha256": hashlib.sha256(held.read_bytes()).hexdigest(), "bytes": held.stat().st_size}
        for path in row.get("at") or []:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(held, target)
            entry.setdefault("laidAt", []).append(path)
        if row.get("serve"):
            files.append((row["opens"], held))
        said.append(entry)
    if not files:
        return said, None, []
    agent = prepared_agent(java_home, scratch)
    if agent is None:
        raise Stop("the agent that answers the build's own download could not be compiled, so its prepared files cannot be served")
    server, asked = serve(files)
    log = work / "prepared.log"
    (work / "prepared.map").write_text(f"log\t{log}\n" + "".join(f"{address}\thttp://127.0.0.1:{server.server_address[1]}/{n}/{path.name}\n"
                                                                    for n, (address, path) in enumerate(files)))
    agent_option(env, java_home, f"-javaagent:{agent}={work / 'prepared.map'}")
    return said, server, asked


# ------------------------------------------------------------------------------------------------- the runtime scope

def runtime_rows(lines: list[tuple[str, str, Path]], keep: Path) -> list[dict]:
    """A module's resolved runtime scope as rows: a sibling module's jar at the same pin (kept beside the module's
    own), a module of a repository by its coordinates, or a file, each with the digest of the bytes the build
    read. A caller's class path is made from these and the receipt that records them (jobs/classpath.py)."""
    rows = []
    for kind, name, path in lines:
        if not path.is_file():
            rows.append({"kind": kind, **({"project" if kind == "project" else "coordinates": name} if name else {}), "path": path.name, "unpacked": True})
            continue
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if kind == "project":
            if not (keep / path.name).is_file():
                shutil.copy(path, keep)
            rows.append({"kind": "project", "project": name, "jar": path.name, "sha256": digest})
        elif kind == "module":
            rows.append({"kind": "module", "coordinates": name, "file": path.name, "sha256": digest})
        else:
            # A local file can be generated in a sibling's build tree and disappear with that tree.
            # Use its digest so two configurations can each contribute a file of the same name.
            target = keep / "runtime" / digest
            target.parent.mkdir(exist_ok=True)
            if not target.exists():
                target.write_bytes(data)
            rows.append({"kind": "file", "file": path.name, "sha256": digest})
    return rows


def maven_runtime(listed: Path, root: Path, repositories: list[Path]) -> list[tuple[str, str, Path]]:
    """What Maven's `dependency:build-classpath` wrote for a module, as (kind, name, file): an entry under a local
    repository is a module by the coordinates of its place there, one inside the work tree a sibling module."""
    lines = []
    for entry in [e for e in listed.read_text().strip().split(os.pathsep) if e]:
        path = Path(entry)
        repository = next((r for r in repositories if r in path.parents), None)
        if repository is not None:
            parts = path.relative_to(repository).parts
            lines.append(("module", f"{'.'.join(parts[:-3])}:{parts[-3]}:{parts[-2]}", path) if len(parts) >= 4 else ("file", "", path))
        elif root in path.parents:
            inside = path.relative_to(root).as_posix()
            lines.append(("project", inside.split("/target/")[0] if "/target/" in inside else ".", path))
        else:
            lines.append(("file", "", path))
    return lines


def gradle_runtime(listed: Path) -> list[tuple[str, str, Path]]:
    return [(kind, name, Path(path)) for kind, name, path in (line.split("\t") for line in listed.read_text().splitlines() if line.count("\t") == 2)]


def extract_gradle(archive, destination, version):
    with zipfile.ZipFile(archive) as packed:
        for member in packed.infolist():
            path = Path(member.filename)
            if (path.parts[:1] != ("gradle-" + version,) or ".." in path.parts or "\\" in member.filename
                    or member.external_attr >> 28 == 10):
                raise Stop("invalid member in the Gradle distribution")
        if f"gradle-{version}/bin/gradle" not in packed.namelist():
            raise Stop(f"the archive has no Gradle {version} launcher")
        packed.extractall(destination)


def gradle_cache_flags(version: str) -> list[str]:
    """`--no-configuration-cache` for a Gradle that knows it (6.6 and later). An older one refuses the whole command
    line for an option it does not know (json-java#1078's wrapper, Gradle 6.3: "Unknown command-line option
    '--no-configuration-cache'"), and has no configuration cache to turn off. A version the pattern cannot read is
    taken as a new one."""
    numbers = re.match(r"(\d+)\.(\d+)", version or "")
    if numbers and (int(numbers[1]), int(numbers[2])) < (6, 6):
        return []
    return ["--no-configuration-cache"]


def gradle_project(module: str, named=None) -> str:
    """The Gradle path of the project in a module's folder: the folder's own, unless the profile says how the build
    names its projects (`gradleProject`: a name with `{folder}`, and the folder prefixes that keep their names)."""
    if module == ".":
        return ""
    if not named:
        return ":" + module.replace("/", ":")
    pattern, plain = (named, ()) if isinstance(named, str) else (named.get("name") or "{folder}", tuple(named.get("plainPrefixes") or ()))
    folder = module.replace("/", "-")
    return ":" + (folder if plain and folder.startswith(plain) else pattern.replace("{folder}", folder))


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


def without_network(step: str, out: Path, reports: Path, ran: int, sources) -> tuple[list[dict], list[dict], list[str]]:
    """The failed tests of a step that lacked a network (jobs/network_tests.py): the ones set aside, the ones that are the
    case's own evidence and so can't be, and why the two sides disagree. SOURCES gives a class's file at the parent and
    at the fix. The fix proposes, and each other step only confirms what the fix set aside."""
    lacking = network_tests.of_reports(sorted(reports.glob("**/TEST-*.xml")))
    row = lambda test: {"test": test, "why": f"needs {lacking[test]['why']}"}      # noqa: E731
    if step == "fix":
        own = [row(test) for test, r in lacking.items() if network_tests.changed(r["name"], *sources(r["class"]))]
        aside = [row(test) for test in lacking if test not in {r["test"] for r in own}]
        return (aside, own, []) if ran > len(aside) or not aside else ([], own + aside, [])
    try:
        proposed = [r["test"] for r in json.loads((out / "tests-fix.json").read_text()).get("setAside") or []]
    except (OSError, ValueError):
        proposed = []
    return [row(test) for test in proposed if test in lacking], [], [test for test in proposed if test not in lacking]


def inventory(case: str, step: str, revision: str, keep: Path, prefixes: list[str], how: str) -> dict:
    """The archives a step kept, each at both levels (its bytes, its entries: jobs/archives.py) with every entry's
    digest, so that a later build of the same revision can be bound to it by what it holds, and the classes compiled
    from the revision's changed production files."""
    rows = []
    for jar in sorted(keep.glob("*.jar")):
        read = archives.identity(jar, with_members=True)
        listed = read.get("members") or {}
        changed = {}
        for name, digest in sorted(listed.items()):
            if not name.endswith(".class"):
                continue
            stem = re.sub(r"^META-INF/versions/[1-9][0-9]*/", "", name[:-6])
            if any(stem == p or stem.startswith(p + "$") for p in prefixes):
                changed[name] = digest
        rows.append({"name": jar.name, "bytes": read["bytes"], "sha256": read["sha256"], "entries": read["entries"], "members": listed, "changedClasses": changed})
    return {"case": case, "step": step, "revision": revision, "how": how, "jars": rows, "changedSources": prefixes}


def audit_runtime_retention(kept: dict | None, runtime: dict, jar_modules: list[str], runtime_of, wants_runtime, keep: Path) -> list[tuple[str, str]]:
    """Audit that every requested runtime module has a kept main JAR, a runtime scope, and retained bytes on disk for
    sibling project JARs and local file dependencies."""
    if not wants_runtime:
        return []
    problems = []
    kept_names = {j["name"] for j in (kept or {}).get("jars") or []}
    expected = [m for m in jar_modules if runtime_of(m)]
    if isinstance(wants_runtime, list):
        for m in wants_runtime:
            if m not in expected:
                expected.append(m)
    missing_modules = [m for m in expected if m not in runtime or not (runtime[m].get("own") or [])]
    if missing_modules:
        problems.append(("missing-runtime-module", f"did not retain a runtime closure and main JAR for {missing_modules}"))
    missing_own = [f"{m}:{name}" for m in expected if m in runtime for name in runtime[m].get("own") or [] if name not in kept_names]
    if missing_own:
        problems.append(("missing-runtime-module", f"runtime own JAR(s) missing from kept inventory: {missing_own}"))
    if not kept_names:
        problems.append(("missing-runtime-module", f"produced 0 JARs for requested runtime modules {expected or jar_modules}"))
    missing_bytes = []
    for m, scope in runtime.items():
        for row in scope.get("entries") or []:
            if row.get("kind") == "project" and row.get("jar"):
                if not (keep / row["jar"]).is_file() or row["jar"] not in kept_names:
                    missing_bytes.append(f"{m}:{row['jar']}")
            elif row.get("kind") == "file" and row.get("sha256"):
                if not (keep / "runtime" / row["sha256"]).is_file():
                    missing_bytes.append(f"{m}:runtime/{row['sha256'][:12]} ({row.get('file')})")
    if missing_bytes:
        problems.append(("missing-retained-bytes", f"retained runtime bytes missing on disk for {missing_bytes[:5]}"))
    return problems


def binding_control(kept: dict, keep: Path, work: Path) -> dict | None:
    """The control of the entry-level comparison, on one archive this step kept: packed again with other times and
    in another order it is bound at the level of its entries, and with one changed class (or, where it holds none
    of the landing's, its first entry) it is not bound, and the difference names that entry alone. Two builds of one
    revision are compared so (VF-097 item 14); this shows on this very archive that the comparison still tells a
    different class apart. None where the step kept no archive."""
    row = next((j for j in kept["jars"] if j["changedClasses"]), None) or next((j for j in kept["jars"] if j.get("members")), None)
    if row is None:
        return None
    victim = next(iter(row["changedClasses"]), None) or next((name for name in sorted(row["members"]) if not name.endswith("/")), None)
    if victim is None:
        return None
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
    raw = Path(argv[0]).read_bytes()
    spec = json.loads(raw)
    if spec.get("schema") != SPEC:
        print(f"{argv[0]} is not a case's spec ({SPEC})", file=sys.stderr)
        return 2
    other = another_spec(argv[0], spec)
    if other:
        print(f"case_task: {other}")
        if os.environ.get("ITL_READINESS_SCRATCH"):
            return 2          # a resolution: no receipt is made for a task the operation does not describe
        spec = {**spec, "notTheOperations": other}   # a job on a bundle that exists goes on, and its record says so
    use_layout(spec.get("layout"))
    try:
        if argv[1] == "verify":
            return verify_kept(Path(argv[2]), spec)
        return step_of(spec, argv[1], Path(argv[2]))
    except Stop as e:
        print(f"case_task: {e}")
        return 2


def auxiliary_reports(spec: dict, sides=("fix", "parent")) -> list[str]:
    """Optional reports promised by the template and handed on with the kept archives."""
    return [f"{stem}-{side}.{ext}" for flag, stem, ext in (
        ("effectivePom", "effective-pom", "xml"), ("activeProfiles", "active-profiles", "txt"),
        ("consumerCheck", "consumer", "json"), ("pluginReports", "plugin-reports", "json"))
        if spec.get(flag) for side in sides]


def verify_kept(out: Path, spec: dict) -> int:
    """Read back the archives that the resolution's offline run built and kept, and hand on what each step wrote of them.
    The runner has held the whole tree to its digest in the receipt. This holds each archive to the inventory a caller
    works from. A second build of the same pins, which this job made until 2026-12-23, passed in all of 169 jobs."""
    if not os.environ.get("ITL_RETAINED_JARS"):
        raise Stop("the resolution kept no archives on this machine: ask for it again (`pipeline.py resolve KEY --again`)")
    root, read = Path(os.environ["ITL_RETAINED_JARS"]), {}
    for side in ("fix", "parent"):
        kept = json.loads((root / RECORDS / f"artifacts-{side}.json").read_text())
        for jar in kept["jars"]:
            found = archives.identity(root / side / jar["name"]) if (root / side / jar["name"]).is_file() else None
            if found is None or found["sha256"] != jar["sha256"]:
                raise Stop(f"the kept {side}/{jar['name']} is not the archive its inventory names")
        for module, scope in (kept.get("runtime") or {}).items():
            for row in scope["entries"]:
                if row.get("kind") == "file" and row.get("sha256") and not (root / side / "runtime" / row["sha256"]).is_file():
                    raise Stop(f"the kept runtime of {module} at the {side} lacks {row.get('file')}")
        read[side] = len(kept["jars"])
    records = [f"{kind}-{side}.json" for side in ("fix", "parent") for kind in ("tests", "artifacts")]
    records += ["tests-transplant.json", *auxiliary_reports(spec)]
    for name in records:
        if not (root / RECORDS / name).is_file():
            raise Stop(f"the resolution did not retain {name}")
    out.mkdir(parents=True, exist_ok=True)
    for name in records:
        shutil.copyfile(root / RECORDS / name, out / name)
    said = {"archives": read, "tree": os.environ.get("ITL_RETAINED_JARS_DIGEST"), "built": False}
    (out / "kept.json").write_text(json.dumps(said, sort_keys=True) + "\n")
    print(f"read back {read['fix']} archive(s) of the fix and {read['parent']} of the parent, as the resolution built them; nothing was built again")
    return 0


def another_spec(path: str, spec: dict) -> str | None:
    """Why the spec at hand is not the one the step's operation describes, or None. A resolution names its operation
    (`ITL_READINESS_KEY`), whose file is in the work tree; that operation states the digest of the spec it was
    written for. A job that runs at a commit holding another spec built another task under this operation's name
    (Micronaut Core #14581's resolution ran a spec of folder names under the key of one of project names, and its
    receipt named a digest nothing had compared: fast-follow-10's J19 and J20)."""
    key = os.environ.get("ITL_READINESS_KEY")
    if not key:
        return None
    try:
        described = (json.loads(Path("verification/readiness", f"{key}.json").read_text()).get("describes") or {}).get("spec") or {}
    except (OSError, ValueError):
        return None                      # no operation file here to hold it to: nothing is claimed
    if described.get("path") != path or not described.get("sha256"):
        return None
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    if digest != described["sha256"]:
        return (f"the spec at {path} ({digest[:12]}) is not the one the operation {key[:12]} describes ({described['sha256'][:12]}): this commit holds "
                "another spec of the case. Ask for the task again from the commit that holds the spec it was written for (`setup.py tasks`)")
    return None


def step_of(spec: dict, step: str, out: Path) -> int:
    case = spec["case"]
    out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    mirror = os.path.expanduser(spec["mirror"])
    side = "fix" if step in ("fix", "source-fix", "resolve-fix") else "parent"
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


DEPENDENCY_PLUGIN = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1"
HELP_PLUGIN = "org.apache.maven.plugins:maven-help-plugin:3.5.1"


def maven_skips(spec):
    keep = set(spec.get("keepMavenPlugins", []))
    if keep - set(MAVEN_SKIPS):
        raise Stop(f"unknown Maven plugin skip {sorted(keep - set(MAVEN_SKIPS))}")
    return [f"-D{name}.skip=true" for name in MAVEN_SKIPS if name not in keep]


def maven_tests(spec, chosen):
    key = "it.test" if spec.get("failsafe") else "test"
    if not chosen:
        return ["-DskipTests"]
    return [f"-D{key}={','.join(f'{c},{c}$*' for _, c in chosen)}",
            "-Dsurefire.failIfNoSpecifiedTests=false", *(["-Dfailsafe.failIfNoSpecifiedTests=false"] if key == "it.test" else [])]


def maven_consumer(spec, root, work, out, side, env, common, local):
    """Install and inspect one pin without another pin's mutable SNAPSHOT repository."""
    check = spec["consumerCheck"]
    args = {} if check is True else check
    if not args.get("coordinates"):
        pom = pom_of(root / "pom.xml")
        coordinates = [":".join(pom[k] for k in ("groupId", "artifactId", "version"))]
    else:
        coordinates = args["coordinates"]
    probe = work / "consumer"
    probe.mkdir()
    project = ET.Element("project")
    def gav(node, value):
        pieces = value.split(":")
        if len(pieces) != 3 or any(not re.fullmatch(r"[\w.+-]+", p) for p in pieces):
            raise Stop(f"invalid consumer coordinates {value}")
        for tag, part in zip(("groupId", "artifactId", "version"), pieces):
            ET.SubElement(node, tag).text = part
        return pieces

    ET.SubElement(project, "modelVersion").text = "4.0.0"
    gav(project, "itl:consumer:1")
    dependencies = ET.SubElement(project, "dependencies")
    for name in coordinates:
        dep = ET.SubElement(dependencies, "dependency")
        group, artifact, version = gav(dep, name)
        if not (local / group.replace(".", "/") / artifact / version / f"{artifact}-{version}.pom").is_file():
            raise Stop(f"the build did not install {name} in the {side} repository")
        if args.get("exclusions"):
            exclude = ET.SubElement(dep, "exclusions")
            for blocked in args["exclusions"]:
                entry = ET.SubElement(exclude, "exclusion")
                group, artifact = blocked.split(":")
                ET.SubElement(entry, "groupId").text = group
                ET.SubElement(entry, "artifactId").text = artifact
    ET.ElementTree(project).write(probe / "pom.xml", encoding="utf-8")
    cp = probe / "classpath.txt"
    for goal, more in [(f"{DEPENDENCY_PLUGIN}:tree", [f"-DoutputFile={probe / 'tree.txt'}"]),
                       (f"{DEPENDENCY_PLUGIN}:build-classpath", ["-DincludeScope=runtime", f"-Dmdep.outputFile={cp}"])]:
        if run([*common, "-nsu", goal, *more], cwd=probe, env=env).returncode:
            raise Stop(f"consumer {side} failed {goal}")
    entries = runtime_rows(maven_runtime(cp, probe, [local, Path(env["ITL_READINESS_M2"])]), probe)
    if not entries or any(r.get("unpacked") for r in entries):
        raise Stop(f"consumer {side} did not resolve a complete classpath")
    document = {"side": side, "coordinates": coordinates, "entries": entries, "tree": (probe / "tree.txt").read_text().splitlines(),
                "pom": (probe / "pom.xml").read_text()}
    (out / f"consumer-{side}.json").write_text(json.dumps(document, indent=2)+"\n")


def maven_observations(spec, root, work, out, side, env, common, selection):
    # Separate invocations keep includeScope and the plugin's output property local to each query.
    for scope in spec.get("classpathScopes") or []:
        if scope == "runtime":
            continue
        args = [*common, *selection, f"{DEPENDENCY_PLUGIN}:build-classpath", f"-DincludeScope={scope}",
                f"-Dmdep.outputFile=target/itl-{scope}-classpath.txt"]
        if run(args, cwd=root, env=env).returncode:
            raise Stop(f"could not resolve the {scope} classpath of {side}")
    for flag, goal, ext in [("effectivePom","effective-pom","xml"), ("activeProfiles","active-profiles","txt")]:
        if spec.get(flag):
            target = out / f"{goal}-{side}.{ext}"
            if run([*common, f"{HELP_PLUGIN}:{goal}", f"-Doutput={target}"], cwd=root, env=env).returncode or not target.is_file():
                raise Stop(f"no {goal} report for {side}")
    if spec.get("pluginReports"):
        reports = []
        for pattern in spec["pluginReports"]:
            files = [p for p in sorted(root.glob(pattern)) if p.is_file() and p.resolve().is_relative_to(root.resolve())]
            if not files:
                raise Stop(f"missing plugin report {pattern} at {side}")
            for path in files:
                target = out / "plugins" / side / path.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                reports.append({"path": target.relative_to(out).as_posix(), "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
        (out / f"plugin-reports-{side}.json").write_text(json.dumps(reports, indent=2)+"\n")
    if spec.get("consumerCheck"):
        maven_consumer(spec, root, work, out, side, env, common, work / f"m2-{side}")


# Only included build logic can write cache entries. The project and its reports are built from clean outputs.
GRADLE_LOGIC = r"""
gradle.settingsEvaluated { settings ->
    if (settings.settingsDir.name in ['build-logic', 'buildSrc']) {
        gradle.startParameter.buildCacheEnabled = true
        settings.buildCache {
            if (remote != null) remote.enabled = false
            local {
                enabled = true
                directory = new File(System.getenv('ITL_LOGIC_CACHE'))
                push = System.getenv('ITL_READINESS_PHASE') == 'fetch'
            }
        }
    }
}
"""


def gradle_inspection(configurations):
    """Generate one lazy resolver per declared closure, including detached dependencies."""
    scripts = []
    for index, config in enumerate(configurations):
        name = config if isinstance(config, str) else config["name"]
        if isinstance(config, str):
            scope = f"project.configurations.getByName({json.dumps(config)})"
        else:
            coords = json.dumps(config["dependencies"]).replace("$", "\\$")
            scope = ("project.configurations.detachedConfiguration(*" + coords + ".collect { project.dependencies.create(it) })\n"
                     "            scope.attributes { attribute(Usage.USAGE_ATTRIBUTE, project.objects.named(Usage, Usage.JAVA_RUNTIME)) }")
        scripts.append(GRADLE_RUNTIME.replace("itlRuntimeClasspath", f"itlInspect{index}").replace(
            "project.configurations.getByName('runtimeClasspath')", scope).replace("ITL_RUNTIME_OUT", f"ITL_SCOPE_{index}"))
    return "import org.gradle.api.attributes.Usage\n" + "\n".join(scripts)


def gradle_tests(project, chosen, tasks):
    args = []
    for module in sorted({m for m, _ in chosen}):
        for task in tasks or ["test"]:
            args.append(task if task.startswith(":") else f"{project(module)}:{task}")
            for m, name in sorted(chosen):
                if m == module:
                    args += ["--tests", name]
    return args


def built(spec, step, side, revision, mirror, view, scratch, work, out) -> int:
    case, tool = spec["case"], spec["tool"]
    if resolving := step.startswith("resolve-"):
        step = side      # the same build of the same side, with every task turned off
    tree = work / "tree"
    checkout(mirror, revision, tree)
    base = (spec.get("base") or "").strip("/")
    inside = (lambda f: f[len(base) + 1:] if base and f.startswith(base + "/") else (None if base else f))
    changed = [g for f in git(mirror, "diff", "--no-renames", "--name-only", spec["revisions"]["parent"], spec["revisions"]["fix"]).splitlines() if (g := inside(f))]
    at_fix = {g for f in git(mirror, "ls-tree", "-r", "--name-only", spec["revisions"]["fix"]).splitlines() if (g := inside(f))}
    root = tree / base if base else tree
    prepared = [p for p in spec.get("prepared") or [] if side in (p.get("sides") or [])]
    values, profile = settled(spec.get("settings") or [], root, {p["id"] for p in prepared}, spec.get("branch",""),
                              next((j.get("feature") for j in spec.get("jdks",[]) if j["id"] == spec["jdk"]), None))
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
    skipped_it: list[dict] = []
    chosen, absent = plan(root, files, spec.get("tests") or [], spec.get("skipTests") or [],
                          include_integration=bool(spec.get("failsafe")), skipped_integration=skipped_it)
    main_modules, main_classes = modules_of(changed, resources=True)
    ignored_non_reactor: list[str] = []
    if tool == "maven":
        main_modules, chosen, ignored_non_reactor = filter_reactor_modules(
            root, main_modules, chosen,
            explicit_jars=bool(spec.get("jarModules")),
            explicit_tests=bool(spec.get("tests")),
        )
    jar_modules = spec.get("jarModules") or main_modules
    if not jar_modules and any(spec.get(k) for k in ("attachedClassifiers", "classpathScopes", "inspectConfigurations")):
        jar_modules = sorted({m for m, _ in chosen}) or ["."]
    test_modules = sorted({m for m, _ in chosen})
    allow_failures = step == "transplant" or (step == "parent" and spec.get("parentFailures") == "allowed")
    # The JDKs, each by its release, and the one the build tool runs on.
    homes = {j["id"]: jdk_home(j, view, scratch) for j in spec["jdks"]}
    releases = {i: release_of(home) for i, home in homes.items()}
    java_home = homes[spec["jdk"]]
    print(f"case={case} step={step} revision={revision} tool={tool} door={os.environ.get('ITL_READINESS_DOOR', 'none')} phase={os.environ.get('ITL_READINESS_PHASE', '')}")
    print(f"jdks: {', '.join(f'{i}={r['version']}' for i, r in releases.items())}; the build runs on {spec['jdk']}")
    skipped_note = ", ".join(f"{r['class']} ({r['marker']})" for r in skipped_it)
    print(f"main modules: {' '.join(main_modules)}; landed test classes at this pin: {' '.join(c for _, c in chosen)}" + (f"; not at this pin: {' '.join(absent)}" if absent else "")
          + (f"; skipped integration tests: {skipped_note}" if skipped_note else "")
          + (f"; ignored non-reactor Maven modules: {' '.join(ignored_non_reactor)}" if ignored_non_reactor else ""))
    for row in profile:
        print(f"profile setting {row['id']}: " + ("applied" if row["applied"] else f"not applied ({row['why']})"))
    env = {**os.environ, **{k: str(v) for k, v in (values.get("env") or {}).items()}, "JAVA_HOME": str(java_home), "PATH": f"{java_home}/bin:{os.environ.get('PATH', '')}"}
    before = tree_state(tree) if values.get("prepare") else {}
    for argv in values.get("prepare") or []:      # what the project's own wrapper script does before a build, which the step does in its place
        done = run([a.replace("{java}", str(java_home / "bin/java")) for a in argv], cwd=root, env=env)
        if done.returncode:
            raise Stop(f"a step of the profile's preparation failed: {' '.join(argv)[:200]}")
    edits = edits_since(tree, before) if values.get("prepare") else None
    if edits and edits["modified"]:
        print(f"the preparation changed files of the pin itself: {' '.join(edits['modified'])}")
    unverified = verification_off(spec.get("settings") or [], profile)
    if unverified:
        print(f"the project's own verification of its inputs is turned off by {' '.join(unverified['flags'])} (setting {', '.join(unverified['by'])})")
    preload_log = work / "preload.log"
    env["ITL_PRELOAD_LOG"] = str(preload_log)
    laid, serving, asked = lay_prepared(prepared, view, root, java_home, scratch, work, env)
    for row in laid:
        print(f"prepared file {row['id']} ({row['sha256'][:12]}, {row['bytes']} bytes): " + " and ".join(
            ([f"laid at {', '.join(row['laidAt'])}"] if row.get("laidAt") else []) + ([f"answered on loopback for {row['opens']}"] if serving else [])))
    wants_runtime = spec.get("runtime") and step != "transplant"
    runtime_of = (lambda module: wants_runtime is True or spec["runtime"] is True or module in spec["runtime"]) if wants_runtime else (lambda module: False)
    wanted = bool(chosen) and values.get("agentPreload", "auto") != "off"
    door = os.environ.get("ITL_READINESS_DOOR")
    inspect = step != "transplant"
    scopes = {}
    classifiers = set(spec.get("attachedClassifiers", []))
    if tool == "maven":
        maven = maven_home(spec, side, view, scratch, work)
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
            agent_option(env, java_home, f"-javaagent:{agent}={preload_log}")
        named = None
        modules = maven_pl_modules(jar_modules, test_modules, values.get("alsoModules") or [])
        selection = maven_tests(spec, chosen)
        module_flags = ["-pl", ",".join(modules), "-am"] if modules else []
        local = work / f"m2-{side}"
        local_flags = [f"-Dmaven.repo.local={local}", f"-Dmaven.repo.local.tail={env['ITL_READINESS_M2']}"] if inspect and spec.get("consumerCheck") else []
        common = [maven / "bin/mvn", "-B", "-e", "--no-transfer-progress", *([] if door else ["-o"]),
                  "--global-toolchains", chains, "--toolchains", chains, *local_flags]
        goal = "install" if local_flags else "verify" if spec.get("failsafe") else "package"
        cp = ["dependency:build-classpath", "-DincludeScope=runtime", "-Dmdep.outputFile=target/itl-runtime-classpath.txt"] if inspect else []
        flags = [*module_flags, *maven_skips(spec), *(values.get("mavenFlags") or [])]
        cmd = [*common, *(["-Dmaven.test.failure.ignore=true"] if allow_failures else []), *flags, *selection, goal, *cp]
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
        dist = scratch / f"gradle-dist-{version}-{kind}"
        if not (dist / f"gradle-{version}/bin/gradle").is_file():
            unpacking = work / f"gradle-dist-{version}-{kind}"
            extract_gradle(packed, unpacking, version)
            for tool_file in (unpacking / f"gradle-{version}/bin").iterdir():
                tool_file.chmod(0o755)
            if unpacking != dist:
                shutil.rmtree(dist, ignore_errors=True)
                os.replace(unpacking, dist)
        # The step's own home, kept from run to run: a resolution clears its failed lookups between rounds.
        # The transplant builds the parent's tree with the fix's tests, on the parent's home.
        env["GRADLE_USER_HOME"] = str(scratch / f"gradle-home-{case}-{side}")
        Path(env["GRADLE_USER_HOME"]).mkdir(parents=True, exist_ok=True)
        if values.get("gradleTmp") == "project":
            (root / ".gradle/tmp").mkdir(parents=True, exist_ok=True)
            env["GRADLE_OPTS"] = f"{env.get('GRADLE_OPTS', '')} -Djava.io.tmpdir={root / '.gradle/tmp'}".strip()
        for i, home in homes.items():
            env[f"JDK{releases[i]['feature']}"] = env[f"JAVA{releases[i]['feature']}_HOME"] = str(home)
        inits = [os.environ["ITL_READINESS_GRADLE_INIT"]] if os.environ.get("ITL_READINESS_GRADLE_INIT") else []
        if env.get("ITL_READINESS_SCRATCH") and any((root / folder).is_dir() for folder in ("build-logic", "buildSrc")):
            env["ITL_LOGIC_CACHE"] = str(scratch / f"itl-build-logic-{case}-{side}")
            logic = work / "build-logic.init.gradle"
            logic.write_text(GRADLE_LOGIC)
            inits.append(str(logic))
        if wanted:
            (work / "preload.init.gradle").write_text(GRADLE_PRELOAD)
            inits.append(str(work / "preload.init.gradle"))
        # A build whose projects are not named as their folders says how (Micronaut Core's standardized names: the
        # project of the folder X is :micronaut-X); the jars are still looked for in the folder.
        named = values.get("gradleProject")
        project = lambda module: gradle_project(module, named)      # noqa: E731
        if wants_runtime:
            (work / "runtime.init.gradle").write_text(GRADLE_RUNTIME)
            inits.append(str(work / "runtime.init.gradle"))
            env["ITL_RUNTIME_OUT"] = str(work / "runtime")
        tasks = gradle_tests(project, chosen, spec.get("testTasks"))
        if inspect and (configurations := spec.get("inspectConfigurations")):
            init = work / "inspect.gradle"
            init.write_text(gradle_inspection(configurations))
            inits.append(str(init))
            for index, conf in enumerate(configurations):
                env[f"ITL_SCOPE_{index}"] = str(work / f"scope-{index}")
                tasks.extend(project(m) + f":itlInspect{index}" for m in jar_modules)
        if inspect and not chosen and spec.get("buildOnlyTasks"):
            tasks.extend(spec["buildOnlyTasks"])
        elif step != "transplant":
            tasks += [project(m) + ":jar" for m in jar_modules]
        if step != "transplant":
            tasks += [project(m) + ":itlRuntimeClasspath" for m in jar_modules if runtime_of(m)]
        if resolving:
            (work / "resolve.init.gradle").write_text(GRADLE_RESOLVE)
            inits.append(str(work / "resolve.init.gradle"))
            tasks.append("itlResolve")
        cmd = [dist / f"gradle-{version}/bin/gradle", *([] if door else ["--offline"]), *(a for init in inits for a in ("-I", init)),
               "--no-daemon", "--console=plain", "--max-workers=4", "--no-build-cache", "-Dorg.gradle.caching=false", *gradle_cache_flags(version), "--no-scan",
               "-Pkotlin.compiler.execution.strategy=in-process", "-Porg.gradle.java.installations.auto-detect=false",
               "-Porg.gradle.java.installations.auto-download=false", f"-Porg.gradle.java.installations.paths={','.join(str(h) for h in homes.values())}",
               f"-Dmaven.repo.local={work / 'mavenlocal-empty'}", *(values.get("gradleFlags") or []), "--continue", *tasks]
        # (--continue: a task that fails does not stop the others, so a round of a resolution asks its door for
        # everything the build can reach and not for the first thing it lacks. The build still fails when one did.)
        jar_dir = "build/libs"
    print("build: " + " ".join(str(c) for c in cmd)[:4000])
    sys.stdout.flush()
    patterns = (["**/target/failsafe-reports/TEST-*.xml" if spec.get("failsafe") else "**/target/surefire-reports/TEST-*.xml"]
                if tool == "maven" else [f"**/build/test-results/{t.split(':')[-1]}/TEST-*.xml" for t in spec.get("testTasks") or ["test"]])
    try:
        code = run(cmd, cwd=root, env=env).returncode
        if resolving:
            print(f"resolve-exit={code}: nothing was built, and what this left out the offline run says")
            return 0
        if tool == "maven" and code and not allow_failures:
            # Maven packs no module whose tests failed. Where each failure is for want of a network, the jars are still owed.
            made = [report for pattern in patterns for report in root.glob(pattern)]
            if (failed := network_tests.failures(made)) and failed.keys() == network_tests.of_reports(made).keys():
                print("every failed test lacked a network: built again, with failed tests reported and not stopping the build")
                sys.stdout.flush()
                code = run([*cmd, "-Dmaven.test.failure.ignore=true"], cwd=root, env=env).returncode
        if tool == "maven" and inspect and not code:
            maven_observations(spec, root, work, out, side, env, common, flags)
    finally:
        if serving is not None:
            serving.shutdown()
            serving.server_close()
    print(f"build-exit={code}")
    for row in laid:
        if serving is not None and any(p["id"] == row["id"] and p.get("serve") for p in prepared):
            row["served"] = asked.count(row["opens"])
            print(f"prepared file {row['id']}: the build asked for {row['opens']} {row['served']} time(s), and was answered with the pinned file")
    reports = out / "reports" / step
    shutil.rmtree(reports, ignore_errors=True)
    reports.mkdir(parents=True)
    for pattern in patterns:
        for report in root.glob(pattern):
            into = reports / report.parent.relative_to(root).as_posix().replace("/", "_")
            into.mkdir(parents=True, exist_ok=True)
            shutil.copy(report, into)
    counts, failing = counted(reports)
    ran = counts["tests"] - counts["skipped"]

    def sources(name):
        stem = name.split("$")[0].replace(".", "/")
        path = next((f for f in changed if re.search(rf"(?:^|/){re.escape(stem)}\.(?:java|kt|groovy)$", f)), None)
        at = lambda pin: git_bytes(mirror, "show", f"{pin}:{base + '/' if base else ''}{path}").decode(errors="replace")      # noqa: E731
        return (at(spec["revisions"]["parent"]) if path not in added else None, at(spec["revisions"]["fix"])) if path else (None, None)
    added = {g for f in git(mirror, "diff", "--no-renames", "--name-only", "--diff-filter=A", spec["revisions"]["parent"], spec["revisions"]["fix"]).splitlines()
             if (g := inside(f))} if failing else set()
    aside, own_evidence, unconfirmed = without_network(step, out, reports, ran, sources) if failing or step == "parent" else ([], [], [])
    failing = [test for test in failing if test not in {r["test"] for r in aside}]
    whole = code == 0 or (bool(aside) and ran > len(aside))     # (Gradle ends in failure for the tests set aside too)
    keep, runtime = None, {}
    if step != "transplant":
        keep = Path(os.environ.get("CASE_JARS_TO") or out / "artifacts") / step
        shutil.rmtree(keep, ignore_errors=True)
        keep.mkdir(parents=True)
        for module in jar_modules:
            own, attached = [], {}
            for jar in sorted((root / module / jar_dir).glob("*.jar")):
                if jar.name.startswith("original-"):
                    continue
                classifier = next((c for c in sorted(classifiers) if jar.name.endswith("-" + c + ".jar")), None)
                if not classifier and jar.name.endswith(("-sources.jar", "-javadoc.jar", "-tests.jar", "-test.jar", "-test-fixtures.jar")):
                    continue
                if (keep / jar.name).exists() and (keep / jar.name).read_bytes() != jar.read_bytes():
                    raise Stop(f"ambiguous module artifact {jar.name}")
                shutil.copy(jar, keep)
                if classifier:
                    attached.setdefault(classifier, []).append(jar.name)
                else:
                    own.append(jar.name)
            listed = root / module / "target/itl-runtime-classpath.txt"
            if tool == "maven" and listed.is_file():
                (out / f"classpath-{step}").mkdir(exist_ok=True)
                text = listed.read_text().replace(str(Path.home() / ".m2/repository"), "$M2").replace(os.environ.get("ITL_READINESS_M2") or "/nonexistent", "$M2")
                (out / f"classpath-{step}" / (module.replace("/", "_") + ".txt")).write_text(text)
            # The module's resolved runtime scope, for a case whose brief names a runtime observation: its sibling
            # modules' jars at this pin are kept beside its own, and every other entry is named with its digest.
            if runtime_of(module):
                if tool == "maven":
                    repositories = [Path(p) for p in (os.environ.get("ITL_READINESS_M2"), str(Path.home() / ".m2/repository")) if p]
                    lines = maven_runtime(listed, root, repositories) if listed.is_file() else None
                else:
                    written = work / "runtime" / ((project(module).replace(":", "_") or "_") + ".txt")
                    lines = gradle_runtime(written) if written.is_file() else None
                if lines is not None:
                    # (`own`: the module's own jar, which a caller's class path starts with: the one the build made
                    # for it, and not a jar of test resources it packs beside it.)
                    runtime[module] = {"own": archives.main_jars(own), "entries": runtime_rows(lines, keep)}
            if tool == "maven":
                repositories = [Path(p) for p in (os.environ.get("ITL_READINESS_M2"), str(Path.home() / ".m2/repository"), local) if p]
                for scope in spec.get("classpathScopes", []):
                    cp = root / module / f"target/itl-{scope}-classpath.txt"
                    if not cp.is_file():
                        if code:
                            continue
                        raise Stop(f"missing {scope} classpath of {module}")
                    entries = runtime_rows(maven_runtime(cp, root, repositories), keep)
                    scopes.setdefault(scope, {})[module] = {"own": archives.main_jars(own), "entries": entries}
                    if scope == "runtime":
                        runtime[module] = scopes[scope][module]
            else:
                for index, conf in enumerate(spec.get("inspectConfigurations", [])):
                    cp = work / f"scope-{index}" / ((project(module).replace(":", "_") or "_") + ".txt")
                    if not cp.is_file():
                        if code:
                            continue
                        raise Stop(f"missing configuration {conf} of {module}")
                    scope = conf if isinstance(conf, str) else conf["name"]
                    scopes.setdefault(scope, {})[module] = {"own": archives.main_jars(own), "entries": runtime_rows(gradle_runtime(cp), keep)}
            if module in runtime and scopes:
                runtime[module] = {**runtime[module], "scopes": {k:v[module] for k,v in scopes.items() if module in v and k != "runtime"}}
            if classifiers:
                if missing := classifiers - attached.keys():
                    if not code:
                        raise Stop(f"missing attached classifiers for {module}: {sorted(missing)}")
                for inventory_scope in [runtime, *scopes.values()]:
                    if module in inventory_scope:
                        inventory_scope[module]["attached"] = attached
    parent = parent_side(step, files, chosen, ran)
    record = {"case": case, "step": step, "revision": revision, "buildExit": code, "landedClasses": [c for _, c in chosen], **counts, "failing": failing,
              **({"setAside": aside} if aside else {}), **({"needsNetwork": own_evidence} if own_evidence else {}),
              "decisions": {"checkout": CHECKOUT, "jdks": releases, "buildOn": spec["jdk"], "profile": profile,
                            **({"aliases": spec["aliases"]} if spec.get("aliases") else {}),
                            **({"parentSide": parent} if parent else {}),
                            **({"notAtThisPin": absent} if absent else {}),
                            **({"skippedIntegrationTests": skipped_it} if skipped_it else {}),
                            **({"gradleHome": "the step's own, " + ("kept from run to run" if scratch != work else "removed with the step")} if tool == "gradle" else {}),
                            **({"prepared": laid} if laid else {}),
                            **({"preparation": {**edits, "by": [s["id"] for s in spec.get("settings") or [] if (s.get("set") or {}).get("prepare")
                                                                 and any(row["id"] == s["id"] and row["applied"] for row in profile)]}}
                               if edits and (edits["modified"] or edits["created"]) else {}),
                            **({"verificationOff": unverified} if unverified else {}),
                            **({"specNotTheOperations": spec["notTheOperations"]} if spec.get("notTheOperations") else {}),
                            **({"withoutPrepared": spec["withoutPrepared"]} if spec.get("withoutPrepared") else {}),
                            **({"runtime": {m: {"entries": len(scope["entries"]), "siblings": sorted(r["jar"] for r in scope["entries"] if r.get("jar"))}
                                            for m, scope in runtime.items()}} if wants_runtime else {}),
                            "agentPreload": {"asked": wanted, **preloads(preload_log)}}}
    if step == "transplant":
        record["verdict"] = "fails" if failing else ("passes" if ran and whole else "does-not-build")
    def keep_record(name, text=None):
        if text is not None:
            (out / name).write_text(text)
        if os.environ.get("ITL_READINESS_SCRATCH") and not os.environ.get("CASE_JARS_TO"):      # a resolution, which keeps `artifacts`
            (out / "artifacts" / RECORDS).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out / name, out / "artifacts" / RECORDS / name)
    if step != "transplant":
        for name in auxiliary_reports(spec, (side,)):
            if (out / name).is_file():
                keep_record(name)
    keep_record(f"tests-{step}.json", json.dumps(record, sort_keys=True) + "\n")
    print(json.dumps(record, sort_keys=True))
    kept = None
    if keep is not None:
        kept = inventory(case, step, revision, keep, main_classes, f"{tool} on {releases[spec['jdk']]['version']}")
        if wants_runtime or runtime:
            kept["runtime"] = runtime
        if scopes:
            kept["scopes"] = scopes
        control = binding_control(kept, keep, work)
        if control:
            kept["bindingControl"] = control
            print(f"binding control on {control['archive']}: packed again it is bound at the level of its {control['repacked']}; with {control['entry']} changed it is "
                  + ("not bound" if control["changed"] is None else f"STILL BOUND ({control['changed']})"))
        keep_record(f"artifacts-{step}.json", json.dumps(kept, indent=1, sort_keys=True) + "\n")
        print(f"{len(kept['jars'])} jar(s) kept; changed classes found: {sum(len(j['changedClasses']) for j in kept['jars'])}")
        if control and not control["holds"]:
            return 1                                   # a comparison that cannot tell a changed class apart binds nothing
    if step == "transplant":
        return 0                                       # evidence, not a gate: the verdict says what happened
    # (Gradle ends a build with a failed test in failure whatever else it built; where failures are allowed, the
    # tests that ran and the jars that are there decide.)
    for row in aside:
        print(f"set aside, because it {row['why']} at the fix and at the parent: {row['test']}" if step == "parent" else
              f"to be set aside if the parent agrees, because it {row['why']}: {row['test']}")
    if own_evidence:
        print(f"case_task: needs-network {step} {len(own_evidence)} test(s) that the landing changed, or that are all there are: "
              + "; ".join(f"{r['test']} {r['why']}" for r in own_evidence[:3]))
        return 1
    if unconfirmed:
        print(f"case_task: network-at-the-fix-alone {step} did not fail for want of a network on test(s) that did at the fix: {', '.join(unconfirmed[:3])}")
        return 1
    if failing and not allow_failures:
        said = network_tests.failures(sorted(reports.glob("**/TEST-*.xml")))
        print(f"case_task: tests-failed {step} {len(failing)} of {ran} test(s): "
              + "; ".join(f"{test}: {network_tests.root_cause(said[test]['text'])}" if test in said else test for test in failing[:3]))
        return 1
    if not (whole or bool(aside) or (allow_failures and bool(failing) and bool(ran))):
        return 1
    if chosen and not ran and not (parent and parent["mode"] == "build-only"):
        print(f"case_task: zero-tests {step} ran none of the {len(chosen)} selected tests")
        return 1
    # A kept jar must hold the classes compiled from the changed production files; a landing that changed none
    # (a test alone) must leave the jars it was asked to keep, if any.
    has_jars = any(j["changedClasses"] for j in kept["jars"]) if main_classes else (bool(kept["jars"]) or not jar_modules)
    # A case that asked for its runtime closure must retain each requested module's main JAR, runtime scope, and bytes.
    runtime_issues = audit_runtime_retention(kept, runtime, jar_modules, runtime_of, wants_runtime, keep)
    if not kept["jars"] and (main_classes or jar_modules):
        print(f"case_task: missing-jar {step} produced no JAR for {jar_modules}")
    elif not has_jars:
        print(f"case_task: zero-changed-classes {step} matched no classes for {main_classes[:5]}")
    for outcome, detail in runtime_issues:
        print(f"case_task: {outcome} {step} {detail}")
    return 0 if (not failing or allow_failures) and has_jars and not runtime_issues else 1


# ------------------------------------------------------------------------------------------------- exact sources

def pom_of(path: Path, root_dir=None, repositories=(), seen=frozenset()) -> dict:
    """What a POM says of its own module, read without its parent: its coordinates (a module that names none takes
    its parent's group and version, as Maven does), its properties, and its dependencies that are not for tests."""
    path = path.resolve()
    root_dir = (root_dir or path.parent).resolve()
    if path in seen:
        raise Stop(f"cyclic Maven parent or BOM {path.name}")
    seen = seen | {path}
    root = ET.parse(path).getroot()
    ns = root.tag[: root.tag.index("}") + 1] if root.tag.startswith("{") else ""
    text = lambda node, name: (node.findtext(ns + name) or "").strip() if node is not None else ""      # noqa: E731
    parent = root.find(ns + "parent")
    def inherited(group, artifact, version, relative=None):
        choices = []
        if relative:
            choices.append((root_dir, path.parent / relative))
        for repo in repositories:
            choices.append((repo.resolve(), repo / group.replace(".", "/") / artifact / version / f"{artifact}-{version}.pom"))
        for base, candidate in choices:
            candidate = candidate.resolve()
            if candidate != path and candidate.is_relative_to(base) and candidate.is_file():
                model = pom_of(candidate, root_dir, repositories, seen)
                if (model["groupId"],model["artifactId"]) == (group,artifact) and (model["version"] == version or "$" in version):
                    return model
        return {}

    ancestor = {}
    if parent is not None:
        ancestor = inherited(text(parent,"groupId"), text(parent,"artifactId"), text(parent,"version"),
                             parent.findtext(ns+"relativePath", "../pom.xml"))
    properties = {**ancestor.get("properties", {}), **{p.tag[len(ns):]: (p.text or "").strip() for p in root.findall(ns + "properties/*")}}
    coordinates = {"groupId": text(root, "groupId") or text(parent, "groupId"), "artifactId": text(root, "artifactId"),
                   "version": text(root, "version") or text(parent, "version")}
    properties.update({"project.version": coordinates["version"], "project.groupId": coordinates["groupId"], "project.artifactId": coordinates["artifactId"]})

    def filled(value: str) -> str:
        for _ in range(5):
            value = re.sub(r"\$\{([^}]+)\}", lambda m: properties.get(m.group(1), m.group(0)), value)
        return value

    managed = dict(ancestor.get("managed", {}))
    coordinates = {k:filled(v) for k,v in coordinates.items()}
    direct = {}
    for d in root.findall(f"{ns}dependencyManagement/{ns}dependencies/*"):
        group, artifact, version = (filled(text(d, k)) for k in ("groupId","artifactId","version"))
        if text(d, "scope") == "import" and text(d, "type") == "pom":
            bom = inherited(group,artifact,version)
            for key, value in bom.get("managed", {}).items():
                managed.setdefault(key, value)
        else:
            direct[(group,artifact)] = version
    managed.update(direct)
    dependencies = list(ancestor.get("dependencies", []))
    for d in root.findall(ns + "dependencies/*"):
        if text(d, "scope") in ("test", "system") or text(d, "optional") == "true":
            continue
        group, artifact = filled(text(d, "groupId")), filled(text(d, "artifactId"))
        dependencies = [dep for dep in dependencies if (dep["groupId"],dep["artifactId"]) != (group,artifact)]
        dependencies.append({"groupId":group, "artifactId":artifact, "version":filled(text(d,"version") or managed.get((group,artifact),"")),
                             "scope":text(d,"scope") or "compile"})
    return {**coordinates, "parent": {k: text(parent, k) for k in ("groupId", "artifactId", "version")} if parent is not None else None,
            "properties": properties, "dependencies": dependencies, "managed": managed}


def gradle_model(root_dir: Path, module: str) -> dict:
    """Lightweight metadata for a Gradle or POM-less module compiled via `from_sources`."""
    props: dict[str, str] = {}
    for candidate in (root_dir / "gradle.properties", root_dir / module / "gradle.properties"):
        if candidate.is_file():
            for line in candidate.read_text(errors="replace").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith(("#", "!")):
                    continue
                if "=" in stripped:
                    k, v = stripped.split("=", 1)
                    props[k.strip()] = v.strip()
    build_texts = []
    for base in (root_dir, root_dir / module):
        for name in ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"):
            p = base / name
            if p.is_file():
                build_texts.append(p.read_text(errors="replace"))
    joined = "\n".join(build_texts)
    group = props.get("group", "")
    if not group:
        if m := re.search(r"""\bgroup\s*=\s*['"]([^'"]+)['"]""", joined):
            group = m.group(1).strip()
    version = props.get("version", "")
    if not version:
        if m := re.search(r"""\bversion\s*=\s*['"]([^'"]+)['"]""", joined):
            version = m.group(1).strip()
    artifact = Path(module).name if module and module != "." else ""
    if not artifact:
        if m := re.search(r"""rootProject\.name\s*=\s*['"]([^'"]+)['"]""", joined):
            artifact = m.group(1).strip()
        else:
            artifact = root_dir.name
    for rx in (r"JavaLanguageVersion\.of\(\s*(\d+)\s*\)",
               r"(?:source|target)Compatibility\s*=\s*(?:JavaVersion\.VERSION_(?:1_)?|['\"](?:1\.)?)(\d+)"):
        if m := re.search(rx, joined):
            props.setdefault("javac.target.version", m.group(1))
            break
    has_gradle = bool(build_texts) or any((root_dir / n).is_file() for n in ("gradle.properties", "gradlew"))
    return {"groupId": group, "artifactId": artifact, "version": version, "parent": None,
            "properties": props, "dependencies": [], "managed": {}, "buildSystem": "gradle" if has_gradle else "plain"}


def _module_source_roots(module_dir: Path) -> list[Path]:
    """Return `src/main/java` and any multi-release `src/main/java<N>` directories present under a module."""
    roots: list[Path] = []
    main_dir = module_dir / "src/main"
    if not main_dir.is_dir():
        return roots
    for child in sorted(main_dir.iterdir()):
        if child.is_dir() and (child.name == "java" or re.fullmatch(r"java[1-9][0-9]*", child.name)):
            roots.append(child)
    return roots


def from_sources(spec, step, revision, mirror, view, scratch, work, out, root, changed, values, profile) -> int:
    """The changed module (or explicit source subset) compiled from its exact pinned sources with javac alone: every
    Java file under its source roots (or `sourceFiles`) but `module-info.java`, its resources, a version template filled
    from the POM's or Gradle metadata's coordinates where the profile names one, against the dependencies the module's
    own POM declares with a version it can state itself plus any explicit `sourceDependencies` / `sourceJars`.
    Supports both Maven (POM-based) and Gradle / POM-less repositories as well as explicit `source-subset` compilations.
    What it is not is recorded with it (`conditions`, `evidenceClass`)."""
    case = spec["case"]
    homes = {j["id"]: jdk_home(j, view, scratch) for j in spec["jdks"]}
    java_home = homes[spec["jdk"]]
    source_files_spec = values.get("sourceFiles") or []
    explicit_sources: list[Path] = []
    if source_files_spec:
        root_resolved = root.resolve()
        for entry in source_files_spec:
            if not isinstance(entry, str) or not entry or entry.startswith("/") or ".." in Path(entry).parts:
                raise Stop(f"invalid sourceFiles entry: {entry!r}")
            matches = sorted(root.glob(entry)) if any(ch in entry for ch in "*?[") else [root / entry]
            for p in matches:
                resolved = p.resolve()
                if not resolved.is_relative_to(root_resolved):
                    raise Stop(f"sourceFiles entry escapes checkout: {entry!r}")
                if resolved.is_file() and resolved.suffix == ".java" and resolved.name != "module-info.java":
                    if resolved not in explicit_sources:
                        explicit_sources.append(resolved)
        if not explicit_sources:
            raise Stop(f"sourceFiles matched no .java files: {', '.join(source_files_spec)}")
    main_modules, main_classes = modules_of(changed)
    if values.get("sourceModules"):
        main_modules = list(dict.fromkeys(values["sourceModules"]))
    elif not main_modules and explicit_sources:
        inferred_mods, inferred_classes = modules_of([p.relative_to(root.resolve()).as_posix() for p in explicit_sources])
        main_modules = inferred_mods or ["."]
        if not main_classes:
            main_classes = inferred_classes
    if not main_modules:
        raise Stop("no changed production module for exact sources")
    if not main_classes and explicit_sources:
        _, main_classes = modules_of([p.relative_to(root.resolve()).as_posix() for p in explicit_sources])
    repositories = [Path(p) for p in (os.environ.get("ITL_READINESS_M2"),) if p]
    if view:
        repositories += [view / "m2"]
    module = root / main_modules[0]
    models = {}
    for m in main_modules:
        pom_path = root / m / "pom.xml"
        if pom_path.is_file():
            models[m] = {**pom_of(pom_path, root, repositories), "buildSystem": "maven"}
        else:
            models[m] = gradle_model(root, m)
    pom = models[main_modules[0]]
    build_systems = {m_data["buildSystem"] for m_data in models.values()}
    build_system = "maven" if build_systems == {"maven"} else ("gradle" if "gradle" in build_systems else "plain")
    release = values.get("javacRelease") or next((pom["properties"][k] for k in ("maven.compiler.release", "javac.target.version", "maven.compiler.target")
                                                  if re.fullmatch(r"\d+", pom["properties"].get(k, ""))), None)
    internal = {(p["groupId"], p["artifactId"], p["version"]) for p in models.values() if p["groupId"] or p["artifactId"]}
    dependencies = [d for model in models.values() for d in model["dependencies"]
                    if (d["groupId"], d["artifactId"], d["version"]) not in internal]
    versions = {}
    for dep in dependencies:
        if dep["version"] and versions.setdefault((dep["groupId"], dep["artifactId"]), dep["version"]) != dep["version"]:
            raise Stop("changed modules require incompatible dependency versions")
    stated = [d for d in dependencies if d["version"] and "${" not in d["version"] and not d["version"].endswith("-SNAPSHOT")]
    unstated = [f"{d['groupId']}:{d['artifactId']}:{d['version'] or '(no version)'}" for d in dependencies if d not in stated]
    stated += [dict(zip(("groupId", "artifactId", "version"), c.split(":")), scope="compile") for c in values.get("sourceDependencies") or []]
    jars = work / "dependencies"
    jars.mkdir()
    extra_jar_names: list[str] = []
    for entry in values.get("sourceJars") or []:
        if not isinstance(entry, str) or not entry or entry.startswith("/") or ".." in Path(entry).parts:
            raise Stop(f"invalid sourceJars entry: {entry!r}")
        found_jar = None
        for base_dir in ([view] if view else []) + [root]:
            cand = (base_dir / entry).resolve()
            if cand.is_relative_to(base_dir.resolve()) and cand.is_file():
                found_jar = cand
                break
        if found_jar is None:
            raise Stop(f"sourceJars entry not found: {entry}")
        shutil.copy(found_jar, jars / found_jar.name)
        extra_jar_names.append(found_jar.name)
    machine_maven = None      # the Maven on the machine's PATH, where the spec names none (recorded as a condition)
    if stated:
        # The declared dependencies alone, through a POM of the step's own that has no parent: Maven resolves them
        # at the door as any build's, and nothing of the project's build is read.
        rows = "".join(f"<dependency><groupId>{d['groupId']}</groupId><artifactId>{d['artifactId']}</artifactId><version>{d['version']}</version></dependency>" for d in stated)
        (work / "resolve").mkdir()
        (work / "resolve/pom.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>'
            f"<groupId>itl.exact-sources</groupId><artifactId>resolve</artifactId><version>1</version><packaging>pom</packaging><dependencies>{rows}</dependencies></project>\n")
        env = {**os.environ, "JAVA_HOME": str(java_home), "PATH": f"{java_home}/bin:{os.environ.get('PATH', '')}"}
        if spec.get("maven") or spec.get("mavenBySide"):
            mvn_bin = maven_home(spec, "fix" if step == "source-fix" else "parent", view, scratch, work) / "bin/mvn"
        else:
            mvn_found = shutil.which("mvn")
            if not mvn_found:
                raise Stop("sourceDependencies requires Maven, but no Maven distribution is configured or on PATH")
            mvn_bin = Path(mvn_found)
            machine_maven = {"path": mvn_found, "resolved": str(mvn_bin.resolve())}
            print(f"maven: the setup declares none, so the declared dependencies are resolved by the machine's {machine_maven['resolved']}")
        done = run([mvn_bin, "-B", "-e", "--no-transfer-progress", *([] if os.environ.get("ITL_READINESS_DOOR") else ["-o"]),
                    "org.apache.maven.plugins:maven-dependency-plugin:3.9.0:copy-dependencies", f"-DoutputDirectory={jars}", "-DincludeScope=runtime"], cwd=work / "resolve", env=env)
        if done.returncode:
            return 1
    evidence_class = "source-subset" if explicit_sources else "exact-sources"
    if explicit_sources:
        sources = explicit_sources
    else:
        sources = [p for m in main_modules for src_root in _module_source_roots(root / m)
                   for p in sorted(src_root.rglob("*.java")) if p.name != "module-info.java"]
    generated = work / "generated"
    template = values.get("sourceTemplate")
    made = []
    if template:
        raw_files = [(m, p) for m in main_modules for p in sorted((root / m / "src/main/java").rglob("*" + template["suffix"]))]
        for name, raw in raw_files:
            relative = raw.relative_to(root / name / "src/main/java")
            tokens = {"package": relative.parent.as_posix().replace("/", "."), **models[name]}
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
    # A multi-release module's versioned roots (`src/main/java11/...`) hold classes of the same names as its base
    # root's, which they override from that release on: in one javac call with the base each such class is a
    # duplicate. Each root is compiled on its own instead, with `--release N` against the base's classes, into the
    # archive's `META-INF/versions/N/`, as the project's build lays it out, and the archive says it is multi-release.
    versioned: dict[int, list[Path]] = {}
    base_sources = []
    for p in sources:
        at = re.search(r"(?:^|/)src/main/java([1-9][0-9]*)/", next((p.relative_to(b).as_posix() for b in (root, root.resolve()) if p.is_relative_to(b)), p.as_posix()))
        (versioned.setdefault(int(at[1]), []) if at else base_sources).append(p)
    feature = release_of(java_home)["feature"]
    if versioned and feature < max(versioned):
        raise Stop(f"the multi-release source root(s) for release(s) {sorted(versioned)} need a JDK of release {max(versioned)} or later; "
                   f"the step's javac is release {feature}")
    dependency_jars = [str(j) for j in sorted(jars.glob("*.jar"))]
    code = 0
    if base_sources or made:
        (work / "sources.txt").write_text("\n".join(str(p) for p in [*base_sources, *made]) + "\n")
        flags = ["--release", str(release)] if release else []
        if release and feature == 8:
            flags = ["-source", str(release), "-target", str(release)]
        cmd = [java_home / "bin/javac", *flags, "-proc:none", "-g", "-parameters", "-nowarn", "-encoding", "UTF-8",
               "-d", classes, *(["-cp", os.pathsep.join(dependency_jars)] if dependency_jars else []), f"@{work / 'sources.txt'}"]
        print("javac: " + " ".join(str(c) for c in cmd)[:2000])
        sys.stdout.flush()
        code = run(cmd, cwd=module).returncode
    for n in sorted(versioned):
        if code:
            break
        listed = work / f"sources-{n}.txt"
        listed.write_text("\n".join(str(p) for p in versioned[n]) + "\n")
        cmd = [java_home / "bin/javac", "--release", str(n), "-proc:none", "-g", "-parameters", "-nowarn", "-encoding", "UTF-8",
               "-d", classes / "META-INF/versions" / str(n), "-cp", os.pathsep.join([str(classes), *dependency_jars]), f"@{listed}"]
        print(f"javac (release {n}): " + " ".join(str(c) for c in cmd)[:2000])
        sys.stdout.flush()
        code = run(cmd, cwd=module).returncode
    print(f"build-exit={code}")
    for name in main_modules:
        resources = root / name / "src/main/resources"
        if resources.is_dir():
            if any((classes / p.relative_to(resources)).exists() for p in resources.rglob("*") if p.is_file()):
                raise Stop("changed modules contain conflicting resources")
            shutil.copytree(resources, classes, dirs_exist_ok=True)
    if versioned and code == 0:
        manifest = classes / "META-INF/MANIFEST.MF"
        text = manifest.read_text(errors="replace") if manifest.is_file() else "Manifest-Version: 1.0\n"
        if not re.search(r"(?im)^Multi-Release:\s*true\s*$", text):
            text = text.rstrip("\r\n") + "\nMulti-Release: true\n\n"
        manifest.write_text(text)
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
    conditions = []
    if evidence_class == "source-subset":
        conditions.append(f"this is a source-subset build ({len(sources)} explicit source file(s), not the full module)")
    if build_system == "maven":
        conditions.append("the project's own build did not run: only available parent POMs and BOMs were read, and no project plugin ran (no shading or relocation, no annotation "
                          "processing, no generated source but the version template)")
    else:
        conditions.append(f"the project's {build_system} build did not run: no build plugin or project dependency resolution ran (only explicit sourceDependencies/sourceJars were placed on the class path)")
    if machine_maven:
        conditions.append(f"the declared dependencies were resolved by the Maven on the machine's PATH ({machine_maven['resolved']}), which the setup "
                          "neither declared nor pinned: another machine may resolve them with another Maven")
    if unstated:
        conditions.append(f"not on the class path, because the module's own POM states no version for them: {', '.join(unstated)}")
    conditions.append("the archive is this step's own packing of the compiled classes and the module's resources, not the artifact the project publishes")
    kept["exactSources"] = {
        "evidenceClass": evidence_class, "buildSystem": build_system,
        "module": main_modules[0], "modules": main_modules, "coordinates": {k: pom[k] for k in ("groupId", "artifactId", "version")}, "sources": len(sources),
        **({"subsetFiles": [p.relative_to(root.resolve()).as_posix() for p in sources]} if evidence_class == "source-subset" else {}),
        "generated": [p.relative_to(generated).as_posix() for p in made], "dependencies": [f"{d['groupId']}:{d['artifactId']}:{d['version']}" for d in stated],
        **({"sourceJars": extra_jar_names} if extra_jar_names else {}),
        **({"machineMaven": machine_maven} if machine_maven else {}),
        **({"multiRelease": {str(n): len(versioned[n]) for n in sorted(versioned)}} if versioned else {}),
        "conditions": conditions}
    kept["profile"] = profile
    (out / f"artifacts-{side}.json").write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n")
    found = sum(len(j["changedClasses"]) for j in kept["jars"])
    print(f"{len(sources)} source file(s), {len(made)} generated; changed classes found: {found}")
    if code == 0 and not found:      # javac that failed says why itself: no line of ours stands in for its errors
        print(f"case_task: zero-changed-classes {step} compiled no changed classes")
    return 0 if code == 0 and found else 1


if __name__ == "__main__":
    sys.exit(main())
