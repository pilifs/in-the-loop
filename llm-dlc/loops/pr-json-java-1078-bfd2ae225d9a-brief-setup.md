# Setup of pr-json-java-1078-bfd2ae225d9a (recovered-handoff)

Setup agent: Claude Opus 5.5, 2026-12-11. Brief:
`verification/projects/stleary/json-java/1078/4f822e02928307e8388699f43c9579a510baea32-b55c69e65034e0531f643ae5670d645b15a1f721/assessments/recovered-handoff/pr-json-java-1078-bfd2ae225d9a-brief.md`.

## What was asked

This assessment reuses an existing setup and makes no request of its own. The comparison record names
`verification/setups/pr-json-java-1078-88baa33522f2/request.json`, case `pr-1078`, with `setup.created: false`, and
the brief says to use that request as it is. The setup tools read it for this assessment's own comparison and plan.
No pin, task, resolution or job was submitted in this phase.

- `setup.py check` on the reused request found nothing wrong.
- `setup.py expand` changed nothing in it (`changed: false`). The plan's only task name, `caller-runtime` (route,
  compile, observation, checker), is a task of the request, so `planTasksItLacks` is empty. The plan pins JDK 8 at
  `compatible` for each role, and that is the request's `jdk-1.8.0_512`.
- Routing index: the brief's `llm-dlc/loops/pr-json-java-1078-bfd2ae225d9a-brief.routing.json` has SHA-256
  `f1ffaaa1057d8cb312ccde76123a1e8b51318e645dc516a4c92cf32b8e745af6`. That is the same bytes the reused request's
  `routingIndex` already pins (filed under the 88baa33522f2 name), so the request was not rewritten. This phase
  may not land a change to it anyway.

## What I decided, and why

These are recorded here rather than with `setup.py judge`, because `judge` writes into the reused request's folder
(`judgments.json`, `judgment-events/`), which this assessment's phase may not land.

1. **Reuse, no new build.** Both receipts the brief names are in this tree, both are `ready`, and both jobs passed
   offline: caller-runtime `5899e26373dc…` (job `20261211-074740-pr-json-java-1078-88-pr-1078-caller-runti-e93bf814`)
   and landed-tests `f68b381744d1…` (job `…-landed-tests-8695e5d2`, 69 tests). Both were built with Maven 3.10.0 on
   Temurin 1.8.0_512. The pin-history repair receipt (`verification/experiments/merge-intake-hardening/pin-history-repair.json`)
   explains the earlier stop: the pin output of the earlier Gradle pin job (02271c38) was replaced at the same path
   by the current Maven pin job (9918ee49). The current lock is that job's, and the repair receipt records
   `newSetupJobs: 0`. Nothing in the plan is missing or unmet, so a rebuild would only spend a job.
2. **The level `builds` is enough for caller-runtime.** The plan's compile, observation and checker roles need
   the original module at each pin and a JDK 8. None of them runs tests. The receipt's runtime closure has 0 entries
   at each pin, which matches the pom: junit, json-path and mockito-core are test scope only.
3. **No released-input fallback, and no change to the template or the profile.** The build is configured from
   allowed sources (the local S-batch mirror and Maven Central), and the receipts list no unlisted source.

## For the domain agent

- The caller-runtime job's output inventories (`out/pr-1078/caller-runtime/artifacts-parent.json` and
  `artifacts-fix.json` under the setup folder) are **not files in this checkout**. They are in that job's
  `changes.diff`, in `verification/results/2026/12/11/20261211-074740-pr-json-java-1078-88-pr-1078-caller-runti-e93bf814/`,
  with their SHA-256 in its `result.json` `outputs`. Its original outputs are archived as occurrence
  `20261211T093400Z-492490c888ad9ce6` (`python3 llm-dlc/tools/artifacts.py list --job …-e93bf814`).
- Make each caller class path from the receipt: `python3 jobs/classpath.py write 5899e26373dc --module .`.
- Neither pin's signature was checked: key `B5690EEEBB952194` is not held. Both revisions are pinned by their
  commit ids alone.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-json-java-1078-88baa33522f2/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-1078: landed-tests at `tests-run` (parent `4f822e02928307e8388699f43c9579a510baea32`, fix `b55c69e65034e0531f643ae5670d645b15a1f721`), https://github.com/stleary/json-java/pull/1078
- pr-1078: caller-runtime at `builds` (parent `4f822e02928307e8388699f43c9579a510baea32`, fix `b55c69e65034e0531f643ae5670d645b15a1f721`), https://github.com/stleary/json-java/pull/1078
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/pr-json-java-1078-88baa33522f2/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-json-java-1078-88baa33522f2/input-lock.json` (pinned, 6 entries).

### What is ready, at which level, by which receipt

- pr-1078: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/f68b381744d190673960c859397684b477697796fb311e0728b6b9e7e1520def.json` (1 fetch run and 1 offline run(s), 69 test(s) executed). Lock entries: `revision:json-java@4f822e02928307e8388699f43c9579a510baea32`, `revision:json-java@b55c69e65034e0531f643ae5670d645b15a1f721`, `tool:jdk-1.8.0_512`, `tool:maven-3.10.0`. Job `20261211-074740-pr-json-java-1078-88-pr-1078-landed-tests-8695e5d2`: passed.
- pr-1078: caller-runtime at `builds`, by receipt `verification/readiness/receipts/5899e26373dc17acc28f9fa8bd29745ff622d74ce9bc101b2c4bae4bb404bed8.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:json-java@4f822e02928307e8388699f43c9579a510baea32`, `revision:json-java@b55c69e65034e0531f643ae5670d645b15a1f721`, `tool:jdk-1.8.0_512`, `tool:maven-3.10.0`. Job `20261211-074740-pr-json-java-1078-88-pr-1078-caller-runti-e93bf814`: passed.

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
