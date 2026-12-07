# Do concurrency proofs transfer to new Java projects?

**No case has a result yet.** Round 1 is declared: ten first attempts, one for each pull request of the
[brief](in-the-loop-concurrency-transfer-10-brief.md), each measured against the concurrency library as it stood
when this campaign began. This page says what was fixed before any proof ran, what is prepared for each case, and
what it took to get all ten to a real first attempt. The scores are filled in when the round is sealed.

## Stopping point

| Step of the brief | Where it stands |
|---|---|
| Freeze the library the cases are compared against | **Done.** The line at `4df18de2034a`, with its routes, limits and open capabilities. [Registration](../../verification/experiments/concurrency-transfer-10/registration.md) |
| Freeze each case's question, actors, initial state, assumptions, memory model, observations and control | **Done**, as one card a case, written before any plan or job. [Cards](../../verification/experiments/concurrency-transfer-10/cards/) |
| Set the bar before results | **Done.** At least 4 of 6 core transfers without new shared semantics, at least one stretch property on original bytecode, one compiled-schedule counterexample replayed on an original parent. |
| Ten first attempts, sealed before any shared repair | **Declared as round 1; not run.** [Declaration](rounds/in-the-loop-concurrency-transfer-10/1/declaration.json) |
| One shared repair, tried on a second case | Not started. It is chosen from round 1's first stops. |
| Cross-project table and recommendation | Not started. |

## What the first attempts are measured against

The concurrency library's brief closed after its round 8, so nothing of it is a proposal any more. Its shared
semantics are three folders, frozen by their git trees, and six publishers, frozen by their digests. It has seven routes with a qualifying receipt each: monitor
histories for two workers with one call each; an identity-aware schedule reduction; single reference-array cell
operations through a VarHandle; compiled two-frame intervals; one permission per installation over arbitrary
histories; a field-order route for a volatile flag guarding a plain payload; and the ordinary public comparison on
the original JVM. All but the field-order route conclude under sequential consistency.

