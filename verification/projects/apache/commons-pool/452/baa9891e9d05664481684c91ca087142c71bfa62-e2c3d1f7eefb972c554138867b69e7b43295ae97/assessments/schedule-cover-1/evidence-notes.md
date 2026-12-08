# Commons Pool #452, reassessment `schedule-cover-1`: case notes

Round 2 of `in-the-loop-concurrency-transfer-10`, position `t1-commons-pool`: what the schedule explorer, as it
landed, establishes on the card's property. The first attempt (round 1, frozen library) is sealed in the comparison's
own folder and is not touched. [Registered plan](plan.json) · [Plan revisions](plan-revisions/) ·
[Schedule question](schedule-cover.json) · [Card](../../../../../../../experiments/concurrency-transfer-10/cards/t1-commons-pool-452.md) ·
[Round 2](../../../../../../../experiments/concurrency-transfer-10/round-2.md) · [First review](../../review.md) ·
[Its notes](../../evidence-notes.md)

## Where this case stands

**Leg 1, 2026-12-08: registered and queued; nothing is measured yet.** Plan revisions 1 and 2 are in force, both made
before any evidence. Job `20261208-180758-pr-commons-pool-452-review-2d727fd8` (batch
`pr-commons-pool-452-7e8962975580-proof`) is queued: sixteen caller histories on each pin, then six explorations.

**Next action, on resuming.** Read `python3 jobs/pipeline.py view --batch pr-commons-pool-452-7e8962975580-proof`.
When the job is collected (here or `recorded-elsewhere`), run
`python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/commons-pool/pull/452 --revision e2c3d1f7eefb972c554138867b69e7b43295ae97 --assessment schedule-cover-1`,
then write `repaired-attempt.json` from `runs/JOB/schedule-cover-summary.json`, the *What was observed* section
here, the receipt that shows the limitation named under *Open beside the claims*, and finish `fork-story.md`. Change nothing under `public/`
before the result is collected: the job's command holds a work key over it.

## What each claim is checked by

| Claims | Property on each revision | Checked by |
|---|---|---|
| T1.1 to T1.11, T1.13 to T1.15 | The first review's fourteen histories, as registered there. | The same caller, unchanged, one JVM a history and side. |
| T1.18 | A preload whose passivation callback throws leaves its object counted with no loan, on both revisions. | A caller history added here: one armed failure, the state read once, then two borrows. |
| T1.19 | A return whose passivation callback throws destroys the object and frees its place, on both revisions. | The same armed failure on `returnObject()`: T1.18's control. |
| T1.12 | Every schedule of two `addObject()` calls at `maxIdle=1` ends with one idle object on the landing; the parent has a schedule with two. | The schedule explorer on [`OnePlaceAdds`](public/scenario/OnePlaceAdds.java). |
| T1.16 | At `maxIdle=0` every schedule creates nothing, on both revisions. | The explorer on [`ZeroPlaceAdds`](public/scenario/ZeroPlaceAdds.java). |
| T1.17 | At `maxIdle=-1` every landed schedule keeps both objects in creation order; every parent schedule creates nothing. | The explorer on [`UnlimitedAdds`](public/scenario/UnlimitedAdds.java); for the parent a second reading of the same records against the one observation `created=0 idle=0 fifo=[]`. |

The caller is [`public/caller/PublicCaller.java`](public/caller/PublicCaller.java), the first review's with 87 lines
added for T1.18 and T1.19, and [`OverlappingReturns.java`](public/caller/OverlappingReturns.java), unchanged. The
job's one step is [`public/adapter/review_idle_place_schedules.py`](public/adapter/review_idle_place_schedules.py).

## The scenarios, and what was shaped

Each scenario is one source file, pinned by its SHA-256 in `schedule-cover.json`, which `route.scheduleCover` pins.

- `setup()` runs the call twice and the readback on a throwaway pool with a factory of its own, then constructs the
  pool under study. Nothing is called on that pool before the actors.
- Each actor calls `addObject()` once and then sets a flag of its own. `observe()` reads both flags before it calls
  anything on the pool, so a blocked or failed actor gives `unfinished ...` and no allowed string.
- The observation is `created=N idle=N fifo=[...]`: the factory's own count, `getNumIdle()`, and that many
  `borrowObject()` results named by reference.
