# Run one changed request

The [sampling experiment](examples/test-sampling.json) starts stall checks on test jobs after 2% of their estimate, with a twelve-second floor.
The proposed threshold is deliberately below the recorded time of a short test.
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

## Bring an attempt back

The result on the collector’s line contains the exact job declaration.
The commit can be local before it is published.
Use `python3 jobs/pipeline.py view "$new"` to find the result commit when it is on a different line.
The following commands read that commit and the original input locally.
They run no test.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/return.XXXXXXXX")
commit=3222eda26bd2df7b7cf33c358efedc8488557ddf
pin=dfd63f2ea1687bc642da6dd84eac6b04a72b46c3c1d4c2774c875f150a45eab8
python3 "$tool" branch "$receipt" --job "$old" --result "$new" --rev "$commit" --out "$work/branch.loop"
python3 "$tool" verify "$receipt" --against-git --branch "$work/branch.loop" --expect-branch "$pin" --html "$work/branch.html"
```

The evidence checks pass even though the test job failed.
Adding `--check` returns 1 here.
The new step exited after 0.201 seconds, with one skip and no executed test.
The test reported no JDK with the debugger interface.
[Retry condition](../../loops/getintheloop-north-star-results.md#one-fresh-test-branch)

The checkout reconciles the original history, proposed rule, job declaration, collected attempt and result index.
It checks the command, source, requested resources, effective threshold, reported network isolation and absence of an output patch.
It requires the complete step log, checks its hash and applies the pipeline’s test reader again.
The [step reader](observation.py) requires an integer index, a finite nonnegative wall time and a Boolean overrun flag.
For a pass it also requires an integer zero exit and no stop reason.
An older clock can omit the stop and overrun fields. If present they must agree with the worker in value and type.
An interrupted generic test can report a missing exit or a stop at the ceiling or stall limit. It cannot supply a pass.
The same checks apply to prepared JUnit and JVM comparisons, which require a completed process for every step.
A checked log establishes what it reports. It cannot authenticate the worker.

For a private offline review take the original history, its receipt, the new observation and a trusted [reader](README.md#share-and-verify).
Use `verify HISTORY RECEIPT --branch FILE --expect-branch SHA256`.
Obtain the observation digest separately.
This checks the imported facts and binding to the original decision.
The original script and raw log stay behind. Source comparison requires `--against-git` in a checkout.
The HTML opens on that job. **Fresh branch** brings it back after browsing.
The parent report, open counts, saved receipt and exception proposals remain independent of the new evidence.

## Find the collector automatically

For a job already committed in this checkout or on the local writer line, replace `--rev COMMIT` with `--wait 0` to look up its recorded result once.
A positive value sets the polling deadline in seconds. A read already in progress can finish after that deadline.
For example, after [picking the detector](precision.md#test-one-request-in-a-pick), use the original job ID returned by submission.

```sh
python3 "$tool" branch "$out/signed.loop" --expect "$sha" --attempt 2 --pick "$pick" \
  --question "$question" --result "$job" --wait 600 --out "$out/branch.loop"
```

The [checkout reader](branch_result.py) checks the requested ID against a regenerated draft.
It compares committed declarations, rejects contradictory receipts and pins the commit that wrote the receipt.
The ordinary import then verifies the exact evidence at that revision.
`--rev` continues to work independently of the live queue, including for a result retained on another line.

When a matching job has finished in another workspace, a positive wait can send the [keeper](../../../jobs/README.md) one advisory collection timestamp.
The keeper retains control of collection. The command reads no staged output and never submits a job.
A timeout leaves the output path unused. Use `python3 jobs/pipeline.py status ID` to check progress before waiting again.
An unavailable queue view, a held or blocked job or an invalid receipt stops the wait.
A failed prepared JUnit test writes its observation and returns a nonzero status.
A JVM measurement requires its execution evidence even if the supplied test counts would pass.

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

## Return a prepared test to a signed review

The [smaller Tika edit](scope.md#change-the-fewest-requests) changes five requests.
Only one supplies the detector question.
In the [two-attempt experiment](../../loops/getintheloop-north-star-results.md#one-test-from-the-smaller-tika-edit), the first edit changes too many budgets and the second matches.
[Restore the original journal](reference.md) with `python3 llm-dlc/tools/loop.py review --example --save-journal signed.loop`.
Use a trusted checkout with the original Git objects and the private journal.
Verify the committed job without dispatching it.

```sh
tool=llm-dlc/tools/loop.py
sha=b8048171b0a902c162ee3d07ad2eada91fd11adef9c24b5ab8c44f6badf27f94
question='apache/tika#3543@-:detector'
job=20261216-091031-loop-test-639840d9f8cf3204a5ba
python3 "$tool" branch signed.loop --expect "$sha" --attempt 2 --question "$question" \
  --check-job "verification/jobs/2026/12/16/$job.json"
