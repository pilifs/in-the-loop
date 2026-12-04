# Setup: pr-spring-framewo-37234-7a405fbcacf2-brief

Setup phase for [the brief](pr-spring-framewo-37234-7a405fbcacf2-brief.md) (Spring Framework #37234, zero read
timeout in `JdkClientHttpRequestFactory`), through `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/request.json`,
with its immutable pair (parent `2d478f7d9b7afa47e625a19a4f27a3b63b6f434f`, fix
`85c8bb674cd7dbef46f172da8b7fc048f45f53be`) and an empty task list. That request was kept and completed:

- the case `pr-37234` takes the task template (`landed-tests`) with `"runtime": ["spring-web"]`, so the task builds
  both pins, runs the landed test class `JdkClientHttpRequestFactoryTests` (level `tests-run`) and keeps the
  `spring-web` JAR with its ordered runtime closure at each pin: the original-JVM observation (`caller-runtime` in the
  plan) needs exactly that, and the JDK 25 the plan selects;
- `routingIndex` names the generation's routing index (`llm-dlc/loops/pr-spring-framewo-37234-7a405fbcacf2-brief.routing.json`)
  by its SHA-256; its decision is `build-proof`, so no `routingSubject` is needed;
- `resolveFrom`: this machine's S-batch mirror first, then Maven Central, the Gradle plugin portal and repo.spring.io
  (milestone, snapshot), as the Spring build profile and earlier Spring setups did. All are on the runner's list.