- **Shaped, in T1.12 and T1.16:** the factory records a creation in fields only the creating actor's thread writes,
  and knows the actor by the name the explorer's launcher gives its thread (`itl-actor-0` is A, `itl-actor-1` is B).
  A shared counter would have added an order between the two creations that the pool does not have. A thread of
  another name is counted apart and its object is named `unknown`.
- **Shaped, in T1.17:** names are places in the factory's creation record (`first`, `second`), kept in one atomic
  counter and one atomic array, as the plan asks.
- The pool is configured as the plan's fixture says (`maxTotal=2`, `minIdle=0`, FIFO, nonblocking, JMX off, no
  evictor). The first review's caller left JMX at its default; that caller is reused unchanged.

## What was done before the job, in order

1. The caller and the three scenarios were compiled against both cached original archives
   (`~/.cache/in-the-loop/readiness/work/26fb5522f53f51b6-3abd4c9e/out-1/artifacts/`, digests as the receipt's).
   Nothing was run.
2. **Plan revision 1** (2026-12-08T19:06:22Z, before evidence) pinned `schedule-cover.json` and
   `public/runtime.json`, and replaced the plan's three questions. Those are what the review itself asks; the review
   prints a plan's questions as input asked of the maintainers. They are kept as `scheduleCoverage.reviewQuestions`,
   and one question that does depend on the maintainers' intent is registered in their place.
3. The two new caller histories were run once on the cached archives, as a check of the fixture: both gave the
   registered strings on both pins. Not evidence.
4. Each exploration was tried once on the cached archives under the probe's cap (five minutes, 4 GB, one at a
   time). Not evidence; the numbers are under *Probes*.
5. **Plan revision 2** (2026-12-08T19:32:26Z, before evidence) registered a run limit for each parent exploration
   as the job's time bound, and the first-level diagnostic.
6. The job step's schedule part was run twice in a scratch copy of the case outside the checkout, on the cached
   archives with parent limits of 12 and 4 runs, and each row it wrote was given to the publisher's qualification
   (`project_schedule_cover.qualify`). All six qualified. Not evidence.

## Probes (not evidence)

On the cached archives, Temurin 21.0.13+9, the explorer as landed:

| Scenario and side | Outcome | Runs | Transitions | Time | Run records |
|---|---|---|---|---|---|
| `ZeroPlaceAdds`, landing | complete, `created=0 idle=0 fifo=[]` | 7 | 941 | 4.5 s | 4 kB |
| `UnlimitedAdds`, landing | complete, `created=2 idle=2 fifo=[first,second]` | 7 | 7,073 | 14.5 s | 97 kB |
| `OnePlaceAdds`, landing | complete, `created=1 idle=1 fifo=[A]` (5 runs) and `fifo=[B]` (2) | 7 | 4,673 | 11.4 s | 64 kB |
| `ZeroPlaceAdds`, parent | stopped by the cap; only `created=0 idle=0 fifo=[]` | 453 | about 104,000 | 300 s | 841 kB, cut off |
| `OnePlaceAdds`, parent, 150 runs asked | stopped at 150; only `created=1 idle=1 fifo=[A]` | 150 | 112,563 | 197 s | 1.2 MB |

What the parent probes showed, and why the parent limits are what they are:

- On the parent each `addObject()` reads the idle count through `LinkedBlockingDeque.size()`, which takes and
  releases the deque's `ReentrantLock`. The explorer steps the lock's synchronizer as it is, and its conflict rule
  takes an unsafe access of an object to conflict with every access of that object. The first run of
  `ZeroPlaceAdds` gave seven first-level backtrack requests, all in the first caller's lock and unlock. The search
  takes the deepest first: the one at the release's read of `head` took 2 runs, the one at `setState` 387, and the
  third was unfinished after 63 more, with four still open.
- `OnePlaceAdds` on the parent has sixteen first-level requests: seven in the first caller's `size()`, one at a
  lambda's field store in the factory's `makeObject()`, and eight in its `addLast`. In 150 runs the search had
  finished one of them.
