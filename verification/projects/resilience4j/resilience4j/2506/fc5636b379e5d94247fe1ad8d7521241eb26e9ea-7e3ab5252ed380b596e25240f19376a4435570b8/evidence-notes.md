# Resilience4j #2506: evidence notes

Position `x4-resilience4j` of round 1 of `in-the-loop-concurrency-transfer-10`: a first attempt against the
concurrency library frozen at `4df18de2034a842f2e8ffde2e9b51dc1af3f67e1`. Parent
`fc5636b379e5d94247fe1ad8d7521241eb26e9ea`, fix `7e3ab5252ed380b596e25240f19376a4435570b8`.

## Where this case stands

Leg 1. Plan revision 1 is registered (2026-12-08T16:14:27Z, before any evidence; `plan.json` SHA-256
`00a02da80c263cf9fb03def009bb511df027fc8e9fb64bd5651297add3f78b48`) and one review job is queued:
`20261207-225446-pr-resilience4j-2506-review-45edff1f`, batch `pr-resilience4j-2506-a7c08dc8d669-proof`, work key
`120aa763aab53acdc6399b66aebbfd61e8fd52f02168a835b35f8e171b8b2546`.

**Next action:** when the job's result is collected, publish the review
(`python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/resilience4j/resilience4j/pull/2506 --revision 7e3ab5252ed380b596e25240f19376a4435570b8`),
write `first-attempt.json` from the job's records, complete these notes and `fork-story.md`, and commit. Edit
nothing under `public/`, `plan.json` or `comparison.json` before then: the job's step refuses a work key that moved.

## The change, as the two class files have it

`SemaphoreBulkhead` (resilience4j-bulkhead) gains `acquirePermissionAsync()`, a queue of `PendingPermission`
futures, a drain `grantPendingPermissions()` that `releasePermission()`, `onComplete()`, `changeConfig()` and
`acquirePermissionAsync()` itself call, and a timeout task for each queued request on a shared single-thread
scheduler (`SchedulerFactory`). A request leaves its pending state once, by a compare-and-set of its own `state`
field (`tryGrant`, `tryExpire`, `cancel`); only the winner completes the future. The synchronous methods
(`tryAcquirePermission`, `tryEnterBulkhead`, `acquirePermission`) are the same text on both pins; `releasePermission`
and `onComplete` differ by the added call of the drain.

| Class in the bulkhead archive | Parent SHA-256 | Fix SHA-256 |
|---|---|---|
| `SemaphoreBulkhead.class` | `dacc1938fcf9589696c65aeb69b722eb6c2272d3c0b1112010835081008298b4` | `03100db05a929bd5429e7add5e25e244495cc722f0933b669eb21a819765a21e` |
| `SemaphoreBulkhead$PendingPermission.class` | absent | `9ff8c881a6d72583adaa29571c0b74f80a03fc9c3d08bf54da361baa76248292` |

These equal the brief's table, read from the setup's cached archives.

Bytecode indexes of the fix's `grantPendingPermissions()` that the claims name: `AtomicInteger.getAndIncrement` 4,
`ConcurrentLinkedQueue.isEmpty` 19, `Semaphore.tryAcquire` 29, `ConcurrentLinkedQueue.poll` 39, `tryGrant` 51,
`Semaphore.release` 61 (the return of a reserved permit, which X4.7's diagnostic class leaves out for a polled
request), `publishBulkheadEvent` 74, `complete` 79, 106 and 117, `RuntimeException.addSuppressed` 101,
`AtomicInteger.addAndGet` 133, `athrow` 146. Its exception table sends a `RuntimeException` from the event to the
handler at 86 and anything thrown there to the handler at 113, which completes the future and rethrows: that
rethrow leaves the method without reaching 133 (X4.12, X4.14).

## What each claim is checked by

