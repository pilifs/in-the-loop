# Vert.x #6112, reassessment `schedule-cover-1`: working notes

Round 2 of the concurrency transfer study, position `t5-vertx`, the case that drove the repair. The first review
(the grandparent folder, sealed) stands as it is: 40 caller observations as predicted, and no state explored by the
frozen library. This assessment asks what the schedule explorer, as landed, establishes on the same card.
[Brief](pr-vert-x-6112-16ba7ab77bc6-brief.md) · [Plan](plan.json) · [Registration](schedule-cover.json) ·
[Card](../../../../../../../experiments/concurrency-transfer-10/cards/t5-vertx-6112.md) ·
[Round 2's rules](../../../../../../../experiments/concurrency-transfer-10/round-2.md)

## Where this case stands

**Done in one leg, with one job of at most three.** The review is published ([review.md](review.md), state
`reported`), and [repaired-attempt.json](repaired-attempt.json) holds the record round 2 asks for.

- All 50 review rows are as predicted: 40 caller observations, 6 schedule covers, 2 schedule counterexamples, and
  T5.9's 2 open rows.
- By round 2's rule this is a **repaired core transfer**: the landing's exploration is complete with only
  registered observations, the independent check accepts it, and the explorer itself found the parent's losing
  schedule and ran it twice. It is counted *with a new shared feature*, never added to round 1's 0, and apart from
  the transfer count, since this case drove the repair. Scoring is the parent session's.
- The Java 21 binding (T5.8) gives the same result on its own scenario and receipts.
- Plan revision 1 is in force (SHA-256 `f160b25d9ae4a0b147d51a5cde2769c6d2f54994252e2e6bd321d6156e6069a5`). No
  proposal was needed and no shared file changed.

The job is `20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb` (batch `pr-vert-x-6112-16ba7ab77bc6-proof`). Its
result is recorded on the collecting line, in commit `57b884af8cba` (change `svplxknmopnz`); the publisher laid the
54 run files from there, and they are byte-identical to that commit.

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
- From this session's Hadoop reassessment (landed as `bce7b0b7`): the structure of the job step and of the tools
  under `~/.cache/in-the-loop/t5-vertx-6112-sc1/tools/` (`probe.py`, `register.py`, `adapter_check.py`, `queue.py`,
  `repaired_attempt.py`). No scenario code.
- The first review's shared limitation still applies and was not met again: the caller's class path is its 36
  entries with three declared exceptions (`caller-classpath.json`), so nothing was laid anew.

## What was observed

Job `20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb`: passed in 3m23s (step 203.6 s, 424 CPU-seconds), peak
1.1 GiB, from source commit `c6e6b112b6e0`. The schedule part took 147.8 s.
[Execution](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/execution.json) · [Summary of the explorations](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover-summary.json) ·
[Controls](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/evidence-controls.json) · [T5.9's record](runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/memory-model-open.json)

**Caller histories.** All 40 observations (20 histories on each pin) are as registered, as in the first review.
T5.10 and T5.22 again read `size=0|stats=[0,0,0]` with the recycler in the fourth stack, on both revisions.

**Explorations.** Each is complete and accepted by the independent checker. Both actors returned in every run,
nothing ran whole between them, no clock was read and there is no first stop.

| Claim, side | Verdict (predicted) | Runs | Transitions | Instructions | Observations reached (runs) |
|---|---|---|---|---|---|
| T5.7, landing | established (established) | 10 | 2,553 | 7,072 | `acquired=B chain=[A]` (6), `acquired=A chain=[B]` (4) |
| T5.7, parent | refuted (refuted) | 28 | 6,984 | 19,345 | `acquired=B chain=[A]` (12), `acquired=B chain=[]` (12), `acquired=A chain=[B]` (4) |
| T5.8, landing | established (established) | 10 | 2,553 | 7,072 | as T5.7's landing |
| T5.8, parent | refuted (refuted) | 28 | 6,984 | 19,345 | as T5.7's parent |
| T5.24, landing | established (established) | 3 | 575 | 1,569 | `acquired=B chain=[]` (2), `acquired=fresh chain=[B]` (1) |
| T5.24, parent | established (established) | 9 | 1,781 | 4,887 | `acquired=B chain=[]` (8), `acquired=fresh chain=[B]` (1) |
| T5.25, landing | established (established) | 3 | 575 | 1,569 | as T5.24's landing |
| T5.25, parent | established (established) | 9 | 1,781 | 4,887 | as T5.24's parent |

**The parent's witness.** The explorer's own search reached `acquired=B chain=[]` first in its run 1 (204
transitions) and ran that schedule a second time itself; the step ran it twice more, each time with the same
instructions and observation. The same holds for the Java 21 class.

| File under `runs/20261208-181021-pr-vert-x-6112-16ba7-review-5b86c0bb/schedule-cover/` | SHA-256 | Shows |
|---|---|---|
| `T5.7/parent/witness.txt` (79 lines) | `449bcf673a8f5467859a6bf149274a50232ad1084b130c2d5433b8a779ea9464` | the schedule's transitions in the ordinary pool class, its node and the array access |
| `T5.7/parent/witness-replays.json` | `20e4a5830637e756acc64ed72b5957fb31916caae5fa0e31e1788f155e0d9587` | the explorer's own second run and the step's two |
| `T5.8/parent/witness.txt` (79 lines) | `35658e0cdb274142a5442b5ed7fe0cb123686f14f83d79353d7a3a8081dcacfa` | the same for the Java 21 class |
| `T5.8/parent/witness-replays.json` | `15173bb61c7eab8a7e8cc67a9ea407c9a7671a066a02b816e878d0779eae2b0d` | its replays |

The schedule, by position in the run (the ordinary class; the Java 21 run has the same positions):

1. Position 40: the release reads the head, A's node.
2. Position 93: the release's compare-and-set (called at `releasePooled` index 61) installs its new node as head.
   The node's link is not stored yet.
3. Position 141: the acquire reads the head and gets the new node.
4. Position 150: the acquire reads that node's link (`getfield` at `acquirePooled` index 40) and gets none.
5. Position 191: the acquire's compare-and-set replaces the head by that empty link. It will return B, and A's node
   is no longer reachable.
6. Position 195: the acquire clears the node's link (`putfield` at index 51).
7. Position 200: the release stores A's node into the link of its node (`putfield` at index 70), which is no longer
   in the stack.

**The link-order check**, as registered on all eight sides.

- Landing, all four claims: a link store precedes every compare-and-set of the release in every run, and no run
  has the acquire read the new node's link before its store.
- Parent, T5.7 and T5.8: no attempt has a link store before it, in all 28 runs. The acquire reads the new node's
  link before its store in 12 runs, and those are exactly the 12 runs that end in `acquired=B chain=[]`.
- Parent, T5.24 and T5.25: no attempt has a link store before it, in all 9 runs. The acquire reads the link early
  in 4 runs, each ending in `acquired=B chain=[]`, which is allowed there: the stack was empty.
- Retries: in T5.7 and T5.8 the release's compare-and-set fails and is retried in 3 runs on each side, and the
  acquire's in 3 runs on the landing and 12 on the parent. T5.24 and T5.25 have none.
- Sites as executed, the same in both bindings: the link store at `releasePooled` index 53 on the landing and 70
  on the parent; the release's compare-and-set called at 67 and 61; the acquire's link read at index 40 and its
  compare-and-set called at 43.

**The binding.** On each side the pool class and its `Node` were the registered archive members by digest, with no
other provider on the class path, and every run executed the bound class and no instruction of the other binding's.

**The controls**, all as registered, deciding no row.

- Dropped order (T5.7 and T5.8, landing): without the 6 runs that take the other actor at position 40, the 4 runs
  left still show both allowed observations, and the checker refuses them: "run 1 shows a race at position 40 whose
  other order (actor 1) no run takes".
- Next public acquires, landing: 10 runs, `… chain=[A] drain=A then=fresh` (6) and `… chain=[B] drain=B then=fresh`
  (4), on each binding.
- Next public acquires, parent: 28 runs; besides those two (12 and 4), `acquired=B chain=[] drain=fresh then=fresh`
  in 12. After the loss the next two public callers each get a new recycler, and neither gets A.

**T5.9.** Open on both revisions, with the sites above in its record. Nothing under the Java memory model was
measured.

## What stays open

- T5.9, as above.
- Whether the controls count for anything in round 2's score.
- Any induction: more than one call an actor, more than two actors, more than one stripe.
- Every schedule through `HybridJacksonPool.getInstance()` with a virtual thread. T5.20 and T5.21 observe one
  directed history of it; no exploration of that entry is registered.
