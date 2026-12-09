# Round 3: RxJava's first assessment, and two cases on the explorer as round 2 left it

Round 2 measured the schedule explorer as it first landed: it decided Pulsar, Hadoop and Vert.x on both revisions,
covered only the merged side of Commons Pool, was refused on JUnit and ran out of runs on Resilience4j
([round 2, scored](round-2-score.md)). Five patches that round's cases left under their `proposals/` are now in the
shared code, with one change to which setup a later assessment reuses. Round 3 asks three cases, under the
assessment key `schedule-cover-2`:

- **RxJava (T3)** has never been assessed: its first attempt was blocked at setup. It drove no change to the
  explorer, so it is the round's measure of transfer.
- **Commons Pool (T1)** and **JUnit (T6)** each asked for a change that is now in. Each is asked again what the
  explorer establishes on its card, and a result there is reported as *after a fix the case asked for*.

Your case is a **reassessment** that names its earlier slot, and it is labelled assisted. The card and the
[registration](registration.md) still define the property, its domain, its controls and what counts.
[Round 2's hint](round-2.md) still says how a scenario is written, registered, run in one job and published; this
page says only what differs.

## What changed in the shared code

- **Each request is run when a run asks for it**, shallowest first. A schedule one request away from a run already
  made is reached within the next few runs, however much lies under a deeper request. A complete search makes the
  same runs as before.
- **The first schedule of each observation is run a second time whether or not the search ended.** A schedule
  outside the allowed observations therefore refutes a claim from a search that stopped at its run limit too, and the
  review says `schedule counterexample` with the limit it stopped at. Without the explorer's own second run the row
  is open. A job step needs no replay of its own any more.
- **A native method that a method handle's linker calls** has the effect registered for that method (a record's
  generated `equals`). A linker call to a method with no registered effect is still refused.
- **A hidden class's own field** (what a lambda captured) is reported with its object.
- **A plan may hold its `priorWork` as a record**: the review page prints it.
- **A submission reuses the setup whose task a later job made ready** where two setups hold the pair. RxJava's
  assessment therefore gets `verification/setups/transfer-10-rxjava-jdk26`.

