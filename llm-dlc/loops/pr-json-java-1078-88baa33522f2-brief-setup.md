# Setup of pr-json-java-1078-88baa33522f2

Brief: `verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/pr-json-java-1078-88baa33522f2-brief.md`.
Request: `verification/setups/pr-json-java-1078-88baa33522f2/request.json` (the one the comparison record names, `setup.created: true`).

## What was asked

One case, `pr-1078`: stleary/json-java at parent `4f822e02928307e8388699f43c9579a510baea32` and fix
`b55c69e65034e0531f643ae5670d645b15a1f721`, from the bare mirror `~/.cache/in-the-loop/git-mirrors/stleary/json-java.git`
(both commits present), using the task template (`landed-tests`) with the runtime closure kept and JDK 8.

- `routingIndex`: `llm-dlc/loops/pr-json-java-1078-88baa33522f2-brief.routing.json`. The routing decision is
  `build-proof`, not focused, so no `routingSubject` was set.
- The plan names one task, `caller-runtime` (route, compile, observation, checker). Every role is pinned to a
  `compatible` JDK 8. `expand` wrote it at `builds`, beside `landed-tests` at `tests-run`, which runs the landed
  `JSONPointerTest` on both pins.
- Tools: this machine's Temurin `1.8.0_512` and, since the third cycle, Maven 3.10.0 (first the Gradle 6.3
  distribution the pins' wrapper names; see J1–J5).
- `resolveFrom`: this machine's S-batch Maven mirror first, then Maven Central. The build's test-scope dependencies
  are junit 4.13.2, json-path 2.9.0 and mockito-core 4.2.0, plus Gradle's jacoco agent.

## What was decided

- J1: build with the repository's Gradle 6.3 build on JDK 8, not its Maven pom. The template picks Gradle when a
  tree has both builds, and only a build profile under `jobs/profiles/`, which this phase may not land, could pick
  Maven. Gradle 6.3 needs a JDK no newer than 14, and 8 is the plan's release. Both builds compile the same
  sources with source level 1.8. The jar is the Gradle build's, not the published Maven bundle (no moditect
  module-info, no OSGi manifest), which the claims' public calls do not observe.
- Pin job `20261211-074740-pr-json-java-1078-88-pin-02271c38` passed: the lock holds 5 entries with no problems.
  The Gradle 6.3 distribution came from services.gradle.org (redirected to GitHub's gradle-distributions release).
- Both readiness operations were withheld before compiling (`caller-runtime` 2616afcf0fc1, `landed-tests`
  edea38316429). The template's step always passes `--no-configuration-cache`, which Gradle 6.3 rejects as an
  unknown command-line option.
- J2 withdraws J1: build the case with its Maven pom on JDK 8. This is the project's CI build ("Java CI with Maven",
  with a matrix that includes 8) and the build that makes the published bundle, and Maven 3.10.0 runs on Java 8.
  Only a build profile can make the template choose Maven. Writing `jobs/profiles/stleary/json-java.json` in this
  workspace was refused by the auto-mode classifier, and this phase may not land a file under `jobs/` anyway. The
  profile is therefore proposed as a patch at
  `verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/proposals/c9d234a6e5c0cf5893aeac4581b8082b88cb5308d96728d4c7011fdf9c42c38c/`
  (`tool: maven`, with the reason), for the integration writer.
- J3: stop and report. No task the plan needs is ready. After the proposal is integrated, or after the step passes
  `--no-configuration-cache` only to Gradle 6.6 and later, run `setup.py expand`, `pin`, `lock` and `tasks` again.
- No released-input fallback: the build is configurable from allowed sources, and its one obstacle is a tool flag.
- Second cycle, J4: still stopped. Neither fix had been integrated, and the tasks phase settled again with both
  receipts withheld for the same reason. Nothing this phase may land gets past the flag:
  - a case's `set` adds Gradle flags but cannot remove one;
  - only a shared profile can choose Maven;
  - step 1a of the skill says a merged PR's task is not written by hand;
  - a hand-written `caller-runtime` would lack the runtime closure the plan's route needs.

  The other fix is now proposed too, at `proposals/190c188b6c465428a637d615f6e82fca60ac8ad556f35c3512265399cf83c595/`:
  `jobs/case_task.py` passes `--no-configuration-cache` only to Gradle 6.6 and later. The Maven profile
  (c9d234a6e5c0) is still the better fit for this case. With the `case_task.py` fix alone, the Gradle 6.3 build
  would still have to resolve behind the door, which no job has shown yet. The integration writer takes either,
  and the setup then reruns `expand`, `pin`, `lock`, `tasks` and `record`.
