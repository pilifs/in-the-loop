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

## Progress

- 2026-12-04: request written and expanded. Pin job `20261203-224356-pr-resilience4j-2510-pin-7425c97d` submitted
  (batch `pr-resilience4j-2510-508c5babb80c-pin`). Next: `lock`, then `tasks`.
- 2026-12-04: the pin job passed (its result is recorded on the watcher's line, in `rousrxvkkzlp`). The input lock
  is `pinned`, with 5 entries and no problems: the mirror, both revisions, Gradle 9.4.1 and Temurin 21.0.13+9.
  The two tasks were submitted as batch `pr-resilience4j-2510-508c5babb80c`:
  `pr-2510-landed-tests` (`tests-run`, operation `1d2c9054…`) and `pr-2510-micrometer-configurations` (`builds`,
  operation `e8fb55f9…`). Next: read the receipts, then `record`.
