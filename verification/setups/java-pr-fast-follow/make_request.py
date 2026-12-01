#!/usr/bin/env python3
"""make_request.py: write request.json beside this file, the one setup request of
llm-dlc/loops/java-pr-fast-follow-brief.md (the /run-setup skill, jobs/setup.py).

Every revision is copied from the brief by this script, never retyped: each case heading
`## OWNER/REPO#N · ...` and its line `Compare parent `P` with landed `F``. The case label is REPO-N
(a label of this setup, not an example id). Both sides of every pair are pinned (`parent`, `fix`); the
submitted head and the target tip the brief also names are not, since no claim compares them.

    python3 verification/setups/java-pr-fast-follow/make_request.py

Stage 1 asked for the pins alone (most of the 100 revisions were not in this machine's mirrors, so the pin
job fetched them from each project's own repository). Stage 2 (this version) reads the trees the mirrors now hold
and adds, for every case but the three Caffeine ones, one `landed-tests` task at `tests-run` run by case_task.sh
beside this file; the Gradle distribution each Gradle revision's wrapper names, pinned and laid in the view at
downloads/gradle-VERSION-bin.zip; and the repositories a project's own build declares where it resolves SNAPSHOT
or milestone modules (Jackson: Sonatype's Central snapshots; Spring: repo.spring.io). Caffeine's build asks for
a JDK 26 this machine does not hold (its daemon criteria and its compiler toolchain): its JCache case is set up
from released inputs (both sides), and its two simulator cases, which no release publishes, get no task.
"""
import glob
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BRIEF = ROOT / "llm-dlc/loops/java-pr-fast-follow-brief.md"
BATCH = "java-pr-fast-follow"

HEADING = re.compile(r"^## (\S+)/(\S+)#(\d+) · .*?\n\n\*\*Change and revisions\.\*\*(.*?)\n", re.M | re.S)
PAIR = re.compile(r"Compare parent `([0-9a-f]{40})` with landed `([0-9a-f]{40})`")


def cases_of_brief() -> list[dict]:
    found = []
    for owner, repo, number, paragraph in HEADING.findall(BRIEF.read_text()):
        pair = PAIR.search(paragraph)
        if not pair:
            raise SystemExit(f"{owner}/{repo}#{number}: no `Compare parent ... with landed ...` line")
        found.append({"owner": owner, "repo": repo, "number": int(number), "parent": pair.group(1), "fix": pair.group(2)})
    if len(found) != 50:
        raise SystemExit(f"the brief has {len(found)} cases, not 50")
    return found


MIRRORS = Path.home() / ".cache/in-the-loop/git-mirrors"
SCRIPT = f"verification/setups/{BATCH}/case_task.sh"
GRADLE = {"spring-framework", "junit-framework", "caffeine"}
JDK_OF = {"assertj": "jdk-25", "spring-framework": "jdk-25", "junit-framework": "jdk-25"}     # the rest: jdk-21
SONATYPE_SNAPSHOTS = "https://central.sonatype.com/repository/maven-snapshots/"
SPRING = ["https://repo.spring.io/milestone/", "https://repo.spring.io/snapshot/"]
CENTRAL = "https://repo.maven.apache.org/maven2/"
# How case_task.sh lays each side's tree. Part of each task's `describes`, so that an operation of the first version
# (a shared clone, which in the sandbox checked out only pins a branch or tag reaches) is not taken for this one.
# The bare mirror a source's pins are pinned in and its tasks check out from, where it is not REPO.git. This machine's
# commons-codec.git is a partial clone without file contents (remote.origin.partialclonefilter=blob:none: 144 of the
# 368 files at each pin are absent), which no offline step can check out: the pin job clones a full one beside it.
MIRROR_OF = {"commons-codec": "commons-codec-full"}
CHECKOUT = "each pin fetched by its id from the bare mirror into a repository of the step's own (depth 1), then checked out"
# What the second resolutions of 2026-12-01 asked to change, case by case (the setup record's judgment calls say why).
# Each is part of that case's `describes` (and, for a Maven case, of its steps' environment), so only these cases'
# operations change and every case already ready keeps its operation and its receipt.
GRADLE_HOME = "a Gradle user home of the step's own, emptied at the start of each run (a miss Gradle recorded in one round is asked again in the next)"
AGAIN = {
    **{f"junit-framework-{n}": {"describes": {"gradleHome": GRADLE_HOME,
                                              "isolatedProjects": "off on the command line (-Dorg.gradle.isolated-projects=false), as the configuration cache is"}}
       for n in (5852, 6046, 6111, 6180, 6281)},
    **{f"spring-framework-{n}": {"describes": {"gradleHome": GRADLE_HOME}, "operation": {"rounds": 16}} for n in (37593, 37718)},
    "logback-1077": {"describes": {"surefire": "on the class path (-Dsurefire.useModulePath=false): on the module path the landed "
                                               "RollingFileAppenderTest's methods inherited from AbstractAppenderTest, in a package no selected "
                                               "class is in, are not opened to JUnit"},
                     "env": "CASE_MAVEN_FLAGS=-Dsurefire.useModulePath=false"},
}


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", str(MIRRORS / f"{repo}.git"), *args], capture_output=True, text=True, check=True).stdout


