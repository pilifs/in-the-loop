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
[they were recorded](../regressions/esc-911713ea0451432e88ce514730ddc756.json) for the [next comparison](#admission-decisions-on-a-warm-follower).

## What the tests cover

One quick test shows that a reading takes both helpers from its own process, and that their files are on the list where they are
needed. Another lets code land right after a look at it. Each fails without its part of the repair. The trials above start
several processes and take about ten seconds each, so they aren't in the test suite.

## Admission decisions on a warm follower

Q216 · base `9fdd3d0d358cd3cf636820b50804c2af17783dc5`

The [restart selection](../../factory/operational/revision.py) now includes five more inputs for local observations.
Declaring `briefing` includes those observations. The writer and Pairs alone do not need these five files.

I used a disposable copy of trusted code, an invented Git line, writer ledger, two jobs and an operational store.
Each row changed one file in the checkout and on its line. I observed the following answers with both declarations.

| File changed alone | Decision changed in the fixture | Warm save before the fix | Fresh process |
| --- | --- | --- | --- |
| `jobs/project_inputs.py` | Reject the first job’s registered inputs | queued | invalid |
| `jobs/admission_history.py` | Stop carrying one kind of refusal forward | held | queued |
| `factory/base/own_code.py` | Omit one file from the other checkout’s runner identity | held | queued |
| `jobs/result_inputs.py` | Reject a previously accepted result input | queued | invalid |
| `jobs/immutable.py` | Refuse the fixture’s receipt data when checking the result | queued | invalid |

For the two refusals I supplied the starting checkout as a separate directory. Its runner had exited.
The saved refusal matched its code digest, the job specification and the source commit.
A second job had a refusal for a different source and stayed queued. The last two rows exercised
the same admission path with an invented receipt pinned to the writer baseline. No job ran.

I changed the file just after a forced code check, with the check interval clock held still. On a stale save
I stopped the trial after that transaction. With each fix, the ordinary intervening check could wait but
the forced check before saving raised `restart-required`. The previous local header and rows stayed intact,
as did the briefing cut when requested. The owner lock was released. After restart, the local comparison
agreed with a fresh reading. A change to `jobs/job_times.py` still stopped the follower. A test edit and
an unrelated runner file allowed a new reading. I checked the writer and Pairs selections separately,
using a stand-in for the Pairs tool.

### Detecting an omission

The [existing recovery test](../../factory/operational/test_observe.py) exercises the lifecycle twice with
a freshly loaded pipeline each time. During these reads only, the test records calls to project functions
and checks which source files ran with the same module globals twice. It holds the first globals alive
until comparison. It then checks those files against the local and briefing restart paths.
The follower itself does no profiling.

With the old selection the registration and refusal fixture exposed the first three missing files.
Adding the result case exposed the other two. In a separate disposable copy I made a new helper decide
whether the last refusal applied. The same test identified the omitted file without an expected name.
An imported but unused helper and one loaded afresh on each decision did not appear in the failure.

This guard covers the branches the fixture exercises. A saved job report alone cannot reveal what Python
kept in memory. Extend the fixture when adding a new kind of decision. The multi-process comparisons
above are separate from the selected quick tests.

## Three more local decisions

Review of `8389d905c8ebdc7c76774dbd064efe6372226de9` found three paths the first fixture never exercised.
It supplied jobs after source binding, with no early setup and no configured volume.
In separate disposable trials the same warm save disagreed with a fresh process for each file below,
under both local and briefing declarations.

| File changed alone | First reading and stale save | Fresh reading |
| --- | --- | --- |
| `factory/base/brief_record.py` | A completed delivery released a queued job | Without that delivery the job waits for its brief |
| `jobs/assembly_records.py` | The batch identity matched and the job was queued awaiting a setup permit | A different identity makes the job invalid |
| `jobs/storage_copy.py` | The job was queued on a bound disposable volume | A change that refuses its simulated mount makes the job wait for storage |

The independent storage trial changed the outcome in the opposite direction, from waiting to queued.
With the three paths selected, changing any of them now stops the follower before the save.
The new process agrees with the fresh reading. A test edit and an unrelated runner file still permit progress.

The same test now supplies a Git listing and job bodies so the real reader resolves the delivery.
It checks a tagged batch and reads with and without a configured volume. A root outside the stated mount
exercises the refusal before any host lookup. With the preceding selection, the additional calls revealed
all three absent files. This check concerns local decisions, including those implied by briefing.
It does not cover the separate projection of brief and run activity.
