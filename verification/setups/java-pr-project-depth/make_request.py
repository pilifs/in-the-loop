#!/usr/bin/env python3
"""make_request.py: write request.json beside this file, the one setup request of
llm-dlc/loops/java-pr-project-depth-brief.md (the /run-setup skill, jobs/setup.py).

Every revision is copied from the brief by this script, never retyped: each case heading `## OWNER/REPO#N · ...`
and, in its paragraph **Change and revisions.**, either `Compare parent `P` with landed `F`` or
`Landed comparison [P → F](...)`. The case label is REPO-N (a label of this setup, not an example id). Both sides
of every pair are pinned (`parent`, `fix`); the submitted head and the target tip the brief also names are not,
since no claim compares them (the brief records them separately).

    python3 verification/setups/java-pr-project-depth/make_request.py

Stage 1 asked for the pins alone: 82 of the 100 revisions were not in this machine's mirrors, so the pin job
fetched them from each project's own GitHub repository. Stage 2 (this version) reads the trees the mirrors now hold
and adds, for every case but parquet-java's, one `landed-tests` task at `tests-run` run by case_task.sh beside this
file; the Gradle distribution each Gradle revision's wrapper names, pinned and laid in the view at
downloads/gradle-VERSION-bin.zip; and the repositories a project's own build declares where it resolves SNAPSHOT or
milestone modules (Jackson: Sonatype's Central snapshots; Spring: repo.spring.io). parquet-java's pins cannot be
built from what this machine may use (parquet-format-structures, on which every module depends, runs a `thrift`
0.25.0 executable this machine does not hold, and the pins' 1.19.0-SNAPSHOT siblings are not published): its six
cases are set up from released inputs, each side against the releases that may hold its files.

Stage 4 (after the first resolution of the tasks): per-case settings for the 18 tasks it withheld for reasons of the
build's own (CASE_ENV), and released inputs, beside their withheld tasks, for the three Jackson 3.1 cases whose
SNAPSHOT parent has gone from Sonatype's snapshots (JACKSON_RELEASED).

Stage 5 (after the second resolution): jackson-databind #6241 loads Byte Buddy's agent at JVM start instead of
attaching, and Log4j 2 #4245 builds the two java9 modules its pins unpack (CASE_ENV); the other 16 were ready.
"""
import glob
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BRIEF = ROOT / "llm-dlc/loops/java-pr-project-depth-brief.md"
BATCH = "java-pr-project-depth"

HEADING = re.compile(r"^## (\S+)/(\S+)#(\d+) · .*?\n\n\*\*Change and revisions\.\*\*(.*?)\n", re.M | re.S)
PAIRS = (re.compile(r"Compare parent `([0-9a-f]{40})` with landed `([0-9a-f]{40})`"),
         re.compile(r"Landed comparison \[([0-9a-f]{40}) → ([0-9a-f]{40})\]"))
MIRRORS = Path.home() / ".cache/in-the-loop/git-mirrors"
SCRIPT = f"verification/setups/{BATCH}/case_task.sh"
GRADLE = {"spring-framework", "lucene"}
MAVEN = {"commons-io", "jackson-core", "jackson-databind", "avro", "logging-log4j2"}
RELEASED = {"parquet-java"}
SONATYPE_SNAPSHOTS = "https://central.sonatype.com/repository/maven-snapshots/"
SPRING = ["https://repo.spring.io/milestone/", "https://repo.spring.io/snapshot/"]
CENTRAL = "https://repo.maven.apache.org/maven2/"
CHECKOUT = "each pin fetched by its id from the bare mirror into a repository of the step's own (depth 1), then checked out"
LANDED = ("every changed test file under a src/test (Lucene) or src/test/java whose name Surefire's default includes take "
          "(Test*, *Test, *Tests, *TestCase); an abstract one through its concrete subclasses")