def wrapper_version(repo: str, commit: str) -> str:
    said = git(repo, "show", f"{commit}:gradle/wrapper/gradle-wrapper.properties")
    return re.search(r"gradle-(.+)-bin\.zip", said).group(1)


def landed_at(repo: str, parent: str, fix: str, side: str) -> list[str]:
    """The landed test files (the pins' own diff, without rename detection) that exist at one side."""
    changed = git(repo, "diff", "--no-renames", "--name-only", parent, fix).split()
    files = set(git(repo, "ls-tree", "-r", "--name-only", parent if side == "parent" else fix).split())
    return [f for f in changed if re.search(r"(^|/)src/test/java/.+Tests?\.java$", f) and f in files]


def released_candidates(versions: list[str]) -> list[dict]:
    base = f"{CENTRAL}com/github/ben-manes/caffeine/jcache"
    return [{"coordinates": f"com.github.ben-manes.caffeine:jcache:{v}", "sources": f"{base}/{v}/jcache-{v}-sources.jar",
             "jar": f"{base}/{v}/jcache-{v}.jar"} for v in versions]


def main() -> None:
    brief_cases = cases_of_brief()
    owners = {}
    for c in brief_cases:
        owners.setdefault(c["repo"], c["owner"])
    sources = [{"name": repo, "mirror": f"~/.cache/in-the-loop/git-mirrors/{MIRROR_OF.get(repo, repo)}.git", "url": f"https://github.com/{owner}/{repo}.git"}
               for repo, owner in owners.items()]
    jdks = {"8": "8.0.512.0+9-tem", "11": "11.0.33.0+10-tem", "17": "17.0.21.0+9-tem", "21": "21.0.13.0+9-tem", "25": "25.0.5.0+8-tem"}
    tools = [{"id": f"jdk-{v}", "kind": "jdk", "path": f"~/.sdkman/candidates/java/{name}"} for v, name in jdks.items()]
    tools.append({"id": "jdk-24", "kind": "jdk", "path": "~/.cache/in-the-loop/merged-pr-links/tools/jdk-24.0.2+12"})
    tools.append({"id": "maven-3.10.0", "kind": "tree", "path": "~/.sdkman/candidates/maven/3.10.0"})
    # One Gradle distribution for each version a Gradle case's wrapper names (both sides of each pair name the same),
    # pinned as the distribution of the first fix that names it, and laid in the view where case_task.sh looks.
    gradle_of = {}
    for c in brief_cases:
        if c["repo"] in GRADLE - {"caffeine"}:
            versions = {wrapper_version(c["repo"], c[side]) for side in ("parent", "fix")}
            if len(versions) != 1:
                raise SystemExit(f"{c['repo']}#{c['number']}: the two sides' wrappers differ: {sorted(versions)}")
            v = versions.pop()
            c["gradle"] = f"gradle-{v}"
            if v not in gradle_of:
                gradle_of[v] = {"id": f"gradle-{v}", "kind": "gradle-distribution", "version": v,
                                "wrapperOf": {"source": c["repo"], "revision": c["fix"]}, "as": f"downloads/gradle-{v}-bin.zip"}
                held = sorted(glob.glob(str(Path.home() / f".cache/in-the-loop/*/dl/gradle/gradle-{v}-bin.zip")))
                if held and os.path.isfile(held[0] + ".sha256"):
                    home = str(Path.home())
                    gradle_of[v].update(path=held[0].replace(home, "~", 1), checksumFile=(held[0] + ".sha256").replace(home, "~", 1))
    tools += [gradle_of[v] for v in sorted(gradle_of)]
    cases = []
    for c in brief_cases:
        name, repo = f"{c['repo']}-{c['number']}", c["repo"]
        case = {"case": name, "source": repo, "pullRequest": f"https://github.com/{c['owner']}/{repo}/pull/{c['number']}",
                "revisions": {"fix": c["fix"], "parent": c["parent"]}, "tasks": []}
        cases.append(case)
        if repo == "caffeine":
            if c["number"] == 2028:
                # Released inputs, both sides: the fix against the first JCache releases after it (3.3.2-SNAPSHOT at the fix),
                # and, as a case of its own, the parent against the last ones before it.
                case["released"] = {"candidates": released_candidates(["3.3.2", "3.3.3"]), "revision": "fix", "against": "parent"}
                cases.append({"case": f"{name}-parent-release", "source": repo, "pullRequest": case["pullRequest"],
                              "revisions": dict(case["revisions"]), "tasks": [],
                              "released": {"candidates": released_candidates(["3.3.1", "3.3.0"]), "revision": "parent", "against": "fix"}})
            continue
        tool = "gradle" if repo in GRADLE else "maven"
        jdk = JDK_OF.get(repo, "jdk-21")
        if tool == "maven":
            case.update(jdk=jdk, tools=[jdk, "maven-3.10.0"])
        else:
            used = ["jdk-17", "jdk-21", "jdk-25"] + (["jdk-24"] if repo == "junit-framework" else [])
            case.update(jdk=jdk, tools=used + [c["gradle"]])
        operation = {"door": {"tools": [tool]}}
        if repo.startswith("jackson-"):
            operation["repositories"] = REQUEST_RESOLVE + [SONATYPE_SNAPSHOTS]
        if repo == "spring-framework":
            operation["repositories"] = REQUEST_RESOLVE + SPRING
        case["operation"] = operation
        again = AGAIN.get(name, {})
        env = f'CASE_MIRROR="$HOME/.cache/in-the-loop/git-mirrors/{MIRROR_OF.get(repo, repo)}.git" CASE_FIX={c["fix"]} CASE_PARENT={c["parent"]}'
        if again.get("env"):
            env += " " + again["env"]
        out = f"verification/setups/{BATCH}/out/{name}/landed-tests"
        parent_has = bool(landed_at(repo, c["parent"], c["fix"], "parent"))
        consumer_steps = []
        for step in ("fix", "parent", "transplant"):
            s_ = {"name": step, "run": f"CASE_JARS_TO=/tmp/jars {env} bash {SCRIPT} {name} {step} {out}", "phase": "test"}
            if step == "fix" or (step == "parent" and parent_has):
                s_["promises"] = {"tests": {"min": 1, "reports": [f"{out}/reports/{step}/**/TEST-*.xml"]}}
            consumer_steps.append(s_)
        heavy = tool == "gradle"
        case["tasks"] = [{
            "name": "landed-tests",
            "level": "tests-run",
            "independent": True,
            "timeout": 5400 if heavy else 3600,
            "title": f"{name} ({c['owner']}/{repo}#{c['number']}): build the jars and run the landed test classes, at the fix and at the parent",
            "steps": [{"name": step, "run": f'{env} bash {SCRIPT} {name} {step} "$ITL_READINESS_OUT"'} for step in ("fix", "parent")],
            "tests": {"reports": ["reports/**/TEST-*.xml"], "min": 1},
            "outputs": [{"path": f"{kind}-{step}.json"} for step in ("fix", "parent") for kind in ("tests", "artifacts")],
            "resources": {"cpus": 4, "memory": "6G", "duration": "60m"} if heavy else {"cpus": 2, "memory": "4G", "duration": "30m"},
            "describes": {"build": f"{tool} on {jdk}" + ("" if tool == "maven" else f", {c['gradle']}"),
                          "landedTests": "every *Test(s) class the landing changed under a src/test/java; an abstract one through its concrete subclasses",
                          "checkout": CHECKOUT,
                          "parentHasLandedTests": parent_has, **again.get("describes", {})},
            **({"operation": again["operation"]} if again.get("operation") else {}),
            "consumer": {"stopOnFailure": False, "steps": consumer_steps,
                         "outputs": [f"{out}/{kind}-{step}.json" for step in ("fix", "parent") for kind in ("tests", "artifacts")]
                                    + [f"{out}/tests-transplant.json"]},
        }]
    request = {
        "schema": "itl-setup-request/v1",
        "batch": BATCH,
        "created": "2026-12-01T04:30:00+00:00",
        "title": "Setup for the Java fast-follow brief: 50 merged pull requests across 14 repositories, both pins of each, "
                 "built with their landed tests run at the fix and at the parent",
        "askedBy": "the setup agent of llm-dlc/loops/java-pr-fast-follow-brief.md (Claude Opus 5.5), following the /run-setup skill's steps",
        "sources": sources,
        "keys": "~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys",
        "resolveFrom": REQUEST_RESOLVE,
        "pinNetwork": "fetch",
        "pinResources": {"cpus": 2, "memory": "4G", "duration": "90m"},
        "tools": tools,
        "operation": {
            "base": {"path": "/usr/share/base-files",
                     "why": "No cache of an earlier campaign: each pin's tree comes from the bare mirror by its commit id, every dependency "
                            "through the door (this machine's S-batch mirror first), and each Gradle distribution as a pinned input in the view."},
            "view": {"env": "JPFF_VIEW"},
            "rounds": 6,
            "describes": {"platform": "linux-x86_64", "start": "empty dependency caches, the S batch's mirror first"},
        },
        "cases": cases,
    }
    (HERE / "request.json").write_text(json.dumps(request, indent=1, ensure_ascii=False) + "\n")
    tasks = sum(len(c["tasks"]) for c in cases)
    print(f"{HERE / 'request.json'}: {len(cases)} cases, {tasks} tasks, {len(sources)} sources, {len(tools)} tools "
          f"(Gradle {', '.join(sorted(gradle_of))})")


REQUEST_RESOLVE = ["file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/",
                   "https://repo.maven.apache.org/maven2/",
                   "https://plugins.gradle.org/m2/"]


if __name__ == "__main__":
    main()