What the library left open decides most of what this study can show. No `java.util.concurrent` class has a qualified
summary, which touches eight of the ten cases. A blocked actor, a join and a waiter exist only in the coverage
checker's own small graphs (T6, X3). Reentrant monitors, exception unwinding and a third runnable actor have no
compiled fixture (T1, T6, X3, X4). The monitor route does not admit a class monitor, a static field or an array
allocation (T4). Every full driver stops at thread construction, so each result starts from actors that already
run. [The table, with the cards each row touches](../../verification/experiments/concurrency-transfer-10/registration.md#what-stayed-open-in-the-library-and-which-cards-it-touches)

In round 1 a case may supply its project's bindings, public inputs and an independent observer. A new transition
rule, a hand-written stand-in for the algorithm or an unqualified JDK summary is recorded as a gap, with the first
operation it stands for, and is not used to reach a verdict.

## The ten cases

| Case | Property on the merged side | Control that would show a wrong answer | Prepared |
|---|---|---|---|
| [T1 Commons Pool #452](../../verification/experiments/concurrency-transfer-10/cards/t1-commons-pool-452.md) | Two concurrent `addObject()` calls with `maxIdle=1` leave one idle object | The parent's schedule that leaves two | Both pins built, 213 landed tests run |
| [T2 Pulsar #25988](../../verification/experiments/concurrency-transfer-10/cards/t2-pulsar-25988.md) | Two triggers that see an empty marker queue one job and return the same future | The parent's losing write that admits a second owner | Both pins built; the change added no test |
| [T3 RxJava #8405](../../verification/experiments/concurrency-transfer-10/cards/t3-rxjava-8405.md) | A fast-path `setSubscription` after a drained `cancel()` still cancels the incoming subscription | The parent's window between the check and the acquisition | Both pins built on Temurin 26; the race test ran on the fix |
| [T4 Hadoop #8518](../../verification/experiments/concurrency-transfer-10/cards/t4-hadoop-8518.md) | Each `getEmptyChunk` caller gets an array long enough and the cache keeps the larger capacity (SC) | The parent's history in which the cache shrinks | Both pins built, 15 landed tests run |
| [T5 Vert.x #6112](../../verification/experiments/concurrency-transfer-10/cards/t5-vertx-6112.md) | A release raced against an acquire conserves both recyclers | The parent's schedule that strands the lower node | Both pins built, on reconstructed snapshot inputs |
| [T6 JUnit #6261](../../verification/experiments/concurrency-transfer-10/cards/t6-junit-6261.md) | A creator that asks for its own key is refused before it waits | The parent's wait on its own unfinished task | Both pins built, 154 landed tests run |
| [X1 Flink #29386](../../verification/experiments/concurrency-transfer-10/cards/x1-flink-29386.md) | `getRunningFetcher()` raced against the last removal never throws | The parent's `NoSuchElementException` | Both pins built on the Maven its wrapper names, 21 landed tests run (second setup; the first was withheld) |
| [X2 Lucene #15590](../../verification/experiments/concurrency-transfer-10/cards/x2-lucene-15590.md) | After two joined `addNode` calls the byte count is exact | The parent's lost increment | Both pins built; the change added no test |
| [X3 Ratis #1617](../../verification/experiments/concurrency-transfer-10/cards/x3-ratis-1617.md) | `close()` cannot reach the lock-and-join cycle | The parent's cycle | Both pins built on the Maven its wrapper names; the change added no test (second setup; the first was withheld) |
| [X4 Resilience4j #2506](../../verification/experiments/concurrency-transfer-10/cards/x4-resilience4j-2506.md) | A waiter has one terminal decision and permits are conserved | A merged-side mutant that loses a permit | Both pins built, 189 landed tests run |

Two rows are reported apart from the counts, so that a good bounded score cannot hide them: whether the frozen
per-link induction carries over to Pulsar's eviction epochs, and whether Vert.x's publication of `next` is
qualified under the Java memory model.

## What was built before round 1

Two changes reached the line between the frozen baseline and the round. Neither is shared proof semantics, and
the frozen check over the three folders and six publishers is still empty.

- **Flink and Ratis build at their pins.** Their first setup jobs were withheld: this machine's Maven 3.10.0 could
  not read either project, and both trees' wrappers name Maven 3.9.16. The setup tooling now takes the Maven a
  revision's wrapper names (VF-128, merged at `818fc53597`; not this brief's work). Both cases were set up again at
  the same pins: Flink ran 21 landed tests offline with none failing, and Ratis built both sides. The two withheld
  jobs stay on the cards as the cases' first setup attempts. [Second setup record](../../verification/setups/vf128-wrapper-readiness/setup-record.md) ·
  [First](../../verification/setups/concurrency-transfer-10/setup-record.md)
- **A case takes the setup that built it** (this brief's change, `setup_request` in `llm-dlc/tools/project_pr.py`).
  Ratis had been asked for by two setups. A case reused the first by name, which held only the parent's released
  jars beside the withheld build, so X3 would have started on a setup with nothing built. A setup in which the asked
  task is itself ready is now taken first; one with only a fallback ready is still reused when no other asked for the
  pair. A unit test covers the three orders, and on the real records Ratis and Flink take the second setup and the
  other eight keep the first.

An earlier turn of this brief also began a Maven-wrapper change of its own. It duplicated VF-128, was never
committed, and is not on the line.

## What waits

- **One decision to check before the round is released.** Flink and Ratis are in round 1 with the other eight. The
  watcher's record of the earlier stop (D001) left open whether the two return to this brief once their setup
  worked. They are included because their setup was ready before the round was declared, the brief counts ten first
  attempts, and a first attempt made in a later round would no longer be against the frozen library once a repair
  has landed. To keep them out, hold the entries of the
  positions `x1-flink` and `x3-ratis` before `await-round`; the other eight do not depend on them.
- **For the watcher:** round 1 waits for the word `await-round` once this turn has landed.
- **For the round:** ten dispositions. A case that stops at an unsupported operation names it exactly; that list is
  what the repair is chosen from.
