# Setup record of pr-resilience4j-2510-508c5babb80c

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-resilience4j-2510-508c5babb80c/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-2510: landed-tests at `tests-run` (parent `a8a33164256ddb6e4bbc168f5c47ac34a348ee7f`, fix `158b64c235ecec44791923e4155d7e74e1217c30`), https://github.com/resilience4j/resilience4j/pull/2510
- pr-2510: micrometer-configurations at `builds` (parent `a8a33164256ddb6e4bbc168f5c47ac34a348ee7f`, fix `158b64c235ecec44791923e4155d7e74e1217c30`), https://github.com/resilience4j/resilience4j/pull/2510
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/pr-resilience4j-2510-508c5babb80c/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-resilience4j-2510-508c5babb80c/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-2510: micrometer-configurations at `builds`, by receipt `verification/readiness/receipts/e8fb55f917c5e80a8521e0252d07bec34e693fc09c1acb8b8f44b83b34e2ee87.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:resilience4j@158b64c235ecec44791923e4155d7e74e1217c30`, `revision:resilience4j@a8a33164256ddb6e4bbc168f5c47ac34a348ee7f`, `tool:gradle-9.4.1`, `tool:jdk-21.0.13-9-LTS`. Job `20261203-224356-pr-resilience4j-2510-pr-2510-micrometer-c-b9b621b8`: recorded-elsewhere.

### What was withheld, and why

- pr-2510: landed-tests at `tests-run`: not resolved yet

### The judgment calls, and by whom

- J1. pr-2510: The build runs on JDK 21 (template option jdk: 21), not the template's default JDK 25 for a Gradle build that names no daemon JVM or toolchain. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: Both pins compile with sourceCompatibility/targetCompatibility 21 and no toolchain (build.gradle), the project's CI (.github/workflows/gradle-build.yml) sets up JDK 21, and the brief asks for a Java 21 compiler and observation JVM; this machine holds Temurin 21.0.13+9.
- J2. pr-2510: Beside the template's landed-tests task (with the runtime closure of resilience4j-micrometer), a hand-written task micrometer-configurations (level builds; configurations.py and configurations.gradle in this folder) records, per pin, the ordered artifacts of :resilience4j-micrometer's unmodified testRuntimeClasspath and runtimeClasspath, and the closure of io.micrometer:micrometer-registry-prometheus:1.16.0 resolved in a detached configuration of its own, each by coordinate and SHA-256. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: The brief's rows 6-7 (subject-f534c12bd008, ci-build) need the module's two resolved Gradle configurations per pin, unaugmented; the template records only runtimeClasspath. Rows 1-5 need the same Micrometer 1.16.0 Prometheus provider and its resolved dependencies for both callers, and at the parent the module does not declare it at all, so it is resolved apart from the module's configurations rather than taken from the fix's test path. The task looks no class up: locating providers is the domain work's.
- J3. ~~withdrawn, replaced by J4~~ pr-2510: The template case takes parentFailures: allowed. At the parent, the landed-tests step records its own copies of the three changed config tests failing (CircuitBreakerConfigTest.testToString, HedgeConfigTest.configToString and shouldInitializeFromOtherConfig, TimeLimiterConfigTest.configToString: 16 failures in 80 tests) as an observation, instead of failing the task. The fix side must still pass every landed test class. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: Readiness 1d2c90542990 was withheld (consumer stage, undiagnosed) only because the parent step exited 1: offline behind the closed door, the parent built resilience4j-micrometer's JAR and kept its 7-jar runtime closure, and the fix step passed. The failures are all toString assertions in the three tests whose expectations this landing corrects, while the production config classes have identical blobs across the pair (the brief), so the parent's copies were stale upstream, not broken here. None of the brief's rows rests on the parent's config tests passing: rows 1-5 and 7 need the parent's JAR and runtime closure, which the step builds either way.
- J4. pr-2510: The template case skips the three changed config test classes (skipTests: CircuitBreakerConfigTest, HedgeConfigTest, TimeLimiterConfigTest) and no longer takes parentFailures. The fix runs TimerPrometheusTest, the one landed test class a row of the brief rests on; the parent, which holds no TimerPrometheusTest, is then build-only and still builds resilience4j-micrometer's JAR and keeps its runtime closure. The three config tests are not run at either pin. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: With parentFailures: allowed (J3), readiness fedcce64f214 ran both steps through offline behind the closed door (both exited 0) and was still withheld at the level stage (tests-not-as-declared): the task's tests-run check counts every report under reports/**, the parent's 16 expected toString failures included, so allowing the parent's failures cannot make this task ready at tests-run. The three classes only update toString expectations of production config classes whose blobs are identical across the pair; no claim row (1-7) rests on them, and the repository-test subject is a pinned-source scope read, not a run. At the fix they passed in readiness 1d2c90542990's fix step, which is recorded but not relied on here. Replaces J3.

### What a domain agent may and may not rely on

**May rely on:**

- pr-2510 micrometer-configurations: ready at `builds` by receipt `e8fb55f917c5`: the task ran through with no network on the base and the bundle the receipt names.

**May not rely on:**

- pr-2510 landed-tests: no readiness yet (not resolved yet).
- revision `a8a33164256ddb6e4bbc168f5c47ac34a348ee7f` of resilience4j is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `158b64c235ecec44791923e4155d7e74e1217c30` of resilience4j is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
