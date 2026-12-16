# Review a fix on the job that exposed it

A new worker receipt can contradict a rule that matched an entire review.
Keep the earlier review intact.
Give the next reviewer both the original comparison and the first unsupported decision on the new job.
[The 60-second fault](../../loops/getintheloop-north-star-results.md#the-missed-input-in-the-next-review) is an example.

## The eight-job example

[Open the offline walkthrough](README.md#try-an-offline-review) to see the difference between a rule answering correctly and a worker reporting that answer.
The example came from a disposable repository with the factory's real pipeline.
A short test took 1.60 times its one-second estimate.
Three drafts all add a warning for test jobs over 1.25 times the estimate.
The first also introduced two mistakes, both returning 60 seconds.
The next fixed only job budgets. The last also fixed the explicit step limit.

The [journal](examples/repair/correction.loop) contains the signed one-job review, the first five collected receipts and the three witnessed attempts.
The [seven-job collection](examples/repair/partial.loop) contains two jobs on the corrected runner.
The [eighth job](examples/repair/complete.loop) exercises the remaining step.
All eight jobs passed with their respective limits.
The example contains test inputs, time-rule sources, signatures and projected observations from these fixtures.
The review keys are local, and the collection pins identify the included observations.
This example starts with one job. The [larger comparison](../../loops/getintheloop-north-star-results.md#which-corrections-did-a-worker-actually-report) starts with 4,031.

To verify the two stages separately, run these commands in the checkout.
The first audit exits 1 for the missing step.
The second exits 0.

```sh
demo=llm-dlc/tools/loop_review/examples/repair
pin=a10bb30a49835d8ee68bf84369ab46167419baa17610f73d05d3333eaf785697
python3 llm-dlc/tools/loop.py audit-runner "$demo/correction.loop" --expect "$pin" --attempt 3 \
  --collection "$demo/partial.loop" --pin 4f00b0e775388763638e9d528e43a55d7c004177643171cb51a3d357777c9499
python3 llm-dlc/tools/loop.py audit-runner "$demo/correction.loop" --expect "$pin" --attempt 3 \
  --collection "$demo/complete.loop" --pin d70daea72d68974989bfcf116cf5cae16df4e9b2958698d55375117fba5144bf
```

## Compare the two implementations

Start with a [single source review](proposal.md) and a [collection from the runner audit](audit.md).
Use their separately obtained file and collection digests.
The selected parent attempt must have passed its review.
At least one receipt must contradict a budget, step limit or warning for that exact runner.
If another conflict, such as an inconsistent runner inventory, cannot be explained by a rule call, resolve that first.
Changing the declaration is a separate proposal.

Use trusted local files for the two implementations.
Omit the first candidate to check the fix alone.
With no candidates the writer tests the current checkout.

```sh
tool=llm-dlc/tools/loop.py
python3 "$tool" repair "$parent" --expect "$parent_sha" --attempt "$number" \
  --collection "$collection" --pin "$collection_sha" \
  --candidate "$previous" jobs/timeout_policy.py \
  --candidate "$correction" jobs/timeout_policy.py --out "$work/repair.loop"
```

The writer registers both candidates in order before asking either one a question.
It never runs the sources inside the earlier review.
As with `propose`, `--check` asks the writer to require every attempt to pass.
Use a separate verification command to check a selected correction.

**Keep the output private.**
It includes the entire earlier journal, local Python sources, collection, actual later job IDs, receipt locations, and new signed exchanges.
Review disclosure before copying even the HTML.
The reader can verify the import, parent, audit and all new responses offline.
It needs a trusted reader and the new review file's SHA-256.

```sh
python3 "$tool" review "$work/repair.loop" --expect "$repair_sha" --attempt 2 --html "$work/repair.html"
```

The later receipts appear above the original historical counts.
Switch attempts to see the exact call, worker answer, declaration, new answer and diff from the audited version.
A correction must satisfy both comparisons, including the generated controls.
A fixed call says nothing about whether the corrected job would finish.

## Which observations count

The registration in `factory-runner-repair/v1` embeds the complete parent review with its pin and selection, the collected projection with its pin, and one to six source pairs.
The [reader](repair.py) derives the expectations from the verified audit.
The same local witness format covers the three rounds and final report digest.

* Every matching receipt contributes all its normalized calls. Every conflicting receipt contributes calls through its first discrepancy.
  Other versions, missing evidence and gaps stay visible separately.
* The candidate sees only the deduplicated typed inputs from the historical comparison, generated controls and these receipts.
  Identical inputs in different groups share one answer.
  A recorded job that previously used the input is linked when available.
* The step questions require the same budget including its numeric type.
  Sibling step limits are batched, but a different step ends credit for subsequent calls on that job.
  A warning behind a changed request stays open even if another job asked the same question.
  An explicit zero that bypassed the step function contributes no step call.
* The first wrong answer must meet the declaration and any exact answer witnessed earlier.
  A previously matching answer must retain its type and value.
  No time or CPU observation from a changed request becomes evidence for a new execution.

## Keep the correction

Use `draft-patch` from either the original checkout or the audited version with its matching regression.
The writer rebuilds the original import and checks the later collection against local Git at the recorded revision.
Use `--repo PATH` if that collection lives in a separate repository.
For a hand-written fix, pass the trusted files with `--runner-time` and `--timeout-policy` as needed.
For a generated edit the local template can supply them.

```sh
python3 "$tool" draft-patch "$work/repair.loop" --expect "$repair_sha" --attempt 2 \
  --runner-time "$correction" --out "$work/repair.patch"
git apply --check "$work/repair.patch"
```

Inspect the patch before applying it.
The [regression](../test_runner_history.py) reopens selected historical receipts and repeats the later calls without access to the original collection.
The case retains those inputs, expectations and receipt digests.
Verifying their provenance requires the signed review and the original collection repository.

## Check the next collection

A repaired rule may pass on every known input while the replacement worker never sees the difficult one.
Give `audit-runner` the repair file and the attempt that passed.
Select a collection containing the original evidence and later results.
With `--rev`, both collections must reproduce from local Git.

```sh
python3 "$tool" audit-runner "$work/repair.loop" --expect "$repair_sha" --attempt 2 \
  --rev "$later" --save "$work/after.loop" --html "$work/worker.html"
```

Repeat with a trusted standalone reader and the new collection digest.

```sh
python3 -I reader.pyz audit-runner repair.loop --expect "$repair_sha" --attempt 2 \
  --collection after.loop --pin "$after_sha" --html checked.html
```

For a repair the audit also requires the following evidence.

* Each earlier checked job must remain present with the same job and result sources, time observations, runner inventory and receipt details.
  The daily index can grow.
* Each **distinct typed input** at a discrepancy needs a matching call with the exact witnessed answer on an additional job.
  Its ID and result digest must be absent from the earlier collection.
  The receipt must be unique in the new collection.
  The whole job must match the selected source and pass the ordinary audit checks.
  Two jobs that exposed the same wrong call need one new example of that call.
* A changed earlier receipt, an unobserved input, a new audit conflict or a source gap leaves the check unsuccessful.
  The normal `--require-all` option also rejects other versions and unknown jobs.

The HTML follows each original discrepancy to the new evidence on the audited attempt.
The JSON `followup` field gives the same comparison, with a digest of the underlying audit before the follow-up is attached.
The follow-up verdict includes any required job and the `--require-all` selection.
The page and JSON identify unmet conditions even when every corrected call has an example.
The second collection has its own pin and stays outside the earlier witness signature.
A distinct example establishes agreement on that call alone.
It cannot establish timing relative to the review, prove that the worker ran independently or supply the old job's outcome under a corrected request.
[Results on seven disposable jobs](../../loops/getintheloop-north-star-results.md#which-corrections-did-a-worker-actually-report)