GRADLE_HOME = "a Gradle user home of the step's own, emptied at the start of each run"
# The parquet-java releases that may hold a side's changed files: the pins are 1.19.0-SNAPSHOT of October and
# November 2026, after the 1.18 branch; a release that does not exist is recorded as unreadable and blocks nothing.
PARQUET_RELEASES = ["1.19.0", "1.18.3", "1.18.2", "1.18.1"]
# Heavier than the rest: Lucene #17001's landed TestRandomChains (lucene/analysis.tests) builds every analysis module.
HEAVY = {"lucene-17001": {"resources": {"cpus": 4, "memory": "8G", "duration": "90m"}, "timeout": 7200}}
# Settings a case's steps make, from what the first resolution of the stage-2 tasks showed (each one's receipt is the
# evidence; the setup record's judgment calls say why):
# - Lucene: its gradlew makes .gradle/tmp and points java.io.tmpdir there, and its build service lists that folder
#   when the build ends; the step calls Gradle itself, so it does the same (each Lucene task ran its landed tests and
#   then failed on NoSuchFileException .gradle/tmp).
# - Log4j 2: logging-parent's validate-changelog execution reads its schema from logging.apache.org, which no
#   offline run can; -Dxml.skip=true skips it (the step already skips the build's other checks).
# - jackson-databind #6241: its POM runs the whole PrimarySuite whatever -Dtest says, and seven Mockito tests there
#   fail before the landed class is reached: Byte Buddy 1.15.10 cannot self-attach through an external process in
#   the sandbox (the Jackson 2 pin of #6462, on Byte Buddy 1.18.15, does). Stage 4 told the JVMs they may attach to
#   themselves (J14): the attach then went through, and the agent failed to initialize in the forked JVM ("Agent JAR
#   loaded but agent failed to initialize", the second resolution's receipt). Stage 5 loads Byte Buddy's agent when
#   the forked JVM starts instead (-javaagent, as Mockito documents for JVMs that may not attach), so nothing attaches:
#   Mockito finds the agent installed. -DargLine replaces the POM's java21 profile argLine, so its two --add-opens
#   go in JDK_JAVA_OPTIONS, which the java launcher of each forked JVM reads (and Maven's own, harmlessly).
# - Log4j 2 #4245: at its pins log4j-api and log4j-core unpack the log4j-api-java9 and log4j-core-java9 zips at
#   prepare-package (maven-dependency-plugin unpack, not a declared dependency), so -pl ... -am leaves those two
#   modules out and the unpack finds nothing offline; a second -pl names them (the later Log4j pins have no such
#   modules).
# - jackson-core #1636 and Avro #3822: the parent's copy of the landed class runs nothing as the landing meant
#   (#1636's PointerFromContextTest has no @Test there: the landing added them; Avro's IdlUtilsTest is the dormant
#   class the landing renamed and repaired, "Enable and fix the dormant IdlUtils tests"), so the parent builds the
#   jars alone and the transplant runs the fix's tests on the parent's code.
CASE_ENV = {**{f"lucene-{n}": "CASE_GRADLE_TMPDIR=project" for n in (16382, 17045, 16582, 16593, 17001, 16530, 16139, 16271, 17067, 16989)},
            **{f"logging-log4j2-{n}": "CASE_MAVEN_FLAGS=-Dxml.skip=true" for n in (4474, 4420, 4469, 4419)},
            "logging-log4j2-4245": "CASE_MAVEN_FLAGS='-Dxml.skip=true -pl log4j-api-java9,log4j-core-java9'",
            "jackson-databind-6241": ("JDK_JAVA_OPTIONS='--add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED' "
                                      "CASE_MAVEN_FLAGS='-DargLine=-javaagent:${settings.localRepository}/net/bytebuddy/byte-buddy-agent/1.15.10/byte-buddy-agent-1.15.10.jar'"),
            "jackson-core-1636": "CASE_PARENT_TESTS=none",
            "avro-3822": "CASE_PARENT_TESTS=none"}
PARENT_RUNS_NONE = {"jackson-core-1636", "avro-3822"}
# Jackson 3.1 pins whose build can no longer be configured: their parent tools.jackson:jackson-base at 3.1.5-SNAPSHOT
# (#1619, #6048) or 3.1.7-SNAPSHOT (#1695) is gone from Sonatype's snapshots (HTTP 404 in the first resolution) and
# no source this machine may use holds it. By the user's standing decision of 2026-11-26 they are set up from released
# inputs as well (their task stays, withheld): each side against the release of its SNAPSHOT and the ones beside it.
JACKSON_RELEASED = {"jackson-core-1619": ("tools.jackson.core", "jackson-core", ["3.1.4", "3.1.5", "3.1.6"]),
                    "jackson-core-1695": ("tools.jackson.core", "jackson-core", ["3.1.6", "3.1.7", "3.1.8"]),
                    "jackson-databind-6048": ("tools.jackson.core", "jackson-databind", ["3.1.4", "3.1.5", "3.1.6"])}
