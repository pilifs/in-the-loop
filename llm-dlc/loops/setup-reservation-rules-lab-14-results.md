# A reservation stays with the leg that it was made for

Round `lab-14`, 27 December 2026, on `804ed2845e2e`. It repairs the three defects that round
[lab-q83](setup-reservation-lab-q83-results.md#three-more-defects-only-recorded) had only recorded. The user decided all three.
Everything here was tried on made-up states. No run, brief or reservation of this machine was touched.

## The next leg of a setup keeps its reservation

The writer reserves a share of the machine for a leg, and a moment later the run's state gets that leg. A look in between still saw the
end of the leg before and gave the new reservation back. The agent then worked without one.

The rule is now one function, `released` in [early_dispatch.py](../../build/orchestration/queue/early_dispatch.py). It gives nothing back while the
writer has another launch open than the one that the state shows. The question and the release share one transaction of the
writer's ledger. The writer reserves in such a transaction too, so no launch can come in between. If the ledger doesn't answer, the
reservation stays, and the next look asks again.

The reviewer and I found the same gap in other places, and they follow the rule too:

- accepting a finished setup. It is refused now, since the setup is no longer finished,
- skipping a setup, and a launch whose answer was lost,
- `hold`, `move` and `remove`, which give back what a stopped run holds,
- the release after a landing, for a leg that was started while the landing ran.

Just before its agent starts, a run's state already names the new launch but has no process yet. That counts as a leg being
started, not as one that has ended.

If nobody starts the leg after all, the reservation stays until `single_run.py stop RUN` cancels the launch. `attention` says so.

## A brief stays in place while nobody can read whether its agent is at work

`hold NAME`, `move` and `remove` refuse now, name the file and change nothing. Before, a state that was cut off counted as no run. `move`
also reads the launch of a brief that hasn't begun this way. `hold NAME --policy provider-filter-stop` reads the stopped session first,
because an unread one was silently not flagged.

An amendment of a queued brief (`intake update`) asks the same question as `move`, so it is refused as well.

## The handoff adopts only what was checked

At the brief's turn the state is read again after its check. If it is gone, or shows another setup, workspace, session or leg, or an agent at
work, `next` names the file and adopts nothing. Nothing is blocked: the setup stays ready, and the next `next` checks it from the start.
Before, a missing state ended `next` with `KeyError: 'queue'`, and one with an empty queue record was adopted.

## Each repair taken out

On the unchanged code 11 of the 12 new tests fail, two of them only because the rule's function isn't there. The twelfth is for
what stays as it was.

Then each part of the repair was taken out by itself, 27 in all. Each time at least one of the 12 new tests failed. With nothing taken out all
12 pass. In them the queue, its commands, the reader of the state and the writer's ledger are the real ones. The budget, the agents
and the landing are made up, and the writer's own `reserve` wasn't run.

The reviewer tried the same defects with programs of their own, among them every read of `hold`, `move` and `remove` failing by itself.

## What stays open

- A brief can still be set aside in the short time in which its next leg is being started. The reservation stays with the leg, but the
  agent starts for a brief that has left its turn. That was so before.
- Tests over 0.2 seconds haven't run. Among them are older tests of early setup, of the queue's commands and of the
  writer with a real repository.