- Run directly, one run each (the diagnostic the plan now registers), three of those sixteen requests ended in
  `created=2 idle=2 fifo=[B,A]`: the ones at the first caller's release of the lock in `size()`, at the lambda's
  store, and at the acquisition of the lock in `addLast`. One ended in `fifo=[B]` and twelve in `fifo=[A]`. So the
  parent's two-object schedule is one request away from the first run, and the depth-first order reaches it after
  the requests inside `addLast`'s critical section, each of which is a subtree of hundreds of runs or more.
- A parent run of `OnePlaceAdds` took 1.3 s and 8 kB of records; a parent run of `ZeroPlaceAdds` 0.66 s and 1.9 kB.
  The records are committed with the review. Limits of 3,000 (T1.16), 1,000 (T1.17, the same instructions as
  T1.16's parent) and 450 (T1.12) keep the job near 45 minutes and the records near 11 MB.

## Predictions considered and not registered

- **A preload through `preparePool()` whose callback throws.** `ensureIdle` inserts what `create()` returns and
  never calls `passivateObject`, so T1.18's leak is `addObject()`'s alone. Nothing to register.
- **The spin in `ConcurrentHashMap.initTable`.** On the parent both callers can be inside `allObjects.put` on a
  table nobody has made yet; the loser of the `sizeCtl` exchange loops on `Thread.yield()`. Under a schedule that
  keeps running the loser, the controller would end the run at its limit of 200,000 transitions (`budget`). It is a
  prediction about the explorer, read from the JDK's source, and no claim of the plan. The registered run limits end
  the parent exploration long before its search could ask for that order.

## Reused, and from where

- **The first review's caller and runtime manifest**, from this comparison's `public/` at repository revision
  `bda8374257a2649d621fdbd20ee564be58d318bb`: `PublicCaller.java` (446 lines, kept whole, 87 added),
  `OverlappingReturns.java` and `runtime.json`, byte for byte. Its question file is carried over with T1.15's basis
  as the new plan words it, and two questions added.
- **EW-1, accepted**, through that caller: the pool, token and borrow-by-reference readback of
  `examples/414-commons-pool-idle-validation/caller/PublicCaller.java` at `f4205bdfeb7870f5992ef45700c64be7f9d1a664`.
- **Setup:** request `verification/setups/concurrency-transfer-10/request.json`, case `t1-commons-pool-452`, task
  `landed-tests`, receipt `26fb5522f53f`. Nothing was prepared again.
- **The scenario's shape** follows `verification/experiments/concurrency-transfer-10/driver/PoolLink.java` (warm-up
  on a throwaway object, identities by name). No scenario code of another case is used.
- **The job step's shape** follows the first review's `public/adapter/review_idle_place.py`.

## Open beside the claims

- **`src/changes/changes.xml`** (`subject-54c12695335f`) stays unresolved in the frozen routing, as in the first
  review. The brief proposes `documentation`; a correction is another assessment.
- **A counterexample from a search that stopped short is reported as run twice.** `schedule_explorer.cover` runs
  each observation's first schedule a second time only when the search completed, while
  `project_schedule_cover.qualify` writes `"replayed": true` for every refuted row and the review's sentence says the
  explorer ran it a second time. T1.17's parent is such a row (its one observation is outside the allowed set from
  the first run on). The job step runs the schedule twice more with the explorer's controller and records it in
  `witness-replays.json`, so the sentence is true of this job; the shared code is left as it is. The change a case
  would make is proposal
  [`60d0625fd3b1`](proposals/60d0625fd3b136005d743a121dc86adc6d7c7323a3a5b82a075deab208c874d3/proposal.json), on
  base `d38131bc809f`: the explorer runs each reached observation's first schedule a second time after a search
  that stopped short as well, and the checker lets an outside observation of an incomplete exploration refute only
  when that second run is in the records (otherwise the row stays open, with the observation under `unrepeated`).
  It was applied to a scratch copy of the shared folders outside the checkout; there the explorer's tests ran 15
  (the proof-tier one skipped) and the review row's tests 6, all passing, with one test changed and two added, and
  the patched explorer was tried once on `UnlimitedAdds` with the cached parent archive at three runs (refuted,
  with the replay in its receipt). The first failed operation and its receipt are added here when the job is back.
- **The order of the search.** See *Probes*: a schedule one request away from the first run is taken last. What a
  case would change here is shared code; it is described with the job's numbers after the job.

## What was observed

Nothing yet: the job is queued.
