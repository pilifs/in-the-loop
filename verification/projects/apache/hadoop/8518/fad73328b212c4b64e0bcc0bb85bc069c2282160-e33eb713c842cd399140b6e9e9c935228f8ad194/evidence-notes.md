# Hadoop #8518 (T4): case notes

Position `t4-hadoop` of round 1 of `in-the-loop-concurrency-transfer-10`: a first attempt against the concurrency
library frozen at `4df18de2034a`. [Brief](pr-hadoop-8518-014646c519af-brief.md) · [Plan](plan.json) ·
[Card](../../../../../experiments/concurrency-transfer-10/cards/t4-hadoop-8518.md) ·
[Registration](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

**Leg 1 (2026-12-08): one job is queued and nothing is published yet.** The job is
`20261207-223657-pr-hadoop-8518-01464-review-16146219` (batch `pr-hadoop-8518-014646c519af-proof`), under plan
revision 3. No runner was at work when it was queued.

**Next action, for the leg that resumes:** read the job with `python3 jobs/pipeline.py view --batch
pr-hadoop-8518-014646c519af-proof`; publish with `python3 llm-dlc/tools/brief_queue.py project-publish
https://github.com/apache/hadoop/pull/8518 --revision e33eb713c842cd399140b6e9e9c935228f8ad194`; check each observed
string against the plan; write `first-attempt.json` from the job's receipt; fill in *What was observed* below; finish
`fork-story.md`. If the job failed in its harness, one diagnosis and one corrected job are allowed.

## The change, as the two class files have it

`CoderUtil.getEmptyChunk(int)` hands the Java erasure coders a shared array of zeros, kept in a private static field
that starts at 4,096 bytes. The places below are bytecode indexes of `getEmptyChunk(I)[B` in the original
`CoderUtil.class` of each pin (class digests as the plan registers them).

| Place | Parent | Landing |
|---|---|---|
| reads of the static field | 0, 8, 33 | 0, 17 |
| the method's one `monitorenter`, on `CoderUtil.class` | 16 | 16 |
| first instruction inside the monitor | 17 (line 50), before the allocation | 17 (line 56), the second read: the recheck |
| store of the static field | 20 | 32, skipped when the recheck finds enough |
| `monitorexit` on the normal path | 24 | 36 |
| first instruction of the return after the monitor | 33 (line 53): reads the static field **again** | 45 (line 63): loads the local |

- The parent allocates under the monitor without looking at the cache again, so a caller that waited replaces a
  larger array with its own smaller one. That is the brief's T4.1.
- The parent's return reads the field a third time, outside the monitor. A caller can therefore be handed an array
  another caller stored after it, shorter than it asked for. No row of the brief observes that on the JVM: T4.1 lets
  the owner finish first, and T4.8 is one free-running trial. T4.9, T4.10 and T4.12 were registered for it.

## What each claim is checked by

| Claims | Checked by | Boundary |
|---|---|---|
| T4.1, T4.2, T4.3 | `PublicCaller.ownerThenWaiter`: the owner holds the class monitor, the waiter is seen blocked on it | package adapter `EmptyChunkCalls` |
| T4.4, T4.5, T4.11 | `PublicCaller`: serial `RSRawEncoder.encode` through arrays, heap buffers, direct buffers | public |
| T4.6 | `PublicCaller.landedTest`: the landed `TestCoderUtil`, compiled from the pinned source unchanged | the test's own package |
| T4.8 | `PublicCaller.overlappingEncodes`: two encodes released together | public |
| T4.9 | `DirectedShortReturn`, mode `helper`: L held at its return in a second JVM | package adapter, debugger |
| T4.10, T4.12 | `DirectedShortReturn`, modes `encode` and `direct`: the same hold under the public encoder | public encode, debugger |
| T4.7 | `public/adapter/larger_zero_buffer_coverage.py` gives the original class to the frozen routes | frozen library, bindings only |

The cache's length is always read by `EmptyChunkCalls.capacity()`, a reflective read of the private field that calls
nothing of `CoderUtil`, so it cannot grow or repair what it measures. Every history runs in a JVM of its own and
reads `initial=4096` before its first call.

## The owner and the waiter (T4.1 to T4.3)

Both actors are started and wait at a latch before the history. The owner enters `synchronized (CoderUtil.class)`,
lets the waiter go, and polls `ThreadMXBean` until the waiter is `BLOCKED` on a `java.lang.Class` whose identity
hash is `CoderUtil.class`'s, owned by the owner's thread, with `CoderUtil.getEmptyChunk` as its top frame. Only then
does the owner make its call, and it leaves the monitor after its call has returned. A waiter standing at that
monitor has already found the 4,096-byte array too short, since nothing has stored yet. The string ends with
`gate=waiter-blocked`. A waiter blocked elsewhere or not seen blocked gives `unobserved(...)`.

## The hold at the return (T4.9, T4.10, T4.12)

`getEmptyChunk` offers no call between leaving the monitor and returning, so the history runs in a second JVM on the
same ordered class path and the first JVM stops its threads through JDWP on 127.0.0.1. The bytecode is the original.

1. S is held at index 0 until L stands at index 17. L is read as owning the class object's monitor.
2. S is let go and is seen waiting for that monitor in `getEmptyChunk`: status "waiting for a monitor", contended
   monitor the class object.
3. L is let go and is held at the first instruction of its return (33 on the parent, 45 on the landing).
4. S's thread ends while L stands there. The cache's length is read through the debugger (`while-L-held=`).
5. L is let go. The second JVM prints each caller's outcome and the final capacity.

The string ends with `gate=L-held-before-return`. The observer tells the pins apart by the line table it finds (line
50 at index 17 with last line 53 at 33, or line 56 with 63 at 45) and refuses any other shape.

**One harness correction (plan revision 2).** The first version looked for S at index 16. HotSpot reports a thread
that waits in a `monitorenter` at the next instruction's index, 17, so all four attempts stopped at the gate with
`unobserved(...)` and no tuple. The method has one `monitorenter`, so the status and the contended monitor identify
the place, and the observer now uses them.

## The landed test (T4.6)

`public/caller/org/apache/hadoop/io/erasurecode/rawcoder/TestCoderUtil.java` is the landing's file, unchanged: git
blob `d47bb802aefdc09915c04be3a162baa6c41b6780`, the fix side of the routing's second subject (SHA-256
`d2a17b76b39b78029fbe5401a9669ef9e8675392ce3db8a6f87b0ed05e7fb729`). The job checks the blob id before it measures
and keeps the check as `landed-test-source.json`. The caller calls the test's own `resetEmptyChunk()` and then
`testGetEmptyChunkDoesNotShrinkWhenCacheGrowsConcurrently()`.

