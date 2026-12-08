# Concurrency transfer (10): what round 1 measured, and the one repair

Written by the brief's own session on 2026-12-08, after round 1 was sealed (seal `8e477b14bb15`) and before round 2
was declared. The first attempts stand as sealed; nothing here rewrites one.
[What was fixed before any proof ran](registration.md) · [Round 1's results](../../../llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/1/results/8e477b14bb150b3ed90181a0ea592c0c496bb2ef917a1b3c5f80478c14f72125.md) ·
[Results page](../../../llm-dlc/loops/in-the-loop-concurrency-transfer-10-brief-results.md)

## The measured score of the frozen library

| Count | Result | Bar |
|---|---|---|
| Core properties established on the merged bytecode by the frozen library | **0 of 6** | 4 of 6 |
| Parent witnesses the frozen library produced and replayed | **0 of 6** | one |
| Stretch properties established on original bytecode | **0 of 4** | one |
| Pulsar induction: which bound the frozen per-link rule removed | neither | reported apart |
| Vert.x Java memory-model qualification | open | reported apart |

The bar is missed on all three counts and the measured score stands. In the six cases that ran, no frozen route
explored a state: each refused the case's entry or the first instruction it was asked about. RxJava was blocked at
setup. Flink, Lucene and Ratis were never attempted: a provider's filter stopped the session that writes each case's
brief, and under the user's policy (VF-061) such a case is neither retried nor rerouted.

What did transfer unchanged is everything around the proof: setup by receipt with both pins built offline, the
original archives bound by digest, claims registered before evidence, and the Proof Workflow's ordinary caller. On
both original revisions of the six cases that ran it made 152 observations of 83 registered histories, every one as predicted. In
five core cases (all but RxJava) that included the card's parent schedule, staged by hand through the JDK's debugger
interface or a public callback and seen to give the wrong answer on the original parent. Those are finite JVM
observations of a schedule a person chose. They are counted apart from a witness the library produced, which is none.

## First stops, ranked by the independent cases each halted

| First stop | Cases | Where |
|---|---|---|
| `operation`: no frozen route takes the case's entry or steps its first instruction | 6 of 6 that ran | T1 and T4 name it (the monitor route admits a `()I` counter or a `(String,String)Z` map entry only). In T2, T5, T6 and X4 the compiled-interval route refuses instruction 0 of each entry; it stepped 3 of the 37 instructions of Pulsar's entry and 3 of the 151 on Resilience4j's three paths. |
| `jdk-summary`: a `java.util.concurrent` class nobody qualified | 4 named, 6 with those behind another stop | T2 `AtomicReference.get`, T5 `AtomicReferenceArray.get`, T6 `ConcurrentMap.get`, X4 `Semaphore.release` and `AtomicInteger.compareAndSet`; behind T1's stop `AtomicLong`, `LinkedBlockingDeque`, `ConcurrentHashMap`; in T3's source `AtomicInteger`, `AtomicLong`, `AtomicReference`. |
| `lock`: a class monitor, a re-entered monitor, a folded drain | 3 | T4 (class monitor at index 16), T1 (`makeObjectCountLock` re-entered through creation), X4 (`grantsInProgress`). |
| `wait`, `exception` | 2, 1 | T6 (the actor parked on its own `FutureTask`; the precondition's unwinding), T1 (a peer blocked on the new lock). |
| `memory`: the read-source route refuses the receiver | 2 | T4 (plain static read), T5 (publication of `next`). A separate capability, not counted in the core score. |
| `setup` | 1 | T3: the observation role needs Temurin 26.0.2.1+1 exactly, and the lock held it as a distribution only. |
| Not a stop of the library: a provider's filter at brief generation | 3 | X1, X2, X3. Held by policy. |

The first two rows are one fact seen from two sides. The frozen routes read a class's instructions and step them by
rules written for the examples they were built on, so an unfamiliar method stops them at its first instruction, and
would stop them again at each JDK class. Adding rules instruction by instruction, or a summary a JDK class, would
repair one case at a time, which is what a transfer study exists to tell apart from a method.

## Decisions on what the first attempts left open

- **Which instruction names a first stop.** Entry admission where no route admitted the entry (`operation`); else the
  first registered step the route refused. Both are in each row, and the ranking above uses both.
- **Whether a staged replay is the card's parent witness.** It is counted, and apart: five parent schedules were
  staged from the card and observed on the original parent, none was produced by the library. The bar's
  compiled-schedule counterexample is counted only when a tool of the library produces the schedule.
- **Whether an attempt is frozen when the line differs from the baseline in files it never loads.** Yes, with the
  difference on record. At five job sources the frozen check listed two files changed by other work on the line:
  `examples/tools/targets/test_workflow.py`, a test, and `lib/src/jbmc.rs`, how the JBMC wrapper reports an abnormal
  end. No route file, nothing under `lib/python` and no publisher differs, and every attempt stopped before any
  checker ran.
- **Whether Resilience4j owes the strict checker's own stop.** No: its plan had no numbered target, and the
  registration's routes are the ones a first attempt asks.
- **Flink, Lucene and Ratis** stay in the stretch denominator of four with no attempt. Replacing a position means
  another pull request, which is the user's choice of cohort and not this session's.

## The repair: run every schedule on the JVM itself

One shared feature, landed once: a **schedule explorer** that executes the original classes on the pinned JVM under
its debugger interface, one instruction of one actor at a time, and runs every order of the transitions that touch
the same field, array, monitor or park permit. Nothing is modelled and no JDK class is summarized, so the first two
stops of the ranking are met by one mechanism. [Method, limits and commands](../../../lib/README.md#every-schedule-on-the-jvm) ·
[Explorer](../../../examples/tools/targets/schedule_explorer.py) · [Independent check](../../../lib/python/schedule_cover.py) ·
[How a case registers and publishes it](../../../llm-dlc/project-proof.md#schedules-on-the-jvm)

It is the smallest feature that is sound for these cards, and everything outside it is refused at a named
instruction: `Object.wait`, a thread start or join, a sleep, an interrupt, a timed park unless the claim registers
that timed waits never expire, and any native method with no registered effect. It establishes a property for one
initial state and its registered actors under sequential consistency. It is not an induction and says nothing
under the Java memory model, so the Pulsar induction row and the Vert.x memory-model row stay as they are.

**Negative controls**, in the feature's own tests and its proof-tier job (`20261208-172437-schedule-explorer-every-schedule-of-five-a3cc5589342d`):

- a controller told not to stop at field stores reports one count for a racy counter; the independent check refuses
  its records, since a store ran inside a transition;
- run records with one order taken out are refused, since a race is left with no run that takes it the other way;
- the search is compared with every interleaving of 300 generated programs of reads, writes and monitors in the
  default tests, and reaches the same terminal observations in each.

**The driver.** Vert.x #6112 (T5) drove the implementation: it names the commonest stop, its parent has a crisp
counterexample, and its fix needs a plain field of a shared node beside an atomic array. A probe on the setup's
original archives (digests `9928b26cdfc9` for the fix and `7ed38a615b67` for the parent, Temurin 21.0.13+9) gave:

| Side | Runs | Transitions | Instructions | Terminal observations | Time |
|---|---|---|---|---|---|
| fix `064ee057242b` | 10 | 2,543 | 7,052 | `acquired=B chain=[A]`, `acquired=A chain=[B]` | 8 s |
| parent `bbcaea295091` | 28 | 6,956 | 19,289 | the same two, and `acquired=B chain=[]` | 20 s |

On the parent the explorer found the card's schedule by itself and ran it twice: the release publishes B at
`releasePooled` index 61, the acquire reads B's unset link at `acquirePooled` index 40 and takes B, and the release
stores the link at index 70. A probe is not a case result. T5's reassessment measures it in a job, bound to its
receipt. [The probe's scenario](driver/PoolLink.java) · [What round 2 asks of each case](round-2.md)

## How round 2 is counted

Round 2 is under **assessor version 2**: the line with this commit's explorer, checker and review row. Each case is
a reassessment that names its sealed first attempt and knows of the repair, so each is labelled assisted.

- **A repaired core transfer** is counted when the explorer's exploration of the card's primary property on the
  original merged archive is complete, every terminal observation is one the case registered as allowed before the
  job, the independent check accepts the records, and the card's distinguishing control works: on the original
  parent the explorer itself finds a schedule that ends outside the allowed observations and runs it twice. It is
  reported as *with a new shared feature*, never added to the frozen score of 0.
- **Transfer of the repair** is the count of such results among the cases that did not drive it: T1, T2, T4, T6 and
  X4 in round 2, and T3 when its setup is ready. T5, the driver, is reported apart. If only T5 succeeds, the
  repair's reuse is unmeasured and is said so.
- **A refusal is a result.** A case whose exploration ends at a refused instruction reports that first stop by its
  word and instruction, and is not worked around: no summary of a JDK class, no stand-in for the algorithm, no
  change to shared code. What the case would change is a patch under its `proposals/`.
- **A parent witness** in round 2 is one the explorer produced. For JUnit the parent's property is a blocked
  terminal: the actor parked on a task its own frame is running, reported by the explorer with no timeout.
- **Reported apart, as in round 1:** the Pulsar induction, the Vert.x memory-model row, each case's runs,
  transitions, instructions, runtime, peak memory, cost and the size of its scenario and adapter.

RxJava (T3) is not in round 2. Its exact JDK is being prepared as a setup of its own
(`verification/setups/transfer-10-rxjava-jdk26`), and it is declared as a reassessment of its blocked slot when that
setup is ready.
