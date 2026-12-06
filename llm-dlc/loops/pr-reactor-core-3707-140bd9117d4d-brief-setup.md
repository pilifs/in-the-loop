# Setup of pr-reactor-core-3707-140bd9117d4d-brief

Brief: `verification/projects/reactor/reactor-core/3707/18a2b1518557f3307d6020764b3d6c3a047c8855-b4a31a5791fecf39281b9b3f7ec75b0737a4073a/assessments/frozen-atomic-transfer-1/pr-reactor-core-3707-140bd9117d4d-brief.md`.
Request: `verification/setups/pr-reactor-core-3707-140bd9117d4d/request.json` (the one the brief names), case `pr-3707`.

## What was asked

One case, reactor/reactor-core#3707, at the parent `18a2b151` and the landing `b4a31a57` (branch 3.4.x), from
this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/reactor-core.git` (the request first named a mirror
path that does not exist; corrected). The routing index `llm-dlc/loops/pr-reactor-core-3707-140bd9117d4d-brief.routing.json`
is recorded with its SHA-256; its decision is `build-proof` (not focused), so no task names a routing subject.

The case uses the task template (`landed-tests`), with:

- `runtime: [reactor-core]`, so that each pin's reactor-core jar and its ordered runtime scope
  (reactive-streams 1.0.4 among it) are kept in the receipt for the public caller;
- `jdk: 8` for Gradle 8.6 (the 3.4.x build names no toolchain; its CI builds on 8), and `jdkExact 21: 21.0.13+9`,
  the exact Temurin the plan's observation and checker roles ask for, which this machine holds;
- `tests: [reactor-core:reactor.core.publisher.FluxReplayTest]`, since the landing changed no `src/test` class and
  the brief's R3 control cites that class's cancel test.

`expand` wrote two tasks: `landed-tests` at `tests-run`, and the plan's own `caller-runtime` (roles route,
observation, checker) at `builds`, on the same spec.

Resolution goes through a Gradle door: the S-batch Maven mirror on this machine first, then Maven Central, the
Gradle plugin portal and repo.spring.io milestone and snapshot.

## What was decided

Judgment calls J1–J5 in `verification/setups/pr-reactor-core-3707-140bd9117d4d/judgments.json`: the JDK Gradle runs
on, the exact observation JDK, the test class and runtime closure, the sources, and that nothing earlier is reused.

## Progress

- Pin job submitted: batch `pr-reactor-core-3707-140bd9117d4d-pin`.
- Pin job `20261206-041255-pr-reactor-core-3707-pin-d8312cca` passed. The input lock is `pinned` with 8 entries
  and no problems. The landing `b4a31a57` carries an OpenPGP signature by key `B5690EEEBB952194`, which is not
  among the batch's keys, so it was not checked. The parent has no signature. Both revisions are therefore pinned
  by their commit ids alone.
- Readiness jobs submitted: batch `pr-reactor-core-3707-140bd9117d4d`, rows `pr-3707-landed-tests` (`tests-run`)
  and `pr-3707-caller-runtime` (`builds`).
- Both resolutions and both jobs passed (results in commit `bb2cc0a5e75e`, change `lzypyvyuvwzt`, not yet merged into
  this line; `setup.py record` reads them there). `landed-tests` is ready at `tests-run` by receipt `7db7251cca12`
  (FluxReplayTest, 110 tests executed offline at both pins); `caller-runtime` is ready at `builds` by receipt
  `6c252c2eee5d`, with each side's reactor-core jar, its runtime closure (reactive-streams 1.0.4) and inventories.
  Neither receipt warns of a source outside the request. The jobs' rebuilt jars differ from the proved ones only in
  `META-INF/MANIFEST.MF` (bnd stamps a build time); judgment J6 records that the receipts suffice and that the
  domain agent takes the jars from the receipt.
- Setup is complete: `record` exits 0 with the plan's `caller-runtime` ready under its own name.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-reactor-core-3707-140bd9117d4d/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-3707: landed-tests at `tests-run` (parent `18a2b1518557f3307d6020764b3d6c3a047c8855`, fix `b4a31a5791fecf39281b9b3f7ec75b0737a4073a`), https://github.com/reactor/reactor-core/pull/3707
- pr-3707: caller-runtime at `builds` (parent `18a2b1518557f3307d6020764b3d6c3a047c8855`, fix `b4a31a5791fecf39281b9b3f7ec75b0737a4073a`), https://github.com/reactor/reactor-core/pull/3707
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/pr-reactor-core-3707-140bd9117d4d/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-reactor-core-3707-140bd9117d4d/input-lock.json` (pinned, 8 entries).

