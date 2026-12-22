> **Retired (2026-12-22, change `workkupu`):** this page names `whole-brief.md`, which is no longer in the repository. See [`llm-dlc/retired.md#whole-brief-mode`](../retired.md#whole-brief-mode) for what replaced it and the last commit that has it.

# 19 · Setup hardening results

On 13 December 2026, Commons Text #770 produced the same four JARs, ordered dependencies and 886 offline tests in two jobs instead of four. Runner wall time fell **49.8%** and CPU time **49.8%** on that comparison. Reusing two previous Commons Text receipts required one shared pin and **no builds**. Jackson Core #1769 could read the two files already built for #1772.

[Brief](19-setup-hardening.md) · [Architecture](../../ARCHITECTURE.md) · [Job procedure](../../jobs/README.md) · [Profiles](../../jobs/profiles/README.md) · [Setup skill](../../.agents/skills/run-setup/SKILL.md) · [Findings](../../verification/findings.md)

## Revisions and checks

The starting checkout and `develop@origin` both named `0a544a22bda15f08147b15e220226729c989e65c`. The initial review found the earlier wrapper selection and numeric ordering, old Gradle guard, reactor filter, tool override, public runtime check, single-case records, superseded-job and watcher handling, held trees, Lean relocation, gRPC pins and Brief 17 foundation on that line. This work builds on those changes. Provider stops were outside the commission.

Each row passed `python3 lib/tools/test_costs.py lint` and `python3 lib/tools/test_costs.py run --changed` with zero skips. Counts are per run. The suites overlap.

| Change | Worker commit | Passing tests / targets | Run |
|---|---|---:|---|
| 1. Resolution, reassessment, source and test evidence | `c2cfb292f9a78b87c7e0d963dbfdd077de4edae3` | 2,490 / 131 | `9c0db5ee92464d4c9f71cdcdd1dc5c73` |
| 2. Receipt reuse, build templates and JDKs | `b6b0a86fcb72f8beb646f925fc03ba9d638ec566` | 2,492 / 130 | `4c316c6701f341a0878ced3ed7b53ef1` |
| 3. Repository door, offline rounds and diagnostics | `95db598b52a90972adc40e33a8a34fc270e11344` | 2,384 / 124 | `6cf314a746ef4852995d9ef009f82c58` |
| 4. Profiles, rebuilds, scheduling and whole-brief setup | `56b92728c6ab3b414659df7821e9f0e23f179a86` | 2,393 / 125 | `53509469123c4dd0bf8fc24b24e6f027` |

These are the exact revisions submitted for product review. The watcher admits the phase after the worker stops. A landing SHA on `develop` is therefore pending. Each submitted change passed the [writer](../../ARCHITECTURE.md) integrity check against its own parent and captured session cut. The separate workspace trace check reported missing log copies and generated pages for this session, with no warnings for a person. Recheck those outputs after admission, private transfer and metrics rendering.

## Workloads

### Four queued jobs

The collector's `jobs/pipeline.py report` returned four passes. Seconds below come from `wallSeconds` and `timing.cpuSeconds` in each collected result. Wall figures sum runner time across jobs. They exclude queue delay and time spent preparing a submission.

| Job | Result | Wall s | CPU s |
|---|---|---:|---:|
| [`20261213-202500-setup-19-text-pin-pin-00f5b21d`](../../verification/results/2026/12/13/20261213-202500-setup-19-text-pin-pin-00f5b21d/result.json) | Pinned #770 | 14 | 0.4 |
| [`20261213-210921-resolve-f0c5d25a4fea-pr-770-build-the-ja`](../../verification/results/2026/12/13/20261213-210921-resolve-f0c5d25a4fea-pr-770-build-the-ja/result.json) | One fetch and one offline round, 886 tests | 151 | 157.3 |
| [`20261213-202500-setup-19-text-pr-770-landed-tests-80e55d8e`](../../verification/results/2026/12/13/20261213-202500-setup-19-text-pr-770-landed-tests-80e55d8e/result.json) | Fix, parent and transplant passed, seven outputs | 153 | 124.0 |
| [`20261213-205300-setup-19-reuse-pin-pin-c8bec735`](../../verification/results/2026/12/13/20261213-205300-setup-19-reuse-pin-pin-c8bec735/result.json) | Pinned both previous pairs for reuse | 17 | 0.5 |

**Total** was 335 s wall and 282.2 s CPU including both pins. Two bounded waits returned while work was queued or waiting for resolution. The original jobs finished without resubmission. The live build exercised slice 2. The later door and estimate changes have separate fixture evidence.

### What changed at the same pins

| Comparison | Historical work | This run | Evidence |
|---|---|---|---|
| [Commons Text #770](../../verification/setups/pr-commons-text-770-f21c1d94a919/setup-record.md), landed tests and attached test JAR | Two resolutions and two consumers, 605 s wall / 560.2 s CPU | One resolution and one consumer, 304 s / 281.3 s | [New record](../../verification/setups/setup-19-text/setup-record.md) and [offline receipt](../../verification/readiness/receipts/f0c5d25a4fea546a27ddaf7ab78e4fa23c65c5d7dcabf85196e1ed27a920e041.json). Both sides use the same original commits. Both figures exclude pins and the separate historical caller job. |
| [#768](../../verification/setups/pr-commons-text-768-6142adec02c9/setup-record.md) and #770, previous landed tests | Four jobs, 623 s / 494.2 s | Two hits, zero new task or resolver rows, 0 s / 0 s of builds. Shared pin cost 17 s / 0.5 s. | The [new lock](../../verification/setups/setup-19-reuse/input-lock.json) and [record](../../verification/setups/setup-19-reuse/setup-record.md) retain the original evidence of 4 tests on #768 and 886 on #770. Both role handoffs verified the original jobs and two artifact inventories each. No prose judgments were needed. |
| Jackson Core [#1772](../../verification/setups/pr-jackson-core-1772-bce355eb3961/setup-record.md) → [#1769](../../verification/setups/pr-jackson-core-1769-eeec870d9d0e/setup-record.md) | Producer 105 s / 51.9 s. The same BOM cost another 101 s / 48.0 s across two jobs. | One verified tree reused. Zero duplicate rebuild jobs and 0 s of new runner work for that input. | Offline replay with the original pins and retained tree. The second plan still needs its own landed tests and caller runtime. Neither PR was re-proved. |

**Artifact comparison.** The [combined request](../../verification/setups/setup-19-text/request.json) kept `attachedClassifiers=["tests"]`, runtime and test scopes, and both effective POMs. The old attached-script inventories were read against their consumer output digests. For both sides the new offline inventories and consumer JARs matched the old SHA-256 values, including 191 main and 192 test members per side. The ordered coordinate and digest pairs matched the old runtime receipt for one dependency and the attached task for 32 test dependencies. `jobs/classpath.py` reconstructed three runtime entries and 34 test entries with both own archives. The original and new offline test counts were each 886. Each recorded POM digest matched its output and both files parsed as Maven projects.

**Rebuild identity.** The historical receipts [`dab9ccad2008`](../../verification/readiness/receipts/dab9ccad20083162a7e1adf34d21bb8b8c26dd75d096b73767956083ad7af0dc.json) and [`c949cd2e5722`](../../verification/readiness/receipts/c949cd2e5722a80b8a6fbbd1c91d26b6fb602029e714c44a5a7a06be05d04c99.json) both named `jackson-bom` commit `204a5f43292dd0405aaad0955fbc8be80ef6dfe3` and tree `0dc36e0de6b1e26f9d6fe48f3a80b752265f378606b9b2bbdf013803e92ccd4f` (two files, 36,818 bytes). Replanning both from their locked JDKs with `template.rebuild_task` and `setup.operation_of` gave `bf30eaa087f01d249e0032e9104ad7c691cb35eef9472b7537fdaa60c046f621` twice. To check compatibility with historical receipts separately, the replay passed #1772's reference through `verified_reuse` against #1769's lock in memory, then `planned` and `tasks_manifest`. Only `pr-1769-landed-tests` and `pr-1769-caller-runtime` remained. No historical lock or script changed.

### Setup sessions

The [merge-intake round results](rounds/in-the-loop-merge-intake-hardening-2/) report turns and spend per execution. The queue's assembly ledger counts admissions per run. These counts refer to whole setups, while the timings above refer only to the named jobs.

| Setup | Historical legs / turns | What was measured now |
|---|---:|---|
| #770 packaged-caller reassessment, `14083ddc97d3` | 1 / 3, $1.750958 | 0 / 0. The dispatcher's reuse function checked all three passing task receipts, rendered the expected page, preserved the shared request bytes and reached domain admission. The replay redirected writes to temporary storage and intercepted commit, log and session launch. With the scoped queue data already loaded it took 0.123 s, including an independent check of the original handoff. |
| #770 and #768 original setups | 1 / 3 and 2 / 7 | One shared request, two verified receipt hits, zero separate setup agents. |
| #1772 and #1769 original setups | 2 / 9 and 3 / 9 | The offline planner required no setup session for the BOM cache lookup. |

The product session itself prepared the new requests. Only the reassessment replay measured the end-to-end decision to skip a session. The other two comparisons establish build reuse and do not estimate savings in authoring turns or cost.

## Verification by workstream

The [regression suite](../../jobs/test_setup_hardening.py) covers the dispatch and template boundaries. The linked fixtures below also run the pipeline against local repositories, controlled services or simulated tools. The real runner measurements are confined to the workloads above.

| Brief item | Change and evidence |
|---|---|
| 1.1 Resolution and resubmission | The J14-shaped fixture has an old request, a newer active request and a superseded one. Resolution picks the newer active commit and stamps its format. `--source` must contain the operation. Resubmission keeps that commit unless `--refresh-source` is explicit. |
| 1.2 Reassessment | Expansion skips reused cases. The request stayed byte-identical, the worker saw the two batch maps and the original routing file, and a new judgment went to the assessment. A failed handoff still takes the normal setup path. The live-record replay caught an extra `-brief` suffix in generated child entries. The corrected code uses the same setup page convention as a normal run and requires passing task receipts. |
| 1.3 Mirrors | The request generator chose an existing flat mirror and the nested alternative, preserving `FasterXML` from the forge response. The test checks the request itself. |
| 1.4 Profile ownership | Setup writes a structured `profile-proposal.json`. The skill, setup prompt, profile guide and landing rules leave changes to shared code with the product phase. The regression loads a valid proposal, refuses an invalid base and checks both allowed and forbidden landing paths. [Profile tests](../../jobs/test_template.py) cover promoted files. |
| 1.5 Release identity | [One parser](../../jobs/jdk.py) supplies pinning, templating, task execution and environment qualification. The fixture covers `1.8.0_512`, `1.8.0_512-b07`, `8u512-b07` and `21.0.13+9-LTS`, and malformed evidence now has a named blocker. |
| 1.6 Test evidence and repeated pins | [Setup tests](../../jobs/test_setup.py) run a two-step task with two one-test reports and one minimum of two. Relative globs use the task output. [Readiness tests](../../jobs/test_readiness.py) accept the allowed failing parent with a passing fix and reject the unqualified combined reports. A new expected-failure list can reuse only matching observed results. A second warm pin keeps an unanswered source visible. |
| 1.7 Storage and isolation | Routed tree reads, held JDKs, disk checks and grants use the configured storage view. The retained-tree fixture resolves a virtual path. The sandbox exposes the installed `jj` executable. Operations must declare the repository and any Git alternates they read. |
| 2A Receipts and rebuilds | Digest, role, repository, revision, tool and JDK mutations are rejected. The sibling replay above and [rebuild tests](../../jobs/test_rebuild.py) check one shared key, revision and recipe changes, tree verification instead of a second install, and a missing retained tree. An unrelated branch edit and a comment in the fixture leave the other mode's digest unchanged. Exact-source tasks have a digest too. A local mirror resolves a release tag and a dated branch tip. |
| 2B Task modes | The live #770 build replaced a standalone classifier script and verified runtime and test scopes. Fixtures exercise opting `japicmp` back in while `revapi` stays skipped, per-side SNAPSHOT consumer installation and synthetic resolution, named and detached Gradle configurations, custom integration tasks and Maven Failsafe selection. The [task tests](../../jobs/test_case_task.py) cover packaging and binding. Checks include BOM inheritance, empty archives, safe Gradle extraction, JDK 8 code and subproject wrapper lookup. Historical setup scripts remain in place for replay. |
| 2C JDKs | A synthetic publisher archive must match its checksum, release and tree before automatic promotion. Two IDs can select different patches of JDK 17 and a compatible feature can choose its own launcher. [Role checks](../tools/test_project_plan.py) prefer the build when it fits, reject ambiguity and check the vendor. Toolchains preserve the actual vendor and spell Java 8 as `1.8`. |
| 2D Door and readiness | [Door fixtures](../../jobs/test_door.py) hold an upstream request open. A cache hit and an unrelated path both complete within the 0.5 s test bound, and a second request for the same file causes no second download. Host pacing stays in force. Parent metadata is reachable. Three unvouched misses yield three URLs in one offline round. [Vouching checks](../../jobs/test_door_vouching.py) cover the URL boundary. |
| 2D Scratch and errors | Gradle keeps checked distributions and selected build-logic entries. Lock files and project outputs are discarded. Offline access remains closed. The tests cover checksum formats, CDN policy, Maven miss cleanup, and specific toolchain, zero-test, missing-JAR, zero-changed-class, missing-classpath, out-of-memory (137) and timeout (124) outcomes. No live Gradle cache speedup or fleet-wide failure reduction was measured. |
| 3.1 Profiles | 22 → 37 files. All 37 pass `profile_problems`. Targeted checks selected the H2 Surefire bridge and five Reactor branch or version inputs selected JDK 8, 17 or 21 as expected. Negative fixtures reject malformed predicates, feature versions, base paths, tasks, scopes and input repositories. [Profiles](../../jobs/profiles/README.md) now include nine Commons repositories, Flink, Jackson Dataformats Binary, jsoup, Parquet, Maven and Ratis. The updates cover Gradle, Reactor, H2, JSON-java and Jackson Core and Databind. Validation does not establish a live build for every version. |
| 3.2 Expansion and rebuilding | [Plan tests](../../jobs/test_plan_tasks.py) check reuse through recorded `serves` mappings, role coverage and preservation of case tools and operation settings. Rebuild fixtures check CI-friendly versions, inherited door settings and toolchains, a Maven install, and a stand-in Gradle wrapper publishing to a private Maven repository. [Archive](../../jobs/test_archives.py) and [classpath](../../jobs/test_classpath.py) tests cover equal and conflicting duplicate entries, versionless archives and dependency name collisions. |
| 3.3 Estimates and history | Warm pins use 512 MiB and 1–2 minutes. Cold or large batches retain more headroom. The pipeline fixture exposed a 1.5 GiB limit that prevented admission on a 1 GiB runner. A 1 GiB warm limit passed both the successful and blocked-pin paths. A new job snapshot matched `pins.json` byte for byte. Older pin outputs still use their collector digest. A stale queue fixture rejects a different job and preserves a failure. All three real task rows were read as collected and passed. |
| 3.4 Whole briefs | The [whole-brief procedure](../whole-brief.md) uses one manifest per stage of setup. The [Brief 17 rehearsal](../tools/test_brief_batch.py) bound two positions to a single manifest, seeded profile sources, selected Codex and checked the attempt at 181 s in the queue, 1 s running and 181 s running. Only the last expired. Handoff comparison follows the participating tasks. No provider session was launched. Initial failures exposed a missing client setting in durable briefs and the queue defaults display. The setting now round-trips. The version-1 replay records only the extra displayed default and the historical baseline is unchanged. |

The pin calibration used 72 passed pin results from 1–13 December before this run. Median wall time was 16 s and median peak memory 274.4 MiB. The 90th percentiles were 36.9 s and 1,350.3 MiB. Seven historical rebuild resolutions had medians of 64 s and 884.7 MiB. Rebuilds start at 2 GiB and five minutes. Explicit resource settings still take precedence.

## Finding disposition and remaining decisions

- **VF-086 and VF-112 closed.** The two-step and allowed-parent tests show that the jobs and readiness checks agree. **VF-076 closed** on the recorded Maven #12237 domain request. Its missing XML provider was resolved in one fetch and one offline run. The waiting job and both later users passed. The [register](../../verification/findings.md) links all four results.
- **VF-102 has a verified code fix.** The five historical grants still require a person's decision for the GitHub organization paths `xerial`, `grpc`, `gradle`, `netty` and `micronaut-projects`. The old pin had already dropped those proposals, so an empty current list cannot settle them. No grants were made.
- **VF-104 item 8** is addressed for Maven and Gradle. A real Gradle publication was outside the live comparison. Ant, Lean and other ecosystems still need dedicated tasks. **VF-070** remains a register with additional evidence for items 11 and 12. **VF-097** remains open for the decisions on partial locks (16) and disregarding build-stamp differences (18). This change permits neither.
- Product review and admission to `develop` belong to the watcher. This run submitted setup work only. No proof failed. The worker made no checkpoint, push or promotion.
