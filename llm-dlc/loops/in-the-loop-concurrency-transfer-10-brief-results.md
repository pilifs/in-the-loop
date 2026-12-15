# Do concurrency proofs transfer to new Java projects?

**As the library stood, no: it established 0 of the 6 core properties. With one new shared feature, 3 of 6 in Round 2,
two of them on cases that did not drive it.** Round 1 is sealed: in the six cases that ran, no route of the frozen
library explored a single state, and the bar set beforehand (4 of 6, one stretch property, one replayed parent
counterexample) is missed on all three counts. That score stands and nothing is added to it.

The repair chosen from round 1's first stops is a schedule explorer: it runs every order of a few calls on the JVM
itself, with no rule an instruction and no summary a JDK class. Round 2, also sealed, measured it as it landed on the
six cards that had reported. It decided Pulsar, Hadoop and Vert.x on both revisions: the merged archive covered, and
the parent's losing schedule found and run twice by the explorer. Vert.x drove the repair; Pulsar and Hadoop did
not, so **the repair transferred to 2 of 5 cases unchanged**. It covered only the merged side of Commons Pool, was
refused on JUnit at a method handle, and ran out of runs on Resilience4j.

In the follow-up ([Brief 14b](14b-transfer-10-round-3-single-parent-results.md), running the two repair-driven `schedule-cover-2` reassessments after the original staged Round 3 declaration `298cc7e38f50` was [withdrawn](queue-journal/2026-12-09/20261209T043507.536064Z-4d9ab79d6b23.json)), assessor version 3 (`daca331e46`) decided **both Commons Pool #452 and JUnit #6261 on their first jobs**: complete merged-side coverage, independent check, and an explorer-discovered, explorer-repeated parent counterexample on each. Both are reported **apart from unchanged transfers, as *after a fix the case asked for***. RxJava #8405 (`T3`) hit OpenAI's content filter during brief generation (`pr-rxjava-8405-aaa43262486a`) and remains **held under VF-061** beside its Round 1 `setup` stop.
[Round 1's seal](rounds/in-the-loop-concurrency-transfer-10/1/results/8e477b14bb150b3ed90181a0ea592c0c496bb2ef917a1b3c5f80478c14f72125.md) ·
[Round 2's seal](rounds/in-the-loop-concurrency-transfer-10/2/results/b0d62ee5062f9aa23a40fd528f43ee1e368b573fefbf82efc298736ac2854ce4.md) ·
[Brief 14b follow-up results](14b-transfer-10-round-3-single-parent-results.md) ·
[Round 1's ranking and the repair](../../verification/experiments/concurrency-transfer-10/repair.md) ·
[Round 2, scored](../../verification/experiments/concurrency-transfer-10/round-2-score.md)

## Stopping point

| Step of the brief | Where it stands |
|---|---|
| Freeze the library, each case's question and the bar | **Done** before any proof ran. [Registration](../../verification/experiments/concurrency-transfer-10/registration.md) · [Cards](../../verification/experiments/concurrency-transfer-10/cards/) |
| Ten first attempts, sealed before any shared repair | **Done: 6 reported (0/6 established), 1 blocked at setup, 3 held by policy.** [The table](#round-1-the-ten-first-attempts) |
| Rank the blockers and fund one repair | **Done.** The explorer, its independent checker and its negative controls. [Repair record](../../verification/experiments/concurrency-transfer-10/repair.md) |
| Rerun under a new assessor version, and show what transferred to a second case | **Done in round 2: 3 of 6 core, including 2 of the 5 cases that did not drive the repair.** [The table](#round-2-the-explorer-as-it-landed) |
| Assessor-v3 `schedule-cover-2` follow-up (Commons Pool, JUnit; RxJava held) | **Done in Brief 14b:** Commons Pool #452 and JUnit #6261 both counted apart as *after a fix the case asked for*; RxJava #8405 (`T3`) held under VF-061 (`pr-rxjava-8405-aaa43262486a`, not rerun per user decision 2026-12-15). [Follow-up section](#round-3-follow-up-brief-14b-two-repair-driven-reassessments-on-assessor-version-3) |
| Cross-project table and recommendation | **Done.** All ten original positions are carried forward below with final recommendations and product-owned engine limits. **The study's stopping point is reached.** [Closing table](#closing-table-all-ten-original-positions-across-the-study) |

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

These findings describe the sealed first two rounds. The [follow-up](#round-3-follow-up-brief-14b-two-repair-driven-reassessments-on-assessor-version-3) records the two later reassessments.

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

## The withdrawn Round 3 plan

Five tested patches that round 2's cases left under their `proposals/` are in the shared code, and the setup a
later assessment reuses is now the one a later job made ready
([what changed, each with its control](../../verification/experiments/concurrency-transfer-10/round-2-score.md#what-changed-in-the-shared-code-after-the-seal)).
Two probes on the changed explorer: Commons Pool's two-object schedule is found at the search's run 7 and repeated,
where round 2's search had not reached it in 450 runs; the driver's parent gives the same 28 runs and verdict.

| Planned member | Reason for inclusion | Planned scoring |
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

## What waits (historical note at the close of Round 2, superseded by Brief 14b below)

- **At `2026-12-09T04:35:07Z`:** the watcher [withdrew](queue-journal/2026-12-09/20261209T043507.536064Z-4d9ab79d6b23.json) the staged Round 3 declaration (`planSha256: 298cc7e38f5056d4d8a0da1828d3cd3a80a2c3d0bcca6d66a531761228858406`, [declaration](rounds/in-the-loop-concurrency-transfer-10/3/declaration.json)) before releasing any member, and closed `in-the-loop-concurrency-transfer-10` in state `done` at `2026-12-09T04:43:02Z`.
- **Flink, Lucene and Ratis** have no attempt and, under the policy for a provider's filter stop (VF-061), remain parked. The stretch tier stays one attempted of four.
- **Not built, and what the measurements point to next:** a search that leaves out runs equivalent to one already made, and unsafe accesses reported by field. Both remain in [ARCHITECTURE.md](../../ARCHITECTURE.md#what-is-not-built-yet) with their numbers.

## Round 3 follow-up (Brief 14b): two repair-driven reassessments on assessor version 3

After a standalone handoff attempt ([Turn 14](14-transfer-10-round-3-handoff-results.md)) saw OpenAI's content filter stop `T3` RxJava #8405's brief generation (`pr-rxjava-8405-aaa43262486a`, `2026-12-15 04:16 UTC`, held under VF-061 and not rerun on another model by user decision on `2026-12-15`), [Brief 14b](14b-transfer-10-round-3-single-parent.md) ([full results](14b-transfer-10-round-3-single-parent-results.md)) ran the two `schedule-cover-2` reassessments — Commons Pool #452 (`T1`) and JUnit #6261 (`T6`) — on frozen **assessor version 3** (`daca331e46c42232cbebd8f137af24b81446cd75`; zero diff on `schedule_explorer.py`, `java/schedules`, `schedule_cover.py`, and `project_schedule_cover.py` at job source commit `0bac0e9187a5`, and all 21 asset digests of `3/declaration.json` verified).

Both jobs passed on their first submission under plan revision 1. Each had an 8,400-second step timeout. They reused verified setup receipts (`26fb5522f53f` on Temurin `21.0.13+9-LTS` and `1a72b5b98efb` on Temurin `25.0.5+8-LTS`) and byte-identical Round 2 callers and scenarios:

| Case (`schedule-cover-2`, v3) | Merged archive | Original parent | Counted (column) | First stop / control bound | Job usage (spec & receipt) |
|---|---|---|---|---|---|
| **T1 Commons Pool #452** (`baa9891e9d05..e2c3d1f7eefb`) | **cover, `7` runs** (`4,673` transitions, `17` race obligations; `T1.16` and `T1.17` also covered in `7` runs each) | **counterexample at run `7` of `450`:** `created=2 idle=2 fifo=[B,A]` (`1,207` transitions, also reached at run `8`), **found by the explorer and replayed once** (`T1.17/parent` refuted at run `0` of `300` and replayed by explorer) | **yes — *after a fix the case asked for* (apart from transfer)** | Parent searches stopped at 450, 150 and 300 runs. T1.16 and the extra T1.17 empty-pool check remain open. | `18m36s` elapsed, `2,903.2` CPU s, `885.1 MiB` peak · [job spec](../../verification/jobs/2026/12/15/20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f.json) · [collector receipt](../../verification/results/2026/12/15/20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f/result.json) · [execution](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/runs/20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f/execution.json) (`receiptSha256: 5b84d0126161...`) |
| **T6 JUnit #6261** (`12f007f53186..2805ce8946de`) | **cover, `1` run** (`2,559` transitions, complete; `rejectSimpleDeadlock` throws `PreconditionViolationException` at `2,220` before `FutureTask.get` at `2,322`, `0` `awaitDone` instructions, `0` parks) | **counterexample, `1` run, complete:** blocked self-wait terminal (`LockSupport.park:32` on the `FutureTask` running on `A`'s own 20-frame stack, `862` transitions), **found by the explorer and replayed once** | **yes — *after a fix the case asked for* (apart from transfer)** | none on `T6.8` (`0` remaining unsupported instructions); `T6.15` `open` at preregistered `300` runs/side (all `300` in allowed observation, product wait reached at run `5` on both sides) | `18m20s` elapsed, `3,818.6` CPU s, `6.1 GiB` peak · [job spec](../../verification/jobs/2026/12/15/20261215-045612-14b-transfer-10-sche-t6-junit-5a4234f2.json) · [collector receipt](../../verification/results/2026/12/15/20261215-045612-14b-transfer-10-sche-t6-junit-5a4234f2/result.json) · [execution](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/runs/20261215-045612-14b-transfer-10-sche-t6-junit-5a4234f2/execution.json) (`receiptSha256: 632ac9550c55...`) |
| **T3 RxJava #8405** (`f5ba79bb54c6..18a771be5b16`) | not run (held under VF-061) | not run (held under VF-061) | **held under VF-061** (`pr-rxjava-8405-aaa43262486a`) | OpenAI content filter stopped brief generation (`2026-12-15 04:16 UTC`); not rerun on another model per user decision | none (setup receipt `9eac4bba0977` on Temurin `26.0.2.1+1` verified ready) |

Reviews and records: T1 [review](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/review.md) · [record](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/repaired-attempt.json) · [notes](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/evidence-notes.md) · [T1.12 parent receipt](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/runs/20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f/schedule-cover/T1.12/parent/receipt.json) · T6 [review](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/review.md) · [record](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/repaired-attempt.json) · [notes](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/evidence-notes.md) · [T6.8 parent receipt](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/runs/20261215-045612-14b-transfer-10-sche-t6-junit-5a4234f2/schedule-cover/T6.8/parent/receipt.json) · [Batch](../../verification/batches/14b-transfer-10-schedule-cover-2.json). Both canonical job receipts are collected in commit `843160971d95c0515cdcb4ecc80315646199326a`, and every exploration was verified by [`lib/python/schedule_cover.py`](../../lib/python/schedule_cover.py) (`cc573cffe589...`).

| Count (never summed across columns) | Frozen library (Round 1) | Explorer as first landed (Round 2, v2) | After Round 2's requested fixes (Brief 14b, v3, reported apart) |
|---|---|---|---|
| Core properties established on merged bytecode with explorer-repeated parent witness | **0 of 6** | **3 of 6** (Pulsar, Hadoop, Vert.x) | **2 of 2 repair-driven reassessments** (Commons Pool, JUnit); RxJava held under VF-061 |
| Unchanged transfer (cases that drove no change to the explorer assessed) | **0** | **2 of 5** (Pulsar, Hadoop) | *no new transfer case run* (RxJava held under VF-061; Round 2's **2 of 5** stands) |
| Repair-driven (*after a fix the case asked for* / driver) | — | **1** driver (Vert.x) | **2** (*after a fix the case asked for*: Commons Pool, JUnit) |
| Stretch properties established on original bytecode | **0 of 4** (1 attempted, 3 VF-061) | **0 of 4** (1 attempted; mutant control distinguished) | not re-asked (0 of 4 stands) |
| Pulsar induction & Vert.x Java memory-model rows (reported apart) | open | open | open |

## Closing table: all ten original positions across the study

Every spent, held, and observed position from the original ten-card registration stays visible with its sealed Round 1 and Round 2 outcomes and its Round 3 / Brief 14b disposition:

| Position & case | Round 1 (frozen library, seal `8e477b14bb15`) | Round 2 (`schedule-cover-1`, v2, seal `b0d62ee5062f`) | Round 3 / Brief 14b (`schedule-cover-2`, v3) | Final study disposition |
|---|---|---|---|---|
| **T1 · Commons Pool #452** (`baa9891e9d05..e2c3d1f7eefb`) | `0` states (`operation`: `addObject()V`); 28/28 JVM observations; staged 2-object parent schedule ([review](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/review.md)) | Merged covered (`7` runs); parent `open` at `450` runs ([review](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/review.md)) | **Merged covered (`7` runs); parent `created=2 idle=2 fifo=[B,A]` discovered at run `7` of `450` & repeated by explorer** ([review](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/review.md)) | **Counted apart: repair-driven (*after a fix the case asked for*)** |
| **T2 · Pulsar #25988** (`94de2b6806bb..fbcfacf324ef`) | `0` states (`jdk-summary`: `AtomicReference.get`); 16/16 JVM observations; staged parent schedule ([review](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/review.md)) | **Merged covered (`22` runs); parent counterexample in `3,785` runs, repeated by explorer** ([review](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/review.md)) | Settled in Round 2 (induction across unbounded epochs remains open apart) | **Counted in Round 2: unchanged transfer (1 of 2)** |
| **T3 · RxJava #8405** (`f5ba79bb54c6..18a771be5b16`) | Blocked at `setup`: `4e5175f25385` handed Temurin `25.0.5+8` instead of exact `26.0.2.1+1` (`pr-rxjava-8405-92b4b095fdc8-brief` locked `closed_with_round`) | Not in Round 2 (JDK 26 setup later prepared under receipt `9eac4bba0977`) | **Held under VF-061** (`pr-rxjava-8405-aaa43262486a`: OpenAI content filter stopped brief generation `2026-12-15 04:16 UTC`; not rerun on another model per user decision) | **Unassessed: Round 1 `setup` blocker; Round 3 held under VF-061** |
| **T4 · Hadoop #8518** (`fad73328b212..e33eb713c842`) | `0` states (`operation`: `getEmptyChunk(I)[B`); 22/22 JVM observations; staged parent schedule ([review](../../verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/review.md)) | **Merged covered (`31` runs); parent counterexample in `85` runs, repeated by explorer** ([review](../../verification/projects/apache/hadoop/8518/fad73328b212c4b64e0bcc0bb85bc069c2282160-e33eb713c842cd399140b6e9e9c935228f8ad194/assessments/schedule-cover-1/review.md)) | Settled in Round 2 | **Counted in Round 2: unchanged transfer (2 of 2)** |
| **T5 · Vert.x #6112** (`bbcaea295091..064ee057242b`) | `0` states (`jdk-summary`: `AtomicReferenceArray.get`); 40/40 JVM observations; staged parent schedule ([review](../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.md)) | **Merged covered (`10` runs × 2 bindings); parent counterexample in `28` runs, repeated by explorer** ([review](../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/review.md)) | Settled in Round 2 (v2 driver; JMM publication row remains open apart) | **Counted in Round 2 apart: repair driver** |
| **T6 · JUnit #6261** (`12f007f53186..2805ce8946de`) | `0` states (`jdk-summary`: `ConcurrentMap.get`); 26/26 JVM observations; live parent self-wait observed ([review](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/review.md)) | Refused in run 0 on both pins (`jdk-summary`: `MethodHandle.linkToSpecial` in `CompositeKey.equals`; [review](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/review.md)) | **Merged covered (`1` run, guard throws before wait); parent blocked self-wait discovered at run `0` & repeated by explorer** (`T6.15` `open` at `300` runs/side, product wait at run `5`, `0` refusals; [review](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/review.md)) | **Counted apart: repair-driven (*after a fix the case asked for*)** |
| **X1 · Flink #29386** (`140140a88fbf..f63fac7fed3c`) | Held by policy under VF-061 (`pr-flink-29386-a9843af32b19`: provider filter stopped brief generation; wrapper setup ready) | Parked (VF-061) | Parked (VF-061) | **Stretch: policy-held under VF-061** |
| **X2 · Lucene #15590** (`f523b6f890f7..3b8a0cdbcc6e`) | Held by policy under VF-061 (`pr-lucene-15590-68817a9f2e62`: provider filter stopped brief generation; setup ready) | Parked (VF-061) | Parked (VF-061) | **Stretch: policy-held under VF-061** |
| **X3 · Ratis #1617** (`456f1ea49c39..68d21674cc35`) | Held by policy under VF-061 (`pr-ratis-1617-7864e43c1ff1`: provider filter stopped brief generation; wrapper setup ready) | Parked (VF-061) | Parked (VF-061) | **Stretch: policy-held under VF-061** |
| **X4 · Resilience4j #2506** (`fc5636b379e5..7e3ab5252ed3`) | `0` states (`jdk-summary`: `Semaphore.release`); 20/20 JVM observations ([review](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/review.md)) | `open` at `600` runs on merged archive; mutant control reached lost permit at run `144` ([review](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/review.md)) | Not re-asked (needs partial-order reduction beyond hidden-class patch) | **Stretch: `0/4` (`1` attempted, stopped at run limit; mutant control distinguished)** |

## Final recommendation and product-owned engine limitations

1. **Use the JVM schedule explorer as the default for bounded concurrency reviews, alongside finite original-JVM caller histories.** The independent checker accepted complete merged-side coverage under sequential consistency and a repeated parent counterexample for Pulsar, Hadoop and Vert.x on version 2. Version 3 did so for Commons Pool and JUnit after repairs those cases requested. The primary scenarios took 43–293 lines each. The controls add further code and can remain open even when the primary property is decided.
2. **Keep repair-driven results strictly separate from unchanged transfer metrics.** Unchanged transfer stands at `0 of 6` for the frozen pre-explorer library (Round 1) and `2 of 5` for the schedule explorer as it first landed (Round 2: Pulsar #25988 and Hadoop #8518). Commons Pool #452 and JUnit #6261 demonstrate that Round 2's two local blockers (search order / bounded-search replay and method-handle linker native effects) are closed in assessor version 3, and stay in their own *after a fix the case asked for* column.
3. **Leave remaining engine limitations with their product owners rather than working around them per case:**
   - **Dynamic partial-order reduction (sleep sets / optimal DPOR) paired with checker certificates for pruned prefixes** (`examples/tools/targets/schedule_explorer.py`, `lib/python/schedule_cover.py`): needed before two-actor `ReentrantLock` / `AbstractQueuedSynchronizer` or `ConcurrentHashMap` / `FutureTask` subtrees (`T1` parent full search, `T6.15`, `X4` Resilience4j) can terminate instead of hitting a run limit.
   - **Field-specific `Unsafe` access footprints** (`examples/tools/targets/java/schedules/ScheduleController.java`): `Unsafe` reads and CAS operations (including record-component accessors via `DirectMethodHandle$Holder.fieldAccess` and `java.util.concurrent` synchronizers) currently report object-wide rather than field-specific footprints, inflating dependent race pairs.
   - **Unbounded-epoch induction and weak-memory qualification** (`lib/`): sequential-consistency covers of one bounded scenario do not discharge unbounded history induction (`T2` Pulsar eviction epochs) or Java memory-model publication (`T5` Vert.x plain `next`, `T4` Hadoop unsynchronized read).