RESOLVE = ["file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/",
           "https://repo.maven.apache.org/maven2/",
           "https://plugins.gradle.org/m2/"]


def cases_of_brief() -> list[dict]:
    found = []
    for owner, repo, number, paragraph in HEADING.findall(BRIEF.read_text()):
        pair = next((m for m in (p.search(paragraph) for p in PAIRS) if m), None)
        if not pair:
            raise SystemExit(f"{owner}/{repo}#{number}: no parent and landed commit in its paragraph")
        found.append({"owner": owner, "repo": repo, "number": int(number), "parent": pair.group(1), "fix": pair.group(2)})
    if len(found) != 50:
        raise SystemExit(f"the brief has {len(found)} cases, not 50")
    return found


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", str(MIRRORS / f"{repo}.git"), *args], capture_output=True, text=True, check=True).stdout


def wrapper_version(repo: str, commit: str) -> str:
    said = git(repo, "show", f"{commit}:gradle/wrapper/gradle-wrapper.properties")
    return re.search(r"gradle-(.+)-bin\.zip", said).group(1)


def changed(repo: str, parent: str, fix: str) -> list[str]:
    return git(repo, "diff", "--no-renames", "--name-only", parent, fix).split()


def parent_has_landed(repo: str, parent: str, fix: str) -> bool:
    """Whether the parent holds any landed test file (the step then runs the parent's own copies)."""
    files = set(git(repo, "ls-tree", "-r", "--name-only", parent).split())
    return any(re.search(r"(^|/)src/test/(java/)?(.+/)?(Test\w*|\w*Tests?|\w*TestCase)\.java$", f) and f in files
               for f in changed(repo, parent, fix))


def parquet_candidates(modules: list[str]) -> list[dict]:
    base = f"{CENTRAL}org/apache/parquet"
    return [{"coordinates": ", ".join(f"org.apache.parquet:{m}:{v}" for m in modules),
             "sources": [f"{base}/{m}/{v}/{m}-{v}-sources.jar" for m in modules],
             "jar": [f"{base}/{m}/{v}/{m}-{v}.jar" for m in modules]} for v in PARQUET_RELEASES]


def jackson_candidates(group: str, artifact: str, versions: list[str]) -> list[dict]:
    base = f"{CENTRAL}{group.replace('.', '/')}/{artifact}"
    return [{"coordinates": f"{group}:{artifact}:{v}", "sources": [f"{base}/{v}/{artifact}-{v}-sources.jar"],
             "jar": [f"{base}/{v}/{artifact}-{v}.jar"]} for v in versions]


def gradle_tool(v: str, repo: str, commit: str) -> dict:
    tool = {"id": f"gradle-{v}", "kind": "gradle-distribution", "version": v,
            "wrapperOf": {"source": repo, "revision": commit}, "as": f"downloads/gradle-{v}-bin.zip"}
    home = str(Path.home())
    sums = sorted(glob.glob(f"{home}/.cache/in-the-loop/*/dl/gradle/gradle-{v}-bin.zip.sha256"))
    held = [s_[: -len(".sha256")] for s_ in sums if os.path.isfile(s_[: -len(".sha256")])]
    if held:
        tool.update(path=held[0].replace(home, "~", 1), checksumFile=(held[0] + ".sha256").replace(home, "~", 1))
    elif sums:
        tool["checksumFile"] = sums[0].replace(home, "~", 1)
    return tool


