# Do concurrency proofs transfer to new Java projects?

**Not as the library stood: it established 0 of the 6 core properties.** Round 1 is sealed. In the six cases that
ran, no route of the frozen library explored a single state: each refused the case's entry or the first instruction
it was asked about. RxJava was blocked at setup, and Flink, Lucene and Ratis were never attempted. The measured
score stands, and the bar set beforehand (4 of 6, one stretch property, one replayed parent counterexample) is
missed on all three counts.

What the round did show is which repair would transfer. One shared feature is now built from it: an explorer that
runs every schedule of a few calls on the JVM itself, with no rule an instruction and no summary a JDK class. On the
case that drove it, Vert.x, a probe establishes the property on the original fix and finds the parent's losing
schedule by itself. Round 2 measures whether that carries to the five cases that did not drive it.
[Seal `8e477b14bb15`](rounds/in-the-loop-concurrency-transfer-10/1/results/8e477b14bb150b3ed90181a0ea592c0c496bb2ef917a1b3c5f80478c14f72125.md) ·
[Ranking, decisions and the repair](../../verification/experiments/concurrency-transfer-10/repair.md)

## Stopping point

| Step of the brief | Where it stands |
|---|---|
| Freeze the library, each case's question and the bar | **Done** before any proof ran. [Registration](../../verification/experiments/concurrency-transfer-10/registration.md) · [Cards](../../verification/experiments/concurrency-transfer-10/cards/) |
| Ten first attempts, sealed before any shared repair | **Done: 6 reported, 1 blocked, 3 held by policy.** The table below. |
| Rank the blockers and fund one repair | **Done.** The explorer is on the line with its negative controls; its proof-tier job is queued. [Repair record](../../verification/experiments/concurrency-transfer-10/repair.md) |
| Rerun under a new assessor version, and show what transferred to a second case | **Declared as round 2; not run.** Six reassessments: the driver and five cases that did not drive the repair. |
| RxJava's first attempt | **Waits for its setup.** A setup of its own with the exact JDK is queued; it is declared when that is ready. |
| Cross-project table and recommendation | The first-attempt table is below. The repaired table and the recommendation follow round 2. |

## Round 1: the ten first attempts

Every number is from the case's sealed row and job. *States* is what the frozen library explored. *Case-local code* is the case's adapter to the frozen routes plus its own JVM callers. *Observed* is the
ordinary caller on both original revisions, which is a control and never the transfer. *Parent schedule* says
whether the card's schedule was staged by hand and seen to give the wrong answer on the original parent.

| Case | Frozen route asked | First stop | States | Observed as predicted | Parent schedule | Job: time, peak | Case-local code | Cost |
|---|---|---|---|---|---|---|---|---|
| T1 Commons Pool #452 | monitor histories | `operation`: entry admission, `addObject()V` is no `()I` counter entry | 0 | 28 of 28 | staged, two idle objects | 310 s, 0.9 GB | 262 + 644 lines | $46.73 |
| T2 Pulsar #25988 | compiled intervals | `jdk-summary`: `AtomicReference.get` at index 27 of `triggerEvictionWhenNeeded` | 0 | 16 of 16 | staged, two jobs and two futures | 227 s, 3.9 GB | 305 + 775 lines | $40.26 |
| T3 RxJava #8405 | none | `setup`: the observation role needs Temurin 26.0.2.1+1 exactly, 25.0.5+8 was handed over | none | none | none | none | none | $8.21 |
| T4 Hadoop #8518 | monitor histories | `operation`: entry admission, `getEmptyChunk(I)[B`; then `getstatic` at index 0 and the class monitor at 16 | 0 | 22 of 22 | staged, the cache shrinks and a caller gets a short array | 119 s, 2.2 GB | 325 + 637 lines | $30.07 |
| T5 Vert.x #6112 | compiled intervals | `jdk-summary`: `AtomicReferenceArray.get` at index 22 of `releasePooled` | 0 | 40 of 40 | staged, A stranded | 70 s, 1.1 GB | 359 + 911 lines | $28.42 |
| T6 JUnit #6261 | compiled intervals | `jdk-summary`: `ConcurrentMap.get` at index 5 of `getStoredValue` | 0 | 26 of 26 | observed: the actor parked on its own task | 367 s, 6.5 GB | 362 + 983 lines | $39.96 |
| X1 Flink #29386 | none | held by policy: the provider's filter stopped the brief's generation | none | none | none | none | none | $1.49 |
| X2 Lucene #15590 | none | held by policy, the same | none | none | none | none | none | $3.05 |
| X3 Ratis #1617 | none | held by policy, the same | none | none | none | none | none | $1.62 |
| X4 Resilience4j #2506 | compiled intervals | `jdk-summary`: `Semaphore.release` at index 4 of `releasePermission`, `AtomicInteger.compareAndSet` at 6 of `cancel` | 0 | 20 of 20 | inapplicable: the entry is new | 88 s, 1.6 GB | 376 + 1,000 lines | $30.82 |