- This runs the test method under the caller's launcher, not under JUnit's engine. The project's own runner ran it in
  the setup job: 8 of 8 at the landing, and 7 of 8 with the landed test on the parent, failing at line 103
  ([transplant log](../../../../../results/2026/12/06/20261206-023956-concurrency-transfer-t4-hadoop-8518-lande-1359275e/logs/3-transplant.log)).
  The review job runs the setup task's two steps again and keeps their test counts as
  `landed-test-by-project-runner.json`.
- The test needs JUnit's API, which is not in the module's runtime scope. Four jars of the same readiness bundle are
  appended after the 96 entries of the receipt's class path, each declared with its reason in
  [`caller-classpath.json`](caller-classpath.json) (SHA-256 `cb4b39dc5a800d8cfcbcc519e767d18db065ec808aea4269d669a7cf9379cf47`):
  `junit-jupiter-api-5.13.3`, `opentest4j-1.3.0`, `junit-platform-commons-1.13.3`, `apiguardian-api-1.1.2`. They come
  last, so no class of the runtime scope resolves differently.

## T4.7 and the frozen library

A probe on the setup's cached class files (class digests equal the plan's) gave the same answer on both pins. The job
records it again from its own rebuilt archives, with the disassembly it read.

- **First stop, `operation`, at entry admission:** the monitor route (`examples/tools/targets/monitor_histories.py`)
  answers "counter requires entry descriptor ()I, found (I)[B", and its other receiver model wants
  `(Ljava/lang/String;Ljava/lang/String;)Z`. Its program refuses construction: "ticket method must access one
  identified int field of the receiver". 0 states, 0 transitions, no witness.
