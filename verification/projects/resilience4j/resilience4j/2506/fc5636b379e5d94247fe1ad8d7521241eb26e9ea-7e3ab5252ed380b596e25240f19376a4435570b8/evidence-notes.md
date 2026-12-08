# Resilience4j #2506: evidence notes

Position `x4-resilience4j` of round 1 of `in-the-loop-concurrency-transfer-10`: a first attempt against the
concurrency library frozen at `4df18de2034a842f2e8ffde2e9b51dc1af3f67e1`. Parent
`fc5636b379e5d94247fe1ad8d7521241eb26e9ea`, fix `7e3ab5252ed380b596e25240f19376a4435570b8`.

## Where this case stands

Finished in one leg, with one plan revision and one job. The review (`review.md`) is published under plan revision 1
(2026-12-08T16:14:27Z, before any evidence; `plan.json` SHA-256
`00a02da80c263cf9fb03def009bb511df027fc8e9fb64bd5651297add3f78b48`) from job
`20261207-225446-pr-resilience4j-2506-review-45edff1f`. All 20 original-JVM observations (17 histories; 3 on both
pins, 14 on the fix) came back as registered. X4.6 is open on the fix at the frozen library's first stop, with 0
states and 0 transitions, so X4 is not a stretch result in round 1. Nothing is pending and no further leg is asked
for. The campaign's row is `first-attempt.json`.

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

## What was done, in order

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
7. `project-job`, the manifest's description and step, `pipeline.py submit --manifest`, commit `xuxqswmowokq`.
8. The job passed. `project-publish`, `first-attempt.json`, these notes, `project-publish` again so that the review
   binds them.

## Reused, and from where

- The setup of `verification/setups/concurrency-transfer-10/request.json`, case `x4-resilience4j-2506`, task
  `landed-tests`, receipt `8907c68e197d`: both pins' archives, the runtime closure and Temurin 21.0.13+9.
- From this family's JUnit case (`verification/projects/junit-team/junit-framework/6261/…/public/`, as landed in
  `b77af7d0`): the second-JVM launch and attach of `PendingValueRequests.java`, and the shape of
  `pending_value_coverage.py` and `review_pending_value.py`. Copied and rewritten here; nothing is imported.
- No fixture of examples 582 or 583 and nothing of the #2507 and #2510 reviews: they hold no semaphore history.

## What was observed

Job `20261207-225446-pr-resilience4j-2506-review-45edff1f`; the lines are in `runs/…-45edff1f/observations.json`.

