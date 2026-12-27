# Setup and test evidence

SPY and sp-r · spy-10 · 26 December 2026 · starting revision `767597632e2dd52a4110a8cd5a73423aba37821b`

This round checked whether the tests around setup and test evidence notice the faults that they are there for.

- Each of the six cases below has a quick test that fails on the code before its repair.
- Two new defects were found. [A test report less than two seconds old](#a-report-less-than-two-seconds-old) counted for the
  next step too, and the user could be asked to allow [a source that nobody asked for](#a-source-that-nobody-asked-for).
- Only tests and records changed here. Round spy-q40 repaired both defects on the same day, as described below them. It
  [found two more](#found-on-the-way), which round spy-11 repaired. That round found
  [one more](#a-first-job-without-its-level), which round spy-12 repaired. Round spy-13 repaired
  [what `resubmit` did with a request](#a-job-that-is-submitted-again), and round spy-14 the case of
  [a job that names a commit without its request](#a-job-that-names-a-commit-without-its-request). Round spy-15 repaired
  [a test that watched how a job is written](#a-test-that-watched-how-a-job-is-written). Round spy-q89 repaired
  [a job's commit that moved, and its level](#a-commit-that-moved-and-a-level-that-was-too-low).

The comparisons run today's test against the code of the named revision. They and the planted faults ran on made-up repositories
in temporary folders, under `lib/tools/experiment.py`.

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
the runner's own loop. Both look for reports in the same folders, in this round on a clock that the test set.

| Code | First step's report, 3 s old | The same, 0.125 s old, tests named |
|---|---|---|
| `f6975038c1ee`, 28 November, before the fix | Counted for the second step | Counted for the second step |
| `fcc0f945fc11`, the fix | Left out | Counted for the second step |
| `835e798a2944`, 10 December | Left out | Left out |
| Today | Left out | Left out |

The second step's own report counts once, even if two patterns find it. A step that promises no test passes without one.

**A tie counts for the step that starts.** That is the rule of the [reader](../../jobs/evidence.py), and it fits the runner's order:
it takes the start after one step has ended and before the next one begins. The time alone doesn't prove who wrote a report.

## A report less than two seconds old

Recorded as [esc-4a42201c1312459b89f34985792f679c](../regressions/esc-4a42201c1312459b89f34985792f679c.json) and
[repaired](#the-repair-a-start-that-the-file-system-tells) on the same day.
Unless a promise named its tests, the runner took two seconds off the step's start. The [guide](../../jobs/README.md) says that
only reports since the start count. Four made-up pairs of steps on `767597632e2d`, the second right after the first:

| Second step | Outcome |
|---|---|
| Writes no report | **Passed**, with the first step's test |
| Writes its own report | Passed, with **both** steps' tests |
| Writes no report, and the first one's is 2.2 s old | Failed, no test |
| Writes no report, and names its tests | Failed, no test |

The 5,643 results in this repository show no such case. They hold 433 steps that were counted by their reports, and 96 of them
came after another step of the same job. In none of these pairs can the two search patterns find the same file. A report that
the earlier step wrote outside its own pattern would not show.

Some margin may be needed, but a far shorter one. Of 20,000 files that were written on this machine right after the clock was
read, four had an earlier time, by less than a millisecond.

### The repair: a start that the file system tells

Round spy-q40, 26 December, on `665fa90888f3`. A file's time lags behind the clock by as much as its file system counts in, so
no margin on the clock fits everywhere. The runner no longer asks the clock. It touches the step's log, still empty, until the
file's time moves on, and takes that time. Every file from before is older then, and no later one is. In 3,000 tries on two
file systems of this machine neither was ever wrong.

Only a step whose own reports are read waits for this, about a millisecond here. If the time hasn't moved on after four
seconds, the job ends with an error and no verdict. One gap remains: if the clock is set back between two steps, the earlier
report can still look like the later one.

This is what counts for the second of two steps. The first one writes its report as the last thing it does:

| Second step | Before, tests not named | Before, tests named | Now, both |
|---|---|---|---|
| Writes no report | **Passed**, with the first step's test | Failed, no test | Failed, no test |
| Its report has exactly the time of its start | Passed, with **both** steps' tests | **Failed**, no test | Passed, with its own test |
| Its report is a second younger | Passed, with **both** steps' tests | Passed, with its own test | Passed, with its own test |

`WhoseReports.test_a_report_counts_only_for_the_step_that_wrote_it` now holds this with real files instead of a clock that it sets.
`jobs/test_evidence.py::WhichTestsExecuted.test_a_step_starts_after_every_file_from_before_and_before_every_later_one` checks the
start itself, also with a simulated file system that counts in two seconds, a clock that is set back meanwhile and one that
stands still. A third test holds that no other step waits. Twenty-five planted faults were all noticed.

## Home of a release match

[VF-133](../../verification/findings.md#vf-133-setuppy-released-looks-for-the-git-mirror-under-the-jobs-empty-home-so-a-released-inputs-fallback-cannot-run)
was seen in use on 14 December. A setup fell back to released jars, and all eight match jobs ended in under a second. The runner
had given the step an empty home, and Git found no mirror there. Two tests cover the rule for the step and the match itself.
Neither goes through the runner's choice of a home.

`jobs/test_setup.py::WhatThePinJobFinds.test_a_generated_match_reads_the_mirror_in_the_runners_home_and_every_other_step_finds_an_empty_one`
connects them. It takes the row that a setup generates, sends it through the runner's step loop, looks into the step's real box
and runs the match with the home that it finds there.

| Code | Home of the generated match | Outcome |
|---|---|---|
| `2d2ec22de2be`, 14 December | Empty | Git ends with 128, as in the finding |
| `28020cf491b1`, 15 December, the fix | The runner's | The release matches |
| Today | The runner's | The release matches |

An ordinary task and a row for another case still get an empty home, and a home that the job names changes nothing.

**Which code failed.** The results of all eight jobs name the commit of the runner's checkout, `176a09160042`, and the digest of
its code, `1cc34a2bf9ee`. The [record](../regressions/esc-76957f5e1d654eaa966e70b12e7606eb.json) takes that commit as its head.
The finding names the line about half an hour later, `2d2ec22de2be`. Its runner code has the same digest, so the first row holds
for both commits. The digest alone would fit any commit with that code.

**What this test leaves to others.** It only notes which file the match declares first to the storage volume, on a stand-in.
Whether the volume refuses a foreign file is for `WhatThePinJobFinds.test_released_enforces_declared_read_when_storage_volume_is_active`
to show. That test and the one for the rule last took 1 and 0.5 s. The quick run leaves them out, so they did not run in this round.

## Which operation is admitted

C6 of the same review: a request committed in another workspace was never admitted, because the watcher looked for its operation
in its own checkout only. The first repair looked at the asking job's commit too, but in a way that always failed, and a handler
hid the error. The end-to-end test takes seconds and only removes the file.

`jobs/test_delayed_setup.py::AnAdmission.test_a_request_is_what_the_asking_job_was_committed_with_whatever_this_working_copy_holds`
calls the real `resolve` once on a small repository. Four jobs wait there, and the line has gone on since they were committed.

| The request's file in this checkout | What `resolve` does |
|---|---|
| As committed | Writes a job that runs on the asking commit |
| Missing | The same, and writes the committed operation beside the job |
| Holds another operation | Writes no job, says whose operation it is and leaves the file alone |
| Missing, and committed nowhere | Writes no job and says where it looked |

The missing file on the code of the time:

| Code | Missing file |
|---|---|
| `236ed48fbae4`, 28 November, before a repair | "Cannot be read here", no job |
| `c37eda3d12ff`, the first repair | "Cannot be read here", no job |
| `9a30cdfa3ffe`, the second repair | A job, but on the commit that admits it |
| `a22a3412eaaa`, 1 December | A job on the asking commit |

`AnAdmission.test_the_runner_takes_a_job_on_the_commit_that_it_names_and_any_other_on_its_own` checks the runner's side: its own
list has such a job on the asking commit, although the line went on before the job was admitted.

## One resolution for each key

R2 of the same review had two parts. The first was a second job for a request that already had one. Each way into it now has
a quick test in `jobs/test_delayed_setup.py`:

- `AnAdmission.test_a_second_look_before_the_commit_writes_no_second_job_and_a_new_request_gets_one`
- `AnAdmission.test_asking_again_writes_no_job_beside_one_that_is_on_its_way`

| Code | A second look before the first job is committed | `--again` while the first job is on its way |
|---|---|---|
| `9a30cdfa3ffe`, 28 November | Writes a second job | Writes another job |
| `b211acef85bf`, the fix | Says that one is written and not committed | Names the job on its way |
| Today | Says that one is written and not committed | Names the job on its way |

The second part was two resolutions of one request at the same time: a late failure could write its receipt over a ready one.
An earlier test starts two of them, but nothing fixes their order, and it takes about a second.
`jobs/test_readiness.py::TwoResolutionsAtOnce.test_the_second_finds_the_first_ones_receipt_and_another_key_does_not_wait_for_either`
takes 7 ms and sets the order. The first resolution is at work until the second one has come and a request with another key is ready.
The second one's task would then fail, if it ever ran.

| Code | Receipt that stays | The second one |
|---|---|---|
| `236ed48fbae4`, 28 November | The second one's, failed | Runs its task and fails |
| `c37eda3d12ff`, a lock for each key | The first one's, ready | Runs nothing and hands out the first one's receipt |
| Today | The first one's, ready | Runs nothing and hands out the first one's receipt |

## A source that nobody asked for

Recorded as [esc-6a59ca9f506542caaf494f764585fc6c](../regressions/esc-6a59ca9f506542caaf494f764585fc6c.json) and
[repaired](#the-repair-only-the-operation-that-the-key-names) on the same day.
If a request needs a source that isn't allowed yet, the view and the waiting job ask the user to allow it. They read the
operation from the file in this checkout and didn't check that it is the one the key names. On `767597632e2d`:

| The request's file in this checkout | Source that the user is asked to allow |
|---|---|
| As committed, missing or unreadable | The one in the committed request |
| Holds another operation | The one in **that** operation |

`resolve` does check the key. It writes no job in the last case and says why.

### The repair: only the operation that the key names

Round spy-q40, 26 December, on `665fa90888f3`. The view takes the file in this checkout only if it holds the request's own
operation, and the committed one otherwise.

| The request's file in this checkout | The user was asked for | Now |
|---|---|---|
| As committed, missing or damaged | The request's source | The request's source |
| Holds another operation | The **other** one's source | The request's source |
| The same, and the request was committed nowhere | The **other** one's source | Nothing |
| A JSON list such as `[1]` | The whole view failed | The request's source |

`resolve` still refuses if another operation lies there, because whoever admits the job commits that file with it.

`jobs/test_delayed_setup.py::AnAdmission.test_the_user_is_asked_only_for_sources_that_the_committed_requests_name` checks the
table with one view of six requests. Eight planted faults were all noticed, in the view and in `resolve`.

### Found on the way

Round spy-q40 found two more defects around a request's file, both on `665fa90888f3`. They need a file whose content doesn't
fit its name, for example one with conflict marks or edited by hand. Both are [repaired](#the-repair-a-requests-file-has-to-fit-its-name).

| In the file with the request's name | What happened |
|---|---|
| Another operation or a damaged file, before `submit` | `submit` accepted the job without a word and left the file. The commit then lacked the job's request, and `resolve` refused it until somebody replaced the file. [esc-690c8dc551074234a9b20f4f534e24e3](../regressions/esc-690c8dc551074234a9b20f4f534e24e3.json) |
| A JSON object that is no operation | `resolve` failed as a whole, so other requests got no answer either. [esc-7b9fd59a29b04835a096209489918b3e](../regressions/esc-7b9fd59a29b04835a096209489918b3e.json) |

`setup.py tasks` left an existing file by the same rule as `submit`.

### The repair: a request's file has to fit its name

Round spy-11, 26 December, on `35a039f0d151`. `submit` and `setup.py tasks` compare the file with its name before they write
anything. `submit` does so for each request of a job, also if a manifest or a job file names it by its key.

| In the file with the request's name | Before | Now |
|---|---|---|
| Another operation, a damaged file, a link or no operation, before `submit` | The job was written | Refused with the file's name, and nothing is written |
| The same, before `setup.py tasks` | The manifest was written | Refused with the file's name, and nothing is written |
| An object that is no operation, before `resolve` | An error, and nobody got an answer | The committed request is resolved, like for any damaged file. The others get their answer |

`resolve` reads the file here and at the commits of the jobs that ask. Both could end it.

These tests hold it, and each fails on `35a039f0d151`:

- `jobs/test_formats.py::Submission.test_no_job_is_written_while_another_file_has_its_requests_name`
- `jobs/test_batch.py::AManifestBecomesOrdinaryJobs.test_no_row_is_written_while_another_file_has_the_name_of_its_request`
- `jobs/test_setup_hardening.py::Hardening.test_tasks_writes_nothing_while_another_file_has_the_name_of_an_operation`
- `jobs/test_delayed_setup.py::RequestFiles.test_resolve_takes_what_is_no_operation_for_a_damaged_file_and_answers_the_other_requests`

None of them starts a process. `jobs/test_delayed_setup.py::RequestFiles.test_a_request_is_read_only_where_the_file_fits_its_name`
does the same for the [repair before](#the-repair-only-the-operation-that-the-key-names), because the quick run leaves out
the test with real commits on a busy machine. It fails on `665fa90888f3`. Thirty-two planted faults were all noticed.

`resubmit` still wrote its job without a look at the request's file, [until round spy-13](#a-job-that-is-submitted-again).

### A first job without its level

`submit` writes into a job the [format level](../../jobs/README.md#the-job-format-has-levels-and-the-runner-records-its-code)
that its request needs, so that a runner of an earlier line holds the job. It read that from the request's file, before it had
written the file. This is [esc-f307f6c4425d433093a700c1067986b3](../regressions/esc-f307f6c4425d433093a700c1067986b3.json).

Round spy-12, 27 December, on `889c62c7d877`. `submit` now also counts the operations that it was given.

| Made-up submission | Level before | Level now |
|---|---|---|
| Dry run or first job for a new request of level 7 | none | 7 |
| Second job for the same request | 7 | 7 |
| New requests of levels 4, 7 and 1, from a job whose own words need 5 | 5 | 7 |
| New request of level 12, from a job that names one of level 7 by its key | 7 | 12 |
| New request of level 1 | none | none |

`jobs/test_formats.py::Submission.test_the_first_job_for_a_new_request_states_the_level_that_the_request_needs` holds it, starts
no process and fails on `889c62c7d877`. Thirteen planted faults were all noticed.

If a job or a manifest names a request only by its key, the level comes from the request's file. While this checkout lacks the
file, that request adds no level to the job. This hasn't changed.

### A job that is submitted again

Round spy-13, 27 December, on `5d9aefbfafe7`. `resubmit` never looked at the file of a job's setup request. This is
[esc-67376e6586f142fab4e30129988b195f](../regressions/esc-67376e6586f142fab4e30129988b195f.json).

| The request's file in this checkout | Before | Now |
|---|---|---|
| Another operation or a damaged file | The new job was written, and its commit carried the wrong file. `resolve` wrote no resolution job for the request | Refused with the file's name, as in `submit`. Nothing is written |
| Missing | The same, although the old job's commit had the request. `resolve` doesn't ask a job that is superseded | The request is read at that commit, or at the one that the old job named, and written with the new job |
| Missing, and the old job stated no level or `--drop format` is used | The new job's level was too low, or there was none | The request's level counts |

It was the same for a row of a batch, and for a resolution job that runs at its own commit, such as after `--refresh-source`.
A resolution job that names another commit reads the request there and was never affected.

If the old job's commits lack the request too, nobody can know its level. The job is accepted and keeps the level that it
stated, as with a key alone in `submit`.

These tests hold it, and each fails on `5d9aefbfafe7`. Only the last one starts processes, for its real commits:

- `jobs/test_delayed_setup.py::SubmittedAgain.test_no_job_is_submitted_again_while_another_file_has_its_requests_name`
- `jobs/test_delayed_setup.py::SubmittedAgain.test_a_job_that_is_submitted_again_brings_its_lost_requests_along_and_states_their_level`
- `jobs/test_delayed_setup.py::SubmittedAgain.test_a_request_that_nobody_has_any_more_leaves_the_level_that_the_job_stated`
- `jobs/test_delayed_setup.py::AnAdmission.test_a_request_that_the_line_lost_is_read_at_the_commit_of_the_job_that_is_submitted_again`

Forty-one planted faults were all noticed, by these tests and by those of `submit`.

### Two more defects, only recorded

Round spy-13 found these. Both were repaired on the same day, the first one [in round spy-14](#a-job-that-names-a-commit-without-its-request)
and the second [in round ink-12](ink-12-job-names-results.md).

| What | What happens |
|---|---|
| `submit` or `resubmit` with `--revision`, and that commit lacks the job's request | The job is accepted. `resolve` reads the request at that commit, finds none and writes no resolution job. [esc-48f70e8fc80c4db7913d934bf350a7c4](../regressions/esc-48f70e8fc80c4db7913d934bf350a7c4.json) |
| `resubmit` twice within one second, for two jobs whose titles start with the same 40 characters | Both new jobs get the same name, and the second one replaces the first without a word. For a row of a batch `resubmit` refuses. [esc-b53e581f89734bd5be5160aa37231cc0](../regressions/esc-b53e581f89734bd5be5160aa37231cc0.json) |

### A job that names a commit without its request

Round spy-14, 27 December, on `7336d9fb0dd1`. `submit` and `resubmit` looked for a job's setup request only in this checkout.
`resolve` and a resolution job read it at the commit that the job names. This is
[esc-48f70e8fc80c4db7913d934bf350a7c4](../regressions/esc-48f70e8fc80c4db7913d934bf350a7c4.json).

| Under the request's name, the named commit has | Before | Now |
|---|---|---|
| The request, also in other words | The job is written, and `resolve` writes its resolution job | The same |
| Nothing, another operation or a damaged file | The job was written, and `resolve` wrote no resolution job for it. A resolution job that was submitted again failed at its first step | Refused with the commit and the request's name. Nothing is written |
| Nothing, because Git doesn't know the commit | The job was written, and the queue called it invalid | Refused in the same way, and the refusal says that there is no such commit |

It was the same with `--revision`, for a job from a file, for a row of a manifest, and for a row or a resolution job that keeps its
commit when it is submitted again. A job without a request can still name any commit.

Such a job wasn't always stuck. It runs if the request was answered for another job. Whether that has happened depends on the
machine and the day, so the commands refuse it all the same.

In made-up repositories with real Git, 60 of 96 combinations went wrong before. Exactly these are refused now, and the other 36 are
accepted as before.

The job still had a name that moves, such as `HEAD~1`, and once it was committed itself, the name could mean another commit. sp-r showed
this. [Round spy-q89 repaired it](#a-commit-that-moved-and-a-level-that-was-too-low).

These tests hold it, and each fails on `7336d9fb0dd1`. Only the last one starts processes, for its real commits:

- `jobs/test_formats.py::Submission.test_no_job_is_written_if_the_commit_that_it_names_lacks_its_request`
- `jobs/test_delayed_setup.py::SubmittedAgain.test_no_job_is_submitted_again_at_a_commit_that_lacks_its_request`
- `jobs/test_delayed_setup.py::AnAdmission.test_a_job_can_name_only_a_commit_that_holds_its_request`

Thirty-two planted faults were all noticed. Git is now asked for each row of a manifest that names a commit and has a request. A preview of
400 such rows took 3.8 s on a busy machine, and 0.6 s without a commit.

### A test that watched how a job is written

Round spy-15, 27 December, on `949b8b21a679`. `jobs/test_setup_hardening.py::Hardening.test_active_source_survives_resolution_and_resubmission`
checks that a resolution job runs at the newest commit that still asks for it, and that `resubmit` keeps this commit unless
`--refresh-source` is given. se-r saw it fail in the review of round set-q87. The commands were right and the test was out of date.
This is [esc-7a3f4bbccf804822845717b959d8138c](../regressions/esc-7a3f4bbccf804822845717b959d8138c.json).

A script repeated the old test's steps with made-up jobs:

| Code | What the old steps saw | The test now |
|---|---|---|
| `9580aaa65675`, before round ink-12 | `pipeline.write_json` got the right job | Passes |
| `18d08fce32ed`, round ink-12, landed at 05:12 UTC | Nothing, because `resubmit` writes with another function now | Passes |
| `871c066e19c9`, with round spy-14, landed at 05:45 UTC | A refusal, because `resubmit` now asks Git for the made-up commit | Passes |

Neither round noticed, because the quick run on this machine left the test out for its time, and neither named it.

The test now reads each new job from its file, whichever function writes it, and Git knows the made-up commits. It stays in one piece, so
the job that `resolve` really writes is the one that is submitted again. Most of its time went into loading `jsonschema` and into
disk syncs. Without them it is quick enough for the quick run.

Twelve faults went one at a time into a copy of the code, such as a lost, a wrong or a kept commit, and the test noticed each. In one
of them the job in memory was right and only the file lacked the commit. The old test couldn't have seen that. Two other ways to write
the same file leave it passing.

Four more tests replace `pipeline.write_json`. They cut off `submit --manifest` or collect what `resolve` writes, and both still use it.

### A commit that moved and a level that was too low

Round spy-q89, 27 December, on `73cb266d64bb`. sp-r found both in the review of round spy-14:

- `submit` and `resubmit` stored a named commit as it was typed, and the runner looked it up later. The job's own commit moves a branch on,
  so the job ran at another commit than the one that was checked. This is [esc-f7e765c55f094bc5a84078c2b8f9d4e5](../regressions/esc-f7e765c55f094bc5a84078c2b8f9d4e5.json).
- They looked for the level of a request only in this checkout. If only the named commit has the request, the job stated a level that was too low,
  and an older runner would have taken it. This is [esc-e964277f4c0444f39f69b82b204e38e0](../regressions/esc-e964277f4c0444f39f69b82b204e38e0.json).

Both commands now replace the name by the full ID first. The level, the look at the requests and the job's name follow from that commit.
Each request is read there once, for its level and to see that it is there. If Git can't read it, the job is refused.

A script tried seven ways to submit with seven kinds of names, in made-up repositories with real Git. The branch moved on afterwards:

| The commit is named by | Before | Now |
|---|---|---|
| Its full ID | Kept | Kept |
| A short ID or a tag | Kept, stored as it was typed | Kept, stored as the full ID |
| `main`, `HEAD`, `HEAD~1` or `main@{0}` | All 28 jobs ran at another commit | Kept, stored as the full ID |
| Something that is no commit, such as `nowhere` or `^main` | Refused only if the job has a request | Refused |

In the six cases where only the named commit had the request, the job stated level 1 instead of 7. Now it states 7.

A row's work includes the text that names its commit, and two rules follow:

- The same manifest gives the same jobs, also after the branch has moved. The commits that its names meant are kept in the batch's history
  before the first job is written, so a submission that is cut off goes on with them. A changed manifest is looked up again.
- Rows from before keep their text. Old code wrote the batches and the new one went on with them. A row whose text is unchanged gets the same
  answer as before, and only a job that is really new gets the full ID. Another name for the same commit no longer starts the work again.

A retry of an older row with a short ID gets a job with that short ID too. The row's registered work is a digest over this text, and with the
full ID the next retry would count as other work. A short ID doesn't move, so the job still runs at the same commit.

`resubmit` refuses a row or a resolution that was saved with a name that moves. Which commit it meant is for the submitter to say, so the
refusal has the choices and nothing is written. Saved jobs stay as they are.

`resolve` had neither fault. It writes full IDs, and a resolution job makes what its request needs with the code of its own commit.

These tests hold it, and each fails on `73cb266d64bb`. Only the last two start processes, for their real commits:

- `jobs/test_formats.py::Submission.test_a_job_keeps_the_commit_that_a_name_means_when_it_is_submitted`
- `jobs/test_formats.py::Submission.test_a_job_states_the_level_that_its_request_has_at_the_commit_that_it_names`
- `jobs/test_delayed_setup.py::SubmittedAgain.test_a_job_that_is_submitted_again_keeps_the_commit_that_a_name_means`
- `jobs/test_delayed_setup.py::SubmittedAgain.test_a_job_that_is_submitted_again_states_the_level_of_its_request_at_the_commit_that_it_names`
- `jobs/test_batch.py::WorkThatChangedAndWorkThatWasTriedAgain.test_a_row_keeps_its_commit_while_the_manifest_is_the_same`
- `jobs/test_batch.py::WorkThatChangedAndWorkThatWasTriedAgain.test_a_submission_that_was_cut_off_goes_on_with_the_commits_that_it_began_with`
- `jobs/test_delayed_setup.py::AnAdmission.test_the_line_moves_on_and_a_job_still_has_the_commit_that_was_looked_at`
- `jobs/test_delayed_setup.py::AnAdmission.test_the_line_moves_on_and_a_job_that_is_submitted_again_still_has_its_commit`

sp-r's review found three gaps in the first version, which never left the pair: the submission that is cut off, one failed read of Git that
gave a job too low a level, and an answer that lacked the commit of a row's newer job.

Forty-two planted faults were all noticed. A preview of 400 rows that each name a commit and a request takes 1.7 s in a small repository,
and took 2.5 s before.

## Planted faults

Each fault went alone into a copy of the code. The last column has the quick tests that the starting revision had for the same files.

| Part | Faults | Noticed by today's guard | Noticed by the quick tests from before |
|---|---|---|---|
| First pin of a shallow mirror | 9 | 9 | 6 |
| Setup wait, guard unchanged | 5 | 5 | 5 |
| Reports of a step | 8 | 8 | 2 |
| Home of a release match | 9 | 9 | 1 |
| Admission of a request | 14 | 14 | 2 |
| Two resolutions at once | 6 | 6 | 0 |

C6, C8 and R2 stay out of the count of escapes. Nothing shows that they were seen again after a handoff.

## Still open

| What | Owner | Record |
|---|---|---|
| A real setup gets its lock from the first pin of a shallow mirror | Next shallow-mirror setup watcher | [esc-9248288247824aef8feceefd20471776](../regressions/esc-9248288247824aef8feceefd20471776.json) |
| A real agent on Codex or Antigravity leaves its mark | Next Codex or Antigravity setup watcher | [esc-32a9bcd5969d46519d8e8411ee6a08fb](../regressions/esc-32a9bcd5969d46519d8e8411ee6a08fb.json) |
| Two jobs that are submitted again in one second can get one name | Job runner maintainer | [esc-b53e581f89734bd5be5160aa37231cc0](../regressions/esc-b53e581f89734bd5be5160aa37231cc0.json) |
| Two earlier tests of VF-133 run again | Integrated test operator | [esc-76957f5e1d654eaa966e70b12e7606eb](../regressions/esc-76957f5e1d654eaa966e70b12e7606eb.json) |

The slower tests did not run in this round. One exception was a mistake: the old test of the shallow mirror was started three times by its
name, 0.3 s each, to see where its time went. No project was fetched, and no run or job was started.
