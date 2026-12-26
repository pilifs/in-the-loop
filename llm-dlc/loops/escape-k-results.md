# Setup and test evidence

SPY and sp-r · spy-10 · 26 December 2026 · starting revision `767597632e2dd52a4110a8cd5a73423aba37821b`

This round checked whether the tests around setup and test evidence notice the faults that they are there for.
It changes tests and records only, no product code. Everything ran on made-up repositories in temporary folders,
under `lib/tools/experiment.py`. A comparison runs today's test against the code of the named revision.

## First pin of a shallow mirror

[VF-150](../../verification/findings.md#vf-150-a-pin-job-that-completes-a-shallow-mirror-writes-a-word-the-input-lock-refuses): the first pin job completed a shallow mirror and called that
`unshallowed`, a word that the lock refused. A second pin found the mirror complete and said `held`, which hid the fault.
One of the three guards had no demonstration, and the quick run left it out.

`jobs/test_setup.py::WhatThePinJobFinds.test_a_first_pin_that_completes_a_shallow_mirror_gives_a_readable_lock` replaces it.
It uses real Git and goes on to the composed lock, which must hold the pin's own entry and refuse any other word in it.
The other half, about a Gradle rebuild, is now a test of its own.

| Code | First pin of a shallow mirror |
|---|---|
| `aca4df77ca7b`, 15 December, the first to complete a mirror | The lock refuses `entries/0/how` |
| `da185afa0a32`, 23 December, the fix | Readable lock |
| Today | Readable lock |

The old test took 0.5 s, over the quick run's limit of 0.2 s. Half of that was repeated Git work. The rest was waiting for the
made-up web server, which looked only twice a second whether it should stop. It now looks every 10 ms, and the new test takes 0.15 s.

## Setup wait on each client

[VF-151](../../verification/findings.md#vf-151-a-setup-agent-on-codex-or-antigravity-leaves-no-mark-of-the-jobs-it-waits-for): `jobs/setup.py wait` marked its batch only if it saw the run loop's variables, and
only Claude Code passes them on. The guard
`llm-dlc/tools/test_single_run.py::BriefNamed.test_a_setup_agent_on_any_client_marks_the_batch_it_waits_for` stays as it was. This is its demonstration:

| Code | Claude Code | Codex | Antigravity |
|---|---|---|---|
| `1244d48c3109`, 25 December, before the fix | Batch marked | No mark | No mark |
| `a1149c48e5cd`, the fix | Batch marked | Batch marked | Batch marked |
| Today | Batch marked | Batch marked | Batch marked |

A made-up marker can't show that a real client leaves one. That stays open in the
[record](../regressions/esc-32a9bcd5969d46519d8e8411ee6a08fb.json) for the next setup with Codex or Antigravity.

## Which reports count for a step

C8 of the [28 November review](in-the-loop-generic-jobs-pipeline-brief-results.md#the-review-of-2026-11-28-what-three-fresh-readers-found):
a step kept its promise with tests that an earlier step had run. The tests since then give the reader a time of their own,
so they can't show which time the runner takes.

`jobs/test_runner_rules.py::WhoseReports.test_a_report_counts_only_for_the_step_that_wrote_it` sends two steps through
the runner's own loop. Both look for reports in the same folders, on a clock that the test sets.

| Code | First step's report, 3 s old | The same, 0.125 s old, tests named |
|---|---|---|
| `f6975038c1ee`, 28 November, before the fix | Counted for the second step | Counted for the second step |
| `fcc0f945fc11`, the fix | Left out | Counted for the second step |
| `835e798a2944`, 10 December | Left out | Left out |
| Today | Left out | Left out |

The second step's own report counts once, even if two patterns find it. A step that promises no test passes without one.

**A tie goes to the step that starts.** The runner reads the clock after one step has ended and before the next one starts.
So a report with exactly that time is the next step's own.

## A report less than two seconds old

This is open and recorded as [esc-4a42201c1312459b89f34985792f679c](../regressions/esc-4a42201c1312459b89f34985792f679c.json).
Unless a promise names its tests, the runner takes two seconds off the step's start. The [guide](../../jobs/README.md) says that
only reports since the start count. Four made-up pairs of steps on `767597632e2d`, the second right after the first:

| Second step | Outcome |
|---|---|
| Writes no report | **Passed**, with the first step's test |
| Writes its own report | Passed, with **both** steps' tests |
| Writes no report, and the first one's is 2.2 s old | Failed, no test |
| Writes no report, and names its tests | Failed, no test |

No result in this repository is affected. Of 433 steps that were counted by their reports, 96 came after another such step
of the same job, always with reports in another folder. This machine doesn't need the margin either. Of 20,000 files that were
written right after the clock was read, four had an earlier time, by less than a millisecond.
