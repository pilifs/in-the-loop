#!/usr/bin/env python3
"""make_request.py: write request.json beside this file, the one setup request of
llm-dlc/loops/java-pr-intake-2026-11-30-brief.md (the /run-setup skill, jobs/setup.py).

Every revision is copied from the brief by this script, never retyped: each case heading `## OWNER/REPO#N · ...`
and, in its paragraph **Change and revisions.**, the landed pair in one of the brief's four phrasings
(`Before `P`, landed `F``, `Compare `P` with landed `F``, `The landed pair is `P` → `F``, `Landed pair `P` → `F``).
The case label is REPO-N (a label of this setup, not an example id). Both sides of every pair are pinned (`parent`,
`fix`); the submitted head and the target tip the brief also names are not, since no claim compares them (the brief
records them separately).

    python3 verification/setups/java-pr-intake-2026-11-30/make_request.py

Stage 1 asked for the pins alone: 13 of the 14 distinct revisions were not in this machine's mirrors of
apache/kafka, apache/lucene and google/guava, so the pin job fetched them from each project's own GitHub repository
(both organisations are on the machine's list).

Stage 2 (this version) reads the trees the mirrors now hold and adds, for nine of the ten cases, one `landed-tests`
task at `tests-run`, run by case_task.sh beside this file at the fix and at the parent (and, in the job that consumes
it, the fix's changed tests laid over the parent where the landing changed a test beside production code), and the
Gradle distribution each Gradle revision's wrapper names, pinned and laid in the view. kafka-24438 changes two GitHub
workflow files and nothing a build reads: its pins are its inputs, and it has no task. The per-case settings
(CASES below) say which test classes run where the landing changed none, and why each other setting is there.
"""
import glob
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BRIEF = ROOT / "llm-dlc/loops/java-pr-intake-2026-11-30-brief.md"
BATCH = "java-pr-intake-2026-11-30"

HEADING = re.compile(r"^## (\S+)/(\S+)#(\d+) · .*?\n\n\*\*Change and revisions\.\*\*(.*?)\n", re.M | re.S)
C = r"`([0-9a-f]{40})`"
PAIRS = (re.compile(rf"Before {C}, landed {C}"),
         re.compile(rf"Compare {C} with landed {C}"),
         re.compile(rf"[Ll]anded pair (?:is )?{C} → {C}"))
RESOLVE = ["file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/",
           "https://repo.maven.apache.org/maven2/",
           "https://plugins.gradle.org/m2/"]
MIRRORS = Path.home() / ".cache/in-the-loop/git-mirrors"
SCRIPT = f"verification/setups/{BATCH}/case_task.sh"
CHECKOUT = "each pin fetched by its id from the bare mirror into a repository of the step's own (depth 1), then checked out"
GRADLE_HOME = "a Gradle user home of the step's own, emptied at the start of each run"
# Each repository's build: its tool and the JDK it runs on (case_task.sh says the same).
BUILD = {"kafka": ("gradle", "jdk-17"), "lucene": ("gradle", "jdk-25"), "guava": ("maven", "jdk-25")}
GUAVA_TOOLCHAINS = ("a toolchains.xml naming this machine's Temurin JDKs 25, 21, 17 and 11, with JDK 25 also offered as the "
                    "version 27 Guava's POMs select (none is held here or at an allowed source)")
