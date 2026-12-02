# Make setup and resolution learn what three Java PR runs taught by hand

## Product outcome

On 2026-12-01 three Java PR runs (`java-pr-fast-follow`, `java-pr-project-depth`, `java-pr-intake-2026-11-30`) reached their results, but setup agents, a domain agent and the watcher kept stepping in by hand. They gave tasks more rounds, emptied Gradle homes, preloaded a test agent, marked parent sides build-only, rediscovered build flags, fell back to released inputs, aliased or swapped JDKs, worked around archive hashes, deleted failed attempts and regenerated the script inventory. VF-097 in `verification/findings.md` lists each workaround with its evidence: items 1 to 6 and 8 to 14.

After this brief, the product makes those decisions itself, records each one where later stages and readers can see it, and the next setup of the same kind needs none of the workarounds. Deliver this through the existing paths: `jobs/pipeline.py`, `jobs/readiness.py`, the `/run-setup` skill and its task template, `jobs/setup.py`, brief generation, and `llm-dlc/tools/landing.py`. Replay the original failing cases to show it.

## Baseline and order

Implement on the current line after entry 43 (`in-the-loop-pr-intake-routing`) has landed. That brief introduces per-role toolchain requirements and classification before admission. Build on whatever it lands, not around it. Item 13 below overlaps it most: if entry 43 already fetches the exact JDK by checksum for an observation role, extend that to build toolchains, and don't make a second mechanism.

