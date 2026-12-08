# Pulsar #25988 (T2): case notes

Position `t2-pulsar` of round 1 of `in-the-loop-concurrency-transfer-10`: a first attempt against the concurrency
library frozen at `4df18de2034a`. [Brief](pr-pulsar-25988-5088fbc04987-brief.md) · [Plan](plan.json) ·
[Card](../../../../../experiments/concurrency-transfer-10/cards/t2-pulsar-25988.md) ·
[Registration](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

- **Leg 1 (2026-12-08).** Plan revision 1 is in force (`plan.json`, SHA-256 `5eefefbe29b1…`). One job is queued and has
  not run: `20261207-223121-pr-pulsar-25988-5088-review-a9f129ca`, batch `pr-pulsar-25988-5088fbc04987-proof`, row
  `review`. Nothing has been measured. No review is rendered yet.
- **Next action, for leg 2.** Read `python3 jobs/pipeline.py view --batch pr-pulsar-25988-5088fbc04987-proof`. When the
  job is collected, run
  `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/pulsar/pull/25988 --revision fbcfacf324ef02c7c6fe639056fc7aa779262767`,
  read `review.md` against the ten claims, write the job's numbers under *What was observed*, write
  `first-attempt.json` (the campaign's row; the shape is in the Commons Pool case), bring `fork-story.md` up to date
  and commit. A result on another line is read from its commit by the publisher: no merge is needed.
- **If the job stops.** A `harness` or `setup` stop gets one diagnosis and one corrected attempt. Any other stop is
  recorded where it occurred. Publishing while a job is queued and unseen crashes (Commons Pool case, `proposals/`):
  publish after collection.

## What each claim is checked by

| Claims | Checked by | Boundary |
|---|---|---|
| T2.1, T2.2 | `ScheduledTriggers` in a second JVM, both callers stopped after the empty read | package adapter, debugger |
| T2.3, T2.4, T2.8 | `PublicCaller`, serial calls through `EvictionTrigger` | package adapter |
| T2.5, T2.7 | `PublicCaller`, public `EntryCache.insert` only | public |
| T2.6 | `ScheduledTriggers`, B stopped at the return while A's work runs | package adapter, debugger |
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

## The fixture

The manager and the cache are made by the original public constructor and `getEntryCache`. The factory and the
ledger the manager is given are fixture subclasses made without running a constructor, as the mocks of the upstream
`EntryCacheManagerTest` are: the original `ManagedLedgerImpl` constructor needs a BookKeeper client, and the
factory's starts timers of its own. The factory answers the manager's four questions (a real
`ManagedLedgerFactoryConfig`, a real `ManagedLedgerFactoryMBeanImpl`, the recording executor, an age limit of one
hour for the periodic pass). The scheduler is a real `OrderedScheduler` and telemetry is `OpenTelemetry.noop()`.
The periodic pass of T2.7 is the manager's public `doCacheEviction()` run on the recorder's worker thread.

## T2.9, T2.10 and the frozen library

A probe on the setup's cached archives (not evidence; the job records the same under `runs/`) showed where the
frozen routes stop. Both pins give the same answer for T2.9.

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

**The frozen check at this job's source.** `jj diff --stat --from 4df18de2034a --to @-` over `lib/src`, `lib/python`
and `examples/tools/targets` is not empty on this line: `examples/tools/targets/test_workflow.py` and
`lib/src/jbmc.rs` changed (`aaad2f75cf`, `9a6b7089c4`, neither this case's). Neither is loaded by this attempt. The
seven route files the baseline record lists have its digests (the job checks them), and the three helpers it does
not list (`change_inventory.py`, `runtime_jar.py`, `jvm_disassembly.py`) are unchanged since the baseline commit. The
six publishers are unchanged. Whether the attempt counts as frozen is the parent's to say.

## What was done before the job, in order

1. Read the brief, plan, card, registration, routing, handoff and the receipt `9552c2c0497a`; read both pins'
   sources from the local mirror. The one changed file differs in three lines.
2. Probed the frozen routes on the cached manager class of each pin (class digests equal the plan's).
3. Wrote the caller and compiled it. No history ran.
4. Registered plan revision 1 at 2026-12-08T09:31:14Z: the gate event at the end of the predicted tuples of T2.1,
   T2.2 and T2.6, and the pin of `public/runtime.json`. `plan-revisions/1.json` records no evidence seen.
5. Harness check on the cached archives, after registration: 16 of 16 strings as registered. It is not evidence.
6. Submitted the job.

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

## Open beside the claims

- **Maintainer question (T2.8):** does the return documentation promise the in-progress handle when a configuration
  change has raised the threshold above the current size?
- **Naming the first stop.** The route's first refusal from the entry is `aload_0` at index 0 (`operation`); the first
  registered step it refuses is the marker read at index 27 (`jdk-summary`). These notes name the second, since the
  route takes intervals with a supplied entry state, and keep the first on record.

- **The check after this case's first commit (`bd128c612c`) reported 6 errors, all of one kind and none on that
  commit.** The trace lines of four ancestor commits (`kprummyvxtyx`, `kxqxyrvnmtyy`, and the two landed Commons Pool
  commits `rrzypnzukmms`, `lsxvuzzkklmz`) name logs of three other sessions whose manifests in this tree do not list
  them. `python3 llm-dlc/tools/sync.py adopt-logs` answers 0 missing bytes and 6 trace lines with no binding here:
  the manifests that list them are in the default checkout and in two other proof lines ("land that line"). A
  merge is the landing's to make, so nothing was changed here.

## What was observed

To be written from the collected job.
