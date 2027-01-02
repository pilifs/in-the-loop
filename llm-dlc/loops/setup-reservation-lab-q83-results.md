# An early setup keeps its place while its state can't be read

Round `lab-q83`, 27 December 2026, on `b179311b833a`. The defect is recorded as
[esc-42f2b1e2fb27422ab954b01d2f884221](../regressions/esc-42f2b1e2fb27422ab954b01d2f884221.json).

## What a failed read did

An early setup holds up to three things: a share of the machine while its agent works, its place among the early setups until it is
ready, and the permit for its jobs. [early_dispatch.py](../../build/orchestration/queue/early_dispatch.py) looks at the run's state every 30
seconds and decides what the setup keeps. It read the state the way a display does, where a file that can't be read counts as no run. One look
read the file five to eight times.

This was tried on the unchanged code with the real reader, real files and a made-up budget. The file was cut off, empty or denied, or just one read of a
look failed.

| Setup | Launch in the writer's ledger | What one failed read did |
|---|---|---|
| agent at work, whole file unreadable | open | Nothing was lost. This guard works. |
| agent at work, only the read of the owner fails | open | The setup was blocked as one of "a different owner" and lost its permit. Its share of the machine stayed reserved. The next brief's setup started. |
| agent at work, or withdrawn while at work | none, as in a checkout without a writer | The share of the machine was given back while the agent worked. The next setup started. |
| waits for its jobs or for the watcher | none, since the launch ends with the leg | The setup was blocked as one without a controller and lost its place and its permit. The next setup started. |

None of the blocked setups came back once the file could be read again. A person had to retry them. A disposable ledger confirmed that a launch is open
from the reservation to the end of the leg, and not afterwards. No real case of a lost place is known.

## What changed

- A decision about an early setup reads the run's state once and strictly. State, owner, end and folder all come from that read.
  One look now reads the file twice, before the queue's lock and under it. For a setup whose agent has ended, looking up its
  jobs reads it a third time, just as strictly.
- If it can't be read, the setup stays exactly as it is, and `attention` says why. That also goes for a setup that was withdrawn
  and is still ending, and for a launch whose answer was lost. The first look that can read the file goes on as usual.
- A missing file is still what it was: a run that nobody can find.
- `--skip`, `--retry`, the watcher's acceptance and the handoff at the brief's turn wait as well. The handoff used to block the
  prepared setup for good.
- When a new early setup asks for a place, a run whose state can't be read counts as one at work. The place kept for a domain agent stays free.
- The job queue's check of a run's workspace reads strictly too. Without the workspace it took the run's jobs for none.

`run_state` and `run_end` answer as before. A caller may now hand them the state that it has read. Limits, permits, holds, ownership and the writer are unchanged.
There is no new field and no new state in the queue.

## The tests with faults

The older tests of this file replace the reader of the state, so they couldn't notice this. The new class `UnreadState` uses the real one.
In a scratch copy, each part of the change was taken back by itself. Each time at least one new test failed, 19 of 19.
With the whole change taken back, 11 of the 13 quick tests that ran there failed. The other two are the one for a missing file, which hasn't changed,
and one on the names of workspaces.

A setup whose state can be read got the same answers before and after, with the agent at work, waiting, withdrawn and after a lost launch.

## The quick tests of the series

One quick test failed, and it has nothing to do with this round: `test_active_source_survives_resolution_and_resubmission` in
[test_setup_hardening.py](../../jobs/test_setup_hardening.py). It still watches a function that `resubmit` no longer uses since `ebdb3f29ffb9`, which
was on the line before this round began. No file under `jobs/` changed here, and the test failed in another workspace too. Round
`spy-15` repairs it. The message of commit `017b64e67809` says that all quick tests of the series pass. That is wrong, because this one failed.

29 older tests of early setup take over 0.2 seconds and haven't run. They replace the reader of the state with a function that now takes a third,
optional argument.

## Three more defects, only recorded

Round [lab-14](setup-reservation-rules-lab-14-results.md) repaired all three on the same day.

- **A brief at work can be set aside while its state can't be read.** `brief_queue.py hold NAME` refuses while the brief's agent
  is at work. With a state that was cut off it went through and gave back the agent's share of the machine. `move` and `remove`
  ask in the same way. Recorded as [esc-3bffa76fe65249aabe30ae7aa4c7b6b2](../regressions/esc-3bffa76fe65249aabe30ae7aa4c7b6b2.json).
- **The next leg of a setup can lose its reservation at its start.** The writer reserves for the leg, and a moment later the run's state
  gets the leg. A look in between still sees the end of the leg before and gives the new reservation back. The agent
  then works without one. No read fails here. Closing it changes when a reservation is given back, which is a decision for
  the user. Recorded as [esc-d6388db654734e61890097106335b333](../regressions/esc-d6388db654734e61890097106335b333.json).
- **A state that vanishes during the handoff ends `next` with an exception.** The reviewer removed the file right after a prepared
  setup had been checked at its brief's turn. `brief_queue.py next` stopped with `KeyError: 'queue'`. Nothing was adopted or started, and no
  reservation was open. To go on with the record read before would be worse, since landing a setup without a record skips the landing.
  Recorded as [esc-dfed56019f3a48c29ea73c74c36184cd](../regressions/esc-dfed56019f3a48c29ea73c74c36184cd.json).
