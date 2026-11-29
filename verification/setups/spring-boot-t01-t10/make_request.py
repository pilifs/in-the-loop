# make_request.py [GRADLE-BY-CASE-JSON [GRADLE-TOOLS-JSON [GRADLE-TREE-BY-CASE-JSON]]] : writes request.json beside it (run from the repository root). The request is the record; this only keeps its ten rows alike.
# T10's task was then replaced with `setup.py add --case T10 --replace` (its steps set CASE_LEAVE_OUT), and T08's the same way (its steps set
# CASE_INIT_IN_HOME, then CASE_BUILDSRC_CHECKS_OFF too, and the task has its own operation.repositories, Maven Central first and the
# S mirror last, whose json-smart index hid the versions Gradle 7's range needs); the request keeps why, under each task's `missing`: a request written again
# from here must have both done again.
import json, sys
F = "verification/setups/spring-boot-t01-t10"
CACHE = "~/.cache/in-the-loop/spring-boot-pr-links-s01-s50"
MIRROR = "~/.cache/in-the-loop/git-mirrors/spring-boot.git"
JAVA = ["8.0.512.0+9-tem", "11.0.33.0+10-tem", "17.0.21.0+9-tem", "21.0.13.0+9-tem", "25.0.5.0+8-tem"]
CASES = [  # case, PR, parent, fix, jar projects, landed tests the brief cites
 ("T01", 49285, "bd663c155165ee58550ce67c93d1cff287a712a5", "bf1b0f6e32a91f2e56c8f6ea6a8aabae0bfe889a", ["core:spring-boot"], "log4j2 and logback ColorConverterTests"),
 ("T02", 50891, "e7741bf1522ee61298b28d9214cbc38a0a168956", "39bc9e91db80fe14e0f3160a730fc68b69fd974b", ["core:spring-boot"], "RetryPolicySettingsTests"),
 ("T03", 49883, "c44336780d964f2ba03dc6b97f5e866970232891", "e328ca98c0ece764a30123891094ec5a6fb0e348", ["module:spring-boot-session"], "JdbcSessionAutoConfigurationTests (the Redis one is a dockerTest, not run)"),
 ("T04", 51656, "924d10733e3c084ff0b7c97856d20d1259415ae8", "1dab448cc973b36e53ea967a735e60cf40ba71a6", ["module:spring-boot-micrometer-tracing-opentelemetry"], "OpenTelemetryTracingAutoConfigurationTests"),
 ("T05", 51505, "a2869a0c6b38b37bc15a84a2388013ef68599986", "87cacdaabd38be0b8c0bc4a9809fbea35c9e48f8", ["loader:spring-boot-jarmode-tools"], "SbomCommandTests, ToolsJarModeTests"),
 ("T06", 50194, "6d28fc10f9386a039d6dbfe14ba8a240456abd93", "6644a6cbff48265ecf8d25ca10b87d8b3e013e5c", ["core:spring-boot"], "ApplicationHomeTests, ApplicationTempTests"),
 ("T07", 50119, "1e58a6e711e46dfefbe2fdff53f8d4c59ae88690", "52e0d7e2338c29b9a14d97bcd509888ffeeed7a7", ["core:spring-boot-autoconfigure", "core:spring-boot-docker-compose", "module:spring-boot-elasticsearch"], "ConnectionNamePredicateTests (the Elasticsearch integration test is a dockerTest, not run)"),
 ("T08", 34958, "d4980ea9931c6f48641dd0316d1b1737a50a4a7a", "5d49889bfde45ec0cf1d73b96ae61096add9dae7", ["spring-boot-project:spring-boot-actuator-autoconfigure"], "OtlpPropertiesConfigAdapterTests"),
 ("T09", 50957, "9d472e84717a1eb22843f694a61081e1ebf3e334", "42e725db10c06054db8960b587e891fea0add6ae", ["module:spring-boot-jms"], "JmsHealthContributorAutoConfigurationTests, JmsHealthIndicatorTests"),
 ("T10", 50899, "c539367ea2e7cad05519627205615d00058d07bb", "ccf6767e00f63475292a142fb74ccd8c479ab406", ["buildpack:spring-boot-buildpack-platform", "build-plugin:spring-boot-gradle-plugin"], "LifecycleTests, BuildRequestTests and the plugin's cache tests (*IntegrationTests left out)"),
]
gradle = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}   # case -> [gradle tool ids], once the pins are in the mirror
tools = [{"id": f"jdk-{n.split('.')[0]}", "kind": "jdk", "path": f"~/.sdkman/candidates/java/{n}"} for n in JAVA]
tools += json.loads(sys.argv[2]) if len(sys.argv) > 2 else []
trees = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}   # case -> the pinned unpacked Gradle its steps are given (CASE_GRADLE), a ~/ path
rows = []
for case, pr, parent, fix, jars, cited in CASES:
    given = f'CASE_MIRROR="$HOME/.cache/in-the-loop/git-mirrors/spring-boot.git" CASE_FIX={fix} CASE_PARENT={parent} '
    if case in trees:
        given += f'CASE_GRADLE="$HOME/{trees[case][2:]}" '
    out = f"{F}/out/{case}/landed-tests"
    step = lambda s, where, **more: {"name": s, "run": f"{given}bash {F}/case_task.sh {case} {s} {where}", **more}
    rows.append({
        "case": case, "source": "spring-boot", "pullRequest": f"https://github.com/spring-projects/spring-boot/pull/{pr}",
        "revisions": {"fix": fix, "parent": parent}, "jdk": "jdk-25",
        "tools": [t["id"] for t in tools if t["kind"] == "jdk"] + gradle.get(case, []),
        "tasks": [{
            "name": "landed-tests", "level": "tests-run", "independent": True, "timeout": 3600,
            "title": f"{case} (spring-boot #{pr}): build {', '.join(jars)} and run the landed test classes, at the fix and at the parent",
            "steps": [step(s, '"$ITL_READINESS_OUT"') for s in ("fix", "parent")],
            "tests": {"reports": ["reports/**/*.xml"], "min": 1},
            "outputs": [{"path": "tests-fix.json"}, {"path": "tests-parent.json"}],
            "resources": {"cpus": 4, "memory": "8G", "duration": "45m"},
            "describes": {"jarProjects": jars, "landedTests": f"every *Test(s) class the merge changed under a project's src/test/, *IntegrationTests left out; the brief cites {cited}",
                          "toolchain": {"java": JAVA}, "wrapper": f"the pinned distribution at {trees[case]} (CASE_GRADLE), which may be a near release of the one the wrapper names: see the setup record" if case in trees else "the Gradle each pin's wrapper names"},
            "consumer": {"stopOnFailure": False,
                         "steps": [step("fix", out, phase="test", promises={"tests": {"min": 1, "reports": [f"{out}/reports/fix/**/*.xml"]}}),
                                   step("parent", out, phase="test"), step("transplant", out, phase="test")],
                         "outputs": [f"{out}/tests-fix.json", f"{out}/tests-parent.json", {"path": f"{out}/tests-transplant.json", "required": False}],
                         "expected": "fix and parent build and run their landed tests with no network on the prepared inputs; the landed tests laid over the parent fail or do not compile"}}]})
