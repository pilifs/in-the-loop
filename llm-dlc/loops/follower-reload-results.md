# A running follower and changed recovery code

SPY and sp-r · spy-q129 · 27 December 2026 · starting revision `036075e72624b89a5004c71c12be90d141aaeb21`

A follower of the operational store kept the recovery rules that it had started with, after one of their two files had changed.
It now stops for a restart before it saves such a reading. This concerns followers that observe the jobs, with `--local` or
`--briefing`. The shipped declaration asks for the writer alone, and no live failure is known.

## The comparison

Each trial had a complete copy of the trusted code, with an invented line, state and jobs. A real follower ran in it, and then
one landing changed one file. `store compare --local` judged the saved reading in a fresh process, on the same inputs.

| Landed alone | The running follower, before the repair | A fresh process |
|---|---|---|
| `jobs/claim_owner.py`, after which a reused process number no longer owns a claim | Made a new reading and still said `running` | `different`. The claim is lost |
| `jobs/staged_workspaces.py`, after which a folder that nobody can find is no longer an empty one | Made a new reading and still said `queued` | `local-unavailable`. It refuses an incomplete reading |

Meanwhile `store status` said `following`, with nothing to restart. The first landing used the rules of 26 December over an
older one, so a job looked at work though its runner was gone. In the second case a failed read had become invisible.

With the repair the follower ends with `restart-required`, keeps the last good reading and releases ownership. A restarted one
says `claim-lost`, or `local-unavailable`. A claim from another host stays `claim-uncertain` throughout. After a change to a
test or to an unrelated file it goes on, and so does a follower of the writer alone.

Each reading loads `jobs/pipeline.py` anew, but Python keeps the modules that it imports. Both files were among the inputs that
start a new reading. They weren't among the files that stop the follower.

## A landing right after the check

The follower looks at its code at the start of each pass. The check before saving was the one for long loops, which skips a look
within a second of the last one. So code could land just after the look, and a reading of less than a second was still saved,
by the rules in memory. Only the next pass stopped. The two files on the list alone would have left that gap, and the files that
were on it already had it too. The check before saving now always looks. It took 17 ms in the trial, and it brings forward the
stop that the next pass would have made.

## Three more modules

`jobs/project_inputs.py`, `jobs/admission_history.py` and `factory/base/own_code.py` also decide part of a reading, stay in
memory and aren't on the list. This is shown for the first one: a follower kept a job `queued` that a fresh process called
`invalid`. For the other two it follows from the calls. This round was about the two recovery rules, so
[they are recorded](../regressions/esc-911713ea0451432e88ce514730ddc756.json) and not repaired.

## What the tests cover

One quick test shows that a reading takes both helpers from its own process, and that their files are on the list where they are
needed. Another lets code land right after a look at it. Each fails without its part of the repair. The trials above start
several processes and take about ten seconds each, so they aren't in the test suite.
