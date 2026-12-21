# Could this step have stopped earlier?

A step first has to run past its threshold.
Then the runner needs to observe a full stall window.
On December 15 a 2× threshold added five crossings on failed jobs.
**Only one lasted long enough for an earlier stall stop to remain possible.**
Its following step depends on what happened there.
[Measurements and limits](../../loops/getintheloop-north-star-results.md#which-steps-had-time-to-stall)

## Follow the whole comparison offline

Choose a new output directory. From a checkout with Python 3.11 or later and cryptography 40 or later, run

```sh
python3 llm-dlc/tools/loop.py tour --progress --html tour.html
python3 llm-dlc/tools/loop.py tour --progress --verify tour.html
```

A [standalone reader](README.md#share-and-verify) works with no Git history or network.
Before opening a received page, check the file using a trusted reader of the same revision.
Use `--expect SHA256` to compare with a separate pin.
The reader builds each chapter from its own inputs and checks every byte of the page.
Each chapter starts with its own selection.

1. **Try two estimates.** The first review counts recorded crossings. At 2×, five failures and no passes newly crossed a threshold.
2. **Allow time for a stall.** Select **Try 2.000×** to see the Spring step and **First excluded** to move to 2.001×.
   Open the later pass and failure bounds to see why the two goals disagree. [Compare all multipliers](window.md#require-time-for-a-stall).
3. **Observe both decisions.** The jobs here are from a separate experiment with short thresholds.
   Open **First earlier stop** and expand the preview for step 1. Two samples show unchanged CPU and log size.
   The observer stopped sampling while the live process continued. The next step actually ran but stays open in the proposal.
4. **Which samples still apply?** Open **First unresolved step**.
   The first sample of the quiet step came at 0.601154 seconds, before the new 0.6015-second threshold.
   Two steps lose their first sample. Four comparisons still hold, including two steps that required no sample.

In **Reproduce all four reviews**, save the signed import to a new file.
The [same file](examples/stall-preview.json) is in the checkout.
The ephemeral publisher key covers an import of eight jobs collected in a disposable repository.
It gives no independent assurance of execution. No job commands, log text or private openings are included.
The short thresholds demonstrate the evidence rules and say nothing about how the original December jobs would have finished.

With a trusted reader, try the recorded threshold and then a different one.

```sh
key=85605f8a178c6898b914ff14b4a326863627b49bd9701e9e2f18fcf62418ef8a
python3 -I reader.pyz verify stall-preview.json --publisher "$key" --progress --job job-000004
python3 -I reader.pyz diff stall-preview.json --publisher "$key" --progress --multiplier 1.1
python3 -I reader.pyz diff stall-preview.json --publisher "$key" --progress --multiplier 1.203 --html fork.html
```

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

## Open the first missing measurement

For new observations the runner can [keep every poll](../../../jobs/README.md#observe-an-earlier-threshold) of a previewed step.
Run the same `diff` or `verify` with `--progress`. Add `--job ID` for that job's individual decisions.
Use `--json` for the full account. The ordinary budget review keeps changed worker outcomes open.

Suppose the worker polled at 295, 315, 320 and 345 seconds.
The original threshold was 400 seconds. A preview at 300 seconds measured the worker at 315 and 345 seconds, observing a stall at the second sample.

| Proposed threshold | Supported observations |
|---|---|
| 295 s | The first poll equals the threshold. Both samples apply, giving a stop at poll 4. |
| 315 s | The first request moves to poll 3 at 320 s. Neither arm measured it. |
| 320 s | The first request occurs at 345 s. This is the first observation for the proposed rule, so it cannot establish a stall. |

The [engine](../../../engine/README.md#replay-a-complete-clock) checks both original decisions on the common clock.
It reports the number of samples reused, counting a measurement with missing CPU as a sample.
Poll numbers in the report start at one. `missingPoll` and `missingAt` identify the first measurement that needs new evidence.
`stopPoll` and `at` identify a proposed stop. A changed stop or a missing request blocks later changes within that job.
Other jobs continue independently. The offline reader repeats each poll directly.

A complete clock can expose a missing measurement even on a step too short to stall.
Without a complete clock, the reader uses the earlier interval and duration bounds.
It never promotes a list of sample times to a complete clock.
A truncated sample journal still cannot establish a complete observation.
The producer reports the clock. Checking consistency cannot establish that it disclosed every idle poll.
Poll times are shared with the timing evidence when packing a numbered review.

## Compare stops across many proposals

Use the [300 policies](README.md#compare-many-time-policies) and the same capture.
Keep `--progress` when opening a choice. The digest includes the additional observations in each row of `factory-stall-sweep/v1`.
A digest from a budget-only sweep checks only that earlier format. Use it without `--progress` and verify the selected receipt with `--progress` separately.

```sh
pin=d146e53908a4b6f1a9d0fe13510c4f5bddf9140ca47e97099fc98bff5129d541
python3 "$tool" diff "$out/factory.loop" --sweep "$out/policies.json" --progress \
    --expect-sweep "$pin" > "$out/stalls.json"
python3 "$tool" diff "$out/factory.loop" --sweep "$out/policies.json" --progress \
    --expect-sweep "$pin" --select 101 --html "$out/spring.html"
```

Compare the `progress` rows at choices 101 and 102. Both have five crossings.
At 2× one step lacks measurements and blocks a later step.
At 2.01× the recorded clocks exclude an earlier stall on all 3,398 changed steps.
The outer `open` count still includes 1,949 changed job requests in each comparison.

The six counts `short`, `same`, `stop`, `later`, `open` and `blocked` account for every changed step.
`firstOpen` and `firstStop` name the first job with each outcome.
`matched` counts comparisons supported by a complete preview. When present, `equivalent` counts the matches at a different threshold.
An earlier preview and the original journal are checked together even behind a blocker.
A comparison against a new threshold reads the shared observations only within the interval supported by the first sample.

To see a measured stop, use the signed eight-job experiment from this page.
The four proposals share a parent and all have three crossings.

```sh
key=85605f8a178c6898b914ff14b4a326863627b49bd9701e9e2f18fcf62418ef8a
printf '%s\n' '[{},{"multiplier":1.203},{"multiplier":1.1},{"multiplier":1.202308}]' > "$out/previews.json"
python3 "$tool" diff llm-dlc/tools/loop_review/examples/stall-preview.json --publisher "$key" \
    --sweep "$out/previews.json" --progress \
    --expect-sweep 70603f04e6e4f7fc6ee2917ba006b0278d29108ae7ca6e79edeef24991467567
```

Choices 1 and 3 retain all six previews including the request to stop job 4.
Choice 4 sets the threshold exactly at the first sample of that step.
It loses the observation and leaves the following step dependent.
Choice 2 loses a second observation.
An omitted poll can also rule out reuse below the preview threshold.

## Check the original clock

Raw histories, Git imports and signed projections use the [same recording checks](rules.py).
A complete journal has Boolean truncation and overrun flags, a stop reason or explicit null, bounded typed samples and a final poll or null.
A sample cannot follow the final poll. When the step wall time is known, the final poll may exceed it by at most one millisecond for rounding.
The reader rejects a malformed raw record before comparison.
Receipt replay and embedded question pages also check the entire recording, including previews that the selected policy would never consult.
Recorded step indices must be positive integers in strictly increasing order. Skipped steps can leave gaps.
A matching digest binds the bytes. The reader still checks the meaning and type of each recorded decision.
A contradictory but well-formed stop decision on a standalone journal is a baseline violation.
A missing, null or truncated journal contributes zero checked journals. The recorded budget can still be compared.

The importer copies sample rows. Standalone journals are replayed in batches of at most 128 steps.
A raw reader checks all supplied recordings before selecting a policy, even when a missing estimate rules out a budget comparison.
A complete preview and live journal are checked on their shared clock. A truncated preview still leaves the complete live journal to be checked separately.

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

* A matching preview has complete journals and the same sampling requests.
  The reader rebuilds both decisions on the union of the two sets of sample times and final polls.
  Shared measurements must agree. A known poll requiring a missing observation invalidates the comparison.
  The producer asserts that omitted polls changed no decision. These are runner reports, without independent execution attestation.
* A threshold can move **later** from the preview up to, but excluding, the first sample time.
  Any earlier poll past the preview threshold would have requested the first sample there.
  Thus all omitted earlier polls also preceded the new threshold.
  After the same first observation, the same progress state and increasing clock force the same requests.
  If neither rule needs a sample, only the unchanged hard ceiling could request a stop.
  The reader also replays the measurements with the new threshold and checks both decisions.
  Moving earlier than the preview can expose an omitted poll, so those samples stay unavailable.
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
