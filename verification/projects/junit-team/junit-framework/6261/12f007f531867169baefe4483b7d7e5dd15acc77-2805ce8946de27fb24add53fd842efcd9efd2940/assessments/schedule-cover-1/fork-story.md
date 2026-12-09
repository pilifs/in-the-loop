# Fork story: JUnit #6261, reassessment `schedule-cover-1` (`t6-junit`)

## What I set out to do, the approach I took, and what worked

T6 in round 2: what the schedule explorer establishes on "a creator that asks the store for its own value is
rejected before it waits" (T6.8) and on a second requester (T6.15). It establishes nothing: all four explorations
are refused in their first run at one instruction. One leg, two jobs, two proposals. Numbers: `evidence-notes.md`.

- One job, one step: the first review's thirteen caller histories unchanged, then one exploration a claim and side.
- Probed each scenario on the setup's cached archives before anything else, and registered the stop I saw as the
  expected measurement, beside the property's predictions.
- Wrote the missing piece as a tested proposal, and registered a diagnostic that is no row: the job repeats the
  explorations with the proposal's controller, compiled from its blob, under a folder no row points to.

## Major snags

- **The controller refuses a record's `equals`.** The store's key is a record; its generated `equals` reaches the
  native `Class.isInstance` through `MethodHandle.linkToSpecial`, which has no registered effect. Every second
  lookup of a key hits it. Not solvable in a scenario: first stop on all four rows, and
  `proposals/6145e5bbbf53…`. 40 minutes. Change `tmwpqqplwnks`, search `linkToSpecial`.
- **The publisher could not render the page.** The generated plan held `priorWork` as a record and
  `project_review.render` joins it as text. Solved by the one corrected attempt: revision 2 writes it as a
  paragraph, and since a revised plan has another digest the job ran again (10 minutes of machine time, 25 of
  mine). Left as `proposals/7b004a76a29d…`. Change `uvozrowtzqkw`, search `sequence item 296`.
- **A park is logged when it ends.** My first reading of a wait from a run record had the park after the
  publication. Solved: the wait is the stretch in which `en` says the actor could not move. 10 minutes. Change
  `tmwpqqplwnks`, search `requesterStoodAtThePark`.
- **`sync.py check` has an error I cannot fix:** a landed commit names a log this tree's manifest does not list.
  Left for the watcher's merge. Search `manifest predates`.

## What to reuse

- `public/scenario/OwnValueRequestRejectedBeforeWaiting.java`: an actor's method that only calls a helper (a
  warm-up may not enter `actorN()`), a warm-up thread started and joined in `setup()`, a warm-up decided by a
  declared field, an observer that never touches a pending entry.
- `public/scenario/SecondRequesterReceivesTheCreatedValue.java`: a one-way gate of a volatile flag and one unpark.
- `public/adapter/review_own_value_request_schedules.py`: `refused_at`, `self_wait`, `directed_wait`,
  `with_proposed_effect` (the explorer with another controller source, restored afterwards).
- `~/.cache/in-the-loop/t6-junit-6261-sc1/tools/`: `probe.py`, `adapter_check.py`, `propose.py`, and the rest.

## What I would tell the next fork, and open questions

- Check that the plan's `priorWork` is a sentence before the first job; a record costs a second job.
- If the code under study compares records, or calls a native through `invokedynamic`, probe one lookup first.
- Compare a thread by number and name in `observe()`: its display loses the group once it has ended.
- Open: whether a job may carry a diagnostic with a proposed controller; whether T6.15's search can finish past
  the stop (record accessors' unsafe reads name no object; `FutureTask.awaitDone` spins on `COMPLETING`).
