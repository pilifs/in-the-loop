# When two reviewed edits meet

The warning change calls for an alert on a passing test.
The budget change would send the same test to a worker with a shorter timeout.
Its old result can no longer tell us whether to raise the alert.
[Measured example](../../loops/getintheloop-north-star-results.md#two-edits-that-pass-separately)

## Start with two declarations

Use a trusted Linux checkout with Bubblewrap, Python 3.11 or later and cryptography 40 or later.
The following example starts from the [reference history](impact.md).
It creates independent imports for the [earlier stall checks](examples/keep-resolution.json) and the [test warning](examples/test-only.json).

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/together.XXXXXXXX")
python3 "$tool" capture "$work/history.loop" --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
for change in keep-resolution test-only
do
  python3 "$tool" verify "$work/history.loop" "$ex/$change.json" --draft-rule "$work/$change.py"
  python3 "$tool" propose --private "$work/$change" --intent "$ex/$change.json" \
    --candidate "$work/$change.py" jobs/timeout_policy.py --check --out "$work/$change.loop"
done
```

Use the file SHA-256 from each registration as `budget` and `warning` below.
For [reviews from teammates](proposal.md), obtain those pins independently and select the matching attempt number in each file.
The two reviews can have different publishers and witnesses.
Keep the files private.
The combined review includes **both entire parent files**, even unselected drafts and comments.
The separate openings remain private.

```sh
python3 "$tool" combine --budget "$work/keep-resolution.loop" "$budget" 1 \
    --warning "$work/test-only.loop" "$warning" 1 --out "$work/together.loop"
```

The [reader](combination.py) verifies both complete registrations and requires a successful selection for each rule.
Both must describe the same original history and disclose identical time inputs in the same order, including the types of numeric arguments and the inbox counts.
It compares the common projection, excluding the independently randomized commitments.
Hidden content remains unverified.
The combined comparison uses the warning import for its request identities, notifications, promotion and optional openings.
It never transfers a response from the budget import.
New registrations using the checked journal include its exact baseline source for independent archive reconstruction.
Earlier registrations imply the original v1 source.
The writer builds programs from the local baseline. The reader checks the registered version and handles the received source only as data.

## Inspect the interaction

Set `pin` to the SHA-256 of the combined file.
Use a trusted checkout or a [portable reader](README.md#share-and-verify).
The first check here exits 1. The second exits 0.

```sh
python3 "$tool" review "$work/together.loop" --expect "$pin"
python3 "$tool" review "$work/together.loop" --expect "$pin" --attempt 3 --html "$work/review.html"
```

Open the page and select **Both edits**.
Inspect the first unsupported warning, then switch attempts to see how its budget, step threshold and inbox flag change.
Use **Matching budget inputs** to find the jobs a deterministic budget rule cannot distinguish from an affected job.
**Additional exceptions** shows which other requests each remedy restores.

| Attempt | Budget rule | Warning rule |
|---|---|---|
| 1 | As proposed | As proposed |
| 2 | Keep the original budget for each purpose losing a changed warning | As proposed |
| 3 | For each such purpose keep the original budget from the smallest affected estimate upward | As proposed |

Attempts 2 and 3 appear only when a budget change interrupts a reviewed warning change.
They are candidate exceptions for the next reviewer to judge.
The estimate rule uses a threshold learned from these jobs.
There is no assurance it protects a new job or minimizes exceptions.
A missing original budget leaves a warning comparison unconfirmed.
The check fails if any parent warning change lacks support or if every reviewed budget change disappears.
A successful selection can still have many open worker outcomes.
It says nothing about what those workers would return.

## What is signed

The [writer](proposal_writer.py) runs only code generated from trusted local templates and validated policy values.
It combines the declarations of intent, leaving any implementation details specific to a parent's code behind.
The selected parents must propose one rule each, cover at least one intended change and have no named exceptions.
The combined rule has independent exceptions and permissions for budgets and warnings.

The first signed event of `factory-combined-review/v1` contains the two complete single-review journals as ASCII strings, their file digests, selected attempt numbers and the ordered digest list of the derived programs.
Each attempt uses the [three signed rounds](proposal.md#receipt) with its own step and warning questions.
The portable reader regenerates the sources as data, checks both parents and all rounds, and recomputes every report.
It never executes incoming Python.
The file pin binds the selection and its parents.
The local witness reports process exchanges without independent certification.
`--publisher` and `--open` refer to the warning import.

## Apply the second change

The two reviews can arrive in either order.
Use a trusted checkout with the original version 1 time rules and regression, or one where either parent's generated patch is already applied.
With the pins and files above, draft a change and inspect whether the patch fits.

```sh
python3 "$tool" draft-patch "$work/together.loop" --expect "$pin" --attempt 3 --out "$work/combined.patch"
git apply --check "$work/combined.patch"
```

The [writer](review_patch.py) reopens both original imports and checks each against local history and any named promotion.
It verifies the checkout's starting point, including the existing regression.
An already applied parent must be byte-identical to the locally generated rule, the signed program and its matching case.
This keeps unrelated edits in either source or the case from being overwritten.
The command writes a new private file and never applies it.

The selected program must reproduce all three responses in isolated processes on the original identities.
The patch header names the starting point, both reviews, the combined selection and the new case.
Only a selection supporting every changed warning and retaining budget changes can produce a patch.
The [case](runner_case.py) includes both declarations, any estimate thresholds, the changed warnings by job ID and the receipts needed to exercise the full set of typed inputs.
The selector keeps the actual jobs that justify the warning change, even when the budget and warning inputs also occur separately elsewhere.

After applying a reviewed patch, run the [ordinary regression](../test_runner_history.py).
To check the full responses as well, run this from the edited trusted checkout.

```sh
python3 -B -S llm-dlc/tools/test_runner_history.py
python3 "$tool" review "$work/together.loop" --expect "$pin" --attempt 3 --check-runner
```

[Three starting points and the resulting case](../../loops/getintheloop-north-star-results.md#one-correction-from-three-starting-points)