- Third cycle, J5 (withdraws J4): resumed. The integration writer took both proposals: `ktlmuonn` added the Maven
  profile and `vlptktkp` added the `case_task.py` flag fix. `expand` now gives the case Maven 3.10.0 on JDK
  1.8.0_512, with a door for Maven.
  - Pin job `20261211-074740-pr-json-java-1078-88-pin-9918ee49` passed. The lock holds 6 entries with no problems.
    Both revisions are pinned by commit id alone: their signing key B5690EEEBB952194 is not among the batch's keys.
    The Gradle 6.3 distribution is still in the lock from the earlier request, but no task uses it.
  - Two new readiness operations: `landed-tests` (f68b381744d1, `tests-run`) and the plan's `caller-runtime`
    (5899e26373dc, `builds`). Their jobs `…-pr-1078-landed-tests-8695e5d2` and `…-pr-1078-caller-runti-e93bf814`
    wait for the watcher to admit a resolution for each (`pipeline.py resolve`). Until a receipt comes back,
    `record` counts `caller-runtime` as not ready and exits 1.
- Fourth cycle, J6: **setup is complete**. The watcher's resolutions came back ready, and both task jobs passed.
  - The plan's `caller-runtime` is ready at `builds` by receipt 5899e26373dc. `landed-tests` is ready at
    `tests-run` by receipt f68b381744d1; 69 tests ran offline.
  - `record` exits 0, with the plan complete and nothing withheld.
  - Both receipts read the pinned Temurin 8 and Maven 3.10.0 by digest, and fetched only from the local mirror and
    Maven Central. They list no unlisted source.
  - The runtime closure is empty at each pin, because the POM declares its dependencies at test scope. A caller's
    class path is therefore the module's jar alone, written from the receipt with `jobs/classpath.py write`.
  - The receipts and both job results sit on line e45090fe3f98 (jj change `ppmnwrkk`), not yet in this tree.
    `setup.py wait` read them there (`recorded-elsewhere`), and the landing brings them in.
  - The Gradle jobs `…-ece891a3` and `…-c3ab69a7` stay blocked; the Maven jobs supersede them.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-json-java-1078-88baa33522f2/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1078: landed-tests at `tests-run` (parent `4f822e02928307e8388699f43c9579a510baea32`, fix `b55c69e65034e0531f643ae5670d645b15a1f721`), https://github.com/stleary/json-java/pull/1078
