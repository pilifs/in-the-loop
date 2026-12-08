# Proof Workflow review

Can two concurrent addObject() calls overfill one idle place, and does exploring the original JVM schedules establish the one-place bound after the landing?

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `T1.7` · The documented absence of a pool synchronization block around factory creation holds on the parent addObject path and fails on the fix. The parent `baa9891e9d05` returned `created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=false`. The merge `e2c3d1f7eefb` returned `created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=true`. [Claim](#remaining-defect--t17) · [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json) · candidate [`RC-5206bbd614`](../../../../../../../review-candidates.md#rc-5206bbd614)
- `T1.15` · While one caller's preload is inside its factory passivation callback, another caller's nonblocking borrowObject() returns a new object on the parent and waits for that callback on the fix. The parent `baa9891e9d05` returned `created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-returned`. The merge `e2c3d1f7eefb` returned `created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-blocked`. [Claim](#remaining-defect--t115) · [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json) · candidate [`RC-133c21b3c2`](../../../../../../../review-candidates.md#rc-133c21b3c2)

**Left in place by the pull request — 4.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T1.8` · Both revisions can finish a preload with two idle objects despite maxIdle=1 if its passivation callback returns a distinct valid loan. Both revisions returned `created=2|idle=2|borrowed=[A,B]`. [Claim](#remaining-defect--t18) · [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json) · candidate [`RC-c525dceccd`](../../../../../../../review-candidates.md#rc-c525dceccd)
- `T1.9` · Two distinct overlapping returns can overfill the same one-place idle budget on both revisions. Both revisions returned `created=2|idle=2|borrowed=[A,B]|gate=both-admitted-at-idle-0`. [Claim](#remaining-defect--t19) · [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json) · candidate [`RC-e006a1e65c`](../../../../../../../review-candidates.md#rc-e006a1e65c)
- `T1.13` · Two overlapping preparePool() calls leave two idle objects in the one idle place on both revisions. Both revisions returned `created=2|idle=2|borrowed=[B,A]|gate=peer-returned`. [Claim](#remaining-defect--t113) · [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json) · candidate [`RC-1f19b2038e`](../../../../../../../review-candidates.md#rc-1f19b2038e)
- `T1.18` · Both revisions lose a usable slot when passivation throws during a preload. No caller obtained A, yet the pool counts it active. Both revisions returned `add=marker|created=1|active=1|idle=0|destroyed=[]|borrow1=B|borrow2=NoSuchElementException`. [Claim](#remaining-defect--t118) · [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json) · candidate [`RC-29e3cc6f67`](../../../../../../../review-candidates.md#rc-29e3cc6f67)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The exploration stopped short: 450 runs made and a further order still asked for.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-commons-pool-452-7e8962975580-brief`), 2026-12-08T19:06:22Z: The three schedule claims are bound to their scenarios. route.scheduleCover pins schedule-cover.json, which gives T1.12, T1.16 and T1.17 one scenario class each under public/scenario/ by the SHA-256 of its source (OnePlaceAdds, ZeroPlaceAdds, UnlimitedAdds), two actors, the allowed observations and each side's prediction exactly as the frozen plan's scheduleQuestion states them, the explorer's own limit of 20,000 runs on every side, and for T1.17's parent the second reading against the single observation created=0 idle=0 fifo=[]. route.runtimeSha256 pins public/runtime.json, the class path of module . as receipt 26fb5522f53f records it, byte for byte the first review's. The public caller is the first review's with two histories added for T1.18 and T1.19, whose predictions the frozen plan already holds. The plan's questions become one question for the maintainers; the three the generate stage listed are kept as scheduleCoverage.reviewQuestions. Why: The schedule explorer's review row needs the question registered before any exploration runs (llm-dlc/project-proof.md, Schedules on the JVM), and the publisher holds each exploration to the registered scenario source. Each scenario follows the plan's scheduleCoverage: setup() runs both actors' call twice and the readback on a throwaway pool, then constructs the pool under study; each actor calls addObject() once and sets its own flag; observe() reads the flags before it calls anything on the pool. Nothing was explored before this revision: the scenarios were compiled against both original archives and nothing else. The three questions of the frozen plan are what this review itself asks (answered by T1.12; by T1.16 and T1.17; by T1.7 to T1.11, T1.13 to T1.15, T1.18 and T1.19), and the review prints a plan's questions as input asked of the maintainers and files each as a candidate. One question does depend on the maintainers' intent and changes how T1.9 and T1.13 are read: whether maxIdle is meant to hold for overlapping preparePool() and returnObject() calls as the change makes it hold for addObject(). Changes: check, observation, question. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-commons-pool-452-7e8962975580-brief`), 2026-12-08T19:32:26Z: The three explorations of the parent archive get a run limit each as the job's time bound, registered in schedule-cover.json (runLimits): 3,000 runs for T1.16, 1,000 for T1.17 and 450 for T1.12. The landed side keeps the explorer's own 20,000 on all three claims. Scenarios, actors, allowed observations and predictions are unchanged. scheduleCoverage also registers a diagnostic that decides nothing: where an exploration stops at its limit, the job step runs each backtrack request the explorer's race analysis reads from the first run once, shallowest first, with the explorer's controller, and twice more any that ends outside the allowed observations in a way the exploration had not reached. Why: After revision 1 each exploration was tried once on the setup's cached archives under the probe's cap of five minutes, as a check of the scenarios and to size the job; none of that is evidence, and the job measures again on rebuilt archives. The landed side finished in 7 runs for each claim (4 to 15 seconds). The parent side did not finish: two size() calls on the idle deque's ReentrantLock gave 453 runs in 300 seconds for T1.16 with five of seven first-level backtrack requests still open, the one request finished inside the lock's release having taken 387 runs; T1.12 gave 150 runs in 197 seconds, all with one idle object, at 8 kB of run records a run. The run records are committed with the review, since the publisher reads them again, so a parent exploration at the explorer's 20,000 runs would take hours and tens of megabytes and, by the growth of the open requests, would still not finish. T1.17's parent executes the same instructions as T1.16's (the limit is compared once), so the larger budget is spent once. A limit below 20,000 leaves a row open, never established. The diagnostic is registered because the explorer's search takes the deepest open request first: on the cached parent archive the schedule in which the second caller reads the idle count before the first inserts was one first-level request away from run 0, and was not reached in 150 runs. Saying which observations lie one request away, without counting them as the explorer's own finding, is what the round's record of a first stop needs. Changes: check. [Record](plan-revisions/2.json)

## Maintainer input

- Is maxIdle meant to bound the idle objects when two preparePool() calls, or two returnObject() calls, overlap, as this change makes it for two addObject() calls? This comparison's first review observed two idle objects at maxIdle=1 on both revisions for each (T1.13, T1.9). If the bound is meant only for calls made one after the other on those two paths, the two observations are the intended behavior and not defects the change left in place.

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

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[B,A]|gate=peer-returned"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|gate=peer-blocked"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Variation · T1.2

Reversing the leader reverses the parent FIFO result. Only B is created and recoverable on the fix.

Repeat T1.1 changing only the identity of the first actor. B leads and A is the peer. Retain the same gate, capacity, factory and FIFO policy.

The successful creation belongs to the first admitted actor on the fix. On the parent, the peer can insert first whichever actor is leader.

Falsifier — The positively witnessed reverse schedule gives an incorrect count, survivor or FIFO sequence. The observed string ends with the gate event that was seen: the peer's return on the parent, the peer blocked on the leader's addObject monitor on the fix. The other event on either pin refutes the row.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=peer-returned"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[B]|gate=peer-blocked"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.3

Both revisions preload precisely A when calls are serial and there is a single idle place.

From empty, call addObject as A and wait for return before calling addObject as B. Drain FIFO.

The second admission sees A idle and the sole place full.

Falsifier — A second object is created, the drain loses A, or either call throws.

Independent control — T1.4

- **parent** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.4

Both revisions suppress every preload when no idle place is allowed.

Use T1.3 with maxIdle=0. No borrow is needed to drain the empty snapshot.

An empty pool already has as many idle objects as its zero-place limit permits.

Falsifier — A creation, a nonzero idle count or an exception occurs.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=0|idle=0|borrowed=[]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=0|idle=0|borrowed=[]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.5

At maxIdle=-1 the parent suppresses both serial preloads. The fix observes the documented unlimited idle setting and stores both.

Use T1.3 with maxIdle=-1 and maxTotal still 2. Snapshot and drain FIFO.

The negative idle limit removes the idle cap. There are exactly two total places for the two distinct creations. The calls are serial.

Falsifier — Parent creates or retains an object, or fix fails to create and return exactly A then B.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=0|idle=0|borrowed=[]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Challenge · T1.6

Changing only the retrieval policy exposes the most recently inserted identity first on the parent. The sole fixed-side identity remains A.

Repeat T1.1 with lifo=true, keeping leader A, callback gates and all capacity parameters fixed. Drain in the order observed by borrowObject.

B inserts before A on the named parent schedule. A is the most recently added identity. On the fix the only possible result of a one-entry drain is A.

Falsifier — With B before A at insertion on the parent, B comes out first, or either revision gives a different tuple. The observed string ends with the gate event that was seen: the peer's return on the parent, the peer blocked on the leader's addObject monitor on the fix. The other event on either pin refutes the row.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=peer-returned"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|gate=peer-blocked"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Remaining defect · T1.7

The documented absence of a pool synchronization block around factory creation holds on the parent addObject path and fails on the fix.

One actor adds A. Inspect monitorReadback in the factory creation callback before A becomes idle. Require the captured callback actually runs under addObject, the sentinel is visible, and the call completes. Snapshot and drain A.

The class implementation note addresses deadlock avoidance for user-supplied factory methods. The sentinel supplies a positive instrument check. The separate borrow callback isolates this add-specific monitor.

Falsifier — With positive sentinel and frame evidence, an addObject-acquired monitor is present on the parent or absent on the fix, or either readback loses A.

Independent control — T1.11

- **parent** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=false"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]|sentinel=true|addMonitor=true"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Remaining defect · T1.8

Both revisions can finish a preload with two idle objects despite maxIdle=1 if its passivation callback returns a distinct valid loan.

On one thread borrow A from an empty pool. Call addObject to create B. In passivateObject(B), call returnObject(A) exactly once on the same pool. Passivation of A returns normally without recursion. Complete B passivation and addObject, snapshot and drain FIFO.

A is returned and inserted during B passivation. The preload had already checked capacity and inserts B on resumption. Two distinct admitted references distinguish this excess from a stale counter.

Falsifier — On either pin, after the nested return and outer preload complete normally, the idle snapshot differs from two, the FIFO readback differs from [A,B], or the factory creates a different number.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Remaining defect · T1.9

Two distinct overlapping returns can overfill the same one-place idle budget on both revisions.

Borrow A then B from empty and hand the separate loans to two already-running actors, in a second JVM on the same ordered class path. Use the overlappingReturns fixture: hold each returning thread at the entry of LinkedBlockingDeque.addLast called from GenericObjectPool.returnObject, read the idle deque's count as 0 with both held, let A finish its call, read the count as 1, then let B finish. Snapshot and drain FIFO in the second JVM.

The return path checks idle size separately from its deque insertion and serializes each pooled object separately. The two loans have distinct locks. In the serial control the second loan is destroyed.

Falsifier — With both threads positively held at the insertion entry from returnObject and the idle count read as 0, either pin ends with another creation count, idle count or FIFO readback than two, two and A then B. A thread that never reaches the entry, a count other than 0 with both held or other than 1 after A, or a second JVM on another pool archive leaves the history unobserved.

Independent control — T1.10

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=both-admitted-at-idle-0"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[A,B]|gate=both-admitted-at-idle-0"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.10

With two outstanding loans returned serially, both revisions keep the first and destroy the second exactly once.

Borrow A then B from empty. Complete returnObject(A) before returnObject(B) starts. At both returns complete, read the factory destruction log before cleanup, snapshot and drain FIFO.

The second return sees the place filled by A. The destruction callback distinguishes releasing B from losing the reference.

Falsifier — Either revision creates more than two, retains another identity, or its destruction log before cleanup differs from the single event for B.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|destroyed=[B]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|destroyed=[B]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.11

The same factory callback reached by borrowing from empty exposes the sentinel and no monitor acquired in GenericObjectPool.addObject on either revision.

Borrow A from empty. Inspect monitorReadback during its creation. Check the returned identity and snapshot getNumActive() and getNumIdle() before returning A. This row records the borrower’s returned reference directly.

This public path invokes the same factory without a call to addObject. It proves the monitor probe can see a real owned monitor on this instrumented JVM.

Falsifier — The sentinel is missing, an addObject acquisition is reported, or the sole created loan A is not active with zero idle.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=1|idle=0|borrowed=[A]|active=1|sentinel=true|addMonitor=false"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=0|borrowed=[A]|active=1|sentinel=true|addMonitor=false"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Formal obligation · T1.12

With two ungated adds and one idle place, every landed schedule returns normally with one creation, one idle object and the winning actor’s exact reference. On the parent an interleaving admits two distinct objects.

Use the scheduleCoverage fixture at maxIdle=1. Read the factory count, idle count and FIFO loans after both normal returns. Name tokens by creating actor A or B.

The first landed insertion and next admission check are ordered by the same reentrant monitor. The parent lets both actors observe the initially empty pool before either inserts. FIFO identifies the insertion order at the public borrow boundary.

Falsifier — A completed landed schedule outside the two allowed outcomes or a failing identity/normal-return check contradicts the bound. A complete checked parent exploration with only one-place outcomes refutes the existential prediction. A purported parent witness must return two exact references in insertion order and replay twice.

Independent control — T1.3

- **parent** · open · open. The exploration stopped short: 450 runs made and a further order still asked for. [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.12/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `OnePlaceAdds` under sequential consistency: 7 run(s), 4673 transitions, 15329 instructions of the original classes ends in an allowed observation (`created=1 idle=1 fifo=[A]`, `created=1 idle=1 fifo=[B]`). Predicted: established. Original archive SHA-256 `76c386250d1724e6366896e1ef0ef90c6c9205e3d1d0808e31af92ce1f08bb60`. [Exploration receipt](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.12/fix/receipt.json) [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.12/fix/receipt.json)

### Remaining defect · T1.13

Two overlapping preparePool() calls leave two idle objects in the one idle place on both revisions.

Departure from the pool fixture: minIdle=1, so that preparePool() asks for one idle object. Actors A and B each call preparePool() once on the empty pool. Hold the leader A inside its own successful factory creation callback, just before that callback returns and with no fixture lock held. Start B's call. Release A once B has returned, or once ThreadMXBean positively shows B BLOCKED on a monitor A owns. Snapshot and drain FIFO.

preparePool() reaches ensureIdle, which reads the idle size, creates an object and then inserts it with no lock around the three steps, and the factory's creation callback lies between the reading and the insertion. That method has the same source text on both revisions: the landing put its outer monitor in addObject alone. getMinIdle() is capped by maxIdle, so each call asks for exactly one idle object.

Falsifier — With the leader positively held in its creation callback, B is seen blocked on a monitor of the leader instead of returning, or either pin ends with another creation count, idle count or FIFO readback than two, two and B then A. The observed string ends with the gate event that was seen. A leader that never reaches the callback, or a peer neither returned nor seen blocked, leaves the history unobserved.

Independent control — T1.14

- **parent** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[B,A]|gate=peer-returned"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=2|borrowed=[B,A]|gate=peer-returned"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.14

Serial preparePool() calls with minIdle=1 leave exactly one idle object on both revisions.

The same departure, minIdle=1. A's preparePool() returns before B's starts. Snapshot and drain FIFO.

The second call reads one idle object, which is all getMinIdle() asks for, and creates nothing.

Falsifier — Either revision creates a second object, ends with another idle count, loses A or throws.

Independent control — T1.3

- **parent** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=1|idle=1|borrowed=[A]"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Remaining defect · T1.15

While one caller's preload is inside its factory passivation callback, another caller's nonblocking borrowObject() returns a new object on the parent and waits for that callback on the fix.

Pool fixture unchanged (blockWhenExhausted=false, maxTotal=2). Actor A calls addObject() and is held in its own successful passivateObject callback, as in gatedAdds. Actor B then calls borrowObject() once and keeps its loan. Release A once B has returned, or once ThreadMXBean positively shows B BLOCKED with its top frame GenericObjectPool.create on a monitor that A owns and acquired in GenericObjectPool.addObject. After both calls return, record B's loan by reference, snapshot and drain FIFO.

The landed addObject holds the pool's creation-count monitor across create() and the passivation callback. borrowObject() on an empty pool calls create(), which enters the same monitor before it counts. The parent takes that monitor only inside create() and leaves it before any factory call. The class documents a precaution against holding a pool lock across factory callbacks. The positive monitor observation identifies the cause of this wait while capacity is available. The blockWhenExhausted setting governs waits for exhausted capacity.

Falsifier — With A positively held in its callback, B is seen blocked on the parent, or B returns on the fix before A is released, or either pin ends with another tuple than two creations, one idle object A, and B's loan the object B's own call created. The observed string ends with the gate event that was seen: gate=borrower-returned on the parent, gate=borrower-blocked on the fix. A borrower blocked on another monitor or in another frame than GenericObjectPool.create is not counted as blocked and leaves the history unobserved.

Independent control — T1.11

- **parent** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-returned"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "created=2|idle=1|borrowed=[A]|loan=B|gate=borrower-blocked"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.16

At maxIdle=0, every schedule returns normally with zero creations, no idle object and no loan to drain on either revision.

Change only maxIdle in the T1.12 schedule fixture to zero. Run the same two ungated addObject() calls. Both normal-return flags must be set before the readback.

The empty pool starts exactly at the zero idle limit. Neither call can acquire an idle place.

Falsifier — Any creation, idle reference, incomplete actor or exception, even if the final idle count is zero.

Independent control — T1.4

- **parent** · open · open. The exploration stopped short: 3000 runs made and a further order still asked for. [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.16/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `ZeroPlaceAdds` under sequential consistency: 7 run(s), 941 transitions, 2033 instructions of the original classes ends in an allowed observation (`created=0 idle=0 fifo=[]`). Predicted: established. Original archive SHA-256 `76c386250d1724e6366896e1ef0ef90c6c9205e3d1d0808e31af92ce1f08bb60`. [Exploration receipt](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.16/fix/receipt.json) [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.16/fix/receipt.json)

### Control · T1.17

Under the unlimited idle setting every landed schedule creates both objects and returns them FIFO. Every parent schedule has zero creations.

Change maxIdle to -1 with two ungated adds and maxTotal=2. Tag each exact reference by its ordinal in the factory’s creation record. Require two normal returns before any calls in observe().

A negative idle limit means unlimited. On the parent, the comparison with -1 rejects even an empty pool. On the landing the monitor serializes creation through insertion, so in FIFO order the first borrow is the first-created token and the second borrow the second-created token.

Falsifier — On the landing a missing, duplicated, created-during-drain or reversed reference, or a different count. On the parent any terminal other than zero creations, zero idle and an empty drain, even if it refutes the unlimited property.

Independent control — T1.5

- **parent** · schedule counterexample · matched. A schedule of 2 actor(s) of `UnlimitedAdds` under sequential consistency: 1000 run(s), 231791 transitions, 669474 instructions of the original classes ends in `created=0 idle=0 fifo=[]` (complete), outside the allowed observations. The explorer found it and ran it a second time on the original classes (128 transitions, run 0). Predicted: refuted. Original archive SHA-256 `02093d2a70c762286c0d90d02ef61c3f6a32f618b6676b1b19f5d70fe3bf6f3d`. [Exploration receipt](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.17/parent/receipt.json) [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.17/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `UnlimitedAdds` under sequential consistency: 7 run(s), 7073 transitions, 23334 instructions of the original classes ends in an allowed observation (`created=2 idle=2 fifo=[first,second]`). Predicted: established. Original archive SHA-256 `76c386250d1724e6366896e1ef0ef90c6c9205e3d1d0808e31af92ce1f08bb60`. [Exploration receipt](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.17/fix/receipt.json) [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/schedule-cover/T1.17/fix/receipt.json)

### Remaining defect · T1.18

Both revisions lose a usable slot when passivation throws during a preload. No caller obtained A, yet the pool counts it active.

Use the failure fixture in a fresh pool. Arm the one failure and call addObject(). Check the escaped throwable by reference against the marker, snapshot before borrowing, then try the two successive nonblocking borrows.

A failed preload issued no loan and yielded no idle object. At maxTotal=2 a healthy pool would still supply two loans. Both pinned add paths register A before passivation and lack cleanup for its failure. getNumActive() subtracts the idle size from the registered population.

Falsifier — The preload swallows or replaces the marker, the untouched snapshot differs from created=1, active=1, idle=0, destroyed=[], or the subsequent sequence differs from exact B followed by java.util.NoSuchElementException.

Independent control — T1.19

- **parent** · finite original JVM · matched. {"return": "add=marker|created=1|active=1|idle=0|destroyed=[]|borrow1=B|borrow2=NoSuchElementException"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "add=marker|created=1|active=1|idle=0|destroyed=[]|borrow1=B|borrow2=NoSuchElementException"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

### Control · T1.19

Both revisions release the occupied slot and destroy A exactly once when passivation of a returned loan throws.

Use a fresh failure fixture. Borrow A, arm the same single failure, and return A. Check the normal return, read the immediate snapshot, and obtain two new simultaneous loans B and C by reference without an intervening return.

The return path catches the passivation exception, destroys the failed token and restores capacity. With no waiters, minIdle=0 and no evictor, no replacement is due before the next borrow.

Falsifier — returnObject throws, A remains active or idle, the destruction log differs from [A], or the two next borrows fail to yield distinct B then C.

Independent control — T1.10

- **parent** · finite original JVM · matched. {"return": "return=normal|created=1|active=0|idle=0|destroyed=[A]|borrow1=B|borrow2=C"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)
- **fix** · finite original JVM · matched. {"return": "return=normal|created=1|active=0|idle=0|destroyed=[A]|borrow1=B|borrow2=C"} [Evidence](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/observations.json)

## Preservation and coverage

Registered controls include T1.3, T1.4, T1.5, T1.10, T1.11, T1.14, T1.16, T1.17, T1.19.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 126.6 minutes after submission.

[`20261208-180758-pr-commons-pool-452-review-2d727fd8` job specification](../../../../../../../jobs/2026/12/08/20261208-180758-pr-commons-pool-452-review-2d727fd8.json)

[Execution record and original classpath](runs/20261208-180758-pr-commons-pool-452-review-2d727fd8/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
