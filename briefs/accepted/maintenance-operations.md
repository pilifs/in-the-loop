---
format: durable-brief/v1
briefId: maintenance-operations
revision: 3
definitionSha256: 590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185
predecessor: b963ea0f4f1e6fa48378533cd7ffb67ad5e2e01ec328490d10ac8e8705662910
recordKind: runnable
---

# Give the maintenance writer routine queue work and a live view of what comes next

## Outcome

An agent in a private workspace can see what is running, what could go next, what it depends on and who can unblock it. The watcher can leave a setup waiting for jobs, come back later and find the exact batch settled, the results accounted for and any decision still waiting. With operator opt-in, the existing maintenance service keeps authorized verification work moving between watcher calls.

Use `main:12` and `main:0` as names for the maintenance process and watcher roles on the pilot host. Neither a pane number nor a live model session is a dependency. Preserve a working watcher-only installation throughout.

**Delivery order**

| Slice | What a user gains | Gate before moving on |
| --- | --- | --- |
| 1. Correct the inputs | Fewer false waits and reliable script detection | Real late registrations and executable changes survive replay |
| 2. Show the work | A private, read-only list of upcoming work and exceptions | Independent checks agree with queue, jobs and writer receipts |
| 3. Unify job handling | Both watcher commands report the same action, failure or decision | Recovery and contention tests pass with service execution off |
| 4. Delegate routine actions | Work progresses through a watcher absence without a second dispatcher | Shadow comparison, isolated cutover and rollback pass |
| 5. Keep it operable | Bounded work, visible health and safe code handover | Loaded and admitted code agree or the watcher gets one actionable warning |

Deliver slices independently on the private line. Build the view and the common job handling before opting any service into execution. An implementation run exercises that transition only on an isolated writer.

## Evidence and baseline

[The December 13 pilot][pilot] settled seven deliveries for a new admission within 50 seconds. [Brief 21][hardening] subsequently tested recovery, scoped launches, parked intake and staged evidence. [The December 15 batching change][roll] grouped ready reviews and moved ordinary successful collection and [metrics][batching] to separate 30-minute windows. Preserve those changes. Check current HEAD, concurrent briefs and the running version at kickoff. Earlier retries cannot establish a regression in the new scheduler.

### Where the watcher still carries the work

* On the first-parent path from [the pilot revision][since] exclusive to [5ddd1601dd][pin] inclusive, 169 watcher-attributed collections recorded 329 top-level job results. Of those commits, 95 held one result. A further 24 watcher-attributed commits admitted 94 readiness requests. Reproduce with first-parent subjects and attribution in the commit bodies, counting only direct `result.json` receipts at flat or date-sharded job roots. This measures operations. A single watcher turn can perform many of them.
* After batching, the [one-result][r1] and [four-result][r2] commits for five readiness resolutions show 369–442 seconds from `finishedAt` to `collected.at`. Another seven resolutions in local commit `47f411d16a` took 481–487 seconds. [Resolution results qualify for immediate collection][delay]. The timestamps include time before a result becomes visible to a keeper. Measure visibility, decision, lock wait, admission and release separately before attributing delay.
* [Spring Batch setup decisions D001–D003][spring] illustrate three stops for different sets of outstanding jobs. One settled batch can matter while other work continues. Reproduce this shape with a stopped setup, an unrelated active job and a withheld result.
* A single read on December 15 at 14:10 UTC returned 4,004 jobs in 9,905,938 bytes in 7.28 seconds from `jobs/pipeline.py view`. [Intake list][intake] took 0.22 seconds for 14 queue rows and 7,153 bytes. They answer different questions. Keep the existing queue summary and add the missing dependencies, writer state and owner decisions without making every reader rebuild job history.

### What the writer could tell us

These are aggregate observations from the local writer on 2026-12-15, around 14:07–14:10 UTC. Recheck them read-only. The private ledger changes continuously. Do not commit a copy or expect a public clone to have it.

| Observation | Implication |
| --- | --- |
| At event sequence 4,235, 3,236 of 3,362 deliveries were done. Of 205 review intakes, 139 were done, 64 waiting and two blocked at 20 tries. | A total outstanding count hides the important differences. Show the earliest gap and actionable failures even when later work succeeds. |
| Reading the comparison schema at each waiting event's revision found 57 [public caller][compare] and four [first-registration][reg] records of type `public-comparison/v1`. One real project awaited a plan and two jobs awaited a comparison. | 61 waiting events describe supporting files. [Scheduling][projections] treats every matching filename as a project. [Intake][reviews] then waits for a sibling that need never exist. |
| At `70d6e48af863`, `python3 llm-dlc/tools/sync.py writer reconcile-backlog --dry-run` found 18 launch, 17 wake and 17 poll deliveries plus 27 commands with evidence of redundancy. It preserved two launches, five commands and all 66 open intakes. | Keep potential reconciliation, normal waits and active failures distinct. The 52 deliveries belong to operator consumers. The preview performed zero external actions. |
| Through local `2a5431d163`, all 754 private transfers had settled. 307 had empty binding lists, verified zero items and took one claim each. | Reduce overhead for proven empty transfers. Keep a receipt for each one. |

Use [the metrics observer][metrics] as a pattern for aggregate measurements. Join deliveries to typed events by ID in one read snapshot, validate source paths at the event revision and group by consumer, state and reason code. Current `tries` counts claims. Settlement overwrites detail, so earlier causes and exact completion times can be unknown.

## 1. Fix the signals before ranking work

**Review intake.** Classify changes on the admitted tree using the registration schema and [project_pr.folder][folder]. A caller comparison or preserved first registration may affect its parent under existing input rules. It must never create a second case just because of its basename. Keep changes to candidate pages independent. Preserve valid assessments, variants, releases, unresolved registrations, plan-first and job-first arrivals, deletions and re-registration. On ambiguous input expose the reason and retain the evidence.

For old rows, extend the [existing guarded preview][backlog] with a separate, explicit disposition for a proven non-case trigger. Require the original event, revision, file identity, supporting schema and parent relationship. Recheck the current tree, selection, writer generation and lease under lock before any approved apply. Keep immutable history, record why the trigger was inapplicable and make a second pass a no-op. Never count this as a published review. Do not lump it into automatic operator backlog cleanup.