- **First instruction refused, admission set aside (a diagnostic, no verdict):** index 0 of `getEmptyChunk(I)[B`,
  `getstatic emptyChunk:[B`, "unsupported reachable instruction at 0: getstatic". This is the card's static reference
  field.
- **Asked about each instruction alone**, the stepper steps 9 of the parent's 23 and 18 of the landing's 33. It
  refuses every read and store of the static field, both `arraylength`, the allocation, the class constant, the
  comparisons, both returns, and the monitor instructions ("unbound monitor": the route knows a receiver's monitor,
  not a class's).
- **Memory model:** the read-source route (`field_order.py`) answers "register two distinct entries on one exact
  final direct Object receiver". The plain read outside the monitor has no memory-model evidence.
- No transition rule, JDK summary or stand-in for the helper was written. Whatever the job observes, T4 is not a
  core transfer on this attempt, and the parent's short return (T4.9) is a schedule read from the bytecode and
  replayed on original Java, not a witness obtained by the route.

**The frozen check at this leg's base (`2eb994b002cc`).** The registration's command is not empty for the three
folders: `examples/tools/targets/test_workflow.py` and `lib/src/jbmc.rs` differ from the baseline, as they did in
the Pulsar case, through other work on the line. Neither is loaded by this attempt. The six publishers are
unchanged. Whether the attempt counts as frozen is the parent's to say.

## What was done before the job, in order

1. Read the brief, plan, card, registration, routing, handoff and receipt `0d50af0c2848`; read both pins' sources
   from the local mirror and disassembled both cached class files.
2. Probed the frozen routes on the cached class of each pin.
3. Wrote the caller and compiled it. No history ran.
4. **Plan revision 1, 2026-12-08T12:54:29Z:** T4.9 and T4.10 added; gate events in the tuples of T4.1 to T4.3;
   predicted strings for T4.6 and T4.8; the pin of `public/runtime.json`. No evidence seen.
5. Harness check on the cached archives: 14 of 18 strings as registered, T4.9 and T4.10 `unobserved` on both pins.
6. **Plan revision 2, 12:56:58Z:** how the waiting caller is seen (above). No predicted string changed.
7. Harness check: 18 of 18 as registered.
8. **Plan revision 3, 13:00:24Z:** T4.11 and T4.12, the direct-buffer consumer, before either had run.
9. Harness check: 22 of 22 as registered. A harness check is not evidence.
10. Submitted the job.

## Reused, and from where

- From the Commons Pool #452 case of this family (`verification/projects/apache/commons-pool/452/baa9891e…-e2c3d1f7…`,
  at this line): the job step `public/adapter/review_idle_place.py`, the coverage adapter
  `one_idle_place_coverage.py`, the `Actor` and the debugger scaffold of `OverlappingReturns.java`, each copied and
  rewritten here. No rule was carried over.
- The setup of `verification/setups/concurrency-transfer-10` (receipt `0d50af0c2848`): both builds, the runtime
  closure of `hadoop-common-project/hadoop-common`, and the bundle's test libraries.
- No earlier Hadoop example, review or fixture exists.

## Predictions considered and not registered

No `Remaining defect` claim is registered: nothing read gives a reason to predict one on the landing.

- **The plain read outside the monitor**, on both pins. The landing checks the length of the very reference it read
  before using it, so a stale read only sends a caller to the monitor. No concrete prediction, as the brief says.
- **A dirtied zero array.** In the landed tree `getEmptyChunk` has two callers, both `CoderUtil.resetBuffer`
  overloads, and both only read the array. No caller can write it.
- **The cache keeps the largest request for the life of the class.** That holds on both pins in serial use (the
  parent shrinks only through the race), and the landing's comment states it as intent. A bound on it would be a
  design question that changes no conclusion here, so no maintainer question is registered.
- **A short return on the parent's fast path** (the two reads at 0 and 8) needs a third call. It has the root of
  T4.9 and lies outside the two-call domain.

## Open beside the claims

- **Naming the first stop.** Entry admission is filed under `operation`, as in the Commons Pool case. The first
  refused instruction (index 0, the static read) is `operation` too; the class monitor at 16 would be `lock`.
- **T4.8's parent side** permits two outcomes. Its registered fragments hold for exactly those two; the event order
  and the parent's final capacity are recorded and not predicted.

## What was observed

Nothing yet: the job has not run.
