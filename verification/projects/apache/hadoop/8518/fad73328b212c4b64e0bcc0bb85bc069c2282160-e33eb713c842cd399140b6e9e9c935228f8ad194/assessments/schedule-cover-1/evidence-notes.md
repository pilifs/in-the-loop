# Hadoop #8518, reassessment `schedule-cover-1`: notes

Round 2 of the concurrency transfer study, case T4. The question: what does the schedule explorer, as it landed,
establish on "each of two concurrent callers of `CoderUtil.getEmptyChunk(int)` gets enough zero bytes, and the
cache keeps the larger capacity"? The first review of this pair is sealed and is read, not written:
[review](../../review.md) · [first attempt](../../first-attempt.json).

## Where this case stands

**Done in one leg (2026-12-08): registered, measured, published. T4 is a repaired core transfer by round 2's
rule, with a new shared feature and never added to round 1's count. Scoring is the parent's.**

- The explorer's search of the landed archive is complete, the independent checker accepts it, and every
  schedule ends in a registered observation.
- The explorer's own search of the parent archive found both predicted violations, a shrunk cache and a short
  return to the larger caller, and ran each a second time itself.
- All 28 review rows are as predicted: 22 caller observations, 5 schedule covers, 1 schedule counterexample.
  [Review](review.md) · [Record for the round](repaired-attempt.json)
- Plan revision 1 pins [`schedule-cover.json`](schedule-cover.json) (SHA-256
  `8fee6b0682a317c4daeb05aaa0f05b74de6778a019061a659adcfd57f488a5b7`) and moves the route's asset to this
  assessment's own [`public/`](public). The plan in force has SHA-256
  `743c4eec4b5cf15dfe663915a902237532c7a38de65a33c2c4644fc7996d9afd`.
- One job, `20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb` (batch `pr-hadoop-8518-a4632fba7da9-proof`),
  one step: [`public/adapter/review_larger_zero_buffer_schedules.py`](public/adapter/review_larger_zero_buffer_schedules.py).
- No further claim was registered, no prediction was revised, and nothing under `proposals/`: no defect or
  missing piece of the shared code was met.

Still open, and not addressed by anything here: the Java memory model for the plain read outside the monitor,
any induction over later calls or more callers, and every schedule of the public `encode` calls themselves
(see *Kinds of evidence* and *What stays open*).

## The change, as the two pins have it

`CoderUtil` keeps one static zero array, 4,096 bytes at class initialization, and `getEmptyChunk(int)` hands it
out to every Java erasure coder that clears a buffer.

- **Parent.** The method compares the cache's length with the request outside any lock and returns the field if
  it is long enough. Otherwise it stores a new array of exactly the requested length under the class monitor,
  without looking at the cache again, and after the monitor it returns whatever the field holds then. A caller
  that waited for the monitor with a small request therefore replaces a larger array, and a caller that has
  left the monitor can be handed an array another caller stored after it.
- **Landing.** The method reads the field once into a local, rechecks under the class monitor, allocates only
  when the cache is still too short, and returns the reference it checked or allocated.

The disassembly of each pin's class, kept from the first review's work and not in the checkout:
`~/.cache/in-the-loop/t4-hadoop-8518/parent.CoderUtil.javap.txt` (406 lines, SHA-256 `94fc6e8435c0ecd07faed332f8644eb29ed759820f5b4f20d9bdb159fdd72f8b`: the
parent's helper is 37 bytes of code with three reads of the field, at 0, 8 and 33, and one store at 20 between
the monitor instructions at 16 and 24) and `~/.cache/in-the-loop/t4-hadoop-8518/fix.CoderUtil.javap.txt`
(421 lines, SHA-256 `b83009f769924f261e6ca8689ef64064d32460a77441ad4dc23d38573c1faf5a`: the landing's helper reads the field at 0 and again at 17 inside the monitor,
stores at 32 and returns a local).

## What is registered

