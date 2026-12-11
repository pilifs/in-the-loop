#!/usr/bin/env python3
"""attached_test_jar.py SIDE OUT: one step of the task `attached-test-jar` of case pr-768 (apache/commons-text#768).

The setup request beside this file asks for it, for llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.md; its
registered plan names this task for its `compile` environment (JDK 21), which the brief's 768.5-768.6 use: each
pin's original `tests` classifier JAR, its member inventory, the matching main JAR and the ordered test class path
(JUnit Jupiter and the other test-scope dependencies) that a consumer loading the packaged
org.apache.commons.text.matcher.StringMatcherTest by name runs it with. A readiness operation runs it once a side,
and a domain agent's job that consumes the bundle runs the same command. It is adapted, unchanged but for the case,
from verification/setups/pr-commons-text-770-f21c1d94a919/attached_test_jar.py, which made the same plan task ready
for apache/commons-text#770 on the same Maven and JDK (itself the #731 step for apache/commons-collections).

    SIDE  fix (81de4f7a7c7d) or parent (a6cbba814422)
    OUT   the folder the step writes in

At the side's pin, with one Maven and one JDK held the same for both sides (PR768_MAVEN, PR768_JDK), and with
nothing else on the command line but what is listed here, it:

1. checks the pin out of the bare mirror (PR768_MIRROR): fetched by its id into a repository of the step's own, at
   depth 1, and HEAD checked to be the pin. Each side's own test tree is the one packaged: nothing is overlaid;
2. packages the root module: `mvn package -DskipTests` (main and test sources compiled, and the POM's own
   `test-jar` binding attaches the `tests` classifier; no test runs: the landed tests are the task landed-tests);
3. writes the effective model with maven-help-plugin 3.5.1, which shows the jar plugin's executions;
4. queries the root module's test class path with
   `org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath -DincludeScope=test`, a fresh Maven run,
   transitive dependencies left on;
5. records, in `artifacts-SIDE.json` (the inventory the receipt binds): the main JAR and the `-tests.jar` the
   package phase built, each with its SHA-256 and its members (jobs/archives.py), under `jars`; and each class
   path entry in its emitted order, with its coordinates (from its place in the local repository), its bytes and
   its SHA-256, under `classpath`.

Outputs in OUT: artifacts-SIDE.json, effective-pom-SIDE.xml, classpath-SIDE-test.txt (the plugin's own output, the
local repository written as $M2), build-SIDE.log. With CASE_JARS_TO set, the main JAR is also copied to
CASE_JARS_TO/SIDE/main/, the tests JAR to CASE_JARS_TO/SIDE/tests/ and the class path's files, in their order, to
CASE_JARS_TO/SIDE/test/ (a numbered prefix keeps the order), for a consumer to load from; each JAR's row in
artifacts-SIDE.json names that place (`staged`: main/NAME or tests/NAME), which the proof stage reads (VF-110).

It exits 0 when every Maven run exited 0, exactly one main JAR and one tests JAR are there, and the query wrote a
class path whose every entry is on disk. It decides no claim: which methods the packaged test class declares is
the domain agent's observation.

Behind a door (ITL_READINESS_DOOR) Maven reads the settings.xml the door laid in the step's home. Without one it
runs offline (-o), on ITL_READINESS_M2 as its local repository where that is set.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "jobs"))
import archives  # noqa: E402

CASE = "pr-768"
REVISIONS = {"fix": "81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81", "parent": "a6cbba814422a06a0366468b2346f52aaacf8f3d"}
DEPENDENCY = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath"
HELP = "org.apache.maven.plugins:maven-help-plugin:3.5.1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def local_repositories() -> list[Path]:
    """Where Maven's local repository may be: the readiness view's, the one the door's settings.xml names, the default."""
    found = []
    if os.environ.get("ITL_READINESS_M2"):
        found.append(Path(os.environ["ITL_READINESS_M2"]))
    settings = Path(os.environ.get("ITL_READINESS_MAVEN_SETTINGS") or Path.home() / ".m2/settings.xml")
    if settings.is_file():
        m = re.search(r"<localRepository>\s*([^<]+?)\s*</localRepository>", settings.read_text(errors="replace"))
        if m:
            found.append(Path(m.group(1).replace("${user.home}", str(Path.home()))))
    found.append(Path.home() / ".m2/repository")
    return found


