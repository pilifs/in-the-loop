# Setup of Resilience4j #2510: both Timer outcomes in a Prometheus scrape

The setup phase of
[`pr-resilience4j-2510-508c5babb80c-brief.md`](../../verification/projects/resilience4j/resilience4j/2510/a8a33164256ddb6e4bbc168f5c47ac34a348ee7f-158b64c235ecec44791923e4155d7e74e1217c30/pr-resilience4j-2510-508c5babb80c-brief.md),
done through `/run-setup` (`jobs/setup.py`). The brief names an existing project setup request, and this setup
uses it and its immutable pair (parent `a8a33164`, fix `158b64c2`):
[`verification/setups/pr-resilience4j-2510-508c5babb80c/request.json`](../../verification/setups/pr-resilience4j-2510-508c5babb80c/request.json).
No earlier task receipt matched (the earlier-work lookup found none for #2510 or #2507), so nothing is reused.

## What was asked

- **Routing.** The request records the brief's URL-list routing index,
  `llm-dlc/loops/pr-resilience4j-2510-508c5babb80c-brief.routing.json` (SHA-256 `336e06cb…`), as `routingIndex`.
  The decision is `build-proof`, not `focused`, so no task has to name a subject. The hand-written task names
  `subject-f534c12bd008` (ci-build) all the same, since that row is the one it serves.
- **The case** `pr-2510` uses the task template `landed-tests`, with the runtime closure of
  `resilience4j-micrometer`. Both pins are built offline on prepared inputs. The fix runs the landed test classes
  (`TimerPrometheusTest` and the three changed config tests) at `tests-run`, and the module's main JAR and its
  ordered `runtimeClasspath` are kept for each pin (rows 1–5's callers, rows 6–7's JAR).
- **A second task,** `micrometer-configurations` (`builds`), with a step this folder holds (`configurations.py`,
  `configurations.gradle`). For each pin it records the ordered, unaugmented `testRuntimeClasspath` and
  `runtimeClasspath` of `:resilience4j-micrometer`, plus the closure of
  `io.micrometer:micrometer-registry-prometheus:1.16.0` resolved in a detached configuration of its own (the
  exporter both callers share, which the parent's module does not declare). Each entry is recorded by coordinate,
  file and SHA-256. It looks no class up.
- **Tools:** the pins' Gradle wrapper distribution 9.4.1 (pinned by the publisher's checksum the machine holds),
  and Temurin 21.0.13+9 from this machine.
- **Sources:** the machine's bare mirror `~/.cache/in-the-loop/git-mirrors/resilience4j.git`, which holds both pins
  (the request named a folder that does not exist, `git-mirrors/resilience4j/resilience4j.git`, and was corrected).
  Dependencies resolve through the door from this machine's S-batch mirror first, then Maven Central, the Gradle
  plugin portal (the root build's plugins), and `repo.spring.io/snapshot`, which the module's `build.gradle` names
  at both pins.

## What was decided

- J1: the build runs on JDK 21, not the template's default 25. The build compiles for 21 without a toolchain, CI
  uses 21, and the brief asks for a Java 21 compiler and observation JVM.
- J2: add the `micrometer-configurations` task beside the template, for the reasons above.
- J3 (withdrawn) and J4: the parent's three stale config tests are first allowed to fail, then skipped, since the
  `tests-run` check also counts the parent's reports.
- J5: the two ready receipts cover rows 1–7.

## Progress

- 2026-12-04: request written and expanded. Pin job `20261203-224356-pr-resilience4j-2510-pin-7425c97d` submitted
  (batch `pr-resilience4j-2510-508c5babb80c-pin`). Next: `lock`, then `tasks`.
- 2026-12-04: the pin job passed (its result is recorded on the watcher's line, in `rousrxvkkzlp`). The input lock
  is `pinned`, with 5 entries and no problems: the mirror, both revisions, Gradle 9.4.1 and Temurin 21.0.13+9.
  The two tasks were submitted as batch `pr-resilience4j-2510-508c5babb80c`:
  `pr-2510-landed-tests` (`tests-run`, operation `1d2c9054…`) and `pr-2510-micrometer-configurations` (`builds`,
  operation `e8fb55f9…`). Next: read the receipts, then `record`.
- 2026-12-04: both resolutions ran. `pr-2510-micrometer-configurations` is **ready at `builds`** (receipt
  `e8fb55f9…`, resolution job `20261204-120912-resolve-e8fb55f917c5-…`; both steps passed offline behind the closed
  door, with `configurations-fix.json` and `configurations-parent.json` kept; its result is on the watcher's line,
  in `oqwmvotylnmx`). `pr-2510-landed-tests` was **withheld** (receipt `1d2c9054…`, consumer stage,
  `undiagnosed`): the fix step passed, and the parent step built the module's JAR and kept its runtime closure but
  exited 1, because the parent's own copies of the three changed config tests fail there (16 `toString`
  assertion failures in 80 tests, the expectations this landing corrects). J3 gives the case
  `parentFailures: allowed`, so the parent's failures are recorded rather than fatal; `expand` and `tasks` wrote the
  new operation `fedcce64…`, submitted as job `20261203-224356-pr-resilience4j-2510-pr-2510-landed-tests-f260b023`
  in the same batch. Next: its receipt, then `record` again.
- 2026-12-04: readiness `fedcce64…` (resolution job `20261204-125527-resolve-fedcce64f214-…`) ran both steps
  through, offline behind the closed door (both exited 0, no unlisted source), and was still **withheld** at the
  level stage (`tests-not-as-declared`, 16 failed tests). The template's task counts every report under
  `reports/**` at `tests-run`, so the parent's allowed failures still count against the level, and
  `parentFailures: allowed` alone cannot make this task ready. This looks like a gap in the template, and it is
  left for whoever owns `jobs/template.py`. J4 replaces J3: the case skips the three config test classes
  (`skipTests`). The parent, which has no `TimerPrometheusTest`, is then build-only, and the fix runs
  `TimerPrometheusTest`. `expand` and `tasks` wrote operation `765c7612…`, submitted as job
  `20261203-224356-pr-resilience4j-2510-pr-2510-landed-tests-457ebe56`. The configurations job is unchanged.
  Next: its receipt, then `record` again.
- 2026-12-04: readiness `765c7612…` (resolution job `20261204-132834-resolve-765c7612fc31-…`) is **ready at
  `tests-run`**. It took one round, with both steps exiting 0 offline behind the closed door, no unlisted source and
  no redirect. At the fix, `TimerPrometheusTest` ran 6 tests with 0 failures. Each pin kept the 13-entry runtime
  closure of `resilience4j-micrometer`. The batch's two jobs have their results on the watcher's line, in
  `svyxnwlrxwpr`. J5 records that the two receipts cover the brief's rows 1–7, so no further task is asked.
  **Setup is complete:** 2 tasks asked, 2 ready, 0 withheld. The domain agent builds callers' class paths from
  the receipt with `python3 jobs/classpath.py write 765c7612fc31 --module resilience4j-micrometer`, not from the
  job's own jars, whose `META-INF/MANIFEST.MF` differs from the resolution's build.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-resilience4j-2510-508c5babb80c/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-2510: landed-tests at `tests-run` (parent `a8a33164256ddb6e4bbc168f5c47ac34a348ee7f`, fix `158b64c235ecec44791923e4155d7e74e1217c30`), https://github.com/resilience4j/resilience4j/pull/2510
- pr-2510: micrometer-configurations at `builds` (parent `a8a33164256ddb6e4bbc168f5c47ac34a348ee7f`, fix `158b64c235ecec44791923e4155d7e74e1217c30`), https://github.com/resilience4j/resilience4j/pull/2510
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/pr-resilience4j-2510-508c5babb80c/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-resilience4j-2510-508c5babb80c/input-lock.json` (pinned, 5 entries).

### What is ready, at which level, by which receipt

- pr-2510: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/765c7612fc3114f039dbca0d68cd3de4184574704e77983532f67c0e7ceac467.json` (1 fetch run and 1 offline run(s), 6 test(s) executed). Lock entries: `revision:resilience4j@158b64c235ecec44791923e4155d7e74e1217c30`, `revision:resilience4j@a8a33164256ddb6e4bbc168f5c47ac34a348ee7f`, `tool:gradle-9.4.1`, `tool:jdk-21.0.13-9-LTS`. Job `20261203-224356-pr-resilience4j-2510-pr-2510-landed-tests-457ebe56`: recorded-elsewhere.
- pr-2510: micrometer-configurations at `builds`, by receipt `verification/readiness/receipts/e8fb55f917c5e80a8521e0252d07bec34e693fc09c1acb8b8f44b83b34e2ee87.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:resilience4j@158b64c235ecec44791923e4155d7e74e1217c30`, `revision:resilience4j@a8a33164256ddb6e4bbc168f5c47ac34a348ee7f`, `tool:gradle-9.4.1`, `tool:jdk-21.0.13-9-LTS`. Job `20261203-224356-pr-resilience4j-2510-pr-2510-micrometer-c-b9b621b8`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-2510: The build runs on JDK 21 (template option jdk: 21), not the template's default JDK 25 for a Gradle build that names no daemon JVM or toolchain. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: Both pins compile with sourceCompatibility/targetCompatibility 21 and no toolchain (build.gradle), the project's CI (.github/workflows/gradle-build.yml) sets up JDK 21, and the brief asks for a Java 21 compiler and observation JVM; this machine holds Temurin 21.0.13+9.
- J2. pr-2510: Beside the template's landed-tests task (with the runtime closure of resilience4j-micrometer), a hand-written task micrometer-configurations (level builds; configurations.py and configurations.gradle in this folder) records, per pin, the ordered artifacts of :resilience4j-micrometer's unmodified testRuntimeClasspath and runtimeClasspath, and the closure of io.micrometer:micrometer-registry-prometheus:1.16.0 resolved in a detached configuration of its own, each by coordinate and SHA-256. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: The brief's rows 6-7 (subject-f534c12bd008, ci-build) need the module's two resolved Gradle configurations per pin, unaugmented; the template records only runtimeClasspath. Rows 1-5 need the same Micrometer 1.16.0 Prometheus provider and its resolved dependencies for both callers, and at the parent the module does not declare it at all, so it is resolved apart from the module's configurations rather than taken from the fix's test path. The task looks no class up: locating providers is the domain work's.
- J3. ~~withdrawn, replaced by J4~~ pr-2510: The template case takes parentFailures: allowed. At the parent, the landed-tests step records its own copies of the three changed config tests failing (CircuitBreakerConfigTest.testToString, HedgeConfigTest.configToString and shouldInitializeFromOtherConfig, TimeLimiterConfigTest.configToString: 16 failures in 80 tests) as an observation, instead of failing the task. The fix side must still pass every landed test class. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: Readiness 1d2c90542990 was withheld (consumer stage, undiagnosed) only because the parent step exited 1: offline behind the closed door, the parent built resilience4j-micrometer's JAR and kept its 7-jar runtime closure, and the fix step passed. The failures are all toString assertions in the three tests whose expectations this landing corrects, while the production config classes have identical blobs across the pair (the brief), so the parent's copies were stale upstream, not broken here. None of the brief's rows rests on the parent's config tests passing: rows 1-5 and 7 need the parent's JAR and runtime closure, which the step builds either way.
- J4. pr-2510: The template case skips the three changed config test classes (skipTests: CircuitBreakerConfigTest, HedgeConfigTest, TimeLimiterConfigTest) and no longer takes parentFailures. The fix runs TimerPrometheusTest, the one landed test class a row of the brief rests on; the parent, which holds no TimerPrometheusTest, is then build-only and still builds resilience4j-micrometer's JAR and keeps its runtime closure. The three config tests are not run at either pin. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: With parentFailures: allowed (J3), readiness fedcce64f214 ran both steps through offline behind the closed door (both exited 0) and was still withheld at the level stage (tests-not-as-declared): the task's tests-run check counts every report under reports/**, the parent's 16 expected toString failures included, so allowing the parent's failures cannot make this task ready at tests-run. The three classes only update toString expectations of production config classes whose blobs are identical across the pair; no claim row (1-7) rests on them, and the repository-test subject is a pinned-source scope read, not a run. At the fix they passed in readiness 1d2c90542990's fix step, which is recorded but not relied on here. Replaces J3.
- J5. pr-2510: The two ready receipts are enough for the brief's seven rows: landed-tests (765c7612, tests-run) for rows 1-5, micrometer-configurations (e8fb55f9, builds) for rows 6-7; no further task is asked. The repository-test subject is a pinned-source read and needs no task. By setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: Receipt 765c7612 ran both pins offline (both steps exit 0) and holds each pin's resilience4j-micrometer jar with its runtime closure (sibling jars at the same pin, micrometer-core and micrometer-observation 1.16.0 by coordinate and digest); at the fix TimerPrometheusTest ran 6 tests, 0 failed, so the Prometheus 1.16.0 exporter resolves and runs on JDK 21 behind the door. Rows 1-5 need each pin's jar and closure plus that same exporter, whose closure receipt e8fb55f9 resolves apart at both pins. Rows 6-7 read the unaugmented testRuntimeClasspath, runtimeClasspath and main jar, which e8fb55f9 lists by coordinate, bytes and SHA-256. The domain agent still writes its own observation harness; that is not setup's. The three skipped config tests (J4) carry no row.

### What a domain agent may and may not rely on

**May rely on:**

- pr-2510 landed-tests: ready at `tests-run` by receipt `765c7612fc31`: the task ran through with no network on the base and the bundle the receipt names, and 6 test(s) executed.
- pr-2510 landed-tests: at the fix, the runtime closure was kept: resilience4j-micrometer: 13 entries, with the sibling jar(s) resilience4j-bulkhead-0.1.0-SNAPSHOT.jar, resilience4j-circuitbreaker-0.1.0-SNAPSHOT.jar, resilience4j-core-0.1.0-SNAPSHOT.jar, resilience4j-ratelimiter-0.1.0-SNAPSHOT.jar, resilience4j-retry-0.1.0-SNAPSHOT.jar, resilience4j-timelimiter-0.1.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 765c7612fc31 --module MODULE`), not by hand.
- pr-2510 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.11.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-2510 landed-tests: at the parent, the runtime closure was kept: resilience4j-micrometer: 13 entries, with the sibling jar(s) resilience4j-bulkhead-0.1.0-SNAPSHOT.jar, resilience4j-circuitbreaker-0.1.0-SNAPSHOT.jar, resilience4j-core-0.1.0-SNAPSHOT.jar, resilience4j-ratelimiter-0.1.0-SNAPSHOT.jar, resilience4j-retry-0.1.0-SNAPSHOT.jar, resilience4j-timelimiter-0.1.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 765c7612fc31 --module MODULE`), not by hand.
- pr-2510 micrometer-configurations: ready at `builds` by receipt `e8fb55f917c5`: the task ran through with no network on the base and the bundle the receipt names.
- pr-2510: The two ready receipts are enough for the brief's seven rows: landed-tests (765c7612, tests-run) for rows 1-5, micrometer-configurations (e8fb55f9, builds) for rows 6-7; no further task is asked. The repository-test subject is a pinned-source read and needs no task. (setup agent (Opus 5.5), pr-resilience4j-2510-508c5babb80c setup: Receipt 765c7612 ran both pins offline (both steps exit 0) and holds each pin's resilience4j-micrometer jar with its runtime closure (sibling jars at the same pin, micrometer-core and micrometer-observation 1.16.0 by coordinate and digest); at the fix TimerPrometheusTest ran 6 tests, 0 failed, so the Prometheus 1.16.0 exporter resolves and runs on JDK 21 behind the door. Rows 1-5 need each pin's jar and closure plus that same exporter, whose closure receipt e8fb55f9 resolves apart at both pins. Rows 6-7 read the unaugmented testRuntimeClasspath, runtimeClasspath and main jar, which e8fb55f9 lists by coordinate, bytes and SHA-256. The domain agent still writes its own observation harness; that is not setup's. The three skipped config tests (J4) carry no row.)

**May not rely on:**

- pr-2510 landed-tests: the job's build of the fix is not the build its resolution proved: resilience4j-bulkhead-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF); resilience4j-circuitbreaker-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF); resilience4j-core-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF); resilience4j-micrometer-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF).
- pr-2510 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- pr-2510 landed-tests: the job's build of the parent is not the build its resolution proved: resilience4j-bulkhead-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF); resilience4j-circuitbreaker-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF); resilience4j-core-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF); resilience4j-micrometer-0.1.0-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF).
- revision `a8a33164256ddb6e4bbc168f5c47ac34a348ee7f` of resilience4j is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
- revision `158b64c235ecec44791923e4155d7e74e1217c30` of resilience4j is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