Leave out item 7 (JUnit #6281, a candidate upstream report, which waits on the user). Leave out VF-099's restore-by-key archive and VF-098's scratch review too: they have their own findings. Where an item here touches them (disk accounting, reusable lessons), keep to the seam that they will use.

## 1. The runner and disk (items 1, 2)

- **A free-disk floor in admission.** The runner holds jobs on a memory floor today but admits them whatever the free disk. In one setup wave, free space fell 122 → 86 GB in under an hour. Measure the free space and the outstanding reservations, and the actual peak per job through collection. Then add a floor and a recovery target, as VF-099 proposes: report-only first (log each admission it would have deferred), enforcement behind a runner setting. VF-099's 64 GiB floor and 96 GiB recovery target are this VM's calibration points.
- **A lever for committed jobs.** Today `pipeline.py` has no pause, hold or drain, and stopping an agent leaves the jobs it committed. Add one public command that stops admitting new jobs and lets running ones finish, and its inverse. Update `ARCHITECTURE.md` and `jobs/README.md` in the same commit.
- **`prune` and never-captured failures.** `prune` cannot release a failed attempt whose outputs original is `missing_input`. Ten folders stayed for that reason, seven of them about 15 GB together. Let `prune` release such an attempt when its result is committed and a later job has superseded it, with a dry run that lists each one and its bytes. Keep everything else pinned as today.

## 2. Resolution and binding (items 3, 4, 14)

- **Rounds by progress.** A resolution should end when a round asks the door for nothing new, with the existing ceiling of 50 as the backstop. A fixed count of 5 should no longer decide it. Where the build tool allows, a round should also find more than one layer: for Gradle, ask it to resolve every configuration it can and report all its misses. Record the rounds used and why the resolution stopped in the receipt.
- **A Gradle home that forgets its misses.** A Gradle home kept between rounds remembers its first failed lookups and never asks the door again (JUnit #5852). The setup's workaround, an empty home for every run, took about 20 GB for five parallel JUnit resolutions. Clear Gradle's record of failed lookups between rounds, not the whole cache, and keep the home.
- **Entry-level digests.** Two builds of the same Kafka revision (#24440) differed in 9 archives a side by whole-JAR hash, while their members matched (407 and 408 of `kafka-group-coordinator`'s). Record per-entry digests beside each archive's hash in receipts and inventories. Then let binding checks compare at that level, and say which level matched. A different class or resource must still fail.

## 3. Setup defaults (items 5, 9, 10, 11, 12, 13)

- **A checkout that works in the sandbox.** In the sandbox, `git clone --shared` from a bare mirror fails, and 45 of 47 fast-follow tasks were withheld for it. Give the task template one sandbox-safe checkout of a pinned revision from a local mirror: fetch by id, at depth 1, into the step's own repository. Write it down in `/run-setup` and `jobs/README.md`. A mirror too shallow to serve a pin should say so before a task is asked for.
- **Byte Buddy's agent in test JVMs.** Byte Buddy 1.15.10 could not self-attach in the sandbox, so seven Mockito tests failed in jackson-databind #6241. 1.18.15 ran the same suite clean. Allowing self-attach was not enough; loading the agent at JVM start was. When a JVM test step's resolved class path holds Mockito or Byte Buddy's agent, preload that resolved agent by default, and record that it did.
- **Build-only parents for PR-added tests.** When the landed test class is absent at the parent (jackson-core #1636, Avro #3822), or runs nothing there, the parent side becomes build-only automatically. The setup record says so. No hand-set `CASE_PARENT_TESTS=none`.
- **Per-repository build profiles.** Offline-build settings found by reading withheld logs live only in one setup's `make_request.py`. Examples: Lucene's `.gradle/tmp`, Log4j 2's `-Dxml.skip=true`, and the `java9` modules that `-am` leaves out. Keep a reviewable profile per repository that the next setup of that project starts from and adds to. Each setting carries its reason, the revisions it was seen at and the judgment that introduced it. The setup record shows which profile settings a task used.
- **A SNAPSHOT parent that has gone** (Jackson 3.1: jackson-core #1619 and #1695, jackson-databind #6048):
  1. When only the build parent is missing, build the module from its exact pinned sources, resources and version template with a minimal build, as the project-depth domain run did by hand. This comes before any fallback.
  2. Make the released-input fallback, under the user's standing decision of 2026-11-26, a built-in step that records the changed condition the claims then carry.
  3. Keep a SNAPSHOT a resolution did fetch in a local mirror, since snapshot repositories expire them.
- **Pinned JDKs.** Setups aliased Temurin 25 as Guava's requested 27, withheld Caffeine #1982 and #1990 for want of a 26, and swapped 17.0.21+9 for the brief's 17.0.10+7. Fetch the JDK a build's toolchain or a claim names by checksum by default, as Gradle and Maven distributions already are. The intake domain run showed the path works through ordinary readiness. Aliasing stays possible only as a recorded judgment that the run's claims carry. Adoptium is fetched under the warn rule until the user allows the source. That is the user's decision: propose it, never add it.

## 4. Generation and landing (items 6, 8)

- **Earlier work on the same project.** Brief generation writes each case alone. Before writing, the generator should look up each repository's earlier evidence: catalog examples, project hints and reviews under `verification/projects/`, earlier setup records and results. It should propose shared fixtures across cases of one project, and ask the run to record what it reused and at which revision. Make the lookup a deterministic tool that the generation prompt calls, so it can be tested without a generation run. The concrete misses: Commons IO #874 and #905, Spring #37394 and #37401, example 403's Lucene index, the Proof Workflow's Commons IO control, and the Log4j 2 class-path discovery results.
- **The script inventory at landing.** A run's own scripts reach the line with no rows in `verification/scripts.md` and `scripts.json`, and the inventory test fails until someone runs `jobs/script_inventory.py --write`. On 2026-12-01 that was five times. `landing.py` re-projects `lib/tests/costs.json` after a merge; re-render the script inventory the same way, in the same commit.

## Acceptance

Each item gets the cheapest regression test that shows it (unit before tool; stand-ins for builds), tagged in `lib/tests/costs.json`. Then replay the original cases as jobs through the changed product path, with the hand settings removed. Record the receipts before and after.

| Item | Replay | What it must show |
|---|---|---|
| 3 | Spring #37593 and #37718 (fast-follow) | Ready with default settings, no hand-set rounds. The receipt says how many rounds ran and that the last round asked for nothing new. |
| 4 | JUnit #5852 (fast-follow) | Ready with a kept Gradle home. Peak disk compared with the empty-home workaround. |
| 9 | jackson-databind #6241 (project-depth) | Ready at `tests-run` with no hand-set `argLine`, and the agent preload recorded. |
| 10 | jackson-core #1636, Avro #3822 (project-depth) | Parent side build-only by itself, recorded. |
| 11 | one Lucene and one Log4j 2 task | Start from the profile, with no J12, J13 or J18 by hand. |
| 12 | jackson-core #1619 (project-depth) | Built from exact sources by setup itself. Release fallback only where that fails, recorded. |
| 13 | Caffeine #1982 or a Guava case, and guava-8921 | Built on the JDK the build or claim names, fetched by checksum, requested by setup and not noticed later by a domain agent. |
| 14 | Kafka #24440 (intake) | Binds at entry level with no retained-runtime workaround. A deliberately changed class still fails. |
| 1, 2 | a resolution wave; a prune fixture | The report-only floor logs the admissions it would have deferred. The drain lever stops admission without killing running jobs. `prune --dry-run` lists the releasable attempts and their bytes. |
| 6, 8 | the lookup on the Commons IO and Spring pairs; a stand-in landing | The lookup points at the earlier evidence and proposes the shared fixture. A landed run's new script appears in the inventory. |

Run the replays as jobs within the runner's budgets, never inline. Where a replay fails for a reason this brief does not cover, record the first blocker and go on. At the end, update VF-097: say, item by item, what was fixed (with its commit and replay receipt), what moved to a finding of its own, or what stays open and why.

## No setup phase

Queue this without a setup phase. The work is in this repository's own tooling, and its tests are unit and tool tier. The replays reuse inputs already on this machine: the three setups' input locks, bare mirrors and receipts under `verification/setups/java-pr-*`. They have to run through the changed setup and readiness path, because that path is what is being tested. Preparing them beforehand would defeat the point. The only new outside fetches are JDK distributions (item 13), which go through readiness under the warn rule.
