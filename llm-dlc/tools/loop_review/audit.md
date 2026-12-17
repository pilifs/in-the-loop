# Did collected jobs follow the reviewed rule?

A source review asks what a change would do on earlier inputs.
A runner audit asks whether later receipts with the selected rule files agree with that review.
It can show where an input first reached a rule without an example in the reviewed jobs.
[Results from four disposable runner versions](../../loops/getintheloop-north-star-results.md#when-the-next-job-was-missing-from-the-review)

## Try a real discrepancy in one call

The [small case](examples/unseen-budget.call) came from a deliberately incorrect edit in a disposable checkout.
For a test estimated at 3,599 seconds, the warning-only proposal should have left the budget at 14,396 seconds.
The worker reported 60.
Check the local runner on this one input with no history import or worker launch.

```sh
tool=llm-dlc/tools/loop.py
python3 "$tool" check-call llm-dlc/tools/loop_review/examples/unseen-budget.call \
  --expect 474485ccff4cff229592fe2de0c4e4fd9f1d89c09c8578738811afcbb625492d
```

The original checkout and the corrected warning rule both return 14,396.
This check is specific to the warning-only proposal.
The [combined budget policy](combine.md) intentionally changes that answer.
Use a trusted checkout or a trusted reader built with the selected code.
The case supplies data only.
It identifies its review, selected program, collection, receipt and reported runner.
The pin covers a regression expectation. Rebuilding it from the collection checks its provenance.

## Collect and compare

Start with a [signed source review](proposal.md), its separately obtained file digest and a local commit containing the job results.
Give `--rev` that commit's full Git ID.
Use `--repo PATH` to read a different local checkout.
The command reads local Git objects and never loads Python from that tree.

```sh
python3 "$tool" audit-runner "$review" --expect "$sha" --attempt 3 \
  --rev "$collected" --save "$work/collection.loop"
```

The selection must have passed its source review.
For a repair the [additional comparison](repair.md#check-the-next-collection) requires new receipts for the corrected calls and supports `--html`.
For a combined review, select an attempt that preserved the reviewed warning changes and retained budget changes.
Named job exceptions cannot generalize to new jobs.
The audit checks the whole visible cohort in job ID order.
Each job has one outcome.

| Outcome | Evidence |
|---|---|
| Matched | The reported runner inventory and both rule sources match, and the checked decisions agree. |
| Conflict | A contradiction in the records or a decision outside the declaration. Subsequent decisions receive no credit. |
| Outside | An earlier runner without the purpose rules or a different pair of rule files. |
| Unknown | A receipt, source, supported caller or necessary observation is missing. |

A conflict, a source gap or zero matches returns 1.
With `--require-all` any job outside the matched group returns 1.
Use `--job ID` for the checks and sources at one job.
The selected job must also match for a zero exit.
Use `--json` for the whole report.

## Repeat offline

Use the reported **collection SHA-256** from a trusted source.
A [standalone reader](README.md#share-and-verify) supports the same checks with networking disabled.
Keep the collection private. It contains real job IDs, evidence locations and times.
An offline match establishes consistency with the pinned import.
Missing receipt detail leaves a job unknown. If present, the detail must contain Boolean flags, a nonnegative integer skip count and a list of warning digests.
When the receipt claims ordered positions, each gap up to the last retained step must fit within that count.
Use both `--collection` and `--rev` in the checkout to check its contents against local Git.

```sh
python3 -I reader.pyz audit-runner "$review" --expect "$sha" --attempt 3 \
  --collection "$work/collection.loop" --pin "$collection_sha"
```

To retain the first conflicting budget, step limit or warning, add `--save-call "$work/failure.call"`.
The audit still fails.
If an earlier problem is outside those three rules, select an eligible conflict with `--job ID`.
Keep the reported call digest separately and pass it to `check-call` as above.
An incomplete receipt, changed runner digest or missing clock cannot be made into a rule example.
For a discrepancy in a single source review, [carry the collected inputs into the next review](repair.md).

## Limits of attribution

The [importer](audit_capture.py) reconciles the collected inputs and reads each reported **runner commit**.
The job source commit identifies the work being done.
The importer reconstructs the runner inventory there and records digests of the caller and two time modules.
It checks the preparation and interpretation records, the embedded specification including numeric types, the sequence of steps and digests of duration warnings.
It retains no scripts or diagnostic text.
The [reader](audit_runner.py) recognizes the caller with normalized step inputs and the direct zero limit for an explicit duration such as `0s`.
The rule receives no step call in that case.
The optional [stall preview](progress.md) uses another recognized caller with the same inputs and live stop authority.
The audit checks the live rule in both cases.
An unrecognized caller needs a separate assessment of its argument, journal and reporting conventions.

The reader replays the budget, each executed step limit and each complete sampling journal.
Only then does it recompute the ratio from the step clocks and compare the warning and its exact message.
A call seen on a reviewed job links to a numbered example with the same typed arguments or to a later receipt included in a repair.
For a new call the declaration supplies the expectation.
Generated controls stay outside this historical count.
Even for a matching call the new worker result stands on its own.
A local source match cannot prove which bytes a worker ran, authenticate the worker or supply outcomes for earlier changed requests.