### What is ready, at which level, by which receipt

- pr-3707: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7db7251cca124eb39565e5b59f6f945bd224563fc593e4bc51c31d4a1342557c.json` (1 fetch run and 1 offline run(s), 110 test(s) executed). Lock entries: `revision:reactor-core@18a2b1518557f3307d6020764b3d6c3a047c8855`, `revision:reactor-core@b4a31a5791fecf39281b9b3f7ec75b0737a4073a`, `tool:gradle-8.6`, `tool:jdk-1.8.0_512`, `tool:jdk-11.0.33-10`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`. Job `20261206-041255-pr-reactor-core-3707-pr-3707-landed-tests-c0d4b627`: recorded-elsewhere.
- pr-3707: caller-runtime at `builds`, by receipt `verification/readiness/receipts/6c252c2eee5d9aef14d886100bcc31b1b048b26b804629794bbf586cb0e69e3b.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:reactor-core@18a2b1518557f3307d6020764b3d6c3a047c8855`, `revision:reactor-core@b4a31a5791fecf39281b9b3f7ec75b0737a4073a`, `tool:gradle-8.6`, `tool:jdk-1.8.0_512`, `tool:jdk-11.0.33-10`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`. Job `20261206-041255-pr-reactor-core-3707-pr-3707-caller-runti-fe5f5534`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. pr-3707: Gradle runs on Temurin 8 (template option jdk: 8) for both pins; the template also offers the profile's 11, 17 and 21. By setup agent (Claude Opus 5.5): The 3.4.x build at both pins names no Java toolchain (build.gradle and buildSrc set source/target 1.8 and switch on JavaVersion.current()), its CI (.github/workflows/ci.yml) sets up java-version 8, and Gradle 8.6 runs on 8; the template's default of 25 would not run Gradle 8.6. The reactor profile's toolchains [8, 11, 17, 21] were learned on main (4879646), not on 3.4.x, and only add JDKs to the view.
- J2. pr-3707: The observation and checker JDK is this machine's Temurin 21.0.13+9-LTS (jdk-21.0.13-9-LTS), named exactly in the case (jdkExact 21: 21.0.13+9) so that the pin job records its identity. By setup agent (Claude Opus 5.5): The plan's environments.observation and .checker ask for Eclipse Adoptium 21.0.13+9-LTS with match exact; the machine holds that release, so nothing is fetched.
- J3. pr-3707: The case names reactor-core:reactor.core.publisher.FluxReplayTest as the test class to run at both pins (landed-tests at tests-run), and keeps reactor-core's runtime closure (template runtime: [reactor-core]). By setup agent (Claude Opus 5.5): The landing changed no class under src/test (only FluxReplay.java and the jcstress FluxReplayStressTest, a separate source set the brief keeps as historical evidence and does not ask to run), so the template alone would ask for builds only; the brief's R3 control cites FluxReplayTest's cancel test as an independent observation of the disconnect error, so seeing that class run on both pins is the useful tests-run evidence. The runtime closure gives the public caller its ordered class path (reactor-core jar and org.reactivestreams:reactive-streams:1.0.4) from the receipt, as the brief's technical notes ask.
- J4. resolveFrom: this machine's s-full-mirror first, then Maven Central, the Gradle plugin portal, repo.spring.io milestone and snapshot; the base is /usr/share/base-files with empty caches (view RC3707_VIEW). By setup agent (Claude Opus 5.5): A local mirror needs no permission and comes first. The pinned build.gradle asks mavenCentral, repo.spring.io plugins-release (buildscript), oss.sonatype releases, and for its 3.4.40-SNAPSHOT version repo.spring.io release, snapshot and milestone; its plugins block resolves from the plugin portal. The four outside repositories named are the ones earlier setups on this machine used; plugins-release, release and oss.sonatype are left out, expecting Central to serve what they would.
- J5. No earlier receipt or fixture is reused. The #4440 setup (java-pr-proof-transfer-20, p18) is read as build history only. By setup agent (Claude Opus 5.5): A receipt counts only for the revisions it pinned; #4440's pins are on main (Gradle 9.9.1, JDK 25 toolchains), not 3.4.x, and the earlier-work lookup found no #3707 run or fixture.
- J6. pr-3707: Both receipts (landed-tests 7db7251cca12 at tests-run, caller-runtime 6c252c2eee5d at builds) are enough for the brief's claims and its frozen checker question; the domain agent takes each side's reactor-core jar and its ordered runtime closure (reactive-streams 1.0.4) from the caller-runtime receipt with jobs/classpath.py, not from a job's own rebuild, whose jars differ from the proved ones only in META-INF/MANIFEST.MF. By setup agent (Claude Opus 5.5): R1-R5 and F1 are single-thread, in-process public calls on each pin's original reactor-core jar and its runtime scope, which the caller-runtime receipt keeps at both sides with inventories; landed-tests shows FluxReplayTest (the class whose cancel test R3 cites) executing offline, 110 tests. The one entry that differs between the jobs' builds and the resolution's is the manifest: the pinned reactor-core/build.gradle runs bnd on the jar task (bnd(bndOptions), line 334), which stamps a build time into MANIFEST.MF, and no class entry differs. The observation and checker JVM is the exact Temurin 21.0.13+9-LTS the lock pins. No source outside the request was fetched (neither receipt has warnings; pipeline.py sources lists nothing new).

### What a domain agent may and may not rely on

**May rely on:**

- pr-3707 landed-tests: ready at `tests-run` by receipt `7db7251cca12`: the task ran through with no network on the base and the bundle the receipt names, and 110 test(s) executed.
- pr-3707 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 1.8.0_512, 11.0.33+10, 17.0.21+9, 21.0.13+9-LTS. None was offered as another version.
- pr-3707 landed-tests: at the fix, the runtime closure was kept: reactor-core: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 7db7251cca12 --module MODULE`), not by hand.
- pr-3707 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-3707 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 1.8.0_512, 11.0.33+10, 17.0.21+9, 21.0.13+9-LTS. None was offered as another version.
- pr-3707 landed-tests: at the parent, the runtime closure was kept: reactor-core: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 7db7251cca12 --module MODULE`), not by hand.
- pr-3707 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-3707 caller-runtime: ready at `builds` by receipt `6c252c2eee5d`: the task ran through with no network on the base and the bundle the receipt names.
- pr-3707 caller-runtime: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 1.8.0_512, 11.0.33+10, 17.0.21+9, 21.0.13+9-LTS. None was offered as another version.
- pr-3707 caller-runtime: at the fix, the runtime closure was kept: reactor-core: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6c252c2eee5d --module MODULE`), not by hand.
- pr-3707 caller-runtime: at the fix, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-3707 caller-runtime: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 1.8.0_512, 11.0.33+10, 17.0.21+9, 21.0.13+9-LTS. None was offered as another version.
- pr-3707 caller-runtime: at the parent, the runtime closure was kept: reactor-core: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6c252c2eee5d --module MODULE`), not by hand.
- pr-3707 caller-runtime: at the parent, Byte Buddy's agent (byte-buddy-agent-1.12.19.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- pr-3707: Gradle runs on Temurin 8 (template option jdk: 8) for both pins; the template also offers the profile's 11, 17 and 21. (setup agent (Claude Opus 5.5): The 3.4.x build at both pins names no Java toolchain (build.gradle and buildSrc set source/target 1.8 and switch on JavaVersion.current()), its CI (.github/workflows/ci.yml) sets up java-version 8, and Gradle 8.6 runs on 8; the template's default of 25 would not run Gradle 8.6. The reactor profile's toolchains [8, 11, 17, 21] were learned on main (4879646), not on 3.4.x, and only add JDKs to the view.)
- pr-3707: The observation and checker JDK is this machine's Temurin 21.0.13+9-LTS (jdk-21.0.13-9-LTS), named exactly in the case (jdkExact 21: 21.0.13+9) so that the pin job records its identity. (setup agent (Claude Opus 5.5): The plan's environments.observation and .checker ask for Eclipse Adoptium 21.0.13+9-LTS with match exact; the machine holds that release, so nothing is fetched.)
- pr-3707: The case names reactor-core:reactor.core.publisher.FluxReplayTest as the test class to run at both pins (landed-tests at tests-run), and keeps reactor-core's runtime closure (template runtime: [reactor-core]). (setup agent (Claude Opus 5.5): The landing changed no class under src/test (only FluxReplay.java and the jcstress FluxReplayStressTest, a separate source set the brief keeps as historical evidence and does not ask to run), so the template alone would ask for builds only; the brief's R3 control cites FluxReplayTest's cancel test as an independent observation of the disconnect error, so seeing that class run on both pins is the useful tests-run evidence. The runtime closure gives the public caller its ordered class path (reactor-core jar and org.reactivestreams:reactive-streams:1.0.4) from the receipt, as the brief's technical notes ask.)
- resolveFrom: this machine's s-full-mirror first, then Maven Central, the Gradle plugin portal, repo.spring.io milestone and snapshot; the base is /usr/share/base-files with empty caches (view RC3707_VIEW). (setup agent (Claude Opus 5.5): A local mirror needs no permission and comes first. The pinned build.gradle asks mavenCentral, repo.spring.io plugins-release (buildscript), oss.sonatype releases, and for its 3.4.40-SNAPSHOT version repo.spring.io release, snapshot and milestone; its plugins block resolves from the plugin portal. The four outside repositories named are the ones earlier setups on this machine used; plugins-release, release and oss.sonatype are left out, expecting Central to serve what they would.)
- No earlier receipt or fixture is reused. The #4440 setup (java-pr-proof-transfer-20, p18) is read as build history only. (setup agent (Claude Opus 5.5): A receipt counts only for the revisions it pinned; #4440's pins are on main (Gradle 9.9.1, JDK 25 toolchains), not 3.4.x, and the earlier-work lookup found no #3707 run or fixture.)
- pr-3707: Both receipts (landed-tests 7db7251cca12 at tests-run, caller-runtime 6c252c2eee5d at builds) are enough for the brief's claims and its frozen checker question; the domain agent takes each side's reactor-core jar and its ordered runtime closure (reactive-streams 1.0.4) from the caller-runtime receipt with jobs/classpath.py, not from a job's own rebuild, whose jars differ from the proved ones only in META-INF/MANIFEST.MF. (setup agent (Claude Opus 5.5): R1-R5 and F1 are single-thread, in-process public calls on each pin's original reactor-core jar and its runtime scope, which the caller-runtime receipt keeps at both sides with inventories; landed-tests shows FluxReplayTest (the class whose cancel test R3 cites) executing offline, 110 tests. The one entry that differs between the jobs' builds and the resolution's is the manifest: the pinned reactor-core/build.gradle runs bnd on the jar task (bnd(bndOptions), line 334), which stamps a build time into MANIFEST.MF, and no class entry differs. The observation and checker JVM is the exact Temurin 21.0.13+9-LTS the lock pins. No source outside the request was fetched (neither receipt has warnings; pipeline.py sources lists nothing new).)

**May not rely on:**

- pr-3707 landed-tests: the job's build of the fix is not the build its resolution proved: reactor-core-3.4.40-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF).
- pr-3707 landed-tests: the job's build of the parent is not the build its resolution proved: reactor-core-3.4.40-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF).
- pr-3707 caller-runtime: the job's build of the fix is not the build its resolution proved: reactor-core-3.4.40-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF).
- pr-3707 caller-runtime: the job's build of the parent is not the build its resolution proved: reactor-core-3.4.40-SNAPSHOT.jar: its entries differ: 1 changed (META-INF/MANIFEST.MF).
- revision `18a2b1518557f3307d6020764b3d6c3a047c8855` of reactor-core is pinned by its id alone: its signature is missing.
- revision `b4a31a5791fecf39281b9b3f7ec75b0737a4073a` of reactor-core is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `B5690EEEBB952194`).
