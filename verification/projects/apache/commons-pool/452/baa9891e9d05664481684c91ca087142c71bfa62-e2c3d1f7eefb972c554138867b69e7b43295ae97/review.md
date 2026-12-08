# Proof Workflow review

Can two preloads overfill one idle place, and what do callbacks and returns observe at that boundary?

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `T1.7` · The documented absence of a pool synchronization block around factory creation holds on the parent addObject path and fails on the fix. The parent `baa9891e9d05` returned `created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=false`. The merge `e2c3d1f7eefb` returned `created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=true`. [Claim](#remaining-defect--t17) · [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json) · candidate [`RC-5206bbd614`](../../../../../review-candidates.md#rc-5206bbd614)
- `T1.15` · While one caller's preload is inside its factory passivation callback, another caller's nonblocking borrowObject() returns a new object on the parent and waits for that callback on the fix. The parent `baa9891e9d05` returned `created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-returned`. The merge `e2c3d1f7eefb` returned `created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-blocked`. [Claim](#remaining-defect--t115) · [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json) · candidate [`RC-133c21b3c2`](../../../../../review-candidates.md#rc-133c21b3c2)

**Left in place by the pull request — 3.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T1.8` · Both revisions can finish a preload with two idle objects despite maxIdle=1 if its passivation callback returns a distinct valid loan. Both revisions returned `created=2|idle=2|borrowed=[A,B]`. [Claim](#remaining-defect--t18) · [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json) · candidate [`RC-c525dceccd`](../../../../../review-candidates.md#rc-c525dceccd)
- `T1.9` · Two distinct overlapping returns can overfill the same one-place idle budget on both revisions. Both revisions returned `created=2|idle=2|borrowed=[A,B]|gate=both-admitted-at-idle-0`. [Claim](#remaining-defect--t19) · [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json) · candidate [`RC-e006a1e65c`](../../../../../review-candidates.md#rc-e006a1e65c)
- `T1.13` · Two overlapping preparePool() calls leave two idle objects in the one idle place on both revisions. Both revisions returned `created=2|idle=2|borrowed=[B,A]|gate=peer-returned`. [Claim](#remaining-defect--t113) · [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json) · candidate [`RC-1f19b2038e`](../../../../../review-candidates.md#rc-1f19b2038e)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** First stop, `operation`: the frozen monitor route (`examples/tools/targets/monitor_histories.py`) does not admit the entry `org.apache.commons.pool2.impl.GenericObjectPool#addObject()V`. Its counter model answers "counter requires entry descriptor ()I, found ()V" and its other model "synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found ()V". No schedule was covered and no witness produced (0 states, 0 transitions). With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index 1 of `addObject()V`, `invokevirtual Method assertOpen:()V`: "unrepresented virtual target on the selected exact receiver".

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 3** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`single-pr-commons-pool-452-37d7e79a2a12-brief`), 2026-12-08T00:38:08Z: T1.1, T1.2 and T1.6 predict which gate event is seen on each pin, in the observed string. T1.9 is held at the idle deque's insertion entry in a second JVM through the JDK's debugger interface and needs the observation role alone. T1.12 names the frozen route it is given, the binding and what the job records. EW-1's reuse is stated. Why: Registered before any JVM history ran and before any job. The frozen plan asked that the gate event be recorded and left it out of the predicted strings, so a matching tuple did not show that the schedule was seen. The original returnObject has no public callback between its size decision and its insertion (getLifo and isClosed are final), so the two-return schedule needs a debugger hold on unmodified bytecode. The frozen library has one route for two workers on a monitor-protected receiver, and the plan did not say which route the first attempt uses or where its stop is kept. One thing was seen before this revision: an inline probe gave that route the two original pool classes from the setup's own build (jar digests as in receipt 26fb5522f53f) and it refused the entry on both pins. T1.12's predictions are unchanged by it. Changes: check, prediction, question. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`single-pr-commons-pool-452-37d7e79a2a12-brief`), 2026-12-08T00:41:09Z: The route pins the caller's launch manifest, public/runtime.json, by its SHA-256. Why: The manifest writes out the ordered class path of module . as receipt 26fb5522f53f records it (python3 jobs/classpath.py write 26fb5522f53f --module .): the pool archive of each pin first, then cglib and the four ASM archives of its runtime scope. Nothing a claim predicts or how it is checked changes. No job has run. Changes: observation. [Record](plan-revisions/2.json)
- Revision 3, by the domain phase (`single-pr-commons-pool-452-37d7e79a2a12-brief`), 2026-12-08T07:36:56Z: Three claims are added and none is changed. T1.13 (Remaining defect): two overlapping preparePool() calls on the one idle place. T1.14 (Control): the same two calls made serially. T1.15 (Remaining defect): a nonblocking borrowObject() made while another caller's preload is inside its factory callback. Why: Read from the pinned sources after the first job was collected (20261207-222620-pr-commons-pool-452-review-35898e5b: twenty-two observations as revision 2 predicts, T1.12 open at entry admission). ensureIdle, which preparePool() reaches, reads the idle size, creates and inserts with no lock, has the same text on both revisions, and has the factory's creation callback between the reading and the insertion: the other public preload is predicted to overfill the one idle place on both pins. The landed addObject holds makeObjectCountLock across create() and the passivation callback, and create(), which borrowObject() calls on an empty pool, enters the same monitor: a second caller's nonblocking borrow is predicted to wait on the fix and to return on the parent. None of the three histories has run on either pin, inline or in a job. The eleven registered histories and T1.12's attempt are unchanged; the next job measures them again, since an attempt concludes only under the plan it ran under, and the first job stays in the review as an attempt under revision 2. Changes: control, question. [Record](plan-revisions/3.json)

**Parent `baa9891e9d05`.** The original JVM observation was `{"return": "created=2|idle=2|borrowed=[B,A]|gate=peer-returned"}`.

**Landed revision `e2c3d1f7eefb`.** The original JVM observation was `{"return": "created=1|idle=1|borrowed=[A]|gate=peer-blocked"}`.

[Landed comparison](https://github.com/apache/commons-pool/compare/baa9891e9d05664481684c91ca087142c71bfa62...e2c3d1f7eefb972c554138867b69e7b43295ae97) · [Submitted PR](https://github.com/apache/commons-pool/pull/452) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · T1.1

Two overlapping preloads admit two distinct idle objects on the parent under this witness. The fix admits only A.

Run the gatedAdds fixture with leader A and peer B. On parent obtain peer return before leader release. On fix positively identify peer blocked on the leader-owned outer monitor before releasing A. Snapshot and drain FIFO.

An insertion that occurs before the peer checks a full one-place pool consumes its sole place. If B completes its insertion before the already-admitted A inserts, FIFO makes B observable first.

Falsifier — With the gates positively witnessed, either surviving identity or the creation count, idle size or FIFO readback differs. An unmatched gate cannot establish the row. The observed string ends with the gate event that was seen: the peer's return on the parent, the peer blocked on the leader's addObject monitor on the fix. The other event on either pin refutes the row.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[B,A]|gate=peer-returned"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|gate=peer-blocked"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Variation · T1.2

Reversing the leader reverses the parent FIFO result. Only B is created and recoverable on the fix.

Repeat T1.1 changing only the identity of the first actor. B leads and A is the peer. Retain the same gate, capacity, factory and FIFO policy.

The successful creation belongs to the first admitted actor on the fix. On the parent, the peer can insert first whichever actor is leader.

Falsifier — The positively witnessed reverse schedule gives an incorrect count, survivor or FIFO sequence. The observed string ends with the gate event that was seen: the peer's return on the parent, the peer blocked on the leader's addObject monitor on the fix. The other event on either pin refutes the row.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=peer-returned"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[B]|gate=peer-blocked"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Control · T1.3

Both revisions preload precisely A when calls are serial and there is a single idle place.

From empty, call addObject as A and wait for return before calling addObject as B. Drain FIFO.

The second admission sees A idle and the sole place full.

Falsifier — A second object is created, the drain loses A, or either call throws.

Independent control — T1.4

- **parent** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Control · T1.4

Both revisions suppress every preload when no idle place is allowed.

Use T1.3 with maxIdle=0. No borrow is needed to drain the empty snapshot.

An empty pool already has as many idle objects as its zero-place limit permits.

Falsifier — A creation, a nonzero idle count or an exception occurs.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=0|idle=0|borrowed=[]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=0|idle=0|borrowed=[]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Control · T1.5

At maxIdle=-1 the parent suppresses both serial preloads. The fix observes the documented unlimited idle setting and stores both.

Use T1.3 with maxIdle=-1 and maxTotal still 2. Snapshot and drain FIFO.

The negative idle limit removes the idle cap. There are exactly two total places for the two distinct creations. The calls are serial.

Falsifier — Parent creates or retains an object, or fix fails to create and return exactly A then B.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=0|idle=0|borrowed=[]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Challenge · T1.6

Changing only the retrieval policy exposes the most recently inserted identity first on the parent. The sole fixed-side identity remains A.

Repeat T1.1 with lifo=true, keeping leader A, callback gates and all capacity parameters fixed. Drain in the order observed by borrowObject.

B inserts before A on the named parent schedule. A is the most recently added identity. On the fix the only possible result of a one-entry drain is A.

Falsifier — With B before A at insertion on the parent, B comes out first, or either revision gives a different tuple. The observed string ends with the gate event that was seen: the peer's return on the parent, the peer blocked on the leader's addObject monitor on the fix. The other event on either pin refutes the row.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=peer-returned"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|gate=peer-blocked"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Remaining defect · T1.7

The documented absence of a pool synchronization block around factory creation holds on the parent addObject path and fails on the fix.

One actor adds A. Inspect monitorReadback in the factory creation callback before A becomes idle. Require the captured callback actually runs under addObject, the sentinel is visible, and the call completes. Snapshot and drain A.

The class implementation note addresses deadlock avoidance for user-supplied factory methods. The sentinel supplies a positive instrument check. The separate borrow callback isolates this add-specific monitor.

Falsifier — With positive sentinel and frame evidence, an addObject-acquired monitor is present on the parent or absent on the fix, or either readback loses A.

Independent control — T1.11

- **parent** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=false"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=true"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Remaining defect · T1.8

Both revisions can finish a preload with two idle objects despite maxIdle=1 if its passivation callback returns a distinct valid loan.

On one thread borrow A from an empty pool. Call addObject to create B. In passivateObject(B), call returnObject(A) exactly once on the same pool. Passivation of A returns normally without recursion. Complete B passivation and addObject, snapshot and drain FIFO.

A is returned and inserted during B passivation. The preload had already checked capacity and inserts B on resumption. Two distinct admitted references distinguish this excess from a stale counter.

Falsifier — On either pin, after the nested return and outer preload complete normally, the idle snapshot differs from two, the FIFO readback differs from [A,B], or the factory creates a different number.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Remaining defect · T1.9

Two distinct overlapping returns can overfill the same one-place idle budget on both revisions.

Borrow A then B from empty and hand the separate loans to two already-running actors, in a second JVM on the same ordered class path. Use the overlappingReturns fixture: hold each returning thread at the entry of LinkedBlockingDeque.addLast called from GenericObjectPool.returnObject, read the idle deque's count as 0 with both held, let A finish its call, read the count as 1, then let B finish. Snapshot and drain FIFO in the second JVM.

The return path checks idle size separately from its deque insertion and serializes each pooled object separately. The two loans have distinct locks. In the serial control the second loan is destroyed.

Falsifier — With both threads positively held at the insertion entry from returnObject and the idle count read as 0, either pin ends with another creation count, idle count or FIFO readback than two, two and A then B. A thread that never reaches the entry, a count other than 0 with both held or other than 1 after A, or a second JVM on another pool archive leaves the history unobserved.

Independent control — T1.10

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=both-admitted-at-idle-0"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=both-admitted-at-idle-0"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Control · T1.10

With two outstanding loans returned serially, both revisions keep the first and destroy the second exactly once.

Borrow A then B from empty. Complete returnObject(A) before returnObject(B) starts. At both returns complete, read the factory destruction log before cleanup, snapshot and drain FIFO.

The second return sees the place filled by A. The destruction callback distinguishes releasing B from losing the reference.

Falsifier — Either revision creates more than two, retains another identity, or its destruction log before cleanup differs from the single event for B.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|destroyed=[B]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|destroyed=[B]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Control · T1.11

The same factory callback reached by borrowing from empty exposes the sentinel and no monitor acquired in GenericObjectPool.addObject on either revision.

Borrow A from empty. Inspect monitorReadback during its creation. Check the returned identity and snapshot getNumActive() and getNumIdle() before returning A. This row records the borrower’s returned reference directly.

This public path invokes the same factory without a call to addObject. It proves the monitor probe can see a real owned monitor on this instrumented JVM.

Falsifier — The sentinel is missing, an addObject acquisition is reported, or the sole created loan A is not active with zero idle.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=1|idle=0|borrowed=[A]|active=1|sentinel=true|addMonitor=false"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=0|borrowed=[A]|active=1|sentinel=true|addMonitor=false"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Formal obligation · T1.12

Under the frozen two-add SC domain the parent has a replayable two-object schedule. Every complete fixed-side schedule preserves one created and idle object identified with its winning caller.

Use scheduleCoverage with already-running A and B and a successful noncoordinating factory. Enumerate from the initialized receiver. Measure the creation count, final idle count and exact identity after both normal returns.

One idle place admits one preload once check and insertion are indivisible with respect to competing add calls. The original-bytecode successor graph, the independently read public state and the replayed parent witness test this argument at different boundaries.

Falsifier — A fixed-side terminal with other counts, an unrecognized identity, or a rejected replay on the original parent contradicts the associated claim. A missing enabled edge, false equivalence of locks, new unqualified operation or unobserved replay leaves the affected conclusion open.

Independent control — T1.3

- **parent** · open · open. First stop, `operation`: the frozen monitor route (`examples/tools/targets/monitor_histories.py`) does not admit the entry `org.apache.commons.pool2.impl.GenericObjectPool#addObject()V`. Its counter model answers "counter requires entry descriptor ()I, found ()V" and its other model "synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found ()V". No schedule was covered and no witness produced (0 states, 0 transitions). With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index 1 of `addObject()V`, `invokevirtual Method assertOpen:()V`: "unrepresented virtual target on the selected exact receiver". [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/one-idle-place-coverage/parent.json)
- **fix** · open · open. First stop, `operation`: the frozen monitor route (`examples/tools/targets/monitor_histories.py`) does not admit the entry `org.apache.commons.pool2.impl.GenericObjectPool#addObject()V`. Its counter model answers "counter requires entry descriptor ()I, found ()V" and its other model "synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found ()V". No schedule was covered and no witness produced (0 states, 0 transitions). With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index 1 of `addObject()V`, `invokevirtual Method assertOpen:()V`: "unrepresented virtual target on the selected exact receiver". [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/one-idle-place-coverage/fix.json)

### Remaining defect · T1.13

Two overlapping preparePool() calls leave two idle objects in the one idle place on both revisions.

Departure from the pool fixture: minIdle=1, so that preparePool() asks for one idle object. Actors A and B each call preparePool() once on the empty pool. Hold the leader A inside its own successful factory creation callback, just before that callback returns and with no fixture lock held. Start B's call. Release A once B has returned, or once ThreadMXBean positively shows B BLOCKED on a monitor A owns. Snapshot and drain FIFO.

preparePool() reaches ensureIdle, which reads the idle size, creates an object and then inserts it with no lock around the three steps, and the factory's creation callback lies between the reading and the insertion. That method has the same source text on both revisions: the landing put its outer monitor in addObject alone. getMinIdle() is capped by maxIdle, so each call asks for exactly one idle object.

Falsifier — With the leader positively held in its creation callback, B is seen blocked on a monitor of the leader instead of returning, or either pin ends with another creation count, idle count or FIFO readback than two, two and B then A. The observed string ends with the gate event that was seen. A leader that never reaches the callback, or a peer neither returned nor seen blocked, leaves the history unobserved.

Independent control — T1.14

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[B,A]|gate=peer-returned"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[B,A]|gate=peer-returned"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Control · T1.14

Serial preparePool() calls with minIdle=1 leave exactly one idle object on both revisions.

The same departure, minIdle=1. A's preparePool() returns before B's starts. Snapshot and drain FIFO.

The second call reads one idle object, which is all getMinIdle() asks for, and creates nothing.

Falsifier — Either revision creates a second object, ends with another idle count, loses A or throws.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

### Remaining defect · T1.15

While one caller's preload is inside its factory passivation callback, another caller's nonblocking borrowObject() returns a new object on the parent and waits for that callback on the fix.

Pool fixture unchanged (blockWhenExhausted=false, maxTotal=2). Actor A calls addObject() and is held in its own successful passivateObject callback, as in gatedAdds. Actor B then calls borrowObject() once and keeps its loan. Release A once B has returned, or once ThreadMXBean positively shows B BLOCKED with its top frame GenericObjectPool.create on a monitor that A owns and acquired in GenericObjectPool.addObject. After both calls return, record B's loan by reference, snapshot and drain FIFO.

The landed addObject holds the pool's creation-count monitor across create() and the passivation callback. borrowObject() on an empty pool calls create(), which enters the same monitor before it counts. The parent takes that monitor only inside create() and leaves it before any factory call. The class's implementation note says no factory method is called within a synchronization block, and blockWhenExhausted=false asks borrowObject() not to wait.

Falsifier — With A positively held in its callback, B is seen blocked on the parent, or B returns on the fix before A is released, or either pin ends with another tuple than two creations, one idle object A, and B's loan the object B's own call created. The observed string ends with the gate event that was seen: gate=borrower-returned on the parent, gate=borrower-blocked on the fix. A borrower blocked on another monitor or in another frame than GenericObjectPool.create is not counted as blocked and leaves the history unobserved.

Independent control — T1.11

- **parent** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-returned"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-blocked"} [Evidence](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/observations.json)

## Preservation and coverage

Registered controls include T1.3, T1.4, T1.5, T1.10, T1.11, T1.14.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 151.9 minutes after submission.

Attempt `20261207-222620-pr-commons-pool-452-review-35898e5b` used an earlier registration. [Original execution](runs/20261207-222620-pr-commons-pool-452-review-35898e5b/execution.json)

Attempt `20261207-222620-pr-commons-pool-452-review-35898e5b` ran under revision 2 of the plan, and is graded against it: none of its 22 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[First failed operation](runs/20261207-222620-pr-commons-pool-452-review-35898e5b/first-stop.json)

[`20261207-222620-pr-commons-pool-452-review-35898e5b` job specification](../../../../../jobs/2026/12/07/20261207-222620-pr-commons-pool-452-review-35898e5b.json)

[First failed operation](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/first-stop.json)

[`20261207-222620-pr-commons-pool-452-review-0a76ddb2` job specification](../../../../../jobs/2026/12/07/20261207-222620-pr-commons-pool-452-review-0a76ddb2.json)

[Execution record and original classpath](runs/20261207-222620-pr-commons-pool-452-review-0a76ddb2/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
