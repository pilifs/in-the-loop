# Run one changed request

The [sampling experiment](examples/test-sampling.json) starts stall checks on test jobs after 2% of their estimate, with a twelve-second floor.
This deliberately puts a short, repeatable test past the threshold.
The [original JVM schedule test](../../../verification/results/2026/12/09/20261209-042850-schedule-explorer-after-round-2-s-fixes-a3cc5589342d/result.json) took 47.715 seconds.
Starting checks at 12 seconds would have changed the worker request.
A recorded pass after 47 seconds cannot tell us how that worker would have responded.

## Verify the selection without dispatching

Run from a checkout with the source commits.
The command reproduces the complete review, reads the original command from Git and checks the [separate test job](../../../verification/jobs/2026/12/15/20261215-222714-loop-test-3987b37db0c948beb66b.json).

```sh
tool=llm-dlc/tools/loop.py
receipt=llm-dlc/tools/loop_review/examples/test-sampling.json
old=20261209-042850-schedule-explorer-after-round-2-s-fixes-a3cc5589342d
new=20261215-222714-loop-test-3987b37db0c948beb66b
python3 "$tool" branch "$receipt" --job "$old" --check-job "verification/jobs/2026/12/15/$new.json"
```

## Prepare a new branch

Select one intended changed worker request on a reproduced baseline.
For a numbered review, first [restore the proposal](sharing.md) to its original job identities.
Use a new file outside the repository.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/branch.XXXXXXXX")
python3 "$tool" branch "$receipt" --job "$old" --out "$work/test.json"
python3 jobs/pipeline.py submit --dry-run --from-file "$work/test.json"
```

The draft shows the script, resources, source, isolation and expected evidence.
Review that code and its dependencies before authorizing execution.
A local Git object can contain arbitrary code.
The network restriction still allows loopback and gives no assurance of file isolation.
The [job queue](../../../jobs/README.md) owns submission, admission, execution, attempts and collection.
When approved for an actual test, submit once with `python3 jobs/pipeline.py submit --from-file "$work/test.json"`, check the resulting job with `--check-job` and commit the job with the change.
The draft fixes one new ID.
If interrupted, check that ID in the queue before making another draft.

Only single-step generic test jobs with simple resource declarations and log-based test evidence are supported.
The reader refuses scoped jobs, resolution inputs, external dependencies declared through the queue and steps with their own network access.
The job binds the history, report and proposed request by digest.
The runner receives the same source commit, script and duration estimate with an explicit timeout.
The current runner ceiling still applies.
The branch requires at least one executed test, disables external networking and exports no file patch from the historical worktree.
Here the test writes `explore.log` in the worker tree and echoes it into the ordinary step log.
The collector leaves the current checkout's copy intact.
These differences and the new attempt matter when interpreting results.
The sample answers a question about a fresh execution, leaving historical outcomes and later queue effects open.
