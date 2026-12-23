> **Retired (2026-12-23, change `uxzwwmzy`):** this page names `writer_signals_report.py`, which is no longer in the repository. See [`llm-dlc/retired.md#rendering-schedules`](../retired.md#rendering-schedules) for what replaced it and the last commit that has it.

# Maintenance operations

[Commission](../../briefs/accepted/maintenance-operations.md) · [Contract](../specification.md#maintenance-verification-grant) · [Pilot and rollback](#pilot-and-rollback) · [Limitations](#limits-and-retry-criteria)

**The private implementation is ready for watcher review.** The default leaves verification with the watcher. A disposable writer completed a readiness admission, runner start, collection and release with both watcher waits absent. Both canonical receipts passed their integrity checks. The operator still owns deployment, live delegation, backlog disposition and rollback.

## What changed

| Prepared revision | User-visible result |
| --- | --- |
| `844b000e7b1e` | Parent-aware project intake, a separately approved repair preview, literal tree batches and a replay of the reviewed landing. |
| `edad12ee950e` | `sync.py writer upcoming` from a private checkout. One expiring, owner-readable local generation with conditional forecasts and read-only inspection. |
| `602bdce3c184` | Both watcher paths share the same keeper. Scoped inventory, admission and release readback, operation recovery and delivery to the originating run. |
| `afb149ae213f` | Independent grants, bounded comparison history, one service owner, status, code preflight and controlled handover. |
| `997041fb0ad0` | Bounded intake and transfer passes, stable review windows, targeted metrics wakes and per-attempt timing. |
| `1ceb1beccad7` | Join structured batches and consumed setup identities, name the currently authorized actor and flush a stopped setup’s own batch independently. |

At kickoff the private parent was `2620fdbd`, which already included the queue-start recovery change. The default checkout had advanced to `60653ae3`. The queue had 14 entries, including concurrent setup and domain work. The maintenance process started at 08:33:11 UTC on December 15. Its implementation predates this heartbeat protocol. Its exact loaded digest was unavailable. No pane, model session or live operator setting was used as authority.

## Inspecting the work

From any colocated checkout, run these read-only commands. The identifiers below are examples.

```sh
python3 llm-dlc/tools/sync.py writer upcoming
python3 llm-dlc/tools/sync.py writer upcoming --json --attention --limit 8
python3 llm-dlc/tools/sync.py writer upcoming --brief sample
python3 llm-dlc/tools/sync.py writer upcoming --item 78b337ca3210
python3 llm-dlc/tools/sync.py writer verification status
```

An illustrative display with invented names follows.

```text
Observed 9s ago   Maintenance active   Polling watcher-only   Verification shadow
78b337ca3210  watcher       decision    sample                       batch settled, continuation due · 2 passed, 1 withheld
091b651b00d2  controller    running     library                      controller active · domain-land
12a0f34add95  watcher       scheduled   jobs/collection              oldest success deadline · in 360s
Omitted · waiting 3
Inspect with --item KEY
```

An old deadline, altered queue, stale job head or missing source changes what can safely be inferred. Inspect the indicated entry with `brief_queue.py intake show NAME`, job with `jobs/pipeline.py status ID` and `report ID`, or writer event with `sync.py writer status --event EVENT`. Run these Python scripts from their documented paths. The [briefs](../../.claude/skills/briefs/SKILL.md) and [run-status](../../.claude/skills/run-status/SKILL.md) lookup procedures use the view for orientation. They do not refresh it, acknowledge a decision or reserve the forecast. An uninitialized writer and an absent or unsafe cache return unknown. Removing the cache leaves every receipt intact.

## Evidence

### Baseline and input fidelity

`python3 -B llm-dlc/tools/writer_signals_report.py` reads the private ledger on a scratch copy. At 18:29 UTC, sequence 4,588 on `399be5273533` held 3,663 deliveries. Of these 3,528 were done, 54 pending, 72 waiting, two blocked and seven retrying. All 814 private transfers had settled. Of those, 318 had explicit empty bindings, one claim and zero verified items. Counts describe the observed snapshot. Claim counts cannot reconstruct historical reasons or completion times.

* The first-parent Git count over `fa5528cf..5ddd1601dd` reproduced 169 watcher collections, 329 direct result receipts, 95 single-result commits and 24 admissions covering 94 requests.
* The private inapplicable-trigger preview recognized all 57 public caller and four first-registration triggers from the original sample, plus ten later public callers. It preserved the real plan wait and both blocked Gradle receipts. Both earlier job waits had already moved on. The isolated replay restored the original distribution, retained the three real prerequisites and both blocks, and rejected a racing lease. A repeat disposition changed nothing. No repaired row earned a review.
* The separate operator preview found 18 launches, 17 wakes, 17 polls and 27 commands, with zero external effects. No live reconciliation was applied.
* `python3 -B llm-dlc/tools/maintenance_replay.py` reproduced finish-to-collection times of 369, 371, 412, 420 and 442 seconds, then 481–487 seconds for seven more jobs. Their first visibility, polling delay, contention and release times are unknown. The earlier aggregate delays cannot be attributed to the new keeper.

### Matched Git reads

On events 3,839–4,223 the same 334 candidate paths on 20 non-generated landings produced identical empty executable sets. The controls selected the same six of seven paths. The fixture also checked inventory agreement, spaces and wildcard characters, additions, removals, renames, both mode transitions, extensions, exclusions and a failing Git command.

| Method | Git processes | Total ms | First landing ms | p50 ms | p95 ms | Max ms | Positive control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| One literal path per tree | 668 | 1,144.59 | 4.66 | 12.53 | 382.52 | 399.85 | 14 calls, 19.23 ms |
| Up to 150 per tree | 40 | 82.05 | 3.20 | 3.94 | 5.59 | 6.01 | 2 calls, 2.66 ms |

These are tree lookups alone. A cold host cache was never forced.

### Agent reads

`python3 -B llm-dlc/tools/benchmark_upcoming.py` uses a separate colocated agent checkout, 4,000 synthetic jobs, 3,300 real SQLite delivery rows, independent counts, unchanged input boundaries and a pipeline tripwire. Each read launches the actual CLI in a fresh interpreter. On the five-slice revision the first read took 428.57 ms. The 100 warm reads took **184.82 ms p50, 214.43 ms p95, 247.82 ms maximum**. Default text was 1,051 bytes and JSON 10,015 bytes. There were zero pipeline calls per read. Two earlier 100-read samples had p95 values of 188.97 and 225.36 ms. A fourth run after the ownership correction took 350.38 ms cold and 174.20 / **197.37** / 211.66 ms warm (p50 / p95 / maximum), 1,051 text bytes and 10,016 JSON bytes. Its observer took 448 ms. The proposed 250 ms warm target and 32 KiB output target passed in all four samples.

The generation took 674 ms starting with a supplied job snapshot and occupied 5,447,680 bytes. Child CPU was 19.26 seconds across the cold, JSON and warm samples. The largest child used 65,776 KiB. A separate real full pipeline read took 8.52 seconds for 4,036 jobs and 10,002,475 bytes. These measurements separate pipeline collection from materialization and reader latency.

The independent read matched all 3,663 writer rows and five earliest gaps. A comparison against the real pipeline exposed structured batch identities and retained early-setup generations after consumption. The follow-up comparison on one input recovered all 1,438 batch identities with zero mismatches and no lost jobs. It linked 35 jobs to active briefs, up from 11. Twenty-two collected jobs lost a false generation alarm. Twenty became settled and two still reported unapplied outputs. A stopped setup marker is checked against its generation, leg and resubmissions even while another batch of the same owner runs.

The observer coalesces unchanged passes and checks the clock, deadlines and spool markers. A fixture changed the queue without a new writer event, crossed a lease expiry during idle and exposed a new finish on the next refresh. Two moving reads preserved the old generation. The 60-second fallback covers missed change hints. Sustained load, a slow pipeline and simultaneous changes can exceed two 15-second ticks. The displayed age and degraded state remain relevant.

### Watcher absence, recovery and cost

`python3 -B llm-dlc/tools/rehearse_keeper.py` installed a clean disposable jj repository, local writer and isolated home. Generation 1 shadow proposed a resolution and produced zero effects. Generation 2 executed with the two watcher waits withheld. A stand-in pipeline and runner performed one resolution, one scoped start, one collection and one staged release. The real `sync.py commit` wrote exactly two canonical receipts. Independent Git readback, both integrity checks, foreign keys and replay passed. Generation 3 restored watcher ownership. The old grant was refused and the owner read its notice exactly once. No model was started. Other delivery handlers and the display refresh were disabled for this experiment.

On the prepared revision the two active passes took 1.518 and 1.764 seconds. The urgent result reached the collector on the first pass after visibility. Workspace lock waits were 0.032 and 0.042 ms. The initial decisions took 52.43 and 51.75 ms. Resolution and collection effects took 1.266 and 1.627 seconds, including admission. The instrumented replay separates first visibility, collection, admission and release below. A live release-latency sample is unavailable. These two passes do not estimate a production percentile.

After the ownership correction, a timed replay recorded 99.4 ms from finish to first visibility and 127.3 ms from visibility to the collection call, within the 15-second interval. Resolution admission and readback took 1.282 s. The stand-in collection took 25.0 ms, real collection admission and readback took 1.140 s, and the release check took 23.9 ms. Seven stand-in views across shadow, execution and the idempotence check took 158 ms in total. Neither wait was called before rollback.

`python3 -B llm-dlc/tools/benchmark_keeper.py` alternates independent, equally provisioned watcher and service fixtures. Each has one urgent and two ordinary completions. All passes read two pipeline snapshots and checked all three committed receipts. The commit stand-in uses real jj. This comparison excludes canonical admission, upload and release. Five warm samples per mode make p95 equal to the maximum. Peak process RSS was 37,124 KiB.

| Stage in ms | Watcher first / p50 / p95 | Service first / p50 / p95 |
| --- | ---: | ---: |
| First observation | 43.98 / 32.95 / 39.79 | 30.47 / 31.57 / 39.16 |
| Workspace lock wait | 2.91 / 0.07 / 0.09 | 4.00 / 0.08 / 7.97 |
| Decision with reread | 27.39 / 21.32 / 27.66 | 26.87 / 23.41 / 24.52 |
| Admission and readback | 194.71 / 182.37 / 204.43 | 161.01 / 190.20 / 217.20 |
| CPU | 206.86 / 173.79 / 187.41 | 171.45 / 176.92 / 188.47 |
| Total elapsed | 368.25 / 349.87 / 366.34 | 314.14 / 329.30 / 361.08 |

`python3 -B llm-dlc/tools/benchmark_maintenance.py` compares repeated one-item calls and one bounded loop with identical handlers, leases and metric waits in isolated writers. Each arm has one initial and five warm samples. The slow archive is a stand-in with a 25 ms delay and a withheld upload after assembly. Largest arm RSS was 41,548 KiB.

| Shape | Single calls first / p50 / max ms | Bounded loop first / p50 / max ms | Median CPU ms | Git calls | Median writer lock occupancy ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quiet | 42.97 / 5.93 / 14.86 | 52.09 / 6.10 / 6.97 | 6.30 → 6.41 | 4 → 4 | 2.60 → 2.79 |
| 70 empty bindings | 2,851 / 2,657 / 2,865 | 1,284 / 1,156 / 1,429 | 577 → 233 | 320 → 131 | 182.16 → 3.20 |
| Slow and retry | 282.92 / 254.73 / 275.58 | 153.61 / 159.10 / 165.84 | 59.95 → 26.92 | 30 → 15 | 18.64 → 2.84 |

A repeat with the five-second yield budget took 2,570 versus 1,246 ms median for the burst. Median lock occupancy was 188.61 versus 3.52 ms. Slow-retry medians were 266 and 158 ms. Both burst arms settled 64 and left six. Both slow arms settled five, retried one and left six untouched. Each claim and receipt was checked independently. Only the two dependent metrics waits woke. Other backoff and the oldest uncovered deadline survived. With an initial age of 30 seconds, median oldest remaining eligible age was 32.69 versus 31.17 seconds for the burst and 30.27 versus 30.18 for the slow case. Quiet had no eligible work. These figures exclude queue inspection and unrelated projections.

### Reviewed landing and family turn

The landing rehearsal used the exact brief texts from base `96e43184`, line `7dc3c4ca` and reviewed head `3669cfe8`. It used the saved `76e5505d` resolution solely as an expected output. A moving line forced a linked attempt. A simulated lost reply and two further calls returned one receipt with the exact reviewed parent. All three run records, eleven applied events, two annotations and three changelog entries survived byte for byte. A different reviewed head was refused. Changed definitions and conflicting event IDs are covered by the durable-brief suite.

The already landed queue-start recovery kept the live workspace obstruction until admission, then made the next start eligible without changing its generation. The parked interruption controls retain the original turn on a live controller, held lock, uncommitted edit or missing terminal evidence. They preserve an unrelated settings failure and a queue hold. The replay supported retaining that bounded recovery. The current immutable event union handles the observed conflict. Separate delivery files could reduce textual overlap but would need a pinned manifest, causal ordering and the same reviewed-head check. No new landing or family-turn authority was introduced.

## Pilot and rollback

The commands below describe **operator actions after watcher review and admission**. Run from integration. Each grant replaces the previous list. No polling change is part of the pilot.

1. **Inspect the admitted line.** Confirm the installation, preserve any checkout edits and make sure only one maintenance service owns the checkout. Restart the old worker on the admitted code. Verify loaded and admitted digests, heartbeat, queue visibility, fresh cache and the first unsettled delivery for each consumer. Check that the selected mode is `watcher`. Unexplained missing evidence stops rollout.
2. **Inspect historical triggers separately.** Compare `python3 llm-dlc/tools/sync.py writer reconcile-backlog --dry-run` with `python3 llm-dlc/tools/sync.py writer reconcile-backlog --non-cases --dry-run`. Keep the plan wait, missing receipts and actual failures. Only a person at their terminal can approve the latter exact preview with `python3 llm-dlc/tools/sync.py writer reconcile-backlog --non-cases --approve-plan SHA256`. Any intervening selection change requires another preview. Confirm a second preview is empty. Historical repair is optional and was exercised only on fixtures.
3. **Shadow one entire setup plus an idle interval.** Run `python3 llm-dlc/tools/sync.py writer verification shadow`. Both watcher paths continue normally. Inspect `python3 llm-dlc/tools/sync.py writer verification status` during the setup. Record the matched, shadow-only and watcher-only proposal digests and outcome reasons before the 128-observation window rolls over. Explain every difference against scope, attempts, timing and actual receipts. Count real watcher wakeups and decisions. Require no missing urgent finish and no unauthorized mutation before proceeding.
4. **Enable one operation at a time.** Start with `python3 llm-dlc/tools/sync.py writer verification execute --action collect`. Verify one admission and release per frozen inventory, a timely origin notice, retained failed hooks and unchanged ordinary deadlines. Add `--action resolve` on the next selection after checking one exact admission per key and real skips. Only after confirming the family, drain and resource gates, select all three with `python3 llm-dlc/tools/sync.py writer verification execute --action collect --action resolve --action runner`. Check one repository runner, no replacement for uncertain starts and no controller launches. Inspect the exact setup batch after a watcher absence. The watcher chooses its continuation.
5. **Stop on an unexplained mismatch, stale owner, failed integrity check or missed decision.** Run `python3 llm-dlc/tools/sync.py writer verification watcher` to fence the old grant after the current workspace operation. Reopen `writer verification status`, `writer upcoming --attention`, `writer receipt SUBMISSION` and `writer status --event EVENT` through `sync.py`. Compare `python3 jobs/pipeline.py status JOB` and `python3 jobs/pipeline.py report JOB` with the retained attempt. Use the ordinary `single_run.py wait RUN` or `brief_queue.py watch` path. The operator verifies any ambiguous operation before replacement. Keep conflicting files and staged receipts intact.
6. **Handover is separately optional.** The initial service is `python3 llm-dlc/tools/sync.py writer serve maintenance`. Enable `--handover` only after verifying a clean settled boundary and a compatible fresh interpreter. The service permits one controlled replacement per invocation. A dirty checkout, incompatible implementation, failed preflight or second required replacement needs a manual restart on known admitted code. Review blocked deliveries separately. Never reopen them merely because a process restarted.

## Limits and retry criteria

* A scoped runner accepts only its original IDs. New work outside those IDs awaits its exit. The keeper reports the scope constraint. An operator can inspect the current runner and staged attempts. A nudge cannot expand that authority.
* A request with mixed unauthorized consumers, a stopped owner or an absent generation stays with its responsible watcher. An uncommitted shared index can also block collection. Retry after proving ownership and reconciling the exact index or receipt. Preserve the existing 30-minute window for ordinary successes.
* A cut before a command reports its immutable inventory can leave work visible without a qualifying receipt. Inspect the exact written operation, submission and current tree. An expired time alone never establishes that an effect did not run. Unknown ownership, unreadable queue state or changed inputs require a new observation.
* The old service provided no loaded-code digest. The live enablement, full setup shadow comparison, real external storage delays, supervised process replacement and host-level rollback remain operator exercises. The fresh interpreter test used real source files. The replacement and failure controls injected a stand-in for process replacement.
* The private display and local comparison history are disposable. A deadline crossing between refreshes may require checking the authoritative tool. The benchmark checks filtered projections and dispatch policy on fixtures. It cannot predict later human decisions, actual host capacity or future arrival order.

## Verification record

The three reported watcher failures reproduced before refactoring. The initial broad test run exposed a direct fixture queue write and an alert from an absent pipeline in agent-only test checkouts. The benchmark now uses the queue store. The affected checkouts provide a healthy empty pipeline. The watcher still reports an unavailable pipeline. A first private watcher test observed an intermediate version of a helper during preparation. It passed after the helper was present. The clean rerun on `997041fb0ad0` with `python3 lib/tools/test_costs.py run --changed --from 2620fdbd --python-jobs 7` passed **2,834 tests in 159 suites**, with zero skips. Test-cost lint passed.

The ownership follow-up passed **153 of 153 affected suites**. Of those, 152 passed cleanly with 2,701 tests. The eleven publication-guard tests needed one verified retry. A separate run reproduced the preview-directory refusal when a temporary parent carried a checkout marker. All eleven passed together under a fresh private temporary directory outside every checkout. No publication guard was relaxed. The setup and owner fixtures and the isolated canonical rehearsal passed again.

The [review fixtures](../tools/test_writer_review.py) and [historical preview](../tools/test_writer_backlog.py) cover late jobs, disjoint same-plan arrivals, refusal to drop older receipts, release and variant folders, support-file deletion and re-registration. [Watcher tests](../tools/test_queue_keeping.py) inject resolver and commit failure, hook errors, racing edits, denied grants, concurrent collection, held families, lost admission, spawn and release replies, and a decision clearing and recurring. [Service tests](../tools/test_writer_maintenance.py) cover shadow, rollback, generation change, a competing owner, dirty modules, control movement and fresh interpreter preflight. [Observer tests](../tools/test_writer_upcoming.py) cover holds, priority, resource limits, dead letters, stale markers, leases, unavailable sources, permission changes, clock reversal, restore and atomic publication.

## Stopping point

The private work is implemented and tested for review. The watcher owns admission, landing and subsequent phase decisions. The live service, queue, operator settings and historical ledger were left unchanged by the implementation. No proof was run or retried. The remaining rollout decisions and the evidence for each are listed above.
