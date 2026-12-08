# Fork story: JUnit #6261 (`t6-junit`)

## What I set out to do, the approach I took, and what worked

T6, JUnit #6261, in one leg: caller histories on both original junit-platform-engine archives, and the one-actor
coverage claim (T6.8) given to the frozen library as it is. Two plan revisions and three jobs, all within the leg.
Numbers: `evidence-notes.md`, `first-attempt.json`.

- The parent's creator never returns, so a wait cannot be a public outcome. Each such history runs in a second JVM
  under the debugger, and its line names the wait by its edge: the task the actor is parked in, that task's runner
  and wait list as `FutureTask` holds them, the tasks running on the actor's own stack, and the store's map.
- "Rejected before any wait" is the order of stops: the read's entry, the first throw with the frames under it, and
  no stop at the `FutureTask.get()` instruction between them. Stops are rendered in script order.
- Reading every caller of the two guarded reads gave the rows the brief lacks: the other pairings of the compute
  methods (T6.9), a child store (T6.10), two creators deep (T6.11), a `put` that changes the map before it is
  rejected (T6.12), and the two-creator cycle the guard cannot see (T6.13).

## Major snags

- **The first job failed in 0.4 s: "The job inputs differ from the registered comparison or readiness task".**
  `project-job` writes a work key into the step's command, computed over `public/adapter/` among other inputs, and I
  edited a sentence in the step's own file afterwards. Solved by running `project-job` again; the one corrected
  attempt for a harness stop went on it. One job and 20 minutes. Leg 1, search `work key now`.
- **The review headed a defect left in place as "Changed by the merge".** It compares the two observed strings of a
  `Remaining defect`, and T6.13's differed only in a field the parent's class lacks. Solved by revision 2 (recorded
  as after evidence), which gives that history one line for both pins, and a third job. 25 minutes. Leg 1, search
  `seen["parent"] != seen["fix"]`.
- **The job repeats the setup task's build steps**: three Gradle steps, six minutes and 6.1 GiB here, over the
  default estimate (6G, 10m). Raised to 8G and 30m from the setup job's own result. Leg 1, search
  `transplant 196.821`.

## What to reuse

- `public/caller/PendingValueRequests.java`: `Session.next` (stops queued by thread, rendered when taken), `sample`
  (a thread waiting in `FutureTask.awaitDone`, by park blocker, state, runner and wait list), `origin` (where an
  exception was first thrown), `map` (a `ConcurrentHashMap` read from its table), `read` (a private JDK field).
- `public/adapter/pending_value_coverage.py`: `PATH`, methods of four classes in the order the actor enters them,
  each asked of the frozen stepper. `review_pending_value.py` beside it is the job step for one claim.

## What I would tell the next fork, and open questions

- Run `project-job` after the last edit under `public/`, and compare `project_evidence.work_key(ROOT, CASE)` with the
  key in the job's command before the commit that queues it.
- Give a `Remaining defect` that is the same on both pins a line that is the same on both: keep pin-specific
  readings out of it. Its `control` must name a claim with the role `Control`.
- Read the setup job's time and peak memory before writing the job's estimate, and check the JDK facts a prediction
  leans on with a snippet that loads no project class before registering.
- Open: whether the first stop is the first registered step (`jdk-summary`, the map read) or the first instruction
  refused from the entry (`operation`, index 0); whether the parent's wait, observed by its edge on the original
  classes, counts as the card's parent witness; the maintainer question on `put` (T6.12).
