# Hadoop #8518, reassessment `schedule-cover-1`: notes

Round 2 of the concurrency transfer study, case T4. The question: what does the schedule explorer, as it landed,
establish on "each of two concurrent callers of `CoderUtil.getEmptyChunk(int)` gets enough zero bytes, and the
cache keeps the larger capacity"? The first review of this pair is sealed and is read, not written:
[review](../../review.md) · [first attempt](../../first-attempt.json).

## Where this case stands

**Leg 1 (2026-12-08): registered and queued. Nothing is measured yet.**

- Plan revision 1 pins [`schedule-cover.json`](schedule-cover.json) (SHA-256 `8fee6b0682a317c4daeb05aaa0f05b74de6778a019061a659adcfd57f488a5b7`) and moves the route's
  asset to this assessment's own [`public/`](public). The plan in force has SHA-256 `743c4eec4b5cf15dfe663915a902237532c7a38de65a33c2c4644fc7996d9afd`.
- One job is queued: `20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb`, batch
  `pr-hadoop-8518-a4632fba7da9-proof`, one step, [`public/adapter/review_larger_zero_buffer_schedules.py`](public/adapter/review_larger_zero_buffer_schedules.py).
- No further claim was registered. The fourteen claims, their allowed observations and each side's verdict
  prediction are the generated plan's, unchanged.

### Next leg

Reopen this file, `plan.json` and the job's receipt first. Change nothing under `public/` before the result is
collected: the job's command carries a work key over it.

1. `python3 jobs/pipeline.py view --batch pr-hadoop-8518-a4632fba7da9-proof` and read the job's state. Its result
   may be recorded on another line (`recorded-elsewhere`); `project-publish` reads it from its commit.
2. `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/hadoop/pull/8518 --revision e33eb713c842cd399140b6e9e9c935228f8ad194 --assessment schedule-cover-1`.
3. Write `repaired-attempt.json` from the job's files (model: `~/.cache/in-the-loop/t1-commons-pool-452-sc1/tools/repaired_attempt.py`),
   with the fields of the first attempt that still apply.
4. Fill *What was observed* below, name the two parent witness files by path and SHA-256, finish `fork-story.md`,
   run the tests of what changed and commit.
5. If the job failed on a `harness` or `setup` cause: one diagnosis and one corrected attempt (job 2 of at most 3).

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

To be filled from the job's files in the next leg.
