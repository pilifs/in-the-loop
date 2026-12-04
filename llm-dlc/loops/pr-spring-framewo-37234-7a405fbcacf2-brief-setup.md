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
- Its resolution (`20261204-060137-resolve-01086f631956-…`) made receipt `01086f631956` ready at `tests-run`, with
  no warnings: one fetch run and one offline run, 40 tests executed, the `spring-web` runtime closure (106
  entries) kept at both pins. The job itself is recorded in `132ef67ef665` (change `rklnyxsuvvrz`), on another
  line. J6 judges that receipt enough for Q1–Q5, so no further task is asked. **Setup is complete.**

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-37234: landed-tests at `tests-run` (parent `2d478f7d9b7afa47e625a19a4f27a3b63b6f434f`, fix `85c8bb674cd7dbef46f172da8b7fc048f45f53be`), https://github.com/spring-projects/spring-framework/pull/37234
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-spring-framewo-37234-7a405fbcacf2/input-lock.json` (pinned, 7 entries).

### What is ready, at which level, by which receipt

- pr-37234: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/01086f6319560ab1d4e3c3c663882d1f4c75854f7f1c9e1a84e83dc38898dc49.json` (1 fetch run and 1 offline run(s), 40 test(s) executed). Lock entries: `revision:spring-framework@2d478f7d9b7afa47e625a19a4f27a3b63b6f434f`, `revision:spring-framework@85c8bb674cd7dbef46f172da8b7fc048f45f53be`, `tool:gradle-9.7.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261203-223644-pr-spring-framewo-37-pr-37234-landed-test-69a2ac9b`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-37234: The plan's observation task caller-runtime is served by the template task landed-tests with the spring-web runtime closure (template option runtime: [spring-web]); no separate hand-written caller-runtime task was added. By setup agent (Opus 5.5): The brief asks for each pin's original spring-web JAR, its ordered runtime closure and the JVM identity; run-setup step 1a gives a merged PR's two pins the landed-tests template, whose runtime option keeps exactly those jars and their resolved runtime scope in the receipt, from which python3 jobs/classpath.py write RECEIPT --module spring-web takes the caller's class path. A handoff or domain tool that looks the task up by the plan's name caller-runtime must map it to landed-tests (the #37445 capture recipe is reused through the template, not its hand-written case_task.sh).
- J2. pr-37234: No earlier receipt or fixture is reused; the #37445 caller-runtime receipt 1107e11c covers b29f36d1/ab937eeb, not these pins. By setup agent (Opus 5.5): A receipt is valid only for the revisions it pinned; the brief asks to reuse the capture recipe at the present pins, which the template's runtime option does.
- J3. resolveFrom: this machine's s-full-mirror first, then Maven Central, the Gradle plugin portal, repo.spring.io milestone and snapshot. By setup agent (Opus 5.5): A local mirror needs no permission and comes first; the outside repositories are the ones the Spring build profile and earlier Spring setups used, all on the runner's allowed list, so nothing waits on a person for a source.
- J4. pr-37234: The observation JDK is this machine's Temurin 25.0.5+8-LTS (jdk-25.0.5-8-LTS), the JDK the template chose for the build's Java 25 toolchain. By setup agent (Opus 5.5): The plan selects JDK feature 25 for both observations and the brief leaves the exact build to setup; the machine holds 25.0.5, so no JDK is fetched; the pin job records its identity.
- J5. The request's shared operation lays the task over /usr/share/base-files with empty dependency caches (view PR37234_VIEW), as the Spring #37445 setup (java-pr-project-depth) did: no earlier campaign's cache is laid in; each pin comes from the bare mirror by id, every dependency through the template's Gradle door from resolveFrom, Gradle 9.7.1 as a pinned input. No rounds limit, Gradle home or verification setting is set by hand. By setup agent (Claude Opus 5.5): setup.py tasks needs a base; an empty one keeps the receipt's inputs to what the door fetched and verified, so the runtime closure the caller observation reads is exactly the build's resolution at each pin.
- J6. pr-37234: Receipt 01086f631956 (landed-tests at tests-run, ready, no warnings, 40 tests executed offline) is enough setup for claims Q1-Q5: no further task is asked. The caller observation takes each pin's spring-web jar and ordered runtime closure from this receipt (python3 jobs/classpath.py write 01086f631956 --module spring-web) and runs on the locked Temurin 25.0.5+8-LTS (jdk-25.0.5-8-LTS). By setup agent (Claude Opus 5.5): Q1-Q5 drive JdkClientHttpRequestFactory in one JVM with an in-process HttpClient double and no network, so they need only the original spring-web jar built at each pin, its resolved runtime closure (106 entries at each pin, with the sibling spring-core and spring-beans jars) and a JDK 25 identity; the receipt keeps the first two per pin from an offline run that passed, the job's builds are bound to the proved build by their bytes, and the lock pins the third. The spring jars are 7.0.10-SNAPSHOT builds of the pinned sources, not published releases; the landed JdkClientHttpRequestFactoryTests ran at both pins but are only the upstream oracle, not evidence for the timing claims.

