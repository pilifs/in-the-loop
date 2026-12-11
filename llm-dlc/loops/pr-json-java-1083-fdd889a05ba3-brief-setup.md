# Setup of pr-json-java-1083-fdd889a05ba3

Setup agent: Claude Opus 5.5, 2026-12-11. Request: `verification/setups/pr-json-java-1083-fdd889a05ba3/request.json`, case `pr-1083`.

## What was asked

- stleary/json-java#1083, parent `b55c69e65034e0531f643ae5670d645b15a1f721`, fix `18e8ef6e610108be1558bfbfa148744d00d88f25`, both pinned from the bare mirror on this machine.
- The task template (`landed-tests`, `runtime: true`, JDK 8) on the json-java build profile (Maven 3.10.0), which `expand` turned into two tasks: the plan's `caller-runtime` (route, compile, observation, checker) at `builds`, and `landed-tests` (the landed `JSONPointerTest` at both pins) at `tests-run`.
- Tools: Temurin JDK 1.8.0_512 and Maven 3.10.0, both trees this machine holds. The plan pins JDK 8 (compatible) for all three roles.
- Resolve from the S-batch mirror on this machine first, then Maven Central (the #1078 setup's sources). Routing index: the frozen `llm-dlc/loops/pr-json-java-1083-fdd889a05ba3-brief.routing.json` (decision `build-proof`, so no single routing subject is named).

## What was decided

- J1: build both pins afresh with Maven on JDK 8, and do not reuse the #1078 setup's parent-side archive; the reason is in the record below.
- J2: setup is complete. The plan's `caller-runtime` is ready at `builds` and `landed-tests` at `tests-run` (74 tests offline). Neither receipt has a warning, and no source outside the list was asked. The compiled class digests the brief asks for are left to the domain agent to measure from the receipts' archives.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-json-java-1083-fdd889a05ba3/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1083: landed-tests at `tests-run` (parent `b55c69e65034e0531f643ae5670d645b15a1f721`, fix `18e8ef6e610108be1558bfbfa148744d00d88f25`), https://github.com/stleary/json-java/pull/1083
- pr-1083: caller-runtime at `builds` (parent `b55c69e65034e0531f643ae5670d645b15a1f721`, fix `18e8ef6e610108be1558bfbfa148744d00d88f25`), https://github.com/stleary/json-java/pull/1083
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-json-java-1083-fdd889a05ba3/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-json-java-1083-fdd889a05ba3/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-1083: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7558ce8653db2e386a479b270477927e0c984b2af916dbfe60089004ff2bba64.json` (1 fetch run and 1 offline run(s), 74 test(s) executed). Lock entries: `revision:json-java@18e8ef6e610108be1558bfbfa148744d00d88f25`, `revision:json-java@b55c69e65034e0531f643ae5670d645b15a1f721`, `tool:jdk-1.8.0_512`, `tool:maven-3.10.0`. Job `20261211-111230-pr-json-java-1083-fd-pr-1083-landed-tests-0f56e2e2`: recorded-elsewhere.
- pr-1083: caller-runtime at `builds`, by receipt `verification/readiness/receipts/86c45447e7dd3e6b3ccca479008bf9e4455cdb2a7079cd176c82a4b03459b758.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:json-java@18e8ef6e610108be1558bfbfa148744d00d88f25`, `revision:json-java@b55c69e65034e0531f643ae5670d645b15a1f721`, `tool:jdk-1.8.0_512`, `tool:maven-3.10.0`. Job `20261211-111230-pr-json-java-1083-fd-pr-1083-caller-runti-61cdd5d9`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-1083: Build both pins (parent b55c69e6, fix 18e8ef6e) with the task template on the json-java build profile's Maven 3.10.0, on Temurin JDK 1.8.0_512 (template option jdk 8), with the runtime closure kept (runtime: true) for the public-caller route; the plan's caller-runtime (route, compile, observation, checker) at builds and landed-tests (JSONPointerTest at both pins) at tests-run. Both pins are rebuilt here rather than taking the parent's archive from the #1078 setup's caller-runtime receipt (5899e26373dc, where b55c69e6 was the fix side). By setup agent (Claude Opus 5.5): The profile (jobs/profiles/stleary/json-java.json) names Maven, the project's CI build and the one that publishes the org.json:json bundle the brief names; it is the configuration the #1078 setup reached after the Gradle 6.3 wrapper rejected the template's flag. JDK 8 is the release the plan pins for compile, observation and checker. The template's step builds both sides in one operation with one receipt, so one receipt states both sides' JDK, classpath and archives, as the brief's technical notes ask; a Maven build of this module takes minutes. The domain agent may still compare the parent side's archive by entries with the #1078 fix side's archive, which is the same revision built the same way, and say so if it reuses it. resolveFrom is the #1078 setup's: the S-batch mirror on this machine, then Maven Central.
- J2. pr-1083: Setup is complete. The plan's caller-runtime (route, compile, observation, checker) is ready at builds by receipt 86c45447e7dd, and landed-tests at tests-run by receipt 7558ce8653db (74 tests ran offline across both pins), both on Maven 3.10.0 and Temurin 1.8.0_512. The level builds is enough for caller-runtime, and a runtime closure of 0 entries at each pin is the right one: a public caller of either pin needs the module's jar alone, made into a class path from the receipt with jobs/classpath.py. The Gradle 6.3 wrapper the record lists as unpinned is not used by any task, so it is left unpinned. By setup agent (Claude Opus 5.5): builds is the level the plan names for caller-runtime, and record reports the plan complete with that task ready under its own name. The pom declares only test-scope dependencies, so an empty runtime closure matches the build and is not a lost dependency. Neither receipt carries a warning: everything came from the S-batch mirror on this machine and Maven Central, and no source outside the list was asked. The compiled JSONPointer/JSONObject class digests the brief asks for are not measured here: they are the domain agent's to measure from the receipts' archives. The task jobs' results are staged in the default workspace's runner and come in with its collect.

### What a domain agent may and may not rely on

**May rely on:**

- pr-1083 landed-tests: ready at `tests-run` by receipt `7558ce8653db`: the task ran through with no network on the base and the bundle the receipt names, and 74 test(s) executed.
- pr-1083 landed-tests: at the fix, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 7558ce8653db --module MODULE`), not by hand.
- pr-1083 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1083 landed-tests: at the parent, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 7558ce8653db --module MODULE`), not by hand.
- pr-1083 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1083 caller-runtime: ready at `builds` by receipt `86c45447e7dd`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1083 caller-runtime: at the fix, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 86c45447e7dd --module MODULE`), not by hand.
- pr-1083 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1083 caller-runtime: at the parent, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 86c45447e7dd --module MODULE`), not by hand.
- pr-1083 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1083: Build both pins (parent b55c69e6, fix 18e8ef6e) with the task template on the json-java build profile's Maven 3.10.0, on Temurin JDK 1.8.0_512 (template option jdk 8), with the runtime closure kept (runtime: true) for the public-caller route; the plan's caller-runtime (route, compile, observation, checker) at builds and landed-tests (JSONPointerTest at both pins) at tests-run. Both pins are rebuilt here rather than taking the parent's archive from the #1078 setup's caller-runtime receipt (5899e26373dc, where b55c69e6 was the fix side). (setup agent (Claude Opus 5.5): The profile (jobs/profiles/stleary/json-java.json) names Maven, the project's CI build and the one that publishes the org.json:json bundle the brief names; it is the configuration the #1078 setup reached after the Gradle 6.3 wrapper rejected the template's flag. JDK 8 is the release the plan pins for compile, observation and checker. The template's step builds both sides in one operation with one receipt, so one receipt states both sides' JDK, classpath and archives, as the brief's technical notes ask; a Maven build of this module takes minutes. The domain agent may still compare the parent side's archive by entries with the #1078 fix side's archive, which is the same revision built the same way, and say so if it reuses it. resolveFrom is the #1078 setup's: the S-batch mirror on this machine, then Maven Central.)
- pr-1083: Setup is complete. The plan's caller-runtime (route, compile, observation, checker) is ready at builds by receipt 86c45447e7dd, and landed-tests at tests-run by receipt 7558ce8653db (74 tests ran offline across both pins), both on Maven 3.10.0 and Temurin 1.8.0_512. The level builds is enough for caller-runtime, and a runtime closure of 0 entries at each pin is the right one: a public caller of either pin needs the module's jar alone, made into a class path from the receipt with jobs/classpath.py. The Gradle 6.3 wrapper the record lists as unpinned is not used by any task, so it is left unpinned. (setup agent (Claude Opus 5.5): builds is the level the plan names for caller-runtime, and record reports the plan complete with that task ready under its own name. The pom declares only test-scope dependencies, so an empty runtime closure matches the build and is not a lost dependency. Neither receipt carries a warning: everything came from the S-batch mirror on this machine and Maven Central, and no source outside the list was asked. The compiled JSONPointer/JSONObject class digests the brief asks for are not measured here: they are the domain agent's to measure from the receipts' archives. The task jobs' results are staged in the default workspace's runner and come in with its collect.)

**May not rely on:**

- revision `b55c69e65034e0531f643ae5670d645b15a1f721` of json-java is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `b55c69e65034e0531f643ae5670d645b15a1f721` of json-java: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-6.3-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `18e8ef6e610108be1558bfbfa148744d00d88f25` of json-java is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `18e8ef6e610108be1558bfbfa148744d00d88f25` of json-java: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-6.3-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