- pr-1078: caller-runtime at `builds` (parent `4f822e02928307e8388699f43c9579a510baea32`, fix `b55c69e65034e0531f643ae5670d645b15a1f721`), https://github.com/stleary/json-java/pull/1078
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-json-java-1078-88baa33522f2/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-json-java-1078-88baa33522f2/input-lock.json` (pinned, 6 entries).

### What is ready, at which level, by which receipt

- pr-1078: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/f68b381744d190673960c859397684b477697796fb311e0728b6b9e7e1520def.json` (1 fetch run and 1 offline run(s), 69 test(s) executed). Lock entries: `revision:json-java@4f822e02928307e8388699f43c9579a510baea32`, `revision:json-java@b55c69e65034e0531f643ae5670d645b15a1f721`, `tool:jdk-1.8.0_512`, `tool:maven-3.10.0`. Job `20261211-074740-pr-json-java-1078-88-pr-1078-landed-tests-8695e5d2`: recorded-elsewhere.
- pr-1078: caller-runtime at `builds`, by receipt `verification/readiness/receipts/5899e26373dc17acc28f9fa8bd29745ff622d74ce9bc101b2c4bae4bb404bed8.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:json-java@4f822e02928307e8388699f43c9579a510baea32`, `revision:json-java@b55c69e65034e0531f643ae5670d645b15a1f721`, `tool:jdk-1.8.0_512`, `tool:maven-3.10.0`. Job `20261211-074740-pr-json-java-1078-88-pr-1078-caller-runti-e93bf814`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. ~~withdrawn, replaced by J2~~ pr-1078: Build both pins with the template's detected build, the repository's own Gradle 6.3 wrapper build, on Temurin JDK 1.8.0_512 (template option jdk 8), with the runtime closure kept (runtime: true) for the public-caller route. By setup agent (Claude Opus 5.5): Both pins carry a pom.xml and a build.gradle. The template chooses Gradle when both exist, and only a build profile (jobs/profiles/stleary/json-java.json, outside what this phase may land) could name Maven. Gradle 6.3 cannot run on the template's default JDK 25, and JDK 8 is the release the plan pins for compile, observation and checker. Both builds compile the same src/main/java with source 1.8 and have the same three test-scope dependencies (junit 4.13.2, json-path 2.9.0, mockito-core 4.2.0), so JSONPointer's bytes come from javac 8 either way. The Gradle jar is not the Maven bundle the project publishes (no moditect module-info, no OSGi manifest, version v20260814-SNAPSHOT): the claims observe JSONPointer behaviour through public calls, which those packaging differences do not touch, and the domain agent should name the archive as the Gradle build's. The project's CI (pipeline.yml) builds with Maven; if the Gradle build is withheld, the next step is a json-java profile naming Maven, proposed as a patch.
- J2. pr-1078: The Gradle 6.3 configuration of J1 is withdrawn: both readiness operations (caller-runtime 2616afcf0fc1, landed-tests edea38316429) stop before compiling, because the template's step (jobs/case_task.py, its Gradle command) always passes --no-configuration-cache, which Gradle 6.3 rejects as an unknown command-line option, on both pins. The case should be built with its Maven pom instead, on JDK 8, which needs a build profile naming the tool: proposed as verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/proposals/c9d234a6e5c0cf5893aeac4581b8082b88cb5308d96728d4c7011fdf9c42c38c (jobs/profiles/stleary/json-java.json, tool maven), for the integration writer. By setup agent (Claude Opus 5.5): Maven is the project's CI build (pipeline.yml, 'Java CI with Maven', a Java matrix that includes 8) and the build that makes the published org.json:json bundle the brief names, and Maven 3.10.0 (on this machine) runs on Java 8. The template picks Maven only by a profile, and this phase may not land a file under jobs/. Writing the profile in the working copy was refused by the auto-mode classifier, so the setup cannot switch the build here. No released-input fallback: the build is configurable from allowed sources, and the pins' only obstacle is a tool flag. Replaces J1.
- J3. pr-1078: Stop the setup and report: caller-runtime (route, compile, observation, checker) and landed-tests are withheld, so no claim of the plan has a ready task. Resume after the profile proposal is integrated (or the Gradle flag is made conditional on Gradle 6.6+): run setup.py expand (which then writes a Maven spec and the tool maven-3.10.0), pin, lock and tasks again. By setup agent (Claude Opus 5.5): Every claim requires the compile and observation roles, which the plan serves with caller-runtime alone. The two fixes both lie outside this phase (a profile under jobs/profiles, or a change to jobs/case_task.py), and the direct write was refused.
- J4. ~~withdrawn, replaced by J5~~ pr-1078: Second cycle: the setup stays stopped, as J3 said, and a second way through is proposed. Neither fix had been integrated (jobs/profiles/stleary/json-java.json does not exist; jobs/case_task.py still passes --no-configuration-cache to every Gradle), and the tasks phase settled with both receipts withheld as before (edea38316429 landed-tests, 2616afcf0fc1 caller-runtime). I did not hand-write a Maven task in place of the template. I also did not edit the spec cases/pr-1078.json that expand writes. Proposal 190c188b6c465428a637d615f6e82fca60ac8ad556f35c3512265399cf83c595 (jobs/case_task.py, base 1198c68eea) passes --no-configuration-cache only to Gradle 6.6 and later. It sits beside proposal c9d234a6e5c0 (the build profile naming Maven). The integration writer takes either. By setup agent (Claude Opus 5.5): Nothing this phase may land gets past the flag. A case's set can add Gradle flags but cannot take one away. The template's tool comes only from the profile, which is shared code under jobs/. The skill's step 1a says a merged PR's two pins use the template and its task is not written. A hand-written caller-runtime would also not carry the runtime closure the plan's public-caller route needs. The case_task.py fix is general: any project whose wrapper is older than Gradle 6.6 fails the same way. Its helper was checked on 6.3, 6.5.1, 6.6, 6.6-rc-1, 7.0-rc-1, 8.14.3, a snapshot version and an unreadable one. The Maven profile remains my preference for this case (J2): Maven is the project's CI build and the one that publishes the bundle. Under the case_task.py fix alone, the Gradle 6.3 build would still have to resolve behind the door, which no job has shown. After either integration: expand, pin, lock, tasks, record.
- J5. pr-1078: Third cycle: resume the setup, as J3 said, with the integrated Maven profile. Build both pins with Maven 3.10.0 on Temurin JDK 1.8.0_512 (the template's choice once jobs/profiles/stleary/json-java.json says tool: maven), keeping the runtime closure. Both readiness operations were written again with a Maven door: landed-tests f68b381744d1 (tests-run) and the plan's caller-runtime 5899e26373dc (builds). The Gradle 6.3 distribution is still in the input lock from the earlier request; no task uses it, and it is left there rather than pinned again a second time. By setup agent (Claude Opus 5.5): The integration writer took both proposals (ktlmuonn, the Maven profile c9d234a6e5c0; vlptktkp, the case_task.py flag fix 190c188b6c46), so the condition J3 set for resuming is met and J4's stop no longer holds. Maven is JSON-java's CI build (each Java of its matrix) and the build it publishes org.json:json from; JDK 8 is the plan's Java for compilation, observation and checker. setup.py expand, pin (job 20261211-074740-pr-json-java-1078-88-pin-9918ee49, passed) and lock (6 entries, no problems) went through on it. The resolutions wait for the watcher to admit them, so neither task has a receipt yet. Replaces J4.
- J6. pr-1078: Fourth cycle: setup is complete. Both Maven readiness receipts came back ready, resolved by the watcher's jobs: the plan's caller-runtime 5899e26373dc at builds (route, compile, observation, checker) and landed-tests f68b381744d1 at tests-run (69 tests ran offline). The level builds is taken as enough for the plan's caller-runtime, and the empty runtime closure (0 entries at each pin) as the right one: a public caller of either pin needs the module's jar alone, made into a class path from the receipt with jobs/classpath.py, on the JDK 1.8.0_512 both receipts read. By setup agent (Claude Opus 5.5): builds is the level the plan names for caller-runtime, and record --into reports the plan complete with the task ready under its own name. The pom declares junit, json-path and mockito-core at test scope only, as the brief's technical notes say, so a runtime closure of zero entries matches the build rather than a lost dependency. Both receipts read the pinned Temurin 8 and Maven 3.10.0 by digest, fetched from the local S-batch mirror and Maven Central only, and list no unlisted source. Both receipts, and the two jobs' results, are recorded on line e45090fe3f98 (jj change ppmnwrkk), not yet in this tree: setup.py wait read them there (recorded-elsewhere), and the landing brings them in. The Gradle jobs ece891a3 and c3ab69a7 stay blocked as they were; the Maven jobs supersede them.

### What a domain agent may and may not rely on

**May rely on:**

- pr-1078 landed-tests: ready at `tests-run` by receipt `f68b381744d1`: the task ran through with no network on the base and the bundle the receipt names, and 69 test(s) executed.
- pr-1078 landed-tests: at the fix, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write f68b381744d1 --module MODULE`), not by hand.
- pr-1078 landed-tests: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1078 landed-tests: at the parent, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write f68b381744d1 --module MODULE`), not by hand.
- pr-1078 landed-tests: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1078 caller-runtime: ready at `builds` by receipt `5899e26373dc`: the task ran through with no network on the base and the bundle the receipt names.
- pr-1078 caller-runtime: at the fix, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5899e26373dc --module MODULE`), not by hand.
- pr-1078 caller-runtime: the job's build of the fix is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1078 caller-runtime: at the parent, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 5899e26373dc --module MODULE`), not by hand.
- pr-1078 caller-runtime: the job's build of the parent is bound to the build its resolution proved: 0 archive(s) by their bytes, 1 by their entries (the same names with the same contents, whatever their times and order).
- pr-1078: Third cycle: resume the setup, as J3 said, with the integrated Maven profile. Build both pins with Maven 3.10.0 on Temurin JDK 1.8.0_512 (the template's choice once jobs/profiles/stleary/json-java.json says tool: maven), keeping the runtime closure. Both readiness operations were written again with a Maven door: landed-tests f68b381744d1 (tests-run) and the plan's caller-runtime 5899e26373dc (builds). The Gradle 6.3 distribution is still in the input lock from the earlier request; no task uses it, and it is left there rather than pinned again a second time. (setup agent (Claude Opus 5.5): The integration writer took both proposals (ktlmuonn, the Maven profile c9d234a6e5c0; vlptktkp, the case_task.py flag fix 190c188b6c46), so the condition J3 set for resuming is met and J4's stop no longer holds. Maven is JSON-java's CI build (each Java of its matrix) and the build it publishes org.json:json from; JDK 8 is the plan's Java for compilation, observation and checker. setup.py expand, pin (job 20261211-074740-pr-json-java-1078-88-pin-9918ee49, passed) and lock (6 entries, no problems) went through on it. The resolutions wait for the watcher to admit them, so neither task has a receipt yet.)
- pr-1078: Fourth cycle: setup is complete. Both Maven readiness receipts came back ready, resolved by the watcher's jobs: the plan's caller-runtime 5899e26373dc at builds (route, compile, observation, checker) and landed-tests f68b381744d1 at tests-run (69 tests ran offline). The level builds is taken as enough for the plan's caller-runtime, and the empty runtime closure (0 entries at each pin) as the right one: a public caller of either pin needs the module's jar alone, made into a class path from the receipt with jobs/classpath.py, on the JDK 1.8.0_512 both receipts read. (setup agent (Claude Opus 5.5): builds is the level the plan names for caller-runtime, and record --into reports the plan complete with the task ready under its own name. The pom declares junit, json-path and mockito-core at test scope only, as the brief's technical notes say, so a runtime closure of zero entries matches the build rather than a lost dependency. Both receipts read the pinned Temurin 8 and Maven 3.10.0 by digest, fetched from the local S-batch mirror and Maven Central only, and list no unlisted source. Both receipts, and the two jobs' results, are recorded on line e45090fe3f98 (jj change ppmnwrkk), not yet in this tree: setup.py wait read them there (recorded-elsewhere), and the landing brings them in. The Gradle jobs ece891a3 and c3ab69a7 stay blocked as they were; the Maven jobs supersede them.)

**May not rely on:**

- revision `4f822e02928307e8388699f43c9579a510baea32` of json-java is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `b55c69e65034e0531f643ae5670d645b15a1f721` of json-java is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- pr-1078: The Gradle 6.3 configuration of J1 is withdrawn: both readiness operations (caller-runtime 2616afcf0fc1, landed-tests edea38316429) stop before compiling, because the template's step (jobs/case_task.py, its Gradle command) always passes --no-configuration-cache, which Gradle 6.3 rejects as an unknown command-line option, on both pins. The case should be built with its Maven pom instead, on JDK 8, which needs a build profile naming the tool: proposed as verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/proposals/c9d234a6e5c0cf5893aeac4581b8082b88cb5308d96728d4c7011fdf9c42c38c (jobs/profiles/stleary/json-java.json, tool maven), for the integration writer. (setup agent (Claude Opus 5.5): Maven is the project's CI build (pipeline.yml, 'Java CI with Maven', a Java matrix that includes 8) and the build that makes the published org.json:json bundle the brief names, and Maven 3.10.0 (on this machine) runs on Java 8. The template picks Maven only by a profile, and this phase may not land a file under jobs/. Writing the profile in the working copy was refused by the auto-mode classifier, so the setup cannot switch the build here. No released-input fallback: the build is configurable from allowed sources, and the pins' only obstacle is a tool flag.)