req = {
  "schema": "itl-setup-request/v1", "batch": "spring-boot-t01-t10", "created": "2026-11-29T06:30:00+00:00",
  "title": "Setup for the Spring Boot T01-T10 brief: both pins of its ten merged pull requests, built, with their landed tests run at the fix, at the parent, and laid over the parent",
  "askedBy": "the setup agent of llm-dlc/loops/spring-boot-merged-pr-links-t01-t10-brief.md (Claude Opus 5.5), following the /run-setup skill's steps",
  "sources": [{"name": "spring-boot", "mirror": MIRROR, "url": "https://github.com/spring-projects/spring-boot.git"}],
  "keys": f"{CACHE}/keys",
  "pinNetwork": "fetch", "pinResources": {"cpus": 1, "memory": "2G", "duration": "30m"},
  "resolveFrom": ["file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/", "https://repo.maven.apache.org/maven2/",
                  "https://plugins.gradle.org/m2/", "https://repo.spring.io/milestone/", "https://repo.spring.io/snapshot/"],
  "tools": tools,
  "operation": {
    "base": {"path": CACHE, "without": ["artifacts", "build", "dl", "downloads", "gnupg", "gradle-home", "gradle-homes", "keys", "logs", "m2",
                                        "maven-settings.xml", "notes", "releases", "slices", "tmp", "upstream", "worktrees"],
             "why": "The S batch's cache laid with its scripts (the init script that lets a --tests filter match nothing) and its unpacked Gradle distributions alone, which the lock pins. No Gradle cache, Maven repository, worktree or log of that setup: each pin's tree comes from the bare mirror by its commit id, and every dependency through the door, from the S cache's full mirror on this machine first."},
    "door": {"tools": ["gradle"]},
    "view": {"env": "T_BASE"}, "layout": {"maven": "m2"}, "rounds": 6,
    "describes": {"platform": "linux-x86_64", "start": "the pins: empty dependency caches, the S cache's mirror first"}},
  "cases": rows}
json.dump(req, open(f"{F}/request.json", "w"), indent=2); open(f"{F}/request.json", "a").write("\n")