The claims are in [`plan.json`](plan.json); the schedule questions in [`schedule-cover.json`](schedule-cover.json).
An observation is three numbers: what actor 0's own call returned, what actor 1's own call returned, and the
cache's length after both calls, read by reflection with no further call to the helper.

| Claim | Scenario | Actors | Allowed | Parent | Landing |
|---|---|---|---|---|---|
| T4.7 · Formal obligation | [`LargerCacheKeptByTwoRequests`](public/scenario/LargerCacheKeptByTwoRequests.java) | 8,194 bytes; 4,097 bytes; no gate | `8194,4097,8194` · `8194,8194,8194` | refuted | established |
| T4.13 · Control | [`SmallerOwnerLeavesLargerCache`](public/scenario/SmallerOwnerLeavesLargerCache.java) | 4,097 bytes while owning the class monitor; 8,194 bytes | `4097,8194,8194` · `8194,8194,8194` | established | established |
| T4.14 · Control | [`EqualRequestsGetEqualArrays`](public/scenario/EqualRequestsGetEqualArrays.java) | 4,097 bytes twice | `4097,4097,4097` | established | established |

Registered beside the verdicts, each with what it is predicted to give, and none of them deciding a row:

- **Observations reached.** T4.7 on the landing: both allowed ones. T4.7 on the parent: those two, and
  `8194,4097,4097` and `4097,4097,4097`. T4.13: both allowed ones on both pins. T4.14: its one.
- **Two kinds of parent witness for T4.7, reported apart.** `8194,4097,4097` is a shrink witness: the 4,097-byte
  array replaced the 8,194-byte one and the larger caller still got its own array. `4097,4097,4097` is a
  short-return witness: the larger caller's own call returned the 4,097-byte array. A small final capacity
  alone does not show the second.
- **Store check**, read from every run's record: the stores into the cache in order, each as the size its actor
  asks for. Landing: no smaller array stored after a larger one, no caller short. Parent: some of each.
  Everywhere: the final capacity is the size of the last store.
- **Monitor order for T4.13**, read from every run's record: who took the class monitor first, and whether the
  larger caller was blocked on it in the helper meanwhile. A contended smaller-first run must exist; the
  observation must be the one of the first owner. One directed history (schedule `[0, 1]`) is run twice by the
  explorer's controller: the larger caller blocks before the smaller one has called the helper.
- **Three controls of T4.7's evidence.** Swapped actor labels must turn the landing's cover into `refuted`. The
  landing's records without one order must be refused by the independent checker. An observer that calls the
  helper again before reading the capacity ([`RepairingReadHidesShrunkCache`](public/scenario/RepairingReadHidesShrunkCache.java))
  must report every shrink-only schedule of the parent as an allowed observation.

### What was shaped in the scenarios

- The helper is package-private. The scenarios call it through `EmptyChunkCalls`, the first review's class in
  Hadoop's package, compiled with each scenario and registered by digest: a package-local boundary, as the card
  says.
- `setup()` reads the cache's length by reflection, which initializes `CoderUtil`, and does not call the helper:
  a warm-up of the slow path would change the state under study. The JVM's first call of the helper is an actor's.
- T4.13's first actor takes `CoderUtil.class` as a monitor around its call. That is the control's own shape, and
  the helper's `monitorenter` in that actor is a re-entry.

## Probes before the job (not evidence)

Each scenario was run once on the setup's cached archives under the probe's cap, to see that it runs under the
controller. Every one completed, with no refusal, no clock read and an empty `ranWhole`:

| Scenario | Side | Runs | Transitions | Observations |
|---|---|---|---|---|
| `LargerCacheKeptByTwoRequests` | landing | 31 | 666 | the two allowed |
| `LargerCacheKeptByTwoRequests` | parent | 85 | 1,903 | the two allowed, `8194,4097,4097` (first at run 1), `4097,4097,4097` (first at run 2) |
| `SmallerOwnerLeavesLargerCache` | landing, parent | 19, 19 | 457, 459 | the two allowed |
| `EqualRequestsGetEqualArrays` | landing, parent | 29, 77 | 608, 1,721 | `4097,4097,4097` |
| `RepairingReadHidesShrunkCache` | parent | 85 | 1,903 | `8194,8194,8194`, `8194,4097,8194`, `4097,4097,8194` |

