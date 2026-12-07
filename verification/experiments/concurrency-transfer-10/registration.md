# Concurrency transfer (10): what was fixed before any proof ran

Written by the brief's own session on 2026-12-07, before round 1 was declared and before any case had a plan,
a job or a result. It fixes three things: the library the ten first attempts are measured against, how a result
is counted, and when a case stops. [Brief](../../../llm-dlc/loops/in-the-loop-concurrency-transfer-10-brief.md) ·
[Machine-readable baseline](frozen-baseline.json) · [Case cards](cards/) · [Earlier work on the ten projects](earlier-work.json)

## The frozen library

The baseline is the line at commit `4df18de2034a842f2e8ffde2e9b51dc1af3f67e1` (jj change `wntutpuklwtw`, committed
2026-12-07T21:01:22Z), the commit this brief's first domain turn began on. The concurrency library's brief closed
after its round 8; nothing of it is still a proposal. The **shared semantics** are the three folders and the six
publishers below. A first attempt uses them as they are.

| What | At the baseline | What it holds |
|---|---|---|
| `lib/src` | git tree `abefb995bbfbec6a4b15707520933c9c30b1b98c` | the strict native checker, with the reference-array handles |
| `lib/python` | git tree `c0a01ebddf47d1472672f6734085069141aff2fb` | schedule coverage, the one-slot permission relation, the refinement check |
| `examples/tools/targets` | git tree `99c074dc10cd8191927f416054158e45e12ff654` | the monitor route, frame executor, entry and callback bindings, field-order route |
| `llm-dlc/tools/project_frame_transfer.py`, `project_callback_entry.py`, `project_exchange_entry.py`, `project_permission_history.py`, `project_protocol.py`, `project_review.py` | each file's SHA-256, in [`frozen-baseline.json`](frozen-baseline.json) | the publishers that check a case's registration against its collected job |

A case's job is a frozen attempt when
`git diff --stat 4df18de2034a842f2e8ffde2e9b51dc1af3f67e1 JOB_COMMIT -- lib/src lib/python examples/tools/targets`
and the same over the six publisher files are both empty.

Setup and queue tooling (`jobs/`, the queue's own tools under `llm-dlc/tools/`) are not shared semantics, and two
changes of that kind reached the line between the baseline and round 1. Neither changes a proof.

- **Maven by the pin's wrapper** (VF-128, merged at `818fc53597`, not this brief's work). The first setup of Flink
  and Ratis was withheld: this machine's Maven 3.10.0 could not read either project. Both were set up again at the
  same pins on the Maven their wrappers name, under `verification/setups/vf128-wrapper-readiness`. The two withheld
  jobs stay on record as those cases' first setup attempts.
