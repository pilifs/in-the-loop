# Commons Pool #452: case notes

Round 1 of `in-the-loop-concurrency-transfer-10`, position `t1-commons-pool`: a first attempt against the concurrency
library frozen at `4df18de2034a`. [Registered plan](plan.json) · [Plan revisions](plan-revisions/) ·
[Card](../../../../../experiments/concurrency-transfer-10/cards/t1-commons-pool-452.md) ·
[Registration all ten cases share](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

**Leg 3, 2026-12-08, the last.** The review is published and final for this case, under plan revision 3, from the
second job (`20261207-222620-pr-commons-pool-452-review-0a76ddb2`): twenty-eight observations on the original JVM as
predicted (fourteen histories on each pin), and T1.12 open on both pins at the same first stop as in the first job.
No job is pending and no leg is asked for. The first job's review stays beside it as
[`review-under-revision-2.md`](review-under-revision-2.md).

This leg registered nothing and ran nothing of the project: it read the collected job, published, and wrote these
notes, the campaign row and the fork story. One further prediction was read from the source and is left
unregistered, since the case has no leg left in which a job could measure it (see *Read from the source and not
registered*).

| Leg | What it did |
|---|---|
| 1 | Probe of the frozen route, plan revisions 1 and 2, the caller and the adapter, first job queued. |
| 2 | First job collected and published (22 of 22, T1.12 open). Revision 3 registered T1.13, T1.14 and T1.15 before they ran. Second job queued. |
| 3 | Second job collected and published (28 of 28, T1.12 open at the same stop). Notes, row and story finished. |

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

## What was done before each job, in order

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

Before the second job (leg 2):

5. The first job was collected and published under revision 2.
6. Plan revision 3 (2026-12-08T07:36:56Z) registered T1.13, T1.14 and T1.15, read from the pinned sources. None of
   the three histories had run.
7. The three histories, and T1.1, T1.2 and T1.6 again, were then run once on the cached archives as a check of the
   fixture. That run is not the evidence either.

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
  `brief_queue.py project-publish` on this comparison in leg 2, with the second job `queued` and not yet seen by a
  runner. The queue's view gives such a job `"why": null`, `project_review.collect` passes that to
  `project_pr.public_reason`, and `re.sub` raises `TypeError: expected string or bytes-like object, got 'NoneType'`
  (`llm-dlc/tools/project_review.py` line 340, `project_pr.py` line 39). The same publication succeeds once the job
  has a reason or a result, as it did in leg 3. A one-line edit of `project_pr.py` (`reason or ""`) is left as
  proposal
  [`af7235cd64b6`](proposals/af7235cd64b6ddbd4058eaf32c42801a512bda17d4d2d184198c51c4be6dc7cd/proposal.json), with
  its base and the new file by digest. Tried on a temporary copy, it let the publication through ("awaiting a
  collected job receipt"); the copy and what it rendered were discarded, and nothing in this case was published
  with it.
- **No maintainer question is registered**, in the frozen plan or in a revision. Two follow from what was observed
  and are left to whoever classifies the candidates: whether `preparePool()` is meant to keep `maxIdle` when two
  callers overlap (T1.13), and whether a nonblocking `borrowObject()` may wait for another caller's factory callback
  (T1.15). The brief records that the maintainer later removed the outer lock because it extended across user
  factory calls, which bears on the second; that later commit is outside this comparison.
- **Which word names T1.12's first stop.** The route refuses the entry before any instruction. The row files it
  under `operation` and keeps the reason as given; whether entry admission deserves a word of its own in the
  registration's list is the parent's to say. It will meet every case whose entry is not `()I` on a plain receiver.

## Read from the source and not registered

Leg 3 read the changed method and its helpers once more (`addObject`, `addIdleObject`, `create`, `ensureIdle`,
`returnObject`, `clear`, `close`, in the pinned sources of both revisions). No listing is kept: the passages are a
few lines each and are named here by method.

- **A preload whose passivation callback throws: the code predicts a defect, and it is not registered.**
  `addIdleObject` has the same text on both revisions. It calls `factory.passivateObject(p)` with no handler,
  after `create()` has counted the object and put it in `allObjects`, and before the insertion into the idle
  deque. If the callback throws, `addObject()` throws and the object is neither idle nor lent:
  `getNumActive()` (`allObjects.size() - idleObjects.size()`) counts it with no loan outstanding, it keeps a place
  of `maxTotal`, and neither `clear()` nor `close()` destroys it, since both take objects from the idle deque alone.
  `returnObject` handles the same failure by destroying the object. Predicted on both revisions, with the fixture's
  `maxTotal=2`: after one such add, zero idle, one active, nothing destroyed; one nonblocking borrow then succeeds
  and the next throws `NoSuchElementException` with a single object lent. Its control would be a return whose
  passivation throws: the object is destroyed once and its place is free again.
  Why it is not registered: the brief's fixture is a factory that always succeeds, a registration needs a third
  job under a fourth plan revision, and round 1 gives a case three legs. No runner was at work in this leg, so the
  job could not have come back in it. **Nothing of this prediction has run, inline or in a job**, so whoever takes
  it up still registers it before any measurement.
- **The wait inside `create()`: no defect predicted.** `create()` waits on `makeObjectCountLock` when its own
  increment passes `maxTotal` while another creation is in progress, and a wait releases the monitor however often
  it was entered, the landing's outer entry in `addObject` included. A landed add does not get there with a fixed
  `maxTotal`: it holds the monitor from its `createCount.get() < maxTotal` check to that increment, and every
  increment of `createCount` is made under the same monitor.
- **Mixed overlaps: nothing new to establish.** An add beside a `preparePool()`, or beside a return on another
  thread, overfills by the path of T1.13 or of T1.8 and T1.9.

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

Passed, one step, from the source of jj change `rrzypnzukmms` (commit `429fa7d14647` when the job ran); 268 s for
the step (295 s with preparation), 95 s of CPU, peak 905 MB (905,121,792 bytes), no network.
[Receipt](../../../../../results/2026/12/07/20261207-222620-pr-commons-pool-452-review-0a76ddb2/result.json) ·
[Observations](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json) ·
[Execution](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/execution.json) ·
[Review](review.md)

**T1.1 to T1.11 again: the same twenty-two strings as in the first job**, each matched to its prediction.

**T1.13, T1.14 and T1.15: six observations, all as predicted.**

| Claim | Parent `baa9891e9d05` | Landing `e2c3d1f7eefb` |
|---|---|---|
| T1.13 | `created=2\|idle=2\|borrowed=[B,A]\|gate=peer-returned` | the same |
| T1.14 | `created=1\|idle=1\|borrowed=[A]` | the same |
| T1.15 | `created=2\|idle=1\|borrowed=[A]\|loan=B\|gate=borrower-returned` | `created=2\|idle=1\|borrowed=[A]\|loan=B\|gate=borrower-blocked` |

What these establish and what they do not. `preparePool()` overfills the one idle place on both revisions when two
callers overlap in the creation callback (T1.13), and keeps one object when the calls are serial (T1.14): the
landing's monitor covers `addObject` and not the other public preload. On the landing a second caller's nonblocking
`borrowObject()` was seen BLOCKED in `GenericObjectPool.create` on the monitor the preloading caller took in
`addObject`, for as long as that caller's passivation callback was held; on the parent it returned its own new
object meanwhile (T1.15). That is the caller-visible side of what T1.7 reads. Each is one schedule on one JVM.

The review's first lines sort the five registered defects by what the two revisions did. T1.7 and T1.15 differ
between them: the review reads those as candidate regressions until someone classifies them. T1.8, T1.9 and T1.13
are the same on both: left in place by the pull request.

**T1.12 again: open on both pins, the same first stop.** `first-stop.json` equals the first job's apart from the
two receipt paths; the two side records equal the first job's apart from time and memory (0.25 s and 0.24 s,
50,464 KiB). States 0, transitions 0, schedules 0, no witness. The disassemblies are byte for byte the first job's.
[First stop](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/first-stop.json) ·
[Parent record](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/one-idle-place-coverage/parent.json) ·
[Landing record](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/one-idle-place-coverage/fix.json)

**The frozen library, at both jobs.** `git diff --stat 4df18de2034a842f2e8ffde2e9b51dc1af3f67e1 JOB_COMMIT -- lib/src
lib/python examples/tools/targets`, and the same for the six publishers the registration names, are both empty at
the first job's source (`91450a7ca258`) and at the second's (`429fa7d14647`). Each side record also holds the
digests of the five route files the attempt loaded, and marks `monitor_histories.py`, `monitor_cover.py` and
`proof_coverage.py` as equal to the baseline's.

**Raw listings kept by the jobs.** Each is `javap -c -p` of `GenericObjectPool.class` from the pool archive the job
rebuilt for that pin, and is what the instruction indices in these notes are read from. Both jobs kept the same
bytes.

| File, under `runs/JOB/one-idle-place-coverage/` | SHA-256 | Lines | Shows |
|---|---|---|---|
| `parent.javap.txt` | `d53d3572668fba8e56c85903553ccd346b594036e061f367ef1661513177f6f2` | 1693 | The parent's pool class: `addObject` with no monitor instruction. |
| `fix.javap.txt` | `1bf48a419a47d48cd5f2e7df261ec84848604bffc84c9880f4fb193375af578d` | 1716 | The landing's pool class: `addObject` entering `makeObjectCountLock` at index 27, around `create` and `addIdleObject`. |

**Case-local effort at the second job.** The adapter is unchanged (144 and 118 lines). The observer grew with the
three histories: `public/caller/PublicCaller.java` is 446 lines, `public/caller/OverlappingReturns.java` 198.