Test that the [held RxJava assessment][hold] and two jobs awaiting comparison remain pending. For [Gradle #39630][gradle] both blocked intakes lacked exact coverage by the selected review. Reproduce disjoint same-plan arrivals and report the missing receipt to the owner. Preserve the [refusal to drop earlier receipts][register]. A newer file, a matching case name or a completed command alone cannot clear the block.

**Script detection.** [The current predicate][projections] calls `startswith("100755 ")` on [bytes][checks] and swallows the exception. A stand-in returning an executable Git entry reproduced `False`. Read both trees in bounded literal, NUL-delimited batches. Surface Git failures. Compare with [the inventory rules][inventory] for executable-only additions, removals, renames, mode changes, spaces, `.py` and `.sh` files and excluded job/result paths.

A read-only replay over landing events 3,839–4,223 inclusive skipped generated projections and tested 334 paths on 20 landings. Individual checks made 668 Git calls in 1.031 seconds. Grouping up to 150 paths per tree made 40 calls in 0.067 seconds. Neither found executables on that sample. Repeat on matched inputs with positive controls and report process count and timings separately from full maintenance latency.

## 2. Materialize a private, read-only work list

Provide a small human summary and versioned JSON through one supported command such as `python3 llm-dlc/tools/sync.py writer upcoming`. Support filters for brief, run, job, consumer and attention, with a limit, stable order and a way to inspect a single item. Resolve the default watcher checkout from a colocated workspace. Document a safe fallback for an uninitialized writer or missing cache.

The default answer should fit on a terminal screen. Put decisions and overdue work first, then current activity, the next eligible work and timed waits. Include the number omitted in each group. A sample using invented names follows.

~~~text
Observed 12s ago   Maintenance active   Polling watcher-only
Needs watcher   data-setup     batch A settled, 4 passed, 1 withheld   inspect withheld job
Running         batch-check    2 of 4 jobs active, 2 finished
Preparing       boot           setup ready, domain awaits family turn
Up next         word-library   domain eligible after data lands, subject to capacity
Due in 6m       collection     3 successes, deadline set by oldest finish
Waiting         review         2 receipts await canonical comparisons
~~~

* **Queue.** Reuse [the watcher queue reader][queue], [step selection][steps], [family policy][family], [proof limits][proof] and [advance setup gates][early]. Show order, owning family and round, phase, next incomplete step, eligibility and dependency separately. Include holds, parks, pending admission, preparation limits, review and final passes, controller capacity, resource constraints and active dead letters. Keep archived entries out of alerts. Mark a forecast conditional when another decision or a changing resource can alter it. Factor pure decision helpers where needed. Never call `next`, `watch`, `wait`, mutating selection or a launcher to preview work.
* **Jobs.** Join [the job snapshot][view] to run, member generation, leg, batch and current attempt wherever available. Show local versus other-workspace staging, waiting dependencies, readiness, runner state, oldest eligible collection deadline, urgent exceptions and the producer that can act. Show reasons for held or superseded work. Preserve unknown when a queue, claim, owner or required head is unavailable. A missing queue file can default to an empty structure in the normal reader, so check presence explicitly.
* **Writer.** Use [consumer progress][status] and actual eligibility rules. Distinguish due, scheduled, retry with due time, parked on a prerequisite, leased, expired, blocked, covered and operator-owned. Show observed and contiguous settled positions, earliest gap, age, attempts and safe evidence references. For a claimed review group show the individual case outcomes. Include a dated summary of the guarded reconciliation preview when available, with its input revision. Keep expensive scans off the tick path.

Each row identifies the work, owner, state, reason, observation time and next check. Give a read-only command to inspect the evidence, such as `brief_queue.py intake show NAME` or `sync.py writer status --event EVENT`. Give agents enough context to coordinate without reserving work. Never expose private brief notes, inbox contents, prompts, fixed session IDs, raw errors, command payloads, lease tokens or restricted artifacts. Respect the caller's existing visibility and [publication controls][private]. Keep the view local, owner-readable and outside Git, public exports and authoritative backups.

**Freshness contract.** Publish a complete generation atomically with schema, observation time, expiry, [writer identity and history boundary][snap], queue digest, relevant configuration, run and job watermarks, and per-source health. Validate the boundary around the read. When sources move during a read, retry within a fixed budget or show the prior generation with its age. Expire or invalidate on missing sources, clock anomalies, incompatible code, rollback, restore or a changed repository. Return stale or unknown with a reason. Never imply idle from a partial answer.

[Ledger views][ledger] rebuild from selected facts. [Lease, retry and completion mutations][lease], queue edits, capacity and wall-clock deadlines can change eligibility without a new event. Update from changes plus bounded idle refresh, including when [maintenance][effects] has no due consumer. Coalesce refreshes, bound memory, and discard superseded publications. Use a cheap change signal for job finishes between admissions and a bounded periodic check for missed signals. Avoid a full scan on each idle pass, a commit per refresh or fake delivery rows that keep the service spinning. Agent reads must never write, mark work seen or initiate refresh effects. Deleting the cache must leave every decision and receipt intact.

## 3. Give both watcher paths the same reliable operations

[Single-run wait][wait] calls `tend`. [Queue watch][watch] calls `tend_watch`. [Their implementations][tend] duplicate resolution admission and runner management. With in-memory stand-ins, a failed resolution commit was reported as admitted, a failed resolver returned nothing and a lone collection error disappeared on an otherwise quiet watch. In `tend_watch` the commit return code goes unchecked. In `watch_look` the early return tests events and flags but ignores `tended`. Add failing tests for all three before refactoring.

Extract one observation and decision function for the mechanical tasks below. Check the caller’s authority and scope at the owner of each effect. Return typed outcomes for deferred, attempted, confirmed, blocked, failed and uncertain actions. Both watcher paths and maintenance must use the same execution and recovery code. Re-read the authoritative inputs before acting. The display cache never authorizes an effect.

| Action | Conditions and durable evidence |
| --- | --- |
| Collect and release | Use [collection_due and the existing batch rules][settle]. Respect explicit flush, drains, dependencies, failed jobs, stopped phases, interrupted collection and cross-workspace requests. Keep [staging and collector locks][collect], hook results and owner notifications. Verify canonical admission before releasing a staged receipt. |
| Admit an eligible readiness resolution | Use [the current resolver][resolver] once per unanswered key, with the authorized requester, family and operation digest. Handle mixed written and skipped rows individually. Commit only the exact job paths and operations. Preserve source decisions, withheld outcomes and explicit retry authority. |
| Start or nudge the verification runner | Keep the existing single repository runner, [family gate][gate], drain, disk, budget and concurrency checks. Recheck the spool and live or remote runner immediately before acting. Coalesce nudges. Reconcile an uncertain start before any replacement. |
| Report a settled wait | Use the current setup batch, generation, leg, resubmission chain and [phase-specific advice][jobsnext]. Distinguish collected, held, withheld and missing results. A settled batch still needs its authorized continuation. |

Use [the default workspace lock][opslock] and [scoped writer admission][assembly]. [Collection paths][collectors] currently include shared generated directories. Bind a frozen inventory to each operation or isolate its candidate so a concurrent job or edit cannot enter the commit. Preserve true automation provenance and all required trace checks. A nonzero command can have an accepted commit and a failed subsequent check. Look up the exact receipt, report both facts, keep recovery state and avoid a second commit.

**Watcher experience.** Persist actionable transitions with [existing occurrence identities][attention]. Make errors visible even when no queue event accompanies them. Across both watcher commands, group routine successes by owner and batch, show each new decision once, retain unresolved items for inspection and re-alert on material change or clear then recurrence. A missed poll or unavailable input cannot clear an item. Preserve per-run result delivery even if the service collected while the watcher was away. Keep agent reads independent of watcher acknowledgement.

## 4. Let maintenance keep jobs moving under explicit delegation

Extend [the existing service][service] with an independent, operator-controlled setting for verification queue work. Default to the current watcher behavior. Provide observation-only shadowing and a separately enabled execution mode. Keep [ordinary polling authority][mode] independent. Preserve `--no-verification`, run ownership, explicit stops and all existing policies. Document exactly which operations can run in each state, including when no watcher is present. Do not derive permission from cache freshness, an open pane or a pending delivery.

* In shadow mode record a bounded comparison of what maintenance would propose and what the watcher did on the same inputs. A shadow pass performs zero queue writes, commits, starts, nudges, acknowledgements or deliveries for these proposed actions. Existing maintenance work continues normally.
* In execution mode give every action an idempotency key, a durable owner and a generation check. Serialize acquisition across both watcher paths, service copies and explicit flushes. Fence each side effect against changed permission, ownership or inputs. Reconcile by job, attempt, operation and matching receipt after a lost reply. Keep ambiguous work visible and unclaimed until resolved. An expired lease alone cannot prove that an external effect never happened.
* Preserve a tested return to the watcher. Stop taking new work, finish or account for in-flight effects, invalidate stale owners and resume from the same receipts. Test recovery after a crash. Never let a stopped worker wake behind its successor and act on an old selection.

The watcher retains scope and judgment over intake, family turns, dispatch, run continuation, stops, phase landing, merge conflicts and communication. Existing authorized pollers retain their role. Maintenance may surface a needed action without performing it. No new authority over model launches, access or source approval, policy decisions, blocked retries, lease rescue, GC, site publication, checkpoints or promotion. Leave protected cases and historical evidence untouched.

## 5. Keep the service predictable over a long run

* Measure work per pass and oldest eligible age by consumer. Bound intake bursts while preserving a consistent intake snapshot before grouped review publication. Avoid starving notifications, job handling or refresh behind slow transfers. Respect ordering for test costs, inventories, trace assembly and metrics. Benchmark one bounded transfer loop that avoids repeated setup for empty binding lists. Preserve per-event generation checks and receipts, genuine custody verification and the stop-on-retry behavior. Never infer empty bindings from a commit title.
* [Settlement][work] currently makes all retrying metrics due on a successful transfer. Target wakes to relevant upstream waits, including assembly complete while upload remains pending. Preserve backoff for unrelated failures and the oldest uncovered metrics deadline. Keep the existing lease renewal, interrupt cleanup and failure limits. Record bounded per-attempt timing and reason codes without retaining raw exception text in the view.
* Show heartbeat, last successful pass, active operation, loaded and admitted code digests and restart requirement. Today the [service contract][spec] calls for a restart after changes and the [watcher checks blocked deliveries manually][manual]. Borrow [the queue's code handover checks][reload]. At a settled boundary preflight a fresh interpreter against a clean, admitted, compatible implementation, recheck the generation and allow one controlled handover when enabled. On dirty files, an incompatible schema or a failed preflight, report the required intervention. Prevent restart loops, mixed handlers and duplicate owners. Never reopen blocked rows on a restart.

## December 15 follow-up on reviewed landings and family turns

Validate the tactical delivery merge with a small disposable replay. For `proof-backlog-stages-2-3`, the line recorded the review launch at 16:08 UTC and the reviewer recorded notes at 16:15. Both wrote the same durable brief. The writer refused the conflict. The queue correctly refused a manual catch-up merge because the reviewed head had changed. Use base `96e43184`, line `7dc3c4ca`, reviewed head `3669cfe8` and the saved resolution `76e5505d` as references. The saved merge is a comparison fixture only. Verify the exact reviewed head lands once with all launches, notes and changelog entries, even after line movement or lost acknowledgment. Reject changed definitions, conflicting event IDs and unreviewed work. Assess whether replaying immutable delivery events or separating delivery from the definition would reduce conflicts without weakening the review gate.

Exercise the related failure in the same replay. A failed domain landing left the shared `foundation-domain-streams` workspace occupied. The next brief, `maintenance-operations`, then failed to start. The watcher reported twice having to request a family turn manually after a stale problem persisted. Distinguish a live blocker from a previous failure. Show the owner, current cause and next safe action in the work list. Test recovery after the cause clears, preserving holds, generation, review receipts and the single active owner. Check that a retry cannot double-launch or land twice. Implement a bounded recovery fix if the evidence supports it, or document the remaining decision and proposed design in the results. Keep live remediation and phase landing with the watcher.

## Acceptance and rollout

Extend the [writer workflow][writersuite], [review][reviewsuite] and [queue keeper][keepersuite] fixtures. Use injected clocks, independent receipt readback, isolated refs, temporary spools and stand-in runners. Follow repository test tiers and queue heavy rehearsals as jobs. Use the same input stream, machine budget and policy for each comparison. Record the actual baselines, sample counts, p50, p95, maxima, cold starts and unknowns. The following performance goals are proposed acceptance targets.

1. **Truth and safety.** Replay supported case shapes and the 61 false triggers alongside the three real waits and two blocked controls. Preview and apply only in fixtures. Verify idempotence, preserved cursor gaps, rejection after a racing edit, zero unauthorized actions and zero lost or duplicate effects. Exercise the 52-delivery preview separately from the intake correction.
2. **Agent reads.** Compare with independent authoritative snapshots and the actual dispatcher on disposable copies. Cover queue reorder or hold with unchanged event sequence, family changes, early setup ahead of foreground, exhausted capacity, dead letters, stale legs, leases expiring while idle, missing sources, mixed versions and restore. Run at least 100 warm default reads against at least 4,000 jobs and 3,300 deliveries. Target p95 below 250 ms and default output under 32 KiB, with zero full pipeline calls per read. Under normal load reflect a change within two configured refresh intervals. When behind, display age and degraded status.
3. **Watcher absence.** Withhold both waits. Finish an urgent resolution batch alongside ordinary successes and a stopped setup. Start the eligible collection within one healthy keeper interval after visibility, or report the measured blocking condition. Ordinary successes alone wait for their existing deadline. Demonstrate one admission per key, one runner, timely owner notification, no manual tending calls and no model starts. Repeat with overlapping waits, a concurrent explicit collect, another workspace's runner and a held family.
4. **Failure and rollback.** Interrupt after writing, admission, spawn, staged release and notification. Inject a bad hook, stale line, unavailable pipeline, user-only source, unrelated edits and worker replacement. Reopen state at every boundary. Each unresolved action stays discoverable. A watcher sees a new occurrence once and the next genuine recurrence once. Show rollback with the existing watcher completing outstanding work.
5. **Cost.** Compare Git calls, full pipeline reads, wall time, CPU, memory, admission latency, queue and writer lock occupancy, oldest due work, watcher wakeups and actual decisions. Show quiet, burst and slow-transfer periods. Reject a speedup that loses coverage, delays an urgent class indefinitely or shifts a full scan to every idle tick.

## Stopping point

Deliver the tested private changes, command help, [architecture][existing], specification, job and watcher guidance, agent lookup instructions and `llm-dlc/loops/maintenance-operations-results.md`. Include reproducible measurements, safe example output, remaining limitations, exact mode transitions, recovery commands and the evidence needed before each rollout step. Document how `/briefs` and `/run-status` use the view for orientation and verify changed or stale facts with the responsible tool.

Hand the watcher a staged pilot plan. Start with corrected classification and read-only inspection, compare shadow actions across a full setup and an idle interval, then enable authorized operations incrementally. Stop on an unexplained discrepancy, stale ownership or a missed decision. The operator owns live enablement, historical repair and rollback. Leave the live service, ledger, queue and polling settings unchanged during implementation.

[pilot]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/verification/findings.md#L116-L125
[hardening]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/loops/21-writer-hardening-results.md#L38-L46
[roll]: https://github.com/pilifs/in-the-loop/commit/01d97056e5fdcdd5c96cc462528553c2d8d0d1ca
[batching]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/metrics-schedules.md
[since]: https://github.com/pilifs/in-the-loop/commit/fa5528cf16943e717df2871400cfe25d9b9e6d20
[pin]: https://github.com/pilifs/in-the-loop/commit/5ddd1601dd06b437d4b44860cba6082f28454cdb
[r1]: https://github.com/pilifs/in-the-loop/commit/5d3cccc547eda049ab67492c54a4fd7d3043e8db
[r2]: https://github.com/pilifs/in-the-loop/commit/da848dc445b4efdce3a7d98040a0e156b6267065
[delay]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/jobs/README.md#L1315-L1326
[spring]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/decisions/single-spring-04-batch-setup.md
[intake]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/brief_intake.py#L51-L66
[compare]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/public/comparison.json
[reg]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/verification/projects/spring-projects/spring-batch/733/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b-e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23/first-registration/comparison.json
[projections]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_projections.py#L29-L140
[reviews]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_reviews.py#L433-L504
[metrics]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_metrics_report.py
[folder]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/project_pr.py#L178-L200
[backlog]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_backlog.py
[hold]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/verification/projects/reactivex/rxjava/8405/f5ba79bb54c689918fed2345d5ba865a46b07ed4-18a771be5b165cd99535cba511d4296016171299/assessments/schedule-cover-2/comparison.json
[gradle]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/verification/projects/gradle/gradle/39630/edc867e695aa0b086c1444f2d3c2cefbe32fccfb-bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55/assessments/backlog-13-v1/comparison.json
[register]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_reviews.py#L121-L206
[checks]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/commit_writer.py#L76-L84
[inventory]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/jobs/script_inventory.py#L62-L73
[queue]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/queue_state.py#L44-L105
[steps]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/brief_queue.py#L4237-L4299
[family]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/families.py#L557-L801
[proof]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/proof_line.py#L228-L328
[early]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/early_setup.py#L45-L133
[view]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/jobs/pipeline.py#L4358-L4388
[status]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_ledger.py#L324-L373
[private]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/publication-guard.md
[snap]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/viewer_export/ledger_reader.py#L109-L195
[ledger]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_ledger.py#L102-L128
[lease]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_ledger.py#L238-L322
[effects]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_effects.py#L38-L115
[wait]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/single_run.py#L1579-L1611
[watch]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/brief_queue.py#L3713-L3811
[tend]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/queue_keeping.py#L308-L459
[settle]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/queue_keeping.py#L73-L250
[collect]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/jobs/pipeline.py#L5252-L5306
[resolver]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/jobs/pipeline.py#L3521-L3676
[gate]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/jobs/family_gate.py
[jobsnext]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/single_run.py#L2024-L2064
[opslock]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/queue_lock.py#L106-L119
[assembly]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_commit.py#L314-L433
[collectors]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/jobs/pipeline.py#L4813-L4853
[attention]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_attention.py
[service]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/sync_commands/writer.py#L343-L384
[mode]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_polls.py
[work]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/writer_effects.py#L214-L303
[spec]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/specification.md#L694-L769
[manual]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/operating-notes.md#L904-L917
[reload]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/brief_queue.py#L3209-L3271
[writersuite]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/test_writer_workflows.py
[reviewsuite]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/test_writer_review.py
[keepersuite]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/llm-dlc/tools/test_queue_keeping.py
[existing]: https://github.com/pilifs/in-the-loop/blob/5ddd1601dd06b437d4b44860cba6082f28454cdb/ARCHITECTURE.md#L418-L451

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "maintenance-operations",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "b963ea0f4f1e6fa48378533cd7ffb67ad5e2e01ec328490d10ac8e8705662910",
    "queueName": "maintenance-operations",
    "revision": 3
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational-product",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational-product.md",
      "templateSha256": "e86aca12b336281e47a37c5adc9fa11758e36fc5bc0355e029b6fd7eebad8229"
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "base",
        "head",
        "commits",
        "domain_run",
        "section"
      ],
      "templateName": "review-agent",
      "templatePath": "llm-dlc/loops/review-agent-template.md",
      "templateSha256": "7d2dcd7dd95cfb1a2a5a0dab10166f47a69c9dc9f57877e30c408030c8327e89"
    }
  },
  "recordKind": "runnable",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "550k"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "client": "codex",
            "kind": "product"
          },
          "value": "previous"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": true,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "explicit"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "agy"
          },
          "value": "previous"
        }
      },
      "setup": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "artifacts": {
      "enabled": false
    },
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "39ca8228eef0c035765a8bf0cbab31a9c49c43f735e9635f28d9e6bbed2b9bda"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "earlySetup": "no",
      "holdAfter": "yes",
      "kind": "product",
      "memory": "20G",
      "placement": {
        "other": "proof-backlog-stages-2-3",
        "position": "after"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "front matter",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "built-in",
      "effort": "review override",
      "first": "built-in",
      "generate": "front matter",
      "generateClient": "built-in",
      "generateCompactAt": "built-in",
      "generateEffort": "built-in",
      "generateKind": "built-in",
      "generateSession": "built-in",
      "generatedBrief": "built-in",
      "handover": "kind product",
      "handoverCompactAt": "review override",
      "holdAfter": "amended",
      "kind": "front matter",
      "memory": "built-in",
      "model": "front matter",
      "prompt": "kind product",
      "proofMode": "front matter",
      "review": "opposing family (kind product)",
      "reviewClient": "opposing family (kind product)",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "review override",
      "reviewEffort": "opposing family (kind product)",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "front matter",
      "setup": "front matter",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind product",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "codex",
        "effort": "ultra",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "550k",
        "model": "gpt-6.3-astra",
        "prompt": "aspirational-product",
        "proofMode": "single-parent",
        "session": "previous"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "agy",
        "compactAt": "450k",
        "cycles": "2",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "model": "gemini-4-neon",
        "raw": {
          "client": "auto",
          "effort": "auto",
          "model": "auto"
        },
        "session": "previous"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": false,
        "model": "none"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "20G",
      "reviewCycles": 2
    }
  },
  "wholeBrief": {},
  "withheld": []
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `maintenance-operations` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185` · **Predecessor:** `b963ea0f4f1e6fa48378533cd7ffb67ad5e2e01ec328490d10ac8e8705662910`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `92b5f2a28f47930ce80e7853c120eb7a0c96b458`

Domain run maintenance-operations landed at 92b5f2a28f47930ce80e7853c120eb7a0c96b458.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | codex / gpt-6.3-astra (ultra) | `dace6fcc-516` | $49.60 | `92b5f2a28f47` |
| review | 1 | original | established | agy / gemini-4-neon (xhigh) | `029b5685-639` | $4.50 | `92b5f2a28f47` |
| final | 1 | original | established | codex / gpt-6.3-astra (ultra) | `dace6fcc-516` | $7.64 | `92b5f2a28f47` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | previous | phase-start | `dace6fcc-5162-4f37-90bf-d02a496ffdb1` | — |
| review | completed | previous | phase-start | `029b5685-639c-4802-9f10-08b49720162b` | — |
| final | completed | fixed | phase-start | `dace6fcc-5162-4f37-90bf-d02a496ffdb1` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-15T16:06:23Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | The user chose Astra 6.3 at ultra for the domain with handover at 550k, two review cycles, and placed it next after proof-backlog-stages-2-3… |
| 2026-12-15T17:24:08Z | 1 → 2 | settings-change | Codex thread 01a252e4-85e7-7873-b8c8-5e8a76d69744 | body, identity.lineage.kind | Add the December 15 reviewed landing and stale family-turn recovery incident to maintenance validation |
| 2026-12-15T17:56:52Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.holdAfter, settings.origins.holdAfter | The user asked the queue to hold after maintenance-operations. |
| 2026-12-15T18:59:21Z | 3 → 3 | review-notes | maintenance-operations-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from maintenance-operations-review |
| 2026-12-15T19:17:24Z | 3 → 3 | result-recorded | brief_queue.py | result-recorded | Landed maintenance-operations at 92b5f2a28f47930ce80e7853c120eb7a0c96b458 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-15T18:59:21Z",
      "causalOrder": [
        "2026-12-15T18:59:21Z",
        "review-notes-maintenance-operations-review-5b064453f1c3"
      ],
      "eventId": "review-notes-maintenance-operations-review-5b064453f1c3",
      "kind": "review-notes",
      "reviewRun": "maintenance-operations-review",
      "sha256": "5b064453f1c37cbd061b056c95935c8516c37629ceb7695a353bccf8b97d65dd",
      "text": "## Review & Fixer Notes\n\nReviewed commits `2620fdbdf2a7..bd7a878f1080` (`wvywoxqs..ttszwzqp`, 7 commits, 48 files) against `briefs/accepted/maintenance-operations.md`.\n\n- **Fixes applied:**\n  - `zvosxvxluwsv` (`b5fb7d233107`) — *Harden delegated keeper subsetting, recovery, mail, and open setup ownership*:\n    1. `llm-dlc/tools/queue_keeping.py` (`delegated`): kept non-`_local_finish` jobs in `selected[\"jobs\"]` and checked `assembly-staging` for `allowed` IDs so an out-of-scope urgent finish neither hides waiting dependents (`batch_settling`) nor falsely triggers `closing_phase` when an authorized stopped run still has active siblings.\n    2. `llm-dlc/tools/queue_keeping.py` (`keep`, `_owner_allowed`): distinguished reconcilable `submission`/`spawning` pending markers from pre-submission crash markers (clearing stale markers when no plan remains and allowing `delegated()` subsetting on mixed authorized/unauthorized work), re-read `queue(root)` under the workspace lock if pre-lock `status` was `None`, and guarded `rows.get(job)` in `_owner_allowed`.\n    3. `llm-dlc/tools/queue_keeping.py` (`keep`): retained `state[\"mail\"][run.name]` when `collectionError` or `queueError` occurs so `collect(run)` raising `Problem` does not discard earlier service-collected job deliveries.\n    4. `llm-dlc/tools/upcoming_work.py` (`queue_rows`, `job_rows`): populated `owners` for all `early_setup.OPEN` states (`ready` and `blocked` in addition to `BUSY`) so open early-setup jobs retain brief/phase/generation linkage, and checked `scopeGeneration is not None` instead of `or`.\n    5. Added unit regression tests in `llm-dlc/tools/test_queue_keeping.py` and `llm-dlc/tools/test_writer_upcoming.py` (removing a duplicate `cost_tier` import in the latter) and updated `lib/tests/costs.json`.\n  - **Verification run:** 81/81 passed across `test_queue_keeping.py`, `test_writer_upcoming.py`, `test_writer_maintenance.py`, `test_writer_private.py`, `test_writer_review.py`, `test_writer_backlog.py`, `test_writer_workflows.py`, and `test_writer_gates.py`; 52/52 passed across `jobs/test_view.py` and `llm-dlc/tools/test_capture_store.py`; `python3 -B llm-dlc/tools/rehearse_keeper.py` and `python3 -B llm-dlc/tools/maintenance_replay.py` passed; `python3 lib/tools/test_costs.py lint`, `python3 jobs/test_script_inventory.py` (9/9), `python3 llm-dlc/tools/retired.py check`, `python3 llm-dlc/tools/finding_numbers.py check`, and `python3 llm-dlc/tools/agent_client.py instructions --client codex` all passed.\n\n- **Notes / follow-ups:**\n  1. **Append-only change note digest** (`itl/changes/2026/12/maintenance-operations-f2acf92c040cb183.md`): Records the SHA-256 of `llm-dlc/tools/queue_keeping.py` from `bd7a878f1080` (`fca32ef4...`) before fix `b5fb7d233107` (`c06b78b0...`); left untouched because `itl/changes/` notes are append-only.\n  2. **Backlog preview cache key** (`llm-dlc/tools/writer_upcoming.py:167-172`): Module-global `_preview` caches the 30-minute operator backlog summary by `boundary[\"base\"]` without `writer.directory`; benign for a single integration service process, worth keying by repository if shared across multiple writers in one process.\n  3. **Deeply nested caller files** (`llm-dlc/tools/writer_review_inputs.py:70`): Across all 252 `public/comparison.json` and `first-registration/comparison.json` files at HEAD, 250 classify as `support` and 2 nested `assessments/routing-1/callers/<name>/public/comparison.json` files (Kafka #24425 and Guava #8921) classify as `ambiguous` because their immediate parent lacks `comparison.json`; left as safe conservative behavior.\n  4. **Minor cleanups deferred:** `llm-dlc/tools/test_writer_maintenance.py:22-25` has a harmless duplicate `cost_tier` import, and `llm-dlc/tools/writer_service.py:236` retains `self.report[\"intervention\"]` if a checkout reverts to `self.loaded` and later encounters a different restart reason. Both are minor and left untouched.\n  5. **Operator rollout gates** (`llm-dlc/loops/maintenance-operations-results.md`): Live verification remains `watcher`-only by default, historical `--non-cases` repair remains preview-only, and live enablement/rollback stay with the operator after landing."
    }
  ],
  "appliedEvents": {
    "ev-43c47b9db1100376": {
      "at": "2026-12-15T16:06:23Z",
      "kind": "created"
    },
    "ev-a566b401d1436249": {
      "at": "2026-12-15T17:56:52Z",
      "kind": "settings-change"
    },
    "ev-deb7a262454ab1ec": {
      "at": "2026-12-15T17:24:08Z",
      "kind": "settings-change"
    },
    "land-bind-566e9c60e2aa40": {
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "566e9c60e2aa40"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-74bbea1deb562c": {
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "74bbea1deb562c"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-fc2d178ff1c95b": {
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "fc2d178ff1c95b"
      ],
      "kind": "runtime-binding"
    },
    "land-res-74bbea1deb562c": {
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ],
      "kind": "result-recorded"
    },
    "land-run-566e9c60e2aa40": {
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "566e9c60e2aa40"
      ],
      "kind": "run-recorded"
    },
    "land-run-74bbea1deb562c": {
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "74bbea1deb562c"
      ],
      "kind": "run-recorded"
    },
    "land-run-fc2d178ff1c95b": {
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "fc2d178ff1c95b"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-1bbb14202a19b0": {
      "at": "2026-12-15T19:01:47Z",
      "causalOrder": [
        "2026-12-15T19:01:47Z",
        "0-launch",
        "1bbb14202a19b0"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-4cca14e7041854": {
      "at": "2026-12-15T18:03:16Z",
      "causalOrder": [
        "2026-12-15T18:03:16Z",
        "0-launch",
        "4cca14e7041854"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-6a207953b1bfea": {
      "at": "2026-12-15T18:48:33Z",
      "causalOrder": [
        "2026-12-15T18:48:33Z",
        "0-launch",
        "6a207953b1bfea"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-1bbb14202a19b0": {
      "at": "2026-12-15T19:01:47Z",
      "causalOrder": [
        "2026-12-15T19:01:47Z",
        "0-launch",
        "1bbb14202a19b0"
      ],
      "kind": "run-recorded"
    },
    "launch-run-4cca14e7041854": {
      "at": "2026-12-15T18:03:16Z",
      "causalOrder": [
        "2026-12-15T18:03:16Z",
        "0-launch",
        "4cca14e7041854"
      ],
      "kind": "run-recorded"
    },
    "launch-run-6a207953b1bfea": {
      "at": "2026-12-15T18:48:33Z",
      "causalOrder": [
        "2026-12-15T18:48:33Z",
        "0-launch",
        "6a207953b1bfea"
      ],
      "kind": "run-recorded"
    },
    "review-notes-maintenance-operations-review-5b064453f1c3": {
      "at": "2026-12-15T18:59:21Z",
      "causalOrder": [
        "2026-12-15T18:59:21Z",
        "review-notes-maintenance-operations-review-5b064453f1c3"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "maintenance-operations",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-15T16:06:23Z",
      "changes": [],
      "eventId": "ev-43c47b9db1100376",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "357a08a04181b31ca096d16717dad5b1b322707d7d1cb3b090cd8801fdb2d3c0",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "The user chose Astra 6.3 at ultra for the domain with handover at 550k, two review cycles, and placed it next after proof-backlog-stages-2-3."
    },
    {
      "actor": "Codex thread 01a252e4-85e7-7873-b8c8-5e8a76d69744",
      "affected": [
        "body",
        "identity.lineage.kind"
      ],
      "at": "2026-12-15T17:24:08Z",
      "bodyDiff": [
        "--- rev-1",
        "+++ rev-2",
        "@@ -113,6 +113,12 @@",
        " * [Settlement][work] currently makes all retrying metrics due on a successful transfer. Target wakes to relevant upstream waits, including assembly complete while upload remains pending. Preserve backoff for unrelated failures and the oldest uncovered metrics deadline. Keep the existing lease renewal, interrupt cleanup and failure limits. Record bounded per-attempt timing and reason codes without retaining raw exception text in the view.",
        " * Show heartbeat, last successful pass, active operation, loaded and admitted code digests and restart requirement. Today the [service contract][spec] calls for a restart after changes and the [watcher checks blocked deliveries manually][manual]. Borrow [the queue's code handover checks][reload]. At a settled boundary preflight a fresh interpreter against a clean, admitted, compatible implementation, recheck the generation and allow one controlled handover when enabled. On dirty files, an incompatible schema or a failed preflight, report the required intervention. Prevent restart loops, mixed handlers and duplicate owners. Never reopen blocked rows on a restart.",
        " ",
        "+## December 15 follow-up on reviewed landings and family turns",
        "+",
        "+Validate the tactical delivery merge with a small disposable replay. For `proof-backlog-stages-2-3`, the line recorded the review launch at 16:08 UTC and the reviewer recorded notes at 16:15. Both wrote the same durable brief. The writer refused the conflict. The queue correctly refused a manual catch-up merge because the reviewed head had changed. Use base `96e43184`, line `7dc3c4ca`, reviewed head `3669cfe8` and the saved resolution `76e5505d` as references. The saved merge is a comparison fixture only. Verify the exact reviewed head lands once with all launches, notes and changelog entries, even after line movement or lost acknowledgment. Reject changed definitions, conflicting event IDs and unreviewed work. Assess whether replaying immutable delivery events or separating delivery from the definition would reduce conflicts without weakening the review gate.",
        "+",
        "+Exercise the related failure in the same replay. A failed domain landing left the shared `foundation-domain-streams` workspace occupied. The next brief, `maintenance-operations`, then failed to start. The watcher reported twice having to request a family turn manually after a stale problem persisted. Distinguish a live blocker from a previous failure. Show the owner, current cause and next safe action in the work list. Test recovery after the cause clears, preserving holds, generation, review receipts and the single active owner. Check that a retry cannot double-launch or land twice. Implement a bounded recovery fix if the evidence supports it, or document the remaining decision and proposed design in the results. Keep live remediation and phase landing with the watcher.",
        "+",
        " ## Acceptance and rollout",
        " ",
        " Extend the [writer workflow][writersuite], [review][reviewsuite] and [queue keeper][keepersuite] fixtures. Use injected clocks, independent receipt readback, isolated refs, temporary spools and stand-in runners. Follow repository test tiers and queue heavy rehearsals as jobs. Use the same input stream, machine budget and policy for each comparison. Record the actual baselines, sample counts, p50, p95, maxima, cold starts and unknowns. The following performance goals are proposed acceptance targets."
      ],
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        }
      ],
      "eventId": "ev-deb7a262454ab1ec",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "b963ea0f4f1e6fa48378533cd7ffb67ad5e2e01ec328490d10ac8e8705662910",
      "newRevision": 2,
      "priorDefinitionSha256": "357a08a04181b31ca096d16717dad5b1b322707d7d1cb3b090cd8801fdb2d3c0",
      "priorRevision": 1,
      "reason": "Add the December 15 reviewed landing and stale family-turn recovery incident to maintenance validation"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.holdAfter",
        "settings.origins.holdAfter"
      ],
      "at": "2026-12-15T17:56:52Z",
      "changes": [
        {
          "after": "yes",
          "before": "no",
          "field": "settings.execution.holdAfter"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.holdAfter"
        }
      ],
      "eventId": "ev-a566b401d1436249",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "newRevision": 3,
      "priorDefinitionSha256": "b963ea0f4f1e6fa48378533cd7ffb67ad5e2e01ec328490d10ac8e8705662910",
      "priorRevision": 2,
      "reason": "The user asked the queue to hold after maintenance-operations."
    },
    {
      "actor": "maintenance-operations-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-15T18:59:21Z",
      "causalOrder": [
        "2026-12-15T18:59:21Z",
        "review-notes-maintenance-operations-review-5b064453f1c3"
      ],
      "changes": [],
      "eventId": "review-notes-maintenance-operations-review-5b064453f1c3",
      "eventRef": "maintenance-operations-review",
      "kind": "review-notes",
      "newDefinitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "newRevision": 3,
      "priorDefinitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "priorRevision": 3,
      "reason": "Recorded pre-landing review & fixer notes from maintenance-operations-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-15T19:17:24Z",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ],
      "changes": [],
      "eventId": "land-res-74bbea1deb562c",
      "eventRef": "land-res-74bbea1deb562c",
      "kind": "result-recorded",
      "newDefinitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "newRevision": 3,
      "priorDefinitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "priorRevision": 3,
      "reason": "Landed maintenance-operations at 92b5f2a28f47930ce80e7853c120eb7a0c96b458"
    }
  ],
  "definitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ],
      "consumedRevision": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ],
      "publicationState": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ],
      "resultRevision": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ],
      "status": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ],
      "summary": [
        "2026-12-15T19:17:24Z",
        "land-res-74bbea1deb562c"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
    "consumedRevision": 3,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "92b5f2a28f47930ce80e7853c120eb7a0c96b458",
    "scope": null,
    "status": "completed",
    "summary": "Domain run maintenance-operations landed at 92b5f2a28f47930ce80e7853c120eb7a0c96b458."
  },
  "runs": [
    {
      "at": "2026-12-15T19:17:24Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "yypzmopqptqvztuqruvutsnpmstvurks",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "74bbea1deb562c"
      ],
      "client": "codex",
      "definitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "effort": "ultra",
      "endedAt": "2026-12-15T18:47:59Z",
      "eventId": "land-run-74bbea1deb562c",
      "landedRevision": "92b5f2a28f47930ce80e7853c120eb7a0c96b458",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "maintenance-operations",
      "session": "dace6fcc-5162-4f37-90bf-d02a496ffdb1",
      "startedAt": "2026-12-15T18:03:16Z",
      "status": "established",
      "usage": {
        "source": "single-maintenance-operations/turns.jsonl",
        "unknownTurns": 0,
        "usd": 49.601
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-15T19:17:24Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "ttszwzqpuxlwvyxkowotkkqzzkvkyyru",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "566e9c60e2aa40"
      ],
      "client": "agy",
      "definitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "effort": "xhigh",
      "endedAt": "2026-12-15T19:01:06Z",
      "eventId": "land-run-566e9c60e2aa40",
      "landedRevision": "92b5f2a28f47930ce80e7853c120eb7a0c96b458",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "maintenance-operations-review",
      "session": "029b5685-639c-4802-9f10-08b49720162b",
      "startedAt": "2026-12-15T18:48:33Z",
      "status": "established",
      "usage": {
        "source": "single-maintenance-operations-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 4.5034
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-15T19:17:24Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "rtyslutwqrzzmpkmmtmkypzuyxruuxyy",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "fc2d178ff1c95b"
      ],
      "client": "codex",
      "definitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "effort": "ultra",
      "endedAt": "2026-12-15T19:16:12Z",
      "eventId": "land-run-fc2d178ff1c95b",
      "landedRevision": "92b5f2a28f47930ce80e7853c120eb7a0c96b458",
      "model": "gpt-6.3-astra",
      "phase": "final",
      "runId": "maintenance-operations-final",
      "session": "dace6fcc-5162-4f37-90bf-d02a496ffdb1",
      "startedAt": "2026-12-15T19:01:47Z",
      "status": "established",
      "usage": {
        "source": "single-maintenance-operations-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 7.6435
      },
      "workspace": "foundation-domain-streams"
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "bindingPoint": "admission",
      "phase": "setup",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-15T19:17:24Z",
      "attempt": 1,
      "baseRevision": "yypzmopqptqvztuqruvutsnpmstvurks",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "74bbea1deb562c"
      ],
      "client": "codex",
      "definitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "effort": "ultra",
      "eventId": "land-bind-74bbea1deb562c",
      "handover": {
        "basis": "the usage of its last model call",
        "contextTokens": 52037,
        "did": "nothing",
        "session": "dace6fcc-5162-4f37-90bf-d02a496ffdb1",
        "setting": "compact",
        "threshold": 550000,
        "why": "52,037 tokens of context, under the 550,000 of handoverCompactAt"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "landedRevision": "92b5f2a28f47930ce80e7853c120eb7a0c96b458",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/dace6fcc-5162-4f37-90bf-d02a496ffdb1.json",
        "client": "codex",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "dace6fcc-5162-4f37-90bf-d02a496ffdb1",
        "threadOrConversationId": "01a2759c-22eb-7a80-8083-c8ea647f06e3"
      },
      "revision": 3,
      "run": "maintenance-operations",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-15T19:17:24Z",
      "attempt": 1,
      "baseRevision": "ttszwzqpuxlwvyxkowotkkqzzkvkyyru",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "566e9c60e2aa40"
      ],
      "client": "agy",
      "definitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "effort": "xhigh",
      "eventId": "land-bind-566e9c60e2aa40",
      "handover": {
        "basis": "the usage of its last model call",
        "contextTokens": 105323,
        "did": "nothing",
        "session": "029b5685-639c-4802-9f10-08b49720162b",
        "setting": "compact",
        "threshold": 450000,
        "why": "105,323 tokens of context, under the 450,000 of handoverCompactAt"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": 2,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "2",
          "memory": "20G"
        }
      },
      "landedRevision": "92b5f2a28f47930ce80e7853c120eb7a0c96b458",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/029b5685-639c-4802-9f10-08b49720162b.json",
        "client": "agy",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "029b5685-639c-4802-9f10-08b49720162b",
        "threadOrConversationId": "7eefbf4a-3afb-4e33-a741-004cf4e16f0a"
      },
      "revision": 3,
      "run": "maintenance-operations-review",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-15T19:17:24Z",
      "attempt": 1,
      "baseRevision": "rtyslutwqrzzmpkmmtmkypzuyxruuxyy",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-15T19:17:24Z",
        "1-land",
        "fc2d178ff1c95b"
      ],
      "client": "codex",
      "definitionSha256": "590bc183f894db10f4cebb1283367c904b0e2a532afb2ff6f9d7069c15c38185",
      "effort": "ultra",
      "eventId": "land-bind-fc2d178ff1c95b",
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "20G"
        }
      },
      "landedRevision": "92b5f2a28f47930ce80e7853c120eb7a0c96b458",
      "model": "gpt-6.3-astra",
      "phase": "final",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/dace6fcc-5162-4f37-90bf-d02a496ffdb1.json",
        "client": "codex",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "dace6fcc-5162-4f37-90bf-d02a496ffdb1",
        "threadOrConversationId": "01a2759c-22eb-7a80-8083-c8ea647f06e3"
      },
      "revision": 3,
      "run": "maintenance-operations-final",
      "selectionRule": "fixed",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
