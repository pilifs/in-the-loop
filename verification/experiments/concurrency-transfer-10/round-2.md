# Round 2: the same cards, on the schedule explorer

Round 1 measured the library frozen at `4df18de2034a`: 0 of 6 core properties, no state explored, every route
stopped at entry admission or the first instruction asked ([score, ranking and repair](repair.md)). One shared
repair has landed since: the **schedule explorer**, which runs the original classes on the JVM and explores every
order of their dependent transitions ([method and limits](../../../lib/README.md#every-schedule-on-the-jvm) ·
[registering and publishing](../../../llm-dlc/project-proof.md#schedules-on-the-jvm)). Round 2 asks one thing of each
case: **what does that repair, exactly as landed, establish on your card's property?** Vert.x (T5) drove the repair.
The other five did not, and they are the measure of whether it transfers.

Your case is a **reassessment** of its sealed round 1 slot, under the assessment key `schedule-cover-1`, and it is
labelled assisted: you know the repair and round 1's result. The card and the [registration](registration.md) still
define the property, its domain, its controls and what counts.

## What stays as it is

- Round 1's folder, review and `first-attempt.json` are sealed. Read them; write nothing there. Your work is in the
  assessment's own folder.
- The shared code is frozen for the round: the controller, the explorer, the checker and the review row. A defect or
  a missing piece you find there is a result (first stop `harness`, or the controller's own word) and a patch under
  your case's `proposals/`, never an edit.
- The five kinds of evidence stay apart. A schedule cover is exhaustive SC coverage of original bytecode for one
  initial state. It is no induction and no Java memory-model evidence: Pulsar's induction row and Vert.x's
  memory-model row stay as round 1 left them unless you have another argument for them.

## What to do

1. **Write the scenario**, a Java class of the case: `setup()` builds the card's initial state on the original
   classes, `actor0()` … are the card's actors, one call each, and `observe()` returns the card's observation as a
   short string. [`driver/PoolLink.java`](driver/PoolLink.java) is the one the repair was built against, and the
   [fixtures](../../../examples/tools/targets/java/schedules/fixtures) show a blocked terminal, a monitor and an atomic.
   - `setup()` runs each actor's path once on a throwaway object first, so that class initialization, call-site
     linkage and the JDK's first-use work are over before the actors start. Where the state under study is static and
     a warm-up would change it, leave the warm-up out: what then runs whole between the actors is listed in the
     receipt (`ranWhole`), and you say so.
   - Whatever starts a thread happens in `setup()` or not at all: the controller refuses a thread that is no actor.
     The card's recording executor, or its logical clock, is the scenario's own class.
   - `observe()` takes no lock an actor may hold at a blocked terminal, and names identities (`A`, `B`, `same`),
     never an address or a hash.
2. **Register before the job** (a plan revision of kind `check`): `schedule-cover.json` with one entry a claim, the
   scenario's digest, the observations the property allows and each side's prediction, pinned by
   `route.scheduleCover`. The card's primary property is `fix: established`, `parent: refuted`. A control that is a
   schedule question (reversed requests, an empty initial stack, a second waiter) is a claim of its own with its own
   scenario class. Keep round 1's claim ids for the same properties, so that the two rounds' tables line up.
3. **One job.** Its step runs the public comparison on the rebuilt archives as in round 1 (your round 1 caller,
   unchanged, is enough: the review holds the explored archives to the ones the comparison ran), then calls
   `targets.schedule_explorer.explore_case` once a claim and side under the run folder, with that side's archives
   marked `original` and the JDK the plan's observation role pins, and adds one `schedule-cover` row a claim and side.
4. **Publish and record.** The review states each row as a schedule cover, a schedule counterexample or an open row
   with its first stop. For a counterexample, put the schedule in the review's notes
   (`python3 examples/tools/targets/schedule_explorer.py witness DIR --terminal OBSERVATION --only PACKAGE`). Write
   `repaired-attempt.json` in the assessment's folder with the fields of your `first-attempt.json` that still apply,
   and for each claim and side: verdict against prediction, runs, transitions, instructions, terminal observations,
   what ran whole, clock reads, the first stop if any (the controller's class word, the instruction, the run), the
   job's time and peak memory, the lines of the scenario and of the job step, your legs and cost.

## Stopping conditions

- **A refusal is the result.** When the controller refuses an instruction (a wait, a thread start, a timed park, a
  native method with no registered effect, a thread that is no actor), report that first stop for the claim and side
  and stop there. Don't replace a class under study or a JDK class, don't add a summary, don't reorder the card's
  domain to avoid it. Shaping the scenario as the card itself allows (its recording executor, its gated timeout
  runnable run as an actor) is the scenario, not a workaround; say what you shaped.
- **An exploration that runs out of its budget** (20,000 runs, or the job's time) is an open row with the runs done.
  A smaller domain is another claim, registered before its own job.
- **A verdict that differs from the prediction** is reported as it came, with its witness. Don't re-register to fit.
- A `harness` or `setup` failure gets one diagnosis and one corrected attempt. A case gets three jobs at most.
- No shared write. No case-to-case reuse of scenario code beyond what this page names.

## Notes by case

They say where the explorer's limits meet each card, not how the case comes out.

- **T5 Vert.x (the driver).** The parent probed `PoolLink` on both archives ([result](repair.md)); your job measures
  it bound to the receipt. The Java 21 binding (T5.8) is a second claim with its own scenario class on the v3 pool.
  T5.9 stays a memory-model row.
- **T1 Commons Pool.** Two actors, one `addObject()` each; observe the idle count, the factory's creations and the
  idle identities. `maxIdle=0` and `maxIdle<0` are controls with one allowed observation on both sides.
- **T2 Pulsar.** The recording executor must queue and start nothing. Observe the admission count and whether the
  two returned futures are the same object, before anything completes. T2.10 stays an induction row: say which bound
  round 2 removed (a cover removes none).
- **T4 Hadoop.** The cache is static: build the 4,096-byte state in `setup()` without calling the slow path, and
  expect the class's first use under `ranWhole`. The package-local adapter is the scenario's own class in that
  package. The plain read outside the lock stays an open memory-model claim.
- **T6 JUnit.** One actor. On the parent the predicted terminal is blocked: the receipt names what the actor is
  parked on and its frames, and no timeout decides it (the fixture `SelfWait` has this shape). The second waiter is
  a two-actor control, allowed on both sides.
- **X4 Resilience4j.** Fix only: register `expected` for the fix alone, and write the parent rows as inapplicable as
  in round 1. A scheduler that starts a thread, or a timed wait, is refused unless the scenario gates the timeout
  runnable as an actor (the card's second history) or registers `"timedWaits": "never-expire"` for an interval in
  which the card disables expiry. The card's mutant is not an original archive, so it is no review row: run it with
  the explorer by hand in the job, and report it in `repaired-attempt.json` as the route's control.

## What is counted

[How round 2 is counted](repair.md#how-round-2-is-counted): a repaired core transfer needs the complete exploration
of the merged archive with only registered observations, the independent check, and the parent's counterexample
found by the explorer itself. It is reported as *with a new shared feature* and never added to round 1's 0.
