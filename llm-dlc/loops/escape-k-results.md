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
It uses real Git and goes on to the composed lock. Its other half, about a Gradle rebuild, is now a test of its own.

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
