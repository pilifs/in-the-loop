# Pulsar #25988 (T2): case notes

Position `t2-pulsar` of round 1 of `in-the-loop-concurrency-transfer-10`: a first attempt against the concurrency
library frozen at `4df18de2034a`. [Brief](pr-pulsar-25988-5088fbc04987-brief.md) · [Plan](plan.json) ·
[Card](../../../../../experiments/concurrency-transfer-10/cards/t2-pulsar-25988.md) ·
[Registration](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

The review is published and final for this case: [`review.md`](review.md), under plan revision 2. No job is pending
and no leg is asked for.

- **Leg 1 (2026-12-08).** Plan revision 1, the caller, the frozen-route attempt and the first job
  (`20261207-223121-pr-pulsar-25988-5088-review-a9f129ca`), committed as change `rkpxowltkntx`.
- **Leg 2 (2026-12-08).** The first job passed and its review is kept as
  [`review-under-revision-1.md`](review-under-revision-1.md): all sixteen sides of T2.1 to T2.8 as predicted, T2.9 and
  T2.10 open at the first stop below. The campaign's row is [`first-attempt.json`](first-attempt.json). Plan revision
  2 then registered one further claim, T2.11, and the second job
  (`20261207-223121-pr-pulsar-25988-5088-review-8c9acb04`, change `zwqovonykqrp`) ran and was collected within the leg.
  It observed T2.11 as registered on both pins and repeated the other twenty sides without a difference.
- **What stays open.** T2.9 and T2.10, at the first stop of the frozen library, with their receipts. Two maintainer
  questions (T2.8, T2.11). Three remaining defects observed on both pins (T2.7, T2.8, T2.11).

## What each claim is checked by

| Claims | Checked by | Boundary |
|---|---|---|
| T2.1, T2.2 | `ScheduledTriggers` in a second JVM, both callers stopped after the empty read | package adapter, debugger |
| T2.3, T2.4, T2.8 | `PublicCaller`, serial calls through `EvictionTrigger` | package adapter |
| T2.5, T2.7 | `PublicCaller`, public `EntryCache.insert` only | public |
| T2.6 | `ScheduledTriggers`, B stopped at the return while A's work runs | package adapter, debugger |
| T2.11 | `InsertBeforeClearing`, the worker stopped between completion and clearing | public insert, package adapter, debugger |
| T2.9, T2.10 | `public/adapter/shared_eviction_coverage.py` gives the original class to the frozen routes | frozen library, bindings only |

The recorder's log is the independent count of admissions in every row: it is never derived from a returned future.
The owner of a returned future is read after the tuple's other fields: accepted jobs are run one at a time, and
the job after which a future is complete was submitted by its owner.

## The schedule observer (T2.1, T2.2, T2.6)

`triggerEvictionWhenNeeded()` offers no call between its read of the marker and its conditional update, so the
history runs in a second JVM on the same ordered class path and the first JVM stops its threads through JDWP on
127.0.0.1. The bytecode is the original one. The two places are found by the line the class file records, and
both pins record a local variable table, so the observer also reads each thread's own local.

| Place | Parent | Landing | What a thread standing there has done |
|---|---|---|---|
| line 145, first instruction | index 38 | index 38 | read the marker at index 27, found it null (`ifnonnull` at 35 not taken), made no update yet |
| conditional update | index 47, `updateAndGet` | index 54, `compareAndSet` | |
| line 152, first instruction | index 66 | index 71 | left the loop with the future it returns |

- **`gate=both-read-empty`.** B is kept at its thread start until A stands at line 145. A and then B are stopped
  there. With both stopped, the marker's own `value` field and each thread's local `evictionCompletionFuture` are
  read as null. One is released, and the other only after the first thread has ended.
- **`gate=selected-then-cleared`.** B is stopped at line 152 with its local being the very object the marker
  holds. The second JVM is told, runs A's accepted runnable to its end and says so. The marker is read as null,
  B is still at line 152, and B is released.
- Anything else gives `unobserved(...)`, which matches no prediction on either pin.

## The hold on the worker (T2.11)

The job's body, `lambda$triggerEvictionToMakeSpace$0`, ends with `evictionCompletionFuture.complete(null)` (line 165)
and `evictionInProgress.set(null)` (line 166), the same lines and indexes on both pins.

| Place | Index, both pins | What the worker standing there has done |
|---|---|---|
| `CompletableFuture.complete` | 6 | |
| line 166, first instruction | 10 | returned from `complete`; has not called `set` |
| `AtomicReference.set` | 15 | |

- **`gate=completed-not-cleared`.** The worker thread is stopped at index 10. The marker's `value` field is read as a
  future whose own `result` field is set. The second JVM is told, inserts one byte publicly on thread C, reads the
  recorder, calls the trigger and says so. The worker is read as still at index 10 and the marker as still that
  future, and the worker is released.
- The line's second location (index 28) is the copy of the `finally` block on the exceptional path. It is not armed.
- The history ends with a public insert on thread D after the job ended: the same insertion outside the window.

## The fixture

The manager and the cache are made by the original public constructor and `getEntryCache`. The factory and the
ledger the manager is given are fixture subclasses made without running a constructor, as the mocks of the upstream
`EntryCacheManagerTest` are: the original `ManagedLedgerImpl` constructor needs a BookKeeper client, and the
factory's starts timers of its own. The factory answers the manager's four questions (a real
`ManagedLedgerFactoryConfig`, a real `ManagedLedgerFactoryMBeanImpl`, the recording executor, an age limit of one
hour for the periodic pass). The scheduler is a real `OrderedScheduler` and telemetry is `OpenTelemetry.noop()`.
The periodic pass of T2.7 is the manager's public `doCacheEviction()` run on the recorder's worker thread.

## T2.9, T2.10 and the frozen library

The first job's records under `runs/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca/shared-eviction-coverage/`
show where the frozen routes stop, as a probe on the setup's cached archives had before it. Both pins give the same
answer for T2.9.

- **T2.9, first stop `jdk-summary`:** `java/util/concurrent/atomic/AtomicReference.get:()Ljava/lang/Object;` at
  index 27 of `triggerEvictionWhenNeeded()Ljava/util/Optional;`, the marker read. The compiled-interval route
  (`examples/tools/targets/frame_transfer.py`) steps a local reference store and the compare-and-set and exchange
  of an `Object[]` element through a VarHandle. It stepped 3 of the entry's 37 instructions on the parent and 3 of
  41 on the landing, and from the entry it first refuses index 0 (`aload_0`). The monitor route refuses the entry
  ("counter requires entry descriptor ()I"). The public-entry binding wants a public method. 0 states, 0
  transitions, no witness.
- **T2.10, first stop `jdk-summary`:** the installation itself, `AtomicReference.updateAndGet` at index 47 on the
  parent and `AtomicReference.compareAndSet` at index 54 on the landing. The per-installation rule checks a concrete
  successor graph, and none can be built from this class. No certificate, so no bound was removed.
- Further registered steps the route refuses, by index: size read 4 (`AtomicLong.get`), return 67 / 72
  (`Optional.of`), submission 14 of `triggerEvictionToMakeSpace` (`ScheduledExecutorService.execute`), completion 6
  and 24 and clearing 15 and 33 of `lambda$triggerEvictionToMakeSpace$0`.
- No transition rule, JDK summary or stand-in for the manager was written. T2 is not a core transfer on this
  attempt. The parent's two-job schedule is replayed on original Java by T2.1 and T2.2, which is a different kind
  of evidence from a witness obtained by the route.

**The frozen check at the first job's source.** The registration's command,
`git diff --stat 4df18de2034a… 0f45a83ecb03… -- lib/src lib/python examples/tools/targets` with the six publishers,
is not empty: `examples/tools/targets/test_workflow.py` and `lib/src/jbmc.rs` changed (changes `rwktwtwtwlts` and
`vyvyqyxvtsoq`, neither this case's). Neither is loaded by this attempt. The seven route files the baseline record
lists had its digests in the job (`frozenFilesAtBaseline` in each side's record), and three helpers it does not
list (`change_inventory.py`, `runtime_jar.py` and the disassembly reader) are unchanged since the baseline commit.
The six publishers are unchanged. Whether the attempt counts as frozen is the parent's to say.

## What was done before the job, in order

1. Read the brief, plan, card, registration, routing, handoff and the receipt `9552c2c0497a`; read both pins'
   sources from the local mirror. The one changed file differs in three lines.
2. Probed the frozen routes on the cached manager class of each pin (class digests equal the plan's).
3. Wrote the caller and compiled it. No history ran.
4. Registered plan revision 1 at 2026-12-08T09:31:14Z: the gate event at the end of the predicted tuples of T2.1,
   T2.2 and T2.6, and the pin of `public/runtime.json`. `plan-revisions/1.json` records no evidence seen.
5. Harness check on the cached archives, after registration: 16 of 16 strings as registered. It is not evidence.
6. Submitted the job.

Leg 2, in order:

7. The first job was `recorded-elsewhere` (commit `70f7aa559a7a`, not on this line). `project-publish` read it from
   there, laid its eight outputs under `runs/` by digest and wrote `review.md` and `review.json`, kept as
   `review-under-revision-1.md` and `.json`.
8. Wrote `first-attempt.json` from the job's receipt and records.
9. Wrote `InsertBeforeClearing.java` and compiled it. No history ran.
10. Registered plan revision 2 at 2026-12-08T11:16:06Z: claim T2.11 and its maintainer question.
    `plan-revisions/2.json` records that the first job's evidence had been seen; T2.11 changes no earlier claim.
11. Harness check on the cached archives, after registration: 18 of 18 strings as registered. It is not evidence.
12. Submitted the second job and committed (change `zwqovonykqrp`). A runner took it within minutes.
13. The second job was collected (commit `39b47d147715`, not on this line). `project-publish` read it from there,
    laid its eight outputs under `runs/` and wrote the review under revision 2.

## Reused, and from where

- From the Commons Pool #452 case of this family (`verification/projects/apache/commons-pool/452/baa9891e…-e2c3d1f7…`,
  at this line): the job step `public/adapter/review_idle_place.py` and the debugger hold of
  `public/caller/OverlappingReturns.java`, each copied and rewritten here. No rule was carried over.
- The setup of `verification/setups/concurrency-transfer-10` (receipt `9552c2c0497a`): both builds and the runtime
  closure of `managed-ledger`, 143 class path entries a side.
- No earlier Pulsar example, review or fixture exists.

## Predictions considered and not registered

- **A rejected submission** leaves the marker installed with a future nobody completes, on both pins. The executor
  rejects only after the factory's shutdown, which the plan's domain excludes, and the path is not the one the pull
  request changed.
- **After T2.7**, A's late runnable clears B's marker and a third trigger would queue a third job. It is the same
  defect as T2.7, one step further.
- The comment "While the eviction is running we stop inserting entries in the cache" no longer describes
  `insert`. T2.7 already shows both inserts succeed with a job pending.
- **An eviction that throws** still completes its future normally, since the `finally` block calls `complete(null)`.
  Nothing in either pin gives a reason to expect `doEvictToWatermarkWhenOverThreshold()` to throw in this domain.

Registered in leg 2 as T2.11, from the same reading: between the job's `complete(null)` and its `set(null)` the
marker names a completed future, and a trigger that reads it there submits nothing on either pin.

## Open beside the claims

- **Maintainer question (T2.8):** does the return documentation promise the in-progress handle when a configuration
  change has raised the threshold above the current size?
- **Naming the first stop.** The route's first refusal from the entry is `aload_0` at index 0 (`operation`); the first
  registered step it refuses is the marker read at index 27 (`jdk-summary`). These notes name the second, since the
  route takes intervals with a supplied entry state, and keep the first on record.

- **Maintainer question (T2.11):** is an insertion above the threshold that meets a completed, not yet cleared marker
  meant to get no eviction cycle of its own, until the next insertion or periodic pass?
- **The check after this case's first commit (change `rkpxowltkntx`) reported 6 errors, all of one kind and none on
  that commit.** The trace lines of four ancestor commits (`kprummyvxtyx`, `kxqxyrvnmtyy`, and the two landed Commons
  Pool commits `rrzypnzukmms`, `lsxvuzzkklmz`) name logs of three other sessions whose manifests in this tree do not
  list them. `python3 llm-dlc/tools/sync.py adopt-logs` answers 0 missing bytes and 6 trace lines with no binding
  here: the manifests that list them are in the default checkout and in two other proof lines ("land that line"). A
  merge is the landing's to make, so nothing was changed here. After leg 2's commit (change `zwqovonykqrp`) the same
  check reports 10: the same four ancestor commits now also name a log of a fourth session (`b98715ed96e2`).

## What was observed

**First job, `20261207-223121-pr-pulsar-25988-5088-review-a9f129ca`, plan revision 1.** Passed: one step in 201 s (227 s
with preparation), 505.5 CPU seconds, peak 3.6 GiB (3,883,343,872 bytes) against an estimate of 20 minutes and 6 GiB.
It waited 12 h 22 min for a runner. Source: change `rkpxowltkntx` (commit `0f45a83ecb03`).

| Claims | Sides | Observed |
|---|---|---|
| T2.1, T2.2 (intent, variation) | 4 | as predicted: two jobs and two futures on the parent in either release order, one job and one shared future on the landing, with `gate=both-read-empty` |
| T2.3, T2.4, T2.5 (controls) | 6 | as predicted, the same on both pins |
| T2.6 (challenge) | 2 | as predicted, the same on both pins, with `gate=selected-then-cleared` |
| T2.7, T2.8 (remaining defects) | 4 | as predicted, the same on both pins: the pull request left both in place |
| T2.9 (coverage) | 2 | open. First stop `jdk-summary`: `AtomicReference.get` at index 27 of `triggerEvictionWhenNeeded()`. 0 states, 0 transitions, no witness |
| T2.10 (induction) | 2 | open. First stop `jdk-summary`: `AtomicReference.updateAndGet` at index 47 (parent), `AtomicReference.compareAndSet` at index 54 (landing). No certificate; neither bound removed |

- The frozen route stepped 3 of 37 instructions of the entry on the parent and 3 of 41 on the landing, none of the 8
  of `triggerEvictionToMakeSpace` and 1 of the 23 of the job's body. Each side's attempt took 0.24 s and 112 MiB.
- The kinds of evidence, kept apart: sixteen finite observations on the original JVM, of which T2.1 and T2.2 on the
  parent are a replay of the two-job schedule on original Java. No legal model witness, no exhaustive coverage, no
  memory-model evidence and no inductive result.
- The class and archive digests in the job's records equal the plan's and the brief's on both pins.

Raw listings the job kept, by path under `runs/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca/shared-eviction-coverage/`:

| File | SHA-256 | What it shows |
|---|---|---|
| `parent.javap.txt` | `d9cdf0d1ec32ab340e2e02e42ae079d93d69e9e65ac7b0c837abcee4f9f88fc7` | the parent's manager class, instruction by instruction (607 lines): `updateAndGet` at index 47 of the entry |
| `fix.javap.txt` | `fa4cfb3f789a62316768a7cd814787bd9d919e747c03c610ebaba73c938ccf47` | the landing's manager class, instruction by instruction (599 lines): `compareAndSet` at index 54 of the entry |

**Second job, `20261207-223121-pr-pulsar-25988-5088-review-8c9acb04`, plan revision 2.** Passed: one step in 189 s
(203 s with preparation), 493.3 CPU seconds, peak 3.4 GiB (3,690,119,168 bytes). Source: change `zwqovonykqrp` (commit
`debc8870287d`).

| Claims | Sides | Observed |
|---|---|---|
| T2.11 (remaining defect) | 2 | as predicted, the same on both pins, with `gate=completed-not-cleared`: C's insert returns true at 100 bytes and the recorder still lists `[A]`; a trigger there returns A's own future, already completed; nothing is pending when A's job ends; D's insert after the clearing is accepted, `[A,D]` |
| T2.1 to T2.8 | 16 | each side the same string as in the first job |
| T2.9, T2.10 | 4 | open at the same first stops; `first-stop.json` equals the first job's apart from the job id; 0 states, 0 transitions |

- The pull request left T2.11 in place, as it did T2.7 and T2.8. Whether it is a defect or accepted slack is the
  maintainer question under *Open beside the claims*: the periodic pass or the next insertion does schedule a cycle.
- The second job's two listings have the same SHA-256 as the first job's (`d9cdf0d1…` parent, `fa4cfb3f…` landing).