# Per case: the step's settings (`env`), whether the job that consumes the task also runs the fix's changed tests on
# the parent (`transplant`: only where the landing changed a test beside production code), what the task's test
# classes are (`tests`), and its resources. The setup record's judgment calls say why each.
CASES = {
    # 3.9 line (Gradle 8.10.2): the landing changed the integration test alone, so no production class; the jar of
    # `tools` is kept for the domain agent. The parent's copy of the test is the intermittently failing one the
    # landing scoped: its failures are recorded, not a failure of the parent step.
    "kafka-24444": {"env": "CASE_JAR_MODULES=tools CASE_PARENT_FAILURES=allowed", "transplant": False,
                    "tests": "the landed LeaderElectionCommandTest (tools; in-process KRaft clusters), whole, at both pins",
                    "resources": ({"cpus": 4, "memory": "10G", "duration": "120m"}, 7200)},
    # ShareConsumerTest (clients-integration-tests) is a whole-cluster suite of the client; the brief's claims rest on
    # the cache and the manager, whose regressions run.
    "kafka-24425": {"env": "CASE_SKIP_TESTS=org.apache.kafka.clients.consumer.ShareConsumerTest", "transplant": True,
                    "tests": "the landed ShareSessionCacheTest (server) and SharePartitionManagerTest (core); ShareConsumerTest left out",
                    "resources": ({"cpus": 4, "memory": "10G", "duration": "120m"}, 7200)},
    "kafka-24440": {"env": "", "transplant": True,
                    "tests": "the landed ClassicGroupConverterTest and ConsumerGroupTest (group-coordinator); at the parent ConsumerGroupTest, "
                             "which held the moved tests",
                    "resources": ({"cpus": 4, "memory": "8G", "duration": "90m"}, 5400)},
    "lucene-16982": {"env": "CASE_GRADLE_TMPDIR=project CASE_TESTS=lucene/core:org.apache.lucene.search.TestTimeLimitingBulkScorer,"
                            "lucene/core:org.apache.lucene.search.TestConstantScoreScorer", "transplant": False,
                     "tests": "no test changed (Javadoc only): the existing TestTimeLimitingBulkScorer (windowed bulk scoring, which the PR "
                              "cites) and TestConstantScoreScorer (lucene/core), at both pins",
                     "resources": ({"cpus": 4, "memory": "6G", "duration": "60m"}, 5400)},
    "guava-8922": {"env": "CASE_TESTS=guava-tests:com.google.common.hash.FarmHashFingerprint64Test", "transplant": False,
                   "tests": "no test changed: the existing FarmHashFingerprint64Test the brief cites (JRE flavor), at both pins"},
    "guava-8882": {"env": "CASE_FLAVOR=android", "transplant": True,
                   "tests": "the landed ImmutableMapTest (android/guava-tests), at both pins"},
    "guava-8921": {"env": "CASE_TESTS=guava-tests:com.google.common.base.ThrowablesTest CASE_MAVEN_FLAGS=-Dsurefire.toolchain.version=17",
                   "transplant": False,
                   "tests": "no test changed: the existing ThrowablesTest the brief cites (JRE flavor), run on JDK 17 (Temurin 17.0.21+9), at both pins"},
    "guava-8919": {"env": "CASE_TESTS=guava-testlib:com.google.common.collect.testing.OpenJdk6MapTest", "transplant": False,
                   "tests": "the changed MapRemoveTester is suite code: OpenJdk6MapTest (guava-testlib), which runs the map suites over "
                            "java.util's maps, LinkedHashMap's known order among them, at both pins"},
    "guava-8920": {"env": "CASE_FLAVOR=android CASE_TESTS=android/guava-tests:com.google.common.collect.ImmutableListMultimapTest",
                   "transplant": False,
                   "tests": "no test changed: the existing ImmutableListMultimapTest the brief cites (android/guava-tests), at both pins"},
}
PINS_ONLY = {"kafka-24438": "the landing changes .github/workflows/build.yml alone (and the brief reads ci-complete.yml): "
                            "no build or test reads them, so the two pinned trees are the inputs"}


def cases_of_brief() -> list[dict]:
    found = []
    for owner, repo, number, paragraph in HEADING.findall(BRIEF.read_text()):
        pair = next((m for m in (p.search(paragraph) for p in PAIRS) if m), None)
        if not pair:
            raise SystemExit(f"{owner}/{repo}#{number}: no parent and landed commit in its paragraph")
        found.append({"owner": owner, "repo": repo, "number": int(number), "parent": pair.group(1), "fix": pair.group(2)})
    if len(found) != 10:
        raise SystemExit(f"the brief has {len(found)} cases, not 10")
    return found


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "--git-dir", str(MIRRORS / f"{repo}.git"), *args], capture_output=True, text=True, check=True).stdout


def wrapper(repo: str, commit: str) -> tuple[str, str]:
    said = git(repo, "show", f"{commit}:gradle/wrapper/gradle-wrapper.properties")
    m = re.search(r"gradle-(.+)-(bin|all)\.zip", said)
    return m.group(1), m.group(2)


def gradle_tool(v: str, kind: str, repo: str, commit: str) -> dict:
    tool = {"id": f"gradle-{v}", "kind": "gradle-distribution", "version": v,
            "wrapperOf": {"source": repo, "revision": commit}, "as": f"downloads/gradle-{v}-{kind}.zip"}
    home = str(Path.home())
    sums = sorted(glob.glob(f"{home}/.cache/in-the-loop/*/dl/gradle/gradle-{v}-{kind}.zip.sha256"))
    held = [s_[: -len(".sha256")] for s_ in sums if os.path.isfile(s_[: -len(".sha256")])]
    if held:
        tool.update(path=held[0].replace(home, "~", 1), checksumFile=(held[0] + ".sha256").replace(home, "~", 1))
    elif sums:
        tool["checksumFile"] = sums[0].replace(home, "~", 1)
    return tool