[Method and limits](../../../lib/README.md#every-schedule-on-the-jvm) ·
[Registering and publishing](../../../llm-dlc/project-proof.md#schedules-on-the-jvm)

## What stays as it is

- Sealed folders are read, never written: round 1's and round 2's reviews, their `first-attempt.json` and
  `repaired-attempt.json`. Your work is in the new assessment's own folder.
- The shared code is frozen for the round. A defect or a missing piece is a result (the controller's own word, or
  `harness`) and a patch under your case's `proposals/`, never an edit.
- The five kinds of evidence stay apart: a legal model witness, a replay on original Java, exhaustive SC coverage of
  original bytecode, Java memory-model evidence, an inductive result.
- A case reuses its own earlier files (a scenario, a caller, a job step) as byte-for-byte copies under the new
  assessment's `public/`, and says so with their digests. No case takes another case's scenario code.

## Stopping conditions

- **A refusal is the result.** Report the first stop by the controller's class word, the instruction and the run.
- **A run limit is registered before the job**, with room, and a search that reaches it gives an open row or, where
  a schedule outside the allowed observations was reached and run twice, a counterexample that names the limit.
  Don't raise a limit to finish a control whose search is known not to end (below, by case).
- **A verdict that differs from the prediction is reported as it came.**
- **One diagnosis and one corrected attempt** for a `harness` or `setup` stop of your own step, the plan or the
  publisher. Rehearse the step in a scratch copy and give its rows to `project_schedule_cover.qualify` before the
  first job, and rehearse the publisher on the execution your step writes: both second jobs of round 2 came from
  skipping one of these.
- **Three jobs at most, and no shared write.**

## Notes by case

### RxJava #8405 (T3)

- **Setup.** Use receipt `9eac4bba0977` of `verification/setups/transfer-10-rxjava-jdk26`
  ([record](../../setups/transfer-10-rxjava-jdk26/setup-record.md)), which holds Temurin 26.0.2.1+1 as the exact
  JDK the plan pins for the observer and the checker. The card's *Prepared* paragraph names the batch's receipt
  `4e5175f25385`, whose lock could not hand that JDK over: that is what blocked the first attempt. The module's
  runtime scope is empty, so the class path is the built jar (`python3 jobs/classpath.py write 9eac4bba0977 --module .`).
- **One assessment, one job, two parts.** This case has no round 1 review, so it owes what round 1 asked as well.
  1. *Round 1's part.* The public comparison: the card's caller histories on each pin, one JVM a history and side,
     with the upstream race test as the public oracle on the fix. Then the frozen library's attempt as the
     [registration](registration.md) describes it: ask each frozen route for the entry once, record the first stop
     with its instruction, and go no further. Run the registration's frozen check at the job's commit and keep its
     output: it now lists the explorer's own files and the review publisher's new row, which no frozen route
     loads, and anything else it lists is said. Write `first-attempt.json`. These rows are labelled *frozen routes,
     asked after round 1's seal*: they give the first unsupported operation the brief asks every row to name, and
     the case's sealed first attempt stays what it was, blocked at setup.
  2. *The schedule cover.* The card's primary property as a claim: an arbiter with outstanding demand of one, a
     recording incoming subscription, one actor calling `cancel()` and one `setSubscription(s)`; `fix: established`,
     `parent: refuted`. `observe()` reads the recording subscription (its cancel count, the demand it was sent) and
     names the incoming and the outgoing subscription apart. The two controls of the card (no cancellation;
     `cancelOnReplace` varied alone) are claims of their own. Write `repaired-attempt.json`.
- **What to expect, and what is not known.** Both calls are short and lock-free (the arbiter is its own
  `AtomicInteger`), so the searches should end; register limits with room all the same. The explorer has not run on
  JDK 26 before: the names of the JDK's own method-handle and variable-handle classes may differ there, and a first
  stop for that reason is a result with its instruction, not something to work around. Warm a throwaway arbiter and
  subscription in `setup()`, including the plugin hooks the calls read.
- **This is the transfer measurement.** Change nothing in shared code and take no scenario code from another case.

### Commons Pool #452 (T1)

- Same claims and scenarios as round 2 (T1.12, T1.16, T1.17), copied unchanged, and the same caller histories.
- **T1.12 on the parent** is the question: with each request run on arrival, the explorer's own search should reach
  `created=2 idle=2` within the first twenty runs (three of run 0's sixteen requests end there) and run that
  schedule a second time itself. Register a limit of a few hundred runs. The row is then a schedule counterexample
  from a search that stopped at its limit, and the record says at which run the schedule was found. The search of
  the parent will not end: both actors take the idle deque's `ReentrantLock`.
- **T1.17 on the parent** (the unlimited control): the same, now with the explorer's own second run.
- **T1.16 on the parent** (the zero-place control) is predicted established and its search does not end either:
  register a small limit and report the open row. It decides nothing about the primary property.
- The step's first-level diagnostic and its own replays are no longer needed. Say in the record what each row would
  have been under round 2's explorer, from round 2's own numbers, and run nothing twice to show it.

### JUnit #6261 (T6)

- Same claims and scenarios as round 2 (T6.8, T6.15), copied unchanged, and the same caller histories.
- **T6.8** is the question: on the fix the creator's own request is rejected before it waits, and on the parent
  the explorer should report a blocked terminal, the actor parked on the task its own frame is running, found and
  repeated by the explorer with no timeout. The case's diagnostic with the proposed controller saw one run a side.
- **T6.15** (a second requester receives the value) may not end: register a limit of a few hundred runs and report
  what it gave. A record accessor read through the unsafe names no field, and `FutureTask.awaitDone` spins while the
  task completes.
- No diagnostic with another controller: the linker's effect is in the shared one.

## What is counted

[How round 3 is counted](round-2-score.md#how-round-3-is-counted). In short: RxJava counts as a transfer when the
merged side is covered and the explorer finds and repeats the parent's schedule, with nothing changed for it;
Commons Pool and JUnit are reported in a column of their own; the frozen score of round 1 stays 0 of 6 and nothing
is added to it.
