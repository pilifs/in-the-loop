# Commons Pool #452: case notes

Round 1 of `in-the-loop-concurrency-transfer-10`, position `t1-commons-pool`: a first attempt against the concurrency
library frozen at `4df18de2034a`. [Registered plan](plan.json) · [Plan revisions](plan-revisions/) ·
[Card](../../../../../experiments/concurrency-transfer-10/cards/t1-commons-pool-452.md) ·
[Registration all ten cases share](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

**Leg 2, 2026-12-08.** The first job is collected and its review was published under revision 2: all twenty-two
observations as predicted, T1.12 open at its first stop on both pins (see *What was observed*). Plan revision 3 then
registered three further claims read from the pinned sources (T1.13, T1.14, T1.15). The plan is in force at
revision 3 and one job is submitted and not yet collected:
`20261207-222620-pr-commons-pool-452-review-0a76ddb2` (batch `pr-commons-pool-452-37d7e79a2a12-proof`, row `review`,
superseding the first job in that row).

`review.md` is as rendered just before the commit that queued that job: it still says the job's file is in no
commit, and it records the digest these notes had then. It could not be rendered again after the commit (see
*Publishing while a job is only queued* under *Open beside the claims*); leg 3 renders it from the collected job.

**Next action, on resuming (leg 3, the last).** Read this file, `plan.json` and the job's state
(`python3 jobs/pipeline.py view --batch pr-commons-pool-452-37d7e79a2a12-proof`). When the job is collected, run
`python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/commons-pool/pull/452 --revision e2c3d1f7eefb972c554138867b69e7b43295ae97`
(it reads a result recorded on the line from its commit and lays the job's outputs here by digest), read `review.md`
against the fifteen claims, add the second job's numbers under *What was observed*, check `first-attempt.json` against
the second job's T1.12 records, and finish. The case has no leg after that: a stop of the second job is recorded
where it occurred, and the first job's review stays beside it as `review-under-revision-2.md`.

## What each claim is checked by

| Claim | Property on each revision | Checked by |
|---|---|---|
| T1.1, T1.2, T1.6 | Two overlapping `addObject()` calls leave two idle objects on the parent and one on the landing. | A JVM history with the leader held in its own `passivateObject` callback. The observed string carries the gate event. |
| T1.3, T1.4, T1.5 | Serial adds with one, zero and unlimited idle places. | A JVM history, no gate. |
| T1.7, T1.11 | Whether the pool holds a monitor taken in `addObject` while it calls the factory's `create()`. | `ThreadMXBean.getThreadInfo(ids, true, false)` inside `create()`, with the fixture's own sentinel monitor as the positive check. |
| T1.8 | A return nested in a passivation callback overfills the one idle place on both revisions. | A JVM history on one thread. |
| T1.9 | Two returns that both pass the size decision overfill the one idle place on both revisions. | A second JVM held at the idle deque's insertion entry through the JDK's debugger interface. |
| T1.10 | Serial returns keep the first loan and destroy the second. | A JVM history, no gate. |
| T1.12 | Every schedule of two adds leaves one idle object on the landing; a two-object schedule exists on the parent. | The frozen monitor route on the original class of each pin. |
| T1.13, T1.14 | Two overlapping `preparePool()` calls (`minIdle=1`) leave two idle objects on both revisions; made serially they leave one. | A JVM history with the leader held in its own `create()` callback, and its serial control. |
| T1.15 | A second caller's nonblocking `borrowObject()` returns during another caller's preload callback on the parent and waits for it on the landing. | A JVM history with the preload held in `passivateObject`; the borrower's return, or its state BLOCKED in `GenericObjectPool.create` on the monitor the preload took in `addObject`. |

The caller is [`public/caller/PublicCaller.java`](public/caller/PublicCaller.java) with
[`OverlappingReturns.java`](public/caller/OverlappingReturns.java) for T1.9. The job's one step is
[`public/adapter/review_idle_place.py`](public/adapter/review_idle_place.py), which runs the ordinary public
comparison and then [`one_idle_place_coverage.py`](public/adapter/one_idle_place_coverage.py) on the same rebuilt
archives.

## T1.12 and the frozen library

The registration's one route for two workers with one call each on a monitor-protected receiver under sequential
consistency is *Monitor histories* (`examples/tools/targets/monitor_histories.py`). The case gives it the class, the
entry `org.apache.commons.pool2.impl.GenericObjectPool#addObject()V` and a name for the receiver, and nothing else: no
transition rule, no summary of `AtomicLong`, of the idle deque or of its lock, and no stand-in for the pool. Where the
route stops is the result. The other six routes of the registration do not take this question: schedule reduction is
bound to seats sharing a log, the reference-array and compiled-interval routes to one `Object[]` cell and Jackson's
frames, the permission relation to one slot, the field-order route to two stores or a guarded read on one receiver.

Five kinds of evidence are kept apart for this claim. A legal model witness: none is written, since a model of the
pool made by hand would be a surrogate. A replay on original Java: T1.1, T1.2 and T1.6 replay a two-object schedule
on the original parent through a public callback gate, as finite JVM observations; the schedule does not come from
the route. Exhaustive SC coverage of the original bytecode, Java memory-model evidence, an inductive result: see
*What was observed*.

## What was done before the job, in order

Before the first job (leg 1):

1. An inline probe (under the probe's cap) gave the frozen route the two original pool classes from the setup's own
   build, which is still on this machine at `~/.cache/in-the-loop/readiness/work/26fb5522f53f51b6-3abd4c9e/out-1/artifacts/`
   with the receipt's digests (parent `02093d2a70c7…`, landing `76c386250d17…`). The route refused the entry on both.
2. Plan revision 1 (2026-12-08T00:38:08Z) registered the gate events in the predicted strings of T1.1, T1.2 and T1.6,
   the debugger hold of T1.9, and the route, binding and records of T1.12.
3. The caller was then run once, one history a JVM, on those same cached archives, to see that its gates, its monitor
   reading and its debugger hold work. All twenty-two strings were the ones revision 1 predicts. This run is a check
   of the fixture and is not the evidence: the review job rebuilds both pins from the bundle and measures again.
4. Plan revision 2 pinned `public/runtime.json`, the class path of module `.` as the receipt records it
   (`python3 jobs/classpath.py write 26fb5522f53f --module .`).

## Reused, and from where

- **EW-1, accepted.** The ordinary-pool factory, the fresh wrapped token and the borrow-by-reference readback follow
  `examples/414-commons-pool-idle-validation/caller/PublicCaller.java` at repository revision
  `f4205bdfeb7870f5992ef45700c64be7f9d1a664`. Example 414's results (eviction after failed validation, PR #85) are
  not used.
- **Setup.** Request `verification/setups/concurrency-transfer-10/request.json`, case `t1-commons-pool-452`, task
  `landed-tests`, receipt `26fb5522f53f`. Nothing was prepared again.
- **The adapter's shape** follows `verification/projects/resilience4j/resilience4j/2507/…/public/adapter/qualify.py`
  (a case's own step around `project_worker.run_public`).
- No earlier review of #452 exists.

## Open beside the claims

- **`src/changes/changes.xml`** (`subject-54c12695335f`) is unresolved in the frozen routing. The generated brief
  proposes to classify it as release documentation scoped by pinned source. A correction is a new assessment
  (`brief_queue.py prove URL --reassess KEY --correction FILE`), which is outside this case's scope: the review counts
  the comparison as partially unresolved until someone records it.
- **`TestGenericObjectPool.java`** is scoped by pinned source. The setup ran the class natively on both pins (104 and
  109 tests) and the landed tests on the parent's code, where the two negative-limit tests failed and the ten-caller
  test passed.

- **Publishing while a job is only queued** (a shared limitation, not of this case). First failed operation:
  `brief_queue.py project-publish` on this comparison at commit `76b0a491e65f`, with the second job `queued` and
  not yet seen by a runner. The queue's view gives such a job `"why": null`, `project_review.collect` passes that to
  `project_pr.public_reason`, and `re.sub` raises `TypeError: expected string or bytes-like object, got 'NoneType'`
  (`llm-dlc/tools/project_review.py` line 340, `project_pr.py` line 39). The same publication succeeds once the job
  has a reason or a result. The line's tip (`e9ee68b02c33`) has the same two lines. A one-line edit of
  `project_pr.py` (`reason or ""`) is left as proposal
  [`af7235cd64b6`](proposals/af7235cd64b6ddbd4058eaf32c42801a512bda17d4d2d184198c51c4be6dc7cd/proposal.json), with its base and the new file by digest. Tried on a temporary copy,
  it let the publication through ("awaiting a collected job receipt"); the copy and what it rendered were
  discarded, and nothing in this case was published with it.

## What was observed

### First job: `20261207-222620-pr-commons-pool-452-review-35898e5b`, under plan revision 2

Passed, one step, from source commit `91450a7ca258`; 280 s for the step (310 s with preparation), 111 s of CPU, peak
868 MB, no network. [Receipt](../../../../../results/2026/12/07/20261207-222620-pr-commons-pool-452-review-35898e5b/result.json) ·
[Observations](runs/20261207-222620-pr-commons-pool-452-review-35898e5b/observations.json) ·
[Execution](runs/20261207-222620-pr-commons-pool-452-review-35898e5b/execution.json) ·
[Review as published under revision 2](review-under-revision-2.md)

**T1.1 to T1.11: twenty-two finite observations on the original JVM, all as predicted.** Each is one history on one
pin, in its own JVM, on the archive rebuilt from the setup's bundle (class digests as the brief gives them).

| Claim | Parent `baa9891e9d05` | Landing `e2c3d1f7eefb` |
|---|---|---|
| T1.1 | `created=2\|idle=2\|borrowed=[B,A]\|gate=peer-returned` | `created=1\|idle=1\|borrowed=[A]\|gate=peer-blocked` |
| T1.2 | `created=2\|idle=2\|borrowed=[A,B]\|gate=peer-returned` | `created=1\|idle=1\|borrowed=[B]\|gate=peer-blocked` |
| T1.3 | `created=1\|idle=1\|borrowed=[A]` | the same |
| T1.4 | `created=0\|idle=0\|borrowed=[]` | the same |
| T1.5 | `created=0\|idle=0\|borrowed=[]` | `created=2\|idle=2\|borrowed=[A,B]` |
| T1.6 | `created=2\|idle=2\|borrowed=[A,B]\|gate=peer-returned` | `created=1\|idle=1\|borrowed=[A]\|gate=peer-blocked` |
| T1.7 | `created=1\|idle=1\|borrowed=[A]\|sentinel=true\|addMonitor=false` | `created=1\|idle=1\|borrowed=[A]\|sentinel=true\|addMonitor=true` |
| T1.8 | `created=2\|idle=2\|borrowed=[A,B]` | the same |
| T1.9 | `created=2\|idle=2\|borrowed=[A,B]\|gate=both-admitted-at-idle-0` | the same |
| T1.10 | `created=2\|idle=1\|borrowed=[A]\|destroyed=[B]` | the same |
| T1.11 | `created=1\|idle=0\|borrowed=[A]\|active=1\|sentinel=true\|addMonitor=false` | the same |

What these establish and what they do not: the landing keeps one idle object on the three named overlaps and the
parent keeps two (T1.1, T1.2, T1.6), with the serial and limit controls behaving as documented (T1.3, T1.4, T1.5,
T1.10, T1.11). They are single schedules, not a statement about every schedule. Three registered defects were
observed: the landing calls the factory holding a monitor it took in `addObject` (T1.7, changed by the merge), and
both revisions overfill the one idle place through a return nested in a passivation callback (T1.8) and through two
overlapping returns (T1.9).

**T1.12: open on both pins, first stop `operation`, at entry admission.** The frozen monitor route
(`examples/tools/targets/monitor_histories.py`, files as at `4df18de2034a`, checked by digest in the job) does not
admit `org.apache.commons.pool2.impl.GenericObjectPool#addObject()V`: "counter requires entry descriptor ()I, found
()V", and for its other receiver model "synchronized-map requires entry descriptor
(Ljava/lang/String;Ljava/lang/String;)Z, found ()V". Its counter program is refused as well: "ticket method must
access one identified int field of the receiver". The stop is the same on the parent and on the landing.
[First stop](runs/20261207-222620-pr-commons-pool-452-review-35898e5b/first-stop.json) ·
[Parent record](runs/20261207-222620-pr-commons-pool-452-review-35898e5b/one-idle-place-coverage/parent.json) ·
[Landing record](runs/20261207-222620-pr-commons-pool-452-review-35898e5b/one-idle-place-coverage/fix.json)

- States 0, transitions 0, schedules 0, no witness, on either pin. The route's attempt took 0.29 s (parent) and
  0.32 s (landing) and 51 MB.
- As a diagnostic that reaches no verdict, the route's own stepper was started with admission set aside. It first
  refuses bytecode index 1 of `addObject()V`, `invokevirtual assertOpen:()V` ("unrepresented virtual target on the
  selected exact receiver"), on both pins.
- What lies beyond that stop, read from the disassembly the job kept (`one-idle-place-coverage/parent.javap.txt`,
  SHA-256 `d53d3572668f…`, 1693 lines; `fix.javap.txt`, `1bf48a419a47…`, 1716 lines; each is `javap -c -p` of the
  pool class of that pin). On the landing `addObject` enters `makeObjectCountLock` at index 27 and leaves it at 51,
  83 and 90; the parent's `addObject` has no monitor instruction. On both, `create` enters the same lock at 66
  (a re-entry on the landing), calls `AtomicLong.incrementAndGet` at 71, loops back from 187 to 43, calls the
  factory at 204, `Object.notifyAll` at 314 and `ConcurrentHashMap.put` at 491; `addIdleObject` calls the factory's
  passivation at 12 and the idle deque's `addFirst`/`addLast` at 29/40. The brief's three named gaps (re-entry, the
  atomic counter, the deque's lock) are all on this path and none was reached.

**The five kinds of evidence, for T1.12.** A legal model witness: none; no model of the pool was written, since one
made by hand would be a surrogate. A replay on original Java: the parent's two-object schedule is replayed by T1.1,
T1.2 and T1.6 through a public callback gate, as finite observations; the schedule was not produced by the route.
Exhaustive SC coverage of the original bytecode: none. Java memory-model evidence: none. An inductive result: none.
T1 is therefore **not a core transfer** in round 1: there is neither complete landed coverage nor a parent witness
by the route.

**Case-local effort for the first attempt.** Adapter: `public/adapter/one_idle_place_coverage.py` (144 lines) and
`public/adapter/review_idle_place.py` (118 lines); they supply the class, the entry and the receiver's name. Observer:
`public/caller/PublicCaller.java` (337 lines at the first job) and `public/caller/OverlappingReturns.java` (198
lines). No shared file was changed; one proposed edit of a shared tool is left under `proposals/` (see *Open beside the
claims*). The row the campaign's table reads is
[`first-attempt.json`](first-attempt.json).

### The publication stop, and its one correction

`project-publish` first refused with "finite JVM evidence does not match the caller in its job source". The worker
writes the question file again before the launcher reads it (`json.dumps(…, indent=2, ensure_ascii=False)`), and the
job records the digest of those bytes; this case's `public/comparison.json` had been written with another
indentation, so neither the file here nor the file at the job's source had that digest (`74d4a0bc4db3…` recorded,
`0141d088c145…` on file). The file was rewritten in the worker's form, checked to parse to the same value, and its
digest is now the recorded one. Nothing a claim predicts changed and nothing was measured again; the review then
published. This was the one diagnosis and correction of a `harness` stop.

### After the first job: three further claims (revision 3, 2026-12-08T07:36:56Z)

Read from the pinned sources, and registered before any of them ran:

- **T1.13, Remaining defect.** `preparePool()` reaches `ensureIdle`, which reads the idle size, creates and inserts
  with no lock, and has the same text on both revisions; the landing's outer monitor is in `addObject` alone. With
  `minIdle=1` two overlapping calls are predicted to leave two idle objects on both pins:
  `created=2|idle=2|borrowed=[B,A]|gate=peer-returned`. **T1.14** is its control, the same calls made serially:
  `created=1|idle=1|borrowed=[A]` on both.
- **T1.15, Remaining defect.** The landed `addObject` holds `makeObjectCountLock` across `create()` and the
  passivation callback, and `create()`, which `borrowObject()` calls on an empty pool, enters the same monitor. A
  second caller's nonblocking borrow is predicted to return its own new object on the parent
  (`created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-returned`) and to wait on the landing until the first
  caller's callback returns (`created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-blocked`). It is the caller-visible
  consequence of what T1.7 reads.

After the registration the three histories were run once on the setup's cached archives, as a check of the fixture
(and T1.1, T1.2 and T1.6 again, since their gate helper was generalised): all strings were the registered ones. That
run is not the evidence. The second job measures all fourteen histories and T1.12's attempt again, because an
attempt concludes only under the plan it ran under.

### Second job: `20261207-222620-pr-commons-pool-452-review-0a76ddb2`, under plan revision 3

To be written from the collected job.
