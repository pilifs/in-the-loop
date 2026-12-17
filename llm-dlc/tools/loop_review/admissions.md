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

## Compare all start times

When would a collection requirement first preserve the proposed warning while still changing a recorded admission?
Use the same saved input and time receipt as above. The following commands also work with the standalone reader.

```sh
python3 "$tool" admissions "$out/jobs.loop" --collect-before all --allow verify \
  --time-review "$review" --cutovers \
  --expect fce4e077fc04a02c3206d5196502eb0a974fcf0ac689f1b2f98ae66f12512b46
python3 "$tool" admissions "$out/jobs.loop" --collect-before verify --allow verify \
  --time-review "$review" --cutovers --json \
  --expect 71f45d5949e1b059995f2b0cd23ecd6373712edfa2941aa65928cdf17fdf77fd
python3 "$tool" admissions "$out/jobs.loop" --collect-before verify --allow verify \
  --time-review "$review" --at 20261209-095619-verify-acls-and-hard-links-across-a-phys-05cceb202759 \
  --check --expect d42a41c2d91ced42ac6b0bd4a1ac9bba897c8e998295e75dc3b868bd8019b6ee
```

Each alternative starts at a different recorded instant. Tied jobs switch together.
The last column gives a job ID to pass to `--at` to inspect that alternative, as in the third command.
The first change in that comparison can occur much later than the switch.
An undated admission remains unknown and cannot supply a switch point.
An alternative can lose a time change even when it has no unexpected gate change.