def entry_of(index: int, raw: str, repositories: list[Path]) -> dict:
    path = Path(raw)
    row = {"index": index, "file": path.name}
    repository = next((r for r in repositories if r in path.parents), None)
    if repository is not None:
        parts = path.relative_to(repository).parts
        row["path"] = "$M2/" + "/".join(parts)
        if len(parts) >= 4:
            group, artifact, version = ".".join(parts[:-3]), parts[-3], parts[-2]
            stem = path.name[len(f"{artifact}-{version}"):] if path.name.startswith(f"{artifact}-{version}") else None
            classifier = stem[1:].rsplit(".", 1)[0] if stem and stem.startswith("-") else None
            row["coordinates"] = f"{group}:{artifact}:{version}" + (f":{classifier}" if classifier else "")
    else:
        row["path"] = str(path)
        row["outsideLocalRepository"] = True
    if path.is_file():
        row["bytes"] = path.stat().st_size
        row["sha256"] = sha256(path)
    elif path.is_dir():
        row["directory"] = True
    else:
        row["missing"] = True
    return row


def main() -> int:
    side, out = sys.argv[1], Path(sys.argv[2])
    if side not in REVISIONS:
        print(f"SIDE is fix or parent, not {side}")
        return 2
    revision = REVISIONS[side]
    mirror = Path(os.path.expanduser(os.environ["PR768_MIRROR"]))
    jdk = Path(os.path.expanduser(os.environ["PR768_JDK"]))
    maven = Path(os.path.expanduser(os.environ["PR768_MAVEN"]))
    out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    log = (out / f"build-{side}.log").open("w")

    def say(text: str) -> None:
        print(text, flush=True)
        log.write(text + "\n")
        log.flush()

    scratch = Path(tempfile.mkdtemp(prefix=f".testjar-{side}-", dir=os.environ.get("ITL_READINESS_SCRATCH") or out))
    try:
        tree = scratch / "tree"
        quiet = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        for command in (["git", "-c", "init.defaultBranch=pin", "init", "-q", str(tree)],
                        ["git", "-C", str(tree), "fetch", "-q", "--no-tags", "--depth=1",
                         "--upload-pack=git -c uploadpack.allowAnySHA1InWant=true upload-pack", str(mirror), revision],
                        ["git", "-C", str(tree), "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", "FETCH_HEAD"]):
            if subprocess.run(command, env=quiet).returncode:
                say(f"checkout of {revision} from {mirror} failed at: {' '.join(command[:4])}")
                return 2
        head = subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if head != revision:
            say(f"HEAD is {head}, not {revision}")
            return 2

        door = bool(os.environ.get("ITL_READINESS_DOOR"))
        common = ["-B", "-e", "--no-transfer-progress"]
        if not door:
            common.append("-o")
            if os.environ.get("ITL_READINESS_M2"):
                common.append(f"-Dmaven.repo.local={os.environ['ITL_READINESS_M2']}")
        env = {**os.environ, "JAVA_HOME": str(jdk), "PATH": f"{jdk / 'bin'}:{os.environ.get('PATH', '')}", "MAVEN_OPTS": "-Xmx1g"}
        mvn = str(maven / "bin/mvn")
        say(f"case={CASE} side={side} revision={revision} door={os.environ.get('ITL_READINESS_DOOR') or 'none'} phase={os.environ.get('ITL_READINESS_PHASE', '')}")
        version = subprocess.run([mvn, "-v"], cwd=tree, env=env, capture_output=True, text=True)
        say(version.stdout.strip())

        runs = []

        def maven_run(name: str, args: list[str]) -> int:
            command = [mvn, *common, *args]
            say(f"== {name}: mvn {' '.join(command[1:])}")
            ran = subprocess.run(command, cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            log.write(ran.stdout)
            log.flush()
            print(ran.stdout[-4000:], flush=True)
            say(f"== {name}: exit {ran.returncode}")
            runs.append({"name": name, "arguments": [*common, *args], "exit": ran.returncode})
            return ran.returncode

        failed = maven_run("package", ["-DskipTests", "package"]) != 0
        effective = scratch / "effective-pom.xml"
        failed |= maven_run("effective-pom", [f"{HELP}:effective-pom", f"-Doutput={effective}"]) != 0
        listed = scratch / "classpath-test.txt"
        failed |= maven_run("build-classpath-test", [DEPENDENCY, "-DincludeScope=test", f"-Dmdep.outputFile={listed}"]) != 0

        repositories = local_repositories()
        m2_prefixes = [str(r) for r in repositories]

        def portable(text: str) -> str:
            for prefix in m2_prefixes:
                text = text.replace(prefix, "$M2")
            return text

        if effective.is_file():
            (out / f"effective-pom-{side}.xml").write_text(portable(effective.read_text(errors="replace")))
        else:
            failed = True
            say("effective-pom.xml was not written")

        jars_to = Path(os.environ["CASE_JARS_TO"]) / side if os.environ.get("CASE_JARS_TO") else None
        if jars_to:
            shutil.rmtree(jars_to, ignore_errors=True)
        classpath, classpath_record = [], None
        if not listed.is_file():
            failed = True
            say("build-classpath with includeScope=test wrote no class path")
        else:
            text = listed.read_text().strip()
            (out / f"classpath-{side}-test.txt").write_text(portable(text) + "\n")
            raws = [e for e in text.split(os.pathsep) if e]
            classpath = [entry_of(i, raw, repositories) for i, raw in enumerate(raws)]
            if not classpath or any(e.get("missing") for e in classpath):
                failed = True
                say(f"includeScope=test: {len(classpath)} entries, {sum(1 for e in classpath if e.get('missing'))} missing on disk")
            classpath_record = {"goal": DEPENDENCY, "argument": "-DincludeScope=test", "outputSha256": sha256(listed), "entries": len(classpath)}
            if jars_to:
                (jars_to / "test").mkdir(parents=True, exist_ok=True)
                for raw, entry in zip(raws, classpath):
                    if Path(raw).is_file():
                        shutil.copy(raw, jars_to / "test" / f"{entry['index']:03d}-{Path(raw).name}")

        target = tree / "target"
        built = sorted(target.glob("*.jar")) if target.is_dir() else []
        attached = re.compile(r"-(tests|test-sources|sources|javadoc)\.jar$")
        main_jars = [j for j in built if not attached.search(j.name)]
        tests_jars = [j for j in built if j.name.endswith("-tests.jar")]
        if len(main_jars) != 1 or len(tests_jars) != 1:
            failed = True
            say(f"expected one main JAR and one tests JAR under target/, found: {[j.name for j in built]}")
        jars = []
        for role, jar in [("main", j) for j in main_jars] + [("tests", j) for j in tests_jars]:
            jars.append({"name": jar.name, "role": role, "staged": f"{role}/{jar.name}", **archives.identity(jar, with_members=True)})
            if jars_to:
                (jars_to / role).mkdir(parents=True, exist_ok=True)
                shutil.copy(jar, jars_to / role / jar.name)
        release = jdk / "release"
        inventory = {"case": CASE, "step": side, "revision": revision, "module": "org.apache.commons:commons-text (root)",
                     "tree": subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD^{tree}"], capture_output=True, text=True).stdout.strip(),
                     "maven": {"home": os.environ["PR768_MAVEN"], "version": version.stdout.strip().splitlines()[0] if version.stdout.strip() else None},
                     "jdk": {"home": os.environ["PR768_JDK"], "releaseSha256": sha256(release) if release.is_file() else None},
                     "door": door, "runs": runs, "jars": jars,
                     "others": [{"name": j.name, "bytes": j.stat().st_size, "sha256": sha256(j)} for j in built if j not in main_jars and j not in tests_jars],
                     "testClasspath": classpath_record,
                     "classpath": classpath}
        (out / f"artifacts-{side}.json").write_text(json.dumps(inventory, indent=1, sort_keys=True) + "\n")
        say(f"jars: {[(j['name'], j['sha256'][:12]) for j in jars]}; test class path: {len(classpath)} entries")
        return 1 if failed else 0
    finally:
        log.close()
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
