# How early can stall checks start?

A reviewer wants to start checking for stalls earlier.
At one estimate, 17 jobs newly crossed a step threshold, including 12 passes.
Which multipliers keep all five failed jobs in view without adding a crossing for any recorded pass?

[The observations](../../loops/getintheloop-north-star-results.md#when-the-earliest-choice-stops-working) give an interval, with the step that constrains each end.
A reviewer can inspect all 3,001 choices, return a small proposal, and test the corresponding Python edit.
This question concerns historical exposure. The cause of a failure and the effect of acting earlier remain unknown.

## Require time for a stall

```sh
python3 llm-dlc/tools/loop.py window --example --progress --multiplier 2 --html clocks.html
```

The ordinary search counts new threshold crossings.
Here the question is whether the step clock could fit a full stall window after an earlier threshold.
Even steps that crossed the original threshold can be relevant.
The 1× targets are the failed jobs with time for a stall on any such step.
The reader looks for a multiplier that keeps them all while excluding passes.
It treats the steps independently and counts each job once.
It uses the [same clock bound](progress.md#collect-the-missing-observations) as the fixed comparison, without consulting CPU or output values to select a multiplier.
The two examples use 600 seconds for every assessed budget, checked against the original trees with `--against-git`.
A missing clock or stall window imposes no constraint and appears in coverage.

Choose **Later pass bound** and **Later failure bound**.
No single multiplier meets both goals in the second history.
Select **Try 2.000×**, then **Save proposal** to draft settings for further observation.
The download binds the criterion, so a proposal from the ordinary crossing search cannot answer this question.

```sh
python3 llm-dlc/tools/loop.py window --example --progress --choice stall-choice.json --draft-preview preview.toml
```

`--check` returns 1 on that choice. `--draft-rule` also refuses it.
The [observer](../../../jobs/README.md#observe-an-earlier-threshold) can still gather evidence for a disputed proposal.
The command only writes the settings example.
With the original repositories, add `--against-git --save-later later.json` to save a full receipt and run `verify later.json --against-git --progress`.
To try a narrower scope, replace `--choice stall-choice.json` with `--allow legacy --multiplier 1.204`.
All five failures used that older format. Success on this subset establishes no benefit for current jobs.

## Start with the reader alone

Use Python 3.11 or later. Choose new output paths.
The checkout command also works as `python3 -I -S reader.pyz window` with a [trusted standalone reader](README.md#share-and-verify).

```sh
python3 llm-dlc/tools/loop.py window --example --html stalls.html \
  --expect 2c53d08534f81f0022170fbca45729f47c2ee92a24686e6021716fe4dbbd692d
```

Open `stalls.html`. Follow **See the passing crossing**, try **2.000×**, then **Save proposal**.
From the directory with your trusted reader and download, reproduce the choice and draft the edit offline.

```sh
python3 -I -S reader.pyz window --example --choice stall-choice.json --check --draft-rule runner_time.py
```

The [table](examples/stall-inputs.jsonl) contains one row per December 15 job in ID order.
Each row indicates membership on December 5.
It contains the purpose and, for collected jobs, the observed timing inputs, status, warning and step measurements.
The header gives the fields, both source pins and the names of all jobs with a new crossing at 1×.
Those names and the exact timings can identify work.
The [example reader](window_example.py) checks the table digest and uses the row position for comparisons within one occurrence.
It includes no worker request context, job scripts or original run identifiers.

To check the table against the two local Git commits and get a full receipt for the [example choice](examples/two-estimates.json), run from a full clone.

```sh
python3 llm-dlc/tools/loop.py window --example --against-git --check \
  --choice llm-dlc/tools/loop_review/examples/two-estimates.json --save-later reviewed.json \
  --expect 34bd2d17137fcf9cbbc18410df6cc2ee7c2730620c950eefe5b65f2f69f860eb
```

This verifies both original history digests and regenerates the input table before applying the choice to the original jobs.
The example report pins the table and choices. An ordinary comparison on two captures also binds the individual full receipts, so it has a different digest.
Only `--against-git` or the original captures can supply those receipts.
The browser download works with both forms of the comparison.
The window command drafts an edit only when the selection fits the evidence on every supplied history, has an intended effect and the transfer check passes.

## Test an earlier choice on later work

Start in a full clone with both commits available.
Capture reads the local Git trees. Keep the captures and HTML private.
For the other commands a [standalone reader](README.md#share-and-verify) with those two files also works.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/window.XXXXXXXX")
python3 "$tool" capture "$out/first.loop" --rev 0d3841859eb3006ba5cfcc419cef72cd103da09f
python3 "$tool" capture "$out/later.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
python3 "$tool" window "$out/first.loop" --later "$out/later.loop" --html "$out/review.html" \
  --expect a2c7ff3c733712301c71094e05b5d2f7f289b96bec4bd3b1822647e925f2c1c6
```

Open the page and follow **See the passing crossing**.
One Pulsar test crosses at 1.501× and stays within the threshold at 1.502×.
Select **Limiting failure** to inspect the other end.
At 2.205× one of the five failures no longer crosses.
Try 2 in the multiplier box and **Save proposal**.

The default selection uses the first history's lower bound.
Adding `--check` to the initial comparison returns 1 because that choice of 1.360× no longer fits.
The next command checks the [2× download](examples/two-estimates.json).
Use the path of your own download to try a different selection, or replace `--choice FILE` with `--multiplier 2`.

```sh
choice=llm-dlc/tools/loop_review/examples/two-estimates.json
python3 "$tool" window "$out/first.loop" --later "$out/later.loop" --choice "$choice" \
  --save "$out/first.json" --save-later "$out/later.json" --check
python3 "$tool" verify "$out/later.loop" "$out/later.json" --draft-rule "$out/runner_time.py" \
  --html "$out/jobs.html"
```

The ordinary review shows the first changed request, source references and every gap.
Read the proposed source. On a trusted Linux checkout with Bubblewrap, check the draft against the expectation.
The [implementation comparison](impact.md) includes generated controls.

```sh
python3 "$tool" impact --runner-time "$out/runner_time.py" --intent "$out/later.json" --check
```

No command installs the draft.
For another pair of histories give `impact` the matching capture as a positional argument.
Use `--allow test` on the window command to change only test jobs.
Repeat the flag for additional purposes.
The scope sets both the declaration of intent and the purposes where the rule applies.

## What is checked

* The [reader](window.py) first replays the 1× proposal with the [original rules](time_v1.py).
  The reference is 4×. Explicit overrides, the 300-second floor, step limits and runner ceilings stay in effect.
  A crossing requires the proposed step limit to be strictly below the measured time and the time to be at most the original limit.
  A job counts once if any step qualifies.
* From 1.000× through 4.000×, increasing the multiplier can only restore limits and remove crossings.
  A binary search with those same rules finds the first thousandth where each limit is restored and each crossing ends.
  The [Rust budget index](../../../engine/README.md#search-a-grid-of-earlier-thresholds) keeps the counts at each change and the last exposed tick of each matching step.
  The source reader locates the boundaries independently. Both check the last exposed tick and the next one with the pinned rules.
  This avoids inferring the boundary from a rounded duration ratio.
  Older readers could reuse the preceding row’s JSON number type when two ceilings such as `601` and `601.0` compared equal.
  A proposal affected by that cache bug needs to be generated again from the same inputs. The two December examples keep their pins.
  The last crossing step determines the bound for each job.
  A pass requires the next tick or higher. A failure that crosses at 1× requires its last crossing tick or lower.
  Other statuses appear in the list but impose no constraint.
  With no such passes the lower bound is 1×. With no such failures the upper bound is 4×.
  Inconsistent bounds give an empty interval.
* The browser selects from those transitions. Its unsigned download binds the first history, scope, projected range and rule digests plus a tick and four preview counts.
  It can be tested on a new second history. The reader checks the binding and preview, then compares the projection with a full replay at that tick in each history.
  `--expect` pins the complete JSON comparison including both selected receipts when present.
  Obtain the digest separately to detect substitution. No signature authenticates this comparison.
* The second capture tests the same multiplier against its own observations, including every additional job.
  `--check` requires at least one assessed budget per history, a choice within both ranges, every earlier ID and all earlier assessed records unchanged apart from their source references.
  Missing durations, unknown budgets and source gaps stay visible and impose no constraints.
  Any baseline violation fails even without `--check`.
  The comparison is retrospective. It establishes neither Git ancestry nor that a proposal predated the later jobs.
