# Do concurrency proofs transfer to new Java projects?

**As the library stood, no: it established 0 of the 6 core properties. With one new shared feature, 3 of 6 so far,
two of them on cases that did not drive it.** Round 1 is sealed: in the six cases that ran, no route of the frozen
library explored a single state, and the bar set beforehand (4 of 6, one stretch property, one replayed parent
counterexample) is missed on all three counts. That score stands and nothing is added to it.

The repair chosen from round 1's first stops is a schedule explorer: it runs every order of a few calls on the JVM
itself, with no rule an instruction and no summary a JDK class. Round 2, also sealed, measured it as it landed on the
six cards that had reported. It decided Pulsar, Hadoop and Vert.x on both revisions: the merged archive covered, and
the parent's losing schedule found and run twice by the explorer. Vert.x drove the repair; Pulsar and Hadoop did
not, so **the repair transferred to 2 of 5 cases unchanged**. It covered only the merged side of Commons Pool, was
refused on JUnit at a method handle, and ran out of runs on Resilience4j.

Round 3 is declared and waits: RxJava's first assessment, and Commons Pool and JUnit again after five small fixes
that round 2's cases asked for. The table for all ten and the final recommendation follow it.
[Round 1's seal](rounds/in-the-loop-concurrency-transfer-10/1/results/8e477b14bb150b3ed90181a0ea592c0c496bb2ef917a1b3c5f80478c14f72125.md) ·
[Round 2's seal](rounds/in-the-loop-concurrency-transfer-10/2/results/b0d62ee5062f9aa23a40fd528f43ee1e368b573fefbf82efc298736ac2854ce4.md) ·
[Round 1's ranking and the repair](../../verification/experiments/concurrency-transfer-10/repair.md) ·
[Round 2, scored](../../verification/experiments/concurrency-transfer-10/round-2-score.md)

## Stopping point

| Step of the brief | Where it stands |
|---|---|
| Freeze the library, each case's question and the bar | **Done** before any proof ran. [Registration](../../verification/experiments/concurrency-transfer-10/registration.md) · [Cards](../../verification/experiments/concurrency-transfer-10/cards/) |
| Ten first attempts, sealed before any shared repair | **Done: 6 reported, 1 blocked, 3 held by policy.** [The table](#round-1-the-ten-first-attempts) |
| Rank the blockers and fund one repair | **Done.** The explorer, its independent checker and its negative controls. [Repair record](../../verification/experiments/concurrency-transfer-10/repair.md) |
| Rerun under a new assessor version, and show what transferred to a second case | **Done in round 2: 2 of the 5 cases that did not drive the repair.** [The table](#round-2-the-explorer-as-it-landed) |
| RxJava's assessment | **Declared in round 3.** Its own setup is ready, with the exact JDK its plan pins. |
| Cross-project table and recommendation | The tables of rounds 1 and 2 are below, with what they say so far. The table for all ten and the final recommendation follow round 3. **The brief's stopping point is not reached.** |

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

## The repair

The first stops of round 1 rank the same way from either side: no frozen route takes an unfamiliar entry (six of
six cases), and none knows a `java.util.concurrent` class (six of six, four as the named stop). Both come from
stepping instructions by rule. The repair executes them instead: the original classes run on the pinned JVM under
its debugger interface, one instruction of one actor at a time, and every order of the transitions that touch the
same field, array, monitor or park permit is run. An independent checker reads the run records and refuses an
exploration that skipped an order or let a shared access pass inside a step. A case supplies a scenario (the initial
state, one call an actor, what to observe) and the observations its property allows.
[Method and limits](../../lib/README.md#every-schedule-on-the-jvm)

## Round 2: the explorer as it landed

Six reassessments under the key `schedule-cover-1`, each of a sealed round 1 slot. A result counts when the merged
archive's exploration is complete with only registered observations, the independent check accepts it, and the
explorer itself finds the parent's schedule and runs it twice. *Runs* are executions of the scenario on the JVM, one
a schedule.

| Case | Merged archive | Original parent | Counted | First stop | Job time | Scenario | Cost |
|---|---|---|---|---|---|---|---|
| T1 Commons Pool #452 | cover, 7 runs | open at the 450 runs registered; only the allowed observation seen | no | run limit | 37 min | 127 lines | $43.72 |
| T2 Pulsar #25988 | cover, 22 runs | counterexample: 3,785 runs to the end, two futures and two jobs | **yes** | none (a second job: 3,000 runs registered, 3,785 needed) | 1h30m, 1h54m | 293 lines | $43.71 |
| T4 Hadoop #8518 | cover, 31 runs | counterexample: 85 runs, the shrunk cache and the short return | **yes** | none | 3m33s | 43 lines | $24.04 |
| T5 Vert.x #6112, the driver | cover, 10 runs, on each of its two bindings | counterexample: 28 runs, the stranded recycler | yes, apart | none | 3m23s | 109 lines | $26.18 |
| T6 JUnit #6261 | refused in its first run | refused in its first run | no | `jdk-summary`: `MethodHandle.linkToSpecial`, in a record's generated `equals` | 10 min, twice | 228 lines | $34.72 |
| X4 Resilience4j #2506 | open at the 600 runs registered; both allowed observations, nothing else | the API is not there | no | run limit | 58 min, twice | 248 lines | $45.46 |

Reviews and records: T1 [review](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/review.md) · [record](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/repaired-attempt.json) · T2 [review](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/review.md) · [record](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/repaired-attempt.json) · T4 [review](../../verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/assessments/schedule-cover-1/review.md) · [record](../../verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/assessments/schedule-cover-1/repaired-attempt.json) · T5 [review](../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/review.md) · [record](../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/repaired-attempt.json) · T6 [review](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/review.md) · [record](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/repaired-attempt.json) · X4 [review](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/review.md) · [record](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/repaired-attempt.json).
The round cost $217.82 over 66 turns of 18 executions. No case changed shared code or wrote a transition rule, a
JDK summary or a stand-in for its algorithm.

| Count | Frozen library (round 1) | With the explorer (round 2) |
|---|---|---|
| Core properties established on the merged bytecode, each with its parent control | **0 of 6** | **3 of 6** (Pulsar, Hadoop, Vert.x); RxJava not yet assessed |
| Of them, on cases that did not drive the repair | none | **2** (Pulsar, Hadoop), of 5 such cases in the round |
| Parent witnesses a tool produced and replayed | 0 (5 staged by hand) | 3 cases |
| Stretch properties established on original bytecode | 0 of 4 (1 attempted) | 0 of 4 (1 attempted; its control distinguishes the mutant) |
| Pulsar induction | open | open: a cover of one epoch removes neither bound |
| Vert.x Java memory-model qualification | open | open: the explorer runs under sequential consistency |

What stopped the three cases that were not decided, in order of the cases halted:
[the ranking, with its measurements](../../verification/experiments/concurrency-transfer-10/round-2-score.md#what-stopped-the-cases-ranked).

- **A search that did not end** (Commons Pool's parent, Resilience4j; a second job for Pulsar). Most runs repeat an
  order already made: Pulsar's 3,785 parent runs are 218 distinct partial orders, Hadoop's 85 are 13.
- **A native method behind a method handle** (JUnit): the effect was registered, and the handle's linker hid it.
- **A random draw inside the code under study** (Pulsar's public insert, a secondary claim).

## What the measurements say so far

Rounds 1 and 2 answer the brief's three questions this far. Round 3 completes the table, and the recommendation is
final after it.

- **Transferred unchanged:** only the ordinary public comparison on the original JVM. Its 152 observations of 83
  caller histories were all as predicted in round 1, and the five parent schedules staged by hand were all seen. None
  of the library's formal routes transferred: no route admitted an unfamiliar entry.
- **Needed a new library feature:** every formal result so far. Exhaustive coverage of the original merged bytecode
  and a parent counterexample found by a tool came only with the schedule explorer, on three of six core cards.
- **Still out of reach:** a property over unboundedly many calls (Pulsar's one owner an eviction epoch, for any
  number of epochs); safe publication under the Java memory model (Vert.x's plain link, Hadoop's unsynchronized
  read); a cover where two actors share a `java.util.concurrent` lock or a lock-free queue, because the search does
  not end in a job's time (Commons Pool's parent, Resilience4j's permit handoff); and a public insert into a skip
  list. Flink, Lucene and Ratis were never attempted.

## Round 3: what is asked next

Five tested patches that round 2's cases left under their `proposals/` are in the shared code, and the setup a
later assessment reuses is now the one a later job made ready
([what changed, each with its control](../../verification/experiments/concurrency-transfer-10/round-2-score.md#what-changed-in-the-shared-code-after-the-seal)).
Two probes on the changed explorer: Commons Pool's two-object schedule is found at the search's run 7 and repeated,
where round 2's search had not reached it in 450 runs; the driver's parent gives the same 28 runs and verdict.

| Member | Why it is asked | How its result is counted |
|---|---|---|
| RxJava #8405 (T3) | Never assessed: blocked at setup in round 1. | As transfer: it drove no change to the explorer. |
| Commons Pool #452 (T1) | Its parent's schedule was one request from the first run, out of the search's reach. | Apart, as *after a fix the case asked for*. |
| JUnit #6261 (T6) | Refused at a method handle whose target's effect was already registered. | Apart, the same. |

Resilience4j is not asked again: the fix it asked for does not end its search (800 runs with it did not, in the
case's own diagnostic). [Round 3's hint](../../verification/experiments/concurrency-transfer-10/round-3.md) ·
[Declaration](rounds/in-the-loop-concurrency-transfer-10/3/declaration.json)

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

- **For the watcher:** round 3 (three reassessments under the key `schedule-cover-2`, plan `298cc7e38f50`,
  [declaration](rounds/in-the-loop-concurrency-transfer-10/3/declaration.json)) waits for the word `await-round`
  once this turn has landed. One job is queued: the explorer's proof-tier test on the changed code.
- **After round 3:** the table for all ten cases and the final recommendation, which is the brief's stopping point.
- **Flink, Lucene and Ratis** have no attempt and, under the policy for a provider's filter stop, get none as they
  are. Unless the user names three other pull requests, the stretch tier is reported as one attempted of four.
- **Not built, and what the measurements point to next:** a search that leaves out runs equivalent to one already
  made, and unsafe accesses reported by field. Both are in
  [ARCHITECTURE.md](../../ARCHITECTURE.md#what-is-not-built-yet) with their numbers.