No earlier receipt matches these pins (the #37445 receipt covers other revisions), so nothing was reused.

## Progress

- Pin job submitted (batch `pr-spring-framewo-37234-7a405fbcacf2-pin`); `expand` runs again once the pin job has
  brought both pins into the mirror (the request's mirror path does not exist yet on this machine, and the older
  shallow `spring-framework.git` mirror lacks the parent).
- The first pin job ran (its result is recorded in `qlmmsxqq`, on another line). `expand` then read both pins:
  Gradle 9.7.1 from the wrapper, toolchains 17, 21 and 25 (this machine's Temurin 17.0.21, 21.0.13 and 25.0.5,
  the last the case's JDK, matching the plan's feature 25), no profile settings, runtime closure of `spring-web`.
  The request's tools changed, so a second pin job was submitted (`…-pin-44ad3620`, superseding `…-pin-5a3fcba6`).
- The second pin job (`…-pin-44ad3620`) passed (its result is recorded in `c5036808fa11`, on another line).
  `setup.py lock` composed the input lock from it: 7 entries, no problems. Neither revision is signed, so each is
  pinned by its commit id alone (with its tree id); Gradle 9.7.1 is pinned by the publisher's checksum, each JDK
  by its tree digest.
- `setup.py tasks` first refused for want of an operation base; the request now shares the operation the Spring
  #37445 setup used (empty base, empty dependency caches, J5). It wrote one operation, `landed-tests` at
  `tests-run` (`01086f63…`), and its job `…-pr-37234-landed-test-69a2ac9b` was submitted (batch
  `pr-spring-framewo-37234-7a405fbcacf2`). The level judgment for Q1–Q5 waits for its receipt.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-37234: landed-tests at `tests-run` (parent `2d478f7d9b7afa47e625a19a4f27a3b63b6f434f`, fix `85c8bb674cd7dbef46f172da8b7fc048f45f53be`), https://github.com/spring-projects/spring-framework/pull/37234
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/input-lock.json` (pinned, 7 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- pr-37234: landed-tests at `tests-run`: not resolved yet

### The judgment calls, and by whom

- J1. pr-37234: The plan's observation task caller-runtime is served by the template task landed-tests with the spring-web runtime closure (template option runtime: [spring-web]); no separate hand-written caller-runtime task was added. By setup agent (Opus 5.5): The brief asks for each pin's original spring-web JAR, its ordered runtime closure and the JVM identity; run-setup step 1a gives a merged PR's two pins the landed-tests template, whose runtime option keeps exactly those jars and their resolved runtime scope in the receipt, from which python3 jobs/classpath.py write RECEIPT --module spring-web takes the caller's class path. A handoff or domain tool that looks the task up by the plan's name caller-runtime must map it to landed-tests (the #37445 capture recipe is reused through the template, not its hand-written case_task.sh).
- J2. pr-37234: No earlier receipt or fixture is reused; the #37445 caller-runtime receipt 1107e11c covers b29f36d1/ab937eeb, not these pins. By setup agent (Opus 5.5): A receipt is valid only for the revisions it pinned; the brief asks to reuse the capture recipe at the present pins, which the template's runtime option does.
- J3. resolveFrom: this machine's s-full-mirror first, then Maven Central, the Gradle plugin portal, repo.spring.io milestone and snapshot. By setup agent (Opus 5.5): A local mirror needs no permission and comes first; the outside repositories are the ones the Spring build profile and earlier Spring setups used, all on the runner's allowed list, so nothing waits on a person for a source.
- J4. pr-37234: The observation JDK is this machine's Temurin 25.0.5+8-LTS (jdk-25.0.5-8-LTS), the JDK the template chose for the build's Java 25 toolchain. By setup agent (Opus 5.5): The plan selects JDK feature 25 for both observations and the brief leaves the exact build to setup; the machine holds 25.0.5, so no JDK is fetched; the pin job records its identity.
- J5. The request's shared operation lays the task over /usr/share/base-files with empty dependency caches (view PR37234_VIEW), as the Spring #37445 setup (java-pr-project-depth) did: no earlier campaign's cache is laid in; each pin comes from the bare mirror by id, every dependency through the template's Gradle door from resolveFrom, Gradle 9.7.1 as a pinned input. No rounds limit, Gradle home or verification setting is set by hand. By setup agent (Claude Opus 5.5): setup.py tasks needs a base; an empty one keeps the receipt's inputs to what the door fetched and verified, so the runtime closure the caller observation reads is exactly the build's resolution at each pin.

### What a domain agent may and may not rely on

**May rely on:**

- pr-37234: The plan's observation task caller-runtime is served by the template task landed-tests with the spring-web runtime closure (template option runtime: [spring-web]); no separate hand-written caller-runtime task was added. (setup agent (Opus 5.5): The brief asks for each pin's original spring-web JAR, its ordered runtime closure and the JVM identity; run-setup step 1a gives a merged PR's two pins the landed-tests template, whose runtime option keeps exactly those jars and their resolved runtime scope in the receipt, from which python3 jobs/classpath.py write RECEIPT --module spring-web takes the caller's class path. A handoff or domain tool that looks the task up by the plan's name caller-runtime must map it to landed-tests (the #37445 capture recipe is reused through the template, not its hand-written case_task.sh).)
- pr-37234: No earlier receipt or fixture is reused; the #37445 caller-runtime receipt 1107e11c covers b29f36d1/ab937eeb, not these pins. (setup agent (Opus 5.5): A receipt is valid only for the revisions it pinned; the brief asks to reuse the capture recipe at the present pins, which the template's runtime option does.)
- resolveFrom: this machine's s-full-mirror first, then Maven Central, the Gradle plugin portal, repo.spring.io milestone and snapshot. (setup agent (Opus 5.5): A local mirror needs no permission and comes first; the outside repositories are the ones the Spring build profile and earlier Spring setups used, all on the runner's allowed list, so nothing waits on a person for a source.)
- pr-37234: The observation JDK is this machine's Temurin 25.0.5+8-LTS (jdk-25.0.5-8-LTS), the JDK the template chose for the build's Java 25 toolchain. (setup agent (Opus 5.5): The plan selects JDK feature 25 for both observations and the brief leaves the exact build to setup; the machine holds 25.0.5, so no JDK is fetched; the pin job records its identity.)
- The request's shared operation lays the task over /usr/share/base-files with empty dependency caches (view PR37234_VIEW), as the Spring #37445 setup (java-pr-project-depth) did: no earlier campaign's cache is laid in; each pin comes from the bare mirror by id, every dependency through the template's Gradle door from resolveFrom, Gradle 9.7.1 as a pinned input. No rounds limit, Gradle home or verification setting is set by hand. (setup agent (Claude Opus 5.5): setup.py tasks needs a base; an empty one keeps the receipt's inputs to what the door fetched and verified, so the runtime closure the caller observation reads is exactly the build's resolution at each pin.)

**May not rely on:**

- pr-37234 landed-tests: no readiness yet (not resolved yet).
- revision `2d478f7d9b7afa47e625a19a4f27a3b63b6f434f` of spring-framework is pinned by its id alone: its signature is missing.
- revision `85c8bb674cd7dbef46f172da8b7fc048f45f53be` of spring-framework is pinned by its id alone: its signature is missing.
