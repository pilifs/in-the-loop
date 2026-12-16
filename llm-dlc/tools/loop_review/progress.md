# Could this step have stopped earlier?

A step first has to run past its threshold.
Then the runner needs to observe a full stall window.
On December 15 a 2× threshold added five crossings on failed jobs.
**Only one lasted long enough for an earlier stall stop to remain possible.**
Its following step depends on what happened there.
[Measurements and limits](../../loops/getintheloop-north-star-results.md#which-steps-had-time-to-stall)

## Start with a time review

Use Python 3.11 or newer from a full clone.
Choose new output paths. Keep captures and pages private.

```sh
tool=llm-dlc/tools/loop.py
python3 "$tool" capture recorded.loop --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
python3 "$tool" diff recorded.loop --multiplier 2 --allow all --progress \
  --html comparison.html --save review.json --draft-preview preview.toml
python3 "$tool" verify recorded.loop review.json --progress
```

Open **First unresolved step** in the page.
Step 3 ran for 3,000.728 seconds against a proposed 2,400-second threshold and 600-second window.
Try 2.001×. It moves the threshold by 1.2 seconds, enough to rule out that stall on the recorded clock.
Both policies leave 1,949 worker requests open.

The [standalone reader](README.md#share-and-verify) can repeat `diff` and `verify`, including on a signed, numbered import.
Compare the progress digest separately.
It binds the derived comparison to the original receipt, whose format and digest do not change.
Use `--job ID` for the underlying measurements or `--json` for every row.
The page shows the fixed policy that supplied the thresholds.
Use a new diff to test a different proposal.

## Collect the missing observations

The draft is a TOML example for an operator to inspect.
It describes earlier checks by purpose, including the floor in seconds.
It requires a declared scope covering every selected purpose, a positive change in coverage and no job-specific exceptions or baseline violations.
It carries no warning changes.
No reader installs the file, launches a worker or changes the machine settings.

With [the preview enabled](../../../jobs/README.md#observe-an-earlier-threshold), collect new jobs in the ordinary way.
Capture the commit containing the new results and repeat the same comparison on that capture.
The observations belong to the new steps alone.
Do not attach a similar job's samples to an old request.

* A matching preview has the exact proposed step threshold and complete journals.
  The reader rebuilds both decisions on the union of the two sets of sample times and final polls.
  Shared measurements must agree. A known poll requiring a missing observation invalidates the comparison.
  The producer asserts that omitted polls changed no decision. These are runner reports, without independent execution attestation.
* A stop before the original decision is a request the preview would have made on those inputs.
  A matching decision covers only the observed polls. If the live rule stopped while the preview kept running, there are no later polls.
  A changed or unresolved stop blocks conclusions about subsequent changed steps in the same job.
* Without a matching preview the reader can still exclude an earlier stall on a short clock.
  It uses the last live poll when available, otherwise the recorded step time plus one millisecond for rounding.
  The hard ceiling takes precedence.
  The first sample must be strictly past the threshold, and a stall requires at least the full window after a sample.
  Missing observations, including truncated journals, cannot establish a stop.
  A later threshold is outside this comparison.

Even a matching preview cannot predict what would happen after sending a signal.
The review continues to withhold job outcomes, duration warnings and dependent effects for changed requests.
