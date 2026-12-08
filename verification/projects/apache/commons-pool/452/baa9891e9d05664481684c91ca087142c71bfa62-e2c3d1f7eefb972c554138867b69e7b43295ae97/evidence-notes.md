# Commons Pool #452: case notes

Round 1 of `in-the-loop-concurrency-transfer-10`, position `t1-commons-pool`: a first attempt against the concurrency
library frozen at `4df18de2034a`. [Registered plan](plan.json) · [Plan revisions](plan-revisions/) ·
[Card](../../../../../experiments/concurrency-transfer-10/cards/t1-commons-pool-452.md) ·
[Registration all ten cases share](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

**Leg 1, 2026-12-08.** The plan is in force at revision 2. One review job is submitted and not yet collected:
`20261207-222620-pr-commons-pool-452-review-35898e5b` (batch `pr-commons-pool-452-37d7e79a2a12-proof`, row `review`).

**Next action, on resuming.** Read this file, `plan.json` and the job's state
(`python3 jobs/pipeline.py view --batch pr-commons-pool-452-37d7e79a2a12-proof`). When the job is collected, run
`python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/commons-pool/pull/452 --revision e2c3d1f7eefb972c554138867b69e7b43295ae97`,
read `review.md` against the twelve claims, fill in *What was observed* below with the job's own numbers, and write
`first-attempt.json` (the row the campaign's table reads). A stop of the job itself (class `harness` or `setup`) gets
one diagnosis and one corrected attempt. Any other stop is recorded where it first occurred.

## What each claim is checked by

| Claim | Property on each revision | Checked by |
|---|---|---|
| T1.1, T1.2, T1.6 | Two overlapping `addObject()` calls leave two idle objects on the parent and one on the landing. | A JVM history with the leader held in its own `passivateObject` callback. The observed string carries the gate event. |
| T1.3, T1.4, T1.5 | Serial adds with one, zero and unlimited idle places. | A JVM history, no gate. |
| T1.7, T1.11 | Whether the pool holds a monitor taken in `addObject` while it calls the factory's `create()`. | `ThreadMXBean.getThreadInfo(ids, true, false)` inside `create()`, with the fixture's own sentinel monitor as the positive check. |
| T1.8 | A return nested in a passivation callback overfills the one idle place on both revisions. | A JVM history on one thread. |
| T1.9 | Two returns that both pass the size decision overfill the one idle place on both revisions. | A second JVM held at the idle deque's insertion entry through the JDK's debugger interface. |
| T1.10 | Serial returns keep the first loan and destroy the second. | A JVM history, no gate. |
| T1.12 | Every schedule of two adds leaves one idle object on the landing; a two-object schedule exists on the parent. | The frozen monitor route on the original class of each pin. |

The caller is [`public/caller/PublicCaller.java`](public/caller/PublicCaller.java) with
[`OverlappingReturns.java`](public/caller/OverlappingReturns.java) for T1.9. The job's one step is
[`public/adapter/review_idle_place.py`](public/adapter/review_idle_place.py), which runs the ordinary public
comparison and then [`one_idle_place_coverage.py`](public/adapter/one_idle_place_coverage.py) on the same rebuilt
archives.

## T1.12 and the frozen library

The registration's one route for two workers with one call each on a monitor-protected receiver under sequential
consistency is *Monitor histories* (`examples/tools/targets/monitor_histories.py`). The case gives it the class, the
entry `org.apache.commons.pool2.impl.GenericObjectPool#addObject()V` and a name for the receiver, and nothing else: no
transition rule, no summary of `AtomicLong`, of the idle deque or of its lock, and no stand-in for the pool. Where the
route stops is the result. The other six routes of the registration do not take this question: schedule reduction is
bound to seats sharing a log, the reference-array and compiled-interval routes to one `Object[]` cell and Jackson's
frames, the permission relation to one slot, the field-order route to two stores or a guarded read on one receiver.

Five kinds of evidence are kept apart for this claim. A legal model witness: none is written, since a model of the
pool made by hand would be a surrogate. A replay on original Java: T1.1, T1.2 and T1.6 replay a two-object schedule
on the original parent through a public callback gate, as finite JVM observations; the schedule does not come from
the route. Exhaustive SC coverage of the original bytecode, Java memory-model evidence, an inductive result: see
*What was observed*.

## What was done before the job, in order

1. An inline probe (under the probe's cap) gave the frozen route the two original pool classes from the setup's own
   build, which is still on this machine at `~/.cache/in-the-loop/readiness/work/26fb5522f53f51b6-3abd4c9e/out-1/artifacts/`
   with the receipt's digests (parent `02093d2a70c7…`, landing `76c386250d17…`). The route refused the entry on both.
2. Plan revision 1 (2026-12-08T00:38:08Z) registered the gate events in the predicted strings of T1.1, T1.2 and T1.6,
   the debugger hold of T1.9, and the route, binding and records of T1.12.
3. The caller was then run once, one history a JVM, on those same cached archives, to see that its gates, its monitor
   reading and its debugger hold work. All twenty-two strings were the ones revision 1 predicts. This run is a check
   of the fixture and is not the evidence: the review job rebuilds both pins from the bundle and measures again.
4. Plan revision 2 pinned `public/runtime.json`, the class path of module `.` as the receipt records it
   (`python3 jobs/classpath.py write 26fb5522f53f --module .`).

## Reused, and from where

- **EW-1, accepted.** The ordinary-pool factory, the fresh wrapped token and the borrow-by-reference readback follow
  `examples/414-commons-pool-idle-validation/caller/PublicCaller.java` at repository revision
  `f4205bdfeb7870f5992ef45700c64be7f9d1a664`. Example 414's results (eviction after failed validation, PR #85) are
  not used.
- **Setup.** Request `verification/setups/concurrency-transfer-10/request.json`, case `t1-commons-pool-452`, task
  `landed-tests`, receipt `26fb5522f53f`. Nothing was prepared again.
- **The adapter's shape** follows `verification/projects/resilience4j/resilience4j/2507/…/public/adapter/qualify.py`
  (a case's own step around `project_worker.run_public`).
- No earlier review of #452 exists.

## Open beside the claims

- **`src/changes/changes.xml`** (`subject-54c12695335f`) is unresolved in the frozen routing. The generated brief
  proposes to classify it as release documentation scoped by pinned source. A correction is a new assessment
  (`brief_queue.py prove URL --reassess KEY --correction FILE`), which is outside this case's scope: the review counts
  the comparison as partially unresolved until someone records it.
- **`TestGenericObjectPool.java`** is scoped by pinned source. The setup ran the class natively on both pins (104 and
  109 tests) and the landed tests on the parent's code, where the two negative-limit tests failed and the ten-caller
  test passed.

## What was observed

To be written from the collected job.
