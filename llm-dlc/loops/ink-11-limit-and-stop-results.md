# Results: experiments under a memory limit, and `cycles +0` after a stop (round ink-11)

Two faults that [round ink-10](ink-10-stopped-review-guards-results.md#two-new-defects) had recorded, repaired on 26 December 2026 at the user's
request. INK built it, in-r reviewed it. Everything was tried on made-up runs in temporary folders, with quick tests only.

## An experiment starts for an agent with a memory limit

The limit of [VF-152](../../verification/findings.md#vf-152-an-agents-own-script-without-a-memory-limit-took-down-its-whole-window-and-other-sessions-work)
puts each Python program of an agent into a scope of 16 GiB before it begins. [`experiment.py`](../../lib/tools/experiment.py) left no
scope that has a limit, so it refused, and with it `replay.py break` and `replay.py save` without a case name.

It now leaves this one scope for its own of 1 GiB, no swap and one minute. It knows the scope by its name, its place and all four of its
limits. Everything else is as before:

- **Another scope with a limit** is never left, even one with the same limits or a similar name.
- **A job** keeps the limits it has, and a job's step never leaves its scope.
- **A script that only imports `experiment.py`** still has to be started under it, and is told how.

`experiment.py` may not import the limit's own code, which belongs to a later [area](../../factory/borders.py). The test compares the two. If
the size of the limit is changed in one place only, the test fails, and `experiment.py` refuses as before.

| `python3 lib/tools/experiment.py -- COMMAND`, started for real | Before | Now |
|---|---|---|
| by INK, for whom the limit is on | refused | runs with 1 GiB, no swap, in the same kill order |
| in an unrelated scope of 2 GiB | refused | refused |

Guard: `ExperimentLimits.test_an_agent_with_the_memory_limit_starts_an_experiment_under_the_tighter_one` in
[test_replay.py](../../lib/tools/test_replay.py). It goes through all three commands. Against `8a531104ebb1` and `90567530d029` it fails with "Cannot
move an experiment outside its current limits". Twelve deliberate faults in the check and in the start of the scope are all noticed by the tests
of this class.

The other commands of the repository that set limits (`default_run.py`, `promotion.py`, `doctor.py`, the job runner and the loop of a run) start
a scope without asking about the present one. That was read in the code, not tried.

## Only more work takes a stop back

`single_run.py stop NAME` leaves a note that the agent reads after its next tool call, and records the stop. `cycles NAME +0` changed no count, but
it removed the note. The record stayed, so the run looked stopped while its agent went on, up to the end of the cycle hours later
([VF-157](../../verification/findings.md#vf-157-a-stop-didnt-reach-two-runs-for-hours-and-their-newest-work-was-only-in-scratch)). `00` did the same.

Two places each had their own rule for which line takes a stop back. Now one function has it, `allows_more` in
[conductor.py](../../build/orchestration/runs/conductor.py): a count above zero, `+` or `inf`. The note and the record go together or stay together.

| Sent after a stop | Before | Now |
|---|---|---|
| `+0`, `+00`, `00`, `=00` | the note is gone, the stop stays on record | the stop stands, and the agent is told |
| `0`, `=0` | the note is gone, and a plain end of the cycle replaces the stop on record | the stop stands, and the agent is told |
| `-`, `-1`, `-0` | the stop stands, and the agent is told | the same |
| `+`, `+1`, `1`, `=1`, `inf` | both are taken back | the same |

**`0` after a stop is a change of its own.** The guide said that `cycles NAME 0` lets any cycle come to its own end, and after a stop it withdrew
the note. The user's rule for this round is that only a command that really allows more work takes a stop back, and `0` allows no other cycle. Without a
stop before it, `0` works as it did. No single command takes a stop back and still ends the run with this cycle. `+1` and then `0` are two commands:
another cycle can begin between them, and the agent may have read the note already.

If the run ends with its cycle, `cycles` now says so, and whether the agent is told. A plain `00` is recorded like `0`.

Guard: `ControllerEnd.test_only_a_command_that_allows_another_cycle_takes_a_stop_from_the_agent_and_the_record` in
[test_single_run.py](../../llm-dlc/tools/test_single_run.py), eight commands in a row on one made-up run. Against `8a531104ebb1` and `90567530d029` the
note is gone after `+0`, and `00` isn't recorded. A small test in [test_conductor.py](../../llm-dlc/tools/test_conductor.py) asks the function about 25
lines. The older test of the note there expected that `0` removes it, and was changed. Ten deliberate faults are noticed. The loop's own reading of 17
lines, run by itself, ends or goes on exactly as the function says.

The end-to-end tests of a stopped run are slower ones and did not run.
