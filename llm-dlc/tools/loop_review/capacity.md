# Which runner limit changes a start?

Suppose the factory had eight workers, twelve CPUs and 48 GiB of memory available to the local runner.
A reviewer expects only tests to be affected.
[The first identifiable conflict](../../../verification/results/2026/12/04/20261204-232122-resolve-ff9c63192d48-p18-reactor-4440-bu/result.json) is a resolution job.
Four workers and 33 GiB suffice for the visible reservations.
They need **14 CPUs**.

## Reproduce the comparison

Use a full local checkout with Python 3.11 or later.
Keep the outputs private.
The import reads local Git and checks the versions behind the receipts.
No command here changes the runner, starts a job or publishes evidence.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/capacity.XXXXXXXX")
python3 "$tool" capacity --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9 \
  --require-source --workers 8 --cpus 12 --memory-gib 48 --allow test \
  --save "$out/jobs.loop" --html "$out/review.html" --package "$out/private-capacity.zip" \
  --expect 1152c6687009e8497cd53b963b238226d4327a25ad63a6c39456d13e95386a7c
```

In `review.html`, select **First conflict**.
Expand any of the three overlapping jobs to see the clocks and charges behind the CPU total.
Select **Restore CPU** and keep that job in view.
The individual result becomes unknown.
The missing reservations could still have consumed the remaining room.
Select **Original** to see the unchanged limits.
A job ID after `#` opens its evidence directly.

**First tie** shows ten jobs that entered in one second.
Their original order is unknown.
The worker limit by itself excludes at least two.
With twelve CPUs at least four cannot fit, including at least three historical passes.
**Multiple** filters the individual conflicts that exceed more than one resource.
**Observed peaks** takes the largest visible demand in each dimension, including groups.
These numbers can underestimate the actual need.
Zero established conflicts at those limits leaves every tighter, incompletely observed decision open.

```sh
python3 "$tool" capacity "$out/jobs.loop" --require-source --cpus 12 --memory-gib 48 --workers 8 \
  --allow test --job 20261204-232122-resolve-ff9c63192d48-p18-reactor-4440-bu
python3 "$tool" capacity "$out/jobs.loop" --require-source --workers 8 --memory-gib 48 --allow test --check
```

The second command exits 1.
Restoring the CPU limit still leaves changes outside test jobs.
Each supplied ceiling only tightens the corresponding original limit.
Omit all three to check the original observations.
`--allow` declares the expected changed purposes.
`--check` fails on established out-of-scope changes including those in simultaneous groups.
A baseline contradiction always fails.
Use `--json` to see every row, the group bounds and the evidence counts.

The ZIP contains names, timings, reader code, the entire private history and a command per comparison.
Run commands with a trusted reader and an independent report pin after extracting the folder.
The portable reader needs only Python’s standard library.
It checks the history digest and repeats the calculations from the recorded import.
Only the checkout can compare the source trees again with `--rev`.
The package is unsigned.
An edited package with replacement pins cannot establish its own authenticity.

## Compare hundreds of proposals