The second command emits `factory-admission-cutovers/v1`.
Remove `cutoversSha256` and hash the [canonical encoding](sharing.md#what-is-bound) of the remaining object to check the pin.
It binds the parent report, cohort, policy, time receipt, coverage, violations and ordered summaries.
The 'passes' count includes dependent decisions. 'lost' counts reviewed time changes that no longer have supported admissions.
`--check` checks every alternative. Any violation always fails.
Use `--keep-job` to hold exceptions fixed across all alternatives.
Use a single comparison for automatic protection, a fixed start, a focused page or an export.

The [adapter](gates.py) uses the [compiled precedence rule](../../../engine/src/precedence.rs) when available.
The [v1 reader](admission.py) supplies the scheduler and reference identity bound in older reports and independently checks selected alternatives.
Both entry points refuse a replacement cycle, a non-integer attempt number or an invalid clock.
Both readers check the order of admission, start, finish and collection across missing intermediate clocks.
A timestamp must include its time zone and represent an exact microsecond. A pass that finished after admission cannot support a declaration even if execution started later.

## Which missing evidence could hide a surprise?

Suppose all jobs must wait for collection, and only verification jobs may change.
The [December import](#open-the-review) has five unexpected changes.
Which records would a reviewer need to retain to keep seeing those changes?
Use the saved input above, with the local command or the standalone reader.

```sh
python3 "$tool" admissions "$out/jobs.loop" --collect-before all --allow verify --losses result \
  --expect cc9526e445acc16df7f466d8289ab0e8381c3027de3e5c94fee4dc17aa2fecc1
python3 "$tool" admissions "$out/jobs.loop" --collect-before all --allow verify --losses result \
  --focus 20261214-210208-spring-04-batch-pin-pin-58372473 \
  --expect a072bc17d563a89eaf4d43638294ca14aa182e96931ac755ed508ffbf1917b40
python3 "$tool" admissions "$out/jobs.loop" --collect-before all --allow verify --losses index --json \
  --expect 13e2070525f3007ea8a999f8568ce7cda550609271d748e4c0f982c96ea20203
```

The first command hides one result at a time. It includes every consumer and every possible replacement on the lines they requested.
Jobs outside those lines that have no prerequisites cannot affect this comparison.
The second shows what happens when a single Spring preparation result loses support.
Eight admissions become unknown, including two previously classified as unexpected.
The third groups observations by shared result index. A second index that independently lists the same result still supports it.
Use `--focus verification/results/2026/12/05/index.json` to see the decisions affected by that specific loss.

Each simulation holds declarations, timestamps, policy, worker outcomes and any time comparison fixed.
It withholds the use of those results to justify admissions. A missing alternative may conceal another earlier pass, even when it was an unsuccessful replacement.
The affected admission and any other decision that loses sufficient evidence remain unknown.
An independent known blocker can still establish a dependent change.
A missing file in a fresh import can also remove a declaration. In that case use the [import rules](#review-an-incomplete-import).
No file is removed by a simulation.

Use a reconciled history without baseline violations. A fixed start and named exceptions are supported.
The command shows up to ten sources, ordered first by hidden surprises.
`--check` fails for an unexpected change in the original comparison, a hidden changed or dependent decision, or an unsupported time change in any selected scenario.
Use `--json` for all groups. The `factory-admission-losses/v1` digest covers the [canonical encoding](sharing.md#what-is-bound) after removing `lossesSha256`.
The full parent report digest and the simulation scope are included. Focusing on one source produces a separate digest.
Each row counts observations excluded in the relevant subset, matched gates and all comparison outcomes.
A focused report also gives individual differences, including a changed reason for an already unknown decision.

## Review an incomplete import

When the capture retains every declaration, the reader can attribute a missing index entry or result to a specific job.
The checkout and standalone reader both use the [factory layout](../../../verification/layout.py) to check job and receipt locators.
They check digest consistency across copies and count unmatched receipt and index pairs even when the import claims zero gaps.
They interpret locators as data. Verifying source bytes requires the Git import.
Such a job cannot establish its own admission. Its result becomes uncertain on every replacement line that contains it.
Even a later or unsuccessful replacement can matter once its result evidence is missing.
The reader keeps other observations and the original history digest.
A missing specification, a conflicting source, or a discrepancy between the count and identifiable gaps still stops the comparison.
A single missing declaration could introduce a substitute on any line.

The command prints a partial import warning. The page shows it beside the comparison, and the report and cutover JSON include `sourceGaps` and the sorted `incomplete` job IDs.
A partial comparison fails `--check` even when all observed changes are in scope.
It cannot generate `--protect-time` exceptions. The wider dependency review still requires the complete inventory.

## Evidence boundary

[Capture](admission_capture.py) reads explicit job prerequisites, replacement links and worker resources from the same reconciled records as the time review.
A local worker group hashes the machine label and PID.
It conveys neither an authenticated identity nor a unique slot.
The [inventory reader](runner_inventory.py) hashes paths, lengths and bytes at the runner revision under both recorded layouts without executing historical Python.
[Worker verification](worker_version.py) selects the scheduler and candidate digests from that inventory.
The capacity and time audit readers check their own subsets from the same representation.
A batch reads identical objects once while they fit in its local cache and verifies each supplied object against its Git identifier.
The runner digest remains SHA-256.
An unavailable or unmatched inventory, a different scheduler, a missing admission clock or an uncertain attempt leaves a gap.

The [engine](../../../engine/src/precedence/baseline.rs) checks a necessary condition at an observed admission.
On each declared line only one earlier success may be available. The check excludes every competing unknown or tied result.
Consequently a scheduler that prefers a pass must select the identified occurrence, even when two requirements overlap.
The [standalone reader](admission.py) independently calls the [runner’s scheduler](../../../jobs/scheduling.py) with just these earlier passes.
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

## Change the worker ceiling

Use the same private history from the example above.
The original runner had 13 slots.
Suppose the operator expects only test jobs to be affected by reducing that number.

```sh
python3 "$tool" workers "$out/jobs.loop" --limit 8 --allow test \
  --html "$out/workers.html" --package "$out/private-workers.zip" \
  --expect 75cf700383ec3fbe90fd89982bb15b8a0e4b50c4a5de954c7dcbd3c8e9607b74
python3 "$tool" workers "$out/jobs.loop" --limit 8 --allow test \
  --job 20261205-065203-formal-stream-baseli-monolith-units-separ-d830088a
python3 "$tool" workers "$out/jobs.loop" --limit 10 --allow test --check
```

Select **First conflict** in `workers.html`.
Within the job, choose **10** and **13** to keep that job in view as the comparison changes.
Its eight known peers establish a conflict at eight.
At ten, other workers may have held slots.
At thirteen, the limit is unchanged.
**First tie** opens an earlier group whose members cannot be individually identified as conflicting.
The private ZIP includes the full input, the report, the reader and one command per ceiling in the chart.
Compare the pins independently before depending on the result.

Each comparison changes only the worker-count ceiling at that admission.
The other jobs keep their recorded assignments.
`--limit` can tighten a runner's own limit and never increases it.
An early setup still has to leave the last worker for foreground work.
`--check` rejects an established conflict outside the declared purposes, including unavoidable changes within a tied group.
The worker report [keeps source gaps visible](capacity.md#read-an-incomplete-import) and `--check` fails on any such gap.
A baseline violation always fails the comparison.
Use `--json` to inspect every job and the groups.

New receipts give the active sequence numbers in the [runner’s own order](../../../jobs/worker_slots.py).
A missing peer receipt still occupies a slot if listed.
The reader rejects duplicate assignments and checks for backward clocks, vanished claims with later finishes and released claims that reappear.
The [occupancy ledger](../../../engine/README.md#establish-which-reservations-overlapped) carries the release bound through later claims even if an admission clock is missing.
For older receipts the [reader](workers.py) groups first attempts by machine label, PID, worker revision, code digest, isolation and budgets.
It assumes stable clocks and a unique runner within overlapping intervals of that group.
A peer must have started strictly before admission and finished strictly after the selected job started.
A missing interval, a timestamp tie or a release after finish can hide additional occupied slots.
The absence of a conflict cannot establish a spare slot.

For admissions in the same second, count only members which also started that second and finished later.
If three peers overlap and seven jobs start together, at least two of those seven have no slot under a ceiling of eight.
A group contributes only the excess beyond the ceiling and only when the peers alone do not already settle each member.
The minimum number of affected passes assumes every other result in the group took an excess slot first.
Individual outcomes for the unresolved group remain unknown.

## Check the bounds against generated schedules

The same reader includes a [seeded experiment](worker_simulation.py).
Run it in the checkout, or substitute `reader.pyz` for the tool after extracting the worker package.

```sh
python3 "$tool" simulate --seed 42 --runs 500 \
  --expect 5ee0681d09905f3cc337ab395a84fc2e13ce96528feb6c685fe07e582d49dc40
```

Each schedule admits 80 jobs to a pool of 3 to 16 workers.
About 18% request an extra free slot for foreground work.
The generator tracks starts and releases at subsecond precision and independently computes which claims would conflict with a tighter or equal limit.
It drops about 12% of receipts while leaving their slot usage intact.
The comparison with claim records must identify every retained conflict.
The comparison using only whole-second clocks must stay within the known conflicts, passes, changes outside scope and members of each tied group.
The command reports the first failing schedule and how to reproduce it.
The sample exercises the reader under missing evidence.
It supplies neither a theorem nor a measurement of real queue throughput.
