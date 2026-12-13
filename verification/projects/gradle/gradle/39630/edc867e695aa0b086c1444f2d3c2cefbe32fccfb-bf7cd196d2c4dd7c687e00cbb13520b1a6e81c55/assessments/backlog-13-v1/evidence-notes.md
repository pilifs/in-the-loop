# Gradle #39630 · Cache behavior on the original tasks

Both architecture checks reused their earlier reports after a timestamp-only change on the landed revision. Both executed again on the parent. **The relocation prediction was refuted** on the landed revision. These observations apply to the [registered tasks](plan.json) and [pinned build](handoff.json). The [earlier fixture](../../evidence-notes.md) is separate.

## First attempts and correction

Both first attempts failed in the harness. Excluding `:base-services:jar` left the `core` provider unavailable to `:distributions-full:implementationPluginsManifest`. Both architecture checks were unobserved on both sides, with no keys. The parent's final cleanup exception came later. The build-only setup provided no historical test results and did not cause this failure.

The [one linked correction per pin](correction.manifest.json) kept the JAR task in the graph and installed each controlled variant inside its producer. [Before each check](observe.gradle) the file had to match the variant. [Between trials](architecture.py) both declared HTML outputs were moved out and checked absent. The target tasks retained their own actions and cache inputs.

## Actual outcomes and keys

Each row is a task in `:architecture-test`. Every EXECUTED row stored a cache entry. Every FROM-CACHE row logged a load and restored the matching producer output by SHA-256. Neither UP-TO-DATE nor SKIPPED occurred. The two sides used separate cache directories.

| Pin | Trial | Task | Status | Build cache key |
| --- | --- | --- | --- | --- |
| parent | producer | checkBinaryCompatibility | EXECUTED | `72e9f298f99501c97dfb4bb0653efb21` |
| parent | producer | checkSinceForNonPublicApi | EXECUTED | `2289b0f3ac4021bd9cef8cb880cdfbbd` |
| parent | timestamp | checkBinaryCompatibility | EXECUTED | `c9a3fabe401850441b71bdf2b4da9929` |
| parent | timestamp | checkSinceForNonPublicApi | EXECUTED | `cd4ba437837fc651526ec4014386f386` |
| parent | class | checkBinaryCompatibility | EXECUTED | `737024e2dd661497f63aa64df904b57f` |
| parent | class | checkSinceForNonPublicApi | EXECUTED | `eb1e88d2bc4e2ddbd50ba525597f2648` |
| parent | relocation | checkBinaryCompatibility | EXECUTED | `034d84693a4a7ee33939eb0f2506e0a2` |
| parent | relocation | checkSinceForNonPublicApi | EXECUTED | `22f7addd99b733bd6caeb70fd2b198d5` |
| fix | producer | checkBinaryCompatibility | EXECUTED | `1c99c8ae821f841b736db9fc8501ea31` |
| fix | producer | checkSinceForNonPublicApi | EXECUTED | `7eb8b8396bc7e20106042bd9de62c5db` |
| fix | timestamp | checkBinaryCompatibility | FROM-CACHE | `1c99c8ae821f841b736db9fc8501ea31` |
| fix | timestamp | checkSinceForNonPublicApi | FROM-CACHE | `7eb8b8396bc7e20106042bd9de62c5db` |
| fix | class | checkBinaryCompatibility | EXECUTED | `41fe0383a2ab7be8a0e43a0979350a3d` |
| fix | class | checkSinceForNonPublicApi | EXECUTED | `3f9a6cc8c4f8f8e223ddff8b7d806bc9` |
| fix | relocation | checkBinaryCompatibility | EXECUTED | `f1f0e64df652c1403a7be35a362ecc35` |
| fix | relocation | checkSinceForNonPublicApi | EXECUTED | `fff9ecf1c1534afde2a53b889065a167` |

## What changed between trials

- **Timestamp.** Only the two timestamp fields in `org/gradle/build-receipt.properties` changed inside base-services. All class members were identical. For both tasks the controlled JAR occupied slot 46 (zero-based) in the 214 archives and the 334 classpath entries. The ordered fingerprints of all other inputs in those collections matched the producer.
- **Changed class.** The only changed member within base-services was `org/gradle/api/Action.class`, through its SourceFile attribute. Both tasks missed on both sides. The fingerprints of the other archives and classpath entries also changed, so this control demonstrates a miss in the actual build. Isolating the effect of that member alone would require freezing the downstream inputs.
- **Relocation.** The original controlled JAR, archive and classpath fingerprints were restored before comparing the moved checkout with its producer. Both tasks missed on both revisions. The binary compatibility report's bytes changed on each side. The non-public API report's bytes matched. An explanation of the key change requires per-property evidence.

## Receipts

The [machine record](cache-review.json) binds the plan, both pairs of job and output digests, and the Ivy nightly 9.9.0-20261024023353+0000. Gradle 9.9.0-milestone-2 ran with strict dependency verification, a closed repository view and the prepared Java 8u512, 17.0.21+9 and 25.0.5+8-LTS toolchains. The [reused readiness receipt](../../../../../../../readiness/receipts/2f1731b20a445d7f80efe1eaf2b92cb2ced7917da12970ee46b817493668e332.json) retains the source warnings for `ajax.googleapis.com/ajax/` and `services.gradle.org/distributions-snapshots/`. The host’s `python3 jobs/pipeline.py sources` records both as allowed on 2026-12-13 at 14:57:39 UTC.

| Pin | Job | Task data |
| --- | --- | --- |
| fix | [20261213-143500-backlog-13-architect-fix-0fd6cfa1](../../../../../../../results/2026/12/13/20261213-143500-backlog-13-architect-fix-0fd6cfa1/result.json) | [failed](../../../../../../../results/2026/12/13/20261213-143500-backlog-13-architect-fix-0fd6cfa1/outputs/verification/projects/gradle/gradle/39630/edc867e695aa0b086c1444f2d3c2cefbe32fccfb-bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55/assessments/backlog-13-v1/runs/20261213-143500-backlog-13-architect-fix-0fd6cfa1/result.json) |
| parent | [20261213-143500-backlog-13-architect-parent-90c328df](../../../../../../../results/2026/12/13/20261213-143500-backlog-13-architect-parent-90c328df/result.json) | [failed](../../../../../../../results/2026/12/13/20261213-143500-backlog-13-architect-parent-90c328df/outputs/verification/projects/gradle/gradle/39630/edc867e695aa0b086c1444f2d3c2cefbe32fccfb-bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55/assessments/backlog-13-v1/runs/20261213-143500-backlog-13-architect-parent-90c328df/result.json) |
| fix | [20261213-192255-backlog-13b-architec-fix-0fd6cfa1](../../../../../../../results/2026/12/13/20261213-192255-backlog-13b-architec-fix-0fd6cfa1/result.json) | [passed](runs/20261213-192255-backlog-13b-architec-fix-0fd6cfa1/result.json) |
| parent | [20261213-192255-backlog-13b-architec-parent-90c328df](../../../../../../../results/2026/12/13/20261213-192255-backlog-13b-architec-parent-90c328df/result.json) | [passed](runs/20261213-192255-backlog-13b-architec-parent-90c328df/result.json) |

Read the collected trials with `python3 jobs/pipeline.py report 20261213-143500-backlog-13-architect-fix-0fd6cfa1 20261213-143500-backlog-13-architect-parent-90c328df 20261213-192255-backlog-13b-architec-fix-0fd6cfa1 20261213-192255-backlog-13b-architec-parent-90c328df`.
