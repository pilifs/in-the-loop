# JUnit #6261: evidence notes

Position `t6-junit` of round 1 of `in-the-loop-concurrency-transfer-10`. Parent
`12f007f531867169baefe4483b7d7e5dd15acc77`, fix `2805ce8946de27fb24add53fd842efcd9efd2940`. The claims are in
`plan.json`, the histories in `public/comparison.json`, and the observer's notation in the opening comment of
`public/caller/PendingValueRequests.java`.

## Where this case stands

Leg 1. Plan revision 1 was registered before any history ran (2026-12-08T15:00:17Z); revision 2 after the second job
(15:21:48Z, `afterEvidence: true`).

- **First job, `…-review-8a25fe46`: failed at its own input guard, a `harness` stop.** The step ended in 0.4 s with
  "The job inputs differ from the registered comparison or readiness task": the work key in its command
  (`84308c52…`) had been written by `project-job` before a last wording edit to the step's own file
  (`public/adapter/review_pending_value.py`), which is one of the key's inputs. No archive was rebuilt, no history
  ran and no route was asked.
- **Corrected attempt, `…-review-7a5f0e13`: passed** (6m00s, peak 6.1 GiB). The same step with the current key;
  nothing of the plan, the caller, the adapter or the comparison had changed. 26 of 26 observations as revision 1
  registered them, and T6.8 open on both pins at the frozen library's first stop. This is the one corrected attempt
  the registration allows for a harness stop.
- **Revision 2 and a third job, `…-review-e584a0fc`: queued.** The review from the second job headed all three
  `Remaining defect` claims "Changed by the merge": it reads any difference between a defect's two observations as a
  change. For T6.7 and T6.12 the two pins do differ (the parent waits, the fix throws). For T6.13 they do not: the
  lines differed only in the supplier's `runner` field, which the parent's class does not declare. Revision 2 leaves
  that field out of the `two-creators` history on both pins, so T6.13 is registered with one line. The behaviour
  predicted is unchanged. The caller changed with the line, so every history runs again.

**Next action:** when the batch `pr-junit-framework-6261-eae66ae90e00-proof` shows the third job collected, publish
the review (`brief_queue.py project-publish URL --revision 2805ce89…`), write `first-attempt.json` and finish these
notes and `fork-story.md`.

## The change, as the two class files have it

`NamespacedHierarchicalStore` keeps a value that is still being created as a `DeferredSupplier` around a `FutureTask`.
`computeIfAbsent` installs it inside a `DeferredOptionalValue`, whose presence check evaluates through
`DeferredSupplier.get()`; the deprecated `getOrComputeIfAbsent` installs it inside a `DeferredValue`, which later calls
evaluate through `getOrThrow()`. The creator runs outside the map's own `compute`, on the thread that installed the
entry (`DeferredSupplier.run()`).

| | Parent | Fix |
|---|---|---|
| `DeferredSupplier` fields | `task` | `compositeKey`, `task`, `volatile Thread runner` |
| `run()` | `FutureTask.run` at index 4 | `runner = currentThread` (store at 4), `FutureTask.run` at 11, `runner = null` at 16 and, on an exception, at 25 |
| `get()`, `getOrThrow()` | `FutureTask.get` at index 4 | `rejectSimpleDeadlock()` at 1, `FutureTask.get` at 8 |
| `rejectSimpleDeadlock()` | absent | reads `runner` (1), compares it with the current thread (7), calls Commons' `Preconditions.condition` (21) with a message supplier that formats `runner` and the composite key |

Outside the supplier the two sources differ only in passing the composite key to it, and in `CompositeKey` no longer
being private. `getStoredValue` is the same on both pins: `ConcurrentMap.get` at index 5. `put()` and `remove()` change
the map first and then evaluate the entry they displaced; the pull request does not touch them.

Class digests of both pins equal the brief's table (store `b65df6fc…` / `a48dd808…`, supplier `8312ad97…` /
`0cf32ee1…`). The job checks them again on the archives it rebuilds.

## What each claim is checked by

| Claim | History (argument of the caller) | Observer |
|---|---|---|
| T6.1 | `compute-asks-compute` | second JVM, debugger |
| T6.2 | `second-call-after-return` | public calls only |
| T6.3 | `unequal-key-same-hash` | public calls only |
| T6.4 | `second-waiter-creator-first`, `second-waiter-waiter-first` | second JVM, debugger, two actors |
| T6.5 | `creator-returns`, `creator-throws` | second JVM, debugger |
| T6.6 | `older-compute-asks-get` | second JVM, debugger |
| T6.7 | `undisplayable-key` | second JVM, debugger |
| T6.8 | none: the frozen library, `public/adapter/pending_value_coverage.py` | the job's `open` rows |
| T6.9 | the four other pairings of compute methods and get | second JVM, debugger |
| T6.10 | `child-asks-for-root-value` | second JVM, debugger |
| T6.11 | `two-levels` | second JVM, debugger |
| T6.12 | `compute-puts` | second JVM, debugger |
| T6.13 | `two-creators` | second JVM, debugger, two actors |
| T6.14 | `put-after-return` | public calls only |

T6.9 to T6.14 are this case's additions to the brief's eight (revision 1): they come from reading the supplier's two
reads and every caller of them in both sources.

