# Did this run check this method?

A worker reports “Both runs exercised six tests. The preview picked our
method, so it passed on the first attempt.” Split the claim into three
questions. What did the invocation select, what ran and which revision
does the evidence cover?

## Check one claim

Use existing records you may read. From the project root, set `run` to
the saved run ID, `revision` to the requested commit and `selector` to a
name such as `north/test_bin.py::Bin.test_fit`. For a comparison, supply
the preceding run ID as `earlier`. Neither command starts tests.

```sh
python3 factory test named "$selector" --run "$run" --rev "$revision" --json
python3 factory test added "$earlier" "$run" --json
```

1. Start with [the named result](../../../llm-dlc/loops/named-tests-results.md).
   Check the run ID, receipt scope, revision coverage, registered tier,
   profile and attempt number. The named answer's tree belongs to the
   requested revision. The receipt gives the tested and ending trees.
   Keep the reader's coverage check. A pass on an uncovered tree cannot
   settle this claim.
2. Use [the comparison](../../../llm-dlc/loops/added-tests-results.md) for a
   claim about a change in coverage. Match the file *and* the full case name.
   Check the order, trees and gaps. A missing attempt can leave a comparison
   open. A file total cannot fill the gap.
3. For a draw claim find `selectedForRemeasurement` on the matching
   invocation's compact answer. An empty list records no draw. A missing
   field leaves it unknown. A preview has its own draw. A drawn method
   can skip or never start. Look for a selection or launch record before
   attributing an absence to filtering or cancellation.
4. For an assignment question, keep [timing and selection](../../../lib/README.md#how-changed-tests-are-selected)
   apart from execution. Three readings strictly above 200 ms differ
   from a short or missing history. An unconditional file, an edit or
   a remeasurement can put a slow method in the selection. A recorded
   pass establishes no permission. Refer unresolved assignment questions
   to the person who gave the instruction.

## Worked example

These are invented observations. The preview named the northern method.
The actual draw named the southern one.

| Observation | What the reviewer can say |
|---|---|
| `north/test_bin.py::Bin.test_fit` failed, then passed | It recovered. Retain the original failure. |
| `south/test_bin.py::Bin.test_fit` was drawn and skipped | The draw is supported. It was never exercised. |
| A sibling passed in the northern file's failed attempt | A clean first pass is still unproved. |
| Another file recorded a clean first pass on the covered tree | Keep that result even when a different file lacks an attempt. |

Two claims can both be **unknown** and need different follow-up.
If the named reader withholds attempts because the tree is stale, check
coverage and seek the matching run. If the receipt refers to a missing
attempt, retain the exact reference and ask for that record.

## Why keep the sources

One reviewer read 36 invented claims using the existing readers and
again using a compact index, varying the order across sets. Both readings
matched the answer key on every decision. A [paired ITL comparison](../../../engine/cli/README.md#compare-two-arms-on-your-own-cases)
confirmed four differences in the evidence the reviewer cited. Twice
the index omitted a pass on another tree. Twice it left the missing
record's identity one lookup away.

Checking only flagged rows would miss a false claim. The unflagged
timings were 310, 200 and 420 ms. Only two exceed 200 ms. Rejecting
every flagged claim would discard nine supported ones, including a
correct timing claim about a skipped method.

We withdrew the index. Keep the worked example and check each claim
against the sources. The same reviewer already knew the selection issue.
The trial cannot show how an unfamiliar reviewer would do or establish
token savings.
