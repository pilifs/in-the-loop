# Setup record of pr-spring-framewo-37234-7a405fbcacf2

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