- **Which setup a case reuses** (`setup_request` in `llm-dlc/tools/project_pr.py`, this brief's commit). Ratis was
  asked for by two setups, and a case took the first by name, which held only the parent's released jars. A setup
  in which the asked task is itself ready is now taken first.

### What the frozen library can establish

Each row is a route with a qualifying receipt on the line. [Method reference](../../../lib/README.md#bounded-schedule-coverage) ·
[Gates and receipts](../../../llm-dlc/loops/in-the-loop-concurrency-proof-library-brief-results.md#which-claim-each-gate-covers)

| Route | Supported synchronization and memory | Bound of the conclusion | Coverage verifier |
|---|---|---|---|
| **Monitor histories** (`monitor_histories.py`, examples 342, 343) | One exact counter or synchronized-map receiver. Receiver monitors and the bound JDK wrapper mutex. Integer reads and writes, normal return. Sequential consistency (SC). | Two fixed workers, one call each, after successful platform-thread startup. | `lib/python/proof_coverage.py` rebuilds the reachable graph and checks every enabled action; `monitor_cover.py` replays each witness instruction. |
| **Schedule reduction** (`schedule_reduction.py`, example 344) | Identity-aware pruning over seats sharing a log. SC. | Two workers with two calls each; three workers with one call each. | The same domain check; the by-name rule is the refuted control. |
| **Reference-array cell** (`lib/src/bmc/reference_handles.rs`, example 650) | `MethodHandles.arrayElementVarHandle(Object[].class)`: strong CAS by identity, clearing exchange, volatile read, on Temurin 21.0.13+9. | One executing thread, unwind 32, array length up to 96. | The strict native receipt, with a JVM replay of each refutation. |
| **Compiled intervals** (`frame_transfer.py`, `exchange_entry.py`, `callback_entry.py`) | Two compiled frames: a private reference store, one strong reference-array CAS into an empty cell, a clearing exchange, six operand loads from public entry, a null guard and an interface bridge to a typed callback's first instruction. SC. | Two existing non-reentrant actors on one safely published receiver. | The publisher rederives enabled actors, endpoints and path counts; missing-edge and wrong-identity controls are rejected. |
| **Permission per installation** (`slot_permission.py`, `slot_refinement.py`, TLC through `project_protocol.py`) | One slot, two actors, two pool identities; a permission moves slot → local → spent. SC. | Arbitrary histories: the operation-count bound is removed for the abstract protocol, the compiled mailbox and repaired Jackson Q17 and Q18. | Every reachable concrete successor is checked against the model dump; an independent job recomposes the graph. |
| **Field order** (`field_order.py`, `memory_order.py`, example 651) | Two calls on one initialized receiver: two constant stores, a store then an integer read, or a volatile flag read guarding a plain payload read. Read sources and happens-before. | Two already-started actors, one call each. A Java conclusion needs the race check and the return bound. | A second traversal of the prefix cover and the read-source enumeration. |
| **Public comparison** (the Proof Workflow's ordinary caller) | Finite histories on the original JVM, both revisions. | The histories registered. | The independent JVM control of every other route. |

Execution limits: a probe is one run of at most 5 minutes and 4 GB, one at a time; anything longer is a job. The
strict attempt starts at unwind 32 and array bound 96.

### What stayed open in the library, and which cards it touches

| Open capability at the baseline | Cards |
|---|---|
| Thread construction: every full driver stops at `Thread.<init>()V`. Results start from already-running actors. | all ten |
| Exception unwinding, opposite-order locks, reentrant monitors and a runnable third actor have verifier controls only, no compiled fixture. | T1 (reentrant creation), T6, X3, X4 |
| Class monitors, static fields and array allocation are not in the monitor route's admitted operations. | T4 |
| A blocked actor: wait-for edges, `Thread.join`, a `FutureTask` waiter. The coverage checker distinguishes blocking from completion on its own small graphs only. | T6, X3 |
| No `java.util.concurrent` class has a qualified summary: `AtomicReference`, `AtomicInteger`, `AtomicReferenceArray`, `CompletableFuture`, `ConcurrentHashMap` and its iterators, `LongAdder`, `FutureTask`, `ReentrantReadWriteLock`, `Semaphore`, a scheduler. Only `Object[]` cells through a VarHandle are bound. | T2, T3, T5, T6, X1, X2, X3, X4 |
| The Java memory model for reference arrays, monitor, start and join ordering, and race freedom of an upstream caller. | T4 (plain static read), T5 (publication of `next`) |
| A paired parent witness for the induction: Jackson's parent side was never qualified. | T2 (induction row) |
| Field instructions on an upstream caller: the Reactor transfer reached none. | T3 |

**Allowed precedents.** The sealed Jackson assessments `pool-link-coverage-2` to `-8` and examples 342 to 344, 391,
402, 650 and 651 are methods to reuse, never evidence about these ten projects. Earlier numbered examples on the same
repositories (Commons Pool 414; RxJava 415, 440, 578, 581; JUnit 421, 427, 586, 587; Lucene 403; Resilience4j 582,
583) are inputs a case names when it reuses a fixture. The RxJava 4.x original is counted once.

## How a result is counted

Five kinds of evidence are kept apart on every row: a legal model witness; a replay on original Java; exhaustive SC
coverage of the original bytecode; qualified Java memory-model evidence; an inductive result.

- **A frozen core transfer** (T1 to T6, merged side, out of six) is counted when the frozen shared code, given only
  the case's own bindings, public inputs and an independent observer, establishes the card's primary property on the
  original bound merged bytecode by exhaustive SC coverage, and the card's distinguishing control works: it shows the
  wrong answer where the card says a wrong answer exists. A setup failure, a refusal, a partial proof and a finite JVM
  observation alone each stay in the denominator and count zero.
- **A parent witness** (out of six) is counted when the card's parent schedule was obtained and replayed on the
  original parent Java.
- **A stretch result** (X1 to X4, each by itself and as a count out of four) is counted when the card's primary
  property is established on original bytecode. X4's parent comparison is inapplicable for the new async API.
- **Two capabilities are reported apart** from those counts: the Pulsar induction (did the frozen per-link rule
  remove the history bound, the actor bound, or neither) and the Vert.x Java memory-model qualification.
- **A gap** is a new transition rule, a hand-written surrogate for the algorithm, or a JDK summary nobody qualified.
  It is recorded with the first operation it stands for (class, method, bytecode index) and never used to reach a
  verdict in round 1.

**The bar, set now:** at least 4 of 6 core transfers without new shared semantics, at least one stretch property
established on original bytecode, and one compiled-schedule counterexample replayed on an original parent. The
measured score stands if the bar is missed.

Each case reports states and transitions, its first stop, runtime, peak memory, agent cost where known, and the size
of its case-local adapter (files and lines). Repair cost is kept separate.

**How a first stop is named**, so that blockers can be ranked by the cases they stopped: `startup` (thread
construction), `jdk-summary` (an unqualified JDK class: name it and the method), `operation` (a bytecode or handle
the route does not admit), `lock` (reentrancy, a class monitor, a read-write lock, opposite order), `wait` (a blocked
actor, a join, a waiter), `exception` (unwinding), `actors` (more actors or calls than a route admits), `memory`
(Java memory model), `setup`, `harness`. One word and the exact operation.

## Round 1: ten first attempts, and when each stops

One position a pull request, pinned to the brief's two commits, under the line as it stands with the card as its
hint. All ten are worked by the brief-lived fork of the brief's session, two cases open at a time.

Flink and Ratis are in the round with the other eight: their second setup was ready before the round was declared,
and a first attempt that stopped at a build tool would have measured nothing about the library. Their cards name
the receipts and the first, withheld jobs.

- **Writes.** A case writes its own folder under `verification/projects/OWNER/REPO/N/PARENT-FIX/`, its jobs and
  their results, and nothing shared. A change it would want in shared code is a patch under its `proposals/`, with
  the operation it would admit and the control that would reject a wrong one.
- **Bindings a case may supply:** the class, method, field and array identities of its project; a public caller or a
  package-local adapter that calls the original method (the report says which boundary); the inputs; an independent
  observer on the original JVM.
- **A case stops** when every claim on its card has one of four dispositions: established with its control;
  refuted as the card predicts, with the replay; open at a named first stop with the receipt that shows it; blocked
  at setup with the original job. One diagnosis and one corrected attempt are allowed for a `harness` or `setup`
  stop. A stop of any other kind is recorded at its first occurrence and not worked around.
- **A second leg** (`$ITL_CASE_CONTINUE`) is for jobs that are still out or a registered claim that has no
  disposition yet. A case takes at most three legs; what is still open then is reported open.
- **The plan is registered before evidence.** Each card's question, actors, initial state, assumptions, memory model,
  observations and controls go into the case's plan as they stand. A boundary that has to change is a
  `project_plan.py revise` before the evidence for it is gathered.
- **Nothing is carried from one case to the next as semantics.** The fork may reuse its own harness code between
  cases by copying it into each case; a rule that one case needed is a gap of that case and of the next.

The round is sealed with ten dispositions. Only then is a shared repair chosen, landed once, and tried on a case
that did not drive it.