def task_of(c: dict, gradle: str | None) -> dict:
    name, repo = f"{c['repo']}-{c['number']}", c["repo"]
    tool, jdk = BUILD[repo]
    spec = CASES[name]
    env = f'CASE_MIRROR="$HOME/.cache/in-the-loop/git-mirrors/{repo}.git" CASE_FIX={c["fix"]} CASE_PARENT={c["parent"]}'
    if spec["env"]:
        env = f"{spec['env']} {env}"
    out = f"verification/setups/{BATCH}/out/{name}/landed-tests"
    consumer_steps = []
    for step in ("fix", "parent") + (("transplant",) if spec["transplant"] else ()):
        s_ = {"name": step, "run": f"CASE_JARS_TO=/tmp/jars {env} bash {SCRIPT} {name} {step} {out}", "phase": "test"}
        if step != "transplant":
            s_["promises"] = {"tests": {"min": 1, "reports": [f"{out}/reports/{step}/**/TEST-*.xml"]}}
        consumer_steps.append(s_)
    resources, timeout = spec.get("resources", ({"cpus": 4, "memory": "6G", "duration": "60m"}, 5400))
    describes = {"build": f"{tool} on {jdk}" + (f", {gradle}" if gradle else "") + (f"; {GUAVA_TOOLCHAINS}" if repo == "guava" else ""),
                 "tests": spec["tests"], "checkout": CHECKOUT}
    if spec["env"]:
        describes["settings"] = spec["env"]
    if gradle:
        describes["gradleHome"] = GRADLE_HOME
    if repo == "lucene":
        describes["gradleProperties"] = "written from gradle/template.gradle.properties by Lucene's own generator, as its gradlew does"
        describes["gradleTmp"] = "the tree's .gradle/tmp, made and given as java.io.tmpdir, as Lucene's gradlew does (LUCENE-9471)"
    outputs = [f"{out}/{kind}-{step}.json" for step in ("fix", "parent") for kind in ("tests", "artifacts")]
    if spec["transplant"]:
        outputs.append(f"{out}/tests-transplant.json")
    return {
        "name": "landed-tests",
        "level": "tests-run",
        "independent": True,
        "timeout": timeout,
        "title": f"{name} ({c['owner']}/{repo}#{c['number']}): build the jars and run its test classes, at the fix and at the parent",
        "steps": [{"name": step, "run": f'{env} bash {SCRIPT} {name} {step} "$ITL_READINESS_OUT"'} for step in ("fix", "parent")],
        "tests": {"reports": ["reports/**/TEST-*.xml"], "min": 1},
        "outputs": [{"path": f"{kind}-{step}.json"} for step in ("fix", "parent") for kind in ("tests", "artifacts")],
        "resources": resources,
        "describes": describes,
        "consumer": {"stopOnFailure": False, "steps": consumer_steps, "outputs": outputs},
    }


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
        name = f"{c['repo']}-{c['number']}"
        if BUILD[c["repo"]][0] == "gradle" and name not in PINS_ONLY:
            said = {wrapper(c["repo"], c[side]) for side in ("parent", "fix")}
            if len(said) != 1:
                raise SystemExit(f"{name}: the two sides' wrappers differ: {sorted(said)}")
            v, kind = said.pop()
            c["gradle"] = f"gradle-{v}"
            gradle_of.setdefault(v, gradle_tool(v, kind, c["repo"], c["fix"]))
    tools += [gradle_of[v] for v in sorted(gradle_of)]
    cases = []
    for c in brief_cases:
        name, repo = f"{c['repo']}-{c['number']}", c["repo"]
        case = {"case": name, "source": repo, "pullRequest": f"https://github.com/{c['owner']}/{repo}/pull/{c['number']}",
                "revisions": {"fix": c["fix"], "parent": c["parent"]}, "tasks": []}
        cases.append(case)
        if name in PINS_ONLY:
            continue
        tool, jdk = BUILD[repo]
        used = ["jdk-17", "jdk-21", "jdk-25"] + ([c["gradle"]] if tool == "gradle" else ["jdk-11", "maven-3.10.0"])
        case.update(jdk=jdk, tools=used)
        case["operation"] = {"door": {"tools": [tool]}, **({"rounds": 16} if tool == "gradle" else {})}
        case["tasks"] = [task_of(c, c.get("gradle"))]
    named = set(CASES) | set(PINS_ONLY)
    if named != {c["case"] for c in cases}:
        raise SystemExit(f"cases and settings differ: {sorted(named ^ {c['case'] for c in cases})}")
    request = {
        "schema": "itl-setup-request/v1",
        "batch": BATCH,
        "created": "2026-12-01T17:00:00+00:00",
        "title": "Setup for the Java PR intake brief of 30 November 2026: 10 merged pull requests (Kafka, Lucene, Guava), "
                 "both pins of each, built with their test classes run at the fix and at the parent (nine cases)",
        "askedBy": "the setup agent of llm-dlc/loops/java-pr-intake-2026-11-30-brief.md (Claude Opus 5.5), following the /run-setup skill's steps",
        "sources": sources,
        "keys": "~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys",
        "resolveFrom": RESOLVE,
        "pinNetwork": "fetch",
        "pinResources": {"cpus": 2, "memory": "4G", "duration": "60m"},
        "tools": tools,
        "operation": {
            "base": {"path": "/usr/share/base-files",
                     "why": "No cache of an earlier campaign: each pin's tree comes from the bare mirror by its commit id, every dependency "
                            "through the door (this machine's S-batch mirror first), and each Gradle distribution as a pinned input in the view."},
            "view": {"env": "JPI_VIEW"},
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