```

Use `--job` with the historical ID to select a specific input when several change behind the same question.
The [selection](prepared_test.py) requires a complete, matching review on the reference cohort and a test with a single known readiness producer.
Another upstream change, a phase fork or an unsupported preparation prevents branching.
The [draft](scope_branch.py) comes from local Git.
It checks the original logs, source revision and readiness operation.
It takes no command or candidate code from the journal.

For a new experiment, use `--out` with a fresh path outside the checkout in place of `--check-job`.
The draft requires the original bundle locally.
Review its commands, dependencies and resources and use the ordinary submission procedure above.
The job requests the reviewed time limit explicitly on all test steps.
It has a new ID and carries the journal, selected report, request, scope and prepared bundle digests.
It inherits no producer or batch identity and collects no output patch.
The worker still applies its own limits.

When the job is collected, locate its commit with `python3 jobs/pipeline.py view "$job"`.
Set `collector` to that commit and `work` to a fresh private folder outside the checkout.

```sh
python3 "$tool" branch signed.loop --expect "$sha" --attempt 2 --question "$question" \
  --result "$job" --rev "$collector" --out "$work/branch.loop"
```

The importer checks the exact job, result index, runner code digest, source and prepared bundle.
The [log reader](prepared_logs.py) requires complete step logs and checks each test summary against the worker’s JUnit counts and the prepared revisions.
The worker must report enforced network isolation and a closed repository door.
An incomplete test, missing report or unsupported log format cannot establish this comparison.

A teammate with a trusted reader, both private files and both digests can reopen the result offline.
Set `pin` to the observation digest printed during import.

```sh
python3 -I reader.pyz review signed.loop --expect "$sha" --attempt 2 \
  --branch branch.loop "$pin" --html checked.html
```

Switch implementations to see which one the test exercised.
The observation supplies projected counts, log paths and digests.
Recreate it from Git to check the underlying files.
The local witness covers only the source review.
The test reports a separate execution with an explicit threshold.
It cannot establish deployment, replace earlier worker responses or requalify any published question.

## Repeat a public JVM comparison

Keep the `factory-policy-review` capability on the branch job.
The [intake filter](../writer_projections.py) uses it to exclude a policy experiment
from project review even when its output lives under the original project’s `runs/` path.
A branch result cannot replace the published project verdict.

From a trusted checkout with the original worker sources and the December history,
[restore the Hop edit](forks.md#carry-a-proposal-into-the-next-review) or use the commands below.
Keep the files private. Verify the committed request without submitting it again.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/hop.XXXXXXXX")
sha=45fd5604a1f4fea7d8d1c87871bbe0e5f4ecd01905aea0c44f8ddc8fceab7ef4
python3 "$tool" review "$ex/hop-review.ref" --from-git --expect "$sha" \
  --expect-witness 4e2dc47f1b282744bfe9e35a2d9e62fab60aaab23328e3cf04aee2261a404ac9 \
  --save-journal "$out/hop.loop"
job=20261216-095836-loop-test-1d072be4ffd25eb87dfb
python3 "$tool" branch "$out/hop.loop" --expect "$sha" --question 'apache/hop#9538@-:legacy' \
  --check-job "verification/jobs/2026/12/16/$job.json"
```

The [project reader](project_branch.py) checks the published observations and controls against the plan, handoff, caller, launcher and ordered runtime.
It expands module declarations from the original readiness receipt where needed.
This path handles a single finite public comparison with one prepared input, unchanged artifacts, all claims linked and no reused measurements.
The original worker must have run with network isolation and a closed repository door.

For a different signed proposal replace `--check-job FILE` with `--out "$out/job.json"` to draft a separate test after checking local availability.
Review the original source before any submission.
The job keeps the original command, work key, any declared project inputs and the proposed threshold.
It requires three new files in its own run directory, with no registered case, batch or replacement.
The historical project review stays unchanged. An explicit threshold on one job does not deploy a policy.

