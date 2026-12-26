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
