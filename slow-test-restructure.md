# Restructure slow tests

Keep a slow test when it catches a meaningful failure that a faster check misses.
Before changing a group, describe that failure and the observable result that would reveal it.
Work by component so a single fix can remove repeated setup from several cases.

## Decisions

| What we find | What to do |
| --- | --- |
| A duplicate or retired expectation | Identify the faster check or the decision that retired the requirement. Remove only the redundant part. |
| A decision hidden behind processes or storage | Read facts once. Give the production rule plain inputs and check its decision and intended effects in process. |
| Useful but expensive preparation | Use a small, deterministic input or a narrow substitute. Reuse immutable bytes and isolate mutable state. |
| An effect only the real dependency can demonstrate | Keep an independently selectable check for the actual effect. Examples include Git ancestry, concurrent writers, subprocess termination and JVM execution. |
| A failure, unstable result or uncertain overlap | Preserve the first failure and head. Resolve the contract before removing coverage. |

Prefer a concrete fixture or a small interface over an unrestricted mock. Keep the decision under
test real. Share the expectations between the mock and real paths, give each a distinct test
identity and make it clear which ran. Preserve existing guard identities on the real checks.
A mock result cannot certify a real effect. Keep the real path available on demand while we
learn how often it adds information. No recurring schedule or change to the quick threshold.

## A and B · Repair the baseline

The [audit repairs](llm-dlc/loops/slow-audit-results.md) cover timing history, JVM startup,
outdated fixtures and action references, concurrent delivery and historical readers.
A fresh job-start history comparison remains open. The recorded ITL decisions agreed.

## C · Reduce repeated setup

| Stream | Fast path | Real path to preserve |
| --- | --- | --- |
| Job reporting and scheduling | Feed submitted dates and job states to production renderers. Use a small history for missing, failed and completed dependencies. | Check the fields through the commands and freeze the source at the first qualifying Git tree, including a merge. |
| Writer staging and recovery | Supply pinned receipts, retained bytes and patches locally. Exercise conflicts, missing inputs, wrong bytes and recovery. | Check the admitted revision, real export and staged model reuse through the writer. |
| Migration rehearsals | Move a tiny package. Check import identity, references that need edits and refusal of unsafe destinations. | Keep the rehearsal on the actual source tree available before a folder move. |
| Pelican review | Give Pact checks small deterministic inputs where they can avoid rebuilding the prior rounds. | Preserve fresh generation, decoding and reopening with the existing offline responder. |

Keep Java class origins, Pairs journal contention and launcher kill checks on their real
boundaries. Treat the two fixture modes as one delivery per stream. Compare outcomes, count
external calls or setup work avoided and record first-attempt timings with fixture costs.
Compare like scopes and report host or workload differences. Parallel test durations overlap.

### Select mock or real

Each check has two names. The [strategy](llm-dlc/regressions/strategies/slow-test-restructure.json)
pairs a fast test with its real counterpart and explains the extra coverage. List the pairs
with `python3 factory test strategy slow-test-restructure --full`. Separate names keep the
timings and guard evidence separate. A mock pass cannot close a real guard.

For an individual comparison from the repository root, choose one of these commands.
Both check the dates in the view, status and two report formats.

```sh
PYTHONPATH=jobs python3 -m unittest -v test_view.AJobsSubmissionTime.test_mock_submission_dates
PYTHONPATH=jobs python3 -m unittest -v test_view.AJobsSubmissionTime.test_is_beside_its_id_in_the_view_the_status_and_the_report
```

For a local check of a stream, use the corresponding line below. To select a real case,
drop `-k .test_mock_` and append a dot and the strategy's alternative `Class.method`
to the module. For example, `test_pact.Pact.test_replay_and_reopen` builds the earlier
studies once with the offline responder. Neither path calls a live provider.

```sh
PYTHONPATH=jobs python3 -m unittest -v -k .test_mock_ test_view
PYTHONPATH=llm-dlc/tools python3 -m unittest -v -k .test_mock_ test_writer_staging
PYTHONPATH=.:factory python3 -m unittest -v -k .test_mock_ factory.test_layout
PYTHONPATH=loops/pelican-swarm-benchmark python3 -m unittest -v -k .test_mock_ test_pact
```

These are individual developer checks. Use the [test procedure](llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
for assignments and recorded checks. Quick-only assignments use the runner exclusively.
The normal quick selector still uses measured time, edits and sampling. The full suite
still includes the real tests. No schedule for additional real runs has been set.

### C results · 1 January 2027

At `ecd94d0b6513`, all ten fast checks passed. For two checks the same run also exercised
the real dependency. The job paths share the date assertions. The writer paths compare the
exact set of output files, their bytes and their origins.

| Check | Fast test bodies | Real test body in this run | Work avoided on the fast path |
| --- | ---: | ---: | --- |
| Submission dates | 2.4 ms | 7.15 s | Submitting, committing, running and collecting two jobs and starting each reporting command |
| First qualifying source | 0.9 ms | Deferred | Creating a Git history for two job formats and querying the runner |
| Output recovery | 25 ms | 6.94 s | Preparing writer commits and a downstream export. Local patching and digest checks still run. |
| Review identity | 2 ms | Deferred | Rebuilding a model to reject a mismatched job, receipt or commit |
| Folder move | 111 ms | Deferred | Copying the whole checkout. A four-file repository still runs Git and both import orders. |
| Pact, five checks | 30 ms | Deferred | Rebuilding the earlier studies and generating ten seats of replies |

The Pact file took 0.44 s including startup. A different workload in the original audit took
72.85 s for the real file, with only 1.48 s in the test bodies. That audit used 14 Python
workers. The [A and B run](llm-dlc/loops/slow-audit-results.md) used seven and recorded
2.91 s for the real source selection, 14.55 s for the checkout move and 13.17 s for model reuse.
These older measurements describe the cost of distinct checks. The savings for the full
slower suite remain unknown.

The seven-worker quick run `b88dc3a33a8d443a9f41b388f602e790` from `88f3584fa0e7`
passed 355 targets on the first attempt. It executed 4,082 tests, skipped 13 and matched
288 saved replays. Of 50 distinct linked guard tests, 33 ran, 16 were filtered by time and
one file was outside the selection. No full slower run or recorded history comparison was
requested. No real case was removed in C. Checks deferred in this run include actual Git history
selection, the five-conflict export, staged model reuse, the full move and fresh generation
of the offline Pact study. Revisit their frequency after a comparable integrated run.

## D and E · Follow the evidence

Next, examine review and queue transitions, writer publication, runtime controls and campaign
integration. Start with costly groups that repeatedly prepare the same state. Then review the
remaining older tests in descending order of recurring cost. Prioritize checks linked to previous
defects. Keep uncertain cases until a controlled comparison settles them.

## Stopping point

For each stream, record what the fast path covers, what still needs a real dependency and how
to select each. Verify a real counterexample or an independent negative control. Follow the
[replacement procedure](lib/README.md#replace-a-test-by-a-replay) when retiring tests. Keep the
[test register](lib/README.md#writing-a-test), guard links and replay explanations current.
Run focused checks and one final quick series per delivery. The user decides when to compare
the full slower suite on the integrated line.