## How a wait and a rejection are observed

The parent's creator never returns, and no public call says what a thread waits on. A history therefore runs in a
second JVM and the first watches it through the debugger interface. Nothing is rewritten and no method of the second
JVM is invoked.

- **A wait** is an actor sampled in the `WAITING` state with a frame of `FutureTask.awaitDone` on its stack, whose
  task is the thread's `parkBlocker` and still `NEW`. The line then gives that task's runner as `FutureTask` records
  it, the threads in the task's own wait list, the tasks whose `run` is on the actor's stack, and the store's map.
  `self-wait` is written only when the runner is the waiting actor.
- **A rejection before any wait** is the order of stops: the read's entry, then the first throw of the exception with
  `Preconditions.condition`, `rejectSimpleDeadlock` and the read under it, and no `task.get` stop between them. The
  `task.get` stop is the `invokevirtual` of `FutureTask.get()` itself (index 4 or 8), the only wait the supplier has.
- **Identity**: suppliers, tasks, values and exceptions are compared as references. The exception the nested call
  threw, the one the outer call threw and the one first thrown at the guard carry one label.
- The loaded read methods are checked against their bytes before a stop is set (opcodes at 1, 4 or 1, 5, 8), which
  also tells the pins apart.

## T6.8 and the frozen library

Probed on the setup's cached archives before the job (the job repeats it on its own rebuild). The compiled-interval
route was asked about every instruction of the methods on the call's path: 12 methods and 190 instructions on the
parent, 14 and 234 on the fix. It steps 7 and 8 of them.

- First registered step in the order the actor executes: `ConcurrentMap.get` at index 5 of `getStoredValue`
  (`jdk-summary`), reached through the entry's `invokevirtual` at index 21. Same on both pins.
- First instruction refused from the entry: index 0 (`aload_3`, `operation`).
- The wait: `FutureTask.get` at index 4 (parent) or 8 (fix) of `DeferredSupplier.get` (`wait`).
- The fix's guard: `getfield runner` at index 1 of `rejectSimpleDeadlock` (`operation`); its rejection,
  `Preconditions.condition` at index 21 (`exception`).
- The monitor route does not admit the entry (its descriptor is not `()I`), and the callback binding refuses the
  private method that calls the creator.

No state, no transition, no witness: T6 is not a core transfer in round 1.

## What was done before the job, in order

1. Read the brief, card, registration, fork record, plan, routing and handoff.
2. Took both pins' sources from the local mirror and the store classes from the setup's cached archives; their
   digests equal the brief's table. Disassembled them into files and read the supplier and its callers.
3. Laid the receipt's class path (three entries a side, no exception) and compiled the caller on each pin. No history
   ran.
4. Wrote the frozen-library adapter and probed it on the cached classes (above).
5. Checked three JDK facts with a snippet that loads no project class: the display of a platform thread, a record's
   display when a component's `toString()` throws (the same object escapes `String.formatted`), and a `FutureTask`
   whose callable asks for its own result (parked, blocker is the task).
6. Registered plan revision 1 (`afterEvidence: false`).
7. Harness check on the cached archives: 26 of 26 lines as registered on the first run, 17 s in all. Not evidence: the
   job's own rebuilt archives are. No harness correction was needed.
8. Wrote the job step and queued the job.

## Reused, and from where

- The debugger session of this fork's Vert.x case (`…/vert.x/6112/…/public/caller/DirectedPublication.java`, on this
  line): the second JVM's launch and attach, stops by thread filter, the pump. Copied and changed: stops are now
  taken in script order and rendered when taken, an exception's first throw is a stop, and a wait is sampled.
- The shape of the adapter and of the job step from the same case (`published_link_coverage.py`,
  `review_published_link.py`).
- The setup: receipt `1a72b5b98efb`, its bundle and class path. No earlier JUnit example or review was used: none
  touches this class.

## Predictions considered and not registered

- **`remove` for the key being computed.** Same shape as T6.12: the entry is removed before the displaced value is
  evaluated. After the fix's outer call fails, `get` returns null either way, so the public trace would not tell a
  removed entry from a failed one under `computeIfAbsent`. Left to T6.12.
- **`close()` called by the creator.** Read from the source: the fix's guard would throw inside
  `EvaluatedValue.createSafely`, which swallows it, so the pending value would be skipped by the close action and
  then stored in a closed store. Not registered: a creator closing its own store is not a use this review has a
  caller for.
- **The typed overloads** (`computeIfAbsent(…, Class)`, `get(…, Class)`): they delegate to the untyped calls before
  any cast.

## Open beside the claims

- Whether the first stop is the first registered step (`jdk-summary`, the map read) or the first instruction refused
  from the entry (`operation`, index 0): both are in the job's record, as in this fork's earlier cases.
- Whether the staged parent wait (T6.1, by its edge on the original classes) counts as the card's parent witness when
  the frozen route produced none.

## Raw listings

Under `~/.cache/in-the-loop/t6-junit-6261/` (not in the repository): `{parent,fix}.Store*.javap.txt`, the two
sources under `src/`, the probe records under `probe/`. The job keeps its own listing of the four classes beside each
side's record.
