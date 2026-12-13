# Two independent launcher requests

On both revisions the [caller](public/caller/PublicCaller.java) made a fresh writable root for each trial. The first request consumed eight fixture bytes and wrote a marker. The second took the count to sixteen. Repeating draw 17 selected `owned-17` twice and the second request read the first marker. Distinct draws 17 and 29 selected separate directories and the second could not read it. The literal path existed and consumed zero fixture bytes. The result concerns a forced draw sequence and says nothing about collision probability.

## Reopening this review

The renderer expects a runtime descriptor with a job, receipt path and digest. The [frozen plan](plan.json) supplied its key alone, so rendering stopped at the job lookup after collection. The [case adapter](../../../../../../../experiments/proof-backlog-sweep/junit_review.py) checks the descriptor from the [earlier plan](../../plan.json) against that key and the resolution job. It requires the same pair, case, lock, outputs and [published runtime projection](../../runtime-setup.json). It uses the project collector, original deployment check, renderer and checked installation on the unchanged plan. The general publisher would need to resolve that shorthand to render this registration directly.

From the repository root, run `python3 verification/experiments/proof-backlog-sweep/junit_review.py`. It reads the historical output and makes no job submission.