### What a domain agent may and may not rely on

**May rely on:**

- pr-37234 landed-tests: ready at `tests-run` by receipt `01086f631956`: the task ran through with no network on the base and the bundle the receipt names, and 40 test(s) executed.
- pr-37234 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- pr-37234 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.0.10-SNAPSHOT.jar, spring-beans-7.0.10-SNAPSHOT.jar, spring-context-7.0.10-SNAPSHOT.jar, spring-core-7.0.10-SNAPSHOT.jar, spring-expression-7.0.10-SNAPSHOT.jar, spring-oxm-7.0.10-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 01086f631956 --module MODULE`), not by hand.
- pr-37234 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-37234 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-37234 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- pr-37234 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.0.10-SNAPSHOT.jar, spring-beans-7.0.10-SNAPSHOT.jar, spring-context-7.0.10-SNAPSHOT.jar, spring-core-7.0.10-SNAPSHOT.jar, spring-expression-7.0.10-SNAPSHOT.jar, spring-oxm-7.0.10-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 01086f631956 --module MODULE`), not by hand.
- pr-37234 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-37234 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- pr-37234: The plan's observation task caller-runtime is served by the template task landed-tests with the spring-web runtime closure (template option runtime: [spring-web]); no separate hand-written caller-runtime task was added. (setup agent (Opus 5.5): The brief asks for each pin's original spring-web JAR, its ordered runtime closure and the JVM identity; run-setup step 1a gives a merged PR's two pins the landed-tests template, whose runtime option keeps exactly those jars and their resolved runtime scope in the receipt, from which python3 jobs/classpath.py write RECEIPT --module spring-web takes the caller's class path. A handoff or domain tool that looks the task up by the plan's name caller-runtime must map it to landed-tests (the #37445 capture recipe is reused through the template, not its hand-written case_task.sh).)
- pr-37234: No earlier receipt or fixture is reused; the #37445 caller-runtime receipt 1107e11c covers b29f36d1/ab937eeb, not these pins. (setup agent (Opus 5.5): A receipt is valid only for the revisions it pinned; the brief asks to reuse the capture recipe at the present pins, which the template's runtime option does.)
- resolveFrom: this machine's s-full-mirror first, then Maven Central, the Gradle plugin portal, repo.spring.io milestone and snapshot. (setup agent (Opus 5.5): A local mirror needs no permission and comes first; the outside repositories are the ones the Spring build profile and earlier Spring setups used, all on the runner's allowed list, so nothing waits on a person for a source.)
- pr-37234: The observation JDK is this machine's Temurin 25.0.5+8-LTS (jdk-25.0.5-8-LTS), the JDK the template chose for the build's Java 25 toolchain. (setup agent (Opus 5.5): The plan selects JDK feature 25 for both observations and the brief leaves the exact build to setup; the machine holds 25.0.5, so no JDK is fetched; the pin job records its identity.)
- The request's shared operation lays the task over /usr/share/base-files with empty dependency caches (view PR37234_VIEW), as the Spring #37445 setup (java-pr-project-depth) did: no earlier campaign's cache is laid in; each pin comes from the bare mirror by id, every dependency through the template's Gradle door from resolveFrom, Gradle 9.7.1 as a pinned input. No rounds limit, Gradle home or verification setting is set by hand. (setup agent (Claude Opus 5.5): setup.py tasks needs a base; an empty one keeps the receipt's inputs to what the door fetched and verified, so the runtime closure the caller observation reads is exactly the build's resolution at each pin.)
- pr-37234: Receipt 01086f631956 (landed-tests at tests-run, ready, no warnings, 40 tests executed offline) is enough setup for claims Q1-Q5: no further task is asked. The caller observation takes each pin's spring-web jar and ordered runtime closure from this receipt (python3 jobs/classpath.py write 01086f631956 --module spring-web) and runs on the locked Temurin 25.0.5+8-LTS (jdk-25.0.5-8-LTS). (setup agent (Claude Opus 5.5): Q1-Q5 drive JdkClientHttpRequestFactory in one JVM with an in-process HttpClient double and no network, so they need only the original spring-web jar built at each pin, its resolved runtime closure (106 entries at each pin, with the sibling spring-core and spring-beans jars) and a JDK 25 identity; the receipt keeps the first two per pin from an offline run that passed, the job's builds are bound to the proved build by their bytes, and the lock pins the third. The spring jars are 7.0.10-SNAPSHOT builds of the pinned sources, not published releases; the landed JdkClientHttpRequestFactoryTests ran at both pins but are only the upstream oracle, not evidence for the timing claims.)

**May not rely on:**

- revision `2d478f7d9b7afa47e625a19a4f27a3b63b6f434f` of spring-framework is pinned by its id alone: its signature is missing.
- revision `85c8bb674cd7dbef46f172da8b7fc048f45f53be` of spring-framework is pinned by its id alone: its signature is missing.
