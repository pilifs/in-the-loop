# When may a job use an earlier pass?

A job can start on a staged prerequisite before the collector records it.
Consider waiting for collection and changing the duration warning on verification jobs.
The storage job’s proposed warning needs its recorded step time.
Can we still use that observation?

## Open the review

Use a full local clone with the two commits and the annotated promotion tag.
Python 3.11 or later suffices.
The input is private.
No command below changes the runner, starts a job or publishes anything.

```sh
tool=llm-dlc/tools/loop.py
review=llm-dlc/tools/loop_review/examples/verify-only.json
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/admissions.XXXXXXXX")
focus=20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41
python3 "$tool" admissions --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9 \
  --promotion 76d884bd406166511ed44d3416df8898fc43b37b \
  --collect-before all --allow verify --time-review "$review" --focus "$focus" \
  --save "$out/jobs.loop" --html "$out/review.html" --package "$out/private-admissions.zip"
```

Open `review.html`.
**First change** opens the earliest affected admission with sufficient evidence.
**Blocked time change** returns to the storage job.
Follow either of the two **Blocked by** links, then its own prerequisite.
That earlier job started 45 seconds before its prerequisite was collected.
Select **Start at blocked time change** to apply the proposal from the storage job’s own admission second.
An additional 30-second separation now matters.

**Verify only** removes the out-of-scope changes.
The warning is still unsupported.
**Verify only + protect** shows the two exceptions needed for that observation.
Click either exception to inspect the underlying times.
Expand the evidence to see the brief’s queue events, job revision, local worker, attempt and collection.
The promotion check uses the [local tag and tree](published.py).
It cannot establish the state of a remote.

## Reproduce or change the proposal

```sh
python3 "$tool" admissions "$out/jobs.loop"
python3 "$tool" admissions "$out/jobs.loop" --collect-before verify --allow verify \
  --time-review "$review" --protect-time --check \
  --expect 560099043d575e173114dbe49adcbe242e43fc7f9f356a07fc7fdeb26a361394
```

* `--collect-before` selects the consumer purpose that must wait for its prerequisites to be collected.
  `--allow` declares intended changes separately.
  Repeat it to include another purpose.
  `--at JOB` begins at that admission, including ties.
  `--keep-job JOB` retains the original gate for one consumer.
* `--time-review` checks a complete time review on the same inputs, including its parent.
  A changed worker request loses its original result downstream.
  A warning-only change can use the old result if its admission is preserved.
  `--protect-time` follows the providers of every changed time decision in the consumer set.
  Each late collection on a required path forces an exception at that consumer.
  The reader replays the resulting exceptions together and refuses if any time change still lacks support.
  Exceptions concern only the collection requirement.
* `--json` gives every consumer and the relevant providers.
  A recorded contradiction fails the command.
  `--check` also fails on surprises in either proposal or a time change without a supported gate in the consumer set.
  Missing evidence remains visible on success.

To reproduce elsewhere, extract the private ZIP and run the commands in its README with a trusted reader.
Each command checks the corresponding full report digest.
Obtain that digest independently, or repeat the Git import to compare.
The ZIP includes the reader, all job IDs, queue links, observations and any selected time receipt.
It is unsigned.
A reviewer who cannot access these records should use a [numbered time review](sharing.md) instead.

## Evidence boundary

[Capture](admission_capture.py) reads explicit job prerequisites, replacement links and worker resources from the same reconciled records as the time review.
A local worker group hashes the machine label and PID.
It conveys neither an authenticated identity nor a unique slot.
[Worker verification](worker_version.py) hashes paths and bytes from the runner revision under the two recorded file inventories without executing historical Python.
An unavailable or unmatched inventory, a different scheduler, a missing admission clock or an uncertain attempt leaves a gap.

The [reader](admission.py) checks a necessary condition at an observed admission.
It calls the [runner’s scheduler](../../../jobs/scheduling.py) with only unambiguous earlier passes in the declared replacement chains.
A later pass, including the consumer’s own, cannot justify that admission.
A finish in the admission second has uncertain order.
The collection proposal also leaves same-second collection unresolved.
A finish alone does not establish the instant the runner could see the staged result.
The comparison cannot reconstruct an earlier poll from these times.

The cohort is every job with an explicit job prerequisite, including jobs with additional readiness requirements.
The count of other jobs is available from the full capture.
Readiness, resource availability, queue order and unrelated work are held fixed.
After a gate diverges, its dependent jobs cannot reuse that pass.
The time between admission and collection describes the old run.
It cannot predict a delay, a retry, a later admission or its outcome.