A [full budget pick](consequences.md#measure-one-remaining-question) can also select an optional contract audit with file effects.
Use `consequences --branch` for its returned measurement.

### Check the four observations offline

```sh
python3 "$tool" review --example hop --html "$out/comparison.html"
```

In **Fresh JVM comparison**, open **legacy** or **factory** to see the original question.
**Original job** shows the input that changes under the proposed budget.
**Caller classes, runtime and worker receipts** gives the identities on each side.
The [standalone reader](reference.md#share-the-history-once) accepts the same command with `--basis history.loop inputs.loop`.
To inspect the original local witness separately, run the first command above with the reference file and no worker attachment.

A reviewer with the original Git objects and the collector commit can import the branch again.

```sh
collector=1522db0c2f6df92d7b787b7969302fa64d822bd1
pin=c64a61bb4c92b8c1ae56118470f2c1d5955741d8382f3421ff6051fd01283ec8
python3 "$tool" branch "$out/hop.loop" --expect "$sha" --question 'apache/hop#9538@-:legacy' \
  --result "$job" --rev "$collector" --out "$out/branch.loop"
python3 "$tool" review "$out/hop.loop" --expect "$sha" --attempt 1 \
  --branch "$out/branch.loop" "$pin" --html "$out/checked.html"
```

Keep `branch.loop` private. The `factory-jvm-comparison/v1` packet carries the original project review and the exact UTF-8 contents of three files for each execution.
It binds the declared attempt, proposed request, worker source, prepared bundle, threshold and collector digests like the JUnit branch.
Import checks the job declarations, result inventories, runner records, JDK, network isolation and complete log digests in Git.

The [offline reader](jvm_comparison.py) checks the original published bytes against the signed registration.
Each side needs one execution row and one observation per claim, control included.
They must agree on the typed value.
The worker must have measured both sides itself.
The reader checks classpath order and hashes against each runtime, then compares handoffs, deployments, registered inputs, launcher, caller classes, JDK and runtime across the two executions.
A changed context leaves the values incomparable. A different outcome on comparable inputs is a difference even if both match a broad prediction.
Both conditions yield a nonzero exit with the evidence still available for inspection.
An invalid packet fails verification.

The source witness covers the policy comparison only.
The separate packet is an unsigned worker import and requires a digest from a trusted source.
Passing checks establish what the two records say on the measured calls.
The reader leaves the changed historical request open and never updates project verdicts or predicts when a worker would have stalled.

### Check the decision on the new branch

A JVM branch can now answer a finite question on its own evidence.
For Hop, run the following command in the checkout or add the same private basis to the standalone reader.

```sh
python3 llm-dlc/tools/loop.py review --example hop --html hop.html \
  --expect-replay 0df7a557e4d9a2e536a8b8591dec11a3689c14f7f3edd9a0275f607686f43871
```

The [detector example](precision.md#reproduce-the-six-detector-and-resource-readings) accepts the same option with
`3b627519b89d690e3c6f679796ef67e4b5a7779f1d47c767e8b68638710691bb`.
The **Finite branch review** shows the registered predictions, both grades, the control and the separate decision for each question.
Open **What if one reading were missing?** to see which decisions actually depend on that reading.
The reader reruns the rule once per omission. These are simulations. No historical value fills the hole.

The [reader](jvm_replay.py) checks admission, task, JDK, revisions, prepared input and setup receipt.
Each linked question must depend directly on that unaffected setup and the selected measurement alone.
It rebuilds the original grades and reproduces every published finite verdict before grading the new calls.
It accepts string returns, exceptions and registered substring checks.
The prediction recorded by the worker has to agree with the reader.
A changed caller, an unsupported binding, a changed exception context or another dependency can withhold this assessment.
A contradictory registration or baseline fails verification.

The [pinned copy](finite_v1.py) of the [project publisher’s rule](../finite_review.py) requires matching observations on both revisions of the named control.
A contradiction can refute a return prediction only with an independent control whose prediction stays unchanged.
Other mismatches can leave a question open. Matching a finite prediction says nothing about other inputs.
The [Tika example](precision.md#test-one-request-in-a-pick) also checks the unlinked packaged resource control.
Its failure reopens the detector even if both detector readings still match.

Use `--json` for the full record under `branch.comparison.replay` or `observation.comparison.replay` for a pick.
The SHA-256 covers the canonical `factory-finite-replay/v1` object including worker packet digest, separate request identities,
decision rule and reader digests, setup job, question indices, grades, verdicts and omission simulations.
Obtain it independently. A different digest fails before the reader writes the page.
A withheld assessment or different comparable observation also returns nonzero and leaves its explanation available.
The counts of answered questions refer to this new worker experiment alone.
No model continuation, scheduling effect, production deployment or project publication follows.
