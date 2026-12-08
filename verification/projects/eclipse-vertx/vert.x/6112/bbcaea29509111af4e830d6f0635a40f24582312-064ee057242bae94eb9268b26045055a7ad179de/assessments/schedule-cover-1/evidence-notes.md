# Vert.x #6112, reassessment `schedule-cover-1`: working notes

Round 2 of the concurrency transfer study, position `t5-vertx`, the case that drove the repair. The first review
(the grandparent folder, sealed) stands as it is: 40 caller observations as predicted, and no state explored by the
frozen library. This assessment asks what the schedule explorer, as landed, establishes on the same card.
[Brief](pr-vert-x-6112-16ba7ab77bc6-brief.md) · [Plan](plan.json) · [Registration](schedule-cover.json) ·
[Card](../../../../../../../experiments/concurrency-transfer-10/cards/t5-vertx-6112.md) ·
[Round 2's rules](../../../../../../../experiments/concurrency-transfer-10/round-2.md)

## Where this case stands

**Leg 1, registered and queued; nothing is measured yet.** Plan revision 1 is in force (SHA-256
`f160b25d9ae4a0b147d51a5cde2769c6d2f54994252e2e6bd321d6156e6069a5`), and one job is queued:
`20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb`, batch `pr-vert-x-6112-16ba7ab77bc6-proof`, job 1 of at most
three.

Next actions, in order, for whoever resumes:

1. `python3 jobs/pipeline.py view --batch pr-vert-x-6112-16ba7ab77bc6-proof`. The result may be recorded on another
   line (`recorded-elsewhere`, with the commit); the publisher reads it from there.
2. Change nothing under `public/`, in `plan.json` or in `comparison.json` before the result is collected: the job's
   command carries a work key over them.
3. `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/eclipse-vertx/vert.x/pull/6112
   --revision 064ee057242bae94eb9268b26045055a7ad179de --assessment schedule-cover-1`.
4. Write `repaired-attempt.json` (the Hadoop case's `repaired_attempt.py` under
   `~/.cache/in-the-loop/t4-hadoop-8518-sc1/tools/` is the model), fill *What was observed* below, finish
   `fork-story.md`, run `python3 lib/tools/test_costs.py run --changed`, commit.
5. A `harness` or `setup` failure gets one diagnosis and one corrected attempt (job 2).

## The change, as the two pins have it

`StripedLockFreePool.releasePooled` makes a new `Node` for the recycler, reads the head of the recycler's stack
from an `AtomicReferenceArray`, and tries to install the node with `compareAndSet`, reading the head again after a
failure. The landing moves one plain store. The same edit is made in the ordinary class
(`io.vertx.core.json.jackson.HybridJacksonPool`) and in the Java 21 class the multi-release archive keeps under
`META-INF/versions/21` (`io.vertx.core.json.jackson.v3.HybridJacksonPool`).

| | Parent `bbcaea295091` | Landing `064ee057242b` |
|---|---|---|
| Plain store of the new node's link (`putfield Node.next`) | index 70, after a successful compare-and-set | index 53, before every attempt |
| Compare-and-set of the head, called at | index 61 | index 67 |

`acquirePooled` is unchanged: it reads the head (called at index 13, again at 64 after a failure), reads the head
node's link with a plain `getfield` at index 40, and calls the compare-and-set at 43. The listings these indexes
come from are the first review's, outside the repository:

| File under `~/.cache/in-the-loop/t5-vertx-6112/` | SHA-256 | Shows |
|---|---|---|
| `parent.v2.StripedLockFreePool.javap.txt` (276 lines) | `a9bbdf9fa22206b8ddbc71cac5fa4adb36a43708183c29bf17d270b044a8b0ed` | the parent's ordinary pool class |
| `fix.v2.StripedLockFreePool.javap.txt` (276 lines) | `2d43440983bb8dfcd43f0e87579258bc3abc12ff03b64b064f60a244a3d39e4a` | the landing's ordinary pool class |
| `parent.v3.StripedLockFreePool.javap.txt` (276 lines) | `5aea5234a1a724c8941fd650f8a625586b96f2e8fa7c2764df2711422ab0ecfa` | the parent's Java 21 pool class |
| `fix.v3.StripedLockFreePool.javap.txt` (276 lines) | `ca634fcebe476b523f84c58f68e5c248da06872d92b962fd1f2497c1ccc9a536` | the landing's Java 21 pool class |

The job reads the same indexes again from what it executes (the link-order check's `sites`).

## What is registered

Plan revision 1, kind `check` (and `observation`, for the asset's move), made before any job.

- `route.scheduleCover` pins [`schedule-cover.json`](schedule-cover.json), SHA-256
  `5eb5b033554f9fda28b5f643bd3a8af7657c3044b1fd3b72d4598605ec5b8c74`.
- `route.asset` is this assessment's own `public/`. Its caller files, `comparison.json` and `runtime.json` are
  byte-for-byte copies of the first review's (checked with `sha256sum -c`; the list is
  `~/.cache/in-the-loop/t5-vertx-6112-sc1/tmp/r1-public.sha`). `caller-classpath.json` is copied the same way.
- The claims, their allowed observations and each side's prediction are the plan's as generated. None is added.

| Claim | Scenario class under `public/scenario/` | Pool class | Initial stack | Allowed | Parent | Landing |
|---|---|---|---|---|---|---|
| T5.7 | `BothRecyclersKeptByReleaseAndAcquire` | ordinary | holds A | `acquired=A chain=[B]`, `acquired=B chain=[A]` | refuted | established |
| T5.8 | `BothRecyclersKeptByReleaseAndAcquireJava21` | Java 21 | holds A | the same two | refuted | established |
| T5.24 | `SoleReleaseKeptOrTakenFromEmptyStack` | ordinary | empty | `acquired=fresh chain=[B]`, `acquired=B chain=[]` | established | established |
| T5.25 | `SoleReleaseKeptOrTakenFromEmptyStackJava21` | Java 21 | empty | the same two | established | established |

Predicted to be reached: every allowed observation on each side, and on the parent of T5.7 and T5.8 also
`acquired=B chain=[]`, the loss.

Registered beside them, each recorded by the job step and deciding no row:

- **The link-order check.** From every explored run's record: where the release stored its node's link, where each
  of its compare-and-sets ran, and whether the acquire read that node's link before the store. On the landing: a
  store before every attempt in every run, and no early read. On the parent: no store before any attempt; in T5.7
  and T5.8 the runs with an early read are exactly the runs that end in the loss; in T5.24 and T5.25 early reads
  exist and each ends in `acquired=B chain=[]`, which is allowed there. Also: T5.7 and T5.8 reach a failed
  compare-and-set with a retry in each actor, on each side; T5.24 and T5.25 reach none.
- **Two controls of T5.7's evidence and of T5.8's.** The independent checker on the landed side's records with one
  order removed (registered answer: it refuses them). And `NextAcquiresReturnTheKeptRecycler` (with its Java 21
  twin): the claim's own scenario, whose observer then calls `acquirePooled()` twice more. Registered: the landing
  ends in `… chain=[B] drain=B then=fresh` or `… chain=[A] drain=A then=fresh` only; the parent also reaches
  `acquired=B chain=[] drain=fresh then=fresh`.
- **The provider binding.** The pool class and its `Node` are read as members of the side's vertx-core archive and
  held to the plan's digests for that side and binding; no other class path entry may provide them; every run must
  execute the bound class and none of the other binding's.
- **T5.9** stays an open memory-model row (below).

No run limit under the explorer's own 20,000 is registered.

## What was shaped in the scenarios

- Every pool call is the original public constructor, `acquirePooled()` or `releasePooled()`. Nothing gates a call.
- `setup()` warms on a throwaway pool: a release onto an empty and onto an occupied stack, an acquire that pops with
  and without a successor, and one that finds the stack empty. It takes the node's fields from that pool's node, so
  the empty scenarios start with no node of their own.
- `setup()` refuses to run unless the pool class was loaded from the registered member of a vertx-core archive, the
  `META-INF/versions/21` entry for the Java 21 binding.
- Actor 0 sets a flag of its own after `releasePooled(B)` returns. Without it the observer adds
  `release=not-returned`; an acquire that did not return leaves `acquired=none`. A row is therefore established only
  when both actors returned normally in every schedule.
- The observer reads the head cell and each node's `value` and `next` by reflection and calls no pool method. The
  observer of the control scenario does call `acquirePooled()`, after the chain is read; that is what it is for.

## Probes before the job (not evidence)

Each scenario was run once on the setup's cached archives (the first review's laid class path, outside the
repository) under the probe cap, to see that it runs and to state the predictions above. Outputs are
`~/.cache/in-the-loop/t5-vertx-6112-sc1/tmp/probe-*.out`.

| Scenario | Landing | Parent |
|---|---|---|
| T5.7 and T5.8 | complete, 10 runs, the two allowed observations | complete, 28 runs, those two and the loss (12 runs) |
| T5.24 and T5.25 | complete, 3 runs, both allowed observations | complete, 9 runs, both allowed observations |
| The two control scenarios | complete, 10 runs | complete, 28 runs |

Nothing ran whole between the actors and no clock was read. The job step's schedule part was then rehearsed in a
scratch copy on the same cached archives (145 s, `adapter-check-1.out` in the same folder), and the publisher's
`project_schedule_cover.qualify` accepted its eight rows. One defect of the step was found and fixed there: it
counted head arrays across runs, where object numbers differ, and now counts them within one run.

## Kinds of evidence, kept apart

1. **Finite observations on the original JVM**: the twenty caller histories on each pin, the first review's caller
   unchanged, eleven of them directed through the JDK's debugger interface.
2. **Replay on original Java**: the explorer's second run of each terminal's first schedule, and two more runs of
   the parent's witness by the step.
3. **Exhaustive sequentially consistent coverage of original bytecode**, for one initial state and two actors: the
   eight explorations. The control explorations are of this kind too and decide no row.
4. **Java memory-model evidence**: none. T5.9 stays open.
5. **Induction**: none. Nothing here speaks for more calls, more actors or more stripes than were run.

No model witness is produced: every schedule is executed on the original classes.

## T5.9, the memory-model row

Open on both revisions, as the first review left it. The explorer's receipts say `memoryModel: sequential
consistency`, and no route of this assessment derives a happens-before order or enumerates read sources. The job
writes T5.9 an open row a side and `memory-model-open.json`, which carries the sites of the accesses the claim
binds, as T5.7's explorations executed them.

An argument, written here and checked by no tool: on the landing the release's plain store of `next` precedes its
compare-and-set in the release's own order; `AtomicReferenceArray.compareAndSet` and `get` have the memory effects
of a volatile write and read; an acquire whose `get` returns the release's node read a value that write put there,
so the write precedes the read in the synchronization order; and the acquire's plain read of `next` follows its
`get`. That gives a happens-before chain from the last link store to the link read. The only other stores to that
field are earlier ones of the same release (overwritten in its own order) and the acquire's own `next = null` after
its pop. Within two actors the read can then only see the last store. A third actor is outside the domain. This
stays an argument until a tool checks it.

## Remaining defects and maintainer questions

- T5.10 and T5.22 (role `Remaining defect`) are the plan's: on both revisions a pool made for three stripes leaves
  a recycler in its fourth stack out of `size()` and `stackStats()`. The caller observes them again in this job.
- The plan's one maintainer question stands: whether occupancy on a stripe count that is no power of two should
  include the fourth physical stack.
- None is added. The landed `releasePooled` allocates a node for every release, so a node is never pushed twice,
  and its link is written before publication and afterwards only by the acquire that removed it. I found no
  schedule of the landed methods that this reasoning leaves open, and the brief predicts none.

## What this assessment reuses

- From the sealed first review of this pair (commit `746b2621b9d7`, its job's source): `public/caller/` (three
  files), `public/comparison.json`, `public/runtime.json` and `caller-classpath.json`, byte for byte.
- From `verification/experiments/concurrency-transfer-10/driver/PoolLink.java` (the scenario the repair was built
  against, named by round 2's rules): the shape of the scenario. The four scenarios are this case's own classes.
- From this session's Hadoop reassessment: the structure of the job step and of the tools under
  `~/.cache/in-the-loop/t5-vertx-6112-sc1/tools/` (`probe.py`, `register.py`, `adapter_check.py`, `queue.py`). No
  scenario code.

## What was observed

Nothing yet: the job is queued.

## What stays open

- T5.9, as above.
- Any induction: more than one call an actor, more than two actors, more than one stripe.
- Every schedule through `HybridJacksonPool.getInstance()` with a virtual thread. T5.20 and T5.21 observe one
  directed history of it; no exploration of that entry is registered.