Reviews and rows: T1 [review](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/review.md) · [row](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/first-attempt.json) · T2 [review](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/review.md) · [row](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/first-attempt.json) · T4 [review](../../verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/review.md) · [row](../../verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/first-attempt.json) · T5 [review](../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.md) · [row](../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/first-attempt.json) · T6 [review](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/review.md) · [row](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/first-attempt.json) · X4 [review](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/review.md) · [row](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/first-attempt.json).
The round cost $230.65 over 98 turns of 23 executions.

| Count | Result | Bar |
|---|---|---|
| Core properties established on the merged bytecode by the frozen library | **0 of 6** | 4 of 6 |
| Parent witnesses the library produced and replayed | **0 of 6** (5 staged by hand from the card and seen on the original parent) | one |
| Stretch properties established on original bytecode | **0 of 4** (1 attempted, 3 held by policy) | one |
| Pulsar induction | open at the installation of an epoch; neither the history bound nor the actor bound removed | apart |
| Vert.x Java memory-model qualification | open: the read-source route refuses the receiver | apart |

Each review also found things the pull request did not ask about, registered as defects before they were observed:
for example a `put` in JUnit that stores its value and then throws, and a Resilience4j permit left idle beside a
queued request when a listener throws. They are in the reviews' first lines and the list of review candidates, and
are not part of this study's score.

## The repair, and what round 2 asks

The first stops rank the same way from either side: no frozen route takes an unfamiliar entry (six of six cases),
and none knows a `java.util.concurrent` class (six of six, four as the named stop). Both come from stepping
instructions by rule. The repair executes them instead: the original classes run on the pinned JVM under its
debugger interface, one instruction of one actor at a time, and every order of the transitions that touch the same
field, array, monitor or park permit is run. An independent checker reads the run records and refuses an exploration
that skipped an order or let a shared access pass inside a step. [Method and limits](../../lib/README.md#every-schedule-on-the-jvm)

| Driver probe: Vert.x #6112 on its original archives | Runs | Transitions | Result |
|---|---|---|---|
| fix `064ee057242b` | 10 | 2,543 | both allowed observations and no other: conservation holds on every schedule |
| parent `bbcaea295091` | 28 | 6,956 | `acquired=B chain=[]` found and run twice: A is neither returned nor reachable |

Round 2 is six reassessments under the line with the explorer: T5, which drove it, and T1, T2, T4, T6 and X4, which
did not. A result there is reported as *with a new shared feature* and is never added to the frozen 0. A case whose
exploration meets something the explorer refuses reports that instruction as its first stop. The Pulsar induction
and the Vert.x memory-model row are outside what the explorer can show and stay open.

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

- **For the watcher:** round 2 (six reassessments under the key `schedule-cover-1`, plan `2753b9b33ab6`,
  [declaration](rounds/in-the-loop-concurrency-transfer-10/2/declaration.json) · [its hint](../../verification/experiments/concurrency-transfer-10/round-2.md))
  waits for the word `await-round` once this turn has landed. One batch is queued: `transfer-10-rxjava-jdk26`, the
  task of RxJava's second setup, whose resolution job the queue's keeper admits. The explorer's proof-tier test
  (`20261208-172437-schedule-explorer-every-schedule-of-five-a3cc5589342d`) passed in 49 s: every schedule of the five
  fixtures on the JVM, and the blinded control refused.
- **RxJava (T3):** its second setup (`verification/setups/transfer-10-rxjava-jdk26`) has its input lock, with
  Temurin 26.0.2.1+1 pinned as itself, and its one task queued. When the receipt is ready, `setup.py record` writes
  the setup record and T3 is declared as a reassessment of its blocked slot. The first setup's lock is left as it
  is, since the other cases' handoffs pin it.
- **Flink, Lucene and Ratis** have no attempt and, under the policy for a provider's filter stop, get none as they
  are. Whether the study replaces them with three other pull requests, or reports the stretch tier as one attempted
  of four, is the user's decision.
- **After round 2:** the repaired cross-project table, and the recommendation: which capability transferred
  unchanged, which needed the new feature, and which caller-visible property is still out of reach.