The job step's schedule part was then rehearsed in a scratch copy outside the checkout (106 seconds for the six
explorations and the controls), and its six rows were given to the publisher's own qualification
(`project_schedule_cover.qualify`), which accepted them. None of this is a result: the job measures on archives
it rebuilds and binds to the receipt.

## Kinds of evidence, kept apart

- **Finite JVM observations:** the eleven caller histories, T4.1 to T4.6 and T4.8 to T4.12, the first review's
  caller unchanged.
- **Exhaustive sequentially consistent coverage of original bytecode:** T4.7, T4.13 and T4.14, for one initial
  state (the 4,096-byte cache) and one call an actor.
- **A replay on original Java:** the two further runs of each parent witness, and T4.13's directed history.
- **Java memory model:** none. The landing still reads the plain static field outside the lock. Whether every
  unsynchronized reader then sees an array long enough is an open memory-model question, as the first review
  left it. A schedule cover says nothing about it.
- **Induction:** none. One call an actor from one initial state; no claim about later calls or more callers.

## Remaining defects and maintainer questions

None registered. The brief predicts none on the landing, and reading the landed helper gives no reason for one:
under the monitor it replaces the cache only by a longer array, and it returns a reference it measured itself.
The plan carries no maintainer question.

## What this assessment reuses

- The first review's caller, question file and runtime manifest, byte for byte, from
  `verification/projects/apache/hadoop/8518/fad73328…-e33eb713…/public` at the line's commit `62ad168c7134`
  (digests checked against that folder when they were copied).
- The setup of the family, receipt `0d50af0c2848`, unchanged.
- No numbered example and no shared fixture.

## What was observed

The job passed in 3m33s at a peak of 2.3 GiB (213 s for the step, 403 CPU-seconds; the schedule part took 107 s).
It ran at source commit `08d832e8c76b`, and its result is recorded in commit `ba2a6309945a` of the main line.
[Run folder](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb) ·
[Summary of the explorations](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover-summary.json)

### Caller histories

Eleven histories on each pin, 22 observations, all as registered.

- **T4.6**, the landed test: fails on the parent at `TestCoderUtil.java:103`, the waiting caller's assertion, and
  passes on the landing. The copy the caller compiles is the pinned blob, unchanged. Under the project's own
  runner in this job's rebuild the landing ran 8 tests and the parent its own 7, none failing.
- **T4.8**, one free-running trial a pin: zero parity for both callers on both pins and a final capacity of
  8,194. The parent's exception was not seen there. It is seen under the staged schedules of T4.10 and T4.12.

### Explorations

Every one of the six is complete, with no refusal, no clock read and an empty `ranWhole`: nothing ran whole
between the actors. Each read the helper class from the side's own archive and held its digest to the plan's.

| Claim, side | Predicted | Verdict | Runs | Transitions | Instructions | Observations reached (runs) |
|---|---|---|---|---|---|---|
| T4.7, landing | established | established | 31 | 666 | 1,914 | `8194,8194,8194` (19), `8194,4097,8194` (12) |
| T4.7, parent | refuted | refuted | 85 | 1,903 | 3,915 | `8194,8194,8194` (16), `8194,4097,8194` (24), `8194,4097,4097` (30), `4097,4097,4097` (15) |
| T4.13, landing | established | established | 19 | 457 | 1,360 | `4097,8194,8194` (17), `8194,8194,8194` (2) |
| T4.13, parent | established | established | 19 | 459 | 996 | `4097,8194,8194` (17), `8194,8194,8194` (2) |
| T4.14, landing | established | established | 29 | 608 | 1,718 | `4097,4097,4097` (29) |
| T4.14, parent | established | established | 77 | 1,721 | 3,534 | `4097,4097,4097` (77) |