| Claim | Role | Parent | Fix |
|---|---|---|---|
| X4.1 | Intent | entry absent | cancel returns true; H's release grants W2 with one permitted event; W2's return restores 1 |
| X4.2 | Variation | entry absent | H's release grants W1; cancel returns false; W2 is granted only when W1 returns its permit |
| X4.3 | Control | count 1,0,1,0,1; events P,P | the same line |
| X4.4 | Challenge | entry absent | six histories, one decision for W1 in each; `[R,P]` when the expiry ran first or inside the drain's gate, `[P,R]` when the expiry was held after its decision |
| X4.5 | Challenge | entry absent | trace `P,enter,exit,P,W2-success`; at `exit` W2 is pending with the permit returned |
| X4.6 | Formal obligation | entry absent | open: first stop below |
| X4.7 | Control | entry absent | original and unchanged recompilation: W2 granted, 1 restored; diagnostic class: W2 pending, 0 available, no owner |
| X4.8 | Remaining defect | entry absent | `onComplete()` throws the listener's own exception; W1 pending beside one idle permit |
| X4.9 | Remaining defect | entry absent | first call throws, no future, count 0; second call fails with `BulkheadFullException` |
| X4.10 | Remaining defect | entry absent | release throws `IllegalArgumentException` (cause: the listener's exception) after both grants |
| X4.11 | Control | entry absent | release throws the listener's own exception after both grants |
| X4.12 | Remaining defect | entry absent | after X4.10's release, W3 and W4 stay pending with one permit idle; both can only be withdrawn |
| X4.13 | Control | entry absent | after X4.11's release, W3 and then W4 are granted |
| X4.14 | Variation | entry absent | one `AssertionError` from the listener: W1 granted, W2 pending while W1 holds the permit and after it is returned |
| X4.15 | Remaining defect | entry absent | second `acquirePermissionAsync()` throws and returns no future; after W1 returns its permit the count is 0, P is published again and no retained future holds the permit |
| X4.16 | Control | entry absent | second call returns W2; W2 granted by W1's return; 1 restored |
| X4.17 | Caller consequence | no `acquirePermissionAsync`; the second caller's thread is `TIMED_WAITING` in `tryEnterBulkhead` until H releases | the caller's thread is back with a pending future, granted by H's release |
| X4.18 | Remaining defect | first `acquirePermission()` throws the listener's own exception, count 0; second is rejected | the same line |

"Entry absent" is the job's reading of the rebuilt parent archive (`runs/…-45edff1f/permit-handoff-coverage/parent.json`):
neither `Bulkhead` nor `SemaphoreBulkhead` declares `acquirePermissionAsync`, and there is no `PendingPermission` class.

**Candidates in the review's head.** Left in place by the pull request: X4.18 (`RC-745718cc5b`). Registered as a
defect and observed on the merge only: X4.8 (`RC-83929cfb7c`), X4.9 (`RC-65a17b2ac7`), X4.10 (`RC-79823b344c`),
X4.12 (`RC-bc70cd3077`), X4.15 (`RC-2ed4dfe906`). One question for the maintainers (`RC-9c771a705d`). The head says of
the five "nothing says yet what the other revision does": the publisher has no word for a side on which the entry
does not exist. The parent rows carry the reading that says so.

**X4.6 and the frozen library.** First stop `jdk-summary`: `java/util/concurrent/Semaphore.release:()V` at bytecode
index 4 of `SemaphoreBulkhead.releasePermission()V`, the holder's first registered step. The canceller stops at
`AtomicInteger.compareAndSet` (index 6 of `PendingPermission.cancel(Z)Z`), the expiry at the same call in
`tryExpire` (index 6). The compiled-interval route steps 3 of the 151 instructions of the 9 methods on the three
actors' paths (`astore_1` at 12 and 94 and `astore_3` at 45 of `grantPendingPermissions`); from the holder's entry it
first refuses index 0 (`aload_0`, "unsupported frame transfer"). The monitor route admits neither entry ("counter
requires entry descriptor ()I"). The instruction the diagnostic class leaves out, `Semaphore.release` at index 61 of
`grantPendingPermissions`, has no step either, so the same route does not distinguish X4.7. The job's record equals
the probe made before registration.

**Evidence kinds, kept apart.** Legal model witness: none. Replay on original Java: the scripted histories above,
observed through public calls and, for X4.4 and X4.7, through the debugger interface; they are finite observations
and not a cover. Exhaustive SC coverage: none. Java memory model: not registered. Induction: none.

**The job.**

| | |
|---|---|
| Result | passed; one step, 75.6 s (88.0 s elapsed, 12.1 s preparation); CPU 191.1 s; peak 1,647,521,792 bytes |
| Times (2026-12-08, UTC) | written 16:15:39, announced by its commit 16:17:02, started 16:17:31, finished 16:18:59 |
| Source | commit `c061390f4fa7200fc3492d9848f03b229d07f978` (jj change `xuxqswmowokq`), plan revision 1 |
| Recorded in | the collecting checkout's commit `6bd4153e1aff` (jj change `pxzkrnvvkkrn`) when this leg ended; `project-publish` laid its outputs here by digest |
| Route attempt | 0.4 s, 45,284 KiB peak in the step's own process |

The rebuilt archives differ from the setup job's by their bytes and are bound by a fresh-build receipt
(`runs/…-45edff1f/fresh-builds.json`). The step checked the two bulkhead classes of the rebuilt fix archive against
the digests above, and the second JVMs of X4.7 reported the three subjects' digests as registered.

**Frozen check at the job's source.** `git diff --stat 4df18de2034a… c061390f4fa7… -- lib/src lib/python
examples/tools/targets` and the six publishers: not empty. `examples/tools/targets/test_workflow.py` and
`lib/src/jbmc.rs` differ, through other work on the line; the six publishers are unchanged. This attempt loads
neither file, and the step checked each frozen file it does load against the baseline's digests (seven, all equal).
Whether the attempt counts as frozen is the parent's to say.

**Case-local effort.** Adapter: 2 files, 376 lines. Caller: 4 files, 1,000 lines. Fixture: the fix's own
`SemaphoreBulkhead.java`, unchanged. No shared file changed and no proposal.

## Open beside the claims

- Whether the stop to rank is the holder's first registered step (`jdk-summary`) or the first instruction the route
  refuses from the entry (`operation`, index 0). Both are in the record.
- The frozen plan asked for a numbered target, and the brief for the strict checker starting at unwind 32 and array
  bound 96. Neither was run: this case asks the Python routes, as the round's other cases do. Whether X4 owes the
  strict checker's own stop is the parent's to say.
- X4.4's expiry runs W1's task on the actor T, not on the scheduler's worker thread. A history in which the worker
  itself runs it at a gate would need the worker's delay shortened, which the scenario's one-day wait rules out.

## Raw listings

- `runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/fix.javap.txt`: the disassembly
  of the fix's `SemaphoreBulkhead` and `PendingPermission` as the adapter read them, 673 lines, SHA-256
  `6fd2f6f37ffb3ff520151653030516744ed8b48e5af28a682d5246c7124e3b8d`.
- Outside the checkout, in `~/.cache/in-the-loop/x4-resilience4j-2506/`: `fix.SemaphoreBulkhead.javap.txt` (845
  lines, SHA-256 `abc114f5aae1d9b99a7b23084e4d99a0baa3cf98f7b73914e8c6b0d1dcc0e929`),
  `parent.SemaphoreBulkhead.javap.txt` (468 lines, `14bb54f6b85b9f60955cd49137118b62878d25eb6edbfda7b177b5f36a742ca9`),
  `fix.PendingPermission.javap.txt` (82 lines, `7e91ce795bf6017a346ee7cf74e516f07ab333bee0ba57257ff81ae6b3640c9b`),
  and `src/bulkhead-main.diff`, the pull request's change to the bulkhead module's main sources (396 lines).
