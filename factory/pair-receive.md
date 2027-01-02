# Receive peer updates and advice

Use the [mailbox](mailbox.md) for ordinary work. This peer-only recovery route
remains available to the current worker or reviewer in their assigned workspace.
It cannot observe protected availability. Use the installed reader separately
for that gap. A peer message never carries dispatcher authority.

## What to run

For a peer-only recovery use the original point and ID across both commands.
Never repeat a completed break to retrieve a page.

| Circumstance | Command | Effect |
| --- | --- | --- |
| Look now | `python3 factory pairs receive` | Show current reports, review coverage, the checkpoint hint and open offers. No break. |
| Active watch | `python3 factory pairs receive --wait 300` | Observe metadata for up to 300 seconds. No body read or journal write. |
| Real checkpoint | `python3 factory pairs receive checkpoint --id slice-1` | Offer eligible notes before the new cutoff and show the open inbox. |
| Handoff | `python3 factory pairs receive handoff --id phase-1` | Also release advice explicitly held for a dependency handoff. |
| End of the work | `python3 factory pairs receive stop --id end-1` | Also release stop-only notes. |
| Authorized return | `python3 factory pairs receive start --id return-1` | Check this owner's outstanding stop, then release the same classes as stop. |

Each declaration needs a different ID. Retry an interruption with the
**same point and ID**. Earlier offers remain open. The original cutoff
still excludes later arrivals. A timeout, idle client, interruption or
compaction supplies no return authorization. The person or procedure
authorizes the return. The caller declares it and the journal must still
show that owner's stop. Do not declare a second break to see the next page.

After an attention signal, use plain receive for released items. Declare a
checkpoint only when one is actually due. The hint counts checkpoint notes,
without their topics, senders, IDs or text. A note held for handoff or stop
cannot turn an otherwise quiet watch into a checkpoint alert.

A displayed report describes what its author reported. An observed match
compares the exact phase, base and revision across the current assignments.
It says nothing about a person's activity, approval or the merits of a change.
Use `--full` for report IDs and full revisions or `--json` for the complete
structured answer. The [Q157 explanation](../build/orchestration/pairs/rules/review_continuity.py) and
writer evidence distinguish an earlier review, a changed candidate, a
replaced base and known inclusion. A verified replacement can see the
partner's report before making a first report. The predecessor's report
supplies no coverage. A moving partner leaves the report visible with a
move gap and no suggested next actor. A moving recipient cannot collect.
Use the existing named view for a permitted report body.

## Recover and decide

- The recipient gets up to 16 offer IDs per page. Follow the printed
  `python3 factory pairs receive --after PAGE` with the returned position.
  Each page checks the current binding and topic selections again. A changed
  binding invalidates the position. Restart with plain receive.
- Read every group and use [the existing decisions](pairs.md#exchange-advice)
  for each ID, including identical copies from different senders. Deferral
  names the new ID and its earliest break in the decision receipt. A missing or changed note is
  unavailable. Leave that ID undecided. Unreadable bytes do not settle an
  offer or its neighbors.
- A real break can release up to 250 eligible items at a time. If it reports
  `retry-boundary`, repeat the printed command to finish that cutoff. If
  necessary use the original `pairs check` with the same point and ID and
  inspect `pairs inbox --full`. Check outstanding advice and decide it
  before the worker's final handoff. Receive never adopts, reports, reviews,
  moves a workspace or closes an assignment.
- The bounded view checks up to 250 current consumer entries at a time and
  limits its indexed team history and relevant reports. Overflow is explicit.
  Check the [desk](pairs.md#read-the-advisors-overview) for longer histories.
  The owner of a missing assignment needs to verify the session, move and
  workspace before continuing. Exit 3 means a peer check was incomplete.
  Exit 0 includes quiet timeouts. Invalid circumstances are refused.

## Interface for the integrated receive path

[The service](../build/orchestration/pairs/pair_receive.py) returns `factory.pairs.receive/v1`.
It reads only the participant's own consumer addresses and relevant team
and member indexes. [The scoped review lookup](../build/orchestration/pairs/pair_review.py)
checks the latest assignment and report IDs and mutable ownership together.
A journal head serves as evidence for that observation. It is never a
common cursor for other sources.

| Field | Meaning |
| --- | --- |
| `recipient` | Verified seat, role, team, round, repository, assignment, workspace and owner generation. Null if unavailable. |
| `round` | Partner reports, current handoff, review coverage, observed writer evidence, summary and next seats where known. No private bodies. |
| `checkpoint`, `offers`, `advice`, `after` | Eligible hint count, open ID count in the observation, grouped released text on collection, and a position for another page. The advice evidence identifies the cut and any further entries. |
| `result`, `gaps`, `boundary` | Current read, attention, change, timeout or unavailability. Gaps name incomplete checks. A declaration identifies its point, retry ID and recorded cutoff when known. |
| `dispatch` | Status and count only. Unavailable with no adapter. This expected absence is explicit even on a successful peer check. |

For D, call `receive(room, ..., availability=probe)` with a callable
`probe(recipient, deadline)`. Its absolute deadline uses the same monotonic
clock as the watch. Supply a [Q188 Source](contracts/pairs_mailbox_v1/README.md)
for this exact binding, with delivery locators and versions from the trusted
availability check. No bodies or instruction headers belong in this path.
The peer output shows only availability and a count. Uncertain results stay
separate from a verified empty result. Keep actual collection, presentation,
rereads and acknowledgments with the protected reader. No installed code
imports this adapter.

The command uses one deadline across independent probes and sleeps. It
reserves time for a final probe based on the observed cost. A quiet
timeout also saves the comparison baseline, so a change between watches
can wake the next call. An unavailable initial assignment and a lost
assignment during a watch are distinct gaps. A local change fingerprint
under the user's cache is scoped to the binding and watch mode. It
suppresses repeat immediate signals across commands. It
contains no messages or receipt IDs and cannot suppress plain receive.
There is no background listener. The CLI bounds probes on its main thread
with a temporary timer and leaves an existing timer alone. An overrun of
a probe is an evidence gap. The stand-in test uses an injected clock.

[Disposable comparisons](test_pair_receive.py) use Q188's invented seats
and the normal ITL events. [The replay](../replays/pair-receive/made-up-new-range.json)
distinguishes equivalent progress from two revisions with the same prefix.
Follow the [test decision table](../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
for `factory/test_pair_receive.py`. A named file leaves the replay due.
Check it with `python3 lib/tools/replay.py run pair-receive` when authorized.