The observations reached are exactly the ones registered for each exploration.

### The parent's two witnesses for T4.7

Both were found by the explorer's own search, at runs 1 and 2, and the explorer ran each a second time itself.
The job step ran each twice more with the explorer's controller: same choices, instructions and observation.

- `runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.7/parent/witness.txt` (30 lines,
  SHA-256 `47b51c5f50f7e2d8e01a2729661f6536014ab3623cb78fa68872c5ab98d1e36f`): the helper's transitions of both
  schedules, by position, actor and instruction index.
- `runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.7/parent/witness-replays.json`
  (65 lines, SHA-256 `0abfcb60125d3ea7e8aa8bc0b32452bed8f52fad83465718837f057dfa96aa7e`): what the further runs
  gave.

**Shrink witness, `8194,4097,4097` (run 1, 23 transitions; 30 runs end here).** The larger caller reads the
4,096-byte cache and takes the class monitor. The smaller caller reads the same cache and blocks on the monitor.
The larger caller stores its 8,194-byte array, leaves the monitor, reads the field and returns 8,194 bytes. The
smaller caller then enters, stores a 4,097-byte array over it and returns that. The cache ends at 4,097.

**Short-return witness, `4097,4097,4097` (run 2, 23 transitions; 15 runs end here).** The same up to the larger
caller leaving the monitor. The smaller caller then enters, stores its 4,097-byte array and returns. Only then
does the larger caller read the field for its return: it is handed 4,097 bytes for a request of 8,194.

These are the histories the first review staged by hand as T4.1 and T4.9. Here the tool found them.

### Store check

- **Landing, all three scenarios:** no run stores a smaller array after a larger one, and no caller gets fewer
  bytes than it asked for.
- **Parent, T4.7:** 45 of 85 runs store the 4,097-byte array after the 8,194-byte one. All 45 end with capacity
  4,097. In 15 of them the larger caller's own call returned 4,097 bytes.
- **Everywhere:** the final capacity is the size of the last store, in every run.

### Monitor order for T4.13

The same on both pins. In 17 runs the smaller caller owns the class monitor first, and all 17 end in
`4097,8194,8194`; in 8 of them the larger caller was blocked on the monitor inside the helper meanwhile. In 2 runs
the larger caller is first, and both end in `8194,8194,8194`. The directed history ran as asked, twice on each
pin: the larger caller blocks at transition 4, before the smaller caller's first transition in the helper at 7,
and the run ends in `4097,8194,8194`. In the explored runs the larger caller blocks only after the smaller one
has entered the helper, which is why the directed history was registered.

### Controls of T4.7's evidence

All three behaved as registered.
[Record](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/evidence-controls.json)

- **Swapped labels:** with the two actors' lengths exchanged in the allowed observations, the checker's verdict
  on the landing's records is `refuted`, by `8194,4097,8194`. The cover depends on which caller a length belongs to.
- **A dropped order:** without the 18 runs that take the other actor at position 2, the 13 runs left still end
  only in the two allowed observations, and the checker refuses them: "run 5 shows a race at position 2 whose
  other order (actor 1) no run takes". A cover is not accepted on its observations alone.
- **A repairing read:** with an observer that calls the helper again before reading the capacity, the parent's
  85 schedules read `8194,8194,8194`, `8194,4097,8194` and `4097,4097,8194`. All 30 shrink-only schedules read
  as an allowed observation. The 15 short returns stay visible, because the lengths come from retained arrays.

## What stays open

- **Java memory model.** Unchanged from the first review: no evidence about what an unsynchronized reader of the
  plain static field may see.
- **Induction.** None. The result is for one call an actor from the 4,096-byte cache.
- **The broader obligation: every schedule of the public `encode` calls.** T4.7 covers the helper through a
  package-local class. The public calls are observed by one free-running trial (T4.8) and staged schedules
  (T4.10, T4.12) only. No exploration of them was registered or run.
- **Counting.** Whether the round counts the controls and the directed history for anything beyond these notes.