def main() -> None:
    brief_cases = cases_of_brief()
    owners = {}
    for c in brief_cases:
        owners.setdefault(c["repo"], c["owner"])
    sources = [{"name": repo, "mirror": f"~/.cache/in-the-loop/git-mirrors/{repo}.git", "url": f"https://github.com/{owner}/{repo}.git"}
               for repo, owner in owners.items()]
    jdks = {"11": "11.0.33.0+10-tem", "17": "17.0.21.0+9-tem", "21": "21.0.13.0+9-tem", "25": "25.0.5.0+8-tem"}
    tools = [{"id": f"jdk-{v}", "kind": "jdk", "path": f"~/.sdkman/candidates/java/{name}"} for v, name in jdks.items()]
    tools.append({"id": "maven-3.10.0", "kind": "tree", "path": "~/.sdkman/candidates/maven/3.10.0"})
    # One Gradle distribution for each version a Gradle case's wrapper names (both sides of each pair name the same),
    # pinned as the distribution of the first fix that names it, and laid in the view where case_task.sh looks.
    gradle_of = {}
    for c in brief_cases:
        if c["repo"] in GRADLE:
            versions = {wrapper_version(c["repo"], c[side]) for side in ("parent", "fix")}
            if len(versions) != 1:
                raise SystemExit(f"{c['repo']}#{c['number']}: the two sides' wrappers differ: {sorted(versions)}")
            v = versions.pop()
            c["gradle"] = f"gradle-{v}"
            gradle_of.setdefault(v, gradle_tool(v, c["repo"], c["fix"]))
    tools += [gradle_of[v] for v in sorted(gradle_of)]
    cases = []
    for c in brief_cases:
        name, repo = f"{c['repo']}-{c['number']}", c["repo"]
        case = {"case": name, "source": repo, "pullRequest": f"https://github.com/{c['owner']}/{repo}/pull/{c['number']}",
                "revisions": {"fix": c["fix"], "parent": c["parent"]}, "tasks": []}
        cases.append(case)
        if repo in RELEASED:
            # Released inputs, both sides: the fix against the releases that may hold its changed files and, as a case of
            # its own, the parent against the same releases (matching is by git blob id, whatever a release's date).
            modules = sorted({re.sub(r"/src/main/java/.*", "", f) for f in changed(repo, c["parent"], c["fix"]) if "/src/main/java/" in f})
            case["released"] = {"candidates": parquet_candidates(modules), "revision": "fix", "against": "parent"}
            cases.append({"case": f"{name}-parent-release", "source": repo, "pullRequest": case["pullRequest"],
                          "revisions": dict(case["revisions"]), "tasks": [],
                          "released": {"candidates": parquet_candidates(modules), "revision": "parent", "against": "fix"}})
            continue
        if name in JACKSON_RELEASED:
            candidates = jackson_candidates(*JACKSON_RELEASED[name])
            case["released"] = {"candidates": candidates, "revision": "fix", "against": "parent"}
            cases.append({"case": f"{name}-parent-release", "source": repo, "pullRequest": case["pullRequest"],
                          "revisions": dict(case["revisions"]), "tasks": [],
                          "released": {"candidates": [dict(c_) for c_ in candidates], "revision": "parent", "against": "fix"}})
        tool = "gradle" if repo in GRADLE else "maven"
        if tool == "maven":
            jdk = "jdk-21"
            used = (["jdk-11", "jdk-17", "jdk-21"] if repo == "avro" else [jdk]) + ["maven-3.10.0"]
        else:
            jdk = "jdk-25"
            used = ["jdk-17", "jdk-21", "jdk-25", c["gradle"]]
        case.update(jdk=jdk, tools=used)
        operation = {"door": {"tools": [tool]}}
        if repo.startswith("jackson-"):
            operation["repositories"] = RESOLVE + [SONATYPE_SNAPSHOTS]
        if repo == "spring-framework":
            operation["repositories"] = RESOLVE + SPRING
        if tool == "gradle":
            operation["rounds"] = 16
        case["operation"] = operation
        env = f'CASE_MIRROR="$HOME/.cache/in-the-loop/git-mirrors/{repo}.git" CASE_FIX={c["fix"]} CASE_PARENT={c["parent"]}'
        if name in CASE_ENV:
            env = f"{CASE_ENV[name]} {env}"
        out = f"verification/setups/{BATCH}/out/{name}/landed-tests"
        parent_has = parent_has_landed(repo, c["parent"], c["fix"]) and name not in PARENT_RUNS_NONE
        consumer_steps = []
        for step in ("fix", "parent", "transplant"):
            s_ = {"name": step, "run": f"CASE_JARS_TO=/tmp/jars {env} bash {SCRIPT} {name} {step} {out}", "phase": "test"}
            if step == "fix" or (step == "parent" and parent_has):
                s_["promises"] = {"tests": {"min": 1, "reports": [f"{out}/reports/{step}/**/TEST-*.xml"]}}
            consumer_steps.append(s_)
        heavy = HEAVY.get(name, {})
        if tool == "gradle":
            resources, timeout = {"cpus": 4, "memory": "6G", "duration": "60m"}, 5400
        elif repo == "logging-log4j2":
            resources, timeout = {"cpus": 2, "memory": "6G", "duration": "45m"}, 3600
        else:
            resources, timeout = {"cpus": 2, "memory": "4G", "duration": "30m"}, 3600
        describes = {"build": f"{tool} on {jdk}" + (f", {c['gradle']}" if tool == "gradle" else "")
                              + (", toolchains 11, 17 and 21" if repo == "avro" else ""),
                     "landedTests": LANDED, "checkout": CHECKOUT, "parentHasLandedTests": parent_has}
        if tool == "gradle":
            describes["gradleHome"] = GRADLE_HOME
        if repo == "lucene":
            describes["gradleProperties"] = "written from gradle/template.gradle.properties by Lucene's own generator, as its gradlew does"
            describes["gradleTmp"] = "the tree's .gradle/tmp, made and given as java.io.tmpdir, as Lucene's gradlew does (LUCENE-9471)"
        if name in PARENT_RUNS_NONE:
            describes["parentTests"] = "none: the parent's copy of the landed class runs nothing as the landing meant; the parent builds the jars alone"
        case["tasks"] = [{
            "name": "landed-tests",
            "level": "tests-run",
            "independent": True,
            "timeout": heavy.get("timeout", timeout),
            "title": f"{name} ({c['owner']}/{repo}#{c['number']}): build the jars and run the landed test classes, at the fix and at the parent",
            "steps": [{"name": step, "run": f'{env} bash {SCRIPT} {name} {step} "$ITL_READINESS_OUT"'} for step in ("fix", "parent")],
            "tests": {"reports": ["reports/**/TEST-*.xml"], "min": 1},
            "outputs": [{"path": f"{kind}-{step}.json"} for step in ("fix", "parent") for kind in ("tests", "artifacts")],
            "resources": heavy.get("resources", resources),
            "describes": describes,
            "consumer": {"stopOnFailure": False, "steps": consumer_steps,
                         "outputs": [f"{out}/{kind}-{step}.json" for step in ("fix", "parent") for kind in ("tests", "artifacts")]
                                    + [f"{out}/tests-transplant.json"]},
        }]
    request = {
        "schema": "itl-setup-request/v1",
        "batch": BATCH,
        "created": "2026-12-01T10:00:00+00:00",
        "title": "Setup for the Java project-depth brief: 50 merged pull requests across 8 repositories, both pins of each, "
                 "built with their landed tests run at the fix and at the parent",
        "askedBy": "the setup agent of llm-dlc/loops/java-pr-project-depth-brief.md (Claude Opus 5.5), following the /run-setup skill's steps",
        "sources": sources,
        "keys": "~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys",
        "resolveFrom": RESOLVE,
        "pinNetwork": "fetch",
        "pinResources": {"cpus": 2, "memory": "4G", "duration": "90m"},
        "tools": tools,
        "operation": {
            "base": {"path": "/usr/share/base-files",
                     "why": "No cache of an earlier campaign: each pin's tree comes from the bare mirror by its commit id, every dependency "
                            "through the door (this machine's S-batch mirror first), and each Gradle distribution as a pinned input in the view."},
            "view": {"env": "JPPD_VIEW"},
            "rounds": 6,
            "describes": {"platform": "linux-x86_64", "start": "empty dependency caches, the S batch's mirror first"},
        },
        "cases": cases,
    }
    (HERE / "request.json").write_text(json.dumps(request, indent=1, ensure_ascii=False) + "\n")
    tasks = sum(len(c["tasks"]) for c in cases)
    print(f"{HERE / 'request.json'}: {len(cases)} cases, {tasks} tasks, {len(sources)} sources, {len(tools)} tools "
          f"(Gradle {', '.join(sorted(gradle_of))})")

if __name__ == "__main__":
    main()