- **One thread, public calls (the launcher's own JVM):** X4.1, X4.2, X4.3, X4.5, X4.8 to X4.18. `AsyncHistories.java`
  and `PermitHistories.java` under `public/caller/`.
- **Scheduled actors in a second JVM (JDWP on 127.0.0.1):** X4.4 (six histories) and X4.7 (three subjects).
  `GatedHandoff.java`. A gate is a breakpoint for one actor at the entry of `PendingPermission.tryGrant()`,
  `CompletableFuture.cancel(boolean)` or `CompletableFuture.completeExceptionally(Throwable)`, armed for one hit; at
  a gate the observer reads W1's `state`, the queue's items and the semaphore's count from the second JVM's fields.
- **The frozen library:** X4.6, by `public/adapter/permit_handoff_coverage.py` in the same job. No history.

The plan's `fixture.observer` has the line grammar in full.

## Choices the registration records

- **Route.** The frozen plan named a numbered target under `target/` that no phase had written. Revision 1 routes
  the case as a public comparison, as the round's five earlier cases are, and drops the per-claim task names. Its
  `why` gives the reason: a numbered target's tasks start from a driver, and at the baseline every full driver stops
  at `Thread.<init>()V`.
- **The expiry (X4.4).** T runs the `run()` of W1's own timeout task, the object `SemaphoreBulkhead` scheduled, found
  as the earlier of the two tasks in the queue of the scheduler `SchedulerFactory` holds. The task runs on the actor
  T, not on the scheduler's worker thread, at the point the script names; nothing waits for a clock. The second JVM
  is started with `--add-opens java.base/java.util.concurrent=ALL-UNNAMED` so that the fixture can read the pool
  behind the wrapper `Executors.newSingleThreadScheduledExecutor` returns.
- **The diagnostic class (X4.7).** The caller compiles `public/fixtures/fix-source/SemaphoreBulkhead.java` (the fix's
  own file, git blob `63765076dafeb7dd414a2a316ea1dc210f88d63a`, as `routing.json` lists it) twice with the JDK's
  compiler: unchanged (`07c91052b23d33c484365bddc0ba62a63bfea4b67fe3728525289055fe8b6f23`) and with one statement
  changed (`b3f910077caa2260fe54b80c8de1c9256649a7dbf6bbac4969df7e87f4d612cf`). The unchanged recompilation is a
  control of the compilation: it must give the original's line.
- **Parent rows.** Fourteen claims are registered for the fix alone. The job reads the rebuilt parent archive for
  `acquirePermissionAsync` and writes each a parent row that says the entry is absent, with that reading as receipt.
  X4.17 is the paired observation of what the parent offers instead.

## Predictions considered and not registered

- **Fairness between a synchronous waiter and a queued request.** The drain reserves a permit with the untimed
  `Semaphore.tryAcquire()`, which takes a free permit ahead of threads waiting in the fair semaphore's own queue, so
  a queued request can overtake an older synchronous caller. The brief puts fairness against synchronous callers
  outside the fixture.
- **The caller's own request granted by its own drain.** A caller that misses the fast path just before the holder
  releases grants its own request in `acquirePermissionAsync()`; with a throwing listener it gets no future for a
  request already granted. It needs a gate inside `acquirePermissionAsync()`; X4.15 shows the same boundary with
  public calls alone.
- **A listener that throws on the scheduler's thread** (the rejected event of an expiry). The exception ends in the
  future's own dependent stage and reaches no caller.

## Before the first job, in order

1. Read the brief, the card, the registration, the plan, the receipt's class path
   (`python3 jobs/classpath.py write 8907c68e197d --module resilience4j-bulkhead`: three entries a side).
2. Read `SemaphoreBulkhead.java`, `SchedulerFactory.java`, `EventProcessor.java` and `ExecutorServiceFactory.java`
   at the fix from the local mirror, and the parent's `SemaphoreBulkhead.java`.
3. Wrote the caller and compiled it against the fix's laid class path. Compiled the three subjects of X4.7 for their
   digests (history `subject-digests`, which runs no history).
4. Probed the frozen routes with the fix's cached archive (`permit_handoff_coverage.py`): 151 instructions in 9
   methods, 3 stepped; first registered step refused at `Semaphore.release` (index 4 of `releasePermission`).
5. Registered revision 1.
6. Harness check on the setup's cached archives, after registration: 20 of 20 lines as registered on its first run.
   Not evidence: the job rebuilds both archives.
7. `project-job`, the manifest's description and step, `pipeline.py submit --manifest`.

## Reused, and from where

- The setup of `verification/setups/concurrency-transfer-10/request.json`, case `x4-resilience4j-2506`, task
  `landed-tests`, receipt `8907c68e197d`: both pins' archives, the runtime closure and Temurin 21.0.13+9.
- From this family's JUnit case (`verification/projects/junit-team/junit-framework/6261/…/public/`, as landed in
  `b77af7d0`): the second-JVM launch and attach of `PendingValueRequests.java`, and the shape of
  `pending_value_coverage.py` and `review_pending_value.py`. Copied and rewritten here; nothing is imported.
- No fixture of examples 582 or 583 and nothing of the #2507 and #2510 reviews: they hold no semaphore history.