Use the same saved history to review a range of ceilings.
For example, the following grid contains 300 combinations.
The [engine](../../../engine/README.md#compare-resource-limits) checks 1,209,300 individual positions and the simultaneous groups.
All proposals share one source requirement and one declaration of intent.

```sh
python3 - <<'PY' > "$out/ceilings.json"
import json
print(json.dumps([dict(workers=w, cpus=c, memoryGiB=g)
                  for w in range(4, 14) for c in range(8, 28, 2) for g in (32, 48, 64)]))
PY
python3 "$tool" capacity "$out/jobs.loop" --require-source --allow test \
  --sweep "$out/ceilings.json" \
  --expect e5411a4e467eb4d939d8e5e6bec0754e8bb8386f5567b84f5b130df59fdac490 > "$out/trials.json"
```

Each input is an object with any subset of `workers`, `cpus` and `memoryGiB`.
Omitted or null ceilings retain the original limits. An empty object checks the baseline.
Use a positive integer for workers and positive finite numbers for the other limits.
The output contains an ordered `trials` array, each with the input ceilings and a complete summary.
The `sweepSha256` field pins the canonical JSON of the other fields, including the history digest, revision, scope, source requirement and trials.
Use a pin from an independent source when checking another copy.
With `--check`, even one established out-of-scope change in any trial fails the command.
A baseline violation always fails. The summary still reports all gaps.
An invalid proposal or incomplete calculation produces no comparison.

Eight combinations in this example have no established change outside tests.
That leaves many decisions open. Use the ordinary single-policy command above for the rows, the HTML, a counterproposal or `--require-preserved`.
Use the same input with the standalone reader to check the results independently.

The [script adapter](reservations.py) retains the v1 reference readers for the original receipts.
Both resource commands use the same [occupancy ledger](../../../engine/README.md#establish-which-reservations-overlapped).
It follows the runner's claim sequence even across missing clocks.
If a claim disappears, its known finish bounds every later admission, including those after a gap.
An impossible claim order stops the comparison.
The [Rust admission index](../../../engine/README.md#compile-a-history-of-admissions) checks the original charges and the two memory probes for early work before accepting a comparison.
It adds the current request after the active charges, in the runner's order.
An inexact active sum or oversized integer uses the source reader's arithmetic.
A contradictory baseline returns to the same reader for individual violations.
Both readers reject clock evidence that would lose precision at microsecond resolution.
Where subtracting the peer CPU charge first could change a whole-number packing decision, it applies the tolerance to the total and commits to that extension in the reader digest.
For instance, with one CPU occupied and a ceiling of 1.999999999, one of two simultaneous one-CPU starts can still fit.
Only one is certainly excluded.
The job's own CPU request must still fit the ceiling strictly.

### Read an incomplete import

The comparison keeps each position, including any explicit quarantine row from the importer.
A quarantined job has no worker evidence and remains unknown. An absent or null worker also leaves a job unknown.
An unexplained missing job, duplicate or contradictory binding still stops the comparison.
The source gap count refers to missing or disputed inputs. Several can concern one job.
It appears beside the retained cohort and in each summary as `sourceGaps` when positive.
The report then includes `subsetSha256`, the digest of the projection code.
The history digest covers the entire original import.

Use `--json`, `--job`, `--html` or `--sweep` to inspect the supported comparisons.
On an incomplete import, `--check` and `--require-preserved` return failure even if all visible decisions still fit.
Only a complete import can produce or verify a counterproposal.
These resource checks apply to observed occupancy. A missing prerequisite specification can change which replacements exist, so the separate admissions command still requires its complete cohort.

## Return a counterproposal

In the example, the author expected only test jobs to change.
Select **Cover others** to leave room for the visible demand of every other purpose.
Select **10 workers**, **24 CPUs** or **60 GiB** to open a job that explains the new limit.
Choose **Save counterproposal**.
Send the small file through a permitted channel.
It contains the new ceilings, purpose scope, source requirement, counts and digests.
The job names and timings stay with the private history.

To check the [example download](examples/capacity-fork.json), supply the author's original proposal and scope.
Substitute a fresh browser download for the example to check the exchange yourself.

```sh
python3 "$tool" capacity "$out/jobs.loop" --require-source --workers 8 --cpus 12 --memory-gib 48 \
  --allow test --fork llm-dlc/tools/loop_review/examples/capacity-fork.json --check \
  --expect 2929804ae48984d16081b333dd37165340820e57abcee78dcfd814c0a47a4e18
```

Replace `--fork FILE` with `--protect-others --save-fork "$out/returned.json"` to produce the same bytes from the terminal.
Use the original `--rev` in place of the history to verify the returned change directly from Git.
The [reader](capacity_fork.py) checks that the parent matches the selected history, revision, source requirement and scope before computing a counterproposal.
It replays both plans, reselects the jobs that explain each raised limit and compares the canonical bytes, including the preview.
The returned file cannot change the original declaration, grant permissions or raise a runner’s live limits.

The calculation leaves unspecified ceilings alone.
It raises each selected ceiling only as far as the greatest observed demand outside the allowed purposes requires.
A protected job might have been the last to start in its second, so its group contributes the full visible demand of all tied members and older peers.
For incomplete histories this covers **lower bounds**.
An unknown decision can remain unknown even when the scope check succeeds.
No alternative appears for a missing or unrestricted scope, a contradictory baseline or when the available evidence needs no relaxation.

## Compare each proposal with its relaxation

Use the same grid and history as in [the original sweep](#compare-hundreds-of-proposals).
Add `--protect-others` to check what it takes to cover the visible demand of every job outside the test scope.

```sh
python3 "$tool" capacity "$out/jobs.loop" --require-source --allow test \
  --sweep "$out/ceilings.json" --protect-others --check \
  --expect f4e92c4a7b92427b03bfa41a6d0495198b977899b7f20243629e50c97f057225 > "$out/paired.json"
```

The `factory-capacity-protection/v1` document keeps one trial per input in order.
Each trial shows the original ceilings and summary alongside `covered`, which holds the returned ceilings, changed resource names and new summary.
Unspecified ceilings appear as null. An unchanged proposal has an empty `raised` list.
The three `witnesses` identify the first observation establishing each peak and any simultaneous group needed to explain it.
Keep this file private. Like the original sweep, the digest covers every field except `sweepSha256`.

Here 292 of 300 plans change. None of the resulting plans has an established conflict outside scope.
Every plan still has 3,275 unknown decisions outside scope and zero confirmed preserved there.
`--check` checks the returned plans. Adding `--require-preserved` fails if even one of them leaves preservation open.
The review needs a consistent complete import, a restricted scope and at least one supported outside observation.
Use the single-plan command with a trial's original ceilings to produce a returnable fork when a ceiling changed.

## Require evidence of preservation

The counterproposal removes all established conflicts outside the test scope.
Can the reader show that the other jobs would still have passed this gate?
Add `--require-preserved` to the command that checks the returned file.
It exits 1 in this example.
Select **First unknown outside scope** in the chart to inspect the first gap.
A missing reservation cannot establish available capacity.

* `--check` rejects a demonstrated change outside the allowed purposes.
* `--require-preserved` requires an individually preserved decision for every job outside those purposes.
  An unknown or a conflict fails it.
  With no `--allow`, every job must be preserved.
  With `--allow all` there are no jobs outside scope.
  The check covers this local gate only, at the stated evidence level.
  Combine it with `--require-source` for the source requirement.
  Every baseline violation still fails.
* A group's minimum is additional information about individual unknowns.
  The same job never becomes two failed checks.

[Replay the comparison under missing evidence](capacity_calibration.py) with the same generated schedules as the capacity experiment.

```sh
python3 "$tool" simulate --capacity-forks --seed 42 --runs 500 \
  --expect 9d2af82db5dee4ac9f9821d0ef8588ad4f534be771794db25bc2c9ae99739f04
```

The calibration now uses the same occupancy and counterproposal adapters as the command.
The earlier result at `7da8183d112f` was `6e1fc6d5f6fc932385b44cd9404e0d943c68490dd992da529032869c9d42f7ba`.
Only the source inventory changed. It adds the occupancy and reservation adapters and identifies the revised calibration and fork reader.
All six counts agree across both versions and the standalone reader.

The earlier calibration at `804ef262844e` used `f71b30b915457aa973018242472ccd964f6866924f51b7848975031238addc3c`.
Only the counterproposal reader's source digest changed in the experiment.
Every count reproduced, including 5,211 hidden conflicts across 364 adjusted plans.

The reader derives a counterproposal twice, first with the reservations and then with only the older observations.
It checks each relaxed limit on the complete input and tries one smaller increment on the generator’s grid.
Finally it applies the clock-based alternative to the retained reservation observations.
A preservation check that passed despite a hidden out-of-scope conflict would stop the experiment on that schedule.
[Results and first unconfirmed admission](../../loops/getintheloop-north-star-results.md#what-the-counterproposal-cannot-establish)

## Recognize a runner after a collector change

When a runner edit fails the [inventory check](../test_loop_inventory.py), compare the scoped
program with its last recognized revision. Even a change to post-step warning text can change
the fingerprint. Verify admission, reservation and timeout behavior before registering an exact
equivalent scope. A changed decision needs separate treatment. Keep the full runner digest
and the tests that reject altered timeout and submission logic.

The original recognized inventories keep their exact v1 encoding.
For another source tree the [version reader](capacity_versions.py) can also check `itl-local-admission/v1`.
It binds the admission program, all workload modules and both shared gates when present.
It uses Python syntax boundaries to exclude ordinary top-level definitions for collection, writing the index and submitting resolutions.
It also excludes a literal `--keeper` declaration directly after creating the collection or resolution parser.
Decorators, executable defaults, annotations, duplicate definitions and changes to the runner path stay outside that exception.
The importer never executes the program it reads.

The contract pins derive from the legacy admission code at `c5298419bd6a` and the recording code at `0f2fbeba6f18`.
A match by this route adds `contract` and `contractSha256` to the version entry.
The worker must still report the exact expanded digest of its own revision.
A second projection recognizes the existing clock and reservation rules across changes to job attribution.
Its reference is the same program at `82e11cf38f12` with the bodies of `submitted_by`, `submitting_run` and `setup_submission` excluded.
Their headers and all admission logic remain in scope.
The projection also permits the plain `submission_turn` helper and changes to the literal help text of `--session` and `--from-file`.
The reader also recognizes the reviewed submission change that validates readiness operations before writing.
Only the body of `cmd_submit` changed from `bf6f7667`. Both projections still bind that body.
The operator-selected release rehearsal has its own reviewed fingerprint. It narrows job selection,
uses the generic workload's reservation of the full memory limit and follows the same CPU, memory,
admission, timeout and clock rules. The fingerprint includes the entire new adapter.
The batch retry update also has a separate fingerprint. The runner differs from `6ca65f92`
in the copy import, `cmd_resubmit` and its help. The admission code, clocks, reservation rules
and workload modules are unchanged. Both versions still bind the retry command.
The optional ITL submission observer has a separate fingerprint for the same rules.
It records direct submission and resubmission after publication, outside the admission and timeout paths.
These exclusions apply only to recognition of the rules. The exact inventory still covers the job writer and its schemas.
A loadable workload whose module name starts with `test_` leaves that revision unverified because the runner excludes those files from its digest.
An unsupported combination remains unverified. A detached reader can repeat the decisions but cannot check the source tree.

## Reproduce the source coverage on another checkout

Of 299 runner commits named at this revision, 118 are outside its ancestry.
The [runner map](examples/capacity-runners.json) identifies 23 matching inventories on that ancestry.
Accept the recorded equality for missing originals by using both map arguments below.
Omit both for a direct check only. The import reports absent revisions before checking the report digest.
Use an unused path with `--source-report FILE` for the full list and the job counts by original revision.

To check the seven later observations from the repository root, run

```sh
python3 "$tool" capacity --rev 0f2fbeba6f1805649048ad736df0a88d78c3f20c \
  --workers 8 --cpus 12 --memory-gib 48 --require-source --allow test \
  --runner-map llm-dlc/tools/loop_review/examples/capacity-runners.json \
  --expect-map 2f2702c4af9d421458427896725b33a520eba46591dc505fd07944bbe2e77371 \
  --expect 4cfd713d9a5898c53008a264df999a34b45e7374f0653b8b2cfa79c6b376c2b1
```

All seven have a matching source and only clock evidence. The tighter ceilings leave all seven decisions open.

A checkout with every original can generate its own map with `--write-runner-map FILE` in place of both map arguments.
The [builder](runner_map.py) compares the complete lists of source names, blob IDs and lengths.
Any original present during import must pass its own checks, even with a map.
Each mapped tree must remain reachable, with both core and expanded inventories matching the recorded SHA-256 values.
The mapping covers precisely the out-of-ancestry runner revisions and pins the complete resulting history.
The receipt must still name a matching runner digest and recognized gate to qualify under `--require-source`.
The link from a missing revision to its ancestor remains an assumption.

The original v1 history and report keep their digests.
Keep the source report separately when saving an import with `--save`.
A package built during import includes the report in `sources.json` and any map in `runner-map.json`.
Check the package digest independently. A detached comparison repeats the projected calculation without checking Git.

## Evidence for an admission

* The [version importer](capacity_versions.py) checks the recorded gate signatures against the [source inventory](runner_inventory.py) at the commit each worker named.
  It reuses Git blobs and identical inventories and never executes historical code.
  It recognizes the runner and workload files examined for the example, and the first runner with capacity observations.
  A new admission contract needs a review of its planner, reservation and admission rules.
  With `--require-source`, unrecognized rules, missing versions and mismatched digests leave the decision open.
  An [admissions history](admissions.md) without the additional version inventory can still be used without this option.
  Such comparisons assume the reported limits and charging rule.
* For a new [reservation snapshot](../../../jobs/README.md#local-capacity-at-admission), the reader checks claim order,
  the charges of active peers when their own receipts survive, the job’s planned limits and both memory samples for early setup.
  A missing receipt cannot free a recorded reservation.
  Admission checks the job’s own CPU request strictly, then uses the [runner’s tolerance](../../../jobs/runner_capacity.py) for the sum.
  The memory floor stays fixed.
* For earlier jobs the [reader](capacity.py) uses the job’s own limits and adds [strictly overlapping first attempts](admissions.md#change-the-worker-ceiling).
  The job memory limit is a lower bound on the reservation.
  A cold build can require more.
  Missing release times, unobserved peers and early setup headroom can all hide conflicts.
  Whole CPU requests in the example add exactly.
  Where the summation order is unknown the reader rounds peer CPU charges down to whole units for a conservative bound.
* For same-second admissions that started that second and finished later, the whole group held resources together.
  Each job already ruled out on its own counts once.
  Give the remaining jobs first choice of the room left after the older peers.
  For each number of jobs and whole CPU sum, retain the least memory required by any such subset.
  The largest subset that fits bounds how many original starts can still fit.
  Repeat with just passes and just out-of-scope jobs.
  The three minima can come from different orders.
  A group contributes only the additional unavoidable conflicts.
  Its individual members can still be unknown.

This is a comparison at each recorded admission with other reservations held fixed.
A conflict leaves the subsequent execution open.
It cannot tell how soon another worker would become free, whether a job would pass later, or which earlier poll admitted nothing.
The shared assembly budget, disk checks and host policy remain separate.

## Check with known release times

```sh
python3 "$tool" simulate --capacity --seed 42 --runs 500 \
  --expect 34abca3412e89a00fbbc67b6cecee5dcfdd2ff38576141de85be0bdf977bdf17
```

The [generator](capacity_simulation.py) tracks CPU quarters, half GiB reservations and hundredths of a second.
It admits 80 jobs per schedule with early headroom, cold builds, delayed starts, delayed releases and missing receipts.
The reader sees both the retained claim observations and a version with only whole-second clocks and job limits.
The experiment uses the same prepared comparison as the historical review.
With the engine loaded, a generated schedule must compile and every returned report must agree byte for byte with independent scalar replay.
The exact checks must recover every conflicting resource.
Every lower bound must hold against known assignments.
A failure identifies the first schedule and the command to regenerate it.
[Measured coverage and limits](../../loops/getintheloop-north-star-results.md#which-resource-runs-out-first)
