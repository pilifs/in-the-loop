# Reviewing the proof factory’s time policy

**Nine of the twelve passing jobs that newly crossed an earlier stall threshold were resolving dependencies.**
Preserving the original rule for resolution leaves three historical passes to inspect.
The factory still runs its original policy.
[Open the review or reproduce it offline](../tools/loop_review/README.md)

## Stopping point

Reached for a reviewer working with the factory’s recorded time decisions.
A teammate can reproduce the baseline, identify the first changed request and first crossing, fork the rule, check the explanation from the source commit and inspect missing evidence.
A second comparison follows an earlier warning from a brief to a collected job without changing the worker request.
Both cases use the same time rules as live jobs.
The observer neither dispatches new work nor changes host budgets.

## Results on 15 December 2026

The input commit was `73efcaffb19e9e7c4bdada73914ec6077f4510e9`.
It contained 4,031 distinct job IDs including one verified embedded specification.
The history SHA-256 is `ab848359caa081aa2b141839c4ac8627619205ff726a496146321381c06725d7`.
The runner’s recorded decisions matched 3,725 job budgets, 5,793 executed step thresholds and 3,852 duration warning decisions.
There were no baseline violations.
Across both comparisons 158 jobs lacked a receipt.
Another 148 lacked the runner ceiling for the budget comparison.
For warnings, 21 receipts lacked a usable ratio.

| Proposed rule | Preserved | Intended | Unexpected | Unknown | Changed worker requests | Jobs newly over a threshold | Historical passes among those |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Start stall checks at 1× the estimate](../tools/loop_review/examples/earlier-stall-checks.json) | 1,776 | 1,949 | 0 | 306 | 1,949 | 17 | 12 |
| [Retain 4× for resolution](../tools/loop_review/examples/keep-resolution.json) | 2,496 | 1,229 | 0 | 306 | 1,229 | 8 | 3 |
| [Warn above 1.5×, declaring changes only for verification](../tools/loop_review/examples/warnings.json) | 3,840 | 1 | 11 | 179 | 0 | 0 | 0 |
| [Apply that warning only to verification](../tools/loop_review/examples/verify-only.json) | 3,851 | 1 | 0 | 179 | 0 | 0 | 0 |

The first two proposals allow changes across all purposes and retain explicit limits, the five-minute floor and runner ceilings.
Each row classifies every job once. The last three columns overlap those categories.
The first changed budget in job ID order went from 1,200 to 300 seconds.
The first newly crossing step was in `20261107-080218-output-relations-under-a-correspondence`.
These records predate stall sampling journals, so no historical stop decision was checked.
A cancellation would depend on future CPU and output observations.
The original jobs whose requests changed took a combined 152.77 job hours, or 89.42 with the exception.
These times do not price a fresh execution.

**Follow the warning.** The queue admitted `in-the-loop-proof-storage-two-drives` at event 471, moved it at 531 and 1062, and launched its run at 1076.
[Its job](../../verification/jobs/2026/12/09/20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41.json) identifies that run.
The [collector receipt](../../verification/results/2026/12/09/20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41/result.json) records admission at 09:56:13 UTC, the source and worker code, a 1,500-second explicit timeout, 467.634 seconds on the requested step and collection at 10:05:36.
The proposed warning applies to its 1.56 ratio.
The request digest stays identical.
The [index](../../verification/results/2026/12/09/index.json) identifies that collected result.
Only 157 jobs in this history could be joined to a brief launch.
There is no inference of remote publication or model authorship.

## Evidence and limits

On an AMD Ryzen AI Max+ 395 with Python 3.14.4, seven fresh `python3 -B -S` processes with warm files took a median 120.8 ms for the 1× comparison and 254.7 ms to verify the resolution fork.
Those times include process startup, reading and hashing the 5.6 MB local history, baseline and proposal, and terminal summary output.
They exclude HTML and capture. One source rebuild and fork verification took 5.49 seconds during the test run.
The four receipts reproduced in a separate directory on the same machine with only the offline reader, time rules and input, with an empty executable search path.
A change from passed to failed in a copy was rejected.
The digest checks integrity against a pin. Independent authentication remains open.

A differential check against the original runner matched 24,797 clock inputs in 3,000 generated sequences with seed 42, including the sampling decisions and terminal state.
The [runner tests](../../verification/test_pipeline.py) also exercise an actual stalled process and replay its journal.
The [review tests](../tools/test_loop_review.py) cover the request boundary, a mismatched baseline, missing evidence and edited files.
The historical review assumes each job reached its recorded admission independently.
A changed request needs a separately authorized execution before claiming an outcome or using a dependent result.
