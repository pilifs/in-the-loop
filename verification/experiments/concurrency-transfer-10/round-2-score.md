# Round 2, scored: what the schedule explorer established on six cards

Round 2 asked what one shared repair, the schedule explorer exactly as it landed after round 1, establishes on the
six cards that had reported. It is sealed (`b0d62ee5062f`): six reassessments under the key `schedule-cover-1`, all
reported. This page scores them by the rule written before the round ([How round 2 is counted](repair.md#how-round-2-is-counted)),
ranks what stopped them, and says what changed in the shared code afterwards and what round 3 asks.
[Round 2's results](../../../llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/2/results/b0d62ee5062f9aa23a40fd528f43ee1e368b573fefbf82efc298736ac2854ce4.md) ·
[Round 1's score and the repair](repair.md) · [Registration](registration.md)

## The score

A repaired transfer needs all of: a complete exploration of the primary property on the original merged archive,
only registered observations, the independent check, and the parent's schedule found and run twice by the explorer
itself.

| Case | Merged side | Parent side | Counted | First stop |
|---|---|---|---|---|
| T1 Commons Pool | cover: 7 runs, two allowed observations | open: 450 runs, the registered limit, and only the allowed observation seen | no | run limit on the parent |
| T2 Pulsar | cover: 22 runs | counterexample: the search ended after 3,785 runs with four observations, two of them two futures and two jobs | **yes** | none on the primary claim |
| T4 Hadoop | cover: 31 runs | counterexample: 85 runs, the shrunk cache and the short return | **yes** | none |
| T5 Vert.x, the driver | cover: 10 runs on each binding | counterexample: 28 runs, the stranded recycler | yes, reported apart | none |
| T6 JUnit | open: refused in its first run | open: refused in its first run | no | a native method with no registered effect |
| X4 Resilience4j | open: 600 runs, the registered limit, both allowed observations and nothing else | the API does not exist there | no | run limit |

- **Core, with the new shared feature: 3 of 6** (Pulsar, Hadoop, Vert.x). RxJava had no attempt: its first one was
  blocked at setup and it was not in round 2. This is never added to round 1's 0 of 6.
- **Transfer of the repair: 2 of the 5 cases that did not drive it** (Pulsar and Hadoop, of Commons Pool, Pulsar,
  Hadoop, JUnit and Resilience4j). Neither needed a change to shared code or a summary of a JDK class.
- **Parent witnesses found and run twice by the explorer: 3 cases** (Pulsar, Hadoop, Vert.x). Round 1 had none from
  a tool.
- **Stretch: 0 of 4.** Resilience4j's control did work: the same explorer, scenario and allowed observations reach
  the lost permit on the fix's source recompiled without one statement, at run 144.
- **Reported apart, both still open:** the Pulsar induction (no route carries an invariant across eviction epochs)
  and the Vert.x memory-model row (the explorer runs under sequential consistency).
- **Commons Pool's unlimited control** (T1.17) is a schedule counterexample on the parent in its review, from a
  search that stopped at 1,000 runs. The explorer had not run that schedule a second time, since it then replayed
  complete searches only: the job's step did. The row's words overstate that, and the case said so with a patch.

Cost of the round: $217.82 over 66 turns of 18 executions. Per case, with the per-case brief's generation and
setup: Commons Pool $43.72 (two legs, one job of 37 minutes), Pulsar $43.71 (three legs, jobs of 1h30m and 1h54m),
Hadoop $24.04 (one leg, a job of 3m33s), Vert.x $26.18 (one leg, 3m23s), JUnit $34.72 (one leg, two jobs of 10
minutes), Resilience4j $45.46 (one leg, two jobs of 58 minutes). A scenario is 40 to 300 lines; no case wrote a
transition rule, a JDK summary or a stand-in for its algorithm.

## What stopped the cases, ranked

By the independent cases each first stop halted on a registered claim.

1. **The search did not end within the registered runs: 2 cases** (Commons Pool's parent, Resilience4j), and it
   cost Pulsar a second job (its parent needed 3,785 runs and 3,000 were registered). Three causes, each measured
   on the round's own records:
   - *Runs that differ only in the order of independent transitions.* Counting each run's partial order under the
     checker's own dependence relation: Pulsar's 3,785 parent runs are 218 distinct orders, Hadoop's 85 are 13,
     Commons Pool's 450 are 77, Resilience4j's 600 are 139. The search asks for the other order of every race and
     has no means of leaving out a run that is equivalent to one already made.
   - *Accesses the controller reported without their object.* A lambda's class is hidden, and the controller's
     lookup by name missed it, so each read of a captured value was taken to conflict with every unsafe store of
     the other actor: 82 of the 85 dependent pairs of one Resilience4j order. An unsafe access names its object and
     not its field, which costs the same way where two actors share a `ReentrantLock` or a lock-free queue.
   - *The order of the search.* Commons Pool's two-object schedule is one request away from the first run (three
     of its sixteen requests end there). The search went under the deepest request first and was still there at
     its limit.
2. **A native method with no registered effect: 1 case** (JUnit). The store's key is a record, and a record's
   generated `equals` reaches `Class.isInstance` through a method handle's linker
   (`MethodHandle.linkToSpecial`, called at `DirectMethodHandle$Holder.invokeSpecial:11`). The effect of
   `Class.isInstance` was registered; the linker hid it.
3. **A scenario that is not deterministic under a schedule: 1 secondary claim** (Pulsar's public insert, T2.13).
   `ConcurrentSkipListMap.doPut` draws its index levels from a per-thread random seed, so two runs of one schedule
   execute different instructions and the explorer stops.
4. **A thread that is no actor**, met by Pulsar and Resilience4j and shaped away in both scenarios (Pulsar ends
   its schedulers in `setup()`; Resilience4j's timeout tasks queue on a scheduler that starts no thread).
5. **No route at all:** induction over unboundedly many epochs (Pulsar), the Java memory model (Vert.x, and
   Hadoop's plain read).

## What changed in the shared code after the seal

The round's cases left five tested patches under their `proposals/`. All five are taken, as they were written, and
one rule of intake changes for RxJava. This is **assessor version 3**.

| Change | From | What it does | Its control |
|---|---|---|---|
| Each request is run when a run asks for it | Commons Pool `0c8b7c12d102` | An observation one request from a run already made is reached before everything under a deeper request. A complete search makes the same runs. | A unit test holds the order of the runs, and the complete search to the same set of schedules. |
| A second run also after a search that stopped short | Commons Pool `60d0625fd3b1` | A schedule outside the allowed observations is run twice whether or not the search ended, and the checker refutes from an incomplete search only by such a schedule. | The same records without the second run give an open row. |
| The effect of a native method behind a method handle | JUnit `6145e5bbbf53` | The controller reads the member from the handle in the linker's frame and applies the effect registered for that method. Nothing new is registered. | A linker call whose member has no registered effect is still refused, by the checker too. |
| A hidden class's field with its object | Resilience4j `0baea7981eae` | A lambda's captured field is watched like any other field. | A fixture in which the other actor's compare-and-set must ask for no other order. |
| A plan's prior work as a record | JUnit `7b004a76a29d` | The review page prints it field by field, where it used to stop. | A unit test of both forms. |
| The setup a later assessment reuses | this session | Among setups that have the asked task ready, the one a later job made ready, then the first by name. | A unit test; a fallback is not preferred for being newer. |

Two probes on version 3, on the setups' cached archives, neither of them evidence for a row:

| Probe | Result |
|---|---|
| Commons Pool's parent, T1.12's scenario, a limit of 22 runs | The explorer's own search reaches `created=2 idle=2 fifo=[B,A]` at its run 7 and runs that schedule a second time; the checker says refuted, from a search that stopped at its limit. Round 2's search had not reached it in 450 runs. |
| Vert.x's parent, the driver's scenario | The same as in round 2: 28 runs, 6,984 transitions, three observations in 12, 4 and 12 runs, complete, refuted. |

What is not taken up, and why: a search that leaves out equivalent runs (sleep sets or an optimal reduction) is
the change the measurements above point to, and it needs the checker to accept a run that was cut short, which is
a piece of work of its own and no patch. The hidden-class change alone does not end Resilience4j's search (800
runs with it did not, in the case's own diagnostic), so that case is not asked again.

## How round 3 is counted

Round 3 has three members under the key `schedule-cover-2`, all on assessor version 3.

- **RxJava (T3)** drove none of the changes, of version 2 or of version 3. It is the one new measure of transfer:
  a repaired transfer by the rule above, counted with Pulsar and Hadoop among the cases that did not drive the
  repair. Its first attempt stays what it was, blocked at setup, in round 1's denominator.
- **Commons Pool (T1) and JUnit (T6)** each drove a change of version 3. A repaired result there is reported as
  *after a fix the case asked for*, in a column of its own, and is no transfer.
- A counterexample from a search that stopped at its registered limit counts as the parent's schedule found by the
  explorer when the explorer's own search reached it and ran it twice. The merged side still needs a complete
  search.
- Pulsar, Hadoop, Vert.x and Resilience4j keep their round 2 results. The changes alter no verdict of a complete
  search: it makes the same runs in another order (held by a unit test, and by the driver's probe above), and the
  fixtures' proof-tier test runs again on version 3 as a job.
