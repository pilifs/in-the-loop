# Fork story: JUnit #6261, reassessment `schedule-cover-1` (`t6-junit`)

## What I set out to do, the approach I took, and what worked

T6 in round 2: what the schedule explorer establishes on "a creator that asks the store for its own value is
rejected before it waits" (T6.8) and on a second requester (T6.15). Leg 1 registered two scenarios and queued one
job; nothing is measured yet. Where things stand: `evidence-notes.md`.

- One job, one step: the first review's thirteen caller histories unchanged, then one exploration a claim and side.
- Probed each scenario on the setup's cached archives first. All four explorations are refused in their first run
  at one instruction, so the rows are expected to stay open, and the plan registers that expectation beside the
  property's predictions.
- Wrote the missing piece as a tested proposal, and registered a diagnostic that is no row: the job repeats the
  explorations with the proposal's controller, compiled from its blob, under a folder no row points to.
- Rehearsed the step in a scratch copy and gave its rows to the publisher's `project_schedule_cover.qualify`.

## Major snags

- **The controller refuses a record's `equals`.** The store's key is a record; its generated `equals` reaches the
  native `Class.isInstance` through `MethodHandle.linkToSpecial`, which has no registered effect. Every second
  lookup of a key hits it, on both pins. Not solvable in a scenario. Left as a first stop and as
  `proposals/6145e5bbbf53…`. 40 minutes to place and patch. Leg 1, search `linkToSpecial`.
- **A warm-up may not call `actorN()`.** The controller holds any thread that enters an actor's method. Solved:
  each actor's method calls a helper, and the warm-up calls the helper. Seen by reading the controller before the
  first probe. Leg 1, search `no actor reached an actor's call`.
- **A thread's display changes when it ends** (it loses its group), so a message compared against it in
  `observe()` differed. Solved: compare the thread's number and name. 5 minutes. Leg 1, search
  `PVE(another message)`.
- **A park is logged when it ends, not when it begins.** My first reading of a wait from a run record had the park
  after the publication. Solved: the wait is the stretch in which the record says the actor could not move
  (`en`). 10 minutes. Leg 1, search `requesterStoodAtThePark`.

## What to reuse

- `public/scenario/OwnValueRequestRejectedBeforeWaiting.java`: a warm-up with a second thread started and joined
  in `setup()`, a side-dependent warm-up decided by a declared field, an observation that never touches a pending
  entry.
- `public/scenario/SecondRequesterReceivesTheCreatedValue.java`: a one-way gate of a volatile flag and one unpark.
- `public/adapter/review_own_value_request_schedules.py`: `refused_at` (where the actor stood), `self_wait` (a
  blocked terminal's blocker against the frames of the same stack), `directed_wait` (a wait read from `en`),
  `with_proposed_effect` (the explorer with another controller source, restored afterwards).
- `~/.cache/in-the-loop/t6-junit-6261-sc1/tools/`: `probe.py` (takes a patched controller from
  `ITL_PROBE_SOURCES`), `adapter_check.py`, `register.py`, `queue.py`, `propose.py` (a new file has a null base).

## What I would tell the next fork, and open questions

- If the code under study holds a record, or calls anything bound by `invokedynamic` to a native method, probe
  one lookup before writing anything else.
- A run record's event has `en`, the actors that could move before it; read blocking from it.
- Open: whether a job may carry a diagnostic with a proposed controller; whether T6.15's search can finish once
  the stop is gone (record accessors' unsafe reads name no object, and `FutureTask.awaitDone` spins on
  `COMPLETING`).
